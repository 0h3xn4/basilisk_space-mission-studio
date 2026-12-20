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
Control moment gyros (actuator kind ``"control_moment_gyro"``, schema 18;
42 review I42-11, decisions ATM-5 to ATM-8).

Each CMG is a wheel spinning at a fixed nominal speed in a gimbal. Turning
the gimbal turns the wheel's momentum and so puts a torque on the body,
much larger than a reaction wheel of the same size can give. SMS builds
Basilisk's own chain, unchanged:

* ``vscmgStateEffector``: the gimbals' and wheels' dynamics, coupled to
  the body (balanced wheels).
* ``mrpFeedback``: the body torque the guidance asks for (the same
  controller and gains as for reaction wheels).
* ``vscmgVelocitySteering``: the gimbal rates and wheel accelerations that
  give that torque (Schaub and Junkins, *Analytical Mechanics of Space
  Systems*, section 8.8.2). Near a CMG singularity it lets the wheels'
  speeds change instead (weights ``W0_s`` = 200, ``W_g`` = 1, ``mu`` =
  1e-9, as in the module's documentation).
* ``vscmgGimbalRateServo``: the gimbal and wheel motor torques that follow
  those rates (gain ``K_gammaDot`` = 1 /s).

**Step size.** The gimbals and the body exchange momentum fast: the
coupled mode's angular frequency is about ``h / sqrt(J_g I_min)``
(:func:`coupling_frequency`). Above about 1.4 to 2 radians per step the
run goes unstable, and near 1 radian per step the gimbals already drift
away from where a short step keeps them. A run refuses a dynamics step
larger than ``STEP_RADIANS / coupling_frequency`` (half a radian per
step; decision ATM-7).

The results add each CMG's gimbal angle and rate and wheel speed, and the
singularity measure ``delta = det(D1 D1^T / h_bar^2)`` that the steering
law watches (:func:`singularity_measure`): it is near 0 close to a
singular gimbal set.

Everything above :func:`build` is Basilisk-free (tests, the GUI).
"""

from __future__ import annotations

import math

import numpy as np

KIND = "control_moment_gyro"
W0_S = 200.0  # [-] steering weight on the wheels' speed mode, far from a singularity
W_G = 1.0  # [-] steering weight on the gimbal mode
MU = 1e-9  # [-] how fast the wheels' weight rises near a singularity
K_GAMMA_DOT = 1.0  # [1/s] gimbal rate servo gain
RPM = 2.0 * math.pi / 60.0  # [rad/s] per rpm
STEP_RADIANS = 0.5  # [rad] the largest phase of the gimbal-body mode per dynamics step (ATM-7)


def axes(params: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``(gs, gt, gg)``: the wheel's spin axis at gimbal angle 0, the
    transverse axis (``gg x gs``) and the gimbal axis, as body-frame unit
    vectors."""
    gg = np.asarray(params["gimbal_axis_b"], dtype=float)
    gg = gg / np.linalg.norm(gg)
    gs = np.asarray(params["spin_axis_b"], dtype=float)
    gs = gs - float(gs @ gg) * gg
    gs = gs / np.linalg.norm(gs)
    gt = np.array([gg[1] * gs[2] - gg[2] * gs[1], gg[2] * gs[0] - gg[0] * gs[2], gg[0] * gs[1] - gg[1] * gs[0]])
    return gs, gt, gg


def momentum(params: dict) -> float:
    """[N*m*s] The wheel's nominal momentum."""
    return float(params["wheel_inertia_kg_m2"]) * float(params["wheel_speed_rpm"]) * RPM


def coupling_frequency(cmgs: list, inertia_kg_m2) -> float:
    """[rad/s] The largest gimbal-body coupling frequency
    ``h / sqrt(J_g I_min)``; ``J_g`` is the gimbal's inertia about its axis
    plus half the wheel's spin inertia (the wheel's transverse inertia)."""
    inertia = np.asarray(inertia_kg_m2, dtype=float).reshape(3, 3)
    i_min = float(np.min(np.linalg.eigvalsh((inertia + inertia.T) / 2.0)))
    if i_min <= 0.0:
        return 0.0
    out = 0.0
    for params in cmgs:
        j_g = float(params["gimbal_inertia_kg_m2"]) + 0.5 * float(params["wheel_inertia_kg_m2"])
        if j_g > 0.0:
            out = max(out, abs(momentum(params)) / math.sqrt(j_g * i_min))
    return out


def largest_step(cmgs: list, inertia_kg_m2) -> float:
    """[s] The largest dynamics step that a run with these CMGs accepts
    (decision ATM-7); ``inf`` without coupling."""
    w = coupling_frequency(cmgs, inertia_kg_m2)
    return STEP_RADIANS / w if w > 0.0 else math.inf


def singularity_measure(cmgs: list, gimbal_angles) -> float:
    """[-] ``det(D1 D1^T) / h_bar^6``: the columns of ``D1`` are each CMG's
    momentum times its transverse axis at the gimbal angle (the torque
    directions the gimbals can give), ``h_bar`` the mean wheel momentum.
    1/h_bar^2 per element makes the measure dimensionless, as in
    ``vscmgVelocitySteering``."""
    columns = []
    h_values = []
    for params, gamma in zip(cmgs, gimbal_angles):
        gs, gt, _ = axes(params)
        h = momentum(params)
        h_values.append(h)
        gt_now = -math.sin(gamma) * gs + math.cos(gamma) * gt
        columns.append(h * gt_now)
    h_bar = float(np.mean(np.abs(h_values))) if h_values else 0.0
    if h_bar <= 0.0:
        return 0.0
    d1 = np.asarray(columns, dtype=float).T
    return float(np.linalg.det(d1 @ d1.T)) / h_bar ** 6


def build(scSim, task_name: str, tag: str, sc_object, actuators: list, mrp, nav, guid_msg):
    """The CMG chain after the controller ``mrp`` (module docstring).
    Returns ``(effector, steering, servo, config_msg)``; the config message
    must outlive the build (the caller keeps it), and the effector's
    ``speedOutMsg`` gives the gimbal angles, rates and wheel speeds."""
    from Basilisk.architecture import messaging
    from Basilisk.fswAlgorithms import vscmgGimbalRateServo, vscmgVelocitySteering
    from Basilisk.simulation import vscmgStateEffector

    effector = vscmgStateEffector.VSCMGStateEffector()
    effector.ModelTag = f"{tag}_cmgs"
    fsw_devices = []
    for actuator in actuators:
        params = actuator.params
        gs, gt, gg = axes(params)
        iw = float(params["wheel_inertia_kg_m2"])
        ig = float(params["gimbal_inertia_kg_m2"])
        mass = float(params.get("mass_kg", 0.0))
        device = messaging.VSCMGConfigMsgPayload()
        device.rGB_B = [[float(v)] for v in params.get("position_b", [0.0, 0.0, 0.0])]
        device.gsHat0_B = [[float(v)] for v in gs]
        device.gtHat0_B = [[float(v)] for v in gt]
        device.ggHat_B = [[float(v)] for v in gg]
        device.u_s_max = -1.0
        device.u_s_min = -1.0
        device.u_s_f = 0.0
        device.wheelLinearFrictionRatio = -1.0
        device.u_g_current = 0.0
        device.u_g_max = -1.0
        device.u_g_min = -1.0
        device.u_g_f = 0.0
        device.gimbalLinearFrictionRatio = -1.0
        device.Omega = float(params["wheel_speed_rpm"]) * RPM
        device.gamma = math.radians(float(params.get("initial_gimbal_angle_deg", 0.0)))
        device.gammaDot = 0.0
        device.Omega_max = 2.0 * abs(device.Omega) if device.Omega else -1.0
        rate_limit = float(params.get("max_gimbal_rate_deg_s", 0.0))
        device.gammaDot_max = math.radians(rate_limit) if rate_limit > 0.0 else -1.0
        device.IW1 = iw
        device.IW2 = 0.5 * iw
        device.IW3 = 0.5 * iw
        device.IG1 = ig
        device.IG2 = ig
        device.IG3 = ig
        device.U_s = 0.0
        device.U_d = 0.0
        device.l = 0.0
        device.L = 0.0
        device.rGcG_G = [[0.0], [0.0], [0.0]]
        device.massW = 0.5 * mass
        device.massG = 0.5 * mass
        device.VSCMGModel = 0  # balanced wheels
        effector.AddVSCMG(device)
        element = messaging.VSCMGConfigElementMsgPayload()
        element.gsHat0_B = [float(v) for v in gs]
        element.gtHat0_B = [float(v) for v in gt]
        element.ggHat_B = [float(v) for v in gg]
        element.Js = ig + iw
        element.Jt = ig + 0.5 * iw
        element.Jg = ig + 0.5 * iw
        element.Iws = iw
        element.Omega0 = device.Omega
        element.gamma0 = device.gamma
        element.gammaDot0 = 0.0
        fsw_devices.append(element)
    sc_object.addStateEffector(effector)
    scSim.AddModelToTask(task_name, effector, 20)  # before the spacecraft, as the wheels (engine.fsw)

    config = messaging.VSCMGArrayConfigMsgPayload()
    config.Gs0Matrix_B = [v for d in fsw_devices for v in d.gsHat0_B]
    config.Gt0Matrix_B = [v for d in fsw_devices for v in d.gtHat0_B]
    config.GgMatrix_B = [v for d in fsw_devices for v in d.ggHat_B]
    config.JsList = [d.Js for d in fsw_devices]
    config.JtList = [d.Jt for d in fsw_devices]
    config.JgList = [d.Jg for d in fsw_devices]
    config.IwsList = [d.Iws for d in fsw_devices]
    config.Omega0List = [d.Omega0 for d in fsw_devices]
    config.gamma0List = [d.gamma0 for d in fsw_devices]
    config.gammaDot0List = [0.0 for _ in fsw_devices]
    config.numVSCMG = len(fsw_devices)
    config_msg = messaging.VSCMGArrayConfigMsg().write(config)

    count = len(fsw_devices)
    steering = vscmgVelocitySteering.VscmgVelocitySteering()
    steering.ModelTag = f"{tag}_cmgSteering"
    steering.setMu(MU)
    steering.setW0_s([W0_S] * count)
    steering.setW_g([W_G] * count)
    steering.vscmgParamsInMsg.subscribeTo(config_msg)
    steering.vehControlInMsg.subscribeTo(mrp.cmdTorqueOutMsg)
    steering.attNavInMsg.subscribeTo(nav.attOutMsg)
    steering.attGuideInMsg.subscribeTo(guid_msg)
    steering.speedsInMsg.subscribeTo(effector.speedOutMsg)
    scSim.AddModelToTask(task_name, steering)

    servo = vscmgGimbalRateServo.VscmgGimbalRateServo()
    servo.ModelTag = f"{tag}_cmgServo"
    servo.setK_gammaDot(K_GAMMA_DOT)
    servo.vsmcgParamsInMsg.subscribeTo(config_msg)  # sic: the module's own spelling
    servo.vscmgRefStatesInMsg.subscribeTo(steering.vscmgRefStatesOutMsg)
    servo.attInMsg.subscribeTo(nav.attOutMsg)
    servo.speedsInMsg.subscribeTo(effector.speedOutMsg)
    scSim.AddModelToTask(task_name, servo)
    # The effector reads its command before the servo's first step (priority 20): a zero command first.
    servo.cmdsOutMsg.write(messaging.VSCMGArrayTorqueMsgPayload())
    effector.cmdsInMsg.subscribeTo(servo.cmdsOutMsg)
    return effector, steering, servo, config_msg


def series(name: str, actuators: list, recorder) -> list:
    """``<name>.cmg_gimbal_angles`` [deg], ``.cmg_gimbal_rates`` [deg/s],
    ``.cmg_wheel_speeds`` [rpm] (columns ``cmg_0``, ``cmg_1`` ...) and
    ``.cmg_singularity`` [-] from the effector's ``speedOutMsg`` recorder."""
    from Basilisk.utilities import macros

    from .results import TimeSeries

    count = len(actuators)
    t = recorder.times() * macros.NANO2SEC
    columns = tuple(f"cmg_{i}" for i in range(count))
    gamma = np.asarray(recorder.gimbalAngles, dtype=float)[:, :count]
    gamma_dot = np.asarray(recorder.gimbalRates, dtype=float)[:, :count]
    omega = np.asarray(recorder.wheelSpeeds, dtype=float)[:, :count]
    params = [a.params for a in actuators]
    measure = np.array([singularity_measure(params, row) for row in gamma]).reshape(-1, 1)
    return [TimeSeries(f"{name}.cmg_gimbal_angles", t, columns, np.degrees(gamma), units="deg"),
            TimeSeries(f"{name}.cmg_gimbal_rates", t, columns, np.degrees(gamma_dot), units="deg/s"),
            TimeSeries(f"{name}.cmg_wheel_speeds", t, columns, omega / RPM, units="rpm"),
            TimeSeries(f"{name}.cmg_singularity", t, ("delta",), measure, units="-")]


SERIES_SUFFIXES = ("cmg_gimbal_angles", "cmg_gimbal_rates", "cmg_wheel_speeds", "cmg_singularity")
