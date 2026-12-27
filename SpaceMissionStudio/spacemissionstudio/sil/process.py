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

"""The external flight software as a process of a SIL run: started with the
session token, its output kept, its end put into words, and stopped."""

from __future__ import annotations

import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from .contract import SESSION_VARIABLE, SilError
from .debug import without_debug
from .program import is_python, program_command

_LOG_TAIL = 4000  # characters of the program's output kept in the report

# Signals a crashed program most often dies of, in words an engineer looks up less often than the number.
_SIGNAL_WORDS = {"SIGSEGV": "segmentation fault", "SIGHUP": "hang-up", "SIGQUIT": "quit", "SIGALRM": "alarm", "SIGABRT": "abort (a failed assert or abort())",
                 "SIGFPE": "arithmetic exception", "SIGILL": "illegal instruction", "SIGBUS": "bus error",
                 "SIGKILL": "killed", "SIGTERM": "terminated", "SIGTRAP": "trace or breakpoint trap",
                 "SIGINT": "interrupted", "SIGPIPE": "broken pipe", "SIGSYS": "bad system call",
                 "SIGXCPU": "processor time limit exceeded", "SIGXFSZ": "file size limit exceeded"}
# Signal numbers that Linux and macOS share (POSIX); others are read from this system's signal module.
_POSIX_SIGNALS = {1: "SIGHUP", 2: "SIGINT", 3: "SIGQUIT", 4: "SIGILL", 5: "SIGTRAP", 6: "SIGABRT", 8: "SIGFPE",
                  9: "SIGKILL", 11: "SIGSEGV", 13: "SIGPIPE", 14: "SIGALRM", 15: "SIGTERM"}


def _signal_name(number: int, platform: str) -> str | None:
    if number in _POSIX_SIGNALS:
        return _POSIX_SIGNALS[number]
    if platform != sys.platform:
        return None
    try:
        return signal.Signals(number).name
    except ValueError:
        return None


# Windows exception codes a crashed program exits with (NTSTATUS).
_WINDOWS_STATUS = {0xC0000005: "access violation", 0xC00000FD: "stack overflow",
                   0xC0000094: "integer division by zero", 0xC000001D: "illegal instruction",
                   0xC0000409: "stack buffer overrun (a failed security check or abort())",
                   0xC0000374: "heap corruption", 0xC000008E: "floating-point division by zero",
                   0xC0000096: "privileged instruction", 0x80000003: "breakpoint",
                   0xC0000135: "a DLL was not found", 0xC0000139: "an entry point was not found in a DLL",
                   0xC000013A: "stopped by Ctrl+C", 0xC0000017: "out of memory",
                   # ERROR_NOT_ENOUGH_QUOTA or STATUS_QUOTA_EXCEEDED: the exit status of a process past its
                   # Job Object's time limit (FIL-07); Windows gives either one
                   0x00000718: "processor time limit exceeded (the Job Object's limit)",
                   0xC0000044: "processor time limit exceeded (the Job Object's limit)"}


def describe_exit_status(code: int | None, platform: str = sys.platform) -> str:
    """An exit status in words: "status 3", "segmentation fault (SIGSEGV,
    signal 11)" for -11 on POSIX, "access violation (0xC0000005)" on
    Windows; "" for None (FSW-UX-08: a crash said "status -11" only)."""
    if code is None:
        return ""
    if platform == "win32":
        unsigned = code & 0xFFFFFFFF
        if unsigned in _WINDOWS_STATUS:
            return f"{_WINDOWS_STATUS[unsigned]} (0x{unsigned:08X})"
        return f"status {code}" if unsigned < 0x80000000 else f"status 0x{unsigned:08X}"
    if code < 0:
        name = _signal_name(-code, platform)
        if name is None:
            return f"signal {-code}"
        return f"{_SIGNAL_WORDS.get(name, name)} ({name}, signal {-code})"
    if 128 < code < 128 + 65:  # a shell (or a wrapper) reports its child's signal N as status 128 + N
        name = _signal_name(code - 128, platform)
        if name is None:
            return f"status {code}"
        return f"status {code} (how a shell reports {_SIGNAL_WORDS.get(name, name)}, {name}, in a program it ran)"
    return f"status {code}"


def attach_hint(pid: int, wrapper: list[str] | None = None, platform: str = sys.platform,
                ptrace_scope: str | None = None) -> str:
    """What debug mode tells the engineer once the program runs: its
    process id and how to attach a debugger to it (FSW-UX-16)."""
    if wrapper:
        return (f"debug mode: the flight software runs through {shlex.join(wrapper)} as process {pid}; no time "
                "limits")
    return f"debug mode: the flight software is process {pid}; attach with: {attach_command(pid, platform, ptrace_scope)}. " \
        "No time limits."


def attach_command(pid: int, platform: str = sys.platform, ptrace_scope: str | None = None) -> str:
    """The command (or the place) that attaches a debugger to process
    ``pid`` on ``platform`` (FSW-UX-16)."""
    if platform == "win32":
        attach = f"Visual Studio (Debug > Attach to Process), or windbg -p {pid}"
    elif platform == "darwin":
        attach = f"lldb -p {pid}"
    else:
        if ptrace_scope is None:
            try:
                ptrace_scope = Path("/proc/sys/kernel/yama/ptrace_scope").read_text().strip()
            except OSError:
                ptrace_scope = "0"
        attach = f"gdb -p {pid}" if ptrace_scope in ("", "0") else \
            f"sudo gdb -p {pid} (this system lets only root attach: kernel.yama.ptrace_scope is {ptrace_scope})"
    return attach



def check_binary(path) -> Path:
    """The program as an absolute path, or :class:`SilError` saying why it
    cannot be run."""
    binary = Path(path).expanduser()
    if not binary.is_file():
        raise SilError(f"{binary} is not a file")
    if sys.platform != "win32" and not is_python(binary) and not os.access(binary, os.X_OK):
        raise SilError(f"{binary} is not executable")
    return binary.resolve()


class Program:
    """The external flight software as a child process. Its whole output
    goes to ``log_path`` (a temporary file unless one is given), except
    with a wrapper, which gets this process's terminal."""

    def __init__(self, binary: Path, address: str, token: str, wrapper: list[str] | None = None,
                 log_path: str | None = None, popen_options: dict | None = None):
        self.wrapper = list(wrapper or [])
        self.stopped_by_us = False  # killed at the end: its exit status is ours, not the program's
        self._temporary = None
        self._log = None
        self.log_path: Path | None = None
        if not self.wrapper:
            if log_path:
                self.log_path = Path(log_path)
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
            else:
                self._temporary = Path(tempfile.mkdtemp(prefix="sms-sil-log-"))
                self.log_path = self._temporary / "fsw.log"
            self._log = self.log_path.open("wb")
        env = dict(os.environ)
        env[SESSION_VARIABLE] = token
        output = {} if self.wrapper else {"stdin": subprocess.DEVNULL, "stdout": self._log, "stderr": subprocess.STDOUT}
        # No shell; the path the user confirmed with two fixed arguments, after the wrapper the user typed.
        self.process = subprocess.Popen(self.wrapper + [*program_command(binary), "sil", address],  # noqa: S603
                                        cwd=str(binary.parent), env=env, **output, **(popen_options or {}))

    @property
    def pid(self) -> int:
        return self.process.pid

    def exit_status(self, wait_s: float = 0.0) -> int | None:
        """The exit status, waiting at most ``wait_s`` for it; None while it runs."""
        code = self.process.poll()
        if code is None and wait_s > 0.0:
            try:
                code = self.process.wait(timeout=wait_s)
            except subprocess.TimeoutExpired:
                return None
        return code

    def exit_reason(self, wait_s: float = 0.0) -> str | None:
        """Why the program ended, with its last line of output; None while
        it runs. ``wait_s``: wait that long for it to end (a closed link is
        often seen just before the exit)."""
        code = self.exit_status(wait_s)
        if code is None:
            return None
        tail = self.log_tail().strip().splitlines()
        last = f" ({tail[-1]})" if tail else ""
        text = describe_exit_status(code)
        who = f"the wrapper {Path(self.wrapper[0]).name}" if self.wrapper else "the program"
        if text == f"status {code}":
            return f"{who} exited with status {code}{last}"
        return f"{who} ended with {text}{last}"

    def log_tail(self) -> str:
        if self._log is None:
            return ""
        try:
            self._log.flush()
            with self.log_path.open("rb") as handle:
                handle.seek(0, os.SEEK_END)
                handle.seek(max(0, handle.tell() - 4 * _LOG_TAIL))
                data = handle.read()
        except (OSError, ValueError):
            return ""
        return without_debug(data.decode("utf-8", "replace"))[-_LOG_TAIL:]  # debug lines are plotted (SW-12)

    def stop(self, wait_s: float | None, should_cancel: Callable[[], bool] | None = None) -> None:
        """Waits ``wait_s`` (None: until it exits or ``should_cancel``) for
        the program to exit, then kills it."""
        end = None if wait_s is None else time.perf_counter() + wait_s
        while self.process.poll() is None:
            remaining = 0.2 if end is None else min(0.2, end - time.perf_counter())
            if remaining <= 0.0 or (should_cancel is not None and should_cancel()):
                self.stopped_by_us = True
                self.process.kill()
                self.process.wait(timeout=5.0)
                return
            try:
                self.process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                pass

    def close(self, keep_log: bool) -> str:
        """Closes the output file; deletes a temporary one unless
        ``keep_log``. The path of the output kept, else ""."""
        if self._log is not None:
            self._log.close()
        if self._temporary is not None and not keep_log:
            shutil.rmtree(self._temporary, ignore_errors=True)
            return ""
        return str(self.log_path) if self.log_path is not None else ""
