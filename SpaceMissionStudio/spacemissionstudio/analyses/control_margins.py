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
"""Control margins: the gain margin and the delay margin of a spacecraft's
attitude loop, found in the time domain on the full simulation (42 review
I42-03; the method is the classic one, not 42's code).

The analysis runs the scenario again, shortened, with a gain and a delay
put between the attitude controller and the actuators
(``engine.loop_margin``), and raises the gain and then the delay until the
attitude error no longer dies away. Each run is a :class:`Trial`. The
nonlinear parts the simulation has (large-angle kinematics, actuator
limits, the sampled flight software, sensor noise) are all in the loop,
which a frequency-domain margin of the linear loop leaves out. Beside the
measured margins it gives the delay margin of the small-angle continuous
loop (:func:`predicted_delay_margin`), to set them against.

**How a run is judged.** A first run with gain 1 and no delay (the
baseline) gives when the attitude error has settled (``t_0``) and the
level it settles to (its noise floor). Every run lasts ``t_0`` plus
:data:`OBSERVED_PERIODS` periods of the loop's crossover frequency. The
time from ``t_0`` to the end is cut into four windows; a run is stable
when its error stays finite and the largest error of the last window is
below :data:`DECAY` times that of the first, or below the floor. Each
spacecraft starts with an extra body rate of :data:`KICK_ANGLE_RAD` times
the loop's natural frequency about each axis, so that a run that starts on
its reference still has an error to die away.

**Search.** The gain steps up by 3 dB from 1 to ``max_gain`` and down to
``min_gain``, and halves the step between the last stable and the first
unstable gain down to :data:`GAIN_RESOLUTION_DB`. The delay is a whole
number of flight software steps (the integration time step): it starts at
half the predicted margin, doubles while the loop stays stable, and then
bisects to one step or :data:`DELAY_RESOLUTION` of the delay, the larger.
The margins are the largest stable values found; the first unstable value
is beside each.

No GUI. Basilisk is needed for :func:`control_margins` only.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import dataclass, field, replace

import numpy as np

from ..engine import control_gains, designed_controller
from ..schema import firmware as firmware_schema
from ..schema.arms import all_segments

#: The error must fall to this fraction of the first window's largest in the last window.
DECAY = 0.5  # [-]
#: Periods of the crossover frequency each run lasts after the baseline has settled.
OBSERVED_PERIODS = 12  # [-]
#: The extra initial body rate about each axis is this angle times the loop's natural frequency.
KICK_ANGLE_RAD = math.radians(1.0)  # [rad]
#: The gain search stops when the last stable and the first unstable gain are this close.
GAIN_RESOLUTION_DB = 0.5  # [dB]
GAIN_STEP_DB = 3.0  # [dB] the first steps of the gain search
_SNAP_DB = 0.5  # [dB] a step this close to the limit goes to the limit
#: The delay search stops at one step or this fraction of the delay, the larger.
DELAY_RESOLUTION = 0.02  # [-]
#: The delay search gives up beyond this multiple of the predicted delay margin.
DELAY_SEARCH_LIMIT = 4.0  # [-]
#: The noise floor is this multiple of the baseline's largest error over its last tenth, plus FLOOR_RAD.
FLOOR_FACTOR = 3.0  # [-]
FLOOR_RAD = 1.0e-6  # [rad]
#: The baseline has settled when its error stays below this fraction of its peak (or twice its final level).
SETTLED_FRACTION = 0.02  # [-]


class ControlMarginsError(Exception):
    """The analysis cannot run for this spacecraft (no attitude controller, ...)."""


class Cancelled(Exception):
    """The caller asked to stop."""


def _finite(value: float) -> float | None:
    """``value``, or None when it is not finite (JSON has no NaN)."""
    return value if math.isfinite(value) else None


@dataclass(frozen=True)
class AxisPrediction:
    """The small-angle continuous loop about one axis: crossover frequency,
    phase margin and delay margin."""

    axis: str
    crossover_rad_s: float  # [rad/s]
    phase_margin_deg: float  # [deg]
    delay_margin_s: float  # [s] phase margin / crossover frequency


@dataclass
class Trial:
    """One run of the search."""

    kind: str  # "baseline", "gain" or "delay"
    gain: float  # [-]
    delay_steps: int  # [-]
    delay_s: float  # [s]
    stable: bool
    first_window_rad: float  # [rad] largest error in the first observed window
    last_window_rad: float  # [rad] largest error in the last observed window
    reason: str = ""

    @property
    def gain_db(self) -> float:
        return 20.0 * math.log10(self.gain) if self.gain > 0.0 else -math.inf

    def row(self) -> dict:
        return {"kind": self.kind, "gain": self.gain, "gain_db": self.gain_db, "delay_steps": self.delay_steps,
                "delay_s": self.delay_s, "stable": self.stable,
                "first_window_deg": _finite(math.degrees(self.first_window_rad)),
                "last_window_deg": _finite(math.degrees(self.last_window_rad)), "reason": self.reason}


@dataclass
class ControlMargins:
    """The margins of one spacecraft's attitude loop."""

    spacecraft: str
    step_s: float  # [s] the flight software step (its own rate, or the integration time step)
    gain_k: float  # [N*m]
    gain_p: float  # [N*m*s]
    responses: list = field(default_factory=list)  # control_gains.AxisResponse per axis
    predictions: list = field(default_factory=list)  # AxisPrediction per axis
    settle_s: float = 0.0  # [s] t_0, when the baseline has settled
    duration_s: float = 0.0  # [s] the length of each run
    floor_rad: float = 0.0  # [rad]
    max_gain: float = 10.0  # [-] the largest gain tried
    min_gain: float = 0.25  # [-] the smallest gain tried
    gain_margin: float | None = None  # [-] the largest stable gain found
    gain_unstable: float | None = None  # [-] the smallest gain above 1 found unstable, or None
    low_gain_margin: float | None = None  # [-] the smallest stable gain found
    low_gain_unstable: float | None = None  # [-] the largest gain below 1 found unstable, or None
    delay_margin_steps: int | None = None  # [-] the largest stable delay found
    delay_unstable_steps: int | None = None  # [-] the smallest unstable delay found, or None
    trials: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    # The bandwidth and damping K and P were worked out from (control_design, decision GD-1), or None.
    design: object = None
    design_rows: list = field(default_factory=list)  # control_gains.design_rows: (label, value, unit)
    loop: object = None  # designed_controller.Loop of the user's own table, or None

    @property
    def predicted_delay_margin_s(self) -> float | None:
        return min((p.delay_margin_s for p in self.predictions), default=None)

    @property
    def delay_margin_s(self) -> float | None:
        return None if self.delay_margin_steps is None else self.delay_margin_steps * self.step_s

    @property
    def delay_unstable_s(self) -> float | None:
        return None if self.delay_unstable_steps is None else self.delay_unstable_steps * self.step_s

    @staticmethod
    def _db(value: float | None) -> float | None:
        return None if value is None or value <= 0.0 else 20.0 * math.log10(value)

    def summary_rows(self) -> list[tuple[str, str, str]]:
        """(label, value, unit) rows: the margins and what they are set against."""

        def text(value, digits=".3g"):
            return "" if value is None else format(value, digits)

        upper = (f"> {text(self._db(self.max_gain))}" if self.gain_unstable is None and self.gain_margin is not None
                 else text(self._db(self.gain_margin)))
        lower = (f"< {text(self._db(self.min_gain))}" if self.low_gain_unstable is None
                 and self.low_gain_margin is not None else text(self._db(self.low_gain_margin)))
        delay = text(self.delay_margin_s)
        if self.delay_unstable_steps is None and self.delay_margin_steps is not None:
            delay = f"> {delay}"
        rows = [("Gain margin (upper)", upper, "dB"), ("Gain margin (lower)", lower, "dB"),
                ("Delay margin", delay, "s")]
        if self.delay_unstable_s is not None:
            rows.append(("First unstable delay", text(self.delay_unstable_s), "s"))
        rows += [("Predicted delay margin (small-angle loop)", text(self.predicted_delay_margin_s), "s"),
                 ("Flight software step", text(self.step_s), "s"),
                 ("Length of each run", text(self.duration_s, ".4g"), "s")]
        return rows

    def to_record(self) -> dict:
        """A plain dict (for JSON)."""
        return {
            "spacecraft": self.spacecraft, "step_s": self.step_s, "gain_k": self.gain_k, "gain_p": self.gain_p,
            "responses": [{"axis": r.axis, "inertia_kg_m2": r.inertia_kg_m2,
                           "natural_frequency_hz": r.natural_frequency_hz, "damping": r.damping,
                           "settling_time_s": r.settling_time_s, "overshoot": r.overshoot} for r in self.responses],
            "predictions": [{"axis": p.axis, "crossover_rad_s": p.crossover_rad_s,
                             "phase_margin_deg": p.phase_margin_deg, "delay_margin_s": p.delay_margin_s}
                            for p in self.predictions],
            "settle_s": self.settle_s, "duration_s": self.duration_s, "floor_rad": self.floor_rad,
            "max_gain": self.max_gain, "min_gain": self.min_gain,
            "gain_margin": self.gain_margin, "gain_margin_db": self._db(self.gain_margin),
            "gain_unstable": self.gain_unstable, "low_gain_margin": self.low_gain_margin,
            "low_gain_unstable": self.low_gain_unstable,
            "delay_margin_s": self.delay_margin_s, "delay_unstable_s": self.delay_unstable_s,
            "predicted_delay_margin_s": self.predicted_delay_margin_s,
            "trials": [t.row() for t in self.trials], "notes": list(self.notes),
            **({"design": {"natural_frequency_hz": self.design.natural_frequency_hz,
                           "damping_ratio": self.design.damping_ratio, "inertia_axis": self.design.inertia_axis}}
               if self.design is not None else {})}


def predicted_delay_margin(axis: str, gain_k: float, gain_p: float, inertia_kg_m2: float) -> AxisPrediction | None:
    """The delay margin of the small-angle continuous loop about one axis,
    open loop ``L(s) = (P s + K / 4) / (I s^2)``: the crossover frequency
    ``w_c`` where ``|L| = 1``, ``w_c^2 = (a + sqrt(a^2 + 4 b^2)) / 2`` with
    ``a = (P / I)^2`` and ``b = K / (4 I)``; the phase margin
    ``atan(4 P w_c / K)``; the delay margin ``phase margin / w_c``."""
    if not (gain_k > 0.0 and gain_p > 0.0 and inertia_kg_m2 > 0.0):
        return None
    a = (gain_p / inertia_kg_m2) ** 2  # [1/s^2]
    b = gain_k / (4.0 * inertia_kg_m2)  # [1/s^2]
    crossover = math.sqrt((a + math.sqrt(a * a + 4.0 * b * b)) / 2.0)  # [rad/s]
    phase = math.atan(4.0 * gain_p * crossover / gain_k)  # [rad]
    return AxisPrediction(axis, crossover, math.degrees(phase), phase / crossover)


def controlled_spacecraft(scenario) -> list[str]:
    """The spacecraft that have an attitude controller (``fsw_mode`` or
    ``comms_pointing``) in a full-attitude scenario."""
    if scenario.simulation_mode == "orbit_only":
        return []
    return [sc.name for sc in scenario.spacecraft if sc.fsw_mode is not None or sc.comms_pointing is not None]


def prepare(scenario, name: str) -> ControlMargins:
    """The analysis before any run: the gains, the read-out and the
    predictions (no Basilisk)."""
    from ..engine.solar_arrays import fsw_inertia_kg_m2

    if name not in controlled_spacecraft(scenario):
        raise ControlMarginsError(f"{name}: no attitude controller (set fsw_mode or comms_pointing, in a "
                                  "full-attitude scenario)")
    sc = next(s for s in scenario.spacecraft if s.name == name)
    inertia = fsw_inertia_kg_m2(sc)
    if designed_controller.of_spacecraft(sc) is not None:
        return _prepare_designed(sc, inertia, ControlMargins(name, scenario.sim_settings.fsw_rate_s(), 0.0, 0.0))
    gains, chain_notes = control_gains.loop_gains(sc, inertia)
    result = ControlMargins(name, scenario.sim_settings.fsw_rate_s(), gains["K"], gains["P"])  # TRATE-5
    result.responses = control_gains.loop_response(sc, inertia)
    axis_gains = [(axis, float(inertia[k]), control_gains.loop_gains(sc, inertia, float(inertia[k]))[0])
                  for axis, k in (("x", 0), ("y", 4), ("z", 8))]
    result.predictions = [p for p in (predicted_delay_margin(axis, of_axis["K"], of_axis["P"], moment)
                                      for axis, moment, of_axis in axis_gains) if p is not None]
    if not result.responses or not result.predictions:
        raise ControlMarginsError(f"{name}: K, P and the inertia must be positive for a margin test (a steering law with "
                                  "too large a K1 for the rate servo's P gives a negative K)")
    if float(sc.control_params.get("Ki", -1.0)) >= 0.0:
        result.notes.append("integral feedback is on: the predicted delay margin leaves it out")
    result.notes += chain_notes
    result.notes += control_gains.gain_warnings(result.responses, result.step_s)
    if sc.control_design is not None:  # the design is on the hub's inertia, as the spacecraft form works it out
        result.design = sc.control_design
        result.design_rows = control_gains.design_rows(sc.control_design, sc.inertia_kg_m2)
        stale = control_gains.design_mismatch(sc.control_design, sc.control_params, sc.inertia_kg_m2)
        if stale:
            result.notes.append(stale)
        if all_segments(sc):
            result.notes.append("the design uses the hub's inertia; the read-out above includes the arms and booms "
                                "where they are at the start of the run")
        if sc.solar_arrays:
            result.notes.append("the design uses the hub's inertia; the solar arrays add to the inertia the flight "
                                "software sees, so the read-out above, which includes them, is a little slower")
    return result


def _prepare_designed(sc, inertia, result: ControlMargins) -> ControlMargins:
    """:func:`prepare` for the user's own table: the read-out is that of its
    sampled linear loop (``engine.designed_controller.linear``)."""
    config = designed_controller.of_spacecraft(sc)
    try:
        loop = designed_controller.linear(config, inertia, result.step_s)
    except ValueError as error:
        raise ControlMarginsError(f"{sc.name}: {error}") from error
    if not loop.stable or any(axis.crossover_hz is None for axis in loop.axes):
        raise ControlMarginsError(f"{sc.name}: the calculated loop of your own design is not stable about each axis, so it "
                                  "has no margins")
    result.loop = loop
    for axis, k in zip(loop.axes, (0, 4, 8)):
        moment = float(inertia[k])  # [kg*m^2]
        gains = designed_controller.equivalent(axis, moment)
        near = control_gains.axis_response(axis.axis, gains["K"], gains["P"], moment)
        result.responses.append(replace(near, settling_time_s=axis.settling_s or near.settling_time_s,
                                        overshoot=axis.overshoot))
        result.predictions.append(AxisPrediction(axis.axis, 2.0 * math.pi * axis.crossover_hz, axis.phase_margin_deg,
                                                 axis.delay_margin_s))
        result.gain_k, result.gain_p = result.gain_k + gains["K"] / 3.0, result.gain_p + gains["P"] / 3.0
    result.notes.append("K, P, frequency and damping are those of a standard controller with the crossover and the phase "
                        "margin of your own design")
    result.notes += control_gains.gain_warnings(result.responses, result.step_s)
    return result


def judge(time_s, error_rad, start_s: float, floor_rad: float) -> tuple[bool, float, float, str]:
    """``(stable, first window [rad], last window [rad], reason)`` of a run's
    attitude error after ``start_s`` (see the module docstring)."""
    t = np.asarray(time_s, dtype=float)
    e = np.asarray(error_rad, dtype=float)
    if not len(e):
        return False, math.nan, math.nan, "no attitude error was recorded"
    if not np.all(np.isfinite(e)):
        return False, math.inf, math.inf, "the attitude error became infinite or not a number"
    end = float(t[-1])
    edges = np.linspace(start_s, end, 5)
    first = e[(t >= edges[0]) & (t <= edges[1])]
    last = e[(t >= edges[3]) & (t <= edges[4])]
    m1 = float(first.max()) if len(first) else 0.0
    m4 = float(last.max()) if len(last) else 0.0
    if m4 <= floor_rad:
        return True, m1, m4, "settled to the noise floor"
    if m4 < DECAY * m1:
        return True, m1, m4, "the error dies away"
    return False, m1, m4, "the error does not die away"


def _settled(time_s, error_rad) -> tuple[float, float]:
    """``(t_0 [s], final level [rad])`` of the baseline's error: the last
    time it is above SETTLED_FRACTION of its peak and twice its final level,
    and its largest value over the last tenth."""
    t = np.asarray(time_s, dtype=float)
    e = np.asarray(error_rad, dtype=float)
    tail = e[t >= t[0] + 0.9 * (t[-1] - t[0])]
    final = float(tail.max()) if len(tail) else 0.0
    band = max(SETTLED_FRACTION * float(e.max()), 2.0 * final)
    above = np.flatnonzero(e > band)
    return (float(t[above[-1]]) if len(above) else float(t[0])), final


def _kicked(scenario, name: str, duration_s: float, responses) -> object:
    """A copy of ``scenario`` that lasts ``duration_s`` and gives ``name`` the kick."""
    copied = copy.deepcopy(scenario)
    copied.sim_settings.duration_days = duration_s / 86400.0
    firmware_schema.cut_to_duration(copied)
    sc = next(s for s in copied.spacecraft if s.name == name)
    kick = {r.axis: KICK_ANGLE_RAD * r.natural_frequency_rad_s for r in responses}  # [rad/s]
    sc.omega_bn_b_init_rad_s = [float(w) + kick.get(axis, 0.0) for w, axis in zip(sc.omega_bn_b_init_rad_s, "xyz")]
    return copied


def run_trial(scenario, name: str, gain: float, delay_steps: int, duration_s: float, responses,
              run: Callable | None = None) -> tuple[list, list, str]:
    """Run ``scenario`` (shortened, kicked) with the gain and delay on
    ``name``'s loop; ``(times [s], errors [rad], failure)``: the attitude
    error that ``engine.loop_margin`` logged, and why the run stopped early
    (empty when it did not). ``run(service)`` replaces ``service.run()``
    (tests)."""
    from ..engine.service import SimulationService

    service = SimulationService(_kicked(scenario, name, duration_s, responses),
                                loop_margin={name: (float(gain), int(delay_steps))})
    service.build_summary_level = 10  # logging.DEBUG: one build summary per trial would fill Run > Log
    failure = ""
    try:
        (run or SimulationService.run)(service)
    except Exception as exc:  # noqa: BLE001 -- an unstable loop may end the run any way; that is a result
        failure = f"the run stopped: {exc}"
    handle = service.spacecraft_handles.get(name) if hasattr(service, "spacecraft_handles") else None
    stage = getattr(handle, "loop_margin", None)
    if stage is None:
        if failure:
            return [], [], failure
        raise ControlMarginsError(f"{name}: the run built no attitude controller to test")
    return list(stage.time_s), list(stage.error_rad), failure


def control_margins(scenario, name: str, max_gain: float = 10.0, min_gain: float = 0.25,
                    progress: Callable[[str, int], None] | None = None,
                    cancelled: Callable[[], bool] | None = None, run: Callable | None = None) -> ControlMargins:
    """:class:`ControlMargins` of spacecraft ``name``. ``progress(text,
    trials done)`` after each run; ``cancelled()`` before each, raising
    :class:`Cancelled` when it returns True."""
    if not (max_gain > 1.0 and 0.0 < min_gain < 1.0):
        raise ControlMarginsError("the largest gain must be above 1 and the smallest between 0 and 1")
    result = prepare(scenario, name)
    result.max_gain, result.min_gain = float(max_gain), float(min_gain)
    step = result.step_s
    crossover = min(p.crossover_rad_s for p in result.predictions)  # [rad/s] the slowest axis
    observed = OBSERVED_PERIODS * 2.0 * math.pi / crossover  # [s]
    settling = max(r.settling_time_s for r in result.responses)  # [s]

    def trial(kind: str, gain: float, delay_steps: int) -> Trial:
        if cancelled is not None and cancelled():
            raise Cancelled()
        times, errors, failure = run_trial(scenario, name, gain, delay_steps, result.duration_s, result.responses,
                                           run)
        if failure:
            done = Trial(kind, gain, delay_steps, delay_steps * step, False, math.nan, math.nan, failure)
        else:
            stable, m1, m4, reason = judge(times, errors, result.settle_s, result.floor_rad)
            done = Trial(kind, gain, delay_steps, delay_steps * step, stable, m1, m4, reason)
        result.trials.append(done)
        if progress is not None:
            progress(f"{kind}: gain {gain:.3g}, delay {delay_steps * step:.4g} s: "
                     + ("stable" if done.stable else "unstable"), len(result.trials))
        return done

    # The baseline: when it settles, and its floor.
    result.duration_s = 3.0 * settling + observed
    if cancelled is not None and cancelled():
        raise Cancelled()
    times, errors, failure = run_trial(scenario, name, 1.0, 0, result.duration_s, result.responses, run)
    if failure or not errors or not np.all(np.isfinite(errors)):
        raise ControlMarginsError(f"{name}: the nominal loop (gain 1, no delay) did not finish: "
                                  f"{failure or 'its attitude error is not finite'}")
    settle, final = _settled(times, errors)
    if settle > 0.6 * result.duration_s:
        raise ControlMarginsError(f"{name}: the nominal loop's attitude error has not settled after "
                                  f"{settle:.4g} s of a {result.duration_s:.4g} s run, so there is no margin to "
                                  "measure; check the gains and the actuators first")
    result.settle_s = settle
    result.floor_rad = FLOOR_FACTOR * final + FLOOR_RAD
    if settle + observed > result.duration_s:  # longer runs: the baseline again at their length
        result.duration_s = settle + observed
        baseline = trial("baseline", 1.0, 0)
    else:
        stable, m1, m4, reason = judge(times, errors, settle, result.floor_rad)
        baseline = Trial("baseline", 1.0, 0, 0.0, stable, m1, m4, reason)
        result.trials.append(baseline)
        if progress is not None:
            progress("baseline: gain 1, no delay: " + ("stable" if stable else "unstable"), 1)
    if not baseline.stable:
        raise ControlMarginsError(f"{name}: the nominal loop is judged unstable ({baseline.reason})")

    _gain_search(result, trial, up=True)
    _gain_search(result, trial, up=False)
    _delay_search(result, trial)
    if result.gain_unstable is None:
        result.notes.append(f"no instability up to gain {result.max_gain:g} "
                            f"({20.0 * math.log10(result.max_gain):.3g} dB): the gain margin is at least that")
    return result


def _gain_search(result: ControlMargins, trial, up: bool) -> None:
    """Step the gain by GAIN_STEP_DB from 1 towards the limit; bisect (in dB)
    between the last stable and the first unstable gain."""
    limit_db = 20.0 * math.log10(result.max_gain if up else result.min_gain)
    sign = 1.0 if up else -1.0
    stable_db, unstable_db = 0.0, None
    k = 1
    while unstable_db is None:
        db = k * GAIN_STEP_DB
        db = sign * (abs(limit_db) if db > abs(limit_db) - _SNAP_DB else db)
        if trial("gain", 10.0 ** (db / 20.0), 0).stable:
            stable_db = db
            if abs(db) >= abs(limit_db):
                break
        else:
            unstable_db = db
        k += 1
    while unstable_db is not None and abs(unstable_db - stable_db) > GAIN_RESOLUTION_DB:
        db = 0.5 * (stable_db + unstable_db)
        if trial("gain", 10.0 ** (db / 20.0), 0).stable:
            stable_db = db
        else:
            unstable_db = db
    stable, unstable = 10.0 ** (stable_db / 20.0), (None if unstable_db is None else 10.0 ** (unstable_db / 20.0))
    if up:
        result.gain_margin, result.gain_unstable = stable, unstable
    else:
        result.low_gain_margin, result.low_gain_unstable = stable, unstable


def _delay_search(result: ControlMargins, trial) -> None:
    """Delays in whole steps: from half the predicted margin, doubling while
    stable, then bisecting (see the module docstring)."""
    predicted = result.predicted_delay_margin_s / result.step_s  # [-] steps
    limit = max(2, math.ceil(DELAY_SEARCH_LIMIT * predicted))
    stable, unstable = 0, None
    steps = max(1, round(0.5 * predicted))
    while steps <= limit:
        if trial("delay", 1.0, steps).stable:
            stable = steps
            steps *= 2
        else:
            unstable = steps
            break
    if unstable is None and stable < limit:
        if trial("delay", 1.0, limit).stable:
            stable = limit
        else:
            unstable = limit
    while unstable is not None and unstable - stable > max(1, round(DELAY_RESOLUTION * stable)):
        middle = (stable + unstable) // 2
        if trial("delay", 1.0, middle).stable:
            stable = middle
        else:
            unstable = middle
    result.delay_margin_steps, result.delay_unstable_steps = stable, unstable
    if unstable is None:
        result.notes.append(f"no instability up to a delay of {stable * result.step_s:.4g} s "
                            f"({DELAY_SEARCH_LIMIT:g} times the predicted margin)")


#: The model page of the control margins test, named in its record.
MODEL_PAGE = "docs/models/flight-software-and-navigation.md"


def record(result: ControlMargins, scenario) -> dict:
    """The analysis record of ``result`` (kind ``control_margins``), as the
    command line's ``--out`` and the page's Save write it."""
    from ..engine.analysis_records import _provenance

    return {"kind": "control_margins", "spacecraft": result.spacecraft, "model": {"page": MODEL_PAGE},
            "results": result.to_record(), "provenance": _provenance(scenario, {})}
