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
"""The table of a user's own controller (``schema.designed_controller``) and
what it gives (decision CTL-7).

* :func:`table`: the numbers that the law in C reads, at the flight
  software's step. The filters are made discrete with the bilinear transform,
  exact at their own frequency; so are continuous matrices.
* :func:`module`: Basilisk's module with that table.
* :func:`linear`: the loop near zero error, sampled as the run samples it: a
  rigid body whose torque is held for a step. It gives the stability, the
  margins about each axis, the frequency response and the step response.
  Limits, deadbands and sensor errors are not in it.

The numbers need numpy only; :func:`module` needs the extension.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..schema.attitude_names import SCHEMA_18_FSW_MODES
from ..schema.designed_controller import (AXES, MAX_FILTERS, MAX_STATES, DesignedControllerConfig,
                                          StateSpaceConfig, TorqueFilterConfig)
from ..schema.flight_software import CONTROL, DESIGNED
from . import control_gains

FREQUENCY_POINTS = 200  # [-] of the frequency response
RESPONSE_STEPS = 4000  # [-] at most, of the step response
SETTLING_BAND = 0.02  # [-] of the first error


@dataclass
class Table:
    """What the law in C reads (``fsw_export/app_modules/designedController.h``)."""

    gain: np.ndarray  # (3, 9) on the angle, the rate and the integral
    a: np.ndarray  # (n, n), discrete
    b: np.ndarray  # (n, 6)
    c: np.ndarray  # (3, n)
    filters: list = field(default_factory=list)  # (axes as bits, (b0, b1, b2, a1, a2))
    step_s: float = 1.0


def filter_coefficients(config: TorqueFilterConfig, step_s: float) -> tuple[float, ...]:
    """``(b0, b1, b2, a1, a2)`` of ``config`` at ``step_s``: the bilinear
    transform, with the filter's own frequency kept."""
    w = 2.0 * math.pi * config.frequency_hz  # [rad/s]
    middle = w  # [rad/s] where the transform is exact
    if config.kind == "low_pass":
        top, bottom = (0.0, 0.0, w), (0.0, 1.0, w)
    elif config.kind == "low_pass_2":
        top, bottom = (0.0, 0.0, w * w), (1.0, 2.0 * config.damping * w, w * w)
    elif config.kind == "notch":
        wide = 2.0 * config.damping * w
        top, bottom = (1.0, config.depth * wide, w * w), (1.0, wide, w * w)
    else:
        pole = 2.0 * math.pi * float(config.pole_hz or 0.0)  # [rad/s]; the checks ask for one
        top, bottom, middle = (0.0, 1.0 / w, 1.0), (0.0, 1.0 / pole, 1.0), math.sqrt(w * pole)
    if middle * step_s >= math.pi:
        raise ValueError(f"the filter at {middle / (2.0 * math.pi):.4g} Hz needs a step shorter than "
                         f"{math.pi / middle:.4g} s: the flight software runs every {step_s:g} s")
    k = middle / math.tan(0.5 * middle * step_s)  # [1/s]: s becomes k (1 - 1/z) / (1 + 1/z)

    def discrete(two: float, one: float, zero: float) -> np.ndarray:
        if config.kind in ("low_pass", "lead_lag"):  # first order: no common factor 1 + 1/z
            return np.array([one * k + zero, zero - one * k, 0.0])
        return np.array([two * k * k + one * k + zero, 2.0 * (zero - two * k * k), two * k * k - one * k + zero])

    over, under = discrete(*top), discrete(*bottom)
    return tuple(float(v) for v in (*over / under[0], *under[1:] / under[0]))


def _states(given: StateSpaceConfig, step_s: float) -> tuple[np.ndarray, ...]:
    """``(A, B, C, D)`` at ``step_s``."""
    a, b, c = (np.array(m, dtype=float) for m in (given.a, given.b, given.c))
    d = np.array(given.d, dtype=float) if given.d else np.zeros((3, 6))
    if given.sample_time_s > 0.0:
        if not math.isclose(given.sample_time_s, step_s, rel_tol=1e-9):
            raise ValueError(f"the matrices are for a step of {given.sample_time_s:g} s, and the flight software runs "
                             f"every {step_s:g} s: set the same step, or give continuous matrices (step 0)")
        return a, b, c, d
    half = np.eye(len(a)) - 0.5 * step_s * a
    into, out = np.linalg.solve(half, b), np.linalg.solve(half.T, c.T).T  # (I - A T/2)^-1 B, C (I - A T/2)^-1
    return np.linalg.solve(half, np.eye(len(a)) + 0.5 * step_s * a), step_s * into, out, d + 0.5 * step_s * c @ into


def table(config: DesignedControllerConfig, step_s: float) -> Table:
    """The table at the flight software's step ``step_s`` [s]. ``ValueError``
    says which value does not fit the step."""
    gain = np.zeros((3, 9))
    a, b, c = np.zeros((0, 0)), np.zeros((0, 6)), np.zeros((3, 0))
    if config.law == "axes":
        for first, values in ((0, config.kp), (3, config.kd), (6, config.ki)):
            gain[range(3), range(first, first + 3)] = values
    elif config.law == "matrix":
        given = np.array(config.matrix, dtype=float)
        gain[:, :given.shape[1]] = given
    elif config.states is not None:
        a, b, c, gain[:, :6] = _states(config.states, step_s)
    filters = [(sum(1 << AXES.index(axis) for axis in f.axes), filter_coefficients(f, step_s)) for f in config.filters]
    return Table(gain, a, b, c, filters, step_s)


def module(config: DesignedControllerConfig, step_s: float):
    """Basilisk's module of ``config``, without its messages."""
    from .controller_extension import extension

    law = extension().designedController()
    for name, value in module_values(config, step_s).items():
        setattr(law, name, value)
    return law


def module_values(config: DesignedControllerConfig, step_s: float) -> dict:
    """What the module in C has in each of its fields
    (``fsw_export/app_modules/designedController.h``)."""
    made = table(config, step_s)
    count = len(made.a)

    def padded(values: np.ndarray, rows: int, columns: int) -> list:
        full = np.zeros((rows, columns))
        full[:values.shape[0], :values.shape[1]] = values
        return full.tolist()

    filters = np.array([values for _axes, values in made.filters]).reshape(-1, 5)
    return {
        "gain": made.gain.tolist(), "stepTime": step_s,
        "integralLimit": np.radians(config.integral_limit_deg_s).tolist(),
        "deadbandAngle": np.radians(config.deadband_deg).tolist(),
        "deadbandRate": np.radians(config.deadband_rate_deg_s).tolist(),
        "maxTorque": [float(v) for v in config.max_torque_n_m],
        "knownTorque": [float(v) for v in config.known_torque_n_m],
        "gyroscopic": int(config.gyroscopic), "referenceAcceleration": int(config.reference_acceleration),
        "filterCount": len(filters), "filterAxes": ([axes for axes, _values in made.filters] + [0] * MAX_FILTERS)[:MAX_FILTERS],
        "filterValues": padded(filters, MAX_FILTERS, 5),
        "stateCount": count, "stateA": padded(made.a, MAX_STATES, MAX_STATES),
        "stateB": padded(made.b, MAX_STATES, 6), "stateC": padded(made.c, 3, MAX_STATES)}


def of_spacecraft(sc) -> DesignedControllerConfig | None:
    """The table that controls ``sc``, or None: it has another controller."""
    section = getattr(sc, "flight_software", None)
    return next((m.design for m in section.modules(CONTROL) if m.module == DESIGNED), None) if section else None


def like(sc, inertia_kg_m2) -> DesignedControllerConfig:
    """A table with gains per axis that flies small turns as the controller
    of ``sc`` does now, without its integral term; to four figures."""
    now = of_spacecraft(sc)
    if now is not None and now.law == "axes":
        return now
    standard = control_gains.default_mrp_gains_for_inertia(inertia_kg_m2)
    kp, kd = [], []
    for k in (0, 4, 8):
        gains = control_gains.loop_gains(sc, inertia_kg_m2, float(inertia_kg_m2[k]))[0]
        gains = gains if gains["K"] > 0.0 and gains["P"] > 0.0 else standard
        kp.append(float(f"{gains['K'] / 4.0:.4g}"))
        kd.append(float(f"{gains['P']:.4g}"))
    return DesignedControllerConfig(kp=kp, kd=kd)


def loop_of(sc, inertia_kg_m2, step_s: float) -> Loop:
    """The calculated loop of the controller that ``sc`` has. For one of the
    standard controllers it is that of its gains near zero error
    (:func:`like`), without an integral term and without a filter of the chain."""
    return linear(of_spacecraft(sc) or like(sc, inertia_kg_m2), inertia_kg_m2, step_s)


def used_fields(config: DesignedControllerConfig) -> list[str]:
    """The fields of ``config`` that its law uses."""
    gains = {"axes": ["kp", "kd", "ki"], "matrix": ["matrix"], "states": ["states"]}[config.law]
    integral = ["integral_limit_deg_s"] if config.law != "states" else []
    return ["law", *gains, *integral, "filters", "deadband_deg", "deadband_rate_deg_s", "max_torque_n_m", "gyroscopic",
            "reference_acceleration", "known_torque_n_m"]


# -- the loop near zero error ----------------------------------------------------------------------------------


@dataclass
class AxisMargins:
    """The loop opened at the torque about one body axis, the others closed."""

    axis: str
    gain_db: np.ndarray  # [dB] of the open loop, at Loop.frequency_hz
    phase_deg: np.ndarray  # [deg]
    crossover_hz: float | None = None  # [Hz] the highest frequency where the gain is 1
    phase_margin_deg: float | None = None  # the smallest over the crossovers
    delay_margin_s: float | None = None  # [s] the smallest over the crossovers
    gain_margin_db: float | None = None  # [dB] how much more gain makes it unstable; None: no limit found
    low_gain_margin_db: float | None = None  # [dB] how much less gain does
    settling_s: float | None = None  # [s] to SETTLING_BAND of the first error; None: not in the time looked at
    overshoot: float | None = None  # [-] of the first error


@dataclass
class Loop:
    """What :func:`linear` finds."""

    stable: bool
    slowest_s: float | None  # [s] the time constant of the slowest part that dies away
    frequency_hz: np.ndarray
    axes: list  # list[AxisMargins]


def _controller(made: Table) -> tuple[np.ndarray, ...]:
    """The law as one linear system, input [e, w], output the torque. The
    states are the integral, the law's own and two for each filter and axis."""
    own = len(made.a)
    size = 3 + own + 6 * len(made.filters)

    def step(state: np.ndarray, error: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        q = state[:3] + made.step_s * error[:3]
        x = state[3:3 + own]
        torque = -(made.gain @ np.concatenate([error, q]) + made.c @ x)
        kept = [q, made.a @ x + made.b @ error]
        for k, (axes, (b0, b1, b2, a1, a2)) in enumerate(made.filters):
            z = state[3 + own + 6 * k:9 + own + 6 * k].reshape(3, 2).copy()
            z[[not axes >> axis & 1 for axis in range(3)]] = 0.0  # an axis without this filter
            for axis in range(3):
                if axes >> axis & 1:
                    u, y = torque[axis], b0 * torque[axis] + z[axis, 0]
                    z[axis] = b1 * u - a1 * y + z[axis, 1], b2 * u - a2 * y
                    torque[axis] = y
            kept.append(z.ravel())
        return np.concatenate(kept), torque

    columns = [step(row[:size], row[size:]) for row in np.eye(size + 6)]
    after, torque = np.array([c[0] for c in columns]).T, np.array([c[1] for c in columns]).T
    return after[:, :size], after[:, size:], torque[:, :size], torque[:, size:]


def _law_response(made: Table, z: np.ndarray) -> np.ndarray:
    """The torque for [e, w] at each point ``z`` of the unit circle, (points, 3, 6)."""
    summed = made.step_s * z / (z - 1.0)  # of the integral
    answer = made.gain[:, :6] + 0.0j * z[:, None, None]
    answer[:, :, :3] += made.gain[:, 6:] * summed[:, None, None]
    if len(made.a):
        inner = z[:, None, None] * np.eye(len(made.a)) - made.a
        answer += made.c @ np.linalg.solve(inner, np.broadcast_to(made.b, (len(z), *made.b.shape)))
    for axes, (b0, b1, b2, a1, a2) in made.filters:
        through = (b0 + b1 / z + b2 / z**2) / (1.0 + a1 / z + a2 / z**2)
        for axis in range(3):
            if axes >> axis & 1:
                answer[:, axis] *= through[:, None]
    return -answer


def _in_use(made: Table) -> bool:
    """Whether the integral acts: without gains it only adds a state that never dies away."""
    return bool(np.any(made.gain[:, 6:]))


def _closed_loop(made: Table, inertia_kg_m2, extra_delay_steps: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The loop from one step to the next, and the rigid body's own (A, B)."""
    step_s = made.step_s
    ac, bc, cc, dc = _controller(made)
    if not _in_use(made):
        ac, bc, cc = ac[3:, 3:], bc[3:], cc[:, 3:]
    for _ in range(extra_delay_steps):
        ac, bc, cc, dc = (np.block([[ac, np.zeros((len(ac), 3))], [cc, np.zeros((3, 3))]]), np.vstack([bc, dc]),
                          np.hstack([np.zeros((3, len(ac))), np.eye(3)]), np.zeros((3, 6)))
    inverse = np.linalg.inv(np.array(inertia_kg_m2, dtype=float).reshape(3, 3))  # [1/(kg*m^2)]
    ap = np.block([[np.eye(3), step_s * np.eye(3)], [np.zeros((3, 3)), np.eye(3)]])
    bp = np.vstack([0.5 * step_s**2 * inverse, step_s * inverse])  # the torque is held for a step
    # The law reads the plant's state of this step, so its torque acts from this step on.
    open_a = np.block([[ap, np.zeros((6, len(ac)))], [bc, ac]])
    open_b = np.vstack([bp, np.zeros((len(ac), 3))])
    out = np.hstack([dc, cc])  # the torque from [plant, law]
    return open_a + open_b @ out, ap, bp


def linear(config: DesignedControllerConfig, inertia_kg_m2, step_s: float, extra_delay_steps: int = 0) -> Loop:
    """:class:`Loop` of ``config`` on a rigid body of the row-major 3x3
    ``inertia_kg_m2``. ``extra_delay_steps`` whole steps come between the law
    and the torque."""
    made = table(config, step_s)
    closed, ap, bp = _closed_loop(made, inertia_kg_m2, extra_delay_steps)
    poles = np.abs(np.linalg.eigvals(closed))
    stable = bool(poles.max() < 1.0 - 1e-9)
    slowest = -step_s / math.log(poles.max()) if stable and poles.max() > 0.0 else None
    nyquist = 0.5 / step_s  # [Hz]
    frequency = np.geomspace(1.0e-5 * nyquist, 0.999 * nyquist, FREQUENCY_POINTS)
    z = np.append(np.exp(2j * math.pi * frequency * step_s), -1.0)  # the last: half the sampling frequency itself
    lead = _law_response(made, z) @ np.linalg.solve(z[:, None, None] * np.eye(6) - ap, np.broadcast_to(bp, (len(z), 6, 3)))
    lead = lead * z[:, None, None] ** -extra_delay_steps  # the torque that a torque about each axis brings back
    axes = []
    for index, axis in enumerate(AXES):
        rest = [k for k in range(3) if k != index]  # their loops are closed
        inner = np.eye(2) - lead[:, rest][:, :, rest]
        through = np.linalg.solve(inner, lead[:, rest, index][:, :, None])[:, :, 0]
        answer = -(lead[:, index, index] + np.sum(lead[:, index][:, rest] * through, axis=1))
        axes.append(_margins(axis, frequency, answer[:-1], float(answer[-1].real)))
    if stable:
        _step_responses(closed, step_s, slowest or step_s, axes)
    return Loop(stable, slowest, frequency, axes)


def problem(sc, inertia_kg_m2, step_s: float) -> str:
    """Why the user's own design of ``sc`` cannot fly: it does not fit the
    step, or an error near zero grows. Empty: neither, or no such design. An
    axis that the law leaves alone is no problem: in Sun pointing there is
    one. Without the frequency response, for the checks while the user types."""
    config = of_spacecraft(sc)
    if config is None:
        return ""
    try:
        closed = _closed_loop(table(config, step_s), inertia_kg_m2, 0)[0]
    except (ValueError, np.linalg.LinAlgError) as error:
        return str(error)
    grows = np.abs(np.linalg.eigvals(closed)).max() > 1.0 + 1.0e-6
    return "the calculated loop is not stable: a small attitude error grows" if grows else ""


def standard_gains_unstable(sc, inertia_kg_m2, step_s: float) -> bool:
    """Whether a small attitude error grows with the gains of the app's own
    controller (mrpFeedback) at the flight software's step. ``False`` for a
    spacecraft that flies another controller."""
    section = sc.flight_software
    if (not sc.fsw_mode or sc.fsw_mode in SCHEMA_18_FSW_MODES
            or (section is not None and next(iter(section.modules(CONTROL)), None) is not None)):
        return False
    gains = control_gains.applied_gains(sc.control_params, inertia_kg_m2)
    try:
        made = table(DesignedControllerConfig(kp=[gains["K"] / 4.0] * 3, kd=[gains["P"]] * 3), step_s)
        closed = _closed_loop(made, inertia_kg_m2, 0)[0]
        return bool(np.abs(np.linalg.eigvals(closed)).max() > 1.0 + 1.0e-6)
    except (ValueError, np.linalg.LinAlgError):  # gains or an inertia that the other checks report
        return False


def lines(loop: Loop) -> list[tuple[list[str], AxisMargins]]:
    """The axes whose responses a chart cannot tell apart (within 0.5 dB and
    0.5 deg), and the response of the first of them."""
    found: list[tuple[list[str], AxisMargins]] = []
    for axis in loop.axes:
        same = next((names for names, first in found if np.allclose(axis.gain_db, first.gain_db, rtol=0.0, atol=0.5)
                     and np.allclose(axis.phase_deg, first.phase_deg, rtol=0.0, atol=0.5)), None)
        if same is None:
            found.append(([axis.axis], axis))
        else:
            same.append(axis.axis)
    return found


def ranges(loop: Loop) -> tuple[tuple[float, float], tuple[float, float]]:
    """``((lowest, highest) gain [dB], phase [deg])`` that a chart of the
    loop shows: around the crossovers, not to the ends of the frequencies."""
    gains = np.concatenate([a.gain_db for a in loop.axes])
    phases = np.concatenate([a.phase_deg[a.gain_db > -60.0] for a in loop.axes] or [np.zeros(1)])
    low, high = (float(phases.min()), float(phases.max())) if len(phases) else (-180.0, -90.0)
    return ((-60.0, float(min(80.0, max(20.0, 20.0 * math.ceil(gains.max() / 20.0))))),
            (float(max(-450.0, 45.0 * math.floor(low / 45.0))), float(min(180.0, 45.0 * math.ceil(high / 45.0 + 0.01)))))


def _crossings(values: np.ndarray, x: np.ndarray) -> list[float]:
    """Where ``values`` passes through zero, in ``x`` (between the points on a line)."""
    at = np.flatnonzero(np.sign(values[:-1]) * np.sign(values[1:]) < 0.0)
    return [float(x[i] - values[i] * (x[i + 1] - x[i]) / (values[i + 1] - values[i])) for i in at]


def _margins(axis: str, frequency: np.ndarray, answer: np.ndarray, last: float) -> AxisMargins:
    """The margins from the open loop at ``frequency``, and at half the sampling frequency (``last``), where it has no
    imaginary part: a loop without filters meets its gain limit there and not before."""
    gain_db = 20.0 * np.log10(np.maximum(np.abs(answer), 1e-300))
    phase = np.degrees(np.unwrap(np.angle(answer)))
    phase += 360.0 * round((-180.0 - phase[0]) / 360.0)  # a rigid body starts near -180 deg
    found = AxisMargins(axis, gain_db, phase)
    logs = np.log(frequency)
    crossovers = _crossings(gain_db, logs)
    if crossovers:
        found.crossover_hz = math.exp(crossovers[-1])
        margins = [(math.exp(at), (float(np.interp(at, logs, phase)) + 180.0) % 360.0) for at in crossovers]
        found.phase_margin_deg = min(min(pm, 360.0 - pm) for _hz, pm in margins)
        found.delay_margin_s = min(pm / 360.0 / hz for hz, pm in margins)
    at_180 = [float(np.interp(at, logs, gain_db)) for level in (-540.0, -180.0, 180.0)
              for at in _crossings(phase - level, logs)]
    if last < 0.0:
        at_180.append(20.0 * math.log10(-last))
    above, below = [-g for g in at_180 if g < 0.0], [-g for g in at_180 if g > 0.0]
    found.gain_margin_db = min(above) if above else None
    found.low_gain_margin_db = max(below) if below else None
    return found


def _step_responses(closed: np.ndarray, step_s: float, slowest_s: float, axes: list) -> None:
    """Fill the settling time and the overshoot: each axis released at rest
    from an angle of 1."""
    steps = int(min(RESPONSE_STEPS, max(50, math.ceil(8.0 * slowest_s / step_s))))
    state = np.eye(len(closed))[:, :3]  # a column for each axis
    angles = np.empty((steps, 3))
    for k in range(steps):
        angles[k] = state[range(3), range(3)]
        state = closed @ state
    for found, angle in zip(axes, angles.T):
        outside = np.flatnonzero(np.abs(angle) > SETTLING_BAND)
        found.settling_s = float((outside[-1] + 1) * step_s) if outside[-1] < steps - 1 else None
        found.overshoot = max(0.0, float(-angle.min()))


#: The margins below which :func:`loop_warnings` speaks: the usual rules of thumb.
SMALL_PHASE_MARGIN_DEG, SMALL_GAIN_MARGIN_DB = 30.0, 6.0


def response_rows(loop: Loop) -> list[list[str]]:
    """``loop`` as rows of a table: axis, crossover [Hz], phase margin
    [deg], gain margin [dB], delay margin [s], settling [s], overshoot [%].
    Empty for a loop that is not stable."""
    def text(value: float | None, factor: float = 1.0) -> str:
        return "none" if value is None else f"{factor * value:.3g}"

    return [[a.axis, text(a.crossover_hz), text(a.phase_margin_deg), text(a.gain_margin_db), text(a.delay_margin_s),
             text(a.settling_s), text(a.overshoot, 100.0)] for a in loop.axes] if loop.stable else []


def loop_warnings(loop: Loop | None, step_s: float | None) -> list[str]:
    """What is wrong with ``loop``, one sentence each."""
    if loop is None:
        return []
    if not loop.stable:
        idle = [a.axis for a in loop.axes if a.crossover_hz is None]
        return ["The calculated loop is not stable"
                + (f": the gains about {', '.join(idle)} do not hold the axis." if idle else
                   ". Lower the gains, raise the rate gains, or move the filters to higher frequencies.")]
    notes = []
    for name, limit, unit, what in (("phase_margin_deg", SMALL_PHASE_MARGIN_DEG, "°", "phase margin"),
                                    ("gain_margin_db", SMALL_GAIN_MARGIN_DB, " dB", "gain margin")):
        weak = [a for a in loop.axes if getattr(a, name) is not None and getattr(a, name) < limit]
        if weak:
            notes.append(f"The {what} about {', '.join(a.axis for a in weak)} is below {limit:g}{unit}: a small error in "
                         "the inertia, or a small delay, can make the loop ring or go unstable.")
    fast = [a.axis for a in loop.axes if step_s and a.crossover_hz and a.crossover_hz * step_s > 0.1]
    if fast and step_s:
        notes.append(f"The crossover about {', '.join(fast)} is above a tenth of the flight software's rate "
                     f"({1.0 / step_s:.3g} Hz). Lower the gains, or shorten the flight software's step.")
    return notes


@dataclass
class Spread:
    """The worst of the loops of :func:`spread`."""

    samples: int
    unstable: int
    phase_margin_deg: float | None
    gain_margin_db: float | None
    delay_margin_s: float | None


def spread_rows(found: Spread, part: float) -> list[tuple[str, str, str]]:
    """``found`` as rows of (label, value, unit)."""
    def text(value: float | None) -> str:
        return "none" if value is None else f"{value:.3g}"

    return [("Inertias tried", f"{found.samples}", ""), ("Each moment off by up to", f"{100.0 * part:g}", "%"),
            ("Loops that are not stable", f"{found.unstable}", ""),
            ("Smallest phase margin", text(found.phase_margin_deg), "deg"),
            ("Smallest gain margin", text(found.gain_margin_db), "dB"),
            ("Smallest delay margin", text(found.delay_margin_s), "s")]


def spread(config: DesignedControllerConfig, inertia_kg_m2, step_s: float, part: float = 0.2, samples: int = 100,
           seed: int = 1) -> Spread:
    """:func:`linear` for ``samples`` inertias whose three principal moments
    are each off by up to ``part`` [-], drawn evenly: the worst margins."""
    draws = np.random.default_rng(seed).uniform(1.0 - part, 1.0 + part, (samples, 3))
    moments, axes = np.linalg.eigh(np.array(inertia_kg_m2, dtype=float).reshape(3, 3))
    loops = [linear(config, axes @ np.diag(moments * draw) @ axes.T, step_s) for draw in draws]
    stable = [axis for loop in loops if loop.stable for axis in loop.axes]

    def worst(name: str) -> float | None:
        values = [getattr(axis, name) for axis in stable if getattr(axis, name) is not None]
        return min(values) if values else None

    return Spread(samples, sum(not loop.stable for loop in loops), worst("phase_margin_deg"), worst("gain_margin_db"),
                  worst("delay_margin_s"))


def equivalent(axis: AxisMargins, moment_kg_m2: float) -> dict[str, float]:
    """K [N*m] and P [N*m*s] of a standard controller about an axis of
    ``moment_kg_m2`` whose loop has the crossover and the phase margin of
    ``axis``: with ``w`` the crossover, ``P = I w sin(pm)`` and
    ``K / 4 = I w^2 cos(pm)``. A phase margin near 90 deg or more has K near 0."""
    w = 2.0 * math.pi * (axis.crossover_hz or 0.0)  # [rad/s]
    phase = math.radians(min(axis.phase_margin_deg or 0.0, 89.0))
    return {"K": 4.0 * moment_kg_m2 * w * w * math.cos(phase), "P": moment_kg_m2 * w * math.sin(phase)}


def gains_for(inertia_kg_m2, frequency_hz: float, damping: float, integral_time_s: float = 0.0) -> dict[str, list]:
    """``kp``, ``kd`` and ``ki`` per axis that give each axis the natural
    frequency and the damping; ``integral_time_s`` [s] over which the integral
    acts, 0 for none."""
    w = 2.0 * math.pi * frequency_hz  # [rad/s]
    moments = [float(inertia_kg_m2[k]) for k in (0, 4, 8)]  # [kg*m^2]
    kp = [moment * w * w for moment in moments]
    return {"kp": kp, "kd": [2.0 * damping * moment * w for moment in moments],
            "ki": [value / integral_time_s if integral_time_s else 0.0 for value in kp]}
