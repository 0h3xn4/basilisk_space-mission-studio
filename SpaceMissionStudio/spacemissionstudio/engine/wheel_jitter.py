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
frequency; :func:`wheel_jitter` notes a wheel within ten times of it. The
wheel's own gyroscopic coupling is left out too.

**Flexible solar arrays** (decision WJ-9). With ``solar_arrays`` and a
known speed, the hub swings with the arrays' first modes: each array is
its hinged panel (``engine.solar_arrays``: inertia ``J_q`` about the hinge
line ``h``, spring ``k``, damper ``c``), undeflected, at its initial drive
angle. About body point B, at the torque's frequency ``w``::

    [-w^2 J      -w^2 D      ] [phi]   [T]
    [-w^2 D^T     K - w^2 J_q + i w C] [q  ] = [0],   T = u - i v,

with ``J`` the hub's and the undeflected arrays' inertia (the flight
software's, ``engine.solar_arrays.fsw_inertia_kg_m2``), ``D_i = I_c h + m
r_c x (h x s)`` the coupling of array ``i`` (``I_c`` the panel's inertia
about its centre ``r_c``, ``s`` from the hinge to the centre) and ``q``
the hinge angles. The amplitude about each axis is ``|phi_k|``. Far below
the arrays' modes this is the rigid spacecraft's swing (``J``), far above
them that of the spacecraft with each panel free to turn on its hinge;
near a coupled mode it is larger than either, by as much as the damping
allows. The hub's translation is left out (the
arrays' mass moves the centre of mass a little). Without arrays, or
without a speed, the swing is the rigid hub's, as above.

**Harmonics** (decision WJ-10). A wheel's params can list harmonics as
``U_harmonics``: ``[[h, U_s, U_d], ...]``, each a torque of the same form
at ``h`` times the speed with its own imbalance coefficients (the
harmonic model of reaction wheel disturbances measured on a test stand:
a coefficient times the speed squared, at a fixed ratio to the speed).
The rigid hub swings by ``|I^-1 (u_h - i v_h)| / h^2`` for each, again
whatever the speed; with flexible arrays the frequency ``h`` times the
speed sets it. Basilisk's ``JitterSimple`` has the fundamental only, so
``engine.wheel_jitter_run`` measures that alone.

**Rotor modes** (second-pass review idea I42-38, decisions WJ-11 to
WJ-14). A wheel's rotor sits on bearings that give it a radial
(translation) mode and a rocking (tilt) mode. Near either, the force and
torque that reach the spacecraft are larger than ``U_s Omega^2`` and
``U_d Omega^2``. This is the published model of Masterson, Miller and
Grogan (J. Sound Vib. 249(3), 2002, and Masterson's MIT thesis, 1999; idea from
NASA's 42, no 42 code), in this project's own words: the
rotor on a spring and a damper, its mount held fixed. At the frequency
``w`` of the torque, the static part is multiplied by

    G_r(w) = (1 + 2 i z r) / (1 - r^2 + 2 i z r),   r = w / w_r,

with ``w_r`` the radial mode and ``z`` its damping ratio, and the dynamic
part by

    G_t(w) = (1 + 2 i z r) / (1 - r^2 + s p (Omega / w_t) r + 2 i z r),   r = w / w_t,

with ``w_t`` the rocking mode at rest, ``p = I_p / I_t`` the rotor's
inertia about its spin axis over that across it, and ``s`` +1 for a
forward whirl, -1 for a backward one (the gyroscopic term). The
imbalance itself is a forward whirl. A harmonic's direction is not known,
so the larger swing of the two is taken (on the safe side). The params
``radial_mode_hz`` with ``radial_damping``, and ``rocking_mode_hz`` with
``rocking_damping`` and ``rotor_inertia_ratio``, turn the modes on
(:data:`ROTOR_MODE_KEYS`). Without a speed the frequency is not known,
and the modes are left out with a note. Basilisk's ``JitterSimple`` has
no rotor modes, so ``engine.wheel_jitter_run`` compares its run with the
estimate without them.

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
and one more per harmonic, its amplitude per body axis as the spread
[arcsec] and its period (a placeholder while the speed is not known), each
value with its source.

Pure Python and NumPy: no Basilisk, no Qt. ``engine.wheel_jitter_run``
measures the same jitter in a short Basilisk run.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..schema.arms import all_segments
from . import control_gains

#: [arcsec] in one radian.
ARCSEC_PER_RAD = 648000.0 / math.pi
#: [rpm] in one rad/s.
RPM_PER_RAD_S = 30.0 / math.pi
#: The params keys of a reaction wheel that hold its imbalance (Basilisk's names): static [kg*m], dynamic [kg*m^2].
STATIC_KEY, DYNAMIC_KEY = "U_s", "U_d"
#: The params key of a wheel's harmonics (WJ-10): ``[[ratio to the speed, U_s [kg*m], U_d [kg*m^2]], ...]``.
HARMONICS_KEY = "U_harmonics"
#: The params keys of a wheel's rotor modes (WJ-11), for the estimate only: the radial mode [Hz] and its damping
#: ratio [-], the rocking mode at rest [Hz], its damping ratio [-] and the rotor's polar over transverse inertia [-].
RADIAL_HZ_KEY, RADIAL_DAMPING_KEY = "radial_mode_hz", "radial_damping"
ROCKING_HZ_KEY, ROCKING_DAMPING_KEY, INERTIA_RATIO_KEY = "rocking_mode_hz", "rocking_damping", "rotor_inertia_ratio"
ROTOR_MODE_KEYS = (RADIAL_HZ_KEY, RADIAL_DAMPING_KEY, ROCKING_HZ_KEY, ROCKING_DAMPING_KEY, INERTIA_RATIO_KEY)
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
class RotorModes:
    """A wheel's rotor modes on a fixed mount (module docstring, WJ-11):
    the radial mode [Hz] and the rocking mode at rest [Hz], each None when
    not given, with their damping ratios and the rotor's ``I_p / I_t``."""

    radial_hz: float | None = None
    radial_damping: float = 0.0
    rocking_hz: float | None = None
    rocking_damping: float = 0.0
    inertia_ratio: float = 0.0

    def radial_gain(self, frequency_rad_s: float) -> complex:
        """``G_r``: how much more force the static imbalance puts on the
        mount at ``frequency_rad_s`` than ``U_s Omega^2``."""
        if self.radial_hz is None:
            return 1.0 + 0.0j
        r = frequency_rad_s / (2.0 * math.pi * self.radial_hz)
        lead = 2j * self.radial_damping * r
        return (1.0 + lead) / (1.0 - r * r + lead)

    def rocking_gain(self, frequency_rad_s: float, speed_rad_s: float, whirl: int = 1) -> complex:
        """``G_t``: the same for the dynamic imbalance's torque, with the
        gyroscopic term of a rotor turning at ``speed_rad_s``; ``whirl`` +1
        forward, -1 backward."""
        if self.rocking_hz is None:
            return 1.0 + 0.0j
        mode = 2.0 * math.pi * self.rocking_hz
        r = frequency_rad_s / mode
        lead = 2j * self.rocking_damping * r
        return (1.0 + lead) / (1.0 - r * r + whirl * self.inertia_ratio * (speed_rad_s / mode) * r + lead)

    def words(self) -> str:
        """The modes as text, for sources and notes."""
        parts = []
        if self.radial_hz is not None:
            parts.append(f"radial mode {self.radial_hz:g} Hz, damping {self.radial_damping:g}")
        if self.rocking_hz is not None:
            parts.append(f"rocking mode {self.rocking_hz:g} Hz at rest, damping {self.rocking_damping:g}, "
                         f"I_p/I_t {self.inertia_ratio:g}")
        return "; ".join(parts)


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

    harmonics: tuple = ()  # ((ratio, U_s [kg*m], U_d [kg*m^2]), ...) from params U_harmonics (WJ-10)
    modes: RotorModes | None = None  # the rotor's modes from params (WJ-11), None: not given

    @property
    def has_imbalance(self) -> bool:
        return self.static_kg_m > 0.0 or self.dynamic_kg_m2 > 0.0 or bool(self.harmonics)


@dataclass(frozen=True)
class HarmonicJitter:
    """The swing one harmonic of a wheel gives (WJ-10): its ratio to the
    speed, its amplitude about each body axis [rad] and its period [s]
    (None without a speed)."""

    ratio: float
    amplitude_rad: tuple  # (x, y, z) [rad]
    period_s: float | None

    @property
    def amplitude_arcsec(self) -> tuple:
        return tuple(value * ARCSEC_PER_RAD for value in self.amplitude_rad)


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
    harmonics: tuple = ()  # HarmonicJitter, one per harmonic of the wheel (WJ-10)
    flexible: bool = False  # True: the swing includes the solar arrays' flexing (WJ-9)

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


def rotor_modes(params: dict) -> RotorModes | None:
    """The :class:`RotorModes` of a wheel's params, or None when they give
    neither mode (the schema checks the values)."""
    radial = _number(params.get(RADIAL_HZ_KEY))
    rocking = _number(params.get(ROCKING_HZ_KEY))
    if radial is None and rocking is None:
        return None
    return RotorModes(radial, _number(params.get(RADIAL_DAMPING_KEY)) or 0.0, rocking,
                      _number(params.get(ROCKING_DAMPING_KEY)) or 0.0, _number(params.get(INERTIA_RATIO_KEY)) or 0.0)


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
        harmonics = tuple((float(h), float(cs), float(cd)) for h, cs, cd in params.get(HARMONICS_KEY, ()))
        found.append(WheelImbalance(wheel.name, tuple(float(v) for v in _unit(params["gsHat_B"])),
                                    tuple(float(v) for v in position), values[0], values[1], source, rpm,
                                    speed_source, harmonics, rotor_modes(params)))
    return found


def torque_vectors(imbalance: WheelImbalance, center_of_mass_m, coefficients: tuple | None = None) -> tuple:
    """``(u, v)`` [N*m per (rad/s)^2]: the imbalance torque about the
    centre of mass is ``Omega^2 (u cos(Omega t) + v sin(Omega t))``; with
    ``coefficients`` ``(U_s, U_d)`` those of a harmonic instead."""
    static, dynamic = coefficients if coefficients is not None else (imbalance.static_kg_m,
                                                                     imbalance.dynamic_kg_m2)
    w2, w3 = across(imbalance.spin_axis)
    arm = np.asarray(imbalance.position_m, dtype=float) - np.asarray(center_of_mass_m, dtype=float)
    u = static * np.cross(arm, w2) + dynamic * w2
    v = static * np.cross(arm, w3) + dynamic * w3
    return u, v


def torque_phasor(imbalance: WheelImbalance, center_of_mass_m, coefficients: tuple | None = None,
                  ratio: float = 1.0, speed_rad_s: float | None = None, whirl: int = 1) -> np.ndarray:
    """[N*m per (rad/s)^2] The complex torque ``P`` about the centre of
    mass: the torque is ``Omega^2 Re(P e^(i ratio Omega t))``. Without
    rotor modes or a speed ``P = u - i v`` (:func:`torque_vectors`); with
    them the static part is multiplied by ``G_r`` and the dynamic part by
    ``G_t`` at ``ratio`` times the speed (module docstring)."""
    static, dynamic = coefficients if coefficients is not None else (imbalance.static_kg_m,
                                                                     imbalance.dynamic_kg_m2)
    w2, w3 = across(imbalance.spin_axis)
    turning = w2 - 1j * w3
    arm = np.asarray(imbalance.position_m, dtype=float) - np.asarray(center_of_mass_m, dtype=float)
    force_part = static * (np.cross(arm, w2) - 1j * np.cross(arm, w3))
    torque_part = dynamic * turning
    modes = imbalance.modes
    if modes is None or speed_rad_s is None:
        return force_part + torque_part
    frequency = ratio * speed_rad_s
    return (modes.radial_gain(frequency) * force_part
            + modes.rocking_gain(frequency, speed_rad_s, whirl) * torque_part)


def peak(phasor) -> float:
    """The largest length of ``Re(phasor e^(i theta))`` over a turn."""
    u, v = np.real(phasor), -np.imag(phasor)
    a, b, c = float(u @ u), float(v @ v), float(u @ v)
    return math.sqrt(max(0.0, 0.5 * (a + b) + math.sqrt(0.25 * (a - b) ** 2 + c * c)))


def amplitude_rad(imbalance: WheelImbalance, inertia_kg_m2, center_of_mass_m) -> tuple:
    """[rad] The swing about each body axis of a rigid hub of inertia
    ``inertia_kg_m2`` (row-major 3x3, about the centre of mass) under the
    wheel's imbalance torque, above the control loop's bandwidth (module
    docstring; it does not depend on the speed)."""
    inertia = np.asarray(inertia_kg_m2, dtype=float).reshape(3, 3)
    u, v = torque_vectors(imbalance, center_of_mass_m)
    a, b = np.linalg.solve(inertia, u), np.linalg.solve(inertia, v)
    return tuple(float(x) for x in np.hypot(a, b))


def _array_terms(sc) -> list:
    """``(D, J_q, k, c)`` of each solar array of ``sc``, undeflected at its
    initial drive angle (WJ-9): its coupling to the hub's rotation about
    body point B [kg*m^2], its inertia about the hinge line, its hinge
    spring and damper."""
    from .array_drive import turned_normal
    from .solar_arrays import hinge_inertia_kg_m2, hinge_stiffness_damping, plate_inertia_kg_m2

    terms = []
    for array in sc.solar_arrays:
        d = _unit(array.deploy_direction_b)
        n = _unit(array.normal_b)
        n = turned_normal(d, (n - d * float(d @ n)) / np.linalg.norm(n - d * float(d @ n)),
                          math.radians(array.drive_initial_angle_deg))
        frame = np.vstack([-d, np.cross(n, -d), n])  # rows h1, h2 (the hinge line), h3, as dcm_hb
        hinge = frame[1]
        arm = 0.5 * array.span_m * d  # [m] from the hinge to the centre
        centre = np.asarray(array.hinge_position_b, dtype=float) + arm  # [m] from B
        about_centre = frame.T @ plate_inertia_kg_m2(array) @ frame
        coupling = about_centre @ hinge + array.mass_kg * np.cross(centre, np.cross(hinge, arm))
        stiffness, damping = hinge_stiffness_damping(array)
        terms.append((coupling, hinge_inertia_kg_m2(array), stiffness, damping))
    return terms


def flexible_amplitude_rad(sc, u, v, omega_rad_s: float) -> tuple:
    """[rad] The hub's swing about each body axis under the torque
    ``u cos(w t) + v sin(w t)`` [N*m] at ``omega_rad_s`` with the solar
    arrays flexing (module docstring, WJ-9)."""
    from .solar_arrays import fsw_inertia_kg_m2

    terms = _array_terms(sc)
    size = 3 + len(terms)
    w2 = omega_rad_s * omega_rad_s
    matrix = np.zeros((size, size), dtype=complex)
    matrix[:3, :3] = -w2 * np.asarray(fsw_inertia_kg_m2(sc), dtype=float).reshape(3, 3)
    for index, (coupling, inertia, stiffness, damping) in enumerate(terms):
        row = 3 + index
        matrix[:3, row] = matrix[row, :3] = -w2 * coupling
        matrix[row, row] = stiffness - w2 * inertia + 1j * omega_rad_s * damping
    load = np.zeros(size, dtype=complex)
    load[:3] = np.asarray(u, dtype=float) - 1j * np.asarray(v, dtype=float)
    return tuple(float(x) for x in np.abs(np.linalg.solve(matrix, load)[:3]))


def flexible_phasor_amplitude_rad(sc, phasor, omega_rad_s: float) -> tuple:
    """[rad] :func:`flexible_amplitude_rad` for the torque
    ``Re(phasor e^(i w t))`` [N*m]."""
    phasor = np.asarray(phasor, dtype=complex)
    return flexible_amplitude_rad(sc, np.real(phasor), -np.imag(phasor), omega_rad_s)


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
    if getattr(sc, "flight_software", None) is not None:
        gain = _number(control_gains.loop_gains(sc, list(sc.inertia_kg_m2))[0]["K"])
    else:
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
            if imbalance.modes is None:
                u, v = torque_vectors(imbalance, sc.center_of_mass_b_m)
                torque = float(omega * omega * max(np.linalg.norm(u), np.linalg.norm(v)))
            else:
                torque = float(omega * omega * peak(torque_phasor(imbalance, sc.center_of_mass_b_m,
                                                                  speed_rad_s=omega)))
                notes.append(_mode_note(sc, imbalance, omega))
            if loop is not None and 1.0 / period < LOOP_FACTOR * loop:
                notes.append(f"{imbalance.wheel} turns at {1.0 / period:.3g} Hz, less than {LOOP_FACTOR:g} times the "
                             f"attitude loop's natural frequency ({loop:.3g} Hz): the loop reduces this jitter, so "
                             "the value is on the safe side")
        else:
            notes.append(f"the speed of {imbalance.wheel} is not known, so its period is TBD")
            if imbalance.modes is not None:
                notes.append(f"{imbalance.wheel}: without a speed its rotor modes are left out")
        flexible = bool(sc.solar_arrays) and period is not None
        if imbalance.static_kg_m > 0.0 or imbalance.dynamic_kg_m2 > 0.0:
            swing = _swing(sc, imbalance, None, 1.0, period)
        else:
            swing = (0.0, 0.0, 0.0)
        harmonics = tuple(HarmonicJitter(ratio, _swing(sc, imbalance, (static, dynamic), ratio, period),
                                         None if period is None else period / ratio)
                          for ratio, static, dynamic in imbalance.harmonics)
        if flexible and period is not None:  # (flexible already says the period is known)
            rigid = _rigid_swing(sc, imbalance, 2.0 * math.pi / period)
            if max(swing) > max(rigid) * 1.0001:
                notes.append(f"{imbalance.wheel}: the solar arrays' flexing raises the swing to "
                             f"{max(swing) / max(rigid):.3g} times the hub's alone at {1.0 / period:.3g} Hz")
        elif sc.solar_arrays:
            notes.append(f"{imbalance.wheel}: without a speed the swing is the hub's alone; the solar arrays' "
                         "flexing is left out")
        if all_segments(sc):
            notes.append(f"{imbalance.wheel}: the arms and booms are left out")
        found.append(WheelJitter(imbalance, swing, torque, period, tuple(notes), harmonics, flexible))
    return found


def _swing(sc, imbalance: WheelImbalance, coefficients: tuple | None, ratio: float, period: float | None) -> tuple:
    """[rad] The swing about each axis of the wheel's fundamental
    (``coefficients`` None, ``ratio`` 1) or of one harmonic: with the
    solar arrays flexing when ``sc`` has them and the speed is known, else
    the rigid hub's, ``|I^-1 P| / ratio^2``. With rotor modes and a speed,
    a harmonic takes the larger swing of a forward and a backward whirl
    (WJ-12)."""
    speed = None if period is None else 2.0 * math.pi / period  # [rad/s] the wheel's
    whirls = (1, -1) if coefficients is not None and imbalance.modes is not None and speed is not None else (1,)
    swings = [_one_swing(sc, torque_phasor(imbalance, sc.center_of_mass_b_m, coefficients, ratio, speed, whirl),
                         ratio, speed) for whirl in whirls]
    return tuple(max(values) for values in zip(*swings))


def _one_swing(sc, phasor, ratio: float, speed: float | None) -> tuple:
    if sc.solar_arrays and speed is not None:
        return flexible_phasor_amplitude_rad(sc, speed * speed * phasor, ratio * speed)
    inertia = np.asarray(sc.inertia_kg_m2, dtype=float).reshape(3, 3)
    return tuple(float(x) / (ratio * ratio) for x in np.abs(np.linalg.solve(inertia, phasor)))


def _rigid_swing(sc, imbalance: WheelImbalance, speed: float) -> tuple:
    """[rad] The rigid hub's swing under the fundamental, with the rotor
    modes when the wheel has them (the reference of the arrays' note)."""
    inertia = np.asarray(sc.inertia_kg_m2, dtype=float).reshape(3, 3)
    phasor = torque_phasor(imbalance, sc.center_of_mass_b_m, speed_rad_s=speed)
    return tuple(float(x) for x in np.abs(np.linalg.solve(inertia, phasor)))


def _mode_note(sc, imbalance: WheelImbalance, omega: float) -> str:
    """The note on how much a wheel's rotor modes raise its swing at its
    speed (WJ-13)."""
    plain = torque_phasor(imbalance, sc.center_of_mass_b_m)
    raised = torque_phasor(imbalance, sc.center_of_mass_b_m, speed_rad_s=omega)
    base = peak(plain)
    factor = peak(raised) / base if base > 0.0 else 1.0
    words = imbalance.modes.words() if imbalance.modes is not None else ""
    return (f"{imbalance.wheel}: its rotor modes ({words}) change the imbalance torque to "
            f"{factor:.3g} times its value at {omega / (2.0 * math.pi):.3g} Hz")


def contributor_name(wheel: str, ratio: float | None = None) -> str:
    """The contributor's name: ``"rw-1 imbalance jitter"``, and for a
    harmonic ``"rw-1 imbalance jitter at 2x speed"``."""
    return f"{wheel} imbalance jitter" if ratio is None else f"{wheel} imbalance jitter at {ratio:g}x speed"


def contributor(sc, jitter: WheelJitter):
    """The pointing contributor of one wheel's jitter (a
    ``schema.budgets.PointingContributorConfig``, arcsec)."""
    from ..schema.budgets import POINTING_AXES, PointingContributorConfig, SourcedValue

    imbalance = jitter.imbalance
    if jitter.flexible:
        source = (f"computed: swing of the hub with the solar arrays flexing under the imbalance of "
                  f"{imbalance.wheel} (U_s {imbalance.static_kg_m:g} kg*m, U_d {imbalance.dynamic_kg_m2:g} kg*m^2; "
                  f"{imbalance.source}) at {imbalance.speed_rpm:g} rpm, hub inertia {sc.name}.inertia_kg_m2 and "
                  f"{sc.name}.solar_arrays (engine.wheel_jitter)")
    else:
        source = (f"computed: rigid-hub swing under the imbalance of {imbalance.wheel} (U_s "
                  f"{imbalance.static_kg_m:g} kg*m, U_d {imbalance.dynamic_kg_m2:g} kg*m^2; {imbalance.source}), "
                  f"hub inertia {sc.name}.inertia_kg_m2, above the attitude loop's bandwidth (engine.wheel_jitter)")
    source += _modes_words(jitter)
    spread = {axis: SourcedValue(float(f"{value:.6g}"), source) for axis, value in zip(POINTING_AXES,
                                                                                 jitter.amplitude_arcsec)}
    if jitter.period_s is not None:
        period = SourcedValue(jitter.period_s, f"computed: 60 / {imbalance.speed_rpm:g} rpm; {imbalance.speed_source}")
    else:
        period = SourcedValue(None, "TBD")
    return PointingContributorConfig(contributor_name(imbalance.wheel), kind="performance", behaviour="periodic",
                                     distribution="sinusoidal", spread_arcsec=spread, period_s=period)


def harmonic_contributor(sc, jitter: WheelJitter, harmonic: HarmonicJitter):
    """The pointing contributor of one harmonic of a wheel (WJ-10)."""
    from ..schema.budgets import POINTING_AXES, PointingContributorConfig, SourcedValue

    imbalance = jitter.imbalance
    source = (f"computed: {_hub_words(jitter)} under harmonic {harmonic.ratio:g} of {imbalance.wheel} "
              f"({sc.name}.actuators[{imbalance.wheel}].params.{HARMONICS_KEY}) (engine.wheel_jitter)"
              + _modes_words(jitter))
    spread = {axis: SourcedValue(float(f"{value:.6g}"), source) for axis, value in zip(POINTING_AXES,
                                                                                 harmonic.amplitude_arcsec)}
    if harmonic.period_s is not None:
        period = SourcedValue(harmonic.period_s, f"computed: 60 / ({imbalance.speed_rpm:g} rpm x {harmonic.ratio:g}); "
                                                 f"{imbalance.speed_source}")
    else:
        period = SourcedValue(None, "TBD")
    return PointingContributorConfig(contributor_name(imbalance.wheel, harmonic.ratio), kind="performance",
                                     behaviour="periodic", distribution="sinusoidal", spread_arcsec=spread,
                                     period_s=period)


def _modes_words(jitter: WheelJitter) -> str:
    """``"; with rotor modes ..."`` when the swing includes the wheel's
    rotor modes (a speed is known), else nothing."""
    modes = jitter.imbalance.modes
    if modes is None or jitter.period_s is None:
        return ""
    return f"; with the rotor modes of {jitter.wheel} ({modes.words()})"


def _hub_words(jitter: WheelJitter) -> str:
    return ("swing of the hub with the solar arrays flexing, at the speed" if jitter.flexible
            else "rigid-hub swing, above the attitude loop's bandwidth")


def jitter_contributors(sc, pointing) -> list:
    """The contributors of ``sc``'s wheels with an imbalance, and of their
    harmonics, that ``pointing`` does not hold yet (by name)."""
    names = {c.name for c in pointing.contributors}
    found = []
    for jitter in wheel_jitter(sc):
        if max(jitter.amplitude_rad) > 0.0 and contributor_name(jitter.wheel) not in names:
            found.append(contributor(sc, jitter))
        found += [harmonic_contributor(sc, jitter, harmonic) for harmonic in jitter.harmonics
                  if contributor_name(jitter.wheel, harmonic.ratio) not in names]
    return found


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
        for harmonic, (_, static, dynamic) in zip(jitter.harmonics, imbalance.harmonics):
            frequency = None if harmonic.period_s is None else 1.0 / harmonic.period_s
            rows.append((f"  x{harmonic.ratio:g}", "", _text(frequency), f"{static:.4g}", f"{dynamic:.4g}", "")
                        + tuple(f"{value:.4g}" for value in harmonic.amplitude_arcsec))
    widths = [max(len(row[k]) for row in rows) for k in range(len(header))]
    for row in rows:
        lines.append("  " + "  ".join(cell.ljust(w) if k == 0 else cell.rjust(w)
                                      for k, (cell, w) in enumerate(zip(row, widths))).rstrip())
    if any(jitter.flexible for jitter in jitters):
        lines.append("  amplitude of the swing about each body axis, the hub with the solar arrays flexing")
    else:
        lines.append("  amplitude of the swing about each body axis, rigid hub above the attitude loop's bandwidth")
    if any(jitter.harmonics for jitter in jitters):
        lines.append("  rows x<h>: the wheel's harmonic at h times its speed (params U_harmonics)")
    if any(jitter.imbalance.modes is not None and jitter.period_s is not None for jitter in jitters):
        lines.append("  with the rotor modes of the wheels that have them (params radial_mode_hz, rocking_mode_hz)")
    for jitter in jitters:
        lines.append(f"  {jitter.wheel}: imbalance from {jitter.imbalance.source}; speed from "
                     f"{jitter.imbalance.speed_source}")
        lines += [f"  note: {note}" for note in jitter.notes]
    return lines


def _text(value: float | None) -> str:
    return "TBD" if value is None else f"{value:.4g}"
