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
"""The measurements of the trial with a run of the app (README.md, "Repeat
it"). ``--cfs`` is the folder ``exe/cpu1`` of a cFS that ``cfs_tables.py``
prepared; the parts that need it start and stop it themselves."""

from __future__ import annotations

import argparse
import signal
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from Basilisk.simulation import simSynch
from fly import Link, Run, differences, scenario

from spacemissionstudio.sil.pacing import Pacer

STEP_S = 0.1
ECHO = "sunSafePoint_attGuidanceOutMsg"


def say(text: str) -> None:
    print(text, flush=True)  # noqa: T201


def show(what: str, values_ms) -> None:
    values = np.asarray(values_ms, dtype=float)
    if len(values):
        low, middle, high, top = np.percentile(values, [0, 50, 99, 100])
        say(f"  {what} [ms]: n {len(values)}, min {low:.3f}, median {middle:.3f}, 99 % {high:.3f}, max {top:.3f}")


@contextmanager
def cfs(folder: Path):
    """A cFS that runs, with its output in ``cfs.log`` of the working folder."""
    with open("cfs.log", "a", encoding="utf-8") as log:  # noqa: PTH123
        process = subprocess.Popen(["./core-cpu1"], cwd=folder, stdout=log, stderr=log)  # noqa: S603
        try:
            time.sleep(3.0)  # [s] until its apps have started
            yield process
        finally:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def report(run: Run) -> None:
    link = run.telemetry
    say(f"  {link.sent} messages sent, {link.notSent} not, {link.answers} answers, {link.late} late, "
        f"{link.different} with other octets, link state: {link.linkState()}")
    if link.pace:
        show("send time after its due time", link.sendLate())
    show("round trip", link.trips())
    show("time of the module in a step", link.stepTimes())
    for line in run.commands.taken().splitlines():
        say(f"  command at {line}")
    link.close()


def quiet(options) -> None:
    """cFS connected and silent: the results are those of a run without it."""
    plain = Run(scenario(30, STEP_S), None).fly()
    with cfs(options.cfs):
        run = Run(scenario(30, STEP_S), Link(pace=True, answer_port=ECHO, answer_limit_s=0.09))
        found = differences(plain, run.fly())
        report(run)
    say(f"  series that differ from the run without cFS: {len(found)} of {len(plain.series)}")


def limits(options) -> None:
    """A limit of the run, checked by LC, starts a sequence of SC, whose command changes the run."""
    plain = Run(scenario(40, STEP_S), None).fly()
    with cfs(options.cfs):
        run = Run(scenario(40, STEP_S), Link(pace=True, limits=True))
        found = differences(plain, run.fly())
        report(run)
    under = [i for i, error in enumerate(run.telemetry.monitored()) if error < 60.0]
    say(f"  the third sample under 60 deg: {(under[0] + 2) * STEP_S:.1f} s")
    say(f"  series that differ from the run without cFS: {len(found)} of {len(plain.series)}")


def lockstep(options) -> None:
    """Without real time: each step waits for the answer to its message."""
    with cfs(options.cfs):
        run = Run(scenario(60, STEP_S), Link(answer_port=ECHO))
        start = time.perf_counter()
        run.fly()
        say(f"  601 steps in {time.perf_counter() - start - 0.7:.1f} s")
        report(run)


def absent(options) -> None:
    """cFS stops in the run, is not there, or its port is in use; a message is not a cFS message."""
    plain = Run(scenario(10, STEP_S), None).fly()
    with cfs(options.cfs) as process:
        threading.Timer(4.0, process.kill).start()
        run = Run(scenario(10, STEP_S), Link(pace=True, answer_port=ECHO, answer_limit_s=0.05))
        found = differences(plain, run.fly())
    say(f"  cFS killed in the run: {len(found)} series differ")
    report(run)
    run = Run(scenario(10, STEP_S), Link())
    start = time.perf_counter()
    found = differences(plain, run.fly())
    say(f"  no cFS: {len(found)} series differ, {time.perf_counter() - start:.1f} s with 5 s to look for it, "
        f"link state: {run.telemetry.linkState()}")
    run.telemetry.close()
    run = Run(scenario(10, STEP_S), Link(set_up=False))
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
        for data in (b"abc", bytes(8), bytes.fromhex("0a02c000ffff") + bytes(10)):
            other.sendto(data, ("127.0.0.1", 2234))
    found = differences(plain, run.fly())
    say(f"  three messages of a wrong layout: {len(found)} series differ, {run.telemetry.wrongLayout()} refused, "
        f"the last: {run.telemetry.lastProblem()}")
    run.telemetry.close()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
        other.bind(("127.0.0.1", 2234))
        try:
            Run(scenario(10, STEP_S), Link())
        except Exception as error:  # noqa: BLE001 -- the text is the result
            say(f"  port in use: {type(error).__name__}: {error}")


def copy(options) -> None:
    """A second program on this computer gets a copy of each message."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other, cfs(options.cfs):
        other.bind(("127.0.0.1", 3300))
        other.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 22)
        other.settimeout(0.5)
        run = Run(scenario(10, STEP_S), Link(copy_port=3300, answer_port=ECHO))
        run.fly()
        ids: dict[int, int] = {}
        while True:
            try:
                data = other.recv(65536)
            except TimeoutError:
                break
            ids[int.from_bytes(data[:2], "big")] = ids.get(int.from_bytes(data[:2], "big"), 0) + 1
    say("  " + ", ".join(f"0x{key:04X}: {ids[key]}" for key in sorted(ids)))
    report(run)


def pacing(_options) -> None:
    """Four ways to hold real time, and what the window's thread notices of it."""
    _paces(12, _window)


def busy(_options) -> None:
    """The same four ways while another Python thread computes, as the window or an analysis does, and one
    way while the same computation goes on in another process."""
    _paces(6, _computes)
    code = "while True: sum(i * i for i in range(2000))"
    with subprocess.Popen([sys.executable, "-c", code]) as other:  # noqa: S603
        _paces(6, None, ("the link's own wait",))
        other.kill()


def _window(stop: threading.Event, gaps: list[float]) -> None:
    last = time.perf_counter()
    while not stop.is_set():
        time.sleep(0.005)
        now = time.perf_counter()
        gaps.append((now - last) * 1e3)
        last = now


def _computes(stop: threading.Event, _gaps: list[float]) -> None:
    while not stop.is_set():
        sum(i * i for i in range(2000))


WAYS = ("simSynch, 10 ms (its default)", "simSynch, 0.1 ms", "the link's own wait", "sil/pacing.py")


def _paces(seconds: float, other, ways=WAYS) -> None:
    for name in ways:
        run = Run(scenario(seconds, STEP_S), Link(set_up=False, pace=name.startswith("the link")))
        task = run.service.dyn_task_name
        if name.startswith("simSynch"):
            clock = simSynch.ClockSynch()
            clock.ModelTag = "clock"
            clock.accelFactor = 1.0
            clock.accuracyNanos = 10_000_000 if "10 ms" in name else 100_000
            run.service.scSim.AddModelToTask(task, clock, -10**4)
        elif name.startswith("sil"):
            run.service.scSim.AddModelToTask(task, _python_pacer(), -10**4)
        gaps: list[float] = []
        stop = threading.Event()
        threads = [threading.Thread(target=other, args=(stop, gaps))] if other else []
        for thread in threads:
            thread.start()
        run.fly()
        stop.set()
        for thread in threads:
            thread.join()
        run.telemetry.close()
        say(f"  {name}" if other else f"  {name}, the computation in another process")
        late = np.asarray(run.telemetry.sendLate())
        show("  step after its due time", late - late[0])
        show("  time between two turns of another Python thread that asks for 5 ms", gaps)


def _python_pacer():
    from Basilisk.architecture import sysModel

    class Wait(sysModel.SysModel):
        def __init__(self) -> None:
            super().__init__()
            self.ModelTag = "pythonPacer"
            self.pacer = Pacer(1.0)

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803
            self.pacer.wait(int(CurrentSimNanos))

    return Wait()


def calls(_options) -> None:
    """The Python functions that a step calls, with the link and without it, and the app's models among them.
    Basilisk steps in a thread of its own, so only ``sys.monitoring`` sees them."""
    steps, watch = 500, sys.monitoring
    for name, link in (("without the link", None), ("with the link", Link(set_up=False, limits=True))):
        run = Run(scenario(60, STEP_S), link)
        run.service.initialize()
        run.service.scSim.ConfigureStopTime(int(1e9))
        run.service.scSim.ExecuteSimulation()  # the first steps load modules
        run.service.scSim.ConfigureStopTime(int((1 + steps * STEP_S) * 1e9))
        count, began, spent = [0], {}, {}

        def start(code, _offset, count=count, began=began) -> None:
            count[0] += 1
            if code.co_name == "UpdateState":
                began[code.co_qualname] = time.perf_counter()

        def end(code, _offset, _value, began=began, spent=spent) -> None:
            if code.co_name == "UpdateState":
                spent.setdefault(code.co_qualname, []).append((time.perf_counter() - began[code.co_qualname]) * 1e3)

        watch.use_tool_id(3, "cfs trial")
        watch.register_callback(3, watch.events.PY_START, start)
        watch.register_callback(3, watch.events.PY_RETURN, end)
        watch.set_events(3, watch.events.PY_START | watch.events.PY_RETURN)
        run.service.scSim.ExecuteSimulation()
        watch.set_events(3, 0)
        watch.free_tool_id(3)
        if run.telemetry is not None:
            run.telemetry.close()
        say(f"  {name}: {count[0] / steps:.1f} Python functions in a step")
        for model, times in sorted(spent.items()):
            show(f"  {model}", times)


PARTS = {part.__name__: part for part in (quiet, limits, lockstep, absent, copy, pacing, busy, calls)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cfs", type=Path, help="the folder exe/cpu1 of the cFS build")
    parser.add_argument("parts", nargs="*", choices=[*PARTS, []], help="default: all")
    options = parser.parse_args()
    for name in options.parts or PARTS:
        say(f"{name}: {(PARTS[name].__doc__ or '').splitlines()[0]}")
        PARTS[name](options)


if __name__ == "__main__":
    main()
