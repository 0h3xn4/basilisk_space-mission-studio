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

"""The default MRP feedback gains (``mrpFeedback`` K and P) and how they are
scaled to a spacecraft, without Basilisk, so that the GUI shows the gains
the engine applies (transparency audit 3.4: it showed the unscaled 3.5 and
30, about 90 times the gains applied to the default 10 kg*m^2 spacecraft).

``DEFAULT_MRP_GAINS`` is lifted directly from Basilisk's own examples/BskSim
reference (BSK_Fsw.py's mrpFeedbackRWs), tuned for THAT example's
900 kg*m^2 spacecraft (BSK_Dynamics.py's I_sc) at its fswRate=0.1.
Applied unscaled to a much smaller spacecraft (this app's own schema
default inertia is 10 kg*m^2 -- 90x smaller), the resulting discrete-time
control update is wildly over-aggressive for the body's actual rotational
inertia and reliably reaches NaN within seconds (root-caused and fixed,
by hand, per-template, in HISTORY.md's "attitude determination pipeline"
entry -- the scaling here generalizes that same fix to every spacecraft by
default, not just the templates it was manually applied to).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

DEFAULT_MRP_GAINS: dict[str, float] = {"K": 3.5, "P": 30.0}
MRP_GAIN_REFERENCE_INERTIA_KG_M2 = 900.0  # [kg*m^2] BskSim's I_sc, for which DEFAULT_MRP_GAINS were tuned


def mean_inertia(inertia_kg_m2: list[float] | None) -> float | None:
    """trace/3 [kg*m^2] of the row-major 3x3 hub inertia, or None without
    one (or with a trace that is not positive)."""
    if not inertia_kg_m2:
        return None
    mean = (inertia_kg_m2[0] + inertia_kg_m2[4] + inertia_kg_m2[8]) / 3.0  # [kg*m^2]
    return mean if mean > 0.0 else None


def default_mrp_gains_for_inertia(inertia_kg_m2: list[float] | None) -> dict[str, float]:
    """``DEFAULT_MRP_GAINS`` scaled by a spacecraft's own (isotropic-
    equivalent) inertia relative to the 900 kg*m^2 reference it was tuned
    for -- confirmed in HISTORY.md to converge cleanly where the unscaled
    gains diverge to NaN, for both RW- and thruster-actuated spacecraft.
    ``inertia_kg_m2`` is the row-major 3x3 hub inertia
    (``SpacecraftConfig.inertia_kg_m2``); its trace/3 is used as the
    scaling quantity so an anisotropic inertia still gets a sensible
    scalar gain pair (``mrpFeedback``'s K/P are themselves scalars, not
    per-axis). Falls back to the unscaled reference gains if no inertia is
    given (callers that have no spacecraft inertia in scope).
    """
    mean = mean_inertia(inertia_kg_m2)
    if mean is None:  # no inertia, or one Scenario.validate() would refuse
        return dict(DEFAULT_MRP_GAINS)
    scale = mean / MRP_GAIN_REFERENCE_INERTIA_KG_M2  # [-]
    return {"K": DEFAULT_MRP_GAINS["K"] * scale, "P": DEFAULT_MRP_GAINS["P"] * scale}


def describe_default_gains(inertia_kg_m2: list[float] | None) -> str:
    """One sentence: the gains applied when K and P are not given, and
    where they come from."""
    gains = default_mrp_gains_for_inertia(inertia_kg_m2)
    mean = mean_inertia(inertia_kg_m2)
    if mean is None:
        return f"Unticked: K {gains['K']:.4g}, P {gains['P']:.4g}, integral off."
    return (f"Unticked: K {gains['K']:.4g}, P {gains['P']:.4g}, integral off. That is K {DEFAULT_MRP_GAINS['K']:g}, "
            f"P {DEFAULT_MRP_GAINS['P']:g} (tuned for {MRP_GAIN_REFERENCE_INERTIA_KG_M2:g} kg*m^2) times mean "
            f"inertia {mean:.4g} kg*m^2 / {MRP_GAIN_REFERENCE_INERTIA_KG_M2:g}.")


def default_gains_rows(inertia_kg_m2: list[float] | None) -> list[tuple[str, str, str]]:
    """:func:`describe_default_gains` as rows of (label, value, unit), for a
    value sheet: the gains applied when K and P are unticked, then what
    they are scaled from. The units are the code's spelling ("N*m")."""
    gains = default_mrp_gains_for_inertia(inertia_kg_m2)
    rows = [("Attitude gain K", f"{gains['K']:.4g}", "N*m"), ("Rate gain P", f"{gains['P']:.4g}", "N*m*s"),
            ("Integral feedback", "off", "")]
    mean = mean_inertia(inertia_kg_m2)
    if mean is not None:
        rows += [("Mean inertia", f"{mean:.4g}", "kg*m^2"),
                 ("Reference inertia", f"{MRP_GAIN_REFERENCE_INERTIA_KG_M2:g}", "kg*m^2")]
    return rows


# -- What the gains give: natural frequency, damping, settling (42 review I42-02) --
#
# Near zero error the MRP is a quarter of the rotation angle (sigma = e tan(theta / 4)), so about one body axis
# mrpFeedback's law L = -K sigma - P omega gives I theta'' = -(K / 4) theta - P theta': a second-order loop with
#     w_n = sqrt(K / (4 I)),   zeta = P / (2 I w_n) = P / sqrt(I K).
# The read-out is that small-angle, continuous-time loop: no actuator limits, no sampling, no gyroscopic terms.

#: Settling band of the settling time: the error stays within this fraction of the initial error.
SETTLING_BAND = 0.02  # [-]
#: The loop's natural frequency should stay below this fraction of the flight software rate (a sampled loop
#: loses phase as the two come close; the usual rule asks for at least ten samples per period of the loop).
FSW_RATE_FRACTION = 0.1  # [-]


def applied_gains(control_params: dict | None, inertia_kg_m2: list[float] | None) -> dict[str, float]:
    """K [N*m] and P [N*m*s] as the engine applies them: the scenario's
    own, else the reference gains scaled to the inertia
    (:func:`default_mrp_gains_for_inertia`), as ``engine.fsw.build_mrp_feedback``
    does."""
    defaults = default_mrp_gains_for_inertia(inertia_kg_m2)
    params = control_params or {}
    return {key: float(params.get(key, defaults[key])) for key in ("K", "P")}


def loop_gains(sc, inertia_kg_m2: list[float] | None, moment_kg_m2: float | None = None) -> tuple[dict, list[str]]:
    """K [N*m] and P [N*m*s] of the attitude loop that ``sc`` flies, for the
    small-angle read-outs about an axis of ``moment_kg_m2`` (None: the mean
    moment), and notes on what they leave out. Without a flight software
    chain of the spacecraft's own they are :func:`applied_gains`.

    A steering law asks for the rate ``omega* = -k theta`` near zero error,
    with ``k`` = K1 / 4 (mrpSteering: ``-K1 sigma``) or K1 (prvSteering).
    The rate servo's torque is ``-P (omega - omega*) + I omega*'``, with
    ``omega*' = k^2 theta`` from the law's feed-forward. So
    ``I theta'' = -P theta' - (P k - I k^2) theta``: the loop of
    ``K = 4 (P k - I k^2)``, which is stable only for ``k < P / I``."""
    gains = applied_gains(sc.control_params, inertia_kg_m2)
    moment = moment_kg_m2 if moment_kg_m2 is not None else mean_inertia(inertia_kg_m2) or 0.0
    section = getattr(sc, "flight_software", None)
    notes: list[str] = []
    steering = None  # [1/s] k of the newest steering law
    for module in section.modules("control") if section is not None else ():
        values = module.values(default_mrp_gains_for_inertia(inertia_kg_m2))
        if module.module == "mrpPD":
            gains = {key: float(values[key]) for key in ("K", "P")}
        elif module.module in ("mrpSteering", "prvSteering"):
            steering = float(values["K1"]) / (4.0 if module.module == "mrpSteering" else 1.0)
        elif module.module == "rateServoFullNonlinear" and steering is not None:
            rate_gain = float(values["P"])
            gains = {"K": 4.0 * (rate_gain * steering - moment * steering**2), "P": rate_gain}
            notes.append("K and P are those of the steering law and the rate servo near zero error")
        elif module.design is not None:
            gains = _of_axis(_designed_gains(module.design), inertia_kg_m2, moment_kg_m2)
            notes.append("K and P are the slow answer of your own design; its filters and limits are not in them")
        else:
            notes.append(f"{module.module} is not in the predicted values; the runs have it")
    return gains, notes


def static_gains(config) -> tuple[list[float], list[float]]:
    """``(kp, kd)`` of the user's own table ``config`` about each axis [N*m/rad, N*m*s/rad]: the law's slow
    answer to an angle and to a rate about the same axis. For the read-outs
    of a standard controller; :func:`.designed_controller.linear` has the whole law."""
    import numpy as np

    if config.law == "axes":
        return [float(v) for v in config.kp], [float(v) for v in config.kd]
    if config.law == "matrix":
        gain = np.array(config.matrix, dtype=float)
    else:
        given = config.states
        a, b, c = (np.array(m, dtype=float) for m in (given.a, given.b, given.c))
        rest = np.eye(len(a)) - a if given.sample_time_s > 0.0 else -a
        gain = c @ np.linalg.lstsq(rest, b, rcond=None)[0] + (np.array(given.d, dtype=float) if given.d else 0.0)
    return [float(gain[k, k]) for k in range(3)], [float(gain[k, 3 + k]) for k in range(3)]


def _designed_gains(design) -> list[dict[str, float]]:
    """K and P about each axis of a user's own table near zero error."""
    return [{"K": 4.0 * kp, "P": kd} for kp, kd in zip(*static_gains(design))]


def _of_axis(gains: list[dict[str, float]], inertia_kg_m2, moment_kg_m2: float | None) -> dict[str, float]:
    """The gains about the axis with the moment nearest to ``moment_kg_m2``;
    None: their means."""
    if moment_kg_m2 is None or not inertia_kg_m2:
        return {key: sum(axis[key] for axis in gains) / 3.0 for key in ("K", "P")}
    return min(zip(gains, (0, 4, 8)), key=lambda pair: abs(float(inertia_kg_m2[pair[1]]) - moment_kg_m2))[0]


def chain_rate_limit_rad_s(sc) -> float | None:
    """[rad/s] The largest rate that the steering law of ``sc``'s own chain
    asks for about an axis; None without one."""
    section = getattr(sc, "flight_software", None)
    limits = [float(m.values({})["omega_max"]) for m in (section.modules("control") if section is not None else ())
              if m.module in ("mrpSteering", "prvSteering")]
    return limits[-1] if limits else None


def free_response(t_s, natural_frequency_rad_s: float, damping: float):
    """The error of the small-angle loop released from a unit error at
    rest, at the times ``t_s`` (a NumPy array) [-]."""
    import numpy as np

    t = np.asarray(t_s, dtype=float)
    w, z = natural_frequency_rad_s, damping
    if z < 1.0:
        wd = w * math.sqrt(1.0 - z * z)  # [rad/s] damped frequency
        return np.exp(-z * w * t) * (np.cos(wd * t) + z * w / wd * np.sin(wd * t))
    if z == 1.0:
        return np.exp(-w * t) * (1.0 + w * t)
    root = math.sqrt(z * z - 1.0)
    p1, p2 = -w * (z - root), -w * (z + root)  # [1/s] the slow and the fast pole
    return (p2 * np.exp(p1 * t) - p1 * np.exp(p2 * t)) / (p2 - p1)


def _settling_time_s(natural_frequency_rad_s: float, damping: float) -> float:
    """The last time the free response leaves the settling band [s]."""
    import numpy as np

    w, z = natural_frequency_rad_s, damping
    slowest = w * (z - math.sqrt(z * z - 1.0)) if z > 1.0 else z * w  # [1/s] decay rate of the slowest mode
    span = 8.0 / slowest  # [s] exp(-8) is far inside the band
    t = np.linspace(0.0, span, 20001)
    outside = np.flatnonzero(np.abs(free_response(t, w, z)) > SETTLING_BAND)
    if not len(outside):
        return 0.0
    k = int(outside[-1])
    lo, hi = float(t[k]), float(t[min(k + 1, len(t) - 1)])
    for _ in range(40):  # bisect the crossing
        mid = 0.5 * (lo + hi)
        if abs(float(free_response(np.array([mid]), w, z)[0])) > SETTLING_BAND:
            lo = mid
        else:
            hi = mid
    return hi


@dataclass(frozen=True)
class AxisResponse:
    """The small-angle response of the attitude loop about one body axis."""

    axis: str
    inertia_kg_m2: float  # [kg*m^2]
    natural_frequency_rad_s: float  # [rad/s]
    damping: float  # [-]
    settling_time_s: float  # [s] to within SETTLING_BAND of the initial error
    overshoot: float  # [-] largest overshoot as a fraction of the initial error

    @property
    def natural_frequency_hz(self) -> float:
        return self.natural_frequency_rad_s / (2.0 * math.pi)

    @property
    def period_s(self) -> float:
        """The natural period 2 pi / w_n [s]."""
        return 2.0 * math.pi / self.natural_frequency_rad_s


def axis_response(axis: str, gain_k: float, gain_p: float, inertia_kg_m2: float) -> AxisResponse | None:
    """:class:`AxisResponse` of the loop with gains ``K`` [N*m] and ``P``
    [N*m*s] about an axis of moment of inertia ``I`` [kg*m^2]; None
    unless all three are positive."""
    if not (gain_k > 0.0 and gain_p > 0.0 and inertia_kg_m2 > 0.0):
        return None
    w = math.sqrt(gain_k / (4.0 * inertia_kg_m2))  # [rad/s]
    z = gain_p / math.sqrt(inertia_kg_m2 * gain_k)  # [-]
    overshoot = math.exp(-math.pi * z / math.sqrt(1.0 - z * z)) if z < 1.0 else 0.0  # [-]
    return AxisResponse(axis, inertia_kg_m2, w, z, _settling_time_s(w, z), overshoot)


def gain_response(control_params: dict | None, inertia_kg_m2: list[float] | None) -> list[AxisResponse]:
    """:class:`AxisResponse` per body axis x, y, z, from the gains the
    engine applies and the diagonal of the inertia (the products of
    inertia are left out). Empty without an inertia or with a gain that is
    not positive."""
    if not inertia_kg_m2:
        return []
    gains = applied_gains(control_params, inertia_kg_m2)
    return _axis_responses(inertia_kg_m2, lambda _moment: gains)


def loop_response(sc, inertia_kg_m2: list[float]) -> list[AxisResponse]:
    """:func:`gain_response` with the gains of the loop that ``sc`` flies
    about each axis (:func:`loop_gains`)."""
    return _axis_responses(inertia_kg_m2, lambda moment: loop_gains(sc, inertia_kg_m2, moment)[0])


def _axis_responses(inertia_kg_m2: list[float], gains_of) -> list[AxisResponse]:
    responses = []
    for axis, k in (("x", 0), ("y", 4), ("z", 8)):
        moment = float(inertia_kg_m2[k])
        gains = gains_of(moment)
        responses.append(axis_response(axis, gains["K"], gains["P"], moment))
    return [r for r in responses if r is not None]


def gain_warnings(responses: list[AxisResponse], fsw_step_s: float | None) -> list[str]:
    """What the read-out cannot promise, one sentence each: a natural
    frequency above :data:`FSW_RATE_FRACTION` of the flight software rate
    ``1 / fsw_step_s``, and a loop with no damping to speak of."""
    notes = []
    if fsw_step_s and fsw_step_s > 0.0:
        limit_hz = FSW_RATE_FRACTION / fsw_step_s  # [Hz]
        fast = [r for r in responses if r.natural_frequency_hz > limit_hz]
        if fast:
            worst = max(fast, key=lambda r: r.natural_frequency_hz)
            notes.append(f"About body {', '.join(r.axis for r in fast)} the loop's natural frequency "
                         f"({worst.natural_frequency_hz:.3g} Hz) is above a tenth of the flight software rate "
                         f"({1.0 / fsw_step_s:.3g} Hz): the sampled loop loses phase, so the read-out is optimistic "
                         "and the loop can go unstable. Lower K and P, or shorten the integration time step.")
    weak = [r for r in responses if r.damping < 0.3]
    if weak:
        notes.append(f"About body {', '.join(r.axis for r in weak)} the damping ratio is below 0.3: the error "
                     "overshoots by more than a third and rings. Raise P.")
    return notes


def response_rows(responses: list[AxisResponse]) -> list[list[str]]:
    """The read-out as rows of a table: axis, natural frequency [Hz],
    damping ratio [-], settling time [s], overshoot [%]."""
    return [[r.axis, f"{r.natural_frequency_hz:.3g}", f"{r.damping:.3g}", f"{r.settling_time_s:.4g}",
             f"{100.0 * r.overshoot:.3g}"] for r in responses]


# -- The other way round: K and P from a bandwidth and a damping ratio (42 review I42-02 step 2) --
#
# The same small-angle loop, solved for the gains: K = 4 I w_n^2 and P = 2 zeta I w_n. K and P are scalars,
# the same about every axis, so one moment of inertia is chosen to design on (DESIGN_AXES): the largest gives
# every axis at least the bandwidth and the damping asked for, as the smaller axes come out faster and better
# damped. The scenario keeps K and P, which the simulation applies; the design only says where they came from.

#: The moments of inertia a design can be worked out for: the largest, the mean (trace / 3, as the default gains
#: are scaled) or the smallest of the diagonal.
DESIGN_AXES = ("largest", "mean", "smallest")
#: Significant figures of the gains a design gives (the file keeps what the form shows).
DESIGN_SIGNIFICANT_FIGURES = 6
#: Relative difference above which stored gains no longer match their design.
DESIGN_TOLERANCE = 1.0e-4  # [-]


def design_inertia(inertia_kg_m2: list[float] | None, axis: str) -> float | None:
    """The moment of inertia [kg*m^2] a design on ``axis`` (one of
    :data:`DESIGN_AXES`) uses, from the diagonal of the row-major 3x3
    inertia; None without an inertia or with a moment that is not
    positive."""
    if not inertia_kg_m2:
        return None
    moments = [float(inertia_kg_m2[k]) for k in (0, 4, 8)]
    if not all(m > 0.0 for m in moments):
        return None
    if axis == "largest":
        return max(moments)
    if axis == "smallest":
        return min(moments)
    if axis == "mean":
        return sum(moments) / 3.0
    raise ValueError(f"inertia axis {axis!r} must be one of {DESIGN_AXES}")


def gains_for(natural_frequency_hz: float, damping_ratio: float, inertia_kg_m2: float) -> dict[str, float]:
    """K [N*m] and P [N*m*s] that give the small-angle loop about an axis
    of moment of inertia ``I`` the natural frequency [Hz] and damping
    ratio asked for, to :data:`DESIGN_SIGNIFICANT_FIGURES` figures. The
    inverse of :func:`axis_response`."""
    if not (natural_frequency_hz > 0.0 and damping_ratio > 0.0 and inertia_kg_m2 > 0.0):
        raise ValueError("the natural frequency, the damping ratio and the moment of inertia must be positive")
    w = 2.0 * math.pi * natural_frequency_hz  # [rad/s]
    gain_k = 4.0 * inertia_kg_m2 * w * w  # [N*m]
    gain_p = 2.0 * damping_ratio * inertia_kg_m2 * w  # [N*m*s]
    figures = DESIGN_SIGNIFICANT_FIGURES
    return {"K": float(f"{gain_k:.{figures}g}"), "P": float(f"{gain_p:.{figures}g}")}


def design_gains(design, inertia_kg_m2: list[float] | None) -> dict[str, float] | None:
    """K and P of a ``ControlDesignConfig`` (natural frequency, damping
    ratio, inertia axis) for this inertia; None when the inertia gives no
    moment to design on."""
    moment = design_inertia(inertia_kg_m2, design.inertia_axis)
    if moment is None:
        return None
    return gains_for(design.natural_frequency_hz, design.damping_ratio, moment)


def design_mismatch(design, control_params: dict | None, inertia_kg_m2: list[float] | None) -> str | None:
    """One sentence when the stored K or P no longer match what ``design``
    gives for this inertia (the inertia changed, or a gain was edited by
    hand), else None. K and P are what the simulation applies."""
    if design is None:
        return None
    wanted = design_gains(design, inertia_kg_m2)
    if wanted is None:
        return None
    params = control_params or {}
    stored = {key: params.get(key) for key in ("K", "P")}
    if all(isinstance(value, (int, float)) and not isinstance(value, bool)
           and abs(float(value) - wanted[key]) <= DESIGN_TOLERANCE * abs(wanted[key])
           for key, value in stored.items()):
        return None
    shown = ", ".join(f"{key} {value:.4g}" if isinstance(value, (int, float)) else f"{key} unset"
                      for key, value in stored.items())
    return (f"the attitude gains ({shown}) no longer match the bandwidth {design.natural_frequency_hz:.4g} Hz and "
            f"damping {design.damping_ratio:.3g} they were worked out from (K {wanted['K']:.4g}, P {wanted['P']:.4g} "
            "for the inertia now): the run applies the stored gains")


def design_rows(design, inertia_kg_m2: list[float] | None) -> list[tuple[str, str, str]]:
    """A design as rows of (label, value, unit) for a value sheet: what was
    asked for, the moment of inertia it used and the gains it gives."""
    rows = [("Bandwidth (natural frequency)", f"{design.natural_frequency_hz:.4g}", "Hz"),
            ("Damping ratio", f"{design.damping_ratio:.3g}", ""),
            ("Designed on", f"{design.inertia_axis} moment of inertia", "")]
    moment = design_inertia(inertia_kg_m2, design.inertia_axis)
    if moment is not None:
        gains = gains_for(design.natural_frequency_hz, design.damping_ratio, moment)
        rows += [("Moment of inertia", f"{moment:.4g}", "kg*m^2"), ("Attitude gain K", f"{gains['K']:.6g}", "N*m"),
                 ("Rate gain P", f"{gains['P']:.6g}", "N*m*s")]
    return rows
