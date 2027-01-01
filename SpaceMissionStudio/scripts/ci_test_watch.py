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
"""A watch over CI's test workers (decision CI-17). It names a worker
that runs the runner out of memory or hangs.

On 2027-01-01 Linux test shard 4 lost its hosted runner twice. Each time
the step had run for about 67 minutes, and it takes about 30. GitHub kept
no log, so nothing named the test. A runner with no memory left stops
answering GitHub, and then the whole log is lost.

``python scripts/ci_test_watch.py FOLDER`` runs beside pytest. FOLDER is
``SMS_CRASH_EVIDENCE_DIR``, where each pytest process writes
``<worker>-<pid>.order.log`` (``tests/crash_evidence.py``). Every
``--interval`` seconds the watch reads ``/proc``:

* It prints one ``WATCH`` line every ``--every`` seconds. The line has
  the memory left, and each worker's memory and test. A worker's memory
  counts the processes it started.
* When less than ``--min-available`` MB is left, it prints that and
  stops the worker that uses the most memory with ``SIGABRT``.
* When a worker has run one test for more than ``--test-timeout``
  seconds, it prints that and stops that worker with ``SIGABRT``.
* A stopped worker that still runs a minute later gets ``SIGKILL``.

faulthandler writes the stopped worker's Python stacks to its
``.faulthandler.log``. pytest-xdist reports the worker as crashed while
it ran that test, and the crash evidence section of the log names it.
The runner keeps answering, so the log is kept. Linux only: elsewhere
the watch ends at once."""
from __future__ import annotations

import argparse
import datetime
import os
import re
import signal
import sys
import time
from pathlib import Path

_ORDER = re.compile(r"^(?P<worker>[^-]+)-(?P<pid>\d+)\.order\.log$")
_STAMP = "%Y-%m-%dT%H:%M:%S.%fZ"


def memory_mb(meminfo: str) -> tuple[float, float]:
    """``MemTotal`` and ``MemAvailable`` of ``/proc/meminfo``, in
    MB."""
    values = {}
    for line in meminfo.splitlines():
        name, _, rest = line.partition(":")
        fields = rest.split()
        if fields:
            values[name] = float(fields[0]) / 1024.0
    return values.get("MemTotal", 0.0), values.get("MemAvailable", 0.0)


def running_test(order_lines: list[str]) -> tuple[str, datetime.datetime] | None:
    """The test that an order file says is running, and when it
    started. That is the last ``start`` line with no ``end`` after it.
    None between tests."""
    for line in reversed(order_lines):
        stamp, _, rest = line.strip().partition(" ")
        if rest.startswith("end "):
            return None
        if rest.startswith("start "):
            started = datetime.datetime.strptime(stamp, _STAMP).replace(tzinfo=datetime.UTC)
            return rest[len("start "):], started
    return None


def rss_mb(status: str) -> float:
    """``VmRSS`` of ``/proc/<pid>/status``, in MB (0 when it has
    none)."""
    for line in status.splitlines():
        if line.startswith("VmRSS:"):
            return float(line.split()[1]) / 1024.0
    return 0.0


class Worker:
    """One pytest-xdist worker that the evidence folder names.
    """

    def __init__(self, name: str, pid: int, rss: float, test: tuple[str, datetime.datetime] | None) -> None:
        self.name, self.pid, self.rss, self.test = name, pid, rss, test

    def seconds_on_test(self, now: datetime.datetime) -> float:
        """How long the worker has run its test, 0 between tests.
        """
        return (now - self.test[1]).total_seconds() if self.test else 0.0

    def describe(self, now: datetime.datetime) -> str:
        """The worker, its memory and its test, for a WATCH line.
        """
        doing = f"{self.test[0]} for {self.seconds_on_test(now):.0f} s" if self.test else "between tests"
        return f"{self.name} (pid {self.pid}) {self.rss:.0f} MB, {doing}"


def _children(proc: Path) -> dict[int, list[int]]:
    """Each process's children, from the parent in ``/proc/<pid>/stat``.
    """
    children: dict[int, list[int]] = {}
    for stat in proc.glob("[0-9]*/stat"):
        try:
            fields = stat.read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[1].split()
        except (OSError, IndexError):
            continue
        children.setdefault(int(fields[1]), []).append(int(stat.parent.name))
    return children


def _tree_rss(pid: int, proc: Path, children: dict[int, list[int]]) -> float:
    """The memory of a process and all its children, in MB.

    A Monte Carlo test starts processes of its own.
    """
    total, todo = 0.0, [pid]
    while todo:
        current = todo.pop()
        try:
            total += rss_mb((proc / str(current) / "status").read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        todo.extend(children.get(current, []))
    return total


def workers(folder: Path, proc: Path = Path("/proc")) -> list[Worker]:
    """The live workers: an order file whose process still runs. A
    worker's memory counts the processes it started.
    """
    found = []
    children = _children(proc)
    for path in sorted(folder.glob("gw*-*.order.log")):
        match = _ORDER.match(path.name)
        if not match:
            continue
        pid = int(match["pid"])
        if not (proc / str(pid) / "status").exists():
            continue  # the process has ended
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        found.append(Worker(match["worker"], pid, _tree_rss(pid, proc, children), running_test(lines)))
    return found


def to_stop(found: list[Worker], available: float, now: datetime.datetime,
            min_available: float, test_timeout: float) -> tuple[Worker, str] | None:
    """The worker to stop, and why; None when all is well.
    """
    for worker in found:
        if worker.test and test_timeout < worker.seconds_on_test(now):
            return worker, f"one test for more than {test_timeout:.0f} s"
    if found and available < min_available:
        return max(found, key=lambda w: w.rss), f"only {available:.0f} MB of memory left"
    return None


def say(text: str) -> None:
    """One line of the log, with the time.
    """
    print(f"WATCH {datetime.datetime.now(datetime.UTC):%H:%M:%S} {text}", flush=True)


def _finish(stopped: dict[int, float], grace: float) -> None:
    """``SIGKILL`` for a stopped worker that still runs after
    ``grace`` seconds. Writing its stacks or its core must not keep it
    alive."""
    for pid, when in list(stopped.items()):
        if when and grace < time.monotonic() - when:
            stopped[pid] = 0.0
            try:
                os.kill(pid, signal.SIGKILL)
                say(f"pid {pid} still ran {grace:.0f} s after SIGABRT: SIGKILL")
            except OSError:
                pass  # it has ended


def watch(folder: Path, interval: float, every: float, min_available: float, test_timeout: float) -> None:
    """Look every ``interval`` seconds until the process is ended.
    """
    last_line = 0.0
    stopped: dict[int, float] = {}  # pid: when it was sent SIGABRT (0 once finished)
    while True:
        _finish(stopped, grace=60.0)
        now = datetime.datetime.now(datetime.UTC)
        total, available = memory_mb(Path("/proc/meminfo").read_text(encoding="utf-8"))
        found = [w for w in workers(folder) if w.pid not in stopped]
        if time.monotonic() - last_line >= every:
            last_line = time.monotonic()
            say(f"{available:.0f} of {total:.0f} MB left; " + "; ".join(w.describe(now) for w in found))
        verdict = to_stop(found, available, now, min_available, test_timeout)
        if verdict:
            worker, why = verdict
            say(f"stopping {worker.describe(now)}: {why}")
            for other in found:
                say(f"  {other.describe(now)}")
            try:
                os.kill(worker.pid, signal.SIGABRT)
            except OSError as exc:
                say(f"  could not stop it: {exc}")
            stopped[worker.pid] = time.monotonic()
        time.sleep(interval)


def main(argv: list[str] | None = None) -> int:
    """The command line.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folder", type=Path, help="the crash evidence folder (SMS_CRASH_EVIDENCE_DIR)")
    parser.add_argument("--interval", type=float, default=10.0, help="seconds between looks")
    parser.add_argument("--every", type=float, default=300.0, help="seconds between WATCH lines")
    parser.add_argument("--min-available", type=float, default=1000.0, help="MB of memory kept free")
    parser.add_argument("--test-timeout", type=float, default=1800.0, help="seconds one test may run")
    args = parser.parse_args(argv)
    if not Path("/proc/meminfo").exists():
        print("ci_test_watch: no /proc here, nothing to watch", file=sys.stderr)
        return 0
    args.folder.mkdir(parents=True, exist_ok=True)
    watch(args.folder, args.interval, args.every, args.min_available, args.test_timeout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
