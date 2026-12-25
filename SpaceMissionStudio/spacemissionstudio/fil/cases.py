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
"""Test cases on the wheel bench (design sections 8.7 and 9, decisions
FM-1 to FM-8): a case's profile as the bench's commands, its criteria
judged with ``fil.metrics``, and the verdicts.

A case comes from the scenario's ``firmware`` section
(``schema.firmware.CaseConfig``). :func:`run_case` builds the bench run,
runs it and judges each criterion. A case that ended with an error (the
firmware crashed, hung or answered wrongly) has no verdict.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from ..schema.firmware import CaseConfig, CriterionConfig, SegmentConfig
from .bench import FREEZE_SEQ, BenchResult, BenchSetup, WheelLimits, run_bench
from .metrics import MetricError, MetricValue, compute
from .plants.wheel_drive import DriveParameters

PASSED, FAILED, NO_VALUE, ERROR = "passed", "failed", "no value", "error"


def scale_of(name: str, wheel: WheelLimits, drive: DriveParameters) -> float:
    """The limit a ``scale`` names (schema.firmware.SCALES); 1 for ""."""
    if name == "":
        return 1.0
    value = {"torque_max": wheel.torque_max_Nm, "speed_max": wheel.speed_max_rad_s,
             "current_max": drive.current_max_A}[name]
    if not math.isfinite(value):
        raise ValueError(f"the wheel has no {name.replace('_', ' ')}: a value scaled by it has no meaning")
    return value


def segment_value(segment: SegmentConfig, t: float, scale: float) -> float:
    """``segment``'s value at ``t`` [s] (inside its interval)."""
    if segment.kind == "ramp":
        span = segment.end_s - segment.start_s
        fraction = min(max((t - segment.start_s) / span, 0.0), 1.0)
        value = segment.start_value + fraction * (segment.value - segment.start_value)
    elif segment.kind == "sine":
        value = segment.value + segment.amplitude * math.sin(
            2.0 * math.pi * segment.frequency_hz * (t - segment.start_s) + math.radians(segment.phase_deg))
    else:  # hold, step: the value over the interval
        value = segment.value
    return value * scale


def profile(case: CaseConfig, wheel: WheelLimits, drive: DriveParameters) -> Callable[[float], dict]:
    """The bench's commands at time ``t`` [s]: for each input signal, the
    last segment in the list whose interval holds ``t``. A segment on
    ``cmd_seq`` freezes the command count over its interval (case RW-10).
    A signal no segment holds keeps the bench's default."""
    return scaled_profile(case, lambda segment: scale_of(segment.scale, wheel, drive))


def scaled_profile(case: CaseConfig, scale: Callable[[SegmentConfig], float]) -> Callable[[float], dict]:
    """:func:`profile` with ``scale`` giving each segment's scale (the
    magnetorquer's ``dipole_max`` is the rod's own, slice FIL-30)."""
    segments = [(s, scale(s)) for s in case.profile]
    tolerance = 1e-9  # [s] a step's time and a segment's start, both from decimal seconds

    def commands(t: float) -> dict:
        out: dict = {}
        for segment, scale in segments:
            end = case.duration_s if segment.end_s is None else segment.end_s
            last = end >= case.duration_s - tolerance  # a segment to the case's end holds its last sample too
            if segment.start_s - tolerance <= t and (t < end - tolerance or last):
                if segment.signal == "cmd_seq":
                    out[FREEZE_SEQ] = True
                elif segment.signal == "cmd_mode":
                    out[segment.signal] = int(round(segment_value(segment, t, scale)))
                else:
                    out[segment.signal] = segment_value(segment, t, scale)
        return out

    return commands


@dataclass(frozen=True)
class CriterionResult:
    """One criterion's verdict, with its value, limit and margin."""

    criterion: CriterionConfig
    limit: float  # in the criterion's unit, its scale applied
    value: float | None
    margin: float | None  # positive is good
    verdict: str  # PASSED, FAILED, NO_VALUE
    metric: MetricValue | None
    note: str = ""


@dataclass
class CaseResult:
    """A case's run and its verdict."""

    case: CaseConfig
    bench: BenchResult | None
    criteria: list[CriterionResult] = field(default_factory=list)
    error: str | None = None
    monte_carlo: object | None = None  # fil.monte_carlo.MonteCarloResult of a dispersed case (slice FIL-20)

    @property
    def verdict(self) -> str:
        if self.error is not None:
            return ERROR
        return PASSED if self.criteria and all(c.verdict == PASSED for c in self.criteria) else FAILED


def margin(comparator: str, value: float, limit: float) -> float:
    """``limit - value`` for ``<=``/``<``, ``value - limit`` for ``>=``/``>``."""
    return limit - value if comparator in ("<=", "<") else value - limit


def meets(comparator: str, value: float, limit: float) -> bool:
    return {"<=": value <= limit, "<": value < limit, ">=": value >= limit, ">": value > limit}[comparator]


def judge(criterion: CriterionConfig, series: dict, wheel: WheelLimits, drive: DriveParameters,
          reference: dict | None = None) -> CriterionResult:
    """One criterion on a run's series."""
    return judge_scaled(criterion, series, scale_of(criterion.scale, wheel, drive), reference)


def judge_scaled(criterion: CriterionConfig, series: dict, scale: float, reference: dict | None = None) -> CriterionResult:
    """:func:`judge` with the limit's scale given."""
    limit = criterion.limit * scale
    try:
        metric = compute(criterion.metric, series, criterion.signal, criterion.window, criterion.options,
                         criterion.unit, reference)
    except MetricError as exc:
        return CriterionResult(criterion, limit, None, None, NO_VALUE, None, str(exc))
    value = metric.value
    if value is None or not math.isfinite(value):
        note = "; ".join(metric.trace.notes) or "the metric has no value"
        return CriterionResult(criterion, limit, None, None, NO_VALUE, metric, note)
    ok = meets(criterion.comparator, value, limit)
    return CriterionResult(criterion, limit, value, margin(criterion.comparator, value, limit),
                           PASSED if ok else FAILED, metric)


def bench_setup(case: CaseConfig, program: Path, interface, wheel, device: str, rate_ns: int,
                drive: DriveParameters, wheel_limits: WheelLimits, *, wheel_index: int = 0, seed: int = 0,
                run_dir: Path | None = None, limits=None) -> BenchSetup:
    """The bench run of ``case``. A case that counts dropped steps gets
    the device period as its deadline (case RW-11)."""
    from .guard import Limits

    deadline = rate_ns * 1e-9 if any(c.metric == "dropped_steps" for c in case.criteria) else None
    initial = case.initial_speed * scale_of(case.initial_speed_scale, wheel_limits, drive)
    return BenchSetup(program=Path(program), interface=interface, wheel=wheel, device=device, rate_ns=int(rate_ns),
                      duration_s=case.duration_s, drive=drive, commands=profile(case, wheel_limits, drive),
                      initial_speed_rad_s=initial, wheel_index=wheel_index, seed=seed, limits=limits or Limits(),
                      run_dir=run_dir, deadline_s=deadline, faults=tuple(case.faults))


def wheel_limits(wheel) -> WheelLimits:
    """The wheel's limits as Basilisk's ``rwFactory`` makes them, without a
    simulation (the profile's scales need them before the run)."""
    from Basilisk.utilities import simIncludeRW

    from ..engine.fsw import _coerce_rw_kwargs

    params = wheel.params
    made = simIncludeRW.rwFactory().create(params.get("rw_type", "custom"), [float(v) for v in params["gsHat_B"]],
                                           **_coerce_rw_kwargs(params))
    return WheelLimits(float(made.Js), float(made.Omega_max) if made.Omega_max > 0.0 else math.inf,
                       float(made.u_max) if made.u_max > 0.0 else math.inf)


def run_closed_loop_case(case: CaseConfig, scenario, spacecraft: str, firmware: list, interface, rate_ns: int,
                         drive: DriveParameters, *, seed: int = 0, run_dir: Path | None = None,
                         model_base_dir: str | None = None, limits=None,
                         plant: tuple[str, tuple[str, ...]] = ("", ())) -> CaseResult:
    """Runs closed-loop ``case`` (design case RW-12): the scenario's own run
    at its own step as the reference, then the run copy with ``firmware``
    (a list of :class:`.closed_loop.Firmware`) on the wheels, each
    ``case.duration_s`` long, and judges the second against the first.
    ``plant``: where the drive's parameters come from, for the build
    journal (FT23-5)."""
    from .closed_loop import ClosedLoopError, ClosedLoopSetup, as_bench, judged_series, run_closed_loop
    from .guard import Limits

    setup = ClosedLoopSetup(scenario, spacecraft, list(firmware), interface, int(rate_ns), drive,
                            duration_s=case.duration_s, seed=seed, limits=limits or Limits(), run_dir=run_dir,
                            model_base_dir=model_base_dir, plant_path=plant[0], plant_keys=plant[1])
    try:
        reference = run_closed_loop(ClosedLoopSetup(**{**setup.__dict__, "firmware": [], "reference": True}))
        if not reference.ok:
            return CaseResult(case, None, error=f"the reference run failed: {reference.error}")
        result = run_closed_loop(setup)
    except ClosedLoopError as exc:
        return CaseResult(case, None, error=str(exc))
    bench = as_bench(result)
    if not result.ok:
        return CaseResult(case, bench, error=result.error)
    ref_series, _ = judged_series(reference)
    judged = [judge(c, bench.series, bench.wheel, drive, ref_series) for c in case.criteria]
    return CaseResult(case, bench, judged)


def run_case(case: CaseConfig, program: Path, interface, wheel, device: str, rate_ns: int,
             drive: DriveParameters, *, wheel_index: int = 0, seed: int = 0, run_dir: Path | None = None,
             reference: dict | None = None, limits=None) -> CaseResult:
    """Runs ``case`` on the bench and judges it."""
    if case.kind != "bench":
        return CaseResult(case, None, error="a closed-loop case runs in the scenario's SIL run, not on the bench")
    try:
        found = wheel_limits(wheel)
        setup = bench_setup(case, program, interface, wheel, device, rate_ns, drive, found, wheel_index=wheel_index,
                            seed=seed, run_dir=run_dir, limits=limits)
    except (ValueError, SystemExit) as exc:
        return CaseResult(case, None, error=str(exc) or "Basilisk's rwFactory refused the wheel")
    result = run_bench(setup)
    if not result.ok:
        return CaseResult(case, result, error=result.error)
    judged = [judge(c, result.series, result.wheel, drive, reference) for c in case.criteria]
    return CaseResult(case, result, judged)
