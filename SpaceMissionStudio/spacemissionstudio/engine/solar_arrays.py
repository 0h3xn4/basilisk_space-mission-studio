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
Flexible solar arrays (``schema.scenario.SolarArrayConfig``): one
Basilisk ``hingedRigidBodyStateEffector`` per array, wired as
``examples/scenarioHingedRigidBody.py`` and, for its power,
``examples/scenarioDeployingPanel.py`` wire them.

Basilisk's hinge frame H (``dcm_HB`` from the body frame) has the hinge
along h2; the panel frame S is H turned by the hinge angle theta about h2,
and the panel's centre of mass lies ``d`` along -s1 from the hinge
(``hingedRigidBodyStateEffector.cpp``: ``r_SP = r_HB - d * sHat1``). So,
from the configuration:

* h1 = -deploy_direction, h3 = normal, h2 = h3 x h1 (the hinge line);
* ``d`` = span / 2, the centre of a uniform panel;
* ``IPntS_S`` = a uniform thin plate's inertia about its centre:
  m w^2 / 12 about s1, m L^2 / 12 about s2 (the flapping axis),
  m (L^2 + w^2) / 12 about s3;
* the hinge spring ``k`` and damper ``c`` give the configured first mode
  with the hub held fixed: with ``J = I_s2 + m d^2`` about the hinge,
  ``k = J (2 pi f)^2`` and ``c = 2 zeta sqrt(k J)``.

A positive theta turns the tip toward +s3, the cell side
(``initial_deflection_deg``).

The arrays' mass is part of ``SpacecraftConfig.dry_mass_kg``, so the hub
gets the rest (:func:`hub_mass_kg`); the flight software's inertia
(``VehicleConfigMsg``, ``mrpFeedback``) is the hub's plus the undeflected
arrays' (:func:`fsw_inertia_kg_m2`), what a real spacecraft's FSW would
carry.

An array with a drive (``SolarArrayConfig.has_drive``, schema 11) is a
``spinningBodyTwoDOFStateEffector`` instead: body 1, without mass, the
drive about the deploy direction; body 2 the same panel on the same hinge
spring and damper, its frame S2 the S above at drive angle 0
(``engine.array_drive``). Its flexing is recorded from
``spinningBodyOutMsgs[1]``, the same message type as the hinged
effector's, so every series of a fixed array keeps its name and meaning.
A two-axis drive (decision SAD-9) gives body 2 a reference angle, the
drive's tip: its spring and damper then act on the panel's angle less
the tip, and the run records the tip as ``drive_elevation`` and the
flexing about it as ``deflection``. A Sun-tracking drive with a
``drive_power_w`` and a battery draws that power through a
``simplePowerSink`` of its own (decision SAD-10).

Everything above the Basilisk import inside :func:`build_solar_arrays` is
Basilisk-free, for ``engine.monte_carlo`` and the GUI.

**Build journal.** :func:`build_solar_arrays` records in the build
journal (``engine.build_journal``) what it sets on each array's
effector and power panel, and each panel that it gives the battery.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..schema.scenario import SUN_TRACKING_DRIVES
from . import array_drive, build_journal


def _unit(vector) -> np.ndarray:
    v = np.asarray(vector, dtype=float)
    return v / np.linalg.norm(v)


def dcm_hb(array) -> np.ndarray:
    """Body-to-hinge-frame DCM: rows h1, h2, h3 in body components."""
    h1 = -_unit(array.deploy_direction_b)
    h3 = _unit(array.normal_b)
    h3 = h3 - h1 * float(h1 @ h3)  # exactly perpendicular (validation allows 1e-3)
    h3 = h3 / np.linalg.norm(h3)
    h2 = np.cross(h3, h1)
    return np.vstack([h1, h2, h3])


def plate_inertia_kg_m2(array) -> np.ndarray:
    """A uniform thin plate's inertia about its centre, in the panel frame S."""
    m, length, width = array.mass_kg, array.span_m, array.width_m
    return np.diag([m * width ** 2 / 12.0, m * length ** 2 / 12.0, m * (length ** 2 + width ** 2) / 12.0])


def hinge_inertia_kg_m2(array) -> float:
    """The panel's inertia about its hinge line [kg*m^2]."""
    return float(plate_inertia_kg_m2(array)[1, 1]) + array.mass_kg * (array.span_m / 2.0) ** 2


def hinge_stiffness_damping(array):
    """(k [N*m/rad], c [N*m*s/rad]) giving ``first_mode_hz`` and
    ``damping_ratio`` with the hub held fixed."""
    j = hinge_inertia_kg_m2(array)
    k = j * (2.0 * math.pi * array.first_mode_hz) ** 2
    return k, 2.0 * array.damping_ratio * math.sqrt(k * j)


def arrays_mass_kg(sc_config) -> float:
    return float(sum(array.mass_kg for array in sc_config.solar_arrays))


def hub_mass_offset_kg(sc_config) -> float:
    """What ``engine.service`` puts in ``hub.mHub`` beyond ``dry_mass_kg``:
    the station-keeping, GEO and libration station-keeping and constant-thrust
    propellant, less the flexible arrays and the slosh masses
    (``engine.slosh``) and the arms and booms (``engine.arms``; a state
    effector's mass is its own)."""
    offset = 0.0
    for block in (sc_config.station_keeping, sc_config.geo_station_keeping, sc_config.libration_station_keeping,
                  sc_config.constant_thrust):
        if block is not None:
            offset += block.propellant_kg
    from . import arms, slosh

    return offset - arrays_mass_kg(sc_config) - slosh.mass_kg(sc_config) - arms.mass_kg(sc_config)


def hub_mass_kg(sc_config) -> float:
    """The hub's initial mass [kg] (``hub.mHub``)."""
    return sc_config.dry_mass_kg + hub_mass_offset_kg(sc_config)


def fsw_inertia_kg_m2(sc_config) -> list[float]:
    """The hub's inertia plus each undeflected array's, each slosh mass's
    at rest (``engine.slosh``) and each arm and boom segment's where it
    starts (``engine.arms``), about the body origin, row-major -- the
    inertia the flight software uses."""
    total = np.asarray(sc_config.inertia_kg_m2, dtype=float).reshape(3, 3)
    for array in sc_config.solar_arrays:
        dcm = dcm_hb(array)  # theta = 0: S = H
        centre = np.asarray(array.hinge_position_b, dtype=float) + array.span_m / 2.0 * _unit(array.deploy_direction_b)
        about_centre = dcm.T @ plate_inertia_kg_m2(array) @ dcm
        total = total + about_centre + array.mass_kg * (float(centre @ centre) * np.eye(3) - np.outer(centre, centre))
    from . import arms, slosh

    total = total + slosh.inertia_kg_m2(sc_config) + arms.inertia_kg_m2(sc_config)
    return [float(v) for v in total.reshape(-1)]


@dataclass
class SolarArrayHandle:
    """What :func:`build_solar_arrays` built, per array, in order."""

    names: list[str] = field(default_factory=list)
    effectors: list = field(default_factory=list)  # every module built (kept alive), the power panels among them
    state_recorders: list = field(default_factory=list)  # the hinge's flexing (HingedRigidBodyMsg)
    power_recorders: list = field(default_factory=list)  # None where an array generates no power
    bodies: list = field(default_factory=list)  # each array's state effector, hinged or spinning (with a drive)
    drive_recorders: list = field(default_factory=list)  # the drive angle (HingedRigidBodyMsg); None without a drive
    drives: list = field(default_factory=list)  # engine.array_drive.SolarArrayDrive; None unless it tracks the Sun
    elevation_recorders: list = field(default_factory=list)  # a two-axis drive's tip reference; None otherwise


def build_solar_arrays(scSim, task_name: str, tag: str, sc_config, sc_object, record, battery=None,
                       sun_state_msg=None, eclipse_msg=None, panel_efficiency: float = 0.0,
                       sc_index: int = 0, links: dict | None = None,
                       record_interval_s: float = 0.0) -> SolarArrayHandle:
    """Adds ``sc_config.solar_arrays`` to ``sc_object``; with ``battery``,
    each power-generating array also feeds it through its own
    ``simpleSolarPanel`` on the array's own state. ``sc_index`` (the
    spacecraft's place in the scenario) and ``links`` (the journal's names
    of ``sun_state_msg`` and ``eclipse_msg`` as ``"sun"`` and
    ``"eclipse"``) are for the build journal only. A Sun-tracking array's
    drive reads ``sun_state_msg`` and logs every ``record_interval_s``."""
    from Basilisk.simulation import hingedRigidBodyStateEffector, simpleSolarPanel

    handle = SolarArrayHandle()
    for index, array in enumerate(sc_config.solar_arrays):
        at = f"spacecraft[{sc_index}].solar_arrays[{index}]"
        drive_recorder = drive = elevation_recorder = None
        if array.has_drive:
            effector, config_log_msg, drive_recorder, drive = _build_driven(
                scSim, task_name, tag, array, sc_object, record, sun_state_msg, at, handle, record_interval_s, links)
            flex_msg = effector.spinningBodyOutMsgs[1]
            if drive is not None and drive.twoAxis:
                elevation_recorder = record(drive.elevationRefOutMsg)
                scSim.AddModelToTask(task_name, elevation_recorder)
            if drive is not None and battery is not None and array.drive_power_w > 0.0:
                _add_drive_power(scSim, task_name, tag, array, battery, handle, at)
        else:
            effector = hingedRigidBodyStateEffector.HingedRigidBodyStateEffector()
            effector.ModelTag = f"{tag}Array_{array.name}"
            effector.mass = array.mass_kg  # [kg]
            effector.IPntS_S = plate_inertia_kg_m2(array).tolist()  # [kg*m^2]
            effector.d = array.span_m / 2.0  # [m]
            effector.k, effector.c = hinge_stiffness_damping(array)
            effector.r_HB_B = [[float(v)] for v in array.hinge_position_b]  # [m]
            effector.dcm_HB = dcm_hb(array).tolist()
            effector.thetaInit = math.radians(array.initial_deflection_deg)  # [rad]
            effector.thetaDotInit = math.radians(array.initial_rate_deg_s)  # [rad/s]
            sc_object.addStateEffector(effector)
            if build_journal.enabled():
                _journal_effector(effector, at)
            config_log_msg, flex_msg = effector.hingedRigidBodyConfigLogOutMsg, effector.hingedRigidBodyOutMsg
        recorder = record(flex_msg)
        scSim.AddModelToTask(task_name, recorder)
        power_recorder = None
        if battery is not None and array.generates_power:
            panel = simpleSolarPanel.SimpleSolarPanel()
            panel.ModelTag = f"{tag}ArrayPower_{array.name}"
            panel.setPanelParameters([0.0, 0.0, 1.0], array.span_m * array.width_m, panel_efficiency)  # s3: cells
            panel.stateInMsg.subscribeTo(config_log_msg)
            panel.sunInMsg.subscribeTo(sun_state_msg)
            if eclipse_msg is not None:
                panel.sunEclipseInMsg.subscribeTo(eclipse_msg)
            scSim.AddModelToTask(task_name, panel, 50)  # before the battery (40), as the body panel
            battery.addPowerNodeToModel(panel.nodePowerOutMsg)
            if build_journal.enabled():
                _journal_panel(panel, effector, battery, f"spacecraft[{sc_index}]", index, links or {})
            power_recorder = record(panel.nodePowerOutMsg)
            scSim.AddModelToTask(task_name, power_recorder)
            handle.effectors.append(panel)
        handle.names.append(array.name)
        handle.effectors.append(effector)
        handle.state_recorders.append(recorder)
        handle.power_recorders.append(power_recorder)
        handle.bodies.append(effector)
        handle.drive_recorders.append(drive_recorder)
        handle.drives.append(drive)
        handle.elevation_recorders.append(elevation_recorder)
    return handle


def _add_drive_power(scSim, task_name: str, tag: str, array, battery, handle: SolarArrayHandle, at: str) -> None:
    """The drive's own draw (SAD-10): a ``simplePowerSink`` of
    ``-drive_power_w`` on the battery, all the run long (the drive tracks
    all the run long)."""
    from Basilisk.simulation import simplePowerSink

    sink = simplePowerSink.SimplePowerSink()
    sink.ModelTag = f"{tag}ArrayDrivePower_{array.name}"
    sink.nodePowerOut = -float(array.drive_power_w)  # [W] a load
    scSim.AddModelToTask(task_name, sink, 50)  # before the battery (40), as the bus load
    battery.addPowerNodeToModel(sink.nodePowerOutMsg)
    if build_journal.enabled():
        build_journal.record(sink, "nodePowerOut", sink.nodePowerOut, build_journal.FIELD,
                             f"{at}.drive_power_w (a load: negative)", unit="W")
        build_journal.record(battery, "addPowerNodeToModel", f"{sink.ModelTag}.nodePowerOutMsg", build_journal.FIELD,
                             f"{at}.drive_power_w")
    handle.effectors.append(sink)


def _build_driven(scSim, task_name: str, tag: str, array, sc_object, record, sun_state_msg, at: str,
                  handle: SolarArrayHandle, record_interval_s: float, links: dict | None = None):
    """The ``spinningBodyTwoDOFStateEffector`` of an array with a drive
    (module docstring), its rate command (a :class:`engine.array_drive.
    SolarArrayDrive` when it tracks the Sun) or the lock that holds it,
    and a recorder of the drive angle. ``links``: the journal's name of
    ``sun_state_msg`` as ``"sun"`` (see :func:`build_solar_arrays`).
    Returns ``(effector, the panel's config log message, drive recorder,
    drive module or None)``."""
    from Basilisk.architecture import messaging
    from Basilisk.simulation import spinningBodyTwoDOFStateEffector

    effector = spinningBodyTwoDOFStateEffector.SpinningBodyTwoDOFStateEffector()
    effector.ModelTag = f"{tag}Array_{array.name}"
    effector.mass1 = 0.0  # [kg] the drive: no mass of its own
    effector.IS1PntSc1_S1 = np.zeros((3, 3)).tolist()
    effector.r_Sc1S1_S1 = [[0.0], [0.0], [0.0]]
    effector.r_S1B_B = [[float(v)] for v in array.hinge_position_b]  # [m]
    effector.dcm_S10B = dcm_hb(array).tolist()  # S1 at drive angle 0 = the hinge frame H
    effector.s1Hat_S1 = [[-1.0], [0.0], [0.0]]  # -h1: the deploy direction
    effector.mass2 = array.mass_kg  # [kg]
    effector.IS2PntSc2_S2 = plate_inertia_kg_m2(array).tolist()  # [kg*m^2]
    effector.r_S2S1_S1 = [[0.0], [0.0], [0.0]]  # the hinge is at the drive
    effector.dcm_S20S1 = np.eye(3).tolist()
    effector.s2Hat_S2 = [[0.0], [1.0], [0.0]]  # h2: the hinge line
    effector.r_Sc2S2_S2 = [[-array.span_m / 2.0], [0.0], [0.0]]  # [m] the panel's centre, d along -s1
    effector.k1, effector.c1 = 0.0, array_drive.rate_damping(array)  # a rate loop (engine.array_drive)
    effector.k2, effector.c2 = hinge_stiffness_damping(array)
    effector.theta1Init = math.radians(array.drive_initial_angle_deg)  # [rad]
    # [rad] a two-axis drive's tip and the flexing about it (SAD-9)
    effector.theta2Init = math.radians(array.initial_deflection_deg + _initial_tip_deg(array))
    effector.theta2DotInit = math.radians(array.initial_rate_deg_s)  # [rad/s]
    name = f"{tag}Array{array.name}"  # each array's states its own (Basilisk's default names count effectors)
    effector.nameOfTheta1State, effector.nameOfTheta1DotState = f"{name}Theta1", f"{name}Theta1Dot"
    effector.nameOfTheta2State, effector.nameOfTheta2DotState = f"{name}Theta2", f"{name}Theta2Dot"
    sc_object.addStateEffector(effector)
    # In the task too, unlike the hinged effector: its UpdateState reads the reference and writes its messages.
    scSim.AddModelToTask(task_name, effector, array_drive.EFFECTOR_PRIORITY)
    drive = None
    if array.drive in SUN_TRACKING_DRIVES:
        drive = array_drive.SolarArrayDrive(f"{tag}ArrayDrive_{array.name}", array, record_interval_s)
        drive.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
        drive.sunInMsg.subscribeTo(sun_state_msg)
        drive.angleInMsg.subscribeTo(effector.spinningBodyOutMsgs[0])
        drive.panelStateInMsg.subscribeTo(effector.spinningBodyConfigLogOutMsgs[1])
        scSim.AddModelToTask(task_name, drive, array_drive.PRIORITY)
        effector.spinningBodyRefInMsgs[0].subscribeTo(drive.refOutMsg)
        if drive.twoAxis:  # the panel's spring and damper act about the tip (SAD-9)
            effector.spinningBodyRefInMsgs[1].subscribeTo(drive.elevationRefOutMsg)
        handle.effectors.append(drive)
    else:  # held at its initial angle: the drive locked, the panel still flexes
        lock = messaging.ArrayEffectorLockMsgPayload()
        lock.effectorLockFlag = [1, 0]
        lock_msg = messaging.ArrayEffectorLockMsg().write(lock)
        effector.motorLockInMsg.subscribeTo(lock_msg)
        handle.effectors.append(lock_msg)  # kept alive: the effector reads it every step
    if build_journal.enabled():
        _journal_driven(effector, drive, array, at)
        if drive is not None:
            _journal_drive_links(effector, drive, sc_object, (links or {}).get("sun"))
    drive_recorder = record(effector.spinningBodyOutMsgs[0])
    scSim.AddModelToTask(task_name, drive_recorder)
    return effector, effector.spinningBodyConfigLogOutMsgs[1], drive_recorder, drive


def _initial_tip_deg(array) -> float:
    """[deg] A two-axis drive's tip at the start; 0 for any other array."""
    return array.drive_initial_elevation_deg if array.drive == "sun_tracking_two_axis" else 0.0


def _journal_driven(effector, drive, array, at: str) -> None:
    """Record in the build journal what :func:`_build_driven` set on the
    effector, and the drive module, of the array at the scenario path
    ``at``."""
    record, field_kind, default = build_journal.record, build_journal.FIELD, build_journal.ENGINE_DEFAULT
    plate = f"{at}.mass_kg, {at}.span_m, {at}.width_m"
    record(effector, "mass1", effector.mass1, default, "engine.solar_arrays: the drive has no mass of its own",
           unit="kg")
    record(effector, "IS1PntSc1_S1", [list(row) for row in effector.IS1PntSc1_S1], default,
           "engine.solar_arrays: the drive has no inertia of its own", unit="kg*m^2")
    record(effector, "r_S1B_B", [float(row[0]) for row in effector.r_S1B_B], field_kind, f"{at}.hinge_position_b",
           unit="m")
    record(effector, "dcm_S10B", [list(row) for row in effector.dcm_S10B], field_kind,
           f"{at}.deploy_direction_b, {at}.normal_b (the hinge frame: h1 = -deploy direction, h3 = normal)")
    record(effector, "s1Hat_S1", [float(row[0]) for row in effector.s1Hat_S1], default,
           "engine.solar_arrays: the drive turns about the deploy direction (-h1)")
    record(effector, "mass2", effector.mass2, field_kind, f"{at}.mass_kg", unit="kg")
    record(effector, "IS2PntSc2_S2", [list(row) for row in effector.IS2PntSc2_S2], field_kind,
           f"{plate} (a uniform thin plate about its centre)", unit="kg*m^2")
    record(effector, "r_Sc2S2_S2", [float(row[0]) for row in effector.r_Sc2S2_S2], field_kind,
           f"{at}.span_m (half the span along -s1: the centre of the panel)", unit="m")
    record(effector, "s2Hat_S2", [float(row[0]) for row in effector.s2Hat_S2], default,
           "engine.solar_arrays: the panel flexes about the hinge line (h2)")
    record(effector, "k1", effector.k1, default, "engine.array_drive: a rate loop holds no angle", unit="N*m/rad")
    record(effector, "c1", effector.c1, field_kind,
           f"{plate} (rate loop c = J 2 pi f, J = m w^2 / 12 about the drive axis, f "
           f"{array_drive.RATE_LOOP_HZ:g} Hz)", unit="N*m*s/rad")
    hinge = f"{plate}, {at}.first_mode_hz"
    record(effector, "k2", effector.k2, field_kind, f"{hinge} (k = J (2 pi f)^2, J about the hinge)",
           unit="N*m/rad")
    record(effector, "c2", effector.c2, field_kind, f"{hinge}, {at}.damping_ratio (c = 2 zeta sqrt(k J))",
           unit="N*m*s/rad")
    record(effector, "theta1Init", effector.theta1Init, field_kind, f"{at}.drive_initial_angle_deg (deg to rad)",
           unit="rad")
    record(effector, "theta2Init", effector.theta2Init, field_kind,
           (f"{at}.initial_deflection_deg, {at}.drive_initial_elevation_deg (their sum, deg to rad)"
            if array.drive == "sun_tracking_two_axis" else f"{at}.initial_deflection_deg (deg to rad)"), unit="rad")
    record(effector, "theta2DotInit", effector.theta2DotInit, field_kind,
           f"{at}.initial_rate_deg_s (deg/s to rad/s)", unit="rad/s")
    if drive is None:
        record(effector, "motorLockInMsg", "effectorLockFlag [1, 0]", field_kind,
               f"{at}.drive (fixed: the drive locked at its initial angle)")
    else:
        record(drive, "maxRateRadS", drive.maxRateRadS, field_kind, f"{at}.drive_max_rate_deg_s (deg/s to rad/s)",
               unit="rad/s")
        record(drive, "axisB", [float(v) for v in drive.axisB], field_kind, f"{at}.deploy_direction_b (unit)")
        record(drive, "normalB", [float(v) for v in drive.normalB], field_kind,
               f"{at}.normal_b (unit, perpendicular to the deploy direction)")
        if drive.endStops is not None:
            record(drive, "endStops", [float(v) for v in drive.endStops], field_kind,
                   f"{at}.drive_min_angle_deg, {at}.drive_max_angle_deg (deg to rad)", unit="rad")
        record(drive, "twoAxis", drive.twoAxis, field_kind, f"{at}.drive (sun_tracking_two_axis)")
        record(drive, "elevationLimitRad", drive.elevationLimitRad, field_kind,
               f"{at}.drive_elevation_limit_deg (deg to rad; used by a two-axis drive only)", unit="rad")
        record(drive, "elevationInitRad", drive.elevationInitRad, field_kind,
               f"{at}.drive_initial_elevation_deg (deg to rad; used by a two-axis drive only)", unit="rad")
        record(drive, "logThinner.intervalS", drive.logThinner.intervalS, field_kind,
               "sim_settings.record_interval_s (0: every step)", unit="s")
        if drive.twoAxis:
            record(effector, "spinningBodyRefInMsgs[1]", f"{drive.ModelTag}.elevationRefOutMsg",
                   build_journal.ENGINE_DEFAULT, "engine.array_drive: the panel flexes about the drive's tip")


def _journal_drive_links(effector, drive, sc_object, sun: str | None) -> None:
    """Record in the build journal the messages between a Sun-tracking
    array's drive and its effector, and the drive's inputs (``sun``: the
    journal's name of the Sun's state message, None when it has none)."""
    record, default = build_journal.record, build_journal.ENGINE_DEFAULT
    record(drive, "scStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", default,
           "engine.solar_arrays: the spacecraft's attitude, for the Sun in the body frame")
    if sun:
        record(drive, "sunInMsg", sun, default, "engine.solar_arrays: the Sun's position")
    record(drive, "angleInMsg", f"{effector.ModelTag}.spinningBodyOutMsgs[0]", default,
           "engine.solar_arrays: the drive angle (body 1)")
    record(drive, "panelStateInMsg", f"{effector.ModelTag}.spinningBodyConfigLogOutMsgs[1]", default,
           "engine.solar_arrays: the panel's own state, for its Sun angle (body 2)")
    record(effector, "spinningBodyRefInMsgs[0]", f"{drive.ModelTag}.refOutMsg", default,
           "engine.array_drive: the drive's rate command")


def _journal_effector(effector, at: str) -> None:
    """Record in the build journal what :func:`build_solar_arrays` set on
    the hinged effector of the array at the scenario path ``at``."""
    record, field_kind = build_journal.record, build_journal.FIELD
    record(effector, "mass", effector.mass, field_kind, f"{at}.mass_kg", unit="kg")
    record(effector, "IPntS_S", [list(row) for row in effector.IPntS_S], field_kind,
           f"{at}.mass_kg, {at}.span_m, {at}.width_m (a uniform thin plate about its centre)", unit="kg*m^2")
    record(effector, "d", effector.d, field_kind, f"{at}.span_m (half the span: the centre of the panel)", unit="m")
    plate = f"{at}.mass_kg, {at}.span_m, {at}.width_m, {at}.first_mode_hz"
    record(effector, "k", effector.k, field_kind, f"{plate} (k = J (2 pi f)^2, J about the hinge)", unit="N*m/rad")
    record(effector, "c", effector.c, field_kind, f"{plate}, {at}.damping_ratio (c = 2 zeta sqrt(k J))",
           unit="N*m*s/rad")
    record(effector, "r_HB_B", [float(row[0]) for row in effector.r_HB_B], field_kind, f"{at}.hinge_position_b",
           unit="m")
    record(effector, "dcm_HB", [list(row) for row in effector.dcm_HB], field_kind,
           f"{at}.deploy_direction_b, {at}.normal_b (h1 = -deploy direction, h3 = normal, h2 = h3 x h1)")
    record(effector, "thetaInit", effector.thetaInit, field_kind, f"{at}.initial_deflection_deg (deg to rad)",
           unit="rad")
    record(effector, "thetaDotInit", effector.thetaDotInit, field_kind, f"{at}.initial_rate_deg_s (deg/s to rad/s)",
           unit="rad/s")


def _journal_panel(panel, effector, battery, at: str, index: int, links: dict) -> None:
    """Record in the build journal the power panel of the ``index``-th
    array of the spacecraft at the scenario path ``at``, and the battery
    input that it feeds."""
    record = build_journal.record
    array = f"{at}.solar_arrays[{index}]"
    record(panel, "nHat_B", [float(row[0]) for row in panel.nHat_B], build_journal.ENGINE_DEFAULT,
           "engine.solar_arrays: s3, the cell side of the panel frame")
    record(panel, "panelArea", panel.panelArea, build_journal.FIELD, f"{array}.span_m, {array}.width_m (span x width)",
           unit="m^2")
    record(panel, "panelEfficiency", panel.panelEfficiency, build_journal.FIELD, f"{at}.power.panel_efficiency")
    message = ("spinningBodyConfigLogOutMsgs[1]" if hasattr(effector, "spinningBodyConfigLogOutMsgs")
               else "hingedRigidBodyConfigLogOutMsg")
    record(panel, "stateInMsg", f"{effector.ModelTag}.{message}", build_journal.ENGINE_DEFAULT,
           "engine.solar_arrays: the panel's own state")
    if links.get("sun") is not None:
        record(panel, "sunInMsg", links["sun"], build_journal.ENGINE_DEFAULT, "engine.service: the Sun's SPICE state")
    if links.get("eclipse") is not None:
        record(panel, "sunEclipseInMsg", links["eclipse"], build_journal.ENGINE_DEFAULT,
               "engine.service: the spacecraft's shadow")
    # A method that adds more each call: one entry per call (engine.build_journal).
    record(battery, "addPowerNodeToModel", f"{panel.ModelTag}.nodePowerOutMsg", build_journal.FIELD,
           f"{array}.generates_power")
