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
"""Monte Carlo of bench cases (design sections 9.6 and 9.7, slice FIL-20).

A bench case with ``dispersions`` runs ``runs`` times. Each run draws
each spread value about the project's own (a normal spread adds a draw
of its standard deviation, a uniform one a draw between its bounds),
from its own seed: the case's seed (or one drawn at the run, kept in the
result) and the run's number. Between runs the program either starts
again (``new_process``, the default: the code's behaviour from power-on)
or gets a second ``RESET`` in the same process (``reset``, faster).

Two checks find code that a single run cannot show:

* **State across a reset** (``reset`` only): the first run is flown
  again at the end, after the others, and compared bit for bit with its
  first flight. A difference is the finding "the firmware keeps state
  across a reset".
* **Determinism**: the first run is flown twice, each from a new
  process, and compared bit for bit. A difference is the finding "the
  firmware is not deterministic" (uninitialised memory or a clock read).
  The host's timing (step time, round trip, dropped steps) is left out.

Each criterion gets its statistics: the pass rate, the worst run, and
the 5th, 50th and 95th percentiles of the metric.

The bench is an adapter (:class:`WheelBench`, or the rods' bench of
:mod:`.mtb_cases`, slice FIL-30): it makes a run's setup, runs it and
judges it, so one Monte Carlo serves each device.
"""

from __future__ import annotations

import copy
import dataclasses
import secrets
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .bench import run_bench
from .device_bridge import DeviceError, DeviceLink

#: Series of the host's timing, not the firmware's: left out of the bit-for-bit checks.
TIMING_SERIES = ("step_time_us", "round_trip_us", "dropped")
PERCENTILES = (5.0, 50.0, 95.0)  # [%]
STATE_FINDING = "the firmware keeps state across a reset"
DETERMINISM_FINDING = "the firmware is not deterministic"


@dataclass
class CriterionStats:
    """One criterion over the runs."""

    criterion: object  # schema.firmware.CriterionConfig
    pass_rate: float  # [-] runs that passed / runs with a value
    worst_run: int | None  # the run with the smallest margin; None: no run had a value
    worst_value: float | None
    percentiles: dict[float, float]  # {percent: metric value}
    runs_with_value: int


@dataclass
class MonteCarloResult:
    """The runs of one dispersed case, their statistics and the findings."""

    case: object
    seed: int
    draws: list[dict[str, float]]  # per run: {parameter: value flown}
    runs: list  # list[cases.CaseResult]
    stats: list[CriterionStats] = field(default_factory=list)
    findings: list[str] = field(default_factory=list)

    @property
    def passed_runs(self) -> int:
        from .cases import PASSED

        return sum(1 for r in self.runs if r.verdict == PASSED)


def draws(case, drive, runs: int, seed: int) -> list[dict[str, float]]:
    """The values each run flies: ``{parameter: value}``, one per spread."""
    from ..engine.seeds import derived_seed

    out = []
    for k in range(runs):
        rng = np.random.default_rng(derived_seed(int(seed), f"filMonteCarlo_{case.id}_{k}"))
        values = {}
        for spread in case.dispersions:
            nominal = 0.0 if spread.parameter == "initial_speed_rad_s" else float(getattr(drive, spread.parameter))
            delta = (rng.normal(0.0, spread.std_deviation) if spread.kind == "normal"
                     else rng.uniform(spread.bounds[0], spread.bounds[1]))
            values[spread.parameter] = nominal + float(delta)
        out.append(values)
    return out


def _run_inputs(case, drive, values: dict[str, float]):
    """The case and the drive of one run: the drawn plant values, and the
    initial speed added to the case's."""
    flown = dataclasses.replace(drive, **{k: v for k, v in values.items() if k != "initial_speed_rad_s"})
    problems = flown.check()
    if problems:
        raise ValueError("the drawn plant is not valid: " + "; ".join(problems))
    if "initial_speed_rad_s" not in values:
        return case, flown
    return dataclasses.replace(case, initial_speed=values["initial_speed_rad_s"], initial_speed_scale="",
                               runs=1, dispersions=[]), flown


def same_series(first: dict, second: dict) -> bool:
    """Bit for bit, without the host's timing (:data:`TIMING_SERIES`)."""
    names = sorted(set(first) | set(second))
    for name in names:
        if name in TIMING_SERIES:
            continue
        a, b = first.get(name), second.get(name)
        if a is None or b is None or a.shape != b.shape or not np.array_equal(a, b, equal_nan=True):
            return False
    return True


class WheelBench:
    """The wheel bench as the Monte Carlo's adapter."""

    refused = "Basilisk's rwFactory refused the wheel"  # the text of a ValueError without one

    def __init__(self, program, interface, wheel, device, rate_ns, wheel_index: int = 0):
        from .cases import wheel_limits

        self.program, self.interface, self.wheel, self.device = Path(program), interface, wheel, device
        self.rate_ns, self.wheel_index = int(rate_ns), wheel_index
        self.found = wheel_limits(wheel)

    def setup(self, case, plant, seed: int, run_dir: Path | None, limits):
        from .cases import bench_setup

        return bench_setup(case, self.program, self.interface, self.wheel, self.device, self.rate_ns, plant,
                           self.found, wheel_index=self.wheel_index, seed=seed, run_dir=run_dir, limits=limits)

    @staticmethod
    def run(setup):
        return run_bench(setup)

    @staticmethod
    def judge(case, result, plant) -> list:
        from .cases import judge

        return [judge(c, result.series, result.wheel, plant) for c in case.criteria]


class _Runner:
    """Runs and judges one run of the case, from a new process or through
    the kept link."""

    def __init__(self, case, bench, drive, seed, run_dir, limits):
        self.case, self.bench, self.drive, self.seed, self.limits = case, bench, drive, seed, limits
        self.run_dir = Path(run_dir) if run_dir is not None else None
        self.link: DeviceLink | None = None

    def open_link(self) -> None:
        from .bench import _timeouts

        bench = self.bench
        setup = bench.setup(self.case, self.drive, 0, self._dir("process"), self.limits)
        self.link = DeviceLink(bench.program, bench.interface, bench.device, bench.rate_ns, setup.limits,
                               setup.run_dir, _timeouts(setup))
        self.link.start()

    def close(self) -> None:
        if self.link is not None:
            self.link.close()
            self.link = None

    def _dir(self, name: str) -> Path | None:
        return self.run_dir / name if self.run_dir is not None else None

    def run(self, k: int, values: dict[str, float], name: str):
        from .cases import CaseResult

        try:
            case, drive = _run_inputs(self.case, self.drive, values)
            setup = self.bench.setup(case, drive, self.seed + k, self._dir(name), self.limits)
        except (ValueError, SystemExit) as exc:
            return CaseResult(self.case, None, error=str(exc) or self.bench.refused)
        setup.link = self.link
        result = self.bench.run(setup)
        if not result.ok:
            return CaseResult(self.case, result, error=result.error)
        return CaseResult(self.case, result, self.bench.judge(self.case, result, drive))


def run_monte_carlo(case, program: Path, interface, wheel, device: str, rate_ns: int, drive, *, wheel_index: int = 0,
                    seed: int = 0, run_dir: Path | None = None, limits=None) -> MonteCarloResult:
    """Runs the dispersed bench ``case`` on the wheel and its checks (see the module)."""
    return monte_carlo(case, WheelBench(program, interface, wheel, device, rate_ns, wheel_index), drive, seed=seed,
                       run_dir=run_dir, limits=limits)


def monte_carlo(case, bench, plant, *, seed: int = 0, run_dir: Path | None = None, limits=None) -> MonteCarloResult:
    """Runs the dispersed bench ``case`` on ``bench`` (an adapter as
    :class:`WheelBench`) with ``plant`` as the nominal values."""
    from .guard import Limits

    mc_seed = case.seed if case.seed is not None else secrets.randbelow(2 ** 32)
    drawn = draws(case, plant, case.runs, mc_seed)
    runner = _Runner(case, bench, plant, seed, run_dir, limits or Limits())
    result = MonteCarloResult(case, mc_seed, drawn, [])
    reuse = case.between_runs == "reset"
    try:
        if reuse:
            runner.open_link()
        result.runs = [runner.run(k, values, f"run-{k:04d}") for k, values in enumerate(drawn)]
        if reuse and _has_series(result.runs[0]):
            again = runner.run(0, drawn[0], "run-0000-again")
            if not _has_series(again) or not same_series(result.runs[0].bench.series, again.bench.series):
                result.findings.append(f"{STATE_FINDING}: run 1 flown again after the others differs from its "
                                       "first flight")
    except DeviceError as exc:
        from .cases import CaseResult

        result.runs.append(CaseResult(case, None, error=str(exc)))
    finally:
        runner.close()
    _determinism(runner, drawn[0], result)
    result.stats = statistics(case, result.runs)
    return result


def run_bench_case(case, program: Path, interface, wheel, device: str, rate_ns: int, drive, *, wheel_index: int = 0,
                   seed: int = 0, run_dir: Path | None = None, limits=None):
    """A bench case as :func:`.cases.run_case` runs it, or, with
    dispersions or more than one run, its Monte Carlo as one
    :class:`.cases.CaseResult` (:func:`summary_case`)."""
    from .cases import CaseResult, run_case

    if case.runs <= 1 and not case.dispersions:
        return run_case(case, program, interface, wheel, device, rate_ns, drive, wheel_index=wheel_index, seed=seed,
                        run_dir=run_dir, limits=limits)
    try:
        return summary_case(run_monte_carlo(case, program, interface, wheel, device, rate_ns, drive,
                                            wheel_index=wheel_index, seed=seed, run_dir=run_dir, limits=limits))
    except (ValueError, SystemExit) as exc:
        return CaseResult(case, None, error=str(exc) or "Basilisk's rwFactory refused the wheel")


def _has_series(case_result) -> bool:
    return case_result.bench is not None and case_result.error is None


def _determinism(runner: _Runner, values: dict[str, float], result: MonteCarloResult) -> None:
    """Run 1 twice more, each from a new process: they must agree bit for bit."""
    first = runner.run(0, values, "determinism-a")
    second = runner.run(0, values, "determinism-b")
    if _has_series(first) and _has_series(second) and not same_series(first.bench.series, second.bench.series):
        result.findings.append(f"{DETERMINISM_FINDING}: two flights of run 1, each from a new process, differ "
                               "(uninitialised memory or a clock read?)")


def statistics(case, runs: list) -> list[CriterionStats]:
    """Each criterion's pass rate, worst run and percentiles over ``runs``."""
    from .cases import PASSED

    out = []
    for index, criterion in enumerate(case.criteria):
        judged = [(k, r.criteria[index]) for k, r in enumerate(runs) if r.error is None and len(r.criteria) > index]
        valued = [(k, c) for k, c in judged if c.value is not None]
        if not valued:
            out.append(CriterionStats(criterion, 0.0, None, None, {}, 0))
            continue
        worst_k, worst = min(valued, key=lambda item: item[1].margin)
        values = np.array([c.value for _, c in valued], dtype=float)
        rate = sum(1 for _, c in valued if c.verdict == PASSED) / len(valued)
        out.append(CriterionStats(criterion, rate, worst_k, worst.value,
                                  {p: float(np.percentile(values, p)) for p in PERCENTILES}, len(valued)))
    return out


def summary_case(result: MonteCarloResult):
    """One :class:`.cases.CaseResult` for the report and the page: the
    worst run's series and values, failed when any run failed, an error
    when a run ended in one or a check found something."""
    from .cases import CaseResult

    errors = [r.error for r in result.runs if r.error is not None]
    margins = [(min(c.margin for c in r.criteria if c.margin is not None), k) for k, r in enumerate(result.runs)
               if r.error is None and any(c.margin is not None for c in r.criteria)]
    worst_index = min(margins)[1] if margins else 0
    shown = copy.copy(result.runs[worst_index]) if result.runs else CaseResult(result.case, None)
    shown.case = result.case
    if errors:
        shown.error = f"{len(errors)} of {len(result.runs)} runs ended in an error; the first: {errors[0]}"
    elif result.findings:
        shown.error = "; ".join(result.findings)
    else:
        shown.criteria = [_worst(stat, result) for stat in result.stats]
    shown.monte_carlo = result
    return shown


def _worst(stat: CriterionStats, result: MonteCarloResult):
    """The criterion's result in its worst run (failed when any run failed it)."""
    run = result.runs[stat.worst_run] if stat.worst_run is not None else None
    index = result.case.criteria.index(stat.criterion)
    return run.criteria[index] if run is not None else result.runs[0].criteria[index]


__all__ = ["DETERMINISM_FINDING", "STATE_FINDING", "CriterionStats", "MonteCarloResult", "draws",
           "run_bench_case", "run_monte_carlo", "same_series", "statistics", "summary_case"]
