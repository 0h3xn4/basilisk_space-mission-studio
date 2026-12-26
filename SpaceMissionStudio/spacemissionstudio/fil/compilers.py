#
#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
#  The European Union Public Licence v. 1.2 is in the files LICENSE
#  (English) and LICENSE.de (German) of the SpaceMissionStudio folder and
#  of every package. Third-party components, each under its own licence,
#  are listed in THIRD_PARTY_NOTICES.
#
#
#
#


"""The C compilers of firmware in the loop: find them, identify them,
probe them and keep the user's choice (decision FIL-1, slice FIL-02;
design ``docs/developer/firmware-in-the-loop-design.md`` section 10.1).

**The order.**

1. The compiler that the user chose in **Settings › Firmware**
   (:func:`chosen_compiler`), if any.
2. A compiler that the app finds. On Linux: ``$CC``, then ``cc``, ``gcc``
   and ``clang`` on the ``PATH``. On Windows: MSVC ``cl.exe`` through
   ``vswhere.exe`` and the environment of ``vcvars64.bat``, then
   ``clang-cl``, ``clang`` and ``gcc`` on the ``PATH``.
3. The bundled ``zig cc`` of the installers (:func:`bundled_zig`), last.

**Identify.** Each candidate runs ``--version`` and ``-dumpmachine`` (MSVC:
``cl`` with no argument; zig: ``zig version`` and ``zig cc
-dumpmachine``) once. The result is kept in
``~/.spacemissionstudio/fil/compilers.json`` per command and per size and
modification time of the executable, so a later search runs only the
probe.

**Probe.** A small C file (:data:`PROBE_SOURCE`) is compiled and linked
with the base flags of design section 11.3. A compiler that fails is
listed with the reason, for example "the C library headers are not
installed (no stdint.h)".

**Select.** The user's choice when it passes the probe; with no choice,
the first compiler that passes, in the order above. A choice that fails
is not replaced by another compiler: the finding says why it failed.

Every call here runs child processes and waits for them. The app calls
:func:`find_compilers` in a worker thread, never on the GUI thread
(design rule 6). No shell runs a command, except ``cmd.exe`` for
``vcvars64.bat``, which is a batch file.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shlex
import shutil
import subprocess  # noqa: S404 -- the compilers are programs; each call is a fixed argument list
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

#: Where a candidate came from, in the order of the search.
SOURCE_CHOSEN = "chosen"  # Settings › Firmware
SOURCE_ENVIRONMENT = "environment"  # $CC
SOURCE_PATH = "path"  # a name on the PATH
SOURCE_VISUAL_STUDIO = "visual-studio"  # vswhere.exe and vcvars64.bat
SOURCE_BUNDLED = "bundled"  # zig in the installers
SOURCE_LABELS = {SOURCE_CHOSEN: "Your choice", SOURCE_ENVIRONMENT: "$CC", SOURCE_PATH: "PATH",
                 SOURCE_VISUAL_STUDIO: "Visual Studio", SOURCE_BUNDLED: "Bundled"}

#: The compiler families. "unknown" is a program that answers like none of them.
KIND_NAMES = {"gcc": "GCC", "clang": "Clang", "clang-cl": "clang-cl", "msvc": "MSVC", "zig": "zig cc",
              "unknown": "Unknown"}

#: The names searched on the PATH, in order.
LINUX_NAMES = ("cc", "gcc", "clang")
WINDOWS_NAMES = ("clang-cl", "clang", "gcc")

#: The time limit of one identification call and of the probe.
IDENTIFY_TIMEOUT_S = 20.0  # [s]
PROBE_TIMEOUT_S = 60.0  # [s] the design's limit for one compile (section 11.1)
#: zig builds its C runtime at the first use and keeps it in its cache; FIL-03 measures that time.
ZIG_PROBE_TIMEOUT_S = 300.0  # [s]
#: The time limit of ``vswhere.exe`` and, apart, of ``vcvars64.bat``. The lookup takes about 6 s on
#: GitHub's Windows runner, but 55 s once on a busy one, close to the old limit of 60 s (decision MSVC-1).
VISUAL_STUDIO_TIMEOUT_S = 180.0  # [s]

#: The probe: the headers, the C library and the maths library that a firmware uses, compiled and linked.
PROBE_SOURCE = """\
/* The compiler probe of SpaceMissionStudio, firmware in the loop (FIL-02). */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static int32_t probe_sum(const int32_t *values, uint32_t count)
{
    int32_t sum = 0;
    for (uint32_t index = 0u; index < count; ++index) {
        sum += values[index];
    }
    return sum;
}

int main(void)
{
    const int32_t values[3] = {1, 2, 3};
    volatile double four = 4.0;
    char text[32];
    (void)snprintf(text, sizeof(text), "%ld", (long)probe_sum(values, 3u));
    return (strcmp(text, "6") == 0 && sqrt(four) == 2.0) ? 0 : 1;
}
"""

#: The base flags of design section 11.3, for the probe. ``fil.flags`` (FIL-04) adds the warning profiles.
GNU_PROBE_FLAGS = ("-std=c11", "-O2", "-g", "-ffp-contract=off", "-fno-common")
MSVC_PROBE_FLAGS = ("/nologo", "/std:c11", "/O2", "/Z7", "/fp:precise")

_CACHE_VERSION = 1


def data_dir() -> Path:
    """The folder of firmware in the loop's own files: ``~/.spacemissionstudio/fil``."""
    return Path.home() / ".spacemissionstudio" / "fil"


def _choice_path() -> Path:
    return data_dir() / "compiler.json"


def _cache_path() -> Path:
    return data_dir() / "compilers.json"


def zig_cache_dir() -> Path:
    """zig's own cache (``ZIG_GLOBAL_CACHE_DIR``; design section 11.2)."""
    return data_dir() / "cache" / "zig"


# The job's text while zig builds its C library into an empty cache (design section 16, decision FC3-3).
FIRST_USE_TEXT = "Preparing the bundled compiler (first use): zig builds its C library once, about 40 s"


def zig_first_use() -> bool:
    """zig's cache is empty: its next compile builds the C library first."""
    cache = zig_cache_dir()
    return not cache.is_dir() or next(cache.iterdir(), None) is None


# ---- the user's choice ---------------------------------------------------------------------------------------

def chosen_compiler() -> str:
    """The compiler that the user chose in Settings › Firmware, as they
    gave it; empty: automatic."""
    try:
        data = json.loads(_choice_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    path = data.get("path", "") if isinstance(data, dict) else ""
    return path.strip() if isinstance(path, str) else ""


def set_chosen_compiler(path: str) -> None:
    """Keep ``path`` as the user's compiler; an empty text: automatic."""
    target = _choice_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"path": path.strip()}, indent=2) + "\n", encoding="utf-8")


# ---- the results -------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Probe:
    """The probe's result: ``passed`` or the ``reason`` it failed, and
    the command line as run."""

    passed: bool
    reason: str
    seconds: float
    command_line: tuple[str, ...] = ()


@dataclass(frozen=True)
class Compiler:
    """A compiler that the search found. ``command`` is the call before
    the flags: ``("/usr/bin/gcc",)`` or ``("/opt/zig/zig", "cc")``.
    ``environment`` is the environment of MSVC's ``vcvars64.bat``, else
    ``None`` (the app's own)."""

    command: tuple[str, ...]
    source: str
    kind: str
    version: str
    target: str
    version_text: str
    probe: Probe | None = None
    environment: Mapping[str, str] | None = field(default=None, repr=False, compare=False)

    @property
    def path(self) -> str:
        """The executable."""
        return self.command[0]

    @property
    def name(self) -> str:
        """The family and the version, as a person reads them: "GCC 13.3.0"."""
        return f"{KIND_NAMES.get(self.kind, self.kind)} {self.version}".strip()

    @property
    def usable(self) -> bool:
        """A known family that passed the probe."""
        return self.kind != "unknown" and self.probe is not None and self.probe.passed

    @property
    def msvc_style(self) -> bool:
        """It takes MSVC's ``/`` flags."""
        return self.kind in ("msvc", "clang-cl")


@dataclass(frozen=True)
class Finding:
    """The result of a search: every compiler found, in the order of the
    search; the one the app builds with (``selected``, ``None`` if none);
    a sentence that says why; the notes of candidates that could not be
    identified; and the time the search took."""

    compilers: tuple[Compiler, ...]
    selected: Compiler | None
    summary: str
    notes: tuple[str, ...] = ()
    seconds: float = 0.0


class Cancelled(Exception):
    """The search was cancelled."""


# ---- running a program -------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Ran:
    returncode: int
    output: str


# How often a running program checks whether its search was cancelled.
CANCEL_POLL_S = 0.1  # [s]


def _run(command: Sequence[str] | str, *, timeout: float, env: Mapping[str, str] | None = None,
         cwd: Path | None = None, cancelled: Callable[[], bool] | None = None) -> _Ran:
    """Run ``command`` without a shell; standard output and error together.
    A string is a whole Windows command line (``cmd.exe`` for
    ``vcvars64.bat``), given to the program as it is.
    At the time limit the program and every program it started are
    stopped (a compiler driver starts ``cc1``, ``as`` and ``ld``, which
    would hold the output open), then ``subprocess.TimeoutExpired`` is
    raised. When ``cancelled`` says so (asked every
    :data:`CANCEL_POLL_S`), they are stopped the same way and
    :class:`Cancelled` is raised: Cancel and a closing window do not wait
    for a probe's 60 s (review of #424). ``OSError`` goes to the caller."""
    options: dict = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)} if sys.platform == "win32" else {
        "start_new_session": True}
    process = subprocess.Popen(  # noqa: S603 -- a compiler found or chosen by the user, a fixed argument list, no shell
        command if isinstance(command, str) else list(command), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=dict(env) if env is not None else None, cwd=cwd, **options)
    deadline = time.monotonic() + timeout
    while True:
        left = deadline - time.monotonic()
        try:
            # communicate() may be called again after its time limit: no output is lost.
            output, _ = process.communicate(timeout=max(0.0, min(left, CANCEL_POLL_S) if cancelled else left))
            break
        except subprocess.TimeoutExpired:
            if cancelled is not None and cancelled():
                _stop_tree(process)
                raise Cancelled from None
            if time.monotonic() >= deadline:
                _stop_tree(process)
                raise subprocess.TimeoutExpired(command if isinstance(command, str) else list(command),
                                                timeout) from None
    return _Ran(process.returncode, output.decode("utf-8", errors="replace"))


def _stop_tree(process: subprocess.Popen) -> None:
    """Stop ``process`` and the programs it started, and collect it."""
    try:
        if sys.platform == "win32":
            taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
            subprocess.run(  # noqa: S603 -- Windows' own taskkill, a fixed argument list
                [str(taskkill), "/T", "/F", "/PID", str(process.pid)], stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10.0, check=False,  # [s]
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            import signal

            os.killpg(process.pid, signal.SIGKILL)  # the session that start_new_session made
    except (OSError, subprocess.TimeoutExpired):
        pass
    process.kill()
    try:
        process.communicate(timeout=10.0)  # [s]
    except subprocess.TimeoutExpired:
        pass


def _zig_environment(base: Mapping[str, str] | None) -> dict[str, str]:
    env = dict(os.environ if base is None else base)
    cache = zig_cache_dir()
    env["ZIG_GLOBAL_CACHE_DIR"] = str(cache)
    env["ZIG_LOCAL_CACHE_DIR"] = str(cache)
    return env


# ---- the candidates ----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Candidate:
    """A command to identify, and where it came from."""

    command: tuple[str, ...]
    source: str
    environment: Mapping[str, str] | None = field(default=None, compare=False)


_PROGRAM_SUFFIXES = ("", ".exe", ".cmd", ".bat")


def _is_named(path: str, name: str) -> bool:
    file = Path(path)
    return file.stem.lower() == name and file.suffix.lower() in _PROGRAM_SUFFIXES


def _is_zig(path: str) -> bool:
    return _is_named(path, "zig")


def _is_cl(path: str) -> bool:
    return _is_named(path, "cl")


def _resolve(word: str, search_path: str | None) -> str | None:
    """``word`` as an absolute path: a path that exists, or a name on the
    PATH. A link is kept as it is: ``ccache``'s links and ``cc`` call
    their target by their own name."""
    if os.sep in word or (os.altsep and os.altsep in word):
        candidate = Path(word).expanduser()
        return str(candidate.absolute()) if candidate.is_file() else None
    found = shutil.which(word, path=search_path)
    return str(Path(found).absolute()) if found else None


def _command_for(path: str) -> tuple[str, ...]:
    return (path, "cc") if _is_zig(path) else (path,)


def bundled_zig(prefix: str | None = None) -> str | None:
    """The ``zig`` of the installers, if this is an installed app that has
    it: ``<install>/compiler/zig/zig`` (``zig.exe`` on Windows), next to
    the private Python in ``<install>/python`` (``packaging/build_deb.sh``,
    ``packaging/windows/spacemissionstudio.iss``). Slice FIL-22 puts it
    there; until then this finds nothing."""
    root = Path(prefix if prefix is not None else sys.prefix).parent
    path = root / "compiler" / "zig" / ("zig.exe" if sys.platform == "win32" else "zig")
    return str(path) if path.is_file() else None


def candidates(chosen: str = "", *, environ: Mapping[str, str] | None = None, windows: bool | None = None,
               visual_studio: Callable[[], Candidate | None] | None = None,
               bundled: Callable[[], str | None] = bundled_zig,
               cancelled: Callable[[], bool] | None = None) -> tuple[list[Candidate], list[str]]:
    """The candidates in the order of decision FIL-1, each executable once
    (``cc`` and ``gcc`` are often one program: the first name stays), and
    the notes of names that do not resolve and of a Visual Studio that is
    installed but could not be set up. ``cancelled`` stops the Visual
    Studio step (:class:`Cancelled`). ``windows``, ``environ``,
    ``visual_studio`` and ``bundled`` are for the tests."""
    environ = os.environ if environ is None else environ
    windows = sys.platform == "win32" if windows is None else windows
    search_path = environ.get("PATH", os.defpath)
    found: list[Candidate] = []
    notes: list[str] = []
    seen: set[str] = set()

    def add(command: tuple[str, ...], source: str, env: Mapping[str, str] | None = None) -> None:
        key = os.path.normcase(os.path.realpath(command[0]))  # one program under two names counts once
        if key not in seen:
            seen.add(key)
            found.append(Candidate(command, source, env))

    if chosen:
        path = _resolve(chosen, search_path)
        if path is None:
            notes.append(f"The chosen compiler {chosen} does not exist or is not on the PATH.")
        else:
            add(_command_for(path), SOURCE_CHOSEN)
    if windows:
        if visual_studio is not None:
            studio = visual_studio()
        else:
            lookup = visual_studio_lookup(cancelled=cancelled)
            studio = lookup.candidate
            if lookup.failed:
                notes.append(lookup.note)
        if studio is not None:
            add(studio.command, studio.source, studio.environment)
        names: Sequence[str] = WINDOWS_NAMES
    else:
        cc = environ.get("CC", "").strip()
        if cc:
            try:
                words = shlex.split(cc)
            except ValueError:
                words = []
            path = _resolve(words[0], search_path) if words else None
            if path is None:
                notes.append(f"$CC names {cc}, which does not exist or is not on the PATH.")
            else:
                add((*_command_for(path), *words[1:]), SOURCE_ENVIRONMENT)
        names = LINUX_NAMES
    for name in names:
        path = _resolve(name, search_path)
        if path is not None:
            add(_command_for(path), SOURCE_PATH)
    zig = bundled()
    if zig is not None:
        add(_command_for(zig), SOURCE_BUNDLED)
    return found, notes


# ---- Visual Studio -----------------------------------------------------------------------------------------

def vswhere_path(environ: Mapping[str, str] | None = None) -> Path:
    """Where the Visual Studio installer keeps ``vswhere.exe``."""
    environ = os.environ if environ is None else environ
    root = environ.get("ProgramFiles(x86)") or environ.get("ProgramFiles") or r"C:\Program Files (x86)"
    return Path(root) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"


def _parse_set_output(text: str) -> dict[str, str]:
    """The environment that ``cmd``'s ``set`` printed."""
    env: dict[str, str] = {}
    for line in text.splitlines():
        name, sep, value = line.partition("=")
        if sep and name and not name.startswith(" "):
            env[name] = value
    return env


#: What :func:`visual_studio_lookup` found, as one word each (decision MSVC-1).
VS_FOUND = "found"
VS_NOT_WINDOWS = "not-windows"
VS_NO_INSTALLER = "no-installer"  # no vswhere.exe: no Visual Studio
VS_NO_CPP_TOOLS = "no-c++-tools"  # vswhere.exe knows no Visual Studio with the C++ x64 tools
VS_VSWHERE_FAILED = "vswhere-failed"
VS_VSWHERE_TIMEOUT = "vswhere-timeout"
VS_NO_VCVARS = "no-vcvars64.bat"
VS_VCVARS_FAILED = "vcvars64.bat-failed"
VS_VCVARS_TIMEOUT = "vcvars64.bat-timeout"
VS_NO_CL = "no-cl.exe"  # vcvars64.bat ran, but its PATH has no cl.exe
#: The outcomes that are not "Visual Studio is not there": something installed did not work.
VS_FAILURES = (VS_VSWHERE_FAILED, VS_VSWHERE_TIMEOUT, VS_NO_VCVARS, VS_VCVARS_FAILED, VS_VCVARS_TIMEOUT, VS_NO_CL)

#: The line that ``cmd.exe`` prints between the output of ``vcvars64.bat`` and its environment.
_ENVIRONMENT_MARK = "SMS-VCVARS64-ENVIRONMENT"
#: How much of a program's output a lookup keeps, from the end.
_TAIL_CHARS = 600


def _tail(text: str) -> str:
    text = text.strip()
    return text if len(text) <= _TAIL_CHARS else "..." + text[-_TAIL_CHARS:]


@dataclass(frozen=True)
class VisualStudioStep:
    """One program of the lookup: what ran, its exit code (``None`` when
    it did not finish), its time and the end of its output."""

    program: str
    returncode: int | None
    seconds: float
    output_tail: str = ""

    def describe(self) -> str:
        """One line: "vcvars64.bat: exit 1 in 3.20 s, output: ..."."""
        result = "no exit (stopped)" if self.returncode is None else f"exit {self.returncode}"
        text = f"{self.program}: {result} in {self.seconds:.2f} s"  # [s]
        return f"{text}, output: {self.output_tail!r}" if self.output_tail else text


@dataclass(frozen=True)
class VisualStudioLookup:
    """The result of :func:`visual_studio_lookup`: the candidate (or
    ``None``), the ``outcome`` (one of the ``VS_*`` words), a sentence
    that says why, each program run and the time of the whole lookup.
    :meth:`describe` is for a log and a test's failure message."""

    candidate: Candidate | None
    outcome: str
    reason: str
    steps: tuple[VisualStudioStep, ...] = ()
    seconds: float = 0.0

    @property
    def failed(self) -> bool:
        """Visual Studio is installed, but its C++ compiler could not be set up."""
        return self.outcome in VS_FAILURES

    @property
    def note(self) -> str:
        """The note of a search: the reason as a person reads it."""
        return f"Visual Studio's C++ compiler could not be set up: {self.reason}"

    def describe(self) -> str:
        """Every detail on a few lines."""
        lines = [f"Visual Studio lookup: {self.outcome} after {self.seconds:.2f} s: {self.reason}",  # [s]
                 *(f"  {step.describe()}" for step in self.steps)]
        return "\n".join(lines)


def _vcvars_command_line(comspec: str, vcvars: Path) -> str:
    """``cmd.exe`` runs ``vcvars64.bat``, then prints the mark and the
    environment that it set. The batch file's own output comes first,
    for the failure message. A batch file runs only in ``cmd.exe``; the
    path comes from ``vswhere.exe``, not from a user."""
    return f'"{comspec}" /d /s /c ""{vcvars}" 2>&1 && echo {_ENVIRONMENT_MARK}&& set"'


def _split_vcvars_output(text: str) -> tuple[str, dict[str, str] | None]:
    """The output of ``vcvars64.bat`` and the environment after the mark
    (``None`` without the mark: the batch file failed)."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip() == _ENVIRONMENT_MARK:
            return "\n".join(lines[:index]), _parse_set_output("\n".join(lines[index + 1:]))
    return text, None


def visual_studio_lookup(*, cancelled: Callable[[], bool] | None = None, windows: bool | None = None,
                         environ: Mapping[str, str] | None = None,
                         run: Callable[..., _Ran] = _run) -> VisualStudioLookup:
    """MSVC ``cl.exe`` with the environment of ``vcvars64.bat`` of the
    newest Visual Studio that has the C++ x64 tools, and why there is
    none when there is none (decision MSVC-1). ``cancelled`` stops a
    running step (:class:`Cancelled`). ``windows``, ``environ`` and
    ``run`` are for the tests."""
    environ = os.environ if environ is None else environ
    windows = sys.platform == "win32" if windows is None else windows
    start = time.perf_counter()
    steps: list[VisualStudioStep] = []

    def result(outcome: str, reason: str, candidate: Candidate | None = None) -> VisualStudioLookup:
        return VisualStudioLookup(candidate, outcome, reason, tuple(steps), time.perf_counter() - start)

    def step(program: str, command: Sequence[str] | str) -> _Ran | str:
        """Run ``command``; its result, or the outcome word when it did not finish."""
        began = time.perf_counter()
        try:
            ran = run(command, timeout=VISUAL_STUDIO_TIMEOUT_S, cancelled=cancelled)
        except subprocess.TimeoutExpired:
            steps.append(VisualStudioStep(program, None, time.perf_counter() - began))
            return "timeout"
        except OSError as exc:
            steps.append(VisualStudioStep(program, None, time.perf_counter() - began, f"{type(exc).__name__}: {exc}"))
            return "oserror"
        steps.append(VisualStudioStep(program, ran.returncode, time.perf_counter() - began, _tail(ran.output)))
        return ran

    if not windows:
        return result(VS_NOT_WINDOWS, "this is not Windows")
    vswhere = vswhere_path(environ)
    if not vswhere.is_file():
        return result(VS_NO_INSTALLER, f"{vswhere} does not exist")
    ran = step("vswhere.exe", [str(vswhere), "-latest", "-products", "*", "-requires",
                               "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath",
                               "-utf8"])
    if ran == "timeout":
        return result(VS_VSWHERE_TIMEOUT, f"vswhere.exe did not answer in {VISUAL_STUDIO_TIMEOUT_S:.0f} s")
    if isinstance(ran, str):
        return result(VS_VSWHERE_FAILED, "vswhere.exe could not be started")
    if ran.returncode != 0:
        return result(VS_VSWHERE_FAILED, f"vswhere.exe failed (exit {ran.returncode})")
    lines = [line.strip() for line in ran.output.splitlines() if line.strip()]
    if not lines:
        return result(VS_NO_CPP_TOOLS, "no Visual Studio has the C++ x64 tools")
    vcvars = Path(lines[0]) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
    if not vcvars.is_file():
        return result(VS_NO_VCVARS, f"{vcvars} does not exist")
    comspec = environ.get("ComSpec", r"C:\Windows\System32\cmd.exe")
    ran = step("vcvars64.bat", _vcvars_command_line(comspec, vcvars))
    if ran == "timeout":
        return result(VS_VCVARS_TIMEOUT, f"vcvars64.bat did not finish in {VISUAL_STUDIO_TIMEOUT_S:.0f} s")
    if isinstance(ran, str):
        return result(VS_VCVARS_FAILED, "cmd.exe could not run vcvars64.bat")
    output, env = _split_vcvars_output(ran.output)
    steps[-1] = VisualStudioStep(steps[-1].program, steps[-1].returncode, steps[-1].seconds, _tail(output))
    return result(*_cl_of_vcvars(ran.returncode, env, lines[0]))


def _cl_of_vcvars(returncode: int, env: dict[str, str] | None,
                  installation: str) -> tuple[str, str, Candidate | None]:
    """The outcome, the reason and the candidate after ``vcvars64.bat``
    ended with ``returncode`` and printed ``env``."""
    if returncode != 0:
        return VS_VCVARS_FAILED, f"vcvars64.bat failed (exit {returncode})", None
    if env is None:
        return VS_VCVARS_FAILED, "vcvars64.bat printed no environment", None
    search_path = next((value for name, value in env.items() if name.upper() == "PATH"), None)
    cl = shutil.which("cl", path=search_path) if search_path else None
    if cl is None:
        return VS_NO_CL, "the PATH that vcvars64.bat set has no cl.exe", None
    return VS_FOUND, f"cl.exe of {installation}", Candidate((str(Path(cl).absolute()),), SOURCE_VISUAL_STUDIO, env)


def _visual_studio_candidate(cancelled: Callable[[], bool] | None = None) -> Candidate | None:
    """The candidate of :func:`visual_studio_lookup`; ``None`` if there is
    none, or this is not Windows."""
    return visual_studio_lookup(cancelled=cancelled).candidate


# ---- identification ----------------------------------------------------------------------------------------

def kind_of(version_text: str, command: Sequence[str]) -> str:
    """The family from the ``--version`` text (or MSVC's banner)."""
    executable = Path(command[0]).stem.lower()
    if _is_zig(command[0]):
        return "zig"
    if "microsoft (r) c/c++ optimizing compiler" in version_text.lower():
        return "msvc"
    if executable.startswith("clang-cl"):
        return "clang-cl"
    if re.search(r"\bclang version\b", version_text, re.IGNORECASE):
        return "clang"
    if "free software foundation" in version_text.lower() or re.match(r"\S*gcc\S*\s", version_text):
        return "gcc"
    return "unknown"


def _first_line(text: str) -> str:
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def version_of(kind: str, version_text: str) -> str:
    """The version number from the version text: "13.3.0"; empty if none."""
    patterns = {"clang": r"clang version (\S+)", "clang-cl": r"clang version (\S+)",
                "msvc": r"Version (\d+(?:\.\d+)+)", "zig": r"(\d+\.\d+\.\d+\S*)"}
    if kind in patterns:
        match = re.search(patterns[kind], version_text, re.IGNORECASE)
        return match.group(1) if match else ""
    match = re.search(r"(\d+\.\d+(?:\.\d+)?)\s*$", _first_line(version_text))
    return match.group(1) if match else ""


def _target_line(version_text: str) -> str:
    match = re.search(r"^Target:\s*(\S+)", version_text, re.MULTILINE)
    return match.group(1) if match else ""


def _msvc_target(banner: str) -> str:
    match = re.search(r"\bfor (x64|x86|ARM64|ARM)\b", banner, re.IGNORECASE)
    return match.group(1) if match else ""


def _executable_stamp(path: str) -> tuple[int, int] | None:
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return stat.st_mtime_ns, stat.st_size


def _load_cache() -> dict:
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("version") != _CACHE_VERSION:
        return {}
    entries = data.get("entries")
    return entries if isinstance(entries, dict) else {}


def _save_cache(entries: dict) -> None:
    try:
        _cache_path().parent.mkdir(parents=True, exist_ok=True)
        _cache_path().write_text(json.dumps({"version": _CACHE_VERSION, "entries": entries}, indent=2,
                                            sort_keys=True) + "\n", encoding="utf-8")
    except OSError:
        pass  # a cache only: the next search identifies again


def identify(candidate: Candidate, cache: dict | None = None,
             cancelled: Callable[[], bool] | None = None) -> Compiler | str:
    """The compiler of ``candidate``, or a note that says why it could not
    be identified. ``cache`` (from the cache file) is read and updated.
    :class:`Cancelled` when ``cancelled`` says so while a program runs."""
    command = candidate.command
    stamp = _executable_stamp(command[0])
    if stamp is None:
        return f"{command[0]} cannot be read."
    key = json.dumps(list(command))
    if cache is not None:
        kept = cache.get(key)
        if isinstance(kept, dict) and kept.get("stamp") == list(stamp):
            return Compiler(command, candidate.source, kept["kind"], kept["version"], kept["target"],
                            kept["version_text"], environment=candidate.environment)
    env = candidate.environment
    try:
        if _is_zig(command[0]):
            env = _zig_environment(env)
            version_text = _run([command[0], "version"], timeout=IDENTIFY_TIMEOUT_S, env=env,
                                cancelled=cancelled).output.strip()
            kind = "zig"
            version = version_of(kind, version_text)
            version_text = f"zig {version_text}"
            target = _first_line(_run([*command, "-dumpmachine"], timeout=IDENTIFY_TIMEOUT_S, env=env,
                                      cancelled=cancelled).output)
        elif _is_cl(command[0]):
            version_text = _run(command, timeout=IDENTIFY_TIMEOUT_S, env=env, cancelled=cancelled).output.strip()
            kind = kind_of(version_text, command)
            version = version_of(kind, version_text)
            target = _msvc_target(version_text)
            version_text = _first_line(version_text)
        else:
            version_text = _run([*command, "--version"], timeout=IDENTIFY_TIMEOUT_S, env=env,
                                cancelled=cancelled).output.strip()
            kind = kind_of(version_text, command)
            version = version_of(kind, version_text)
            target = _target_line(version_text)
            if kind in ("gcc", "clang"):
                ran = _run([*command, "-dumpmachine"], timeout=IDENTIFY_TIMEOUT_S, env=env, cancelled=cancelled)
                if ran.returncode == 0 and _first_line(ran.output):
                    target = _first_line(ran.output)
    except subprocess.TimeoutExpired:
        return f"{command[0]} gave no answer in {IDENTIFY_TIMEOUT_S:.0f} s."
    except OSError as exc:
        return f"{command[0]} cannot start: {exc.strerror or exc}."
    if not version_text:
        return f"{command[0]} printed no version."
    compiler = Compiler(command, candidate.source, kind, version, target, version_text, environment=candidate.environment)
    if cache is not None:
        cache[key] = {"stamp": list(stamp), "kind": kind, "version": version, "target": target,
                      "version_text": version_text}
    return compiler


# ---- the probe ---------------------------------------------------------------------------------------------

def zig_target(machine: str | None = None, windows: bool | None = None, bits: int = 0) -> str | None:
    """zig's target on this computer: a static musl program on Linux (the
    owner's answer to Q3, decision FIL-1); on Windows zig's own default.
    ``bits`` 32: the 32-bit target of the same processor family (slice
    FIL-40): x86 or arm on Linux, x86 with MinGW's library on Windows."""
    windows = sys.platform == "win32" if windows is None else windows
    machine = (machine or platform.machine()).lower()
    arch = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}.get(machine, machine)
    if bits == 32:
        narrow = {"x86_64": "x86", "aarch64": "arm"}.get(arch, arch)
        if windows:
            return f"{narrow}-windows-gnu"
        return f"{narrow}-linux-musleabihf" if narrow == "arm" else f"{narrow}-linux-musl"
    if windows:
        return None
    return f"{arch}-linux-musl"


def probe_command(compiler: Compiler, source: str, program: str) -> list[str]:
    """The command line that compiles and links ``source`` into ``program``."""
    if compiler.msvc_style:
        obj = str(Path(program).with_suffix(".obj"))
        return [*compiler.command, *MSVC_PROBE_FLAGS, source, f"/Fe{program}", f"/Fo{obj}"]
    line = [*compiler.command, *GNU_PROBE_FLAGS]
    if compiler.kind == "zig":
        target = zig_target()
        if target:
            line += ["-target", target, "-static"]
    line += ["-o", program, source]
    if sys.platform != "win32":
        line.append("-lm")
    return line


_HEADER = re.compile(r"\b(math|stdint|stdio|string)\.h\b")
_HEADER_MISSING = re.compile(r"no such file|not found|cannot open|C1083", re.IGNORECASE)
_LINK_MISSING = re.compile(r"cannot find (crt\S*|-l\S+)|LNK1104|LNK1561|unable to find library|"
                           r"undefined reference to `?(main|sqrt|snprintf)", re.IGNORECASE)
_NO_C11 = re.compile(r"(unrecognized|unknown|invalid).*(std[:=]c11)|D9002.*std:c11", re.IGNORECASE)


def probe_reason(output: str) -> str:
    """Why the probe failed, read from the compiler's output."""
    for line in output.splitlines():
        header = _HEADER.search(line)
        if header and _HEADER_MISSING.search(line):
            return f"the C library headers are not installed (no {header.group(0)})"
    for line in output.splitlines():
        if _NO_C11.search(line):
            return "it does not know the C11 standard"
    if _LINK_MISSING.search(output):
        return "the C library to link with is not installed"
    error = next((line.strip() for line in output.splitlines() if "error" in line.lower()), "")
    text = error or _first_line(output) or "it failed with no message"
    return text if len(text) <= 200 else text[:199] + "…"


def run_probe(compiler: Compiler, folder: Path | None = None,
              cancelled: Callable[[], bool] | None = None) -> Probe:
    """Compile and link :data:`PROBE_SOURCE` with ``compiler``, in
    ``folder`` (a new temporary folder if ``None``). :class:`Cancelled`
    when ``cancelled`` says so while the compiler runs."""
    from .. import temp_folders

    if folder is None:
        with temp_folders.temporary_directory(temp_folders.FIL_PROBE) as name:
            return run_probe(compiler, Path(name), cancelled)
    source = folder / "sms_fil_probe.c"
    source.write_text(PROBE_SOURCE, encoding="utf-8")
    program = folder / ("sms_fil_probe.exe" if sys.platform == "win32" else "sms_fil_probe")
    line = probe_command(compiler, str(source), str(program))
    env = _zig_environment(compiler.environment) if compiler.kind == "zig" else compiler.environment
    timeout = ZIG_PROBE_TIMEOUT_S if compiler.kind == "zig" else PROBE_TIMEOUT_S
    start = time.perf_counter()
    try:
        ran = _run(line, timeout=timeout, env=env, cwd=folder, cancelled=cancelled)
    except subprocess.TimeoutExpired:
        return Probe(False, f"no answer in {timeout:.0f} s", time.perf_counter() - start, tuple(line))
    except OSError as exc:
        return Probe(False, f"it cannot start: {exc.strerror or exc}", time.perf_counter() - start, tuple(line))
    seconds = time.perf_counter() - start
    if ran.returncode != 0:
        return Probe(False, probe_reason(ran.output), seconds, tuple(line))
    if not program.is_file():
        return Probe(False, "it reported success but wrote no program", seconds, tuple(line))
    return Probe(True, "", seconds, tuple(line))


# ---- the search --------------------------------------------------------------------------------------------

def select(compilers: Sequence[Compiler], chosen: bool) -> tuple[Compiler | None, str]:
    """The compiler to build with, and the sentence that says why."""
    if chosen:
        first = next((c for c in compilers if c.source == SOURCE_CHOSEN), None)
        if first is None:
            return None, "Your chosen compiler was not found. Choose another, or clear the choice."
        if first.usable:
            return first, f"Builds use your chosen compiler, {first.name}."
        reason = first.probe.reason if first.probe is not None else "it is not a known C compiler"
        if first.kind == "unknown":
            reason = "it is not GCC, Clang, MSVC or zig"
        return None, f"Your chosen compiler failed the probe: {reason}."
    usable = next((c for c in compilers if c.usable), None)
    if usable is None:
        if compilers:
            return None, "No compiler passed the probe. Install GCC or Clang (Linux), or Visual Studio (Windows)."
        return None, "No C compiler was found. Install GCC or Clang (Linux), or Visual Studio (Windows)."
    return usable, f"Builds use {usable.name} ({SOURCE_LABELS[usable.source]})."


def find_compilers(chosen: str | None = None, *, probe: bool = True,
                   progress: Callable[[str], None] | None = None,
                   cancelled: Callable[[], bool] | None = None,
                   candidate_list: tuple[list[Candidate], list[str]] | None = None) -> Finding:
    """Search, identify and probe (see the module docstring). ``chosen``:
    the user's choice (``None``: the kept one, :func:`chosen_compiler`).
    ``progress`` gets a line per step; :class:`Cancelled` is raised when
    ``cancelled`` says so between two steps, or while a compiler runs (it
    is stopped). ``candidate_list`` replaces the search (for the tests)."""
    start = time.perf_counter()
    chosen = chosen_compiler() if chosen is None else chosen.strip()

    def step(text: str) -> None:
        if cancelled is not None and cancelled():
            raise Cancelled
        if progress is not None:
            progress(text)

    step("Looking for C compilers")
    found, notes = candidate_list if candidate_list is not None else candidates(chosen, cancelled=cancelled)
    cache = _load_cache()
    compilers: list[Compiler] = []
    for candidate in found:
        step(f"Identifying {candidate.command[0]}")
        result = identify(candidate, cache, cancelled)
        if isinstance(result, str):
            notes.append(result)
            continue
        if probe and result.kind != "unknown":
            step(FIRST_USE_TEXT if result.kind == "zig" and zig_first_use() else f"Probing {result.name}")
            result = _with_probe(result, run_probe(result, cancelled=cancelled))
        compilers.append(result)
    _save_cache(cache)
    selected, summary = select(compilers, bool(chosen))
    return Finding(tuple(compilers), selected, summary, tuple(notes), time.perf_counter() - start)


def _with_probe(compiler: Compiler, probe: Probe) -> Compiler:
    values = {name: getattr(compiler, name) for name in ("command", "source", "kind", "version", "target",
                                                        "version_text")}
    return Compiler(**values, probe=probe, environment=compiler.environment)


def record(finding: Finding) -> dict:
    """The finding as JSON data (without the MSVC environment): for a
    build record and for the tests."""
    return {
        "compilers": [{**{key: value for key, value in asdict(c).items() if key != "environment"},
                       "command": list(c.command), "usable": c.usable} for c in finding.compilers],
        "selected": list(finding.selected.command) if finding.selected else None,
        "summary": finding.summary,
        "notes": list(finding.notes),
    }
