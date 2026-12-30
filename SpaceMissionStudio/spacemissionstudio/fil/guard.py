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
"""The process guard of firmware in the loop (slice FIL-07, decision
FIL-12; design ``docs/developer/firmware-in-the-loop-design.md``
sections 6 and 12.2).

User code runs only in its own process (decision FIL-2). This module
starts that process and holds it in what this computer allows, with no
administrator rights and no new dependency:

* **Limits.** On Linux and macOS the program sets them on itself, in the
  generated harness, before any user code runs (``fsw_guard.h`` reads
  :data:`LIMITS_VARIABLE`): the address space, the processor time, the
  open files, no core file. On Windows the program starts suspended, goes
  into a Job Object with a memory limit, a processor time limit and "kill
  on job close", and only then runs: it ends with the app, even after a
  crash of the app.
* **A clean environment.** Only the session token, ``PATH`` to the
  system folders, the run folder as ``TMPDIR`` (``TEMP``, ``TMP``) and
  ``LANG`` (with ``SystemRoot`` on Windows). Nothing else of the app's
  environment, such as tokens or keys, reaches the program.
* **No network, where the kernel allows it.** On Linux the program
  starts in a new user and network namespace (``unshare``). The guard
  probes once whether that works; some systems refuse it (Ubuntu 24.04
  restricts such namespaces by default).
* **Output.** Standard output and error go to a log in the run folder
  through a thread. Past :attr:`Limits.output_bytes` the guard stops the
  program; only the last :data:`LOG_TAIL` characters go into a report.
* **Time.** :meth:`Guarded.wait` stops a program that does not end in
  time.

:attr:`Guarded.measures` lists what was in force, in words for the
report (the hard rule: never claim what was not measured). The file
system is never restricted, and the list says so.
"""

from __future__ import annotations

import os
import shutil
import subprocess  # noqa: S404 -- user programs run as a fixed argument list, never through a shell
import sys
import tempfile
import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from .compilers import data_dir

LIMITS_VARIABLE = "SMS_FIL_LIMITS"  # read by fsw_guard.h
DEFAULT_MEMORY_BYTES = 1024 ** 3  # [B] 1 GiB (design section 12.2)
DEFAULT_OPEN_FILES = 64
DEFAULT_OUTPUT_BYTES = 16 * 1024 ** 2  # [B]
LOG_TAIL = 4000  # characters of output kept for a report (as the SIL runner keeps)
LOG_NAME = "program.log"
_CHUNK = 65536  # [B]
_POSIX_PATH = "/usr/local/bin:/usr/bin:/bin"


@dataclass(frozen=True)
class Limits:
    """What the guard holds a program to. ``cpu_s``: processor time [s]
    (None: no limit); ``wall_s``: the time :meth:`Guarded.wait` waits by
    default [s] (None: no limit); ``network``: ``"block"`` (a namespace
    when the kernel allows it) or ``"allow"``."""

    memory_bytes: int | None = DEFAULT_MEMORY_BYTES
    cpu_s: int | None = None
    open_files: int | None = DEFAULT_OPEN_FILES
    output_bytes: int = DEFAULT_OUTPUT_BYTES
    wall_s: float | None = None
    network: str = "block"


def limits_variable(limits: Limits) -> str:
    """The value of :data:`LIMITS_VARIABLE` for ``limits``: the parts
    ``as``, ``cpu`` and ``nofile`` that are set, joined by ``;``."""
    parts = []
    if limits.memory_bytes:
        parts.append(f"as={int(limits.memory_bytes)}")
    if limits.cpu_s:
        parts.append(f"cpu={int(limits.cpu_s)}")
    if limits.open_files:
        parts.append(f"nofile={int(limits.open_files)}")
    return ";".join(parts)


def _size_text(size: int) -> str:
    for unit, scale in (("GiB", 1024 ** 3), ("MiB", 1024 ** 2), ("KiB", 1024)):
        if size >= scale and size % scale == 0:
            return f"{size // scale} {unit}"
    return f"{size} B"


def clean_environment(run_dir: Path, extra: Mapping[str, str] | None = None,
                      environ: Mapping[str, str] | None = None) -> dict[str, str]:
    """The program's whole environment (design section 12.2): ``PATH`` to
    the system folders, the run folder as the temporary folder, ``LANG``,
    and ``extra`` (such as the session token)."""
    source = os.environ if environ is None else environ
    env = {"TMPDIR": str(run_dir), "TEMP": str(run_dir), "TMP": str(run_dir), "LANG": source.get("LANG", "C.UTF-8")}
    if sys.platform == "win32":
        root = source.get("SystemRoot", r"C:\Windows")
        env["SystemRoot"] = root
        env["PATH"] = f"{root}\\System32;{root}"
    else:
        env["PATH"] = _POSIX_PATH
    env.update(extra or {})
    return env


_NAMESPACE: list[str] | None | bool = False  # False: not probed yet


def network_namespace_command() -> list[str] | None:
    """The command prefix that starts a program in a new user and network
    namespace (``["/usr/bin/unshare", "--user", "--net", "--"]``), or None
    when this system does not allow it. Probed once per process."""
    global _NAMESPACE
    if _NAMESPACE is False:
        _NAMESPACE = _probe_namespace()
    return _NAMESPACE  # type: ignore[return-value]


def _probe_namespace() -> list[str] | None:
    if not sys.platform.startswith("linux"):
        return None
    unshare = shutil.which("unshare", path=_POSIX_PATH)
    true = shutil.which("true", path=_POSIX_PATH)
    if unshare is None or true is None:
        return None
    command = [unshare, "--user", "--net", "--"]
    try:
        done = subprocess.run(command + [true], stdin=subprocess.DEVNULL,  # noqa: S603 -- fixed system programs
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10.0, check=False)  # [s]
    except (OSError, subprocess.TimeoutExpired):
        return None
    return command if done.returncode == 0 else None


def runs_dir() -> Path:
    """Where the guard's run folders go: ``~/.spacemissionstudio/fil/runs``."""
    return data_dir() / "runs"


def new_run_dir(parent: Path | None = None) -> Path:
    """A new, empty run folder (mode 0700 on Linux and macOS)."""
    root = runs_dir() if parent is None else Path(parent)
    root.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="run-", dir=root))


class DeviceError(RuntimeError):
    """A device's firmware failed; the text says how, and why it ended (:mod:`.device_bridge`)."""


class GuardError(OSError):
    """The program could not be started under the guard."""


class Guarded:
    """One user program under the guard. ``argv`` is the program and its
    arguments (no shell); ``extra_env`` joins the clean environment;
    ``popen_options`` come from the link (:meth:`..sil.transport.PipeLink.popen_options`)."""

    def __init__(self, argv: Sequence[str], run_dir: Path, limits: Limits | None = None,
                 extra_env: Mapping[str, str] | None = None, popen_options: Mapping | None = None):
        self.limits = limits = Limits() if limits is None else limits
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.run_dir / LOG_NAME
        self.measures: list[str] = []
        self.stopped_reason = ""  # why the guard stopped the program, if it did
        self.stopped_by_caller = False
        self._tail = bytearray()
        self._written = 0
        self._lock = threading.Lock()
        self._job = None
        env = clean_environment(self.run_dir, extra_env)
        command = list(argv)
        options = dict(popen_options or {})
        windows = sys.platform == "win32"
        if not windows:
            variable = limits_variable(limits)
            if variable:
                env[LIMITS_VARIABLE] = variable
            options["start_new_session"] = True
            if limits.network == "block":
                prefix = network_namespace_command()
                if prefix:
                    command = prefix + command
        else:
            options["creationflags"] = (options.get("creationflags", 0) | 0x00000004  # CREATE_SUSPENDED
                                        | subprocess.CREATE_NEW_PROCESS_GROUP
                                        | getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._log = self.log_path.open("wb")
        try:
            self.process = subprocess.Popen(command, cwd=str(self.run_dir), env=env,  # noqa: S603
                                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, **options)
        except OSError as exc:
            self._log.close()
            raise GuardError(f"could not start {Path(argv[0]).name}: {exc}") from exc
        if windows:
            try:
                self._job = _windows_job(self.process, limits)
            except OSError as exc:
                self.process.kill()
                self.process.wait(timeout=10.0)  # [s]
                self._log.close()
                raise GuardError(f"could not put {Path(argv[0]).name} in a Job Object: {exc}") from exc
        self._reader = threading.Thread(target=self._read_output, name="fil-guard-output", daemon=True)
        self._reader.start()
        self.measures = self._describe(command != list(argv))

    def _describe(self, namespaced: bool) -> list[str]:
        limits, windows = self.limits, sys.platform == "win32"
        how = "Job Object" if windows else "resource limit"
        measures = ["Process: own process and process group" + (", in a Job Object that ends with the app"
                                                                 if windows else "")]
        if limits.memory_bytes:
            measures.append(f"Memory limit: {_size_text(int(limits.memory_bytes))} ({how})")
        if limits.cpu_s:
            measures.append(f"Processor time limit: {int(limits.cpu_s)} s ({how})")
        if limits.open_files and not windows:
            measures.append(f"Open files: at most {int(limits.open_files)}")
        measures.append(f"Output: at most {_size_text(limits.output_bytes)}, then stopped")
        measures.append("Environment: cleaned (system PATH, run folder as temporary folder, session token)")
        if namespaced:
            measures.append("Network: blocked (own network namespace)")
        elif limits.network == "block":
            measures.append("Network: not blocked (this system allows no network namespace)" if not windows
                            else "Network: not blocked (Windows has no per-process block without administrator rights)")
        else:
            measures.append("Network: not blocked (not asked for)")
        measures.append("File system: not restricted")
        return measures

    # ---------------------------------------------------------------- output
    def _read_output(self) -> None:
        stream = self.process.stdout
        while True:
            try:
                chunk = stream.read1(_CHUNK) if hasattr(stream, "read1") else stream.read(_CHUNK)
            except (OSError, ValueError):
                chunk = b""
            if not chunk:
                break
            with self._lock:
                room = self.limits.output_bytes - self._written
                if room > 0:
                    self._log.write(chunk[:room])
                    self._log.flush()
                self._written += len(chunk)
                self._tail += chunk
                del self._tail[:-4 * LOG_TAIL]
                over = self._written > self.limits.output_bytes and not self.stopped_reason
                if over:
                    self.stopped_reason = (f"wrote more than {_size_text(self.limits.output_bytes)} of output; "
                                           "the guard stopped it")
            if over:
                self._stop_tree()
        try:
            stream.close()
        except OSError:
            pass

    def log_tail(self) -> str:
        """The last :data:`LOG_TAIL` characters of the program's output."""
        with self._lock:
            return bytes(self._tail).decode("utf-8", "replace")[-LOG_TAIL:]

    @property
    def output_bytes(self) -> int:
        """Bytes the program wrote so far (also past the limit)."""
        with self._lock:
            return self._written

    # ---------------------------------------------------------------- life
    @property
    def pid(self) -> int:
        return self.process.pid

    def poll(self) -> int | None:
        return self.process.poll()

    def wait(self, timeout_s: float | None = -1.0) -> int | None:
        """The exit status. Waits ``timeout_s`` (default
        :attr:`Limits.wall_s`; None: for ever); a program still running
        then is stopped, with the reason in :attr:`stopped_reason`."""
        limit = self.limits.wall_s if timeout_s == -1.0 else timeout_s
        try:
            code = self.process.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            if not self.stopped_reason:
                self.stopped_reason = f"did not end within {limit:g} s; the guard stopped it"
            self._stop_tree()
            code = self.process.wait(timeout=10.0)  # [s]
        self._reader.join(timeout=10.0)  # [s]
        return code

    def stop(self) -> None:
        """Stops the program (the caller's choice, not a failure of it)."""
        if self.process.poll() is None:
            self.stopped_by_caller = True
            self._stop_tree()
            self.process.wait(timeout=10.0)  # [s]
        self._reader.join(timeout=10.0)  # [s]

    def _stop_tree(self) -> None:
        if self.process.poll() is not None:
            return
        try:
            if sys.platform == "win32":
                if self._job is not None:
                    _terminate_job(self._job)
            else:
                import signal

                os.killpg(self.process.pid, signal.SIGKILL)
        except OSError:
            pass
        try:
            self.process.kill()
        except OSError:
            pass

    def exit_reason(self) -> str | None:
        """Why the program ended, in words, with its last line of output;
        None while it runs."""
        from ..sil.runner import describe_exit_status

        code = self.process.poll()
        if code is None:
            return None
        if self.stopped_reason:
            return f"the program {self.stopped_reason}"
        if self.stopped_by_caller:
            return "stopped at the end of the run"
        lines = self.log_tail().strip().splitlines()
        last = f" ({lines[-1]})" if lines else ""
        text = describe_exit_status(code)
        reason = f"the program exited with status {code}{last}" if text == f"status {code}" else \
            f"the program ended with {text}{last}"
        if self.limits.memory_bytes and _may_be_memory(code):
            reason += f"; the memory limit was {_size_text(int(self.limits.memory_bytes))}, " \
                      "and an allocation over it fails"
        return reason

    def close(self) -> None:
        """Stops the program if it still runs, closes the log and the job."""
        self.stop()
        with self._lock:
            self._log.close()
        if self._job is not None:
            _close_handle(self._job)
            self._job = None


# A crash that a failed allocation can cause: SIGSEGV, SIGBUS, SIGABRT, SIGKILL (POSIX); an access violation,
# abort()'s stack buffer overrun, out of memory (Windows).
_MEMORY_SIGNALS = (11, 7, 10, 6, 9)
_MEMORY_STATUS = (0xC0000005, 0xC0000409, 0xC0000017)


def _may_be_memory(code: int) -> bool:
    if sys.platform == "win32":
        return (code & 0xFFFFFFFF) in _MEMORY_STATUS
    return code < 0 and -code in _MEMORY_SIGNALS


# ---------------------------------------------------------------- Windows
def _kernel32():
    import ctypes

    return ctypes.WinDLL("kernel32", use_last_error=True)


def _windows_job(process: subprocess.Popen, limits: Limits):
    """A Job Object with the limits, the suspended ``process`` in it, then
    resumed. The job handle (its last handle closes the job and ends the
    program: "kill on job close")."""
    import ctypes
    from ctypes import wintypes

    class IoCounters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in
                    ("ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                     "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", IoCounters),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    kernel32 = _kernel32()
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    kernel32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    kernel32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    info = Extended()
    flags = 0x00002000 | 0x00000400  # KILL_ON_JOB_CLOSE, DIE_ON_UNHANDLED_EXCEPTION (no error dialog)
    if limits.memory_bytes:
        flags |= 0x00000100  # PROCESS_MEMORY
        info.ProcessMemoryLimit = int(limits.memory_bytes)
    if limits.cpu_s:
        flags |= 0x00000002  # PROCESS_TIME
        info.BasicLimitInformation.PerProcessUserTimeLimit = int(limits.cpu_s) * 10_000_000  # [100 ns]
    info.BasicLimitInformation.LimitFlags = flags
    try:
        if not kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not kernel32.AssignProcessToJobObject(job, int(process._handle)):  # noqa: SLF001 -- Popen's handle
            raise ctypes.WinError(ctypes.get_last_error())
    except OSError:
        _close_handle(job)
        raise
    ntdll = ctypes.WinDLL("ntdll")
    ntdll.NtResumeProcess.argtypes = (wintypes.HANDLE,)
    if ntdll.NtResumeProcess(int(process._handle)) != 0:  # noqa: SLF001
        _close_handle(job)
        raise OSError("could not resume the program")
    return job


def _terminate_job(job) -> None:
    from ctypes import wintypes

    kernel32 = _kernel32()
    kernel32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
    kernel32.TerminateJobObject(job, 1)


def _close_handle(handle) -> None:
    from ctypes import wintypes

    kernel32 = _kernel32()
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle(handle)
