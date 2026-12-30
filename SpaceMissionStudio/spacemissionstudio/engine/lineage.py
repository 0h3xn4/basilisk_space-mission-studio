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
"""Series lineage (``docs/developer/transparency-design.md`` section 5.2,
slices TR-R1a-03 to TR-R1a-07 and TR-R2-21, decisions TR-14 to TR-17 and
TR-99): what made each series of a run.

A :class:`SeriesLineage` says who produced a series:

- ``basilisk_message``: a Basilisk module wrote a message, and a recorder
  kept one field of it (kind C of the design);
- ``python_post``: SpaceMissionStudio computed the series in Python after
  the run, from other series (kind D);
- ``sms_module``: one of SpaceMissionStudio's own Python modules in the
  simulation logged it (kind E);
- ``external_program``: a program outside the app wrote it, such as the
  user's device firmware (firmware in the loop, slice FIL-23). The record
  names the program's SHA-256 (``program_sha256``), the port group
  (``message``) and the field.

It also names the module class and its ModelTag, the message and field,
the task, the module's priority, the recorder's interval, the frame, the
unit, the scenario fields and parameters that configure it, the series it
is derived from, the function that made it and its model page.

The lineage comes from :data:`RULES`, one rule per series family, matched
on the series' name. The same rules give the lineage of a run made before
this module, so an older result has one too. ``tests/test_lineage.py``
checks that every series of every template matches a rule, that each
reference resolves, and (with Basilisk) that each Basilisk module and
message is in the simulation's connection graph (:mod:`engine.pipeline`).

``configured_by`` comes from the build journal (:mod:`engine.build_journal`,
:func:`configured_by`): the sources of the ``FIELD`` and ``PARAMETER``
entries of the module that writes the series, of its parts (a gravity
body) and of its task. The rules hold no scenario field: R1a's table of
fields per rule is gone. A computed series (``python_post``) names the
journal entries it reads (``Rule.configured_from``). A build without the
journal (``SimulationService(journal=False)``, the default) and a result
read again from its series' names have an empty ``configured_by``; the
app, ``spacemissionstudio run`` and ``api.run`` run with the journal, and
``trace.json`` keeps what the run recorded.

No Basilisk, no GUI.
"""

from __future__ import annotations

import re
import dataclasses
import weakref
from dataclasses import dataclass, replace

from ..schema.flight_software import torque_label
from . import build_journal
from .trace import Ref

PRODUCERS = ("basilisk_message", "python_post", "sms_module", "external_program")

_HUB = "spacecraft.Spacecraft"
_DOCS_RESULTS = "docs/models/reading-results.md"
_DOCS_DYNAMICS = "docs/models/dynamics-run-control.md"
_DOCS_ENV = "docs/models/environment-and-data.md"
_DOCS_LINK = "docs/models/link-data-and-power.md"
_DOCS_FSW = "docs/models/flight-software-and-navigation.md"
_DOCS_ORBIT = "docs/models/orbit-control.md"
_DOCS_ROE = "docs/models/roe-formation.md"
_DOCS_THERMAL = "docs/models/thermal.md"
_DOCS_ARMS = "docs/models/arms-and-booms.md"
_DOCS_DOCKING = "docs/models/docking-and-separation.md"
_DOCS_ANALYSES = "docs/models/model-analyses.md"


@dataclass(frozen=True)
class SeriesLineage:
    """What made one series (module docstring)."""

    producer: str  # one of PRODUCERS
    module_class: str = ""  # e.g. "spacecraft.Spacecraft", "orbit_maintenance.StationKeepingController"
    model_tag: str = ""  # the module's ModelTag in the simulation
    message: str = ""  # the output message the recorder reads, e.g. "scStateOutMsg"
    field: str = ""  # the payload field, e.g. "r_BN_N"
    task: str = ""  # from the connection graph, when known
    priority: int | None = None  # the module's priority in its task, when known
    task_period_s: float | None = None  # [s] the task's period, when known
    recorder_interval_s: float | None = None  # [s] 0: every task step; None: not a recorder
    frame: str = ""  # engine.frames' mnemonic, when the series has one
    units: str = ""
    configured_by: tuple[Ref, ...] = ()  # the scenario fields and parameters that set the module up
    derived_from: tuple[str, ...] = ()  # the series it is computed from (python_post)
    function: str = ""  # the code that makes or logs it, "module.function"
    docs: str = ""  # its model page
    note: str = ""
    program_sha256: str = ""  # external_program: the program that wrote it

    def to_dict(self) -> dict:
        record = {"producer": self.producer, "module_class": self.module_class, "model_tag": self.model_tag,
                  "message": self.message, "field": self.field, "task": self.task, "priority": self.priority,
                  "task_period_s": self.task_period_s, "recorder_interval_s": self.recorder_interval_s,
                  "frame": self.frame, "units": self.units,
                  "configured_by": [ref.to_dict() for ref in self.configured_by],
                  "derived_from": list(self.derived_from), "function": self.function, "docs": self.docs,
                  "note": self.note}
        if self.program_sha256:  # only an external program's record has it: every other record is as before
            record["program_sha256"] = self.program_sha256
        return record

    @classmethod
    def from_dict(cls, data: dict) -> SeriesLineage:
        return cls(data["producer"], data.get("module_class", ""), data.get("model_tag", ""),
                   data.get("message", ""), data.get("field", ""), data.get("task", ""), data.get("priority"),
                   data.get("task_period_s"), data.get("recorder_interval_s"), data.get("frame", ""),
                   data.get("units", ""), tuple(Ref.from_dict(r) for r in data.get("configured_by", ())),
                   tuple(data.get("derived_from", ())), data.get("function", ""), data.get("docs", ""),
                   data.get("note", ""), data.get("program_sha256", ""))


@dataclass(frozen=True)
class Rule:
    """The lineage of one series family. ``pattern`` matches the series'
    name with the groups ``sc`` (spacecraft), ``gs`` (ground station) and
    ``name`` (a device); the texts below may use them as ``{sc}``, ``{gs}``
    and ``{name}``, and ``{central}`` for the scenario's central body.

    The rule holds no scenario field: ``configured_by`` comes from the
    build journal (:func:`configured_by`). ``configured_from`` names more
    journal tags whose entries configure the series, each as ``"tag"`` or
    ``"tag/attribute"`` (only that attribute's entries): a computed series
    has no module of its own. ``alternate_tags`` are the tags that write
    the series in place of ``model_tag`` when the journal has no entry of
    ``model_tag`` (the note names the other producer)."""

    pattern: str
    producer: str
    module_class: str = ""
    model_tag: str = ""
    message: str = ""
    field: str = ""
    configured_from: tuple[str, ...] = ()
    alternate_tags: tuple[str, ...] = ()
    derived_from: tuple[str, ...] = ()
    function: str = ""
    docs: str = ""
    note: str = ""
    regex: re.Pattern = dataclasses.field(init=False, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "regex", re.compile(self.pattern))


_SC = r"(?P<sc>.+?)"
_GS = r"(?P<gs>.+?)"
_OSC = "engine.service._osculating_elements"
_MEAN = "engine.service._mean_elements"


def _elements(kind: str, function: str, note: str) -> list[Rule]:
    return [Rule(rf"^{_SC}\.{kind}\.(?:semi_major_axis|eccentricity|inclination|raan|arg_periapsis|true_anomaly)$",
                 "python_post", derived_from=("{sc}.position_N", "{sc}.velocity_N"), function=function,
                 configured_from=("gravBody.{central}/planetName",), docs=_DOCS_RESULTS, note=note)]


RULES: tuple[Rule, ...] = (
    # The bodies' ephemerides (first: their names hold dots, as a spacecraft's series).
    Rule(r"^ephemeris\.(?P<name>[^.]+)\.position_N$", "basilisk_message", "spiceInterface.SpiceInterface",
         "SpiceInterfaceData", "planetStateOutMsgs", "PositionVector", docs=_DOCS_ENV),
    Rule(r"^ephemeris\.(?P<name>[^.]+)\.dcm_PN$", "basilisk_message", "spiceInterface.SpiceInterface",
         "SpiceInterfaceData", "planetStateOutMsgs", "J20002Pfix",
         docs=_DOCS_ENV),
    # The spacecraft hub: its state message.
    Rule(rf"^{_SC}\.position_N$", "basilisk_message", _HUB, "{sc}", "scStateOutMsg", "r_BN_N", docs=_DOCS_DYNAMICS),
    Rule(rf"^{_SC}\.velocity_N$", "basilisk_message", _HUB, "{sc}", "scStateOutMsg", "v_BN_N", docs=_DOCS_DYNAMICS),
    Rule(rf"^{_SC}\.impulsive_burn\.(?:position_at_burn_N|velocity_before_burn_N|delta_v_N)$", "python_post",
         derived_from=("{sc}.position_N", "{sc}.velocity_N"),
         function="engine.mission_engine.apply_burn", docs=_DOCS_RESULTS,
         note="each impulsive burn of the Mission Sequence (maneuver, lambert_transfer), read from the hub's state "
              "when it was applied; where an OEM starts a new segment"),
    *_elements("orbit_elements", _OSC, "osculating elements of the recorded state, about the central body"),
    *_elements("orbit_elements_mean", _MEAN, "first-order J2 mean elements of the osculating elements"),
    Rule(rf"^{_SC}\.position_P$", "python_post", derived_from=("{sc}.position_N",),
         function="engine.service._add_small_body_results",
         configured_from=("gravBody.{central}/usePolyhedralGravityModel",), docs=_DOCS_DYNAMICS,
         note="the position in the small body's fixed frame"),
    Rule(rf"^{_SC}\.small_body\.distance$", "python_post", derived_from=("{sc}.position_P",),
         function="engine.service._add_small_body_results", docs=_DOCS_DYNAMICS),
    Rule(rf"^{_SC}\.libration\.position_R$", "python_post", derived_from=("{sc}.position_N",),
         function="engine.libration_series.add_series",
         docs=_DOCS_DYNAMICS,
         note="the position from the libration point along the rotating axes of the Sun-Earth or Earth-Moon "
              "system, from the DE430 Sun and Moon at each sample (engine.libration.rotating_offset_m)"),
    Rule(rf"^{_SC}\.libration\.distance$", "python_post", derived_from=("{sc}.libration.position_R",),
         function="engine.libration_series.add_series", docs=_DOCS_DYNAMICS),
    # Attitude: the true navigation message when there is a navigation module, else the hub.
    Rule(rf"^{_SC}\.attitude_sigma_BN$", "basilisk_message", "simpleNav.SimpleNav", "{sc}_simpleNav", "attOutMsg",
         "sigma_BN", alternate_tags=("{sc}",), docs=_DOCS_FSW,
         note="without a navigation module: the hub's scStateOutMsg.sigma_BN"),
    Rule(rf"^{_SC}\.body_rate_omega_BN_B$", "basilisk_message", "simpleNav.SimpleNav", "{sc}_simpleNav",
         "attOutMsg", "omega_BN_B", alternate_tags=("{sc}",), docs=_DOCS_FSW,
         note="without a navigation module: the hub's scStateOutMsg.omega_BN_B"),
    Rule(rf"^{_SC}\.sun_heading_body$", "basilisk_message", "simpleNav.SimpleNav", "{sc}_simpleNav", "attOutMsg",
         "vehSunPntBdy", docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.sun_heading_body_estimated$", "basilisk_message", "cssWlsEst.CSSWlsEstConfig", "{sc}_cssWlsEst",
         "navStateOutMsg", "vehSunPntBdy", docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.target_pointing\.pointing_error_deg$", "python_post",
         derived_from=("{sc}.attitude_sigma_BN", "{sc}.position_N"), function="engine.target_pointing.error_deg",
         docs=_DOCS_FSW, note="the angle between the pointing axis and the true direction to the target"),
    Rule(rf"^{_SC}\.navigation_error\.(?:attitude|rate|sun_heading|position|velocity)$", "python_post",
         derived_from=("{sc}.attitude_sigma_BN",), function="engine.service._navigation_error_series",
         configured_from=("{sc}_simpleNav/PMatrix", "{sc}_simpleNav/walkBounds"), docs=_DOCS_FSW,
         note="the navigation module's output less the true state"),
    Rule(rf"^{_SC}\.navigation_error\.believed_(?:attitude_sigma_BN|sun_heading_body)$", "python_post",
         derived_from=("{sc}.attitude_sigma_BN",), function="engine.service._navigation_error_series",
         configured_from=("{sc}_simpleNav/PMatrix", "{sc}_simpleNav/walkBounds"), docs=_DOCS_FSW,
         note="the navigation module's attitude and Sun heading, which the flight software uses"),
    Rule(rf"^{_SC}\.navigation_error\.(?:all_trackers_blinded|blinding_drift)$", "sms_module",
         "blinded_navigation.BlindedNavigationModule", "{sc}_blindedNav", function="engine.blinded_navigation",
         docs=_DOCS_FSW, note="1 while every star tracker is blinded; the attitude error added at the gyros' drift"),
    Rule(rf"^{_SC}\.control_torque$", "basilisk_message", "mrpFeedback.mrpFeedbackConfig", "{sc}_mrpFeedback",
         "cmdTorqueOutMsg", "torqueRequestBody", alternate_tags=("{sc}_spinControl", "{sc}_momentumBias"),
         docs=_DOCS_FSW, note="fsw_mode spinStabilised or momentumBias: engine.attitude_modes' controller writes it"),
    # Schema 19: spin-stabilised and momentum-bias controllers, control moment gyros.
    Rule(rf"^{_SC}\.spin\.(?:rate|axis_error|nutation)$", "sms_module", "attitude_modes.SpinController",
         "{sc}_spinControl", function="engine.attitude_modes", docs=_DOCS_FSW,
         note="the spin rate, the spin axis's angle from its target, the angle between spin axis and momentum"),
    Rule(rf"^{_SC}\.momentum_bias\.(?:pitch_error|roll_yaw_error)$", "sms_module",
         "attitude_modes.MomentumBiasController", "{sc}_momentumBias", function="engine.attitude_modes",
         docs=_DOCS_FSW, note="the body's angles from the orbit frame: about the wheel axis, and across it"),
    Rule(rf"^{_SC}\.cmg_(?:gimbal_angles|gimbal_rates|wheel_speeds)$", "basilisk_message",
         "vscmgStateEffector.VSCMGStateEffector", "{sc}_cmgs", "speedOutMsg", "gimbalAngles", docs=_DOCS_FSW,
         note="gimbalAngles, gimbalRates or wheelSpeeds, in deg, deg/s or rpm"),
    Rule(rf"^{_SC}\.cmg_singularity$", "python_post", derived_from=("{sc}.cmg_gimbal_angles",),
         function="engine.cmg.singularity_measure", docs=_DOCS_FSW,
         note="det(D1 D1^T) / h_bar^6: near 0 close to a singular gimbal set"),
    Rule(rf"^{_SC}\.rw_speeds$", "basilisk_message", "reactionWheelStateEffector.ReactionWheelStateEffector",
         "{sc}_reactionWheels", "rwSpeedOutMsg", "wheelSpeeds",
         docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.thruster_on_time$", "basilisk_message", "thrFiringSchmitt.thrFiringSchmittConfig",
         "{sc}_thrFiringSchmitt", "onTimeOutMsg", "OnTimeRequest", alternate_tags=("{sc}_thrMomentumDumping",),
         docs=_DOCS_FSW, note="momentum dumping: thrMomentumDumping writes the on-times"),
    Rule(rf"^{_SC}\.fuel_mass_remaining$", "basilisk_message", "fuelTank.FuelTank", "{sc}_fuelTank",
         "fuelTankOutMsg", "fuelMass", docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.mtb_dipole_commanded$", "basilisk_message", "mtbMomentumManagement.mtbMomentumManagementConfig",
         "{sc}_mtbMomentumManagement", "mtbCmdOutMsg", "mtbDipoleCmds",
         alternate_tags=("{sc}_momentumBias", "{sc}_detumble"), docs=_DOCS_FSW,
         note="fsw_mode momentumBias: engine.attitude_modes' controller writes the dipoles; a detumble: "
              "engine.detumble's controller"),
    # Schema 37: the B-dot detumble (decisions BD-1 to BD-8).
    Rule(rf"^{_SC}\.detumble\.(?:active|body_rate|dipole)$", "sms_module", "detumble.DetumbleController",
         "{sc}_detumble", function="engine.detumble", docs="docs/models/detumble.md",
         note="1 while detumbling; the body rate it reads; the size of the B-dot dipole"),
    # Sensors and actuators, by the device's name ({name}).
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)\.albedo$", "basilisk_message", "albedo.Albedo", "{sc}_albedo",
         "albOutMsgs", "albedoAtInstrument",
         docs=_DOCS_ENV),
    # Schema 18 (engine.sensor_models): a GNSS receiver's fix and validity, a fine sun sensor's validity.
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)\.(?:position|velocity)$", "sms_module",
         "sensor_models.GnssReceiverModule", "{sc}_{name}", function="engine.sensor_models", docs=_DOCS_FSW,
         note="the true state plus noise, held between fixes; NaN without a fix"),
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)\.valid$", "sms_module", "", "{sc}_{name}",
         function="engine.sensor_models", docs=_DOCS_FSW,
         note="1 when the GNSS receiver has a fix or the fine sun sensor sees the Sun"),
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)\.accel$", "basilisk_message", "imuSensor.ImuSensor", "{sc}_{name}",
         "sensorOutMsg", "AccelPlatform", docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)\.gyro$", "basilisk_message", "imuSensor.ImuSensor", "{sc}_{name}",
         "sensorOutMsg", "AngVelPlatform", docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)$", "basilisk_message", "", "{sc}_{name}", "", "", docs=_DOCS_FSW,
         note="the module, message and field follow the sensor's kind (SENSOR_KINDS)"),
    Rule(rf"^{_SC}\.actuator\.(?P<name>[^.]+)\.motor_temperature$", "basilisk_message",
         "motorThermal.MotorThermal", "{sc}_{name}_motorThermal", "temperatureOutMsg", "temperature", docs=_DOCS_THERMAL),
    # Environment.
    Rule(rf"^{_SC}\.eclipse\.illumination_factor$", "basilisk_message", "eclipse.Eclipse", "eclipse",
         "eclipseOutMsgs", "shadowFactor", alternate_tags=("combinedEclipse_{sc}",), docs=_DOCS_ENV,
         note="with every tracked body as a shadow: shadows.CombinedEclipse, illuminationFactor; stamped with the "
              "time of the state it read, one step before the tick (audit 2026-12 SIM-06)"),
    Rule(rf"^{_SC}\.atmosphere\.density$", "basilisk_message", "msisAtmosphere.MsisAtmosphere", "msisAtmosphere",
         "envOutMsgs", "neutralDensity",
         alternate_tags=("exponentialAtmosphere", "tabularAtmosphere", "jacchiaRobertsAtmosphere"), docs=_DOCS_ENV,
         note="the module follows space_weather.atmosphere_model: msis, exponential, tabular or jacchia_roberts "
              "(engine.jacchia_roberts, SMS's port of GMAT's)"),
    Rule(rf"^{_SC}\.disturbance\.[a-z_]+$", "sms_module", "disturbance_recorder.DisturbanceRecorder",
         "{sc}Disturbances", function="engine.disturbance_recorder.series", docs=_DOCS_ENV),
    # Power.
    Rule(rf"^{_SC}\.power\.degradation_factor$", "sms_module", "solar_degradation.PanelDegradation",
         "{sc}PanelDegradation", function="engine.solar_degradation", docs=_DOCS_LINK),
    Rule(rf"^{_SC}\.battery_charge$", "basilisk_message", "simpleBattery.SimpleBattery", "{sc}Battery",
         "batPowerOutMsg", "storageLevel", docs=_DOCS_LINK,
         note="storageLevel [W*s] / 3600"),
    Rule(rf"^{_SC}\.battery_net_power$", "basilisk_message", "simpleBattery.SimpleBattery", "{sc}Battery",
         "batPowerOutMsg", "currentNetPower", docs=_DOCS_LINK,
         note="stamped with the time of the state the panels read, one step before the tick (audit 2026-12 SIM-06)"),
    Rule(rf"^{_SC}\.solar_array\.(?P<name>[^.]+)\.(?:deflection|deflection_rate)$", "basilisk_message",
         "spinningBodyOneDOFStateEffector.SpinningBodyOneDOFStateEffector", "{sc}Array_{name}",
         "spinningBodyOutMsg", "theta", docs=_DOCS_LINK,
         note="a state effector of the hub, not a module of the task; theta and thetaDot"),
    Rule(rf"^{_SC}\.solar_array\.(?P<name>[^.]+)\.drive_angle$", "basilisk_message",
         "spinningBodyTwoDOFStateEffector.SpinningBodyTwoDOFStateEffector", "{sc}Array_{name}",
         "spinningBodyOutMsgs[0]", "theta", docs=_DOCS_LINK,
         note="body 1, the drive about the deploy direction (engine.array_drive), wrapped to -180..180 deg"),
    Rule(rf"^{_SC}\.solar_array\.(?P<name>[^.]+)\.sun_angle$", "sms_module", "array_drive.SolarArrayDrive",
         "{sc}ArrayDrive_{name}", function="engine.array_drive", docs=_DOCS_LINK,
         note="the angle between the cell side and the Sun, logged by the drive at each record time"),
    Rule(rf"^{_SC}\.solar_array\.(?P<name>[^.]+)\.drive_elevation$", "sms_module", "array_drive.SolarArrayDrive",
         "{sc}ArrayDrive_{name}", message="elevationRefOutMsg", field="theta", function="engine.array_drive",
         docs=_DOCS_LINK, note="a two-axis drive's tip, the reference of the panel's hinge (decision SAD-9)"),
    Rule(rf"^{_SC}\.slosh\.(?P<name>[^.]+)\.(?:displacement|angles)$", "sms_module", "slosh.SloshLogger",
         "{sc}_sloshLogger", function="engine.slosh", docs=_DOCS_LINK,
         note="reads the state of the mode's state effector ({sc}_slosh_{name}) at the record interval"),
    Rule(rf"^{_SC}\.hinged\.(?P<name>[^.]+)\.(?:angle|rate|motor_torque)$", "basilisk_message",
         "spinningBodyNDOFStateEffector.SpinningBodyNDOFStateEffector", "{sc}Hinged_{first}",
         "spinningBodyOutMsgs", "theta", function="engine.arms.series", docs=_DOCS_ARMS,
         note="one module for each arm, named after its first segment; theta and thetaDot of the segment's joint. The "
              "command is the joint's profile (prescribedRotation1DOF {sc}HingedProfile_{name}), or the target that a "
              "spring pulls it to; the motor's torque is its spring and damper on the difference, and the latch's once "
              "the joint has latched"),
    Rule(rf"^{_SC}\.sliding\.(?P<name>[^.]+)\.(?:extension|speed|motor_force)$", "basilisk_message",
         "linearTranslationNDOFStateEffector.LinearTranslationNDOFStateEffector", "{sc}Sliding_{first}",
         "translatingBodyOutMsgs", "rho", function="engine.arms.series", docs=_DOCS_ARMS,
         note="one module for each boom, named after its first segment; rho and rhoDot of the segment's joint. The "
              "command is the joint's profile (prescribedLinearTranslation {sc}SlidingProfile_{name}), or the target "
              "that a spring pulls it to; the motor's force is its spring and damper on the difference, and the latch's "
              "once the joint has latched"),
    *(Rule(rf"^{_SC}\.{kind.lower()}\.(?P<name>[^.]+)\.(?:joint_force|joint_torque)$", "sms_module",
           "joint_loads.JointLoadsModule", f"{{sc}}{kind}_{{first}}_loads", function="engine.joint_loads.joint_loads",
           docs=_DOCS_ARMS, note="from the motion of the segments over the last dynamics step, less gravity and the load of "
           "a port on them; on the outer part, in the axes of the segment")
      for kind in ("Hinged", "Sliding")),
    *(Rule(rf"^{_SC}\.{kind.lower()}\.(?P<name>[^.]+)\.hold$", "sms_module", "arms.MovePlanModule",
           f"{{sc}}{kind}Plan_{{first}}", message="lockOutMsg / latchedOutMsg", field="effectorLockFlag",
           function="engine.arms", docs=_DOCS_ARMS,
           note="held: the joint is locked until its move (the effector's motorLockInMsg); latched: it has reached its "
                "target and the latch holds it (decision MB-10)") for kind in ("Hinged", "Sliding")),
    *(Rule(rf"^{_SC}\.{kind.lower()}\.(?P<name>[^.]+)\.power$", "basilisk_message", "simpleSolarPanel.SimpleSolarPanel",
           f"{{sc}}{kind}Cells_{{name}}", "nodePowerOutMsg", "netPower", docs=_DOCS_ARMS,
           note="the solar cells on the segment, on its own state; stamped with the time of the state it read, one step "
                "before the tick (audit 2026-12 SIM-06)") for kind in ("Hinged", "Sliding")),
    Rule(rf"^{_SC}\.facet_shadowing\.(?:flow|sun)_shaded_fraction$", "sms_module",
         "facet_shadowing.ShadowedFacetForce", "{sc}Drag / {sc}Srp", function="engine.facet_shadowing",
         docs="docs/user-manual/3d-model.md", note="the facets' area toward the flow or the Sun that the 3D model shades, from the "
         "lit-fraction table; stamped with the time of the state it read"),
    Rule(rf"^{_SC}\.earth_radiation\.flux$", "sms_module", "earth_radiation_pressure.EarthRadiationForce",
         "{sc}EarthRadiationPressure", configured_from=("{sc}EarthRadiation",),
         function="engine.earth_radiation_pressure", docs=_DOCS_ENV,
         note="albedoFlux and irFlux of Basilisk's earthRadiationModel ({sc}EarthRadiation, its "
         "earthRadiationOutMsg), as the force read them: the sum of the patch fluxes; stamped with the time of "
         "the state it read"),
    Rule(rf"^{_SC}\.earth_radiation\.force_N$", "sms_module", "earth_radiation_pressure.EarthRadiationForce",
         "{sc}EarthRadiationPressure", configured_from=("{sc}EarthRadiation",),
         function="engine.earth_radiation_pressure", docs=_DOCS_ENV,
         note="the force it writes into {sc}EarthRadiationPressureForce, inertial frame: the net flux factor "
         "times each flux, along its direction (decision ERP-3)"),
    Rule(rf"^{_SC}\.solar_array\.(?P<name>[^.]+)\.power$", "basilisk_message", "simpleSolarPanel.SimpleSolarPanel",
         "{sc}ArrayPower_{name}", "nodePowerOutMsg", "netPower", docs=_DOCS_LINK,
         note="stamped with the time of the state it read, one step before the tick (audit 2026-12 SIM-06)"),
    Rule(rf"^{_SC}\.shading\.[^.]+(?: [^.]+)?$", "python_post", function="analyses.run_analyses.add_to",
         derived_from=("{sc}.attitude_sigma_BN", "{sc}.position_N"),
         docs=_DOCS_ANALYSES),
    Rule(rf"^{_SC}\.blinding\.[^.]+$", "python_post", function="analyses.run_analyses.add_to",
         derived_from=("{sc}.attitude_sigma_BN", "{sc}.position_N"),
         docs=_DOCS_ANALYSES, note="the Sun and Moon from the run's ephemeris (analyses.blinding)"),
    Rule(rf"^{_SC}\.power\.bus_load$", "basilisk_message", "simplePowerSink.SimplePowerSink", "{sc}BusPowerSink",
         "nodePowerOutMsg", "netPower", function="engine.power_modes", docs="docs/user-manual/budgets.md",
         note="the load of the system mode and the hold power (budgets.run), positive for a load; stamped like "
         "battery_net_power, one step before the tick"),
    Rule(rf"^{_SC}\.power\.mode$", "sms_module", "power_modes.RunPower", function="engine.power_modes",
         docs="docs/user-manual/budgets.md", note="the place of the system mode in budgets.modes, 0 the first"),
    # Orbit control and formations: SpaceMissionStudio's own modules.
    Rule(rf"^{_SC}\.station_keeping\.[a-z_]+$", "sms_module", "orbit_maintenance.StationKeepingController",
         "{sc}StationKeeping", function="engine.orbit_maintenance",
         docs=_DOCS_ORBIT),
    Rule(rf"^{_SC}\.geo_station_keeping\.(?:east_west\.|north_south\.)?[a-z_]+$", "sms_module",
         "geo_station_keeping.GeoStationKeepingController", "{sc}GeoStationKeeping",
         function="engine.geo_station_keeping", docs=_DOCS_ORBIT),
    Rule(rf"^{_SC}\.libration_station_keeping\.[a-z_]+$", "sms_module",
         "libration_station_keeping.LibrationStationKeepingController", "{sc}LibrationStationKeeping",
         function="engine.libration_station_keeping", docs=_DOCS_ORBIT),
    Rule(rf"^{_SC}\.phasing_keeping\.[a-z_]+$", "sms_module", "orbit_maintenance.PhasingKeepingController",
         "{sc}PhasingKeeping", function="engine.orbit_maintenance", alternate_tags=("{sc}FormationControl",),
         docs=_DOCS_ORBIT, note="a mean-element control law: formation_control.FormationControlBridge"),
    Rule(rf"^{_SC}\.constant_thrust\.[a-z_]+$", "sms_module", "orbit_maintenance.ConstantFrameThrustController",
         "{sc}ConstantThrust", function="engine.orbit_maintenance",
         docs=_DOCS_ORBIT),
    Rule(rf"^{_SC}\.finite_burn\.[a-z_]+$", "sms_module", "finite_burn_controller.FiniteBurnController",
         "{sc}FiniteBurn", function="engine.finite_burn_controller", docs=_DOCS_ORBIT,
         note="the Mission Sequence's finite burns (maneuver with burn finite)"),
    Rule(rf"^{_SC}\.roe_formation\.[a-z_]+$", "sms_module", "roe_formation.RoeFormationController",
         "{sc}RoeFormation", function="engine.roe_formation",
         docs=_DOCS_ROE),
    Rule(rf"^{_SC}\.comms_pointing\.[a-z_]+$", "sms_module", "fsw._CommsPointingArbitrator", "{sc}_commsPointing",
         function="engine.fsw", docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.attitude_timeline\.[a-z_]+$", "sms_module", "attitude_timeline.AttitudeTimelineReference",
         "{sc}_attitudeTimeline", function="engine.attitude_timeline", docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.pointing_modes\.[a-z_]+$", "sms_module", "mode_manager.ModeManager", "{sc}_modeManager",
         function="engine.mode_manager", docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.optical_navigation\.[a-z_0-9]+$", "basilisk_message", "relativeODuKF.RelativeODuKF",
         "{sc}RelativeODuKF", "filtDataOutMsg", "state", function="engine.optical_navigation.result_series", docs=_DOCS_FSW,
         note="result_series combines the filter's navStateOutMsg and filtDataOutMsg with pixelLine's opNavOutMsg"),
    Rule(rf"^{_SC}\.landmark_navigation\.[a-z_0-9]+$", "sms_module", "landmark_navigation.LandmarkNavigationFilter",
         "{sc}LandmarkNavFilter", function="engine.landmark_navigation", docs=_DOCS_FSW),
    # Data handling.
    Rule(rf"^{_SC}\.data_handling\.stored$", "basilisk_message", "partitionedStorageUnit.PartitionedStorageUnit",
         "{sc}DataStorage", "storageUnitDataOutMsg", "storedData", docs=_DOCS_LINK),
    Rule(rf"^{_SC}\.data_handling\.[a-z_]+$", "sms_module", "data_handling._DataLedger", "{sc}DataLedger",
         function="engine.data_handling",
         docs=_DOCS_LINK),
    # Ground stations: access, and the link gate's margin.
    Rule(rf"^{_GS}\.access_to_{_SC}\.has_access$", "sms_module", "geodetic_access.GeodeticAccess",
         "geodeticAccess_{gs}", function="engine.geodetic_access", docs=_DOCS_LINK,
         note="1 when the geodetic elevation of groundLocation's r_BL_L is at least the station's mask "
              "(audit 2026-12 SIM-08)"),
    Rule(rf"^{_GS}\.access_to_{_SC}\.(?:slant_range|elevation|azimuth)$", "basilisk_message",
         "groundLocation.GroundLocation", "groundStation_{gs}", "accessOutMsgs", "", docs=_DOCS_LINK,
         note="the field is the series' last part (slantRange; elevation and azimuth made geodetic from r_BL_L); "
              "re-published unchanged by geodeticAccess_{gs}"),
    Rule(rf"^{_GS}\.access_to_{_SC}\.(?:link_margin_db|antenna_off_boresight|link_closed)$", "sms_module",
         "data_handling._DownlinkGate", "{sc}DownlinkGate", function="engine.link_budget",
         docs=_DOCS_LINK, note="with no data handling: computed after the run from the access series"),
    # Links between two terminals (schema 12, decision XL-1): computed after the run from both ends' states;
    # derived_from comes from the scenario's link (_link_sources).
    Rule(r"^link\.(?P<name>[^.]+)\.(?:range|range_rate|light_time|doppler|doppler_rate|in_view|margin|link_closed"
         r"|data_volume|pointing_loss|stored)$", "python_post", function="engine.links.add_to", docs=_DOCS_LINK,
         note="links[{name}]: its two ends' recorded positions and velocities, a ground end's pass, and the "
              "ephemerides of its occulting bodies"),
    # Two spacecraft at their ports (schema 41, decisions MB-13 to MB-18); derived_from: _docking_sources.
    Rule(r"^docking\.(?P<name>[^.]+)\.joined$", "sms_module", "docking.DockingControlModule", "{name}DockingControl",
         message="joinedOutMsg", field="deviceStatus", function="engine.docking", docs=_DOCS_DOCKING,
         note="1 while the ports are joined, 0 before the capture and after the separation"),
    Rule(r"^docking\.(?P<name>[^.]+)\.(?:gap|misalignment)$", "python_post", function="engine.docking.series",
         docs=_DOCS_DOCKING, note="from port to port, and the angle to the joined attitude"),
    Rule(r"^docking\.(?P<name>[^.]+)\.(?:force|torque)$", "basilisk_message",
         "constraintDynamicEffector.ConstraintDynamicEffector", "{name}DockingPort", "constraintElements",
         "Fc_N", function="engine.docking.series", docs=_DOCS_DOCKING,
         note="the size of the load that the joined ports carry; the torque (L2_B2) is taken at the port"),
    Rule(r"^docking\.(?P<name>[^.]+)\.approach_(?:force|delta_v)$", "sms_module", "approach.ApproachThrustModule",
         "{name}ApproachThrust", message="forceOutMsg", field="forceRequestInertial",
         function="engine.approach", docs=_DOCS_DOCKING,
         note="the size of the force of Basilisk's inertialCartFeedback after its limit; the velocity change is its "
              "integral over the mass"),
    Rule(r"^docking\.(?P<name>[^.]+)\.approach_error$", "sms_module", "approach.ApproachGuidanceModule",
         "{name}ApproachGuidance", message="refOutMsg", field="r_RN_N", function="engine.approach", docs=_DOCS_DOCKING,
         note="from the body origin of the spacecraft to where the path has it; 0 before the approach starts"),
    Rule(r"^docking\.(?P<name>[^.]+)\.approach_propellant$", "python_post", function="engine.approach.propellant_kg",
         docs=_DOCS_DOCKING, note="the rocket equation with the velocity change, the mass and approach.isp_s"),
)

#: The module, message and field of a sensor series by the sensor's kind.
SENSOR_KINDS = {
    "star_tracker": ("starTracker.StarTracker", "sensorOutMsg", "qInrtl2Case"),
    "coarse_sun_sensor": ("coarseSunSensor.CoarseSunSensor", "cssDataOutMsg", "OutputData"),
    "magnetometer": ("magnetometer.Magnetometer", "tamDataOutMsg", "tam_S"),
    "thermal": ("sensorThermal.SensorThermal", "temperatureOutMsg", "temperature"),
    "fine_sun_sensor": ("sensor_models.FineSunSensorModule", "", "alpha, beta"),  # an SMS module (schema 18)
}
#: Sensor kinds whose series an SMS module logs (engine.sensor_models), not a Basilisk message.
SMS_MODULE_SENSOR_KINDS = ("fine_sun_sensor",)

_ACCESS_FIELDS = {"has_access": "hasAccess", "slant_range": "slantRange", "elevation": "elevation",
                  "azimuth": "azimuth"}


def _sensor_kind(scenario, spacecraft: str, sensor: str) -> str:
    for sc in getattr(scenario, "spacecraft", ()) or ():
        if sc.name == spacecraft:
            for found in sc.sensors or ():
                if getattr(found, "name", None) == sensor:
                    return getattr(found, "kind", "") or getattr(found, "type", "")
    return ""


def _spacecraft_names(scenario) -> list[str]:
    return [sc.name for sc in getattr(scenario, "spacecraft", ()) or ()]


def _named_path(path: str, scenario) -> str:
    """``path`` with each spacecraft and ground station index as its name,
    as the scenario names them (``spacecraft[0].dry_mass_kg`` gives
    ``spacecraft[sat-1].dry_mass_kg``); an index out of range stays."""
    names = {"spacecraft": _spacecraft_names(scenario),
             "ground_stations": [gs.name for gs in getattr(scenario, "ground_stations", ()) or ()]}

    def name_of(match: re.Match) -> str:
        found = names[match.group(1)]
        index = int(match.group(2))
        return f"{match.group(1)}[{found[index]}]" if index < len(found) else match.group(0)

    return re.sub(r"\b(spacecraft|ground_stations)\[(\d+)\]", name_of, path)


def _entry_refs(entry, scenario) -> list[Ref]:
    """The refs of one journal entry: each field path of a ``FIELD``
    entry (the paths before the note, decision TR-90), the parameter of a
    ``PARAMETER`` entry; none for a default."""
    detail = entry.detail.split(" (", 1)[0].strip()
    if not detail:
        return []
    if entry.source == build_journal.FIELD:
        return [Ref("field", _named_path(path.strip(), scenario)) for path in detail.split(", ") if path.strip()]
    if entry.source == build_journal.PARAMETER:
        return [Ref("parameter", detail)]
    return []


_INDEXES: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()


def _index(journal) -> tuple[dict, set]:
    """The entries of ``journal`` by tag, and the tags without a class (a
    tag given as text), made once per journal and its length: a run has
    thousands of entries and hundreds of series."""
    found = _INDEXES.get(journal)
    if found is None or found[0] != len(journal):
        by_tag: dict[str, list] = {}
        for entry in journal.entries:
            by_tag.setdefault(entry.module, []).append(entry)
        textless = {tag for tag, entries in by_tag.items() if not entries[0].module_class}
        found = (len(journal), by_tag, textless)
        _INDEXES[journal] = found
    return found[1], found[2]


def _entries_of(journal, tag: str) -> list:
    """The entries of the module ``tag`` (none without a journal)."""
    if journal is None or not journal.enabled:
        return []
    return _index(journal)[0].get(tag, [])


def _parts(journal, tag: str) -> list[str]:
    """The tags that are parts of the module ``tag``: an object without a
    ModelTag of its own (a gravity body ``gravBody.<name>``) that an entry
    of ``tag`` names as its value."""
    known = _index(journal)[1]
    found: list[str] = []
    for entry in _entries_of(journal, tag):
        values = entry.value if isinstance(entry.value, list) else [entry.value]
        found += [value for value in values if isinstance(value, str) and value in known and value != tag]
    return list(dict.fromkeys(found))


def configured_by(journal, tags, scenario=None, spacecraft: str = "", station: str = "") -> tuple[Ref, ...]:
    """The scenario fields and parameters that configure the modules
    ``tags``, from the build journal (slice TR-R2-21, decision TR-99): the
    sources of the ``FIELD`` and ``PARAMETER`` entries of each tag and of
    its parts (:func:`_parts`), in the order of the build, each once; a
    path inside another path of the list is left out. A tag
    ``"tag/attribute"`` takes only that attribute's entries. A shared
    module (``engine.pipeline.owner_of``) leaves out the paths that name a
    spacecraft other than ``spacecraft``; any module leaves out the paths
    that name a ground station other than ``station`` (when given).
    Without a journal, or with :data:`engine.build_journal.OFF`: none."""
    from . import pipeline

    if journal is None or not journal.enabled:
        return ()
    names = _spacecraft_names(scenario)
    stations = [gs.name for gs in getattr(scenario, "ground_stations", ()) or ()]
    refs: list[Ref] = []
    for spec in tags:
        tag, _, attribute = spec.partition("/")
        entries = [entry for entry in _entries_of(journal, tag) if not attribute or entry.attribute == attribute]
        if not attribute:
            for part in _parts(journal, tag):
                entries += _entries_of(journal, part)
        shared = spacecraft and pipeline.owner_of(tag, names)["shared"]
        for entry in entries:
            found = _entry_refs(entry, scenario)
            if shared:
                found = [ref for ref in found if not _names_other(ref.name, "spacecraft", spacecraft, names)]
            if station:
                found = [ref for ref in found if not _names_other(ref.name, "ground_stations", station, stations)]
            refs += found
    refs = list(dict.fromkeys(refs))
    fields = {ref.name for ref in refs if ref.kind == "field"}
    return tuple(ref for ref in refs if ref.kind != "field" or not _under_any(ref.name, fields))


def _under_any(path: str, paths: set[str]) -> bool:
    """True when ``path`` is inside another path of ``paths``
    (``gravity.third_body_perturbers[0]`` inside
    ``gravity.third_body_perturbers``)."""
    return any(path != other and path.startswith(other) and path[len(other)] in ".[" for other in paths)


def _names_other(path: str, record: str, name: str, names: list[str]) -> bool:
    """True when ``path`` names an item of the list ``record``
    (``spacecraft``, ``ground_stations``) of ``names`` other than ``name``."""
    return any(other != name and f"{record}[{other}]" in path for other in names)


def _journal_tags(rule: Rule, journal, fill, task: str) -> tuple[str, ...]:
    """The journal tags that configure the series of ``rule``: its module
    (or the first alternate tag with entries), the tags it names, and its
    task when the journal has the task."""
    tags: list[str] = []
    if rule.model_tag:
        tag = fill(rule.model_tag)
        if journal is not None and not _entries_of(journal, tag):
            tag = next((fill(other) for other in rule.alternate_tags if _entries_of(journal, fill(other))), tag)
        tags.append(tag)
    tags += [fill(spec) for spec in rule.configured_from]
    if task and _entries_of(journal, task):
        tags.append(task)
    return tuple(tags)


def _link_sources(scenario, link_name: str) -> tuple[str, ...]:
    """The series that the link ``link_name`` of ``scenario`` is computed
    from (``engine.links.link_series``); empty without the scenario."""
    link = next((item for item in getattr(scenario, "links", None) or [] if item.name == link_name), None)
    if link is None:
        return ()
    spacecraft = {sc.name for sc in scenario.spacecraft}
    owner = link.transmitter if link.transmitter in spacecraft else link.receiver
    sources: list[str] = []
    for end in (link.transmitter, link.receiver):
        if end in spacecraft:
            sources += [f"{end}.position_N", f"{end}.velocity_N"]
        else:
            sources += [f"{end}.station.position_N", f"{end}.access_to_{owner}.has_access"]
    sources += [f"ephemeris.{body}.position_N" for body in link.occulting_bodies]
    for end in link.antenna_ends:  # a body-fixed antenna turns with its spacecraft (decision XL-7)
        sources.append(f"{link.transmitter if end == 'tx' else link.receiver}.attitude_sigma_BN")
    if link.forward_from is not None:  # store-and-forward: the data it relays (decision XL-8)
        sources.append(f"link.{link.forward_from}.data_volume")
    return tuple(sources)


def _docking_sources(scenario, name: str, leaf: str) -> tuple[str, ...]:
    """The series that the gap and the angle of the docking ``name`` are
    computed from (``engine.docking.series``); empty without the scenario."""
    found = next((item for item in getattr(scenario, "dockings", None) or [] if item.name == name), None)
    if found is None:
        return ()
    if leaf == "approach_propellant":
        return (f"docking.{name}.approach_delta_v",)
    return (*(f"{craft}.{leaf}" for craft in (found.spacecraft_1, found.spacecraft_2)
              for leaf in ("position_N", "attitude_sigma_BN")), *_joints_to(scenario, found))


def _joints_to(scenario, docking) -> list[str]:
    """The series of the joints that move port 1, if an arm or a boom has it."""
    from . import arms

    if not docking.port_1_segment:
        return []
    config = next(sc for sc in scenario.spacecraft if sc.name == docking.spacecraft_1)
    place = arms.find(config, docking.port_1_segment)
    kind, leaf = ("hinged", "angle") if arms.is_hinged(place.segment) else ("sliding", "extension")
    return [f"{config.name}.{kind}.{segment.name}.{leaf}" for segment in place.chain[:place.index + 1]]


def _own_chain(rule: Rule, scenario, spacecraft: str) -> Rule:
    """The rule of the control torque with the module of the spacecraft's
    own flight software chain that writes it, if one does (slice SW-22)."""
    config = next((sc for sc in getattr(scenario, "spacecraft", []) if sc.name == spacecraft), None)
    label = torque_label(getattr(config, "flight_software", None))
    if not label:
        return rule
    kind = label.split("_")[0]
    return replace(rule, model_tag=f"{{sc}}_{label}", module_class=f"{kind}.{kind}Config",
                   note="the last controller or filter of the spacecraft's flight software chain (engine.fsw_chain)")


def _first_segment(scenario, spacecraft: str, segment: str, series: str) -> str:
    """The first segment of the arm or boom that ``segment`` belongs to:
    its module is named after it (``engine.arms``)."""
    from . import arms

    field_name = next(field for field, kind in arms.KINDS if f".{kind}." in series)
    for sc in getattr(scenario, "spacecraft", None) or []:
        if sc.name == spacecraft:
            for chain in arms.chains_of(sc, field_name):
                if any(part.name == segment for part in chain):
                    return chain[0].name
    return segment


def lineage_of(name: str, scenario=None, units: str = "", frame: str = "", journal=None,
               task: str = "") -> SeriesLineage | None:
    """The lineage of the series ``name``, or None when no rule matches.
    ``scenario`` gives the recorder's interval and a sensor's kind;
    ``journal`` (``engine.build_journal.BuildJournal``) the fields and
    parameters that configure it, with ``task`` the module's task; without
    a journal ``configured_by`` is empty."""
    for rule in RULES:
        match = rule.regex.match(name)
        if match is None:
            continue
        groups = {key: value for key, value in match.groupdict().items() if value is not None}
        if name.endswith(".control_torque"):
            rule = _own_chain(rule, scenario, groups.get("sc", ""))
        if "{first}" in rule.model_tag:
            groups["first"] = _first_segment(scenario, groups["sc"], groups["name"], name)
        central = getattr(getattr(scenario, "gravity", None), "central_body", "") or ""
        fill = lambda text: text.format(central=central, **groups)  # noqa: E731
        module_class, message, field_name = rule.module_class, rule.message, rule.field
        producer, function = rule.producer, rule.function
        if rule.pattern.endswith(r"\.sensor\.(?P<name>[^.]+)$"):
            kind = _sensor_kind(scenario, groups.get("sc", ""), groups.get("name", ""))
            found = SENSOR_KINDS.get(kind)
            if found is not None:
                module_class, message, field_name = found
            if kind in SMS_MODULE_SENSOR_KINDS:
                producer, function = "sms_module", "engine.sensor_models"
        if ".access_to_" in name and rule.producer == "basilisk_message":
            field_name = _ACCESS_FIELDS[name.rsplit(".", 1)[1]]
        refs = configured_by(journal, _journal_tags(rule, journal, fill, task), scenario, groups.get("sc", ""),
                             groups.get("gs", ""))
        interval = None
        if producer == "basilisk_message" and scenario is not None:
            interval = float(scenario.sim_settings.record_interval_s or 0.0)  # [s]
        derived = tuple(fill(d) for d in rule.derived_from)
        if name.startswith("link.") and rule.function == "engine.links.add_to":
            derived = _link_sources(scenario, groups.get("name", ""))
        if name.startswith("docking.") and producer == "python_post":
            derived = _docking_sources(scenario, groups.get("name", ""), name.rsplit(".", 1)[1])
        return SeriesLineage(producer, module_class, fill(rule.model_tag), message, field_name,
                             recorder_interval_s=interval, frame=frame, units=units, configured_by=refs,
                             derived_from=derived,
                             function=("spacemissionstudio." + function) if function else "",
                             docs=rule.docs, note=rule.note)
    return None


def for_result(result, scenario=None, snapshot: dict | None = None, journal=None) -> dict[str, SeriesLineage]:
    """The lineage of every series of ``result`` that a rule matches, with
    the task and priority from the connection graph's ``snapshot``
    (:func:`engine.pipeline.snapshot`) when given, and ``configured_by``
    from the build ``journal`` when given."""
    from . import frames

    series_frames = frames.series_frames(result.series,
                                         frames.body_equator_spacecraft(scenario) if scenario is not None else ())
    modules = (snapshot or {}).get("modules", {})
    out = {}
    for name, series in result.series.items():
        units, frame = getattr(series, "units", "") or "", series_frames.get(name, "")
        found = lineage_of(name, scenario, units, frame, journal)
        if found is None:
            continue
        module = modules.get(found.model_tag)
        if module is not None:
            if _entries_of(journal, module["task"]):
                found = lineage_of(name, scenario, units, frame, journal, module["task"])
            found = replace(found, task=module["task"], priority=module["priority"],
                            task_period_s=module["task_period_s"])
        out[name] = found
    return out
