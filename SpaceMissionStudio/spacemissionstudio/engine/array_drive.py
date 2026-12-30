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
r"""
Solar array drives (``SolarArrayConfig.drive``, schema 11; 42 review
I42-05, decisions SAD-1 to SAD-6).

An array with a drive turns about its deploy direction ``a`` (the boom
axis, right hand) at its root, and still flexes about its hinge. Basilisk's
``spinningBodyTwoDOFStateEffector`` carries it (:func:`engine.solar_arrays.
build_solar_arrays`): body 1, without mass, is the drive and turns about
``a``; body 2 is the panel and flexes about the hinge line, which turns
with the drive. Its reaction acts on the hub.

**The drive turns at a commanded rate** (a rate loop, decision SAD-4):
the effector's damper on axis 1 acts on the drive's rate less the rate
that :class:`SolarArrayDrive` writes to ``spinningBodyRefInMsgs[0]``
(``k1 = 0``, ``c1 = J / tau``, ``J`` the panel's inertia about ``a``,
``tau = 1 / (2 pi`` :data:`RATE_LOOP_HZ` ``)``), so the drive's rate
approaches the command without overshoot: it never turns faster than
``drive_max_rate_deg_s``. Each step the command is the target's own rate
plus a gain on the angle still to go, the short way round (a drive turns
without end stops: a slip ring, decision SAD-3), limited to the maximum
rate. The gain is :data:`ANGLE_GAIN_PER_S`, less where the step is long.

**Sun tracking.** The angle that best turns the cell side to the Sun is
the angle about ``a`` from the cell normal at drive angle 0, ``n0``, to the
Sun direction ``s`` with its part along ``a`` taken out
(``s_p = s - (s . a) a``)::

    theta* = atan2(a . (n0 x s_p), n0 . s_p)

the method of Basilisk's ``solarArrayReference`` (maximum power mode)
and of 42's one-axis gimbal pointing (``PointGimbalToTarget``; the idea
only, no code: 42 is NOSA 1.3). While the Sun is within
:data:`ALONG_AXIS_RAD` of ``a`` no angle is better than another, and the
drive stops. ``s`` is the true Sun direction in the body frame: the
drive's own electronics point it from the ephemeris and the attitude,
whatever the attitude control does, also in eclipse (decision SAD-2).

A "fixed" array with a non-zero ``drive_initial_angle_deg`` has its drive
locked at that angle (``motorLockInMsg``).

**End stops** (``drive_min_angle_deg``, ``drive_max_angle_deg``, decision
SAD-8). The drive turns only between them, so it cannot always take the
short way round: of the turns of ``theta*`` (``theta* + 2 pi k``) it heads
for the one between the stops nearest its angle, and, with none between
them, for the stop nearer to ``theta*``, where it waits
(:func:`stopped_target`). It never crosses the gap outside the stops: the
angle still to go is not wrapped.

**Two axes** (``drive`` "sun_tracking_two_axis", decision SAD-9). A second
axis at the root tips the array about its hinge line ``h2 = a x n0``
(body 2's axis); tipping by ``e`` turns the cell normal ``n`` to
``n cos e - a sin e``. With ``n`` the normal at the first axis's target
(``s_p`` over its length; the normal at the stop when the target is a
stop), the tip that turns the normal to the Sun is::

    e* = atan2(-(s . a), s . n)

held within ``drive_elevation_limit_deg`` (:func:`elevation_target`). The
tip is a reference angle and rate for body 2 (``spinningBodyRefInMsgs
[1]``): the panel's hinge spring and damper act on its angle less the
reference, so the panel follows the tip and flexes about it. The
reference turns at no more than ``drive_max_rate_deg_s``, by the first
axis's rate command without the target's rate fed forward: the target
moves with the hub, and fed forward its rate would move the panel at
every frequency of the hub's motion, its bending mode among them. In
trials, with the attitude control holding the orbit frame, that loop
grew without bound; without it the tip lags the Sun by its rate over
:data:`ANGLE_GAIN_PER_S` (0.3 deg in low Earth orbit).

Everything above :func:`_make_module` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

RATE_LOOP_HZ = 0.2  # [Hz] the bandwidth of the drive's rate loop (decision SAD-4)
ANGLE_GAIN_PER_S = 0.2  # [1/s] the command's gain on the angle still to go
ALONG_AXIS_RAD = math.radians(0.5)  # [rad] the Sun this close to the drive axis: the drive stops
PRIORITY = 60  # in the dynamics task: before the effector, which reads the command
EFFECTOR_PRIORITY = 55  # the effector: before the solar panels (50), which read the panel's state


def _unit(vector) -> np.ndarray:
    v = np.asarray(vector, dtype=float)
    return v / np.linalg.norm(v)


def drive_axes(array) -> tuple[np.ndarray, np.ndarray]:
    """``(a, n0)``: the drive axis (the deploy direction) and the cell
    normal at drive angle 0, unit and exactly perpendicular, as
    ``engine.solar_arrays.dcm_hb`` takes them."""
    a = _unit(array.deploy_direction_b)
    n = _unit(array.normal_b)
    n = n - a * float(a @ n)
    return a, n / np.linalg.norm(n)


def turned_normal(a: np.ndarray, n0: np.ndarray, angle_rad) -> np.ndarray:
    """The cell normal at drive angle ``angle_rad`` (a number, or ``(n,)``
    for ``(n, 3)``): ``n0`` turned about ``a``, right hand."""
    angle = np.asarray(angle_rad, dtype=float)
    side = np.cross(a, n0)
    return np.cos(angle)[..., None] * n0 + np.sin(angle)[..., None] * side


def sun_angle_target(a: np.ndarray, n0: np.ndarray, sun_b: np.ndarray) -> float | None:
    """[rad] ``theta*``, the drive angle in (-pi, pi] that best turns the
    cell side to the body-frame Sun direction ``sun_b``; None while the Sun
    is within :data:`ALONG_AXIS_RAD` of the axis."""
    x, y, z = (float(v) for v in sun_b)
    a1, a2, a3 = (float(v) for v in a)
    n1, n2, n3 = (float(v) for v in n0)
    along = a1 * x + a2 * y + a3 * z
    if abs(along) >= math.cos(ALONG_AXIS_RAD) * math.sqrt(x * x + y * y + z * z):
        return None
    x, y, z = x - along * a1, y - along * a2, z - along * a3  # the part square to the axis
    side = a1 * (n2 * z - n3 * y) + a2 * (n3 * x - n1 * z) + a3 * (n1 * y - n2 * x)
    return math.atan2(side, n1 * x + n2 * y + n3 * z)


def sun_in_body(sigma_bn, sun_n) -> tuple[float, float, float]:
    """The components in B of the inertial vector ``sun_n``, for the
    attitude ``sigma_bn`` (MRPs): ``[BN(sigma)] sun_n`` with
    ``[BN] = I + (8 [s~]^2 - 4 (1 - s^2) [s~]) / (1 + s^2)^2``, on plain
    numbers. The drive asks for it at every step, and numpy takes several
    times as long for one vector."""
    s1, s2, s3 = sigma_bn
    x, y, z = sun_n
    square = s1 * s1 + s2 * s2 + s3 * s3
    scale = 1.0 / ((1.0 + square) * (1.0 + square))
    c1, c2, c3 = s2 * z - s3 * y, s3 * x - s1 * z, s1 * y - s2 * x  # sigma x v
    d1, d2, d3 = s2 * c3 - s3 * c2, s3 * c1 - s1 * c3, s1 * c2 - s2 * c1  # sigma x (sigma x v)
    twice, once = 8.0 * scale, 4.0 * (1.0 - square) * scale
    return x + twice * d1 - once * c1, y + twice * d2 - once * c2, z + twice * d3 - once * c3


def wrap(angle_rad: float) -> float:
    """``angle_rad`` in (-pi, pi]."""
    wrapped = math.remainder(angle_rad, 2.0 * math.pi)
    return math.pi if wrapped == -math.pi else wrapped


def rate_command(angle_rad: float, target_rad: float | None, target_rate_rad_s: float, max_rate_rad_s: float,
                 dt_s: float) -> float:
    """[rad/s] The drive's rate command: ``target_rate_rad_s`` plus a gain
    on the angle from ``angle_rad`` to ``target_rad`` the short way round,
    within ``max_rate_rad_s``; 0 where the target is None. The gain is
    :data:`ANGLE_GAIN_PER_S`, at most ``0.5 / dt_s`` so that a long step
    does not overshoot."""
    if target_rad is None:
        return 0.0
    gain = ANGLE_GAIN_PER_S if dt_s <= 0.0 else min(ANGLE_GAIN_PER_S, 0.5 / dt_s)
    command = target_rate_rad_s + gain * wrap(target_rad - angle_rad)
    return min(max_rate_rad_s, max(-max_rate_rad_s, command))


def stopped_target(target_rad: float | None, angle_rad: float, low_rad: float,
                   high_rad: float) -> tuple[float | None, bool]:
    """``(goal, reachable)`` for a drive with end stops at ``low_rad`` and
    ``high_rad`` (SAD-8): the turn of ``target_rad`` between the stops
    nearest ``angle_rad``, True; with none between them, the stop nearer
    to ``target_rad`` (wrapped), False. ``(None, False)`` without a
    target."""
    if target_rad is None:
        return None, False
    first = target_rad + 2.0 * math.pi * math.ceil((low_rad - target_rad) / (2.0 * math.pi))
    turns = []
    while first <= high_rad + 1e-12:
        turns.append(first)
        first += 2.0 * math.pi
    if turns:
        return min(turns, key=lambda turn: abs(turn - angle_rad)), True
    to_low, to_high = abs(wrap(target_rad - low_rad)), abs(wrap(target_rad - high_rad))
    return (low_rad if to_low <= to_high else high_rad), False


def stopped_rate_command(angle_rad: float, goal_rad: float | None, reachable: bool, target_rate_rad_s: float,
                         max_rate_rad_s: float, dt_s: float) -> float:
    """[rad/s] :func:`rate_command` for a drive with end stops: the angle
    still to go is ``goal_rad - angle_rad``, not wrapped (the drive does
    not cross the gap between the stops), and the target's rate is fed
    forward only while the goal is the target itself."""
    if goal_rad is None:
        return 0.0
    gain = ANGLE_GAIN_PER_S if dt_s <= 0.0 else min(ANGLE_GAIN_PER_S, 0.5 / dt_s)
    command = (target_rate_rad_s if reachable else 0.0) + gain * (goal_rad - angle_rad)
    return min(max_rate_rad_s, max(-max_rate_rad_s, command))


def elevation_target(a: np.ndarray, n0: np.ndarray, sun_b: np.ndarray, drive_rad: float,
                     limit_rad: float) -> float:
    """[rad] ``e*``, the tip about the hinge line that best turns the cell
    side to ``sun_b`` with the first axis at ``drive_rad``, within
    ``limit_rad`` (SAD-9)."""
    s = _unit(sun_b)
    normal = turned_normal(a, n0, drive_rad)
    tip = math.atan2(-float(s @ a), float(s @ normal))
    return min(limit_rad, max(-limit_rad, tip))


def panel_normal(a: np.ndarray, n0: np.ndarray, drive_rad, tip_rad) -> np.ndarray:
    """The cell normal turned by ``drive_rad`` about ``a`` and then tipped
    by ``tip_rad`` about the turned hinge line: ``n cos e - a sin e``."""
    normal = turned_normal(a, n0, drive_rad)
    tip = np.asarray(tip_rad, dtype=float)
    return np.cos(tip)[..., None] * normal - np.sin(tip)[..., None] * a


def target_rate(previous_rad: float | None, target_rad: float | None, dt_s: float) -> float:
    """[rad/s] The target's rate from two steps, the short way round; 0
    without both or a step."""
    if previous_rad is None or target_rad is None or dt_s <= 0.0:
        return 0.0
    return wrap(target_rad - previous_rad) / dt_s


def panel_sun_angle(panel, sun_n) -> float:
    """[rad] The angle between the cell normal of the ``panel`` (its state's
    payload; the normal is its frame's s3) and the Sun."""
    cosine = sun_in_body(panel.sigma_BN, sun_n)[2] / math.hypot(*sun_n)
    return math.acos(min(1.0, max(-1.0, cosine)))


def rate_damping(array) -> float:
    """``c1`` [N*m*s/rad] of the rate loop: the panel's inertia about the
    drive axis (a uniform thin plate about its long axis, ``m w^2 / 12``)
    over ``tau = 1 / (2 pi`` :data:`RATE_LOOP_HZ` ``)``."""
    inertia = array.mass_kg * array.width_m ** 2 / 12.0
    return inertia * 2.0 * math.pi * RATE_LOOP_HZ


def _log(number: int):
    """A method that gives one of a module's logs."""
    return lambda self: self._logs[number]


def _python_version() -> type:
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner

    class PythonDrive(sysModel.SysModel):
        """``SolarArrayDrive`` of ``cpp/step_modules``, for an install without
        it."""

        maxRateRadS = 0.0  # [rad/s]
        twoAxis = False
        elevationLimitRad = elevationInitRad = 0.0  # [rad]
        logInterval = 0.0  # [s]

        def __init__(self):
            super().__init__()
            self._stops: tuple[float, float] | None = None  # [rad]
            self.elevationRefOutMsg = messaging.HingedRigidBodyMsg()  # the tip's reference (body 2)
            self._elevation = self._elevationRate = 0.0  # [rad], [rad/s] the tip's reference
            self.scStateInMsg = messaging.SCStatesMsgReader()
            self.sunInMsg = messaging.SpicePlanetStateMsgReader()
            self.angleInMsg = messaging.HingedRigidBodyMsgReader()  # the drive's angle (body 1)
            self.panelStateInMsg = messaging.SCStatesMsgReader()  # the panel body's own state (body 2)
            self.refOutMsg = messaging.HingedRigidBodyMsg()
            self._lastT: float | None = None
            self._lastTarget: float | None = None
            self._thinner = LogThinner()
            self._logs: tuple[list, ...] = ([], [], [], [])

        def setAxes(self, axis, normal):
            self._axis, self._normal = np.array(axis), np.array(normal)

        def setStops(self, low, high):
            self._stops = (low, high)

        def setRules(self, gain, along_axis):
            """This module's constants, which the C++ version cannot read."""

        recordTimes, targets, commands, sunAngles = map(_log, range(4))

        def Reset(self, CurrentSimNanos):
            self._lastT = self._lastTarget = None
            self._elevation, self._elevationRate = self.elevationInitRad, 0.0
            self.refOutMsg.write(messaging.HingedRigidBodyMsgPayload(), CurrentSimNanos, self.moduleID)
            payload = messaging.HingedRigidBodyMsgPayload()
            payload.theta = self._elevation
            self.elevationRefOutMsg.write(payload, CurrentSimNanos, self.moduleID)

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC  # [s]
            state = self.scStateInMsg()
            sun_n = [sun - own for sun, own in zip(self.sunInMsg().PositionVector, state.r_BN_N)]  # [m]
            sun_b = sun_in_body(state.sigma_BN, sun_n)
            target = sun_angle_target(self._axis, self._normal, sun_b)
            dt = 0.0 if self._lastT is None else t - self._lastT
            angle = float(self.angleInMsg().theta)  # [rad]
            if self._stops is None:
                command = rate_command(angle, target, target_rate(self._lastTarget, target, dt), self.maxRateRadS,
                                       dt)
                goal = target
            else:
                goal, reachable = stopped_target(target, angle, *self._stops)
                command = stopped_rate_command(angle, goal, reachable, target_rate(self._lastTarget, target, dt),
                                               self.maxRateRadS, dt)
            self._lastT, self._lastTarget = t, target
            payload = messaging.HingedRigidBodyMsgPayload()
            payload.theta = angle  # k1 = 0: the angle is not held, only the rate
            payload.thetaDot = command
            self.refOutMsg.write(payload, CurrentSimNanos, self.moduleID)
            if self.twoAxis:
                self._tip(sun_b, angle if goal is None else goal, dt, CurrentSimNanos)
            self._thinner.intervalS = self.logInterval
            if self._thinner.due(t):
                angles = math.nan if target is None else target, command, panel_sun_angle(self.panelStateInMsg(), sun_n)
                for log, value in zip(self._logs, (t, *angles)):
                    log.append(value)

        def _tip(self, sun_b, drive_rad: float, dt: float, CurrentSimNanos) -> None:
            """The second axis (SAD-9): the tip's reference moves on at its
            last rate, then takes the new rate command toward ``e*``, with
            no feed-forward (module docstring)."""
            self._elevation += self._elevationRate * dt
            tip_target = elevation_target(self._axis, self._normal, sun_b, drive_rad, self.elevationLimitRad)
            # No feed-forward of the target's rate: it would pass the hub's own motion to the panel at every
            # frequency, near its bending mode too (decision SAD-9).
            self._elevationRate = stopped_rate_command(self._elevation, tip_target, False, 0.0, self.maxRateRadS, dt)
            payload = messaging.HingedRigidBodyMsgPayload()
            payload.theta = self._elevation
            payload.thetaDot = self._elevationRate
            self.elevationRefOutMsg.write(payload, CurrentSimNanos, self.moduleID)

    return PythonDrive


def _make_module(python: type) -> type:
    from . import step_modules

    module: Any = step_modules.base("SolarArrayDrive", python)

    class SolarArrayDriveModule(module):
        """One Sun-tracking array's drive electronics: every step, the rate
        command (module docstring) to the effector's
        ``spinningBodyRefInMsgs[0]``; logs the target and the panel's Sun
        angle (between its cell normal, with the flexing, and the Sun) at
        the record interval."""

        axisB = normalB = np.zeros(3)
        endStops: tuple[float, float] | None = None  # [rad] (SAD-8)

        def __init__(self, name: str, array, record_interval_s: float):
            super().__init__()
            self.ModelTag = name
            self.axisB, self.normalB = drive_axes(array)
            self.setAxes([float(v) for v in self.axisB], [float(v) for v in self.normalB])
            self.maxRateRadS = math.radians(array.drive_max_rate_deg_s)  # [rad/s]
            if array.has_end_stops:
                self.endStops = math.radians(array.drive_min_angle_deg), math.radians(array.drive_max_angle_deg)
                self.setStops(*self.endStops)
            self.twoAxis = array.drive == "sun_tracking_two_axis"  # (SAD-9)
            self.elevationLimitRad = math.radians(array.drive_elevation_limit_deg)  # [rad]
            self.elevationInitRad = math.radians(array.drive_initial_elevation_deg)  # [rad]
            self.setRules(ANGLE_GAIN_PER_S, ALONG_AXIS_RAD)
            self.logInterval = float(record_interval_s or 0.0)  # [s]

        tLog = property(lambda self: self.recordTimes())  # [s]
        targetLog = property(lambda self: self.targets())  # [rad] theta*; NaN while the drive stops
        commandLog = property(lambda self: self.commands())  # [rad/s]
        sunAngleLog = property(lambda self: self.sunAngles())  # [rad] between the panel's cell normal and the Sun

        @property
        def logThinner(self) -> step_modules.LogInterval:
            """See sim_settings.record_interval_s."""
            return step_modules.LogInterval(self)

    return SolarArrayDriveModule


_CLASSES = None


def _classes():
    """The Python version of the drive's module and the one to use (built
    on first use: Basilisk)."""
    global _CLASSES
    if _CLASSES is None:
        python = _python_version()
        _CLASSES = python, _make_module(python)
    return _CLASSES


def SolarArrayDrive(name: str, array, record_interval_s: float = 0.0):  # noqa: N802 -- a Basilisk module
    """A ``SolarArrayDriveModule``: one array's drive electronics."""
    return _classes()[1](name, array, record_interval_s)
