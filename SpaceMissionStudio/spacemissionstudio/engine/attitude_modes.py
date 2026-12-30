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
Spin-stabilised and momentum-bias attitude control (``fsw_mode``
``"spinStabilised"`` and ``"momentumBias"``, schema 19; 42 review I42-09,
decisions ATM-1 to ATM-8). The control laws are textbook ones (Wertz,
*Spacecraft Attitude Determination and Control*, chapters 17 and 19;
Sidi, *Spacecraft Dynamics and Control*, chapter 7). No 42 code is used.

**Spin-stabilised.** The spacecraft spins about ``spin_axis_b`` (it should
be the axis of largest inertia). The controller commands a body torque
that is the sum of three parts::

    spin rate:   -(I_a / tau_spin) (omega . a - omega_spin) a
    nutation:    -(I_t / tau_nut) omega_perp
    precession:  (|h| / tau_prec) (d - (d . h_hat) h_hat)

``a`` is the spin axis, ``I_a`` the inertia about it, ``I_t`` the mean
transverse inertia, ``omega_perp`` the body rate across the spin axis,
``h`` the body's angular momentum and ``d`` the target direction in the
body frame: a fixed inertial direction or the Sun. The precession term
turns ``h`` toward ``d`` at the rate ``sin(angle) / tau_prec``. The torque
goes to thrusters (through ``thrForceMapping``) or, without actuators, is
applied ideally. ``max_torque_nm`` limits its size.

**Momentum bias.** One reaction wheel holds a bias momentum along its axis
``g``, which is kept along the negative orbit normal; ``nadir_axis_b``
points at the central body. The wheel alone controls pitch (the rotation
about ``g``) with a PD law::

    u_wheel = sign(Omega) (K theta_pitch + D omega_pitch),
    K = I_g w^2, D = 2 zeta I_g w, w = 1 / pitch_time_constant_s, zeta = 0.707

The bias momentum makes roll and yaw stiff (gyroscopic stiffness). With
magnetic torque rods, they also damp roll and yaw and hold the wheel at
its bias speed: the wanted torque::

    tau = -(|h_b| / tau_ry) (theta x g) - (2 I_t / tau_nut) omega_perp_rel
          - (J_w (Omega - Omega_bias) / tau_dump) g

(a tilt ``theta`` moves the momentum by ``theta x g``: the first term turns
it back, at the rate ``|theta| / tau_ry``)

is turned into a dipole ``m = B x tau / |B|^2`` and spread over the rods
(least squares, each within its largest dipole). ``B`` is the field model's
field at the spacecraft (the truth: no magnetometer error). Without rods,
roll and yaw are left to the bias momentum alone.

Both controllers write an ``AttGuidMsg`` (the pointing error: spin axis to
target, or the body frame to the orbit frame) and a ``CmdTorqueBodyMsg``
(the body torque they ask for), so the run's control torque and the
actuators are wired as for ``mrpFeedback``.

Everything above :func:`_make_modules` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math

import numpy as np

SMS_ATTITUDE_MODES = ("spinStabilised", "momentumBias")
ZETA = 1.0 / math.sqrt(2.0)  # [-] damping ratio of the momentum-bias pitch loop

SPIN_DEFAULTS = {
    "spin_axis_b": [0.0, 0.0, 1.0],
    "spin_rate_rpm": 5.0,
    "point_spin_axis_at_sun": False,
    "spin_axis_target_n": [0.0, 0.0, 1.0],
    "precession_time_constant_s": 600.0,
    "nutation_time_constant_s": 60.0,
    "spin_rate_time_constant_s": 300.0,
    "max_torque_nm": 0.0,
}
BIAS_DEFAULTS = {
    "nadir_axis_b": [0.0, 0.0, 1.0],
    "pitch_time_constant_s": 60.0,
    "roll_yaw_time_constant_s": 600.0,
    "nutation_time_constant_s": 120.0,
    "wheel_speed_time_constant_s": 3000.0,
}


def unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=float)
    n = float(np.linalg.norm(v))
    return v / n if n > 0.0 else v


def cross(a, b) -> np.ndarray:
    """The cross product of two 3-vectors (``np.cross`` is slow on short vectors)."""
    return np.array([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])


def settings(defaults: dict, params: dict) -> dict:
    """``defaults`` with the keys ``params`` sets."""
    out = dict(defaults)
    out.update({k: v for k, v in params.items() if k in defaults})
    return out


def angle_between(a, b) -> float:
    """[rad] between two vectors."""
    a, b = unit(a), unit(b)
    return math.atan2(float(np.linalg.norm(cross(a, b))), float(a @ b))


def mrp_from_to(a, b) -> np.ndarray:
    """The MRP of the smallest rotation that takes direction ``a`` to ``b``
    (``tan(angle / 4)`` along ``a x b``)."""
    a, b = unit(a), unit(b)
    axis = cross(a, b)
    s = float(np.linalg.norm(axis))
    angle = math.atan2(s, float(a @ b))
    if s < 1e-12:
        if angle < 1e-9:
            return np.zeros(3)
        axis = cross(a, [1.0, 0.0, 0.0])
        if float(np.linalg.norm(axis)) < 1e-6:
            axis = cross(a, [0.0, 1.0, 0.0])
    return unit(axis) * math.tan(angle / 4.0)


def spin_torque(omega_b, inertia, axis_b, spin_rate_rad_s: float, target_b, s: dict) -> np.ndarray:
    """[N*m] The spin-stabilised controller's body torque (module docstring)."""
    omega = np.asarray(omega_b, dtype=float)
    inertia = np.asarray(inertia, dtype=float)
    a = unit(axis_b)
    i_a = float(a @ inertia @ a)
    i_t = max((float(np.trace(inertia)) - i_a) / 2.0, 1e-12)
    w_s = float(omega @ a)
    torque = -(i_a / s["spin_rate_time_constant_s"]) * (w_s - spin_rate_rad_s) * a
    torque -= (i_t / s["nutation_time_constant_s"]) * (omega - w_s * a)
    h = inertia @ omega
    h_norm = float(np.linalg.norm(h))
    if h_norm > 1e-12 and target_b is not None:
        h_hat = h / h_norm
        d = unit(target_b)
        push = d - float(d @ h_hat) * h_hat
        if float(np.linalg.norm(push)) < 1e-9 and float(d @ h_hat) < 0.0:  # exactly opposite: any side
            push = unit(cross(h_hat, [1.0, 0.0, 0.0]) if abs(h_hat[0]) < 0.9 else cross(h_hat, [0.0, 1.0, 0.0]))
        torque += (h_norm / s["precession_time_constant_s"]) * push
    limit = float(s.get("max_torque_nm") or 0.0)
    size = float(np.linalg.norm(torque))
    if limit > 0.0 and size > limit:
        torque *= limit / size
    return torque


def nutation_angle(omega_b, inertia, axis_b) -> float:
    """[rad] between the spin axis and the angular momentum."""
    h = np.asarray(inertia, dtype=float) @ np.asarray(omega_b, dtype=float)
    if float(np.linalg.norm(h)) < 1e-12:
        return 0.0
    return angle_between(axis_b, h)


def orbit_frame_dcm(r_n, v_n) -> np.ndarray:
    """Rows: the orbit frame's axes in N: nadir (-r), along the orbit,
    negative orbit normal."""
    r_hat = unit(r_n)
    h_hat = unit(cross(r_n, v_n))
    nadir = -r_hat
    neg_normal = -h_hat
    return np.vstack([nadir, cross(neg_normal, nadir), neg_normal])


def body_frame_dcm(pitch_b, nadir_b) -> np.ndarray:
    """Rows: the same axes as :func:`orbit_frame_dcm` as the body should
    hold them: nadir axis, its cross with pitch, pitch axis."""
    g = unit(pitch_b)
    n = unit(np.asarray(nadir_b, dtype=float) - float(np.asarray(nadir_b, dtype=float) @ g) * g)
    return np.vstack([n, cross(g, n), g])


def bias_errors(dcm_bn, omega_b, r_n, v_n, pitch_b, nadir_b):
    """The body's attitude error from the momentum-bias reference.

    Returns ``(c_br, theta_b, omega_br_b, omega_rn_b)``: the error DCM, the
    error rotation vector [rad] and rates [rad/s] in the body frame."""
    o_n = orbit_frame_dcm(r_n, v_n)  # rows: reference axes in N
    t_b = body_frame_dcm(pitch_b, nadir_b)  # rows: the same axes in B
    c_rn = t_b.T @ o_n  # the reference frame R's DCM [RN], expressed with the body's axes
    c_br = np.asarray(dcm_bn, dtype=float) @ c_rn.T
    theta = rotation_vector(c_br)
    n_orbit = float(np.linalg.norm(cross(r_n, v_n))) / float(np.asarray(r_n, dtype=float) @ np.asarray(r_n, dtype=float))
    omega_rn_n = n_orbit * unit(cross(r_n, v_n))
    omega_rn_b = np.asarray(dcm_bn, dtype=float) @ omega_rn_n
    omega_br = np.asarray(omega_b, dtype=float) - omega_rn_b
    return c_br, theta, omega_br, omega_rn_b


def rotation_vector(c) -> np.ndarray:
    """[rad] The rotation vector of DCM ``c`` (the frame rotation it
    describes, as an MRP times 4 for small angles)."""
    c = np.asarray(c, dtype=float)
    cos_a = max(-1.0, min(1.0, (float(np.trace(c)) - 1.0) / 2.0))
    angle = math.acos(cos_a)
    v = np.array([c[1, 2] - c[2, 1], c[2, 0] - c[0, 2], c[0, 1] - c[1, 0]])
    s = float(np.linalg.norm(v))
    if s < 1e-12:
        return np.zeros(3)
    return v / s * angle


def pitch_wheel_torque(theta_b, omega_br_b, inertia, pitch_b, wheel_sign: float, s: dict) -> float:
    """[N*m] The wheel motor torque of the pitch loop (module docstring)."""
    g = unit(pitch_b)
    i_g = float(g @ np.asarray(inertia, dtype=float) @ g)
    w = 1.0 / s["pitch_time_constant_s"]
    k, d = i_g * w * w, 2.0 * ZETA * i_g * w
    return wheel_sign * (k * float(np.asarray(theta_b) @ g) + d * float(np.asarray(omega_br_b) @ g))


def roll_yaw_torque(theta_b, omega_br_b, inertia, pitch_b, bias_momentum: float, wheel_excess: float,
                    s: dict) -> np.ndarray:
    """[N*m] The torque the magnetic torque rods aim for (module docstring):
    roll and yaw stiffness and damping, and the wheel's speed hold.
    ``bias_momentum`` [N*m*s] is ``|J_w Omega_bias|``, ``wheel_excess``
    [N*m*s] the wheel momentum above the bias (along ``g``, signed)."""
    g = unit(pitch_b)
    inertia = np.asarray(inertia, dtype=float)
    i_t = max((float(np.trace(inertia)) - float(g @ inertia @ g)) / 2.0, 1e-12)
    omega_p = np.asarray(omega_br_b, dtype=float) - float(np.asarray(omega_br_b) @ g) * g
    # The momentum points along g; a tilt theta moves it by theta x g, so it is pushed back along -(theta x g).
    torque = -(abs(bias_momentum) / s["roll_yaw_time_constant_s"]) * cross(np.asarray(theta_b, dtype=float), g)
    torque -= (2.0 * i_t / s["nutation_time_constant_s"]) * omega_p
    torque -= (wheel_excess / s["wheel_speed_time_constant_s"]) * g
    return torque


def rod_dipoles(torque_b, field_b, rod_axes_b, max_dipoles) -> np.ndarray:
    """[A*m^2] The rod dipoles for the wanted torque: ``m = B x tau / |B|^2``,
    spread over the rods by least squares and scaled down together so that
    none passes its largest dipole."""
    b = np.asarray(field_b, dtype=float)
    b2 = float(b @ b)
    if b2 <= 0.0 or not len(rod_axes_b):
        return np.zeros(len(rod_axes_b))
    m = cross(b, np.asarray(torque_b, dtype=float)) / b2
    g = np.asarray(rod_axes_b, dtype=float).T  # 3 x N
    dipoles = np.linalg.lstsq(g, m, rcond=None)[0]
    limits = np.asarray(max_dipoles, dtype=float)
    ratio = float(np.max(np.abs(dipoles) / limits)) if len(limits) else 0.0
    if ratio > 1.0:
        dipoles /= ratio
    return dipoles


def guidance(sigma_br, omega_br_b, omega_rn_b, now, module_id, msg):
    """Write an attitude guidance message."""
    from Basilisk.architecture import messaging

    payload = messaging.AttGuidMsgPayload()
    payload.sigma_BR = list(sigma_br)
    payload.omega_BR_B = list(omega_br_b)
    payload.omega_RN_B = list(omega_rn_b)
    payload.domega_RN_B = [0.0, 0.0, 0.0]
    msg.write(payload, now, module_id)


def torque_out(torque, now, module_id, msg):
    """Write a body torque command."""
    from Basilisk.architecture import messaging

    payload = messaging.CmdTorqueBodyMsgPayload()
    payload.torqueRequestBody = list(torque)
    msg.write(payload, now, module_id)


def _make_spin_controller():
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import RigidBodyKinematics as rbk
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner

    class SpinController(sysModel.SysModel):
        """The spin-stabilised controller (module docstring)."""

        def __init__(self, name: str, inertia, params: dict, record_interval_s: float):
            super().__init__()
            self.ModelTag = name
            self.navAttInMsg = messaging.NavAttMsgReader()
            self.attGuidOutMsg = messaging.AttGuidMsg()
            self.cmdTorqueOutMsg = messaging.CmdTorqueBodyMsg()
            self.inertia = np.asarray(inertia, dtype=float).reshape(3, 3)
            self.settings = settings(SPIN_DEFAULTS, params)
            self.axis = unit(self.settings["spin_axis_b"])
            self.spinRateRadS = float(self.settings["spin_rate_rpm"]) * 2.0 * math.pi / 60.0
            self.useSun = bool(self.settings["point_spin_axis_at_sun"])
            self.targetN = unit(self.settings["spin_axis_target_n"])
            self.logThinner = LogThinner(record_interval_s)
            self.tLog: list = []
            self.rateLog: list = []  # [rad/s]
            self.axisErrorLog: list = []  # [rad]
            self.nutationLog: list = []  # [rad]

        def Reset(self, CurrentSimNanos):
            self.logThinner = LogThinner(self.logThinner.intervalS)
            for log in (self.tLog, self.rateLog, self.axisErrorLog, self.nutationLog):
                log.clear()
            guidance([0.0] * 3, [0.0] * 3, [0.0] * 3, CurrentSimNanos, self.moduleID, self.attGuidOutMsg)
            torque_out([0.0] * 3, CurrentSimNanos, self.moduleID, self.cmdTorqueOutMsg)

        def target_b(self, nav):
            if self.useSun:
                sun = np.asarray(nav.vehSunPntBdy, dtype=float)
                return sun if float(np.linalg.norm(sun)) > 0.0 else None
            return rbk.MRP2C(np.asarray(nav.sigma_BN, dtype=float)) @ self.targetN

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC  # [s]
            nav = self.navAttInMsg()
            omega = np.asarray(nav.omega_BN_B, dtype=float)
            target = self.target_b(nav)
            torque = spin_torque(omega, self.inertia, self.axis, self.spinRateRadS, target, self.settings)
            w_s = float(omega @ self.axis)
            sigma = mrp_from_to(target, self.axis) if target is not None else np.zeros(3)
            guidance(sigma, omega - w_s * self.axis + (w_s - self.spinRateRadS) * self.axis, [0.0] * 3,
                     CurrentSimNanos, self.moduleID, self.attGuidOutMsg)
            torque_out(torque, CurrentSimNanos, self.moduleID, self.cmdTorqueOutMsg)
            if self.logThinner.due(t):
                self.tLog.append(t)
                self.rateLog.append(w_s)
                self.axisErrorLog.append(angle_between(self.axis, target) if target is not None else math.nan)
                self.nutationLog.append(nutation_angle(omega, self.inertia, self.axis))
    return SpinController


def _make_bias_controller():
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import RigidBodyKinematics as rbk
    from Basilisk.utilities import macros

    from .orbit_maintenance import LogThinner

    class MomentumBiasController(sysModel.SysModel):
        """The momentum-bias controller (module docstring): writes the
        wheel's motor torque (``rwMotorTorqueOutMsg``, an
        ``ArrayMotorTorqueMsg`` like ``rwMotorTorque``'s) and, with rods,
        their dipoles (``mtbCmdOutMsg``)."""

        damping = ZETA  # [-]

        def __init__(self, name: str, inertia, params: dict, wheel_axis_b, wheel_inertia: float,
                     bias_speed_rad_s: float, rod_axes_b, max_dipoles, record_interval_s: float):
            super().__init__()
            self.ModelTag = name
            self.navAttInMsg = messaging.NavAttMsgReader()
            self.navTransInMsg = messaging.NavTransMsgReader()
            self.rwSpeedsInMsg = messaging.RWSpeedMsgReader()
            self.magInMsg = messaging.MagneticFieldMsgReader()
            self.attGuidOutMsg = messaging.AttGuidMsg()
            self.cmdTorqueOutMsg = messaging.CmdTorqueBodyMsg()
            self.rwMotorTorqueOutMsg = messaging.ArrayMotorTorqueMsg()
            self.mtbCmdOutMsg = messaging.MTBCmdMsg()
            self.inertia = np.asarray(inertia, dtype=float).reshape(3, 3)
            self.settings = settings(BIAS_DEFAULTS, params)
            self.wheelAxis = unit(wheel_axis_b)
            self.wheelSign = 1.0 if bias_speed_rad_s >= 0.0 else -1.0
            self.pitchAxis = self.wheelSign * self.wheelAxis  # the wheel's momentum direction (ATM-4)
            self.nadirAxis = unit(self.settings["nadir_axis_b"])
            self.wheelInertia = float(wheel_inertia)  # [kg*m^2]
            self.biasSpeed = float(bias_speed_rad_s)  # [rad/s]
            self.rodAxes = [unit(a) for a in rod_axes_b]
            self.maxDipoles = [float(m) for m in max_dipoles]
            self.logThinner = LogThinner(record_interval_s)
            self.tLog: list = []
            self.pitchLog: list = []  # [rad]
            self.rollYawLog: list = []  # [rad]

        def Reset(self, CurrentSimNanos):
            self.logThinner = LogThinner(self.logThinner.intervalS)
            for log in (self.tLog, self.pitchLog, self.rollYawLog):
                log.clear()
            guidance([0.0] * 3, [0.0] * 3, [0.0] * 3, CurrentSimNanos, self.moduleID, self.attGuidOutMsg)
            torque_out([0.0] * 3, CurrentSimNanos, self.moduleID, self.cmdTorqueOutMsg)
            self.rwMotorTorqueOutMsg.write(messaging.ArrayMotorTorqueMsgPayload(), CurrentSimNanos, self.moduleID)
            self.mtbCmdOutMsg.write(messaging.MTBCmdMsgPayload(), CurrentSimNanos, self.moduleID)

        def UpdateState(self, CurrentSimNanos):
            t = CurrentSimNanos * macros.NANO2SEC  # [s]
            att = self.navAttInMsg()
            trans = self.navTransInMsg()
            dcm_bn = rbk.MRP2C(np.asarray(att.sigma_BN, dtype=float))
            omega = np.asarray(att.omega_BN_B, dtype=float)
            c_br, theta, omega_br, omega_rn = bias_errors(dcm_bn, omega, trans.r_BN_N, trans.v_BN_N,
                                                          self.pitchAxis, self.nadirAxis)
            u = pitch_wheel_torque(theta, omega_br, self.inertia, self.pitchAxis, self.wheelSign, self.settings)
            wheel = messaging.ArrayMotorTorqueMsgPayload()
            wheel.motorTorque = [u]
            self.rwMotorTorqueOutMsg.write(wheel, CurrentSimNanos, self.moduleID)
            body_torque = -u * self.wheelAxis
            if self.rodAxes and self.magInMsg.isLinked():
                speed = float(self.rwSpeedsInMsg().wheelSpeeds[0]) if self.rwSpeedsInMsg.isLinked() else self.biasSpeed
                excess = self.wheelInertia * (speed - self.biasSpeed) * self.wheelSign  # along the pitch axis
                wanted = roll_yaw_torque(theta, omega_br, self.inertia, self.pitchAxis,
                                         self.wheelInertia * self.biasSpeed, excess, self.settings)
                field_b = dcm_bn @ np.asarray(self.magInMsg().magField_N, dtype=float)
                dipoles = rod_dipoles(wanted, field_b, self.rodAxes, self.maxDipoles)
                cmd = messaging.MTBCmdMsgPayload()
                cmd.mtbDipoleCmds = list(dipoles)
                self.mtbCmdOutMsg.write(cmd, CurrentSimNanos, self.moduleID)
                m_b = np.asarray(self.rodAxes).T @ dipoles if len(dipoles) else np.zeros(3)
                body_torque = body_torque + cross(m_b, field_b)
            guidance(rbk.C2MRP(c_br), omega_br, omega_rn, CurrentSimNanos, self.moduleID, self.attGuidOutMsg)
            torque_out(body_torque, CurrentSimNanos, self.moduleID, self.cmdTorqueOutMsg)
            if self.logThinner.due(t):
                g = self.pitchAxis
                self.tLog.append(t)
                self.pitchLog.append(float(theta @ g))
                self.rollYawLog.append(float(np.linalg.norm(theta - float(theta @ g) * g)))
    return MomentumBiasController


def _make_modules():
    return _make_spin_controller(), _make_bias_controller()


_MODULES = None


def _modules():
    global _MODULES
    if _MODULES is None:
        from . import native_modules

        _MODULES = tuple(map(native_modules.of, _make_modules()))
    return _MODULES


def SpinController(name: str, inertia, params: dict, record_interval_s: float = 0.0):  # noqa: N802
    """A spin-stabilised controller (built on first use: Basilisk)."""
    return _modules()[0](name, inertia, params, record_interval_s)


def MomentumBiasController(name: str, inertia, params: dict, wheel_axis_b, wheel_inertia: float,  # noqa: N802
                           bias_speed_rad_s: float, rod_axes_b=(), max_dipoles=(), record_interval_s: float = 0.0):
    """A momentum-bias controller (built on first use: Basilisk)."""
    return _modules()[1](name, inertia, params, wheel_axis_b, wheel_inertia, bias_speed_rad_s, rod_axes_b,
                         max_dipoles, record_interval_s)


def series(name: str, fsw_mode: str, module) -> list:
    """The controller's own series: for ``spinStabilised``
    ``<name>.spin.rate`` [rpm], ``.axis_error`` and ``.nutation`` [deg];
    for ``momentumBias`` ``<name>.momentum_bias.pitch_error`` and
    ``.roll_yaw_error`` [deg]."""
    from .results import TimeSeries

    t = np.asarray(module.tLog, dtype=float)

    def column(values, scale=1.0):
        return (np.asarray(values, dtype=float) * scale).reshape(-1, 1)

    if fsw_mode == "spinStabilised":
        return [TimeSeries(f"{name}.spin.rate", t, ("rate",), column(module.rateLog, 60.0 / (2.0 * math.pi)),
                           units="rpm"),
                TimeSeries(f"{name}.spin.axis_error", t, ("error",), column(module.axisErrorLog, 180.0 / math.pi),
                           units="deg"),
                TimeSeries(f"{name}.spin.nutation", t, ("nutation",), column(module.nutationLog, 180.0 / math.pi),
                           units="deg")]
    return [TimeSeries(f"{name}.momentum_bias.pitch_error", t, ("pitch",), column(module.pitchLog, 180.0 / math.pi),
                       units="deg"),
            TimeSeries(f"{name}.momentum_bias.roll_yaw_error", t, ("roll_yaw",),
                       column(module.rollYawLog, 180.0 / math.pi), units="deg")]


def series_names(name: str, fsw_mode: str) -> list[str]:
    """The names :func:`series` gives (``engine.series_names``)."""
    if fsw_mode == "spinStabilised":
        return [f"{name}.spin.rate", f"{name}.spin.axis_error", f"{name}.spin.nutation"]
    if fsw_mode == "momentumBias":
        return [f"{name}.momentum_bias.pitch_error", f"{name}.momentum_bias.roll_yaw_error"]
    return []
