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
"""Measures the app's present Python code in the paths that rule 6.11 is
about: what a step of a software-in-the-loop run and of a wheel firmware run
costs, how much of it is Python, and how well the paces hold the clock.
README.md, "The present Python paths"."""

from __future__ import annotations

import argparse
import json
import tempfile
import threading
import time
from pathlib import Path

import Basilisk  # noqa: F401 -- the package before its parts
import numpy as np

from spacemissionstudio.engine.live_view import LiveFeed
from spacemissionstudio.fil import closed_loop
from spacemissionstudio.fil.build import build
from spacemissionstudio.fil.compilers import find_compilers
from spacemissionstudio.fil.device_build import device_spec
from spacemissionstudio.fil.export_build import build_export
from spacemissionstudio.fil.flags import FlagOptions
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.fsw_export.records import export_flight_software
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.sil import bridge
from spacemissionstudio.sil.pacing import Pacer
from spacemissionstudio.sil.runner import SilOptions, run_sil
from spacemissionstudio.sil.telemetry_link import TelemetryLink

APP = Path(__file__).resolve().parents[3]
TEMPLATE = next((APP / "spacemissionstudio" / "scenarios" / "templates").glob("07_*.json"))
FIRMWARE = APP / "tests" / "data" / "fil" / "rw_reference" / "rw_firmware.c"
WHEELS = ("rw-1", "rw-2", "rw-3", "rw-4")
PERIOD_NS = 10_000_000


def figures(name: str, values_ns) -> dict:
    values = np.asarray(values_ns, dtype=float) * 1e-6  # [ms]
    found = {"what": name, "count": len(values), "median_ms": float(np.median(values)),
             "p99_ms": float(np.percentile(values, 99)), "max_ms": float(values.max())}
    print(f"  {name}: {len(values)}, median {found['median_ms']:.3f}, 99 % {found['p99_ms']:.3f}, "
          f"max {found['max_ms']:.3f} ms")
    return found


def scenario(duration_s: float, step_s: float):
    found = load_scenario(TEMPLATE)
    found.sim_settings.duration_days = duration_s / 86400.0  # [day]
    found.sim_settings.dynamics_task_rate_s = step_s
    return found


def sil_program(folder: Path, compiler) -> Path:
    """The program of template 07's own flight software export."""
    export_flight_software(scenario(2.0, 0.1), "sat-1", folder / "export", steps=10)
    built = build_export(folder / "export", compiler)
    if not built.succeeded:
        raise SystemExit(f"the export was not built: {built.error}")
    return Path(built.programs["fsw_host"])


def sil(program: Path) -> list[dict]:
    """A step of the bridge from its call to its end, against the program's own time."""
    results = []
    whole = bridge._exchange
    for name, seconds, options in (
            ("as fast as it goes", 60.0, {}),
            ("with the packets of the telemetry link", 60.0, {"telemetry": TelemetryLink(5899, 0.0)}),
            ("paced", 10.0, {"pace": 1.0})):
        steps, seen = [], {}

        def timed(self, time_ns, steps=steps, seen=seen):
            began = time.perf_counter_ns()
            whole(self, time_ns)
            steps.append(time.perf_counter_ns() - began)
            seen["bridge"] = self

        bridge._exchange = timed
        try:
            _result, report = run_sil(scenario(seconds, 0.1), "sat-1",
                                      SilOptions(str(program), transport="pipe", **options))
        finally:
            bridge._exchange = whole
        print(f"SIL, {name}")
        made = seen["bridge"]
        rows = [figures("the program's own step", made.executions[1:]),
                figures("STEP sent to OUTPUT received", made.round_trips[1:])]
        if "pace" not in options:
            rows.append(figures("the bridge's whole step", steps[1:]))
            share = 1.0 - float(np.sum(made.executions[1:])) / float(np.sum(steps[1:]))
            print(f"  outside the program: {100 * share:.1f} %")
            rows.append({"what": "outside the program", "share": share})
        else:
            print(f"  {report.pacing}")
            rows.append(dict(report.pacing))
        results.append({"part": f"sil, {name}", "rows": rows})
    return results


def firmware(folder: Path, compiler) -> list[dict]:
    """A 10 ms step of four wheels with the reference firmware: each program's
    own time, its round trip, and the whole Python step."""
    wheel = get("reaction_wheel", 1)
    programs = []
    for name in WHEELS:
        source = folder / name / "src"
        source.mkdir(parents=True)
        (source / "rw_firmware.c").write_text(FIRMWARE.read_text(encoding="utf-8"), encoding="utf-8")
        made = build(device_spec(source, wheel, ("rw_firmware.c",), options=FlagOptions(libraries=("m",)),
                                 device=name, rate_ns=PERIOD_NS), compiler, folder / name / "builds")
        if not made.succeeded:
            raise SystemExit(f"the firmware was not built: {made.error}")
        programs.append(closed_loop.Firmware(name, made.programs["fil_host"]))
    steps, trips, own = [], [], []
    whole, one = closed_loop._Run.step, closed_loop.DeviceLink.step

    def timed(self, model, time_ns, out):
        began = time.perf_counter_ns()
        made = whole(self, model, time_ns, out)
        steps.append(time.perf_counter_ns() - began)
        return made

    def timed_link(self, time_ns, inputs):
        reply = one(self, time_ns, inputs)
        trips.append(reply.round_trip_ns)
        own.append(reply.execution_ns)
        return reply

    closed_loop._Run.step, closed_loop.DeviceLink.step = timed, timed_link
    try:
        result = closed_loop.run_closed_loop(closed_loop.ClosedLoopSetup(
            scenario(20.0, 0.1), "sat-1", programs, wheel, PERIOD_NS, DriveParameters(), duration_s=20.0,
            run_dir=folder / "run"))
    finally:
        closed_loop._Run.step, closed_loop.DeviceLink.step = whole, one
    if not result.ok:
        raise SystemExit(result.error)
    print("Wheel firmware, four wheels, one step each 10 ms")
    share = 1.0 - sum(own[4:]) / sum(steps[1:])
    rows = [figures("one firmware's own step", own[4:]), figures("one round trip", trips[4:]),
            figures("the whole step of four wheels", steps[1:]), {"what": "outside the firmware", "share": share}]
    print(f"  outside the firmware: {100 * share:.1f} %")
    return [{"part": "firmware", "rows": rows}]


def busy(stop: threading.Event) -> None:
    """Another Python thread that computes, as the window or an analysis does."""
    while not stop.is_set():
        sum(i * i for i in range(2000))


def paces() -> list[dict]:
    """When the two present paces let a step of 0.1 s go, after its time on the clock."""
    results = []
    for threads in (0, 1):
        stop = threading.Event()
        others = [threading.Thread(target=busy, args=(stop,)) for _ in range(threads)]
        for thread in others:
            thread.start()
        print(f"The paces, 10 s, steps of 0.1 s, {threads} other busy Python thread(s)")
        for name in ("sil/pacing.py, Pacer.wait", "engine/live_view.py, LiveFeed.pace"):
            pacer, feed = Pacer(1.0), LiveFeed(pacing=1.0)
            late, first = [], None
            for step in range(101):
                time_ns = step * 100_000_000
                if name.startswith("sil"):
                    pacer.wait(time_ns)
                    now = time.perf_counter_ns()
                else:
                    feed.pace(time_ns * 1e-9)
                    now = time.perf_counter_ns()
                first = now if first is None else first
                late.append(now - first - time_ns)
            results.append({"part": f"pace, {threads} busy threads", "rows": [figures(name, late[1:])]})
        stop.set()
        for thread in others:
            thread.join()
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parts", nargs="*", default=["sil", "firmware", "paces"])
    parser.add_argument("--out", type=Path)
    given = parser.parse_args()
    found = []
    with tempfile.TemporaryDirectory(prefix="paths") as name:
        folder = Path(name)
        compiler = find_compilers(chosen="").selected
        if compiler is None and given.parts != ["paces"]:
            raise SystemExit("no C compiler was found")
        if "sil" in given.parts:
            found += sil(sil_program(folder, compiler))
        if "firmware" in given.parts:
            found += firmware(folder, compiler)
        if "paces" in given.parts:
            found += paces()
    if given.out:
        given.out.write_text(json.dumps(found, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
