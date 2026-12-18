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
"""Evidence of a test process that crashes (SRelD K-44).

On the Windows CI job, pytest-xdist workers crash in native code in
different GUI tests, and the job keeps no faulthandler output: a worker's
standard error does not reach the log. When the environment variable
``SMS_CRASH_EVIDENCE_DIR`` names a folder, each pytest process (the xdist
controller and each worker) writes two files there, named by its xdist
worker id and process id (``gw0-1234``), so they match a crash dump of
that process:

* ``<worker>-<pid>.faulthandler.log``: faulthandler's output, the Python
  stack of every thread, when the process crashes; and Qt's fatal
  message with the Python stack of every thread when Qt ends the process
  (see below);
* ``<worker>-<pid>.order.log``: one line when each test starts and one
  when it ends. The last ``start`` line without its ``end`` names the
  test that was running when the process crashed; the lines before it
  give the order of the tests in that process.

**Qt's fatal errors.** Qt ends the process on a fatal error (``qFatal``,
for example "QThread: Destroyed while thread '' is still running", the
Linux crash of SRelD K-44). On Windows it does so with a fail-fast
(``__fastfail(FAST_FAIL_FATAL_APP_EXIT)``, exit code ``0xC0000409``),
which no exception handler sees: faulthandler writes nothing, and on the
hosted runner Windows Error Reporting keeps no dump. Qt's message, which
names the cause, goes to standard error, which pytest captures and loses
with the process. So each process installs a Qt message handler once
(:meth:`CrashEvidence.qt_message`): a fatal message is written to the
faulthandler file with the stacks of all threads before Qt ends the
process; every other message goes on to the handler before it, or as
Qt's own handler writes it (standard error). The handler is removed
when Python exits (:mod:`atexit`), before the interpreter is finalized.

**The report in the log.** The controller (``main``) notes each worker
that goes down with an error, with its exit code. At the end of the
session it prints a section "crash evidence (SRelD K-44)" with, for
each, the exit code and what it means, the last lines of the worker's
order file and its faulthandler file. So the CI log holds the evidence
even when the uploaded files cannot be read.

**The tests before a failure.** A test that fails only after some other
test ran in the same process (state one test leaves behind) is found by
the order of that process. For each failed test the controller prints,
at the end of the session, the tests that process ran before it
(section "tests before each failure", at most ``BEFORE_FAILURE``
of them), from the order files; xdist and ``--dist worksteal`` put the
tests in different processes on each run (decision CI-5).

**A native dump on Windows.** Windows Error Reporting keeps no dump on
the hosted runner (decision K44-3: not even of a deliberate fail-fast).
When ``SMS_PROCDUMP`` also names Sysinternals ProcDump, each process
attaches it to itself as a debugger (:func:`attach_procdump`): ProcDump
writes ``<worker>-<pid>.dmp`` when the process has an unhandled
exception or a fail-fast, which a debugger sees before the process
ends, whatever the runner does with Windows Error Reporting. The CI job
reads each dump with ``cdb`` into the log. ``python tests/crash_evidence.py
self-check`` checks that a deliberate fail-fast leaves a dump this way.

Without the variable nothing happens. The files change no test and no
result. ``tests/conftest.py`` registers the plugin (:func:`register`)."""

import atexit
import datetime
import faulthandler
import os
import sys
from pathlib import Path

import pytest

VARIABLE = "SMS_CRASH_EVIDENCE_DIR"
PROCDUMP_VARIABLE = "SMS_PROCDUMP"
ATTACH_TIMEOUT_S = 30.0  # [s] for ProcDump to attach
PLUGIN_NAME = "sms-crash-evidence"
FATAL_MARK = "Qt fatal error:"
ORDER_LINES = 12  # the order file's last lines in the report
BEFORE_FAILURE = 40  # at most this many tests before a failed test in the report
FAULT_LINES = 400  # at most this many lines of a faulthandler file in the report

# Exit codes of a crashed process and what they usually mean (Windows
# NTSTATUS values; on POSIX a negative code is the signal).
EXIT_CODES = {
    0xC0000409: "STATUS_STACK_BUFFER_OVERRUN: a fail-fast, as Qt's qFatal ends a process on Windows",
    0xC0000602: "STATUS_FAIL_FAST_EXCEPTION: a fail-fast",
    0x40000015: "STATUS_FATAL_APP_EXIT: TerminateProcess or abort()",
    0xC0000005: "STATUS_ACCESS_VIOLATION: a read or write of memory that is not there",
    0xC00000FD: "STATUS_STACK_OVERFLOW",
    0xC0000374: "STATUS_HEAP_CORRUPTION",
    3: "abort() in the Microsoft C runtime",
    -6: "SIGABRT: abort(), as Qt's qFatal ends a process on Linux",
    -11: "SIGSEGV: a segmentation fault",
}


def register(config) -> None:
    """Register the plugin with ``config`` when :data:`VARIABLE` names a
    folder (called from ``pytest_configure``)."""
    folder = os.environ.get(VARIABLE, "").strip()
    if folder and not config.pluginmanager.has_plugin(PLUGIN_NAME):
        worker = os.environ.get("PYTEST_XDIST_WORKER", "main")
        config.pluginmanager.register(CrashEvidence(Path(folder), worker, config), PLUGIN_NAME)


def _now() -> str:
    return datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def describe_exit_code(code: int | None) -> str:
    """``code`` in hexadecimal (Windows) or as a signal (POSIX), with
    what it usually means."""
    if code is None:
        return "unknown"
    if code < 0:
        return f"{code} ({EXIT_CODES.get(code, 'a signal')})"
    unsigned = code & 0xFFFFFFFF
    meaning = EXIT_CODES.get(unsigned)
    return f"0x{unsigned:08X}" + (f" ({meaning})" if meaning else "")


def _exit_code(node) -> int | None:
    """The exit code of the xdist worker ``node``'s process (execnet's
    popen gateway), waiting a moment for it to end; None if unknown."""
    popen = getattr(getattr(getattr(node, "gateway", None), "_io", None), "popen", None)
    if popen is None:
        return None
    try:
        return popen.wait(timeout=10)  # [s]
    except Exception:  # noqa: BLE001 - evidence only: never an error of the run
        return None


def attach_procdump(folder: Path, stem: str) -> str:
    """On Windows, with :data:`PROCDUMP_VARIABLE` naming ProcDump, attach
    it to this process: a minidump ``<folder>/<stem>.dmp`` (threads,
    modules and the stacks' memory) on an unhandled exception or a
    fail-fast. (ProcDump's ``-mp`` dump could not be read by cdb on the
    runner: "Reload failure, partially initialized target".)
    Waits until the debugger is attached. Returns what happened, for the
    order file; "" when not asked for."""
    exe = os.environ.get(PROCDUMP_VARIABLE, "").strip()
    if sys.platform != "win32" or not exe:
        return ""
    import ctypes
    import subprocess
    import time

    log = open(folder / f"{stem}.procdump.log", "ab")  # noqa: SIM115 - ProcDump's own output, while it runs
    try:
        subprocess.Popen(  # noqa: S603 - the CI job's own copy of ProcDump
            [exe, "-accepteula", "-mm", "-e", "-n", "1", str(os.getpid()), str(folder / f"{stem}.dmp")],
            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError as exc:
        return f"ProcDump not started: {exc}"
    finally:
        log.close()
    deadline = time.monotonic() + ATTACH_TIMEOUT_S
    while time.monotonic() < deadline:
        if ctypes.windll.kernel32.IsDebuggerPresent():
            return "ProcDump attached"
        time.sleep(0.05)  # [s]
    return f"ProcDump not attached after {ATTACH_TIMEOUT_S:.0f} s"


def self_check(folder: Path) -> int:
    """Crash a child process on purpose, with ProcDump attached as the
    suite's processes attach it, and check that it left a dump. 0 when
    it did; the CI job fails otherwise."""
    import subprocess

    folder.mkdir(parents=True, exist_ok=True)
    child = (
        "import os, sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import crash_evidence; "
        "print(crash_evidence.attach_procdump(Path(sys.argv[2]), 'self-check-' + str(os.getpid())), flush=True); "
        "import ctypes; ctypes.windll.kernel32.RaiseFailFastException(None, None, 0)")
    run = subprocess.run([sys.executable, "-c", child, str(Path(__file__).resolve().parent), str(folder)],
                         capture_output=True, text=True, timeout=300)  # [s]
    print(f"Deliberate fail-fast: exit code {describe_exit_code(run.returncode)}; {run.stdout.strip()}")
    import time

    for _ in range(60):  # ProcDump writes the dump, then exits
        dumps = sorted(folder.glob("self-check-*.dmp"))
        if dumps and not list(folder.glob("self-check-*.dmp.tmp")):
            break
        time.sleep(1)  # [s]
    for log in sorted(folder.glob("self-check-*.procdump.log")):
        print(read_procdump_log(log))
    if not dumps:
        print("No dump written: a crashed test worker would leave no native stack.")
        return 1
    print(f"Self-check dump written ({dumps[0].stat().st_size} bytes); deleted.")
    for path in folder.glob("self-check-*"):
        try:
            path.unlink()
        except OSError:  # ProcDump may still hold its log open a moment
            pass
    return 0


def read_procdump_log(path: Path) -> str:
    """ProcDump's output: its banner in ANSI, the rest in UTF-16 (when it
    writes to a file); the zero bytes of UTF-16 dropped."""
    text = path.read_bytes().replace(b"\x00", b"").decode("utf-8", errors="replace").replace("\ufffd", "")
    return "\n".join(line.rstrip() for line in text.replace("\r", "").splitlines() if line.strip())


def _tail(path: Path, lines: int) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return [f"({path.name} not read: {exc})"]
    return text[-lines:]


class CrashEvidence:
    """The two files of one pytest process."""

    def __init__(self, folder: Path, worker: str, config=None) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.folder, self.worker, self.config = folder, worker, config
        stem = f"{worker}-{os.getpid()}"
        # Line-buffered: each line goes to the operating system at once and
        # stays in the file when the process dies a moment later.
        self.order = open(folder / f"{stem}.order.log", "a", buffering=1, encoding="utf-8")  # noqa: SIM115
        self.faults = open(folder / f"{stem}.faulthandler.log", "a", buffering=1, encoding="utf-8")  # noqa: SIM115
        self.order.write(f"{_now()} process {os.getpid()} worker {worker}\n")
        attached = attach_procdump(folder, stem)
        if attached:
            self.order.write(f"{_now()} {attached}\n")
        self.crashed: list[tuple[str, int | None, object]] = []  # the controller's: (worker, exit code, error)
        self.failed: list[tuple[str, str]] = []  # the controller's: (worker, node ID) of each failed test
        self._previous_qt = None
        self._qt_installed = False

    def _enable(self) -> None:
        faulthandler.enable(file=self.faults, all_threads=True)

    # --- Qt's fatal errors -------------------------------------------------

    def install_qt_handler(self) -> bool:
        """Install :meth:`qt_message` as Qt's message handler, once per
        process, and remove it at exit. False without PySide6."""
        if self._qt_installed:
            return True
        try:
            from PySide6.QtCore import qInstallMessageHandler
        except ImportError:
            return False
        self._previous_qt = qInstallMessageHandler(self.qt_message)
        self._qt_installed = True
        atexit.register(self._remove_qt_handler)
        return True

    def _remove_qt_handler(self) -> None:
        # Qt may still log from its own threads after Python is finalized;
        # a Python handler then would crash. Back to the handler before
        # (Qt's own when that was None).
        if self._qt_installed:
            from PySide6.QtCore import qInstallMessageHandler

            qInstallMessageHandler(self._previous_qt)
            self._qt_installed = False

    def qt_message(self, mode, context, text) -> None:
        """Qt's message handler: a fatal message goes to the faulthandler
        file with every thread's Python stack (Qt ends the process when
        this returns); every message goes on as before."""
        from PySide6.QtCore import QtMsgType

        if mode == QtMsgType.QtFatalMsg:
            try:
                where = f"{context.file}:{context.line} {context.function}" if context.file else "no source location"
                self.faults.write(f"{_now()} {FATAL_MARK} {text} ({where})\n")
                self.faults.flush()
                faulthandler.dump_traceback(file=self.faults, all_threads=True)
                self.faults.flush()
                os.fsync(self.faults.fileno())
            except Exception:  # noqa: BLE001 - evidence only; Qt ends the process next
                pass
        if self._previous_qt is not None:
            self._previous_qt(mode, context, text)
            return
        try:
            from PySide6.QtCore import qFormatLogMessage

            os.write(2, (qFormatLogMessage(mode, context, text) + "\n").encode("utf-8", "replace"))
        except OSError:
            pass

    # --- pytest's hooks ----------------------------------------------------

    # pytest's faulthandler plugin enables faulthandler on standard error in
    # its pytest_configure; the session starts after every plugin is
    # configured, so this file replaces it.
    def pytest_sessionstart(self, session) -> None:
        self._enable()
        self.install_qt_handler()

    def pytest_runtest_logstart(self, nodeid, location) -> None:
        self.order.write(f"{_now()} start {nodeid}\n")

    def pytest_runtest_logfinish(self, nodeid, location) -> None:
        self.order.write(f"{_now()} end {nodeid}\n")

    def pytest_sessionfinish(self, session, exitstatus) -> None:
        self.order.write(f"{_now()} session finished, exit status {int(exitstatus)}\n")

    # After pytest's own faulthandler plugin disabled faulthandler: a crash
    # while the interpreter exits is written here too. The files stay open
    # until the process ends.
    @pytest.hookimpl(trylast=True)
    def pytest_unconfigure(self, config) -> None:
        self._enable()

    # The controller, with pytest-xdist: a worker that went down.
    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node, error) -> None:
        if not error:
            return
        worker = getattr(getattr(node, "gateway", None), "id", "?")
        code = _exit_code(node)
        self.crashed.append((worker, code, error))
        self.order.write(f"{_now()} worker {worker} down: {error}; exit code {describe_exit_code(code)}\n")

    def pytest_runtest_logreport(self, report) -> None:
        if report.failed and self.worker == "main":
            node = getattr(report, "node", None)  # xdist's worker that ran it; none without xdist
            worker = getattr(getattr(node, "gateway", None), "id", None) or "main"
            if (worker, report.nodeid) not in self.failed:
                self.failed.append((worker, report.nodeid))

    def tests_before(self, worker: str, nodeid: str) -> list[str]:
        """The tests that ``worker``'s process started before ``nodeid``,
        oldest first, at most ``BEFORE_FAILURE`` (from its order file)."""
        for order in sorted(self.folder.glob(f"{worker}-*.order.log")):
            started = [line.split(" start ", 1)[1] for line in _tail(order, 1 << 30) if " start " in line]
            if nodeid in started:
                index = len(started) - 1 - started[::-1].index(nodeid)
                return started[max(0, index - BEFORE_FAILURE):index]
        return []

    def failure_lines(self) -> list[str]:
        """The controller's report of the tests before each failed test."""
        lines: list[str] = []
        for worker, nodeid in self.failed:
            before = self.tests_before(worker, nodeid)
            lines.append(f"{nodeid} failed in worker {worker} after {len(before)} test(s) listed here, oldest first:")
            lines.extend(f"  {test}" for test in before)
        return lines

    def report_lines(self) -> list[str]:
        """The controller's report of the workers that went down."""
        lines: list[str] = []
        for worker, code, error in self.crashed:
            lines.append(f"worker {worker}: {error}; exit code {describe_exit_code(code)}")
            for order in sorted(self.folder.glob(f"{worker}-*.order.log")):
                lines.append(f"--- {order.name}, last {ORDER_LINES} lines")
                lines.extend(_tail(order, ORDER_LINES))
                faults = order.with_name(order.name.replace(".order.log", ".faulthandler.log"))
                text = _tail(faults, FAULT_LINES)
                lines.append(f"--- {faults.name}" + ("" if text else ": empty (no Python fault, no Qt fatal error)"))
                lines.extend(text)
                procdump = order.with_name(order.name.replace(".order.log", ".procdump.log"))
                if procdump.is_file():
                    lines.extend(f"ProcDump: {line}" for line in read_procdump_log(procdump).splitlines()
                                 if "Unhandled:" in line or "Dump 1 initiated" in line or "Dump 1 complete" in line)
                for dump in sorted(order.parent.glob(order.name.replace(".order.log", "*.dmp"))):
                    lines.append(f"--- {dump.name}: {dump.stat().st_size} bytes (its native stacks: the next step)")
        return lines

    def pytest_terminal_summary(self, terminalreporter) -> None:
        for title, lines in (("tests before each failure", self.failure_lines()),
                             ("crash evidence (SRelD K-44)", self.report_lines())):
            if lines:
                terminalreporter.section(title, sep="=")
                for line in lines:
                    terminalreporter.write_line(line)
        sys.stdout.flush()


if __name__ == "__main__":
    if sys.argv[1:2] == ["self-check"] and len(sys.argv) == 3:
        sys.exit(self_check(Path(sys.argv[2])))
    sys.exit("usage: python tests/crash_evidence.py self-check <folder>")
