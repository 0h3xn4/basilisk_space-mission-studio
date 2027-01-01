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
"""The watch over CI's test workers (scripts/ci_test_watch.py, decision
CI-17). It names and stops a worker that runs the runner out of memory or
hangs, so the runner and its log survive."""

from __future__ import annotations

import datetime
import importlib.util
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = _ROOT / "scripts" / "ci_test_watch.py"
_NOW = datetime.datetime(2027, 1, 1, 12, 0, tzinfo=datetime.UTC)


@pytest.fixture(scope="module")
def watch():
    spec = importlib.util.spec_from_file_location("smstudio_ci_test_watch", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _stamp(moment: datetime.datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def test_memory_and_a_process_size_are_read_from_proc(watch):
    """The memory left and a process's size come from /proc, in MB.
    """
    assert watch.memory_mb("MemTotal:       16384000 kB\nMemFree: 1 kB\nMemAvailable:    2048000 kB\n") \
        == pytest.approx((16000.0, 2000.0))
    assert watch.rss_mb("Name:\tpython\nVmRSS:\t  512000 kB\n") == pytest.approx(500.0)
    assert watch.rss_mb("Name:\tzombie\n") == 0.0


def test_the_running_test_is_the_last_start_with_no_end(watch):
    """An order file's last start line with no end names the running
    test. After an end line no test runs.
    """
    started = _NOW - datetime.timedelta(minutes=3)
    lines = [f"{_stamp(_NOW)} process 7 worker gw0", f"{_stamp(_NOW)} start a.py::one",
             f"{_stamp(_NOW)} end a.py::one", f"{_stamp(started)} start b.py::two[x y]"]
    assert watch.running_test(lines) == ("b.py::two[x y]", started)
    assert watch.running_test(lines[:3]) is None
    assert watch.running_test(lines[:1]) is None


def test_a_test_over_its_time_is_stopped_before_the_largest_worker(watch):
    """A test over its time is stopped first. With too little memory
    left, the worker that uses the most is stopped.
    """
    long = watch.Worker("gw1", 11, 300.0, ("slow.py::hangs", _NOW - datetime.timedelta(seconds=1900)))
    big = watch.Worker("gw2", 12, 9000.0, ("big.py::eats", _NOW - datetime.timedelta(seconds=60)))
    idle = watch.Worker("gw3", 13, 200.0, None)
    assert watch.to_stop([idle, big], 5000.0, _NOW, 1000.0, 1800.0) is None
    worker, why = watch.to_stop([idle, big], 800.0, _NOW, 1000.0, 1800.0)
    assert (worker.name, why) == ("gw2", "only 800 MB of memory left")
    worker, why = watch.to_stop([idle, big, long], 800.0, _NOW, 1000.0, 1800.0)
    assert (worker.name, why) == ("gw1", "one test for more than 1800 s")
    assert "big.py::eats for 60 s" in big.describe(_NOW) and "between tests" in idle.describe(_NOW)


def test_only_live_workers_count(watch, tmp_path):
    """Only a worker whose process still runs counts, and never the
    controller. A worker's memory counts its children's and theirs.
    """
    proc = tmp_path / "proc"
    for pid, parent, kb in [(21, 1, 1024), (30, 21, 2048), (31, 30, 1024)]:
        (proc / str(pid)).mkdir(parents=True)
        (proc / str(pid) / "status").write_text(f"VmRSS:\t{kb} kB\n")
        (proc / str(pid) / "stat").write_text(f"{pid} (python (x)) S {parent} 1 1\n")
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    (evidence / "gw0-21.order.log").write_text(f"{_stamp(_NOW)} start t.py::a\n")
    (evidence / "gw1-22.order.log").write_text(f"{_stamp(_NOW)} start t.py::b\n")  # ended
    (evidence / "main-20.order.log").write_text(f"{_stamp(_NOW)} start t.py::c\n")  # the controller
    found = watch.workers(evidence, proc)
    assert [(w.name, w.pid, w.rss, w.test[0]) for w in found] == [("gw0", 21, 4.0, "t.py::a")]


@pytest.mark.skipif(not Path("/proc/meminfo").exists(), reason="the watch reads /proc (Linux)")
def test_a_hung_worker_is_stopped_with_its_stacks_written(tmp_path):
    """The whole watch against a process that stands in for a hung
    worker. A WATCH line names it and SIGABRT ends it. faulthandler writes
    its Python stack, as a test worker's does (tests/crash_evidence.py).
    """
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    faults = tmp_path / "faults.log"
    hung = subprocess.Popen([sys.executable, "-c", textwrap.dedent(f"""
        import faulthandler, time
        log = open({str(faults)!r}, "w")
        faulthandler.enable(file=log, all_threads=True)
        def waits_for_ever():
            while True:
                time.sleep(0.05)
        waits_for_ever()
    """)])
    started = datetime.datetime.now(datetime.UTC) - datetime.timedelta(seconds=30)
    (evidence / f"gw0-{hung.pid}.order.log").write_text(f"{_stamp(started)} start tests/x.py::hangs\n")
    watcher = subprocess.Popen(
        [sys.executable, str(SCRIPT), str(evidence), "--interval", "0.2", "--every", "0",
         "--test-timeout", "5", "--min-available", "0"],
        stdout=subprocess.PIPE, text=True)
    try:
        code = hung.wait(timeout=60)
    finally:
        watcher.kill()
        hung.kill()
    out = watcher.communicate(timeout=30)[0]
    assert code == -6  # SIGABRT
    assert f"stopping gw0 (pid {hung.pid})" in out and "tests/x.py::hangs" in out
    assert "one test for more than 5 s" in out
    deadline = time.monotonic() + 10
    while "waits_for_ever" not in faults.read_text() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert "waits_for_ever" in faults.read_text()
    assert os.path.getsize(faults)
