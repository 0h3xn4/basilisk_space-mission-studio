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
"""The pointing jitter that the imbalance of the reaction wheels gives
(review idea I42-06; decisions WJ-1 to WJ-8 in ``changes/decisions/``).

**The model** is the one of Basilisk's ``JitterSimple`` wheel
(``reactionWheelStateEffector``): a wheel that turns at ``Omega`` [rad/s]
pushes on the hub with its static imbalance ``U_s`` [kg*m], a force
``U_s Omega^2`` along the rotor's ``w2`` axis, and turns it with its
dynamic imbalance ``U_d`` [kg*m^2], a torque ``U_d Omega^2`` along the same
axis. ``w2`` turns with the rotor about the spin axis ``g``. About the
centre of mass ``c`` the torque is

    T(t) = Omega^2 (U_s (r - c) x w2(t) + U_d w2(t)),
    w2(t) = w2_0 cos(Omega t) + w3_0 sin(Omega t),

with ``r`` the wheel's position from body point B (``rWB_B``) and ``w2_0``,
``w3_0`` two unit vectors across the spin axis. This is the textbook
rotor-imbalance model (static imbalance as a mass off the axis, dynamic
imbalance as a product of inertia), in this project's own words.

**The response** of a rigid hub above the attitude loop's bandwidth is
``I theta'' = T``: for a torque at the wheel's frequency the attitude
swings by ``theta(t) = -I^-1 T(t) / Omega^2``. The ``Omega^2`` cancels, so
the amplitude about each body axis ``k`` is

    a_k = sqrt((I^-1 u)_k^2 + (I^-1 v)_k^2),
    u = U_s (r - c) x w2_0 + U_d w2_0,  v = the same with w3_0,

whatever the speed (decision WJ-2). The speed sets only the period,
``60 / rpm`` [s], which the pointing budget needs to share a periodic
contributor into its windows. The phase of ``w2_0`` does not change
``a_k``. The control loop is left out (WJ-3): its torque at the wheel's
frequency is small while that frequency is well above the loop's natural
frequency; :func:`wheel_jitter` notes a wheel within ten times of it.
Flexible appendages and the wheel's own gyroscopic coupling are left out
too: the hub alone (``inertia_kg_m2``) gives the larger swing above an
appendage's first mode.

**The imbalance** of a wheel (:func:`wheel_imbalance`): its params
``U_s`` and ``U_d`` when given (WJ-1), else the values that Basilisk's
``rwFactory`` gives its named wheel type (:data:`FACTORY_IMBALANCE`,
which a test checks against the factory), else none (a ``custom`` wheel
has zero imbalance in Basilisk, as here).

**The speed** of a wheel (WJ-4): the bias speed of the magnetic momentum
management when it is set and not zero, else the wheel's starting speed
``Omega`` [rpm] when not zero, else not known.

**In the pointing budget** (:func:`jitter_contributors`, WJ-5): one
periodic, sinusoidal performance contributor per wheel with an imbalance,
its amplitude per body axis as the spread [arcsec] and its period
(a placeholder while the speed is not known), each value with its source.

Pure Python and NumPy: no Basilisk, no Qt. ``engine.wheel_jitter_run``
measures the same jitter in a short Basilisk run.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import control_gains

#: [arcsec] in one radian.
ARCSEC_PER_RAD = 648000.0 / math.pi
#: [rpm] in one rad/s.
RPM_PER_RAD_S = 30.0 / math.pi
#: The params keys of a reaction wheel that hold its imbalance (Basilisk's names): static [kg*m], dynamic [kg*m^2].
STATIC_KEY, DYNAMIC_KEY = "U_s", "U_d"
#: [-] A wheel frequency below this many times the attitude loop's natural frequency gets a note (WJ-3).
LOOP_FACTOR = 10.0

#: The imbalance Basilisk's ``simIncludeRW.rwFactory`` gives each named wheel type, by type and momentum capacity
#: [N*m*s] (None: the type's one capacity): ``(U_s [kg*m], U_d [kg*m^2])``. A test compares it with the factory.
FACTORY_IMBALANCE = {
    ("Honeywell_HR16", 100.0): (4.8e-6, 15.4e-7),
    ("Honeywell_HR16", 75.0): (3.8e-6, 11.5e-7),
    ("Honeywell_HR16", 50.0): (2.8e-6, 7.7e-7),
    ("Honeywell_HR14", 75.0): (4.8e-6, 13.7e-7),
    ("Honeywell_HR14", 50.0): (3.5e-6, 9.1e-7),
    ("Honeywell_HR14", 25.0): (2.2e-6, 4.6e-7),
    ("Honeywell_HR12", 50.0): (4.4e-6, 9.1e-7),
    ("Honeywell_HR12", 25.0): (2.4e-6, 4.6e-7),
    ("Honeywell_HR12", 12.0): (1.5e-6, 2.2e-7),
    ("BCT_RWP015", None): (1e-7, 1e-8),
    ("NanoAvionics_RW0", None): (1e-7, 1e-8),
}
#: The named types whose factory imbalance Basilisk marks as its own estimate, not a data sheet value.
FACTORY_ESTIMATES = ("BCT_RWP015", "NanoAvionics_RW0")


@dataclass(frozen=True)
class WheelImbalance:
    """One reaction wheel's imbalance, where it sits and how fast it turns.
    ``speed_rpm`` None: not known."""

    wheel: str  # the actuator's name
    spin_axis: tuple  # [-] unit vector, body frame
    position_m: tuple  # [m] rWB_B, from body point B
    static_kg_m: float  # [kg*m] U_s
    dynamic_kg_m2: float  # [kg*m^2] U_d
    source: str  # where the imbalance comes from
    speed_rpm: float | None  # [rpm] the speed the jitter is computed at
    speed_source: str

    @property
    def has_imbalance(self) -> bool:
        return self.static_kg_m > 0.0 or self.dynamic_kg_m2 > 0.0


@dataclass(frozen=True)
class WheelJitter:
    """The jitter one wheel gives: its amplitude about each body axis [rad],
    the torque's amplitude at its speed [N*m] (None without a speed) and
    the period [s] (None without a speed)."""

    imbalance: WheelImbalance
    amplitude_rad: tuple  # (x, y, z) [rad]
    torque_nm: float | None  # [N*m] the imbalance torque's amplitude about the centre of mass at the speed
    period_s: float | None  # [s] 60 / rpm
    notes: tuple  # tuple[str]

    @property
    def wheel(self) -> str:
        return self.imbalance.wheel

    @property
    def frequency_hz(self) -> float | None:
        return None if self.period_s is None else 1.0 / self.period_s

    @property
    def amplitude_arcsec(self) -> tuple:
        return tuple(value * ARCSEC_PER_RAD for value in self.amplitude_rad)


def _number(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def _unit(vector) -> np.ndarray:
    v = np.asarray([float(x) for x in vector], dtype=float)
    return v / np.linalg.norm(v)


def across(spin_axis) -> tuple:
    """Two unit vectors ``(w2, w3)`` across ``spin_axis``, ``w3 = g x w2``."""
    g = _unit(spin_axis)
    helper = np.array([1.0, 0.0, 0.0]) if abs(g[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    w2 = np.cross(g, helper)
    w2 /= np.linalg.norm(w2)
    return w2, np.cross(g, w2)


def factory_imbalance(params: dict) -> tuple | None:
    """``(U_s, U_d)`` that Basilisk's ``rwFactory`` gives the wheel type of
    ``params`` (and its ``maxMomentum``), or None for ``custom`` or an
    unknown capacity."""
    rw_type = params.get("rw_type", "custom")
    if (rw_type, None) in FACTORY_IMBALANCE:
        return FACTORY_IMBALANCE[(rw_type, None)]
    momentum = _number(params.get("maxMomentum"))
    return FACTORY_IMBALANCE.get((rw_type, momentum)) if momentum is not None else None


def _speeds(sc) -> list:
    """``(rpm or None, source)`` of each reaction wheel of ``sc``, in order (WJ-4)."""
    wheels = [a for a in sc.actuators if a.kind == "reaction_wheel"]
    management = getattr(sc, "magnetic_momentum_management", None)
    biases = list(management.wheel_speed_biases_rad_s) if management is not None else []
    found: list[tuple[float | None, str]] = []
    for index, wheel in enumerate(wheels):
        bias = _number(biases[index]) if index < len(biases) else None
        start = _number(wheel.params.get("Omega"))
        if bias:
            found.append((abs(bias) * RPM_PER_RAD_S,
                          f"scenario: {sc.name}.magnetic_momentum_management.wheel_speed_biases_rad_s[{index}] "
                          f"({bias:g} rad/s), the bias speed"))
        elif start:
            found.append((abs(start), f"scenario: {sc.name}.actuators[{wheel.name}].params.Omega, the starting "
                                      "speed"))
        else:
            found.append((None, f"TBD: {wheel.name} has no bias speed and starts at rest"))
    return found


def wheel_imbalance(sc) -> list[WheelImbalance]:
    """The :class:`WheelImbalance` of each reaction wheel of ``sc``, in the
    order of its actuators (the module docstring's rules)."""
    found = []
    wheels = [a for a in sc.actuators if a.kind == "reaction_wheel"]
    for wheel, (rpm, speed_source) in zip(wheels, _speeds(sc)):
        params = wheel.params
        where = f"{sc.name}.actuators[{wheel.name}].params"
        factory = factory_imbalance(params)
        values, sources = [], []
        for slot, key in enumerate((STATIC_KEY, DYNAMIC_KEY)):
            given = _number(params.get(key))
            if given is not None:
                values.append(given)
                sources.append(f"scenario: {where}.{key}")
            elif factory is not None:
                values.append(factory[slot])
                rw_type = params.get("rw_type")
                what = "estimate" if rw_type in FACTORY_ESTIMATES else "value"
                sources.append(f"Basilisk rwFactory: the {rw_type} {what}")
            else:
                values.append(0.0)
                sources.append(f"none: {where}.{key} is not given")
        source = sources[0] if sources[0] == sources[1] or not sources[1] else f"{sources[0]}; {sources[1]}"
        position = params.get("rWB_B", [0.0, 0.0, 0.0])
        found.append(WheelImbalance(wheel.name, tuple(float(v) for v in _unit(params["gsHat_B"])),
                                    tuple(float(v) for v in position), values[0], values[1], source, rpm,
                                    speed_source))
    return found


def torque_vectors(imbalance: WheelImbalance, center_of_mass_m) -> tuple:
    """``(u, v)`` [N*m per (rad/s)^2]: the imbalance torque about the
    centre of mass is ``Omega^2 (u cos(Omega t) + v sin(Omega t))``."""
    w2, w3 = across(imbalance.spin_axis)
    arm = np.asarray(imbalance.position_m, dtype=float) - np.asarray(center_of_mass_m, dtype=float)
    u = imbalance.static_kg_m * np.cross(arm, w2) + imbalance.dynamic_kg_m2 * w2
    v = imbalance.static_kg_m * np.cross(arm, w3) + imbalance.dynamic_kg_m2 * w3
    return u, v


def amplitude_rad(imbalance: WheelImbalance, inertia_kg_m2, center_of_mass_m) -> tuple:
    """[rad] The swing about each body axis of a rigid hub of inertia
    ``inertia_kg_m2`` (row-major 3x3, about the centre of mass) under the
    wheel's imbalance torque, above the control loop's bandwidth (module
    docstring; it does not depend on the speed)."""
    inertia = np.asarray(inertia_kg_m2, dtype=float).reshape(3, 3)
    u, v = torque_vectors(imbalance, center_of_mass_m)
    a, b = np.linalg.solve(inertia, u), np.linalg.solve(inertia, v)
    return tuple(float(x) for x in np.hypot(a, b))


def loop_frequency_hz(sc) -> float | None:
    """[Hz] The attitude loop's natural frequency ``sqrt(K / (4 I)) / 2 pi``
    with the gains the engine applies and the mean inertia, or None
    without attitude control (``mrpFeedback`` near zero error: the MRP is a
    quarter of the angle)."""
    if not getattr(sc, "fsw_mode", None):
        return None
    mean = control_gains.mean_inertia(list(sc.inertia_kg_m2))
    if mean is None:
        return None
    default = control_gains.default_mrp_gains_for_inertia(list(sc.inertia_kg_m2))
    gain = _number(sc.control_params.get("K", default["K"]))
    if gain is None or gain <= 0.0:
        return None
    return math.sqrt(gain / (4.0 * mean)) / (2.0 * math.pi)


def wheel_jitter(sc) -> list[WheelJitter]:
    """The :class:`WheelJitter` of each reaction wheel of ``sc`` that has an
    imbalance, in the order of its actuators."""
    loop = loop_frequency_hz(sc)
    found = []
    for imbalance in wheel_imbalance(sc):
        if not imbalance.has_imbalance:
            continue
        notes = []
        period = torque = None
        if imbalance.speed_rpm is not None:
            period = 60.0 / imbalance.speed_rpm
            omega = imbalance.speed_rpm / RPM_PER_RAD_S
            u, v = torque_vectors(imbalance, sc.center_of_mass_b_m)
            torque = float(omega * omega * max(np.linalg.norm(u), np.linalg.norm(v)))
            if loop is not None and 1.0 / period < LOOP_FACTOR * loop:
                notes.append(f"{imbalance.wheel} turns at {1.0 / period:.3g} Hz, less than {LOOP_FACTOR:g} times the "
                             f"attitude loop's natural frequency ({loop:.3g} Hz): the loop reduces this jitter, so "
                             "the value is on the safe side")
        else:
            notes.append(f"the speed of {imbalance.wheel} is not known, so its period is TBD")
        found.append(WheelJitter(imbalance, amplitude_rad(imbalance, sc.inertia_kg_m2, sc.center_of_mass_b_m),
                                 torque, period, tuple(notes)))
    return found


def contributor_name(wheel: str) -> str:
    return f"{wheel} imbalance jitter"


def contributor(sc, jitter: WheelJitter):
    """The pointing contributor of one wheel's jitter (a
    ``schema.budgets.PointingContributorConfig``, arcsec)."""
    from ..schema.budgets import POINTING_AXES, PointingContributorConfig, SourcedValue

    imbalance = jitter.imbalance
    source = (f"computed: rigid-hub swing under the imbalance of {imbalance.wheel} (U_s {imbalance.static_kg_m:g} "
              f"kg*m, U_d {imbalance.dynamic_kg_m2:g} kg*m^2; {imbalance.source}), hub inertia "
              f"{sc.name}.inertia_kg_m2, above the attitude loop's bandwidth (engine.wheel_jitter)")
    spread = {axis: SourcedValue(float(f"{value:.6g}"), source) for axis, value in zip(POINTING_AXES,
                                                                                 jitter.amplitude_arcsec)}
    if jitter.period_s is not None:
        period = SourcedValue(jitter.period_s, f"computed: 60 / {imbalance.speed_rpm:g} rpm; {imbalance.speed_source}")
    else:
        period = SourcedValue(None, "TBD")
    return PointingContributorConfig(contributor_name(imbalance.wheel), kind="performance", behaviour="periodic",
                                     distribution="sinusoidal", spread_arcsec=spread, period_s=period)


def jitter_contributors(sc, pointing) -> list:
    """The contributors of ``sc``'s wheels with an imbalance that
    ``pointing`` does not hold yet (by name)."""
    names = {c.name for c in pointing.contributors}
    return [contributor(sc, jitter) for jitter in wheel_jitter(sc) if contributor_name(jitter.wheel) not in names]


def report_lines(sc) -> list[str]:
    """The jitter of ``sc``'s wheels as text: one line per wheel, then the
    notes."""
    jitters = wheel_jitter(sc)
    wheels = [a for a in sc.actuators if a.kind == "reaction_wheel"]
    lines = [f"{sc.name}: wheel imbalance jitter, {len(jitters)} of {len(wheels)} wheel(s) with an imbalance"]
    if not jitters:
        return lines
    header = ("Wheel", "Speed [rpm]", "Frequency [Hz]", "U_s [kg*m]", "U_d [kg*m^2]", "Torque [N*m]", "x [arcsec]",
              "y [arcsec]", "z [arcsec]")
    rows: list[tuple[str, ...]] = [header]
    for jitter in jitters:
        imbalance = jitter.imbalance
        rows.append((jitter.wheel, _text(imbalance.speed_rpm), _text(jitter.frequency_hz),
                     f"{imbalance.static_kg_m:.4g}", f"{imbalance.dynamic_kg_m2:.4g}", _text(jitter.torque_nm))
                    + tuple(f"{value:.4g}" for value in jitter.amplitude_arcsec))
    widths = [max(len(row[k]) for row in rows) for k in range(len(header))]
    for row in rows:
        lines.append("  " + "  ".join(cell.ljust(w) if k == 0 else cell.rjust(w)
                                      for k, (cell, w) in enumerate(zip(row, widths))).rstrip())
    lines.append("  amplitude of the swing about each body axis, rigid hub above the attitude loop's bandwidth")
    for jitter in jitters:
        lines.append(f"  {jitter.wheel}: imbalance from {jitter.imbalance.source}; speed from "
                     f"{jitter.imbalance.speed_source}")
        lines += [f"  note: {note}" for note in jitter.notes]
    return lines


def _text(value: float | None) -> str:
    return "TBD" if value is None else f"{value:.4g}"
