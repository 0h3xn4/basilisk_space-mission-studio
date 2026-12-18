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

Everything above :func:`_make_module` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math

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
    s = _unit(sun_b)
    along = float(s @ a)
    if abs(along) >= math.cos(ALONG_AXIS_RAD):
        return None
    projected = s - along * a
    return math.atan2(float(a @ np.cross(n0, projected)), float(n0 @ projected))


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


def target_rate(previous_rad: float | None, target_rad: float | None, dt_s: float) -> float:
    """[rad/s] The target's rate from two steps, the short way round; 0
    without both or a step."""
    if previous_rad is None or target_rad is None or dt_s <= 0.0:
        return 0.0
    return wrap(target_rad - previous_rad) / dt_s


def rate_damping(array) -> float:
    """``c1`` [N*m*s/rad] of the rate loop: the panel's inertia about the
    drive axis (a uniform thin plate about its long axis, ``m w^2 / 12``)
    over ``tau = 1 / (2 pi`` :data:`RATE_LOOP_HZ` ``)``."""
    inertia = array.mass_kg * array.width_m ** 2 / 12.0
    return inertia * 2.0 * math.pi * RATE_LOOP_HZ


def _make_module():
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import RigidBodyKinematics as rbk
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner

    class SolarArrayDriveModule(sysModel.SysModel):
        """One Sun-tracking array's drive electronics: every step, the rate
        command (module docstring) to the effector's
        ``spinningBodyRefInMsgs[0]``; logs the target and the panel's Sun
        angle (between its cell normal, with the flexing, and the Sun) at
        the record interval."""

        def __init__(self, name: str, array, record_interval_s: float):
            super().__init__()
            self.ModelTag = name
            self.axisB, self.normalB = drive_axes(array)
            self.maxRateRadS = math.radians(array.drive_max_rate_deg_s)  # [rad/s]
            self.scStateInMsg = messaging.SCStatesMsgReader()
            self.sunInMsg = messaging.SpicePlanetStateMsgReader()
            self.angleInMsg = messaging.HingedRigidBodyMsgReader()  # the drive's angle (body 1)
            self.panelStateInMsg = messaging.SCStatesMsgReader()  # the panel body's own state (body 2)
            self.refOutMsg = messaging.HingedRigidBodyMsg()
            self.lastT: float | None = None
            self.lastTarget: float | None = None
            self.logThinner = LogThinner(record_interval_s)
            self.tLog: list = []
            self.targetLog: list = []  # [rad] theta*; NaN while the drive stops
            self.commandLog: list = []  # [rad/s]
            self.sunAngleLog: list = []  # [rad] between the panel's cell normal and the Sun

        def Reset(self, CurrentSimNanos):
            self.lastT = self.lastTarget = None
            self.refOutMsg.write(messaging.HingedRigidBodyMsgPayload(), CurrentSimNanos, self.moduleID)

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC  # [s]
            state = self.scStateInMsg()
            sun_n = np.asarray(self.sunInMsg().PositionVector, dtype=float) - np.asarray(state.r_BN_N, dtype=float)
            sun_b = rbk.MRP2C(np.asarray(state.sigma_BN, dtype=float)) @ sun_n
            target = sun_angle_target(self.axisB, self.normalB, sun_b)
            dt = 0.0 if self.lastT is None else t - self.lastT
            angle = float(self.angleInMsg().theta)  # [rad]
            command = rate_command(angle, target, target_rate(self.lastTarget, target, dt), self.maxRateRadS, dt)
            self.lastT, self.lastTarget = t, target
            payload = messaging.HingedRigidBodyMsgPayload()
            payload.theta = angle  # k1 = 0: the angle is not held, only the rate
            payload.thetaDot = command
            self.refOutMsg.write(payload, CurrentSimNanos, self.moduleID)
            if self.logThinner.due(t):
                panel = self.panelStateInMsg()
                cells_n = rbk.MRP2C(np.asarray(panel.sigma_BN, dtype=float))[2]  # the panel frame's s3 in N
                cosine = float(cells_n @ sun_n) / float(np.linalg.norm(sun_n))
                self.tLog.append(t)
                self.targetLog.append(math.nan if target is None else target)
                self.commandLog.append(command)
                self.sunAngleLog.append(math.acos(min(1.0, max(-1.0, cosine))))

    return SolarArrayDriveModule


_MODULE = None


def SolarArrayDrive(name: str, array, record_interval_s: float = 0.0):  # noqa: N802 -- a Basilisk module
    """A :class:`SolarArrayDriveModule` (built on first use: Basilisk)."""
    global _MODULE
    if _MODULE is None:
        _MODULE = _make_module()
    return _MODULE(name, array, record_interval_s)
