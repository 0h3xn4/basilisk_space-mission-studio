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
"""The metric library of firmware-in-the-loop test cases (design section
9.2, decisions FM-1 to FM-8).

Each metric is a function of a case's recorded series (one sample per
device step, ``fil.bench``) over the criterion's window. It gives a value
and a :class:`..engine.trace.Trace` with its equation (catalogue id
``fil.<metric>``), its inputs and the sample where it happened. The
model page is ``docs/models/firmware-in-the-loop.md``.

No Basilisk, no GUI.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..engine.trace import Quantity, Trace, helper

_OWN = "SpaceMissionStudio's own"
#: The catalogue id of each metric (engine.equations).
EQUATIONS = {
    "rise_time": "fil.rise_time", "overshoot": "fil.overshoot", "settling_time": "fil.settling_time",
    "steady_state_error": "fil.steady_state_error", "max_abs": "fil.max_abs", "min": "fil.min", "max": "fil.max",
    "rms_error": "fil.rms_error", "flag_latency": "fil.flag_latency", "sign_changes_rate": "fil.sign_changes_rate",
    "step_time_p99": "fil.step_time_p99", "dropped_steps": "fil.dropped_steps",
    "unwritten_steps": "fil.unwritten_steps", "max_residual": "fil.max_residual",
    "ratio_to_reference": "fil.ratio_to_reference", "change": "fil.change", "mean": "fil.mean",
    "longest_near_zero": "fil.longest_near_zero", "target_step_time_p99": "fil.target_step_time_p99",
    "budget_overruns": "fil.budget_overruns",
}
#: The command that a recorded signal follows (rms_error, steady_state_error).
COMMAND_OF = {"motor_torque_Nm": "cmd_torque_Nm", "wheel_speed_rad_s": "cmd_speed_rad_s",
              "speed_meas_rad_s": "cmd_speed_rad_s", "motor_current_A": "current_cmd_A",
              "motor_current_mean_A": "current_cmd_A", "motor_voltage_V": "voltage_cmd_V",
              # The magnetorquer's rods (slice FIL-30): each rod's dipole and coil current.
              **{f"dipole_Am2[{i}]": f"dipole_cmd_Am2[{i}]" for i in range(3)},
              **{f"coil_current_A[{i}]": f"current_cmd_A[{i}]" for i in range(3)},
              **{f"coil_current_mean_A[{i}]": f"current_cmd_A[{i}]" for i in range(3)},
              # The thrusters (slice FIL-31): each one's impulse in a step and in all.
              **{f"impulse_Ns[{i}]": f"impulse_cmd_Ns[{i}]" for i in range(8)},
              **{f"impulse_total_Ns[{i}]": f"impulse_cmd_total_Ns[{i}]" for i in range(8)}}
#: Metrics that read a fixed series, whatever the criterion's signal.
FIXED_SIGNAL = {"step_time_p99": "step_time_us", "dropped_steps": "dropped", "unwritten_steps": "unwritten",
                "target_step_time_p99": "step_time_us", "budget_overruns": "step_time_us"}
FINAL_FRACTION = 0.1  # [-] the final value: the mean over the last 10 % of the window (design section 9.2)
DEFAULT_BAND = 0.02  # [-] settling_time's band: 2 % of the step
DEFAULT_ZERO_BAND = 0.1  # longest_near_zero's band about zero, in the signal's unit


class MetricError(ValueError):
    """The metric cannot be computed from these series; the text says why."""


@dataclass(frozen=True)
class MetricValue:
    """A metric's value (None: not reached, e.g. a flag never set), the
    time of the sample where it happened, and its trace."""

    value: float | None
    time_s: float | None
    trace: Trace


@dataclass(frozen=True)
class Window:
    """The samples of a criterion's window."""

    t: np.ndarray  # [s]
    start_s: float  # [s]
    end_s: float  # [s]
    first: int  # index of the first sample in the full series


def window(time_s: np.ndarray, bounds: list | None) -> Window:
    """The samples inside ``bounds`` ([start, end] in [s]; None: all)."""
    start, end = (float(time_s[0]), float(time_s[-1])) if bounds is None else (float(bounds[0]), float(bounds[1]))
    tolerance = 1e-9  # [s]
    keep = np.flatnonzero((time_s >= start - tolerance) & (time_s <= end + tolerance))
    if keep.size == 0:
        raise MetricError(f"no sample between {start:g} s and {end:g} s")
    return Window(time_s[keep], start, end, int(keep[0]))


def _q(name: str, symbol: str, value, unit: str, source: str = "") -> Quantity:
    return Quantity(name, symbol, None if value is None or (isinstance(value, float) and math.isnan(value))
                    else (float(value) if isinstance(value, (float, np.floating)) else value), unit, source)


@helper
def _trace(metric: str, quantity: str, symbol: str, value, unit: str, equation: str, inputs, intermediates=(),
           notes=()) -> Trace:
    equation_id = EQUATIONS[metric]
    shown = None if value is None else float(value)
    return Trace(quantity, symbol, shown, unit, equation, _OWN, tuple(inputs), tuple(intermediates), tuple(notes),
                 equation_id=equation_id)


def _crossing(t: np.ndarray, y: np.ndarray, level: float, rising: bool) -> float | None:
    """The first time ``y`` reaches ``level`` (linear between samples)."""
    reached = y >= level if rising else y <= level
    hits = np.flatnonzero(reached)
    if hits.size == 0:
        return None
    k = int(hits[0])
    if k == 0:
        return float(t[0])
    y0, y1 = y[k - 1], y[k]
    fraction = 0.0 if y1 == y0 else (level - y0) / (y1 - y0)
    return float(t[k - 1] + fraction * (t[k] - t[k - 1]))


def _final(y: np.ndarray) -> float:
    count = max(1, int(math.ceil(FINAL_FRACTION * y.size)))
    return float(np.mean(y[-count:]))


def _step_inputs(win: Window, y: np.ndarray, signal: str, unit: str):
    initial, final = float(y[0]), _final(y)
    return initial, final, [_q("window start", "t_0", win.start_s, "[s]"), _q("window end", "t_1", win.end_s, "[s]"),
                            _q(f"{signal} at the window start", "y_0", initial, unit),
                            _q(f"{signal}, final value (mean of the last 10 % of the window)", "y_f", final, unit)]


# --------------------------------------------------------------------------- the metrics

def rise_time(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    initial, final, inputs = _step_inputs(win, y, signal, unit)
    step = final - initial
    if step == 0.0:
        raise MetricError(f"{signal} makes no step in the window (y_0 = y_f = {final:g})")
    rising = step > 0.0
    t10 = _crossing(win.t, y, initial + 0.1 * step, rising)
    t90 = _crossing(win.t, y, initial + 0.9 * step, rising)
    value = None if t10 is None or t90 is None else t90 - t10
    return MetricValue(value, t90, _trace("rise_time", f"Rise time of {signal}", "t_r", value, "[s]",
                                          "t_r = t(y_0 + 0.9 (y_f - y_0)) - t(y_0 + 0.1 (y_f - y_0))", inputs,
                                          [_q("10 % crossing", "t_10", t10, "[s]"), _q("90 % crossing", "t_90", t90,
                                                                                       "[s]")]))


def overshoot(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    initial, final, inputs = _step_inputs(win, y, signal, unit)
    step = final - initial
    if step == 0.0:
        raise MetricError(f"{signal} makes no step in the window (y_0 = y_f = {final:g})")
    past = (y - final) * math.copysign(1.0, step)
    k = int(np.argmax(past))
    value = max(0.0, float(past[k])) / abs(step) * 100.0  # [%]
    return MetricValue(value, float(win.t[k]), _trace("overshoot", f"Overshoot of {signal}", "OS", value, "[%]",
                                                      "OS = 100 max(0, max(sign(y_f - y_0) (y - y_f))) / |y_f - y_0|",
                                                      inputs, [_q("largest excursion past y_f", "e_max", past[k],
                                                                  unit)]))


def settling_time(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    initial, final, inputs = _step_inputs(win, y, signal, unit)
    band_fraction = float(options.get("band", DEFAULT_BAND))
    band = band_fraction * abs(final - initial) if "band_abs" not in options else float(options["band_abs"])
    if band <= 0.0:
        raise MetricError(f"{signal} makes no step in the window; give the band in options.band_abs")
    outside = np.flatnonzero(np.abs(y - final) > band)
    if outside.size == 0:
        value, at = 0.0, win.start_s
    else:
        k = int(outside[-1])
        at = float(win.t[min(k + 1, y.size - 1)])
        value = at - win.start_s
    inputs.append(_q("band about y_f", "b", band, unit))
    return MetricValue(value, at, _trace("settling_time", f"Settling time of {signal}", "t_s", value, "[s]",
                                         "t_s = (first sample after the last one with |y - y_f| > b) - t_0", inputs))


def _command(signal: str, context: dict, win: Window, y: np.ndarray) -> tuple[str, np.ndarray]:
    name = COMMAND_OF.get(signal)
    series = context["series"]
    if name is None or name not in series:
        raise MetricError(f"{signal} follows no command; the error metrics need one of "
                          f"{', '.join(sorted(COMMAND_OF))}")
    return name, series[name][win.first:win.first + y.size]


def steady_state_error(win: Window, y: np.ndarray, signal: str, unit: str, options: dict,
                       context: dict) -> MetricValue:
    name, command = _command(signal, context, win, y)
    count = max(1, int(math.ceil(FINAL_FRACTION * y.size)))
    error = float(np.mean(command[-count:] - y[-count:]))
    value, shown_unit = abs(error), unit
    inputs = [_q("window", "t_0..t_1", f"{win.start_s:g} to {win.end_s:g}", "[s]"),
              _q(f"mean of {name} over the last 10 %", "c_f", float(np.mean(command[-count:])), unit)]
    equation = "e_ss = |mean(c - y)| over the last 10 % of the window"
    if options.get("percent"):
        reference = abs(float(np.mean(command[-count:])))
        if reference == 0.0:
            raise MetricError(f"{name} is 0 at the end of the window: no percentage of it")
        value, shown_unit = value / reference * 100.0, "[%]"
        equation = "e_ss = 100 |mean(c - y)| / |mean(c)| over the last 10 % of the window"
    return MetricValue(value, float(win.t[-1]), _trace("steady_state_error", f"Steady-state error of {signal}",
                                                       "e_ss", value, shown_unit, equation, inputs))


@helper
def _extreme(metric: str, win: Window, y: np.ndarray, signal: str, unit: str) -> MetricValue:
    values = {"max_abs": np.abs(y), "min": y, "max": y}[metric]
    k = int(np.argmin(values)) if metric == "min" else int(np.argmax(values))
    value = float(values[k])
    text = {"max_abs": "y_max = max |y|", "min": "y_min = min y", "max": "y_max = max y"}[metric]
    quantity = {"max_abs": "Largest magnitude", "min": "Smallest value", "max": "Largest value"}[metric]
    return MetricValue(value, float(win.t[k]), _trace(metric, f"{quantity} of {signal}", text.split(" ")[0], value,
                                                      unit, f"{text} over the window",
                                                      [_q("window start", "t_0", win.start_s, "[s]"),
                                                       _q("window end", "t_1", win.end_s, "[s]")]))


def max_abs(win, y, signal, unit, options, context) -> MetricValue:
    return _extreme("max_abs", win, y, signal, unit)


def minimum(win, y, signal, unit, options, context) -> MetricValue:
    return _extreme("min", win, y, signal, unit)


def maximum(win, y, signal, unit, options, context) -> MetricValue:
    return _extreme("max", win, y, signal, unit)


def mean(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    value = float(np.mean(y))
    return MetricValue(value, None, _trace("mean", f"Mean of {signal}", "y_mean", value, unit,
                                           "y_mean = sum(y) / N over the window",
                                           [_q("samples", "N", int(y.size), "[-]")]))


def change(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    value = float(y[-1] - y[0])
    return MetricValue(value, float(win.t[-1]), _trace("change", f"Change of {signal}", "dy", value, unit,
                                                       "dy = y(t_1) - y(t_0)",
                                                       [_q(f"{signal} at the window start", "y(t_0)", y[0], unit),
                                                        _q(f"{signal} at the window end", "y(t_1)", y[-1], unit)]))


def rms_error(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    name, command = _command(signal, context, win, y)
    value = float(np.sqrt(np.mean((command - y) ** 2)))
    return MetricValue(value, None, _trace("rms_error", f"RMS error of {signal} against {name}", "e_rms", value,
                                           unit, "e_rms = sqrt(mean((c - y)^2)) over the window",
                                           [_q("command", "c", name, "[-]"), _q("samples", "N", int(y.size), "[-]")]))


def flag_latency(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    """From the event to the first sample with the bit set. The event is
    ``options.event_s`` (a time), or the first time the wheel speed's
    magnitude passes ``options.speed_above`` [rad/s]."""
    if "bit" not in options:
        raise MetricError("flag_latency needs options.bit (0 to 31)")
    bit = int(options["bit"])
    flags = y.astype(np.int64)
    inputs = [_q("bit", "b", bit, "[-]")]
    if "event_s" in options:
        event = float(options["event_s"])
        inputs.append(_q("event time", "t_e", event, "[s]"))
    elif "speed_above" in options:
        speed = np.abs(context["series"]["wheel_speed_rad_s"][win.first:win.first + y.size])
        event = _crossing(win.t, speed, float(options["speed_above"]), True)
        inputs.append(_q("wheel speed threshold", "w_e", float(options["speed_above"]), "[rad/s]"))
        inputs.append(_q("time the wheel speed passed it", "t_e", event, "[s]"))
    else:
        raise MetricError("flag_latency needs options.event_s or options.speed_above")
    if event is None:
        return MetricValue(None, None, _trace("flag_latency", f"Latency of {signal} bit {bit}", "t_lat", None, "[s]",
                                              "t_lat = t(first sample with bit b set, at or after t_e) - t_e", inputs,
                                              notes=("the event did not happen in the window",)))
    after = np.flatnonzero((win.t >= event - 1e-9) & ((flags >> bit) & 1 == 1))
    at = float(win.t[after[0]]) if after.size else None
    value = None if at is None else at - event
    notes = () if at is not None else ("the bit was not set after the event",)
    return MetricValue(value, at, _trace("flag_latency", f"Latency of {signal} bit {bit}", "t_lat", value, "[s]",
                                         "t_lat = t(first sample with bit b set, at or after t_e) - t_e", inputs,
                                         notes=notes))


def sign_changes_rate(win: Window, y: np.ndarray, signal: str, unit: str, options: dict,
                      context: dict) -> MetricValue:
    signs = np.sign(y)
    signs = signs[signs != 0]
    changes = int(np.count_nonzero(signs[1:] != signs[:-1])) if signs.size > 1 else 0
    duration = float(win.t[-1] - win.t[0])
    if duration <= 0.0:
        raise MetricError("the window holds one sample: no rate")
    value = changes / duration
    return MetricValue(value, None, _trace("sign_changes_rate", f"Sign changes of {signal} per second", "f_sc", value,
                                           "[1/s]", "f_sc = (sign changes, zeros skipped) / (t_last - t_first)",
                                           [_q("sign changes", "n", changes, "[-]"),
                                            _q("duration", "T", duration, "[s]")]))


def step_time_p99(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    answered = y[~np.isnan(y)]
    if answered.size == 0:
        raise MetricError("no step was answered in the window")
    value = float(np.percentile(answered, 99.0))
    return MetricValue(value, None, _trace("step_time_p99", "The program's own step time, 99th percentile", "t_99",
                                           value, "[us]", "t_99 = percentile(step time, 99) over the answered steps",
                                           [_q("answered steps", "N", int(answered.size), "[-]")],
                                           notes=("the step time depends on the host's CPU and the compiler",)))


def _budget_scale(options: dict) -> float:
    """The host-to-target factor of the step-time budget (slice FIL-41):
    the device takes ``scale`` times the host's step time; 1 by default."""
    scale = float(options.get("scale", 1.0))
    if not scale > 0.0:
        raise MetricError(f"the budget's scale must be over 0, not {scale:g}")
    return scale


def _answered(y: np.ndarray) -> np.ndarray:
    answered = y[~np.isnan(y)]
    if answered.size == 0:
        raise MetricError("no step was answered in the window")
    return answered


def target_step_time_p99(win: Window, y: np.ndarray, signal: str, unit: str, options: dict,
                         context: dict) -> MetricValue:
    """The program's own step time, 99th percentile, times the budget's
    host-to-target ``scale`` (slice FIL-41)."""
    scale = _budget_scale(options)
    host = float(np.percentile(_answered(y), 99.0))
    value = host * scale
    return MetricValue(value, None, _trace("target_step_time_p99", "The step time on the target, 99th percentile",
                                           "t_99,target", value, "[us]", "t_99,target = S * percentile(step time, 99)",
                                           [_q("host step time, 99th percentile", "t_99", host, "[us]"),
                                            _q("host-to-target scale", "S", scale, "[-]")],
                                           notes=("an estimate: the host's time times the scale you set",)))


def budget_overruns(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    """The steps whose step time on the target (the host's times the
    budget's ``scale``) is over the device period, or over ``period_us``
    when the options give it (slice FIL-41): the steps a device of that
    speed would drop."""
    scale = _budget_scale(options)
    answered = _answered(y)
    if "period_us" in options:
        period = float(options["period_us"])
    elif win.t.size >= 2:
        period = float(np.median(np.diff(win.t))) * 1e6
    else:
        raise MetricError("the window has one step: give the device period as the option period_us")
    value = float(np.count_nonzero(answered * scale > period))
    return MetricValue(value, None, _trace("budget_overruns", "Steps over the budget on the target", "N_over", value,
                                           "[-]", "N_over = the count of steps with S * step time > T",
                                           [_q("host-to-target scale", "S", scale, "[-]"),
                                            _q("budget: the device period", "T", period, "[us]"),
                                            _q("answered steps", "N", int(answered.size), "[-]")],
                                           notes=("an estimate: the host's time times the scale you set",)))


@helper
def _count(metric: str, win: Window, y: np.ndarray) -> MetricValue:
    value = float(np.nansum(y))
    what = {"dropped_steps": "Dropped steps (later than the deadline)",
            "unwritten_steps": "Steps with an output not written"}[metric]
    return MetricValue(value, None, _trace(metric, what, "N", value, "[-]", "N = the count over the window",
                                           [_q("steps", "N_all", int(y.size), "[-]")]))


def dropped_steps(win, y, signal, unit, options, context) -> MetricValue:
    return _count("dropped_steps", win, y)


def unwritten_steps(win, y, signal, unit, options, context) -> MetricValue:
    return _count("unwritten_steps", win, y)


def _reference(signal: str, win: Window, context: dict) -> np.ndarray:
    reference = context.get("reference")
    if reference is None or signal not in reference or "time_s" not in reference:
        raise MetricError(f"no reference run with {signal}: run the reference case first")
    return np.interp(win.t, reference["time_s"], reference[signal])


def max_residual(win: Window, y: np.ndarray, signal: str, unit: str, options: dict, context: dict) -> MetricValue:
    residual = np.abs(y - _reference(signal, win, context))
    k = int(np.argmax(residual))
    value = float(residual[k])
    return MetricValue(value, float(win.t[k]), _trace("max_residual", f"Largest difference of {signal} from the "
                                                      "reference run", "r_max", value, unit,
                                                      "r_max = max |y - y_ref| over the window (y_ref linear between "
                                                      "its samples)", [_q("samples", "N", int(y.size), "[-]")]))


def ratio_to_reference(win: Window, y: np.ndarray, signal: str, unit: str, options: dict,
                       context: dict) -> MetricValue:
    """The final value's magnitude (``options.of_max``: the largest
    magnitude) over the reference run's same figure."""
    ref = _reference(signal, win, context)
    if options.get("of_max"):
        own, theirs, what = float(np.max(np.abs(y))), float(np.max(np.abs(ref))), "max |y|"
    else:
        own, theirs, what = abs(float(y[-1])), abs(float(ref[-1])), "|y(t_1)|"
    if theirs == 0.0:
        raise MetricError(f"the reference run's {what} of {signal} is 0: no ratio")
    value = own / theirs
    return MetricValue(value, float(win.t[-1]), _trace("ratio_to_reference", f"{signal} against the reference run",
                                                       "k", value, "[-]", f"k = {what} / ({what} of the reference run)",
                                                       [_q("this run", "a", own, unit),
                                                        _q("the reference run", "a_ref", theirs, unit)]))


def longest_near_zero(win: Window, y: np.ndarray, signal: str, unit: str, options: dict,
                      context: dict) -> MetricValue:
    band = float(options.get("band", DEFAULT_ZERO_BAND))
    near = np.abs(y) <= band
    longest, start_of_run, at = 0.0, None, None
    for k, inside in enumerate(near):
        if inside and start_of_run is None:
            start_of_run = k
        if start_of_run is not None and (not inside or k == near.size - 1):
            end = k if inside else k - 1
            length = float(win.t[end] - win.t[start_of_run])
            if length > longest:
                longest, at = length, float(win.t[start_of_run])
            start_of_run = None
    return MetricValue(longest, at, _trace("longest_near_zero", f"Longest time of {signal} near zero", "T_0", longest,
                                           "[s]", "T_0 = the longest run of samples with |y| <= b, last minus first",
                                           [_q("band about zero", "b", band, unit)]))


METRICS = {
    "rise_time": rise_time, "overshoot": overshoot, "settling_time": settling_time,
    "steady_state_error": steady_state_error, "max_abs": max_abs, "min": minimum, "max": maximum,
    "rms_error": rms_error, "flag_latency": flag_latency, "sign_changes_rate": sign_changes_rate,
    "step_time_p99": step_time_p99, "dropped_steps": dropped_steps, "unwritten_steps": unwritten_steps,
    "max_residual": max_residual, "ratio_to_reference": ratio_to_reference, "change": change, "mean": mean,
    "longest_near_zero": longest_near_zero, "target_step_time_p99": target_step_time_p99,
    "budget_overruns": budget_overruns,
}


def compute(metric: str, series: dict[str, np.ndarray], signal: str, bounds: list | None = None,
            options: dict | None = None, unit: str = "", reference: dict | None = None) -> MetricValue:
    """``metric`` of ``signal`` over ``bounds``; :class:`MetricError` when
    the series cannot give it."""
    if metric not in METRICS:
        raise MetricError(f"no metric {metric!r}")
    name = FIXED_SIGNAL.get(metric, signal)
    if name not in series:
        raise MetricError(f"the run recorded no series {name!r}")
    win = window(series["time_s"], bounds)
    y = np.asarray(series[name][win.first:win.first + win.t.size], dtype=float)
    context = {"series": series, "reference": reference}
    return METRICS[metric](win, y, name, unit, dict(options or {}), context)
