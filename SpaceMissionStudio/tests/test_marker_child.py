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
"""The child that is done at its marker (``tests/marker_child.py``,
decision F12-21).

On Windows CI on 2026-12-16 the style-sheet swap child printed its
result and then hung in its own exit until the 300 s limit (run
49775130863), or crashed in it (run 49777652313). The children here do
the same with plain Python, so the cases run on every platform: a child
that hangs after its marker failed the old way of waiting for its exit,
and passes now in about a second."""

from __future__ import annotations

import subprocess
import sys
import time

import marker_child

_HANG_AFTER = """
import sys, time
print("done", flush=True)
while True:  # stands for a hung exit: it reads no standard input
    time.sleep(1)  # [s]
"""

_CRASH_AFTER = """
import os
print("done", flush=True)
os._exit(5)  # stands for an access violation at exit
"""

_CRASH_BEFORE = """
import sys
print("starting", flush=True)
sys.stderr.write("broken before the check\\n")
sys.exit(3)
"""

_SILENT = """
import time
time.sleep(600)  # [s]
"""


def _run(code: str, timeout: float = 60) -> marker_child.MarkerRun:
    return marker_child.run_until_marker([sys.executable, "-c", code], "done", timeout=timeout)  # [s]


def test_a_child_that_hangs_after_its_marker_passes_at_once():
    """The child printed its marker; the test stops it and does not wait
    for an exit that never comes."""
    started = time.monotonic()
    run = _run(_HANG_AFTER)
    assert run.marker_seen, run.describe()
    assert run.returncode is None and not run.timed_out and run.stop_note == ""
    assert time.monotonic() - started < 40  # [s] the time limit is 60 s


def test_the_old_way_of_waiting_for_the_exit_hangs_on_that_child():
    """Before F12-21 the test waited for the child's exit: on the same
    child it reached its time limit although the marker was printed."""
    try:
        subprocess.run([sys.executable, "-c", _HANG_AFTER], capture_output=True, text=True, timeout=3)  # [s]
    except subprocess.TimeoutExpired as hung:
        printed = hung.stdout.decode() if isinstance(hung.stdout, bytes) else hung.stdout or ""
        assert "done" in printed
    else:
        raise AssertionError("the child ended by itself")


def test_how_a_child_exits_after_its_marker_is_not_checked():
    """A crash after the marker (as Qt WebEngine's teardown did) does not
    fail the check that passed before it."""
    run = _run(_CRASH_AFTER)
    assert run.marker_seen, run.describe()


def test_a_child_that_ends_before_its_marker_is_reported_with_its_exit_code():
    """A child that ends or crashes before its marker fails the test,
    with its exit code and its standard error in the message."""
    run = _run(_CRASH_BEFORE)
    assert not run.marker_seen and not run.timed_out
    assert run.returncode == 3
    assert "exit code 3" in run.describe() and "broken before the check" in run.describe()


def test_a_child_without_marker_or_exit_is_stopped_at_the_time_limit():
    """A hung child is stopped at the limit and reported as hung."""
    run = _run(_SILENT, timeout=2)
    assert run.timed_out and not run.marker_seen and run.returncode is None
    assert "did not end within" in run.describe()


def test_the_child_ending_leaves_when_its_standard_input_closes():
    """``WAIT_TO_BE_STOPPED``: the child waits for the test; if the test's
    process is gone, its standard input closes and the child leaves."""
    code = "import os, sys\nprint('done', flush=True)\n" + marker_child.WAIT_TO_BE_STOPPED
    child = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE,  # noqa: S603
                             stdout=subprocess.PIPE, text=True)
    assert child.stdout.readline().strip() == "done"
    child.stdin.close()
    assert child.wait(timeout=30) == 0  # [s]
    child.stdout.close()
