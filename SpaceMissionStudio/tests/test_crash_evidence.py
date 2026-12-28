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
"""The crash-evidence plugin of the test suite (``tests/crash_evidence.py``,
SRelD K-44): with ``SMS_CRASH_EVIDENCE_DIR`` set, each pytest process
writes the order of its tests and, when it crashes, faulthandler's output
to files of its own; without it, nothing. Each test runs pytest in a
child process on a few small tests, as CI runs the suite."""

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

import crash_evidence

_TESTS_DIR = Path(__file__).resolve().parent

_CONFTEST = """
import crash_evidence


def pytest_configure(config):
    crash_evidence.register(config)
"""

_PASSING = """
import faulthandler


def test_one():
    assert faulthandler.is_enabled()


def test_two():
    pass


def test_three():
    pass
"""

_QT_FATAL = """
def test_before():
    pass


def test_qt_ends_the_process():
    import threading

    import shiboken6
    from PySide6.QtCore import QThread

    gate, entered = threading.Event(), threading.Event()

    class Busy(QThread):
        def run(self):
            entered.set()
            gate.wait(60)

    thread = Busy()
    thread.setObjectName("probe")
    thread.start()
    assert entered.wait(30)
    # The running thread destroyed: Qt's fatal error, as in K-44. Not
    # "del thread": once run() has started, its frame holds the wrapper,
    # so a del destroyed the thread only when it came before run() did
    # (a race; the probe then passed, CI 2026-12-12).
    shiboken6.delete(thread)
"""

_QT_WARNING = """
def test_a_warning_still_reaches_standard_error(capfd):
    from PySide6.QtCore import qWarning

    qWarning("a plain Qt warning")
    assert "a plain Qt warning" in capfd.readouterr().err
"""

_CRASHING = """
import faulthandler


def test_before():
    pass


def test_crashes():
    faulthandler._sigsegv()
"""


def _no_core_dump() -> None:  # pragma: no cover - runs in the child before exec
    import resource

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _pytest(folder: Path, tests: str, *args: str, evidence: Path | None) -> subprocess.CompletedProcess:
    (folder / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")  # the rootdir: not the suite's settings
    (folder / "conftest.py").write_text(textwrap.dedent(_CONFTEST), encoding="utf-8")
    (folder / "test_small.py").write_text(textwrap.dedent(tests), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in (crash_evidence.VARIABLE, "PYTEST_XDIST_WORKER",
                                                             "PYTEST_ADDOPTS", "COV_CORE_SOURCE")}
    env["PYTHONPATH"] = os.pathsep.join([str(_TESTS_DIR), env.get("PYTHONPATH", "")])
    if evidence is not None:
        env[crash_evidence.VARIABLE] = str(evidence)
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args, "test_small.py"],
        cwd=folder, env=env, capture_output=True, text=True, timeout=300,  # [s]
        preexec_fn=None if sys.platform == "win32" else _no_core_dump)


def _summary(run: subprocess.CompletedProcess) -> str:
    return run.stdout.strip().splitlines()[-1].split(" in ")[0]


def test_each_worker_writes_the_order_of_its_tests_and_no_result_changes(tmp_path):
    """Two xdist workers each write their tests' start and end lines, and
    a faulthandler file; the controller writes its own pair. The run's
    outcome is the same as without the plugin."""
    evidence = tmp_path / "evidence"
    with_files = _pytest(tmp_path, _PASSING, "-n", "2", evidence=evidence)
    without = _pytest(tmp_path, _PASSING, "-n", "2", evidence=None)
    assert with_files.returncode == without.returncode == 0, with_files.stdout + with_files.stderr
    assert _summary(with_files) == _summary(without) == "3 passed"
    orders = sorted(evidence.glob("*.order.log"))
    workers = sorted(p.name.split("-")[0] for p in orders)
    assert workers == ["gw0", "gw1", "main"]
    for order in orders:
        assert (evidence / order.name.replace(".order.log", ".faulthandler.log")).is_file()
        assert order.name.split("-")[1].split(".")[0].isdigit()  # the process id
    lines = [line.split(" ", 1)[1] for p in orders for line in p.read_text(encoding="utf-8").splitlines()]
    for name in ("test_one", "test_two", "test_three"):
        assert f"start test_small.py::{name}" in lines
        assert f"end test_small.py::{name}" in lines


_ORDER_DEPENDENT = """
STATE = []


def test_leaves_state():
    STATE.append(1)


def test_between():
    pass


def test_fails_after_it():
    assert not STATE
"""


def test_a_failed_test_is_reported_with_the_tests_its_process_ran_before_it(tmp_path):
    """A test that fails because of state an earlier test left: the
    report "tests before each failure" names it with the tests its process
    started before it, oldest first, with and without xdist."""
    for args in ((), ("-n", "1")):
        evidence = tmp_path / f"evidence{len(args)}"
        run = _pytest(tmp_path, _ORDER_DEPENDENT, *args, evidence=evidence)
        assert run.returncode == 1, run.stdout + run.stderr
        out = run.stdout
        assert "tests before each failure" in out
        worker = "gw0" if args else "main"
        assert (f"test_small.py::test_fails_after_it failed in worker {worker} after 2 test(s)" in out), out
        listed = out.split("oldest first:", 1)[1].splitlines()[1:3]
        assert [line.strip() for line in listed] == ["test_small.py::test_leaves_state", "test_small.py::test_between"]


def test_without_the_variable_nothing_is_written(tmp_path):
    """Without ``SMS_CRASH_EVIDENCE_DIR`` the plugin is not registered:
    no file, and pytest's own faulthandler (on standard error) is on."""
    run = _pytest(tmp_path, _PASSING, evidence=None)
    assert run.returncode == 0, run.stdout + run.stderr
    assert sorted(p.name for p in tmp_path.iterdir() if p.suffix == ".log") == []


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has a test of its own below, with the native stacks")
def test_a_crashed_worker_leaves_its_stack_and_the_test_it_ran(tmp_path):
    """A worker that dies of a segmentation fault: its faulthandler file
    holds the fatal error and the crashing test's frame, and its order
    file ends with that test's start line, after the test before it."""
    evidence = tmp_path / "evidence"
    run = _pytest(tmp_path, _CRASHING, "-n", "1", "-p", "no:randomly", evidence=evidence)
    assert run.returncode != 0
    (faults,) = [p for p in evidence.glob("gw0-*.faulthandler.log")]
    text = faults.read_text(encoding="utf-8")
    assert "Segmentation fault" in text and "test_crashes" in text, text
    order = faults.with_name(faults.name.replace(".faulthandler.log", ".order.log"))
    lines = [line.split(" ", 1)[1] for line in order.read_text(encoding="utf-8").splitlines()]
    assert lines[-3:] == ["start test_small.py::test_before", "end test_small.py::test_before",
                          "start test_small.py::test_crashes"]


@pytest.mark.requires_gui
def test_a_qt_fatal_error_leaves_its_message_the_stacks_and_a_report_in_the_log(tmp_path):
    """Qt ends a worker with ``qFatal`` (on Windows a fail-fast that no
    exception handler sees): the worker's faulthandler file holds Qt's
    message and the test's frame, and the controller's terminal summary
    names the worker, its exit code, the test it ran and the message."""
    evidence = tmp_path / "evidence"
    run = _pytest(tmp_path, _QT_FATAL, "-n", "1", "-p", "no:randomly", "--no-qt-log", evidence=evidence)
    assert run.returncode != 0
    (faults,) = [p for p in evidence.glob("gw0-*.faulthandler.log")]
    text = faults.read_text(encoding="utf-8")
    assert f"{crash_evidence.FATAL_MARK} QThread: Destroyed while thread 'probe' is still running" in text, text
    assert "test_qt_ends_the_process" in text, text
    out = run.stdout
    assert "crash evidence (SRelD K-44)" in out, out
    report = out.split("crash evidence (SRelD K-44)", 1)[1]
    assert "worker gw0:" in report and "exit code " in report, report
    assert "start test_small.py::test_qt_ends_the_process" in report, report
    assert "QThread: Destroyed while thread 'probe' is still running" in report, report
    # On Windows the stack of the fail-fast, from outside the process
    assert ("SIGABRT" if sys.platform != "win32" else "(the one that crashed)") in report, report


@pytest.mark.requires_gui
def test_qt_messages_that_are_not_fatal_go_where_they_went(tmp_path):
    """With the plugin's Qt message handler installed, a Qt warning still
    reaches standard error, where a test captures it."""
    run = _pytest(tmp_path, _QT_WARNING, "--no-qt-log", evidence=tmp_path / "evidence")
    assert run.returncode == 0, run.stdout + run.stderr
    assert "crash evidence (SRelD K-44)" not in run.stdout


def test_exit_codes_are_named():
    """The report names a Windows exit code in hexadecimal and a POSIX
    signal by its number, each with what it usually means."""
    assert crash_evidence.describe_exit_code(0xC0000409).startswith("0xC0000409 (STATUS_STACK_BUFFER_OVERRUN")
    assert crash_evidence.describe_exit_code(-6).startswith("-6 (SIGABRT")
    assert crash_evidence.describe_exit_code(0x12345678) == "0x12345678"
    assert crash_evidence.describe_exit_code(None) == "unknown"


def test_repeat_runs_each_test_n_times_in_one_process():
    """``--repeat N`` (the nightly crash loop) collects each selected test
    N times; without it each test once."""
    def collected(*args: str) -> list[str]:
        run = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *args,
             "tests/test_crash_evidence.py::test_exit_codes_are_named"],
            cwd=_TESTS_DIR.parent, capture_output=True, text=True, timeout=300)  # [s]
        assert run.returncode == 0, run.stdout + run.stderr
        return [line for line in run.stdout.splitlines() if "::" in line]

    assert collected() == ["tests/test_crash_evidence.py::test_exit_codes_are_named"]
    assert collected("--repeat", "3") == [f"tests/test_crash_evidence.py::test_exit_codes_are_named[repeat-{k}-of-3]"
                                         for k in (1, 2, 3)]


_CRASHING_IN_WINDOWS = """
def test_crashes():
    import ctypes

    {call}
"""


@pytest.mark.skipif(sys.platform != "win32", reason="the debugger is for Windows; Linux keeps core dumps")
@pytest.mark.parametrize(("call", "exception"), [
    ("ctypes.windll.kernel32.RaiseFailFastException(None, None, 0)", "0xC0000602"),
    ("ctypes.memset(16, 1, 8)", "0xC0000005"),
])
def test_a_crashed_worker_on_windows_leaves_its_native_stacks_in_the_log(tmp_path, call, exception):
    """A fail-fast, which no handler in the process sees, and a write to
    memory that is not there: the report in the log holds the exception
    and the stack of the thread that crashed, down to Python."""
    run = _pytest(tmp_path, _CRASHING_IN_WINDOWS.format(call=call), "-n", "1", evidence=tmp_path / "evidence")
    assert run.returncode != 0
    report = run.stdout.split("crash evidence (SRelD K-44)", 1)[1]
    assert "debugger attached" in report, report
    crashed = report.split("(the one that crashed)", 1)[1].split("\nthread ", 1)[0]
    assert f"exception {exception}" in report and "libpython" in crashed, report


@pytest.mark.skipif(sys.platform != "win32", reason="the debugger is for Windows")
def test_a_handled_exception_and_a_normal_end_leave_no_native_stacks(tmp_path):
    """The debugger passes on an exception that the process handles
    itself, here the one behind Windows' check of an address, and the
    process goes on and ends as without it."""
    tests = """
    def test_goes_on():
        import ctypes

        assert ctypes.windll.kernel32.IsBadReadPtr(ctypes.c_void_p(16), 8)
    """
    evidence = tmp_path / "evidence"
    run = _pytest(tmp_path, tests, evidence=evidence)
    assert run.returncode == 0, run.stdout + run.stderr
    assert list(evidence.glob("*.native.log")) == []
