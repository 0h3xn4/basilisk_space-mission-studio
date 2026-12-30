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

"""The build pipeline of firmware in the loop (slices FIL-04 and FIL-05;
design ``docs/developer/firmware-in-the-loop-design.md`` section 11).

:func:`build` runs these steps, in the caller's worker thread, with
progress and cancel:

1. **Snapshot.** The source folder's files are copied into a new folder
   and hashed (SHA-256). The build reads only the snapshot, so a file
   that changes during the build cannot give a program that matches no
   record. Limits: :data:`MAX_FILES` files, :data:`MAX_BYTES` bytes;
   hidden folders and files and ``build*`` folders are left out; a
   symbolic link that leaves the folder is refused.
2. **Key.** The build key is a SHA-256 over the snapshot's hashes, the
   targets, the flags, the interface version and the compiler's identity
   (path, version text, modification time). A successful build with that
   key is reused: its program is checked against its record and taken.
3. **Compile.** One compiler call per source file, at most one per CPU
   core and at most :data:`MAX_PARALLEL`, each limited to
   :data:`COMPILE_TIMEOUT_S`. No shell: each call is a list of arguments.
4. **Link** each target into ``bin/<program>`` (``.exe`` on Windows).
5. **Probe** each program that names a probe (``fsw_host info``): a
   program that does not start fails the build.
6. **Record** ``build.json`` (:data:`RECORD_NAME`) in the build's folder
   (design section 11.4): the key, the compiler, every command line, the
   findings (:mod:`.diagnostics`), the SHA-256 of each snapshot file and
   each program, the interface, the time and the app's version. A failed
   build is recorded too, and never reused.

The newest :data:`KEEP_BUILDS` builds of each builds folder are kept.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import stat
import subprocess  # noqa: S404 -- the compilers are programs; each call is a fixed argument list
import sys
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

from ..hashing import file_sha256
from . import compilers as _compilers
from . import diagnostics
from . import recipe as own_build
from .compilers import Cancelled, Compiler
from .flags import FlagOptions, check, compile_flags, link_flags
from .recipe import Recipe

MAX_FILES = 2000
MAX_BYTES = 50 * 1024 * 1024  # [B]
OWN_BUILD_FACTOR = 10  # a project with its own build system can hold this many times more of both
KEPT_OUTPUT = 20_000  # [characters] of an own build's output, its end, in the record
COMPILE_TIMEOUT_S = 60.0  # [s] one compile (design section 11.1)
LINK_TIMEOUT_S = 120.0  # [s] one link
PROBE_TIMEOUT_S = 20.0  # [s] the program's own "info"
ZIG_TIMEOUT_S = 300.0  # [s] zig builds its C runtime at the first use (FIL-02's probe limit)
MAX_PARALLEL = 8
KEEP_BUILDS = 5
KEY_FOLDER_DIGITS = 16  # a build folder is named by its key's first 16 hexadecimal digits (decision FB-11)
RECORD_NAME = "build.json"
RECORD_FORMAT = 1


class BuildError(Exception):
    """The build cannot start: a refused flag, a path that leaves the
    folder, a snapshot over its limits, no compiler."""


class NotAgreed(BuildError):
    """The user has not agreed to run the project's own build commands
    (:mod:`.recipe`)."""

    def __init__(self, recipe: Recipe, folder: Path):
        self.recipe, self.folder = recipe, folder
        super().__init__("the project builds with commands of its own, which run on this computer with your rights: "
                         + "; ".join(recipe.commands) + f" (on a copy of {folder}). Agree to them first: Build in "
                         "Software › Firmware asks, or give --run-build-commands")


@dataclass(frozen=True)
class Target:
    """One program: its sources (paths relative to the source folder), its
    own defines and include folders, and the arguments of its probe
    (``("info",)``; empty: no probe)."""

    program: str
    sources: tuple[str, ...]
    defines: tuple[str, ...] = ()
    include_dirs: tuple[str, ...] = ()
    probe: tuple[str, ...] = ()


@dataclass(frozen=True)
class BuildSpec:
    """What to build. ``generated``: path prefixes of the files the app
    wrote (a finding there is the app's bug). ``interface``: the contract
    the programs follow, for the record and the key."""

    source_folder: Path
    targets: tuple[Target, ...]
    options: FlagOptions = field(default_factory=FlagOptions)
    generated: tuple[str, ...] = ()
    interface: dict = field(default_factory=dict)
    # Files the app writes into the snapshot next to the user's: ((relative path, text), ...) (slice FIL-12: the
    # interface header, the glue, the host and the harness). Hashed and keyed like the user's files; a user file of
    # the same path is refused.
    extra_files: tuple[tuple[str, str], ...] = ()
    # The project's own build system (slice SW-20, fil.recipe) in place of the compile and link steps: its commands
    # make the first target's program. None: the app compiles and links.
    recipe: Recipe | None = None
    # Path prefixes of the app's files that are Basilisk's modules or run with them: they compile with the flags of
    # an export (:func:`_as_export`), and the user's warnings are for the user's files.
    as_export: tuple[str, ...] = ()


@dataclass
class BuildResult:
    """The outcome: the build's folder and key, the programs (target name
    to path), the findings, the record, whether a build was reused, and
    the reason when it failed."""

    key: str
    folder: Path
    programs: dict[str, Path]
    findings: list[diagnostics.Finding]
    record: dict
    reused: bool = False
    error: str = ""
    seconds: float = 0.0

    @property
    def succeeded(self) -> bool:
        return not self.error


# ---- the snapshot -------------------------------------------------------------------------------------------

def left_out(relative: Path) -> bool:
    """A hidden file or folder, or a file in a ``build*`` folder: not in a snapshot."""
    return any(part.startswith(".") for part in relative.parts) or \
        any(part.lower().startswith("build") for part in relative.parts[:-1])


def snapshot(source_folder: Path, destination: Path, cancelled: Callable[[], bool] | None = None,
             own_build: bool = False) -> dict[str, str]:
    """Copy ``source_folder``'s files into ``destination`` (see the module
    docstring); ``{relative path: SHA-256}``, the paths with ``/``.
    ``own_build``: for the project's own build system, with the files'
    permissions (its scripts) and room for a bigger project."""
    max_files, max_bytes = ((OWN_BUILD_FACTOR * MAX_FILES, OWN_BUILD_FACTOR * MAX_BYTES) if own_build
                            else (MAX_FILES, MAX_BYTES))
    root = source_folder.resolve()
    if not root.is_dir():
        raise BuildError(f"the source folder {source_folder} is not a folder")
    files: list[tuple[Path, Path]] = []
    total = 0
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if left_out(relative):
            continue
        if path.is_symlink():
            target = path.resolve()
            if not target.is_relative_to(root):
                raise BuildError(f"{relative.as_posix()} is a link to {target}, outside the source folder")
        if not path.is_file():
            continue
        files.append((path, relative))
        total += path.stat().st_size
        if len(files) > max_files:
            raise BuildError(f"the source folder holds more than {max_files} files (hidden and build* folders "
                             "left out): choose the folder of the code only")
        if total > max_bytes:
            raise BuildError(f"the source folder holds more than {max_bytes // (1024 * 1024)} MB: choose the folder of "
                             "the code only")
    hashes: dict[str, str] = {}
    for path, relative in files:
        if cancelled is not None and cancelled():
            raise Cancelled
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        if own_build:
            shutil.copymode(path, target)
        hashes[relative.as_posix()] = file_sha256(target)
    return hashes


def _check_expected(hashes: dict[str, str], expected: dict[str, str]) -> None:
    """:class:`BuildError` when the snapshot's files differ from ``expected``
    (``--expect-sources``, design section 12.1), naming the files."""
    if hashes == expected:
        return
    changed = sorted(p for p in hashes.keys() & expected.keys() if hashes[p] != expected[p])
    parts = [f"{what}: {', '.join(names[:5])}{' ...' if len(names) > 5 else ''}" for what, names in (
        ("changed", changed), ("new", sorted(hashes.keys() - expected.keys())),
        ("missing", sorted(expected.keys() - hashes.keys()))) if names]
    raise BuildError("the sources differ from the expected build record, so nothing is compiled (" + "; ".join(parts)
                     + ")")


def _add_files(destination: Path, files: Sequence[tuple[str, str]], hashes: dict[str, str]) -> None:
    """Write the app's own ``files`` into the snapshot and hash them."""
    for relative, text in files:
        if relative in hashes:
            raise BuildError(f"{relative} is in the source folder, but the app writes a file of that name: rename "
                             "or remove yours")
        target = destination / relative
        if not target.resolve().is_relative_to(destination.resolve()):
            raise BuildError(f"{relative} leaves the snapshot")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))
        hashes[relative] = file_sha256(target)


# ---- the key ------------------------------------------------------------------------------------------------

def compiler_identity(compiler: Compiler) -> dict:
    """The compiler as the key and the record name it: its command, family,
    version text, target and the executable's size and modification time."""
    try:
        info = Path(compiler.path).stat()
        stamp = [info.st_size, info.st_mtime_ns]
    except OSError:
        stamp = None
    return {"command": list(compiler.command), "name": compiler.name, "kind": compiler.kind, "version": compiler.version,
            "target": compiler.target, "version_text": compiler.version_text, "stamp": stamp}


def build_key(hashes: dict[str, str], spec: BuildSpec, compiler: Compiler) -> str:
    options = asdict(spec.options)
    if not options["word_bits"]:  # the computer's own word size: keys as before slice FIL-40
        del options["word_bits"]
    data = {"sources": hashes, "targets": [asdict(t) for t in spec.targets], "options": options,
            "interface": spec.interface, "compiler": compiler_identity(compiler), "format": RECORD_FORMAT}
    if spec.recipe is not None:
        data["own_build"] = asdict(spec.recipe)
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode("utf-8")).hexdigest()


# ---- the steps ----------------------------------------------------------------------------------------------

def _program_name(name: str) -> str:
    return name + ".exe" if sys.platform == "win32" else name


def _object_name(source: str, defines: Sequence[str], msvc: bool) -> str:
    """``<file name>.<10 hexadecimal digits>.o``: short, as MSVC's tools
    stop at 260 characters of path (decision FB-11); the digits tell apart
    files of one name in two folders and builds with other defines."""
    tag = hashlib.sha256("\0".join([source, *defines]).encode()).hexdigest()[:10]
    return f"{Path(source).stem[:40]}.{tag}" + (".obj" if msvc else ".o")


def folder_name(key: str) -> str:
    """A build's folder name: the first :data:`KEY_FOLDER_DIGITS` digits of
    its key (decision FB-11: MSVC's 260-character path limit). The record
    has the whole key, and reuse checks it."""
    return key[:KEY_FOLDER_DIGITS]


def _environment(compiler: Compiler) -> dict | None:
    if compiler.kind == "zig":
        return _compilers._zig_environment(None)
    return None  # the app's own


def _timeout(compiler: Compiler, limit: float) -> float:
    return max(limit, ZIG_TIMEOUT_S) if compiler.kind == "zig" else limit


def compile_command(compiler: Compiler, options: FlagOptions, source: str, obj: Path, include_roots: Sequence[Path],
                    defines: Sequence[str] = ()) -> list[str]:
    """One compile of ``source`` (relative to the snapshot) into ``obj``."""
    target = _compilers.zig_target(bits=options.word_bits) if compiler.kind == "zig" else None
    merged = FlagOptions(**{**asdict(options), "defines": tuple(options.defines) + tuple(defines)})
    flags = compile_flags(compiler.msvc_style, merged, include_roots, target)
    if compiler.msvc_style:
        return [*compiler.command, *flags, "/c", source, f"/Fo{obj}"]
    return [*compiler.command, *flags, "-c", source, "-o", str(obj)]


def link_command(compiler: Compiler, options: FlagOptions, objects: Sequence[Path], program: Path) -> list[str]:
    target = _compilers.zig_target(bits=options.word_bits) if compiler.kind == "zig" else None
    if compiler.msvc_style:
        return [*compiler.command, "/nologo", *[str(o) for o in objects], f"/Fe{program}",
                *link_flags(True, options)]
    return [*compiler.command, *[str(o) for o in objects], "-o", str(program), *link_flags(False, options, target)]


def _prune(builds_root: Path, keep: int, current: Path) -> None:
    """Keep the newest ``keep`` builds (by their record's time) and ``current``."""
    folders = [p for p in builds_root.iterdir() if p.is_dir() and (p / RECORD_NAME).is_file() and p != current]
    folders.sort(key=lambda p: (p / RECORD_NAME).stat().st_mtime, reverse=True)
    for old in folders[max(0, keep - 1):]:
        shutil.rmtree(old, ignore_errors=True)
    for stray in builds_root.glob("incoming-*"):
        if stray.is_dir() and time.time() - stray.stat().st_mtime > 3600.0:  # [s] a build that died an hour ago
            shutil.rmtree(stray, ignore_errors=True)


def read_record(folder: Path) -> dict | None:
    """The ``build.json`` of a build folder; None when it has none or it
    cannot be read."""
    try:
        data = json.loads((folder / RECORD_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def built_by_app(program: Path | str | None) -> bool:
    """``program`` is a program of a successful build of the app's own, in
    the app's data folder, with the SHA-256 its ``build.json`` records
    (slice FIL-08: such a program needs no "I trust this program" tick;
    decision FA8-5)."""
    if program is None:
        return False
    try:
        path = Path(program).resolve()
        root = _compilers.data_dir().resolve()
        if not path.is_file() or not path.is_relative_to(root):
            return False
        for folder in path.parents:
            if folder == root or not folder.is_relative_to(root):
                return False
            data = read_record(folder)
            if data is None:
                continue
            entries = data.get("programs", {}).values() if data.get("succeeded") else ()
            return any(isinstance(e, dict) and (folder / str(e.get("path", ""))).resolve() == path
                       and file_sha256(path) == e.get("sha256") for e in entries)
    except OSError:
        return False
    return False


def _reusable(folder: Path, key: str) -> dict | None:
    """The record of a successful build of ``key`` in ``folder`` whose
    programs still have the recorded SHA-256; else None."""
    data = read_record(folder)
    if data is None or not data.get("succeeded") or data.get("build_key") != key:
        return None
    for entry in data.get("programs", {}).values():
        path = folder / entry.get("path", "")
        if not path.is_file() or file_sha256(path) != entry.get("sha256"):
            return None
    return data


def _app_version() -> str:
    from .. import __version__

    return __version__


def build(spec: BuildSpec, compiler: Compiler, builds_root: Path, *,
          progress: Callable[[str, float], None] | None = None, cancelled: Callable[[], bool] | None = None,
          keep: int = KEEP_BUILDS, reuse: bool = True, expected_sources: dict[str, str] | None = None,
          run_commands: bool = False) -> BuildResult:
    """Build ``spec`` with ``compiler`` into ``builds_root/<key>/`` (see the
    module docstring). :class:`BuildError` when it cannot start,
    :class:`.compilers.Cancelled` on cancel; a compile or link that fails
    gives a result with ``error`` and the findings. A project's own build
    commands run only when the user has agreed to them (:class:`NotAgreed`) or, for this build alone, with ``run_commands``. Such a build is never
    reused: its commands can read files that no key covers."""
    start = time.perf_counter()
    say = progress or (lambda text, fraction: None)
    root = spec.source_folder.resolve()
    if spec.recipe is not None and not (run_commands or own_build.agreed(spec.recipe, root)):
        raise NotAgreed(spec.recipe, root)
    check(spec.options, root)
    for target in spec.targets:
        for folder in target.include_dirs:
            check(FlagOptions(include_dirs=(folder,)), root)
        for define in target.defines:
            check(FlagOptions(defines=(define,)), root)
    if not compiler.usable:
        raise BuildError(f"{compiler.name or compiler.path} did not pass the probe: choose another compiler in "
                         "Settings › Firmware")
    if spec.options.word_bits == 32 and compiler.msvc_style:
        raise BuildError(f"{compiler.name} builds no 32-bit program here: a 32-bit build needs zig, GCC or Clang")
    builds_root.mkdir(parents=True, exist_ok=True)
    if sys.platform != "win32":
        os.chmod(builds_root, stat.S_IRWXU)  # 0700 (design section 11.2)
    incoming = builds_root / f"incoming-{secrets.token_hex(6)}"
    try:
        say("Copying the sources into a snapshot", 0.0)
        hashes = snapshot(root, incoming / "src", cancelled, own_build=spec.recipe is not None)
        if expected_sources is not None:
            _check_expected(hashes, expected_sources)
        _add_files(incoming / "src", spec.extra_files, hashes)
        for target in spec.targets:
            for source in target.sources:
                if source not in hashes:
                    raise BuildError(f"{source} is not in the source folder (or is left out: hidden or in a build* "
                                     "folder)")
        key = build_key(hashes, spec, compiler)
        folder = builds_root / folder_name(key)
        if reuse and spec.recipe is None and (record := _reusable(folder, key)) is not None:
            shutil.rmtree(incoming, ignore_errors=True)
            os.utime(folder / RECORD_NAME)  # the newest, for pruning
            say("Reused the build of the same sources and flags", 1.0)
            programs = {name: folder / entry["path"] for name, entry in record["programs"].items()}
            findings = [diagnostics.Finding(**f) for f in record.get("findings", [])]
            return BuildResult(key, folder, programs, findings, record, reused=True,
                               seconds=time.perf_counter() - start)
        if folder.exists():
            shutil.rmtree(folder)
        incoming.rename(folder)
    except BaseException:
        shutil.rmtree(incoming, ignore_errors=True)
        raise
    steps = _compile_and_link if spec.recipe is None else _run_own_build
    result = steps(spec, compiler, folder, key, hashes, say, cancelled)
    result.seconds = time.perf_counter() - start
    result.record["seconds"] = round(result.seconds, 3)
    (folder / RECORD_NAME).write_text(json.dumps(result.record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    _prune(builds_root, keep, folder)
    return result


def _as_export(options: FlagOptions) -> FlagOptions:
    """The flags of the export's own project (:mod:`.export_build`)."""
    return replace(options, standard="gnu11", warnings="minimal", warnings_as_errors=False, defines=(), extra=())


def _plan(spec: BuildSpec, compiler: Compiler, folder: Path):
    """The compile jobs (``{(source, defines and folders): command}``,
    shared between targets) and each target's objects."""
    src, obj_dir = folder / "src", folder / "obj"
    jobs: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    target_objects: dict[str, list[Path]] = {}
    for target in spec.targets:
        include_roots = [src / d for d in target.include_dirs] + [src / d for d in spec.options.include_dirs]
        objects = []
        for source in target.sources:
            variant = target.defines + target.include_dirs
            obj = obj_dir / _object_name(source, variant, compiler.msvc_style)
            objects.append(obj)
            options = _as_export(spec.options) if spec.as_export and source.startswith(spec.as_export) else spec.options
            jobs.setdefault((source, variant),
                            compile_command(compiler, options, source, obj, include_roots, target.defines))
        target_objects[target.program] = objects
    return jobs, target_objects


def _compile_error(ran, generated: Sequence[str]) -> str:
    first = next((f for f in diagnostics.parse(ran.output, generated) if f.severity == "error"), None)
    if first is not None:
        return f"a compile failed: {diagnostics.note_text(first)}"
    lines = ran.output.strip().splitlines()
    return f"a compile failed: {lines[-1] if lines else 'no message'}"


def _compile_all(spec: BuildSpec, compiler: Compiler, folder: Path, jobs: dict, say: Callable[[str, float], None],
                 cancelled: Callable[[], bool] | None) -> tuple[list[diagnostics.Finding], str]:
    """Run the compiles in parallel: their findings and the first error ("" when all passed)."""
    env = _environment(compiler)
    findings: list[diagnostics.Finding] = []
    error = ""

    def compile_one(line: list[str]):
        return _compilers._run(line, timeout=_timeout(compiler, COMPILE_TIMEOUT_S), env=env, cwd=folder / "src",
                               cancelled=cancelled)

    workers = max(1, min(os.cpu_count() or 1, MAX_PARALLEL))
    say(f"Compiling {len(jobs)} files with {compiler.name}", 0.05)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [(key[0], pool.submit(compile_one, line)) for key, line in jobs.items()]
        try:
            for done, (source, future) in enumerate(futures, start=1):
                try:
                    ran = future.result()
                except subprocess.TimeoutExpired:
                    error = error or f"{source}: no answer in {COMPILE_TIMEOUT_S:.0f} s"
                    continue
                except OSError as exc:
                    error = error or f"the compiler cannot start: {exc.strerror or exc}"
                    continue
                say(f"Compiled {done} of {len(jobs)} files", 0.05 + 0.75 * done / len(jobs))
                findings += diagnostics.parse(ran.output, spec.generated)
                if ran.returncode != 0 and not error:
                    error = _compile_error(ran, spec.generated)
        except Cancelled:
            for _, future in futures:
                future.cancel()
            raise
    return findings, error


def _link_all(spec: BuildSpec, compiler: Compiler, folder: Path, target_objects: dict, commands: list,
              say: Callable[[str, float], None], cancelled: Callable[[], bool] | None):
    """Link each target into ``bin/``: the programs, the findings and the error ("" when all linked)."""
    env = _environment(compiler)
    programs: dict[str, Path] = {}
    findings: list[diagnostics.Finding] = []
    for index, target in enumerate(spec.targets):
        if cancelled is not None and cancelled():
            raise Cancelled
        program = folder / "bin" / _program_name(target.program)
        line = link_command(compiler, spec.options, target_objects[target.program], program)
        commands.append(line)
        say(f"Linking {target.program}", 0.8 + 0.15 * index / len(spec.targets))
        try:
            ran = _compilers._run(line, timeout=_timeout(compiler, LINK_TIMEOUT_S), env=env, cwd=folder / "src",
                                  cancelled=cancelled)
        except subprocess.TimeoutExpired:
            return programs, findings, f"linking {target.program}: no answer in {LINK_TIMEOUT_S:.0f} s"
        except OSError as exc:
            return programs, findings, f"the compiler cannot start: {exc.strerror or exc}"
        findings += diagnostics.parse(ran.output, spec.generated)
        if ran.returncode != 0 or not program.is_file():
            lines = ran.output.strip().splitlines()
            return programs, findings, f"linking {target.program} failed: {lines[-1] if lines else 'no message'}"
        programs[target.program] = program
    return programs, findings, _probe_all(spec, programs, say, cancelled)


def _probe_all(spec: BuildSpec, programs: dict[str, Path], say: Callable[[str, float], None],
               cancelled: Callable[[], bool] | None) -> str:
    """Start each program that names a probe; "" when all start, else the first that does not and why."""
    for target in spec.targets:
        if target.probe:
            say(f"Starting {target.program} {' '.join(target.probe)}", 0.97)
            why = _probe(programs[target.program], target.probe, cancelled)
            if why:
                return f"{target.program} was built but does not start: {why}"
    return ""


def _run_own_build(spec: BuildSpec, compiler: Compiler, folder: Path, key: str, hashes: dict[str, str],
                   say: Callable[[str, float], None], cancelled: Callable[[], bool] | None) -> BuildResult:
    """The project's own build commands in the snapshot (slice SW-20), and
    the program they make taken as the first target's."""
    recipe, src = spec.recipe, folder / "src"
    (folder / "bin").mkdir(exist_ok=True)
    env = own_build.environment(_environment(compiler), compiler, src, spec.generated[0].rstrip("/"))
    commands, output, error = [], "", ""
    for index, (text, arguments) in enumerate(zip(recipe.commands, recipe.arguments())):
        say(f"Running {text}", 0.05 + 0.85 * index / len(recipe.commands))
        commands.append(own_build.command_line(arguments, src, env))
        try:
            ran = _compilers._run(commands[-1], timeout=own_build.COMMAND_TIMEOUT_S, env=env, cwd=src,
                                  cancelled=cancelled)
        except subprocess.TimeoutExpired:
            error = f"{text}: no answer in {own_build.COMMAND_TIMEOUT_S:.0f} s"
            break
        except OSError as exc:
            error = f"{text}: cannot start: {exc.strerror or exc}"
            break
        output += f"$ {text}\n{ran.output}"
        if ran.returncode != 0:
            lines = ran.output.strip().splitlines()
            error = f"{text}: exit status {ran.returncode}: {lines[-1] if lines else 'no message'}"
            break
    programs: dict[str, Path] = {}
    if not error:
        made = own_build.made_program(recipe, src)
        if made is None:
            error = f"the build commands ran, but made no {recipe.program}"
        else:
            name = spec.targets[0].program
            programs[name] = folder / "bin" / _program_name(name)
            shutil.copy2(made, programs[name])
            error = _probe_all(spec, programs, say, cancelled)
    findings = diagnostics.parse(output, spec.generated)
    result = _result(spec, compiler, folder, key, hashes, commands, findings, programs, error)
    result.record["own_build"] = {**asdict(recipe), "output": output[-KEPT_OUTPUT:]}
    return result


def _compile_and_link(spec: BuildSpec, compiler: Compiler, folder: Path, key: str, hashes: dict[str, str],
                      say: Callable[[str, float], None], cancelled: Callable[[], bool] | None) -> BuildResult:
    (folder / "obj").mkdir(exist_ok=True)
    (folder / "bin").mkdir(exist_ok=True)
    jobs, target_objects = _plan(spec, compiler, folder)
    commands: list[list[str]] = list(jobs.values())
    findings, error = _compile_all(spec, compiler, folder, jobs, say, cancelled)
    programs: dict[str, Path] = {}
    if not error:
        programs, more, error = _link_all(spec, compiler, folder, target_objects, commands, say, cancelled)
        findings += more
    return _result(spec, compiler, folder, key, hashes, commands, findings, programs, error)


def _result(spec: BuildSpec, compiler: Compiler, folder: Path, key: str, hashes: dict[str, str],
            commands: list[list[str]], findings: list, programs: dict[str, Path], error: str) -> BuildResult:
    """The build's outcome with its record (``build.json``)."""
    if error:
        programs = {}
    record = {
        "format": RECORD_FORMAT,
        "build_key": key,
        "succeeded": not error,
        "error": error,
        "compiler": compiler_identity(compiler),
        "options": asdict(spec.options),
        "targets": [asdict(t) for t in spec.targets],
        "commands": commands,
        "findings": diagnostics.record(findings),
        "finding_counts": diagnostics.counts(findings),
        "sources": hashes,
        "source_folder": str(spec.source_folder.resolve()),
        "programs": {name: {"path": path.relative_to(folder).as_posix(), "sha256": file_sha256(path)}
                     for name, path in programs.items()},
        "interface": spec.interface,
        "built_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "app_version": _app_version(),
    }
    return BuildResult(key, folder, programs, findings, record, error=error)


def _probe(program: Path, arguments: Sequence[str], cancelled: Callable[[], bool] | None) -> str:
    """Start ``program`` with ``arguments``; "" when it exits with 0, else why."""
    try:
        ran = _compilers._run([str(program), *arguments], timeout=PROBE_TIMEOUT_S, cwd=program.parent,
                              cancelled=cancelled)
    except subprocess.TimeoutExpired:
        return f"no answer in {PROBE_TIMEOUT_S:.0f} s"
    except OSError as exc:
        return exc.strerror or str(exc)
    if ran.returncode != 0:
        last = ran.output.strip().splitlines()[-1] if ran.output.strip() else ""
        return f"it exited with status {ran.returncode}" + (f" ({last})" if last else "")
    return ""
