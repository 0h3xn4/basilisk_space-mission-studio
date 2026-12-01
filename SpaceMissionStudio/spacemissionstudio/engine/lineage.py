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
slices TR-R1a-03 to TR-R1a-07, decisions TR-14 to TR-17): what made each
series of a run.

A :class:`SeriesLineage` says who produced a series:

- ``basilisk_message``: a Basilisk module wrote a message, and a recorder
  kept one field of it (kind C of the design);
- ``python_post``: SpaceMissionStudio computed the series in Python after
  the run, from other series (kind D);
- ``sms_module``: one of SpaceMissionStudio's own Python modules in the
  simulation logged it (kind E).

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

No Basilisk, no GUI.
"""

from __future__ import annotations

import re
import dataclasses
from dataclasses import dataclass, replace

from .trace import Ref

PRODUCERS = ("basilisk_message", "python_post", "sms_module")

_HUB = "spacecraft.Spacecraft"
_DOCS_RESULTS = "docs/models/reading-results.md"
_DOCS_DYNAMICS = "docs/models/dynamics-run-control.md"
_DOCS_ENV = "docs/models/environment-and-data.md"
_DOCS_LINK = "docs/models/link-data-and-power.md"
_DOCS_FSW = "docs/models/flight-software-and-navigation.md"
_DOCS_ORBIT = "docs/models/orbit-control.md"
_DOCS_ROE = "docs/models/roe-formation.md"
_DOCS_THERMAL = "docs/models/thermal.md"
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

    def to_dict(self) -> dict:
        return {"producer": self.producer, "module_class": self.module_class, "model_tag": self.model_tag,
                "message": self.message, "field": self.field, "task": self.task, "priority": self.priority,
                "task_period_s": self.task_period_s, "recorder_interval_s": self.recorder_interval_s,
                "frame": self.frame, "units": self.units,
                "configured_by": [ref.to_dict() for ref in self.configured_by],
                "derived_from": list(self.derived_from), "function": self.function, "docs": self.docs,
                "note": self.note}

    @classmethod
    def from_dict(cls, data: dict) -> SeriesLineage:
        return cls(data["producer"], data.get("module_class", ""), data.get("model_tag", ""),
                   data.get("message", ""), data.get("field", ""), data.get("task", ""), data.get("priority"),
                   data.get("task_period_s"), data.get("recorder_interval_s"), data.get("frame", ""),
                   data.get("units", ""), tuple(Ref.from_dict(r) for r in data.get("configured_by", ())),
                   tuple(data.get("derived_from", ())), data.get("function", ""), data.get("docs", ""),
                   data.get("note", ""))


@dataclass(frozen=True)
class Rule:
    """The lineage of one series family. ``pattern`` matches the series'
    name with the groups ``sc`` (spacecraft), ``gs`` (ground station) and
    ``name`` (a device); the texts below may use them as ``{sc}``, ``{gs}``
    and ``{name}``. ``fields`` are scenario paths, ``parameters`` registry
    names."""

    pattern: str
    producer: str
    module_class: str = ""
    model_tag: str = ""
    message: str = ""
    field: str = ""
    fields: tuple[str, ...] = ()
    parameters: tuple[str, ...] = ()
    derived_from: tuple[str, ...] = ()
    function: str = ""
    docs: str = ""
    note: str = ""
    regex: re.Pattern = dataclasses.field(init=False, repr=False, compare=False)

    def __post_init__(self):
        object.__setattr__(self, "regex", re.compile(self.pattern))


_SC = r"(?P<sc>.+?)"
_GS = r"(?P<gs>.+?)"
_ORBIT = ("spacecraft[{sc}].orbit", "gravity.central_body", "gravity.central_body_degree",
          "gravity.third_body_perturbers", "sim_settings.integrator", "sim_settings.dynamics_task_rate_s",
          "spacecraft[{sc}].dry_mass_kg", "spacecraft[{sc}].enable_drag", "spacecraft[{sc}].enable_srp")
_ATTITUDE = ("spacecraft[{sc}].inertia_kg_m2", "spacecraft[{sc}].sigma_bn_init",
             "spacecraft[{sc}].omega_bn_b_init_rad_s", "spacecraft[{sc}].fsw_mode", "spacecraft[{sc}].actuators")
_INTEGRATOR = ("dynamics.integrator_relative_tolerance", "dynamics.integrator_absolute_tolerance")
_OSC = "engine.service._osculating_elements"
_MEAN = "engine.service._mean_elements"


def _elements(kind: str, function: str, note: str) -> list[Rule]:
    return [Rule(rf"^{_SC}\.{kind}\.(?:semi_major_axis|eccentricity|inclination|raan|arg_periapsis|true_anomaly)$",
                 "python_post", derived_from=("{sc}.position_N", "{sc}.velocity_N"), function=function,
                 fields=("gravity.central_body",), docs=_DOCS_RESULTS, note=note)]


RULES: tuple[Rule, ...] = (
    # The bodies' ephemerides (first: their names hold dots, as a spacecraft's series).
    Rule(r"^ephemeris\.(?P<name>[^.]+)\.position_N$", "basilisk_message", "spiceInterface.SpiceInterface",
         "SpiceInterfaceData", "planetStateOutMsgs", "PositionVector",
         fields=("gravity.central_body", "gravity.third_body_perturbers", "epoch_utc"), docs=_DOCS_ENV),
    Rule(r"^ephemeris\.(?P<name>[^.]+)\.dcm_PN$", "basilisk_message", "spiceInterface.SpiceInterface",
         "SpiceInterfaceData", "planetStateOutMsgs", "J20002Pfix", fields=("gravity.central_body",),
         docs=_DOCS_ENV),
    # The spacecraft hub: its state message.
    Rule(rf"^{_SC}\.position_N$", "basilisk_message", _HUB, "{sc}", "scStateOutMsg", "r_BN_N", fields=_ORBIT,
         parameters=_INTEGRATOR, docs=_DOCS_DYNAMICS),
    Rule(rf"^{_SC}\.velocity_N$", "basilisk_message", _HUB, "{sc}", "scStateOutMsg", "v_BN_N", fields=_ORBIT,
         parameters=_INTEGRATOR, docs=_DOCS_DYNAMICS),
    *_elements("orbit_elements", _OSC, "osculating elements of the recorded state, about the central body"),
    *_elements("orbit_elements_mean", _MEAN, "first-order J2 mean elements of the osculating elements"),
    Rule(rf"^{_SC}\.position_P$", "python_post", derived_from=("{sc}.position_N",),
         function="engine.service._add_small_body_results", fields=("gravity.polyhedral_gravity",),
         docs=_DOCS_DYNAMICS, note="the position in the small body's fixed frame"),
    Rule(rf"^{_SC}\.small_body\.distance$", "python_post", derived_from=("{sc}.position_P",),
         function="engine.service._add_small_body_results", docs=_DOCS_DYNAMICS),
    # Attitude: the true navigation message when there is a navigation module, else the hub.
    Rule(rf"^{_SC}\.attitude_sigma_BN$", "basilisk_message", "simpleNav.SimpleNav", "{sc}_simpleNav", "attOutMsg",
         "sigma_BN", fields=_ATTITUDE, docs=_DOCS_FSW,
         note="without a navigation module: the hub's scStateOutMsg.sigma_BN"),
    Rule(rf"^{_SC}\.body_rate_omega_BN_B$", "basilisk_message", "simpleNav.SimpleNav", "{sc}_simpleNav",
         "attOutMsg", "omega_BN_B", fields=_ATTITUDE, docs=_DOCS_FSW,
         note="without a navigation module: the hub's scStateOutMsg.omega_BN_B"),
    Rule(rf"^{_SC}\.sun_heading_body$", "basilisk_message", "simpleNav.SimpleNav", "{sc}_simpleNav", "attOutMsg",
         "vehSunPntBdy", fields=_ATTITUDE, docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.sun_heading_body_estimated$", "basilisk_message", "cssWlsEst.CSSWlsEstConfig", "{sc}_cssWlsEst",
         "navStateOutMsg", "vehSunPntBdy", fields=("spacecraft[{sc}].sensors",), docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.navigation_error\.(?:attitude|rate|sun_heading|position|velocity)$", "python_post",
         derived_from=("{sc}.attitude_sigma_BN",), function="engine.service._navigation_error_series",
         fields=("spacecraft[{sc}].navigation_error",), docs=_DOCS_FSW,
         note="the navigation module's output less the true state"),
    Rule(rf"^{_SC}\.control_torque$", "basilisk_message", "mrpFeedback.mrpFeedbackConfig", "{sc}_mrpFeedback",
         "cmdTorqueOutMsg", "torqueRequestBody", fields=("spacecraft[{sc}].control_params",
                                                          "spacecraft[{sc}].inertia_kg_m2"), docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.rw_speeds$", "basilisk_message", "reactionWheelStateEffector.ReactionWheelStateEffector",
         "{sc}_reactionWheels", "rwSpeedOutMsg", "wheelSpeeds", fields=("spacecraft[{sc}].actuators",),
         docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.thruster_on_time$", "basilisk_message", "thrFiringSchmitt.thrFiringSchmittConfig",
         "{sc}_thrFiringSchmitt", "onTimeOutMsg", "OnTimeRequest", fields=("spacecraft[{sc}].actuators",),
         docs=_DOCS_FSW, note="momentum dumping: thrMomentumDumping writes the on-times"),
    Rule(rf"^{_SC}\.fuel_mass_remaining$", "basilisk_message", "fuelTank.FuelTank", "{sc}_fuelTank",
         "fuelTankOutMsg", "fuelMass", fields=("spacecraft[{sc}].fuel_tank",), docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.mtb_dipole_commanded$", "basilisk_message", "mtbMomentumManagement.mtbMomentumManagementConfig",
         "{sc}_mtbMomentumManagement", "mtbCmdOutMsg", "mtbDipoleCmds",
         fields=("spacecraft[{sc}].magnetic_momentum_management", "spacecraft[{sc}].actuators"), docs=_DOCS_FSW),
    # Sensors and actuators, by the device's name ({name}).
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)\.albedo$", "basilisk_message", "albedo.Albedo", "{sc}_albedo",
         "albOutMsgs", "albedoAtInstrument", fields=("gravity.albedo", "spacecraft[{sc}].sensors"),
         docs=_DOCS_ENV),
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)\.accel$", "basilisk_message", "imuSensor.ImuSensor", "{sc}_{name}",
         "sensorOutMsg", "AccelPlatform", fields=("spacecraft[{sc}].sensors",), docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)\.gyro$", "basilisk_message", "imuSensor.ImuSensor", "{sc}_{name}",
         "sensorOutMsg", "AngVelPlatform", fields=("spacecraft[{sc}].sensors",), docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.sensor\.(?P<name>[^.]+)$", "basilisk_message", "", "{sc}_{name}", "", "",
         fields=("spacecraft[{sc}].sensors",), docs=_DOCS_FSW,
         note="the module, message and field follow the sensor's kind (SENSOR_KINDS)"),
    Rule(rf"^{_SC}\.actuator\.(?P<name>[^.]+)\.motor_temperature$", "basilisk_message",
         "motorThermal.MotorThermal", "{sc}_{name}_motorThermal", "temperatureOutMsg", "temperature",
         fields=("spacecraft[{sc}].actuators",), docs=_DOCS_THERMAL),
    # Environment.
    Rule(rf"^{_SC}\.eclipse\.illumination_factor$", "basilisk_message", "eclipse.Eclipse", "eclipse",
         "eclipseOutMsgs", "shadowFactor", fields=("gravity.central_body", "gravity.third_body_perturbers"),
         parameters=("dynamics.shadowing_bodies",), docs=_DOCS_ENV,
         note="with every tracked body as a shadow: shadows.CombinedEclipse, illuminationFactor"),
    Rule(rf"^{_SC}\.atmosphere\.density$", "basilisk_message", "msisAtmosphere.MsisAtmosphere", "msisAtmosphere",
         "envOutMsgs", "neutralDensity", fields=("space_weather.atmosphere_model", "space_weather.source",
                                                  "space_weather.forecast_percentile", "spacecraft[{sc}].enable_drag"),
         docs=_DOCS_ENV, note="the module follows space_weather.atmosphere_model: msis, exponential or tabular"),
    Rule(rf"^{_SC}\.disturbance\.[a-z_]+$", "sms_module", "disturbance_recorder.DisturbanceRecorder",
         "{sc}Disturbances", function="engine.disturbance_recorder.series",
         fields=("spacecraft[{sc}].enable_drag", "spacecraft[{sc}].enable_srp",
                 "spacecraft[{sc}].enable_gravity_gradient", "spacecraft[{sc}].facets"), docs=_DOCS_ENV),
    # Power.
    Rule(rf"^{_SC}\.power\.degradation_factor$", "sms_module", "solar_degradation.PanelDegradation",
         "{sc}PanelDegradation", function="engine.solar_degradation", fields=("spacecraft[{sc}].power",),
         parameters=("power.degradation",), docs=_DOCS_LINK),
    Rule(rf"^{_SC}\.battery_charge$", "basilisk_message", "simpleBattery.SimpleBattery", "{sc}Battery",
         "batPowerOutMsg", "storageLevel", fields=("spacecraft[{sc}].power",), docs=_DOCS_LINK,
         note="storageLevel [W*s] / 3600"),
    Rule(rf"^{_SC}\.battery_net_power$", "basilisk_message", "simpleBattery.SimpleBattery", "{sc}Battery",
         "batPowerOutMsg", "currentNetPower", fields=("spacecraft[{sc}].power",), docs=_DOCS_LINK),
    Rule(rf"^{_SC}\.solar_array\.(?P<name>[^.]+)\.(?:deflection|deflection_rate)$", "basilisk_message",
         "spinningBodyOneDOFStateEffector.SpinningBodyOneDOFStateEffector", "{sc}Array_{name}",
         "spinningBodyOutMsg", "theta", fields=("spacecraft[{sc}].solar_arrays",), docs=_DOCS_LINK,
         note="a state effector of the hub, not a module of the task; theta and thetaDot"),
    Rule(rf"^{_SC}\.solar_array\.(?P<name>[^.]+)\.power$", "basilisk_message", "simpleSolarPanel.SimpleSolarPanel",
         "{sc}ArrayPower_{name}", "nodePowerOutMsg", "netPower", fields=("spacecraft[{sc}].solar_arrays",),
         docs=_DOCS_LINK),
    Rule(rf"^{_SC}\.shading\.[^.]+(?: [^.]+)?$", "python_post", function="analyses.run_analyses.add_to",
         derived_from=("{sc}.attitude_sigma_BN", "{sc}.position_N"), fields=("spacecraft[{sc}].model_analyses",),
         docs=_DOCS_ANALYSES),
    # Orbit control and formations: SpaceMissionStudio's own modules.
    Rule(rf"^{_SC}\.station_keeping\.[a-z_]+$", "sms_module", "orbit_maintenance.StationKeepingController",
         "{sc}StationKeeping", function="engine.orbit_maintenance", fields=("spacecraft[{sc}].station_keeping",),
         docs=_DOCS_ORBIT),
    Rule(rf"^{_SC}\.geo_station_keeping\.(?:east_west\.|north_south\.)?[a-z_]+$", "sms_module",
         "geo_station_keeping.GeoStationKeepingController", "{sc}GeoStationKeeping",
         function="engine.geo_station_keeping", fields=("spacecraft[{sc}].geo_station_keeping",), docs=_DOCS_ORBIT),
    Rule(rf"^{_SC}\.phasing_keeping\.[a-z_]+$", "sms_module", "orbit_maintenance.PhasingKeepingController",
         "{sc}PhasingKeeping", function="engine.orbit_maintenance", fields=("spacecraft[{sc}].phasing_keeping",),
         docs=_DOCS_ORBIT),
    Rule(rf"^{_SC}\.constant_thrust\.[a-z_]+$", "sms_module", "orbit_maintenance.ConstantFrameThrustController",
         "{sc}ConstantThrust", function="engine.orbit_maintenance", fields=("spacecraft[{sc}].constant_thrust",),
         docs=_DOCS_ORBIT),
    Rule(rf"^{_SC}\.roe_formation\.[a-z_]+$", "sms_module", "roe_formation.RoeFormationController",
         "{sc}RoeFormation", function="engine.roe_formation", fields=("spacecraft[{sc}].roe_formation",),
         docs=_DOCS_ROE),
    Rule(rf"^{_SC}\.comms_pointing\.[a-z_]+$", "sms_module", "fsw._CommsPointingArbitrator", "{sc}_commsPointing",
         function="engine.fsw", fields=("spacecraft[{sc}].comms_pointing",), docs=_DOCS_FSW),
    Rule(rf"^{_SC}\.optical_navigation\.[a-z_0-9]+$", "basilisk_message", "relativeODuKF.RelativeODuKF",
         "{sc}RelativeODuKF", "filtDataOutMsg", "state", function="engine.optical_navigation.result_series",
         fields=("spacecraft[{sc}].optical_navigation",), docs=_DOCS_FSW,
         note="result_series combines the filter's navStateOutMsg and filtDataOutMsg with pixelLine's opNavOutMsg"),
    Rule(rf"^{_SC}\.landmark_navigation\.[a-z_0-9]+$", "sms_module", "landmark_navigation.LandmarkNavigationFilter",
         "{sc}LandmarkNavFilter", function="engine.landmark_navigation",
         fields=("spacecraft[{sc}].landmark_navigation",), docs=_DOCS_FSW),
    # Data handling.
    Rule(rf"^{_SC}\.data_handling\.stored$", "basilisk_message", "partitionedStorageUnit.PartitionedStorageUnit",
         "{sc}DataStorage", "storageUnitDataOutMsg", "storedData",
         fields=("spacecraft[{sc}].data_handling",), docs=_DOCS_LINK),
    Rule(rf"^{_SC}\.data_handling\.[a-z_]+$", "sms_module", "data_handling._DataLedger", "{sc}DataLedger",
         function="engine.data_handling", fields=("spacecraft[{sc}].data_handling", "spacecraft[{sc}].rf_link"),
         docs=_DOCS_LINK),
    # Ground stations: access, and the link gate's margin.
    Rule(rf"^{_GS}\.access_to_{_SC}\.(?:has_access|slant_range|elevation|azimuth)$", "basilisk_message",
         "groundLocation.GroundLocation", "groundStation_{gs}", "accessOutMsgs", "",
         fields=("ground_stations[{gs}].latitude_deg", "ground_stations[{gs}].longitude_deg",
                 "ground_stations[{gs}].altitude_m", "ground_stations[{gs}].min_elevation_deg"), docs=_DOCS_LINK,
         note="the field is the series' last part (hasAccess, slantRange, elevation, azimuth)"),
    Rule(rf"^{_GS}\.access_to_{_SC}\.(?:link_margin_db|antenna_off_boresight|link_closed)$", "sms_module",
         "data_handling._DownlinkGate", "{sc}DownlinkGate", function="engine.link_budget",
         fields=("spacecraft[{sc}].rf_link", "ground_stations[{gs}].rx_antenna_gain_dbi",
                 "ground_stations[{gs}].system_noise_temp_k"), parameters=("link.atmospheric_loss",),
         docs=_DOCS_LINK, note="with no data handling: computed after the run from the access series"),
)

#: The module, message and field of a sensor series by the sensor's kind.
SENSOR_KINDS = {
    "star_tracker": ("starTracker.StarTracker", "sensorOutMsg", "qInrtl2Case"),
    "coarse_sun_sensor": ("coarseSunSensor.CoarseSunSensor", "cssDataOutMsg", "OutputData"),
    "magnetometer": ("magnetometer.Magnetometer", "tamDataOutMsg", "tam_S"),
    "thermal": ("sensorThermal.SensorThermal", "temperatureOutMsg", "temperature"),
}

_ACCESS_FIELDS = {"has_access": "hasAccess", "slant_range": "slantRange", "elevation": "elevation",
                  "azimuth": "azimuth"}


def _sensor_kind(scenario, spacecraft: str, sensor: str) -> str:
    for sc in getattr(scenario, "spacecraft", ()) or ():
        if sc.name == spacecraft:
            for found in sc.sensors or ():
                if getattr(found, "name", None) == sensor:
                    return getattr(found, "kind", "") or getattr(found, "type", "")
    return ""


def lineage_of(name: str, scenario=None, units: str = "", frame: str = "") -> SeriesLineage | None:
    """The lineage of the series ``name``, or None when no rule matches.
    ``scenario`` gives the recorder's interval and a sensor's kind."""
    for rule in RULES:
        match = rule.regex.match(name)
        if match is None:
            continue
        groups = {key: value for key, value in match.groupdict().items() if value is not None}
        fill = lambda text: text.format(**groups)  # noqa: E731
        module_class, message, field_name = rule.module_class, rule.message, rule.field
        if rule.pattern.endswith(r"\.sensor\.(?P<name>[^.]+)$"):
            found = SENSOR_KINDS.get(_sensor_kind(scenario, groups.get("sc", ""), groups.get("name", "")))
            if found is not None:
                module_class, message, field_name = found
        if ".access_to_" in name and rule.producer == "basilisk_message":
            field_name = _ACCESS_FIELDS[name.rsplit(".", 1)[1]]
        refs = tuple(Ref("field", fill(path)) for path in rule.fields) + \
            tuple(Ref("parameter", parameter) for parameter in rule.parameters)
        interval = None
        if rule.producer == "basilisk_message" and scenario is not None:
            interval = float(scenario.sim_settings.record_interval_s or 0.0)  # [s]
        return SeriesLineage(rule.producer, module_class, fill(rule.model_tag), message, field_name,
                             recorder_interval_s=interval, frame=frame, units=units, configured_by=refs,
                             derived_from=tuple(fill(d) for d in rule.derived_from),
                             function=("spacemissionstudio." + rule.function) if rule.function else "",
                             docs=rule.docs, note=rule.note)
    return None


def for_result(result, scenario=None, snapshot: dict | None = None) -> dict[str, SeriesLineage]:
    """The lineage of every series of ``result`` that a rule matches, with
    the task and priority from the connection graph's ``snapshot``
    (:func:`engine.pipeline.snapshot`) when given."""
    from . import frames

    series_frames = frames.series_frames(result.series)
    modules = (snapshot or {}).get("modules", {})
    out = {}
    for name, series in result.series.items():
        found = lineage_of(name, scenario, getattr(series, "units", "") or "", series_frames.get(name, ""))
        if found is None:
            continue
        module = modules.get(found.model_tag)
        if module is not None:
            found = replace(found, task=module["task"], priority=module["priority"],
                            task_period_s=module["task_period_s"])
        out[name] = found
    return out
