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


def test_without_the_variable_nothing_is_written(tmp_path):
    """Without ``SMS_CRASH_EVIDENCE_DIR`` the plugin is not registered:
    no file, and pytest's own faulthandler (on standard error) is on."""
    run = _pytest(tmp_path, _PASSING, evidence=None)
    assert run.returncode == 0, run.stdout + run.stderr
    assert sorted(p.name for p in tmp_path.iterdir() if p.suffix == ".log") == []


@pytest.mark.skipif(sys.platform == "win32", reason="a deliberate crash would leave a Windows Error Reporting "
                                                    "dump that reads as a real one in the CI evidence")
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
