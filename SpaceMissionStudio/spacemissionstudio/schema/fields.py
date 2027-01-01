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

"""What the scenario file can hold at each place, for the JSON page's
completion and hover help (decisions JE-04 to JE-06 of
``docs/developer/json-editor.md``).

:func:`record_at` follows a path of the scenario's JSON (keys and list
indices, as ``json.loads`` gives them) from :class:`Scenario` through the
record classes of ``schema/scenario.py``: a field whose type is a record,
or an optional one, and a list whose items are records
(:data:`LIST_ITEMS`; the type hints say only ``list``). It gives None
where the file holds free keys (a device's ``params``, ``fsw_params``,
a mission step's ``params``) or a value. A mission step is a
``schema.command.Command``; what its ``params`` hold depends on its
``kind`` (:func:`command_params`, the table :data:`COMMAND_PARAMS`).

:func:`fields` describes a record's fields (:class:`FieldInfo`): the JSON
type, the default, whether it is required, the source's comment on it
(``field_help.json``, written by ``scripts/build_field_help.py``), its
fixed choices (:data:`CHOICES`, the constants the validation checks it
against) and what kind of name it refers to (:data:`REFERENCES`).

:func:`used_by` gives the module attributes that a field sets in the
templates' builds (``field_usage.json``, written by
``scripts/build_field_usage.py`` from the build journal; slice TR-R2-19).
"""

from __future__ import annotations

import dataclasses
import json
import re
import typing
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import NoneType, UnionType

from . import budgets as _budgets
from . import cfs as _cfs
from . import command as _command
from . import designed_controller as _designed_controller
from . import firmware as _firmware
from . import flight_software as _flight_software
from . import ground_link as _ground_link
from . import operations as _operations
from . import payloads as _payloads
from . import scenario as _scenario
from . import solve as _solve
from . import sweep as _sweep
from . import thermal as _thermal

HELP_FILE = Path(__file__).with_name("field_help.json")
USAGE_FILE = Path(__file__).with_name("field_usage.json")

#: The record class of a list field's items, by (record class, field).
LIST_ITEMS = {
    ("ThermalConfig", "nodes"): "ThermalNodeConfig",
    ("ThermalConfig", "faces"): "ThermalFaceConfig",
    ("ThermalConfig", "conductors"): "ThermalConductorConfig",
    ("ThermalConfig", "heat_pipes"): "ThermalHeatPipeConfig",
    ("ThermalConfig", "radiative_links"): "ThermalRadiativeLinkConfig",
    ("ThermalConfig", "dissipations"): "ThermalDissipationConfig",
    ("ThermalConfig", "heaters"): "ThermalHeaterConfig",
    ("ThermalConfig", "cases"): "ThermalCaseConfig",
    ("ThermalConfig", "sensors"): "ThermalSensorConfig",
    ("ThermalConfig", "parameters"): "ThermalParameterConfig",
    ("ThermalConfig", "element_moves"): "ThermalElementMoveConfig",
    ("ThermalMonteCarloConfig", "dispersions"): "ThermalDispersionConfig",
    ("ThermalGenerationConfig", "parts"): "ThermalGenerationPartConfig",
    ("BudgetsConfig", "buses"): "BudgetBusConfig",
    ("BudgetsConfig", "power_margins"): "PowerMarginConfig",
    ("BudgetsConfig", "equipment"): "BudgetEquipmentConfig",
    ("BudgetsConfig", "modes"): "BudgetModeConfig",
    ("BudgetEquipmentConfig", "power_modes"): "BudgetPowerModeConfig",
    ("PointingConfig", "requirements"): "PointingRequirementConfig",
    ("PointingConfig", "contributors"): "PointingContributorConfig",
    ("RunPowerConfig", "pointing_loads"): "PointingLoadConfig",
    ("LinkTablesConfig", "ebn0"): "EbnoRequirementConfig",
    ("LinkTablesConfig", "attenuation"): "AttenuationTableConfig",
    ("Scenario", "spacecraft"): "SpacecraftConfig",
    ("Scenario", "ground_stations"): "GroundStationConfig",
    ("Scenario", "fsw_exports"): "FswExportRecord",
    ("Scenario", "value_marks"): "ValueMark",
    ("Scenario", "presets"): "PresetRecord",
    ("Scenario", "imports"): "ImportRecord",
    ("Scenario", "links"): "LinkConfig",
    ("Scenario", "dockings"): "DockingConfig",
    ("Scenario", "contact_studies"): "ContactStudyConfig",
    ("Scenario", "overrides"): "OverrideConfig",
    ("MonteCarloConfig", "dispersions"): "DispersionConfig",
    ("MonteCarloConfig", "requirements"): "MonteCarloRequirementConfig",
    ("MonteCarloConfig", "outcomes"): "MonteCarloOutcomeConfig",
    ("SpacecraftConfig", "sensors"): "SensorConfig",
    ("SpacecraftConfig", "actuators"): "ActuatorConfig",
    ("SpacecraftConfig", "facets"): "FacetConfig",
    ("SpacecraftConfig", "solar_arrays"): "SolarArrayConfig",
    ("SpacecraftConfig", "hinged_segments"): "HingedSegmentConfig",
    ("SpacecraftConfig", "sliding_segments"): "SlidingSegmentConfig",
    ("SpacecraftModelConfig", "parts"): "ModelPartConfig",
    ("SpacecraftModelConfig", "meshes"): "ModelMeshConfig",
    ("SpacecraftModelConfig", "equipment"): "MountedEquipmentConfig",
    ("SpacecraftModelConfig", "stowed"): "PartPoseConfig",
    ("SpacecraftModelConfig", "groups"): "ModelGroupConfig",
    ("SpacecraftModelConfig", "joints"): "ModelJointConfig",
    ("SpacecraftModelConfig", "face_properties"): "FacePropertyConfig",
    ("SpacecraftModelConfig", "materials"): "MaterialConfig",
    ("ModelAnalysesConfig", "observers"): "ObserverSiteConfig",
    ("DataHandlingConfig", "instruments"): "InstrumentConfig",
    ("RoeFormationConfig", "targets"): "RoeTargetConfig",
    ("Scenario", "mission_sequence"): "Command",
    ("Command", "children"): "Command",
    ("OperationsConfig", "targets"): "TargetConfig",
    ("PayloadsConfig", "items"): "PayloadConfig",
    ("OpticalConfig", "bands"): "OpticalBandConfig",
    ("InfraredConfig", "bands"): "InfraredBandConfig",
    ("ReceiverConfig", "regions"): "TrafficRegionConfig",
    ("SurveillanceConfig", "targets"): "SpaceTargetConfig",
    ("BroadbandConfig", "places"): "UserPlaceConfig",
    ("OperationsConfig", "activity_types"): "ActivityTypeConfig",
    ("OperationsConfig", "requests"): "RequestConfig",
    ("OperationsConfig", "stations"): "StationPlanningConfig",
    ("OperationsConfig", "spacecraft"): "SpacecraftPlanningConfig",
    ("OperationsConfig", "locked"): "LockedActivityConfig",
    ("OperationsConfig", "what_if"): "WhatIfConfig",
    ("SweepConfig", "variables"): "SweepVariableConfig",
    ("SolveConfig", "variables"): "SolveVariableConfig",
    ("SolveConfig", "goals"): "SolveGoalConfig",
    ("FlightSoftwareConfig", "chain"): "FswModuleConfig",
    ("FlightSoftwareConfig", "modes"): "FswModeConfig",
    ("DesignedControllerConfig", "filters"): "TorqueFilterConfig",
    ("FlightSoftwareConfig", "transitions"): "ModeTransitionConfig",
    ("GroundLinkConfig", "packets"): "LinkPacketConfig",
    ("GroundLinkConfig", "commands"): "ProgramCommandConfig",
    ("ProgramCommandConfig", "arguments"): "CommandArgumentConfig",
    ("CfsConfig", "messages"): "CfsMessageConfig",
    ("FirmwareConfig", "projects"): "FirmwareProject",
    ("FirmwareConfig", "sil"): "SilSetup",
    ("SilSetup", "criteria"): "CriterionConfig",
    ("SilSetup", "faults"): "SilFault",
    ("SilSetup", "commands"): "SilCommand",
    ("FirmwareProject", "cases"): "CaseConfig",
    ("CaseConfig", "criteria"): "CriterionConfig",
    ("CaseConfig", "profile"): "SegmentConfig",
    ("CaseConfig", "dispersions"): "DispersionSpec",
    ("CaseConfig", "faults"): "BenchFault",
}
#: A field's fixed choices: the constant of ``schema/scenario.py`` the validation checks it against.
CHOICES = {
    ("Scenario", "simulation_mode"): "SUPPORTED_SIMULATION_MODES",
    ("SimSettings", "integrator"): "SUPPORTED_INTEGRATORS",
    ("SimSettings", "ephemeris"): "EPHEMERIDES",
    ("SpaceWeatherConfig", "source"): "SUPPORTED_SPACE_WEATHER_SOURCES",
    ("SpaceWeatherConfig", "atmosphere_model"): "ATMOSPHERE_MODELS",
    ("SpaceWeatherConfig", "atmosphere_table"): "ATMOSPHERE_TABLES",
    ("GravityConfig", "central_body"): "SUPPORTED_CENTRAL_BODIES",
    ("OrbitIC", "type"): "ORBIT_IC_TYPES",
    ("OrbitIC", "anomaly_type"): "ANOMALY_TYPES",
    ("OrbitIC", "libration_system"): "LIBRATION_SYSTEMS",
    ("OrbitIC", "libration_point"): "LIBRATION_POINTS",
    ("OrbitIC", "libration_family"): "LIBRATION_FAMILIES",
    ("OrbitIC", "libration_branch"): "LIBRATION_BRANCHES",
    ("SensorConfig", "kind"): "SUPPORTED_SENSOR_KINDS",
    ("SolarArrayConfig", "drive"): "SOLAR_ARRAY_DRIVES",
    ("ActuatorConfig", "kind"): "SUPPORTED_ACTUATOR_KINDS",
    ("SpacecraftConfig", "fsw_mode"): "SUPPORTED_FSW_MODES",
    ("PointingLoadConfig", "attitude_mode"): "HOLD_MODES",
    ("EbnoRequirementConfig", "error_kind"): "ERROR_KINDS",
    ("RFLinkConfig", "antenna_pattern"): "SUPPORTED_ANTENNA_PATTERNS",
    ("ConstantThrustConfig", "frame"): "SUPPORTED_THRUST_FRAMES",
    ("PhasingKeepingConfig", "control_law"): "PHASING_CONTROL_LAWS",
    ("RoeFormationConfig", "control_law"): "ROE_CONTROL_LAWS",
    ("PropellantBudgetConfig", "disposal"): "SUPPORTED_DISPOSALS",
    ("ModelPartConfig", "shape"): "MODEL_SHAPES",
    ("ModelPartConfig", "distribution"): "MODEL_DISTRIBUTIONS",
    ("SpacecraftModelConfig", "mass_properties_source"): "MASS_PROPERTIES_SOURCES",
    ("ModelMeshConfig", "units"): "MESH_UNITS",
    ("ModelMeshConfig", "up_axis"): "MESH_UP_AXES",
    ("MountedEquipmentConfig", "kind"): "EQUIPMENT_KINDS",
    ("LauncherConfig", "shape"): "LAUNCHER_SHAPES",
    ("DispersionConfig", "quantity"): "DISPERSION_QUANTITIES",
    ("MonteCarloRequirementConfig", "outcome"): "MONTE_CARLO_OUTCOMES",
    ("MonteCarloOutcomeConfig", "reduction"): "MONTE_CARLO_REDUCTIONS",
    ("MonteCarloConfig", "sampling"): "MONTE_CARLO_SAMPLING",
    ("SweepConfig", "design"): "SWEEP_DESIGNS",
    ("SweepVariableConfig", "value"): "SWEEPABLE_VALUES",
    ("SolveVariableConfig", "value"): "SOLVABLE_VALUES",
    ("SolveGoalConfig", "quantity"): "GOAL_QUANTITY_NAMES",
    ("ValueMark", "state"): "VALUE_MARK_STATES",
    ("ImportRecord", "target"): "IMPORT_TARGETS",
    ("ImportRecord", "format"): "IMPORT_FORMATS",
    ("Command", "kind"): "SUPPORTED_COMMAND_KINDS",
    ("ThermalConductorConfig", "kind"): "CONDUCTOR_KINDS",
    ("ThermalSolverConfig", "start"): "START_MODES",
    ("ThermalEnvironmentConfig", "albedo_model"): "ALBEDO_MODELS",
    ("ThermalCaseConfig", "preset"): "CASE_PRESETS",
    ("ThermalDispersionConfig", "distribution"): "DISTRIBUTIONS",
    ("ThermalMeshConfig", "element_type"): "ELEMENT_TYPES",
    ("ThermalGenerationConfig", "element_type"): "ELEMENT_TYPES",
    ("BudgetEquipmentConfig", "mass_column"): "MASS_COLUMNS",
    ("PointingRequirementConfig", "index"): "POINTING_INDICES",
    ("PointingRequirementConfig", "kind"): "POINTING_KINDS",
    ("PointingRequirementConfig", "axis"): "POINTING_REQUIREMENT_AXES",
    ("PointingRequirementConfig", "interpretation"): "POINTING_INTERPRETATIONS",
    ("PointingContributorConfig", "kind"): "POINTING_CONTRIBUTOR_KINDS",
    ("PointingContributorConfig", "behaviour"): "POINTING_BEHAVIOURS",
    ("PointingContributorConfig", "distribution"): "POINTING_DISTRIBUTIONS",
    ("GeometryConfig", "source"): "GEOMETRY_SOURCES",
    ("TargetConfig", "kind"): "TARGET_KINDS",
    ("PayloadConfig", "kind"): "PAYLOAD_KINDS",
    ("OpticalConfig", "scan"): "SCAN_MODES",
    ("RadarConfig", "mode"): "RADAR_MODES",
    ("OccultationConfig", "antennas"): "OCCULTATION_ANTENNAS",
    ("AltimeterConfig", "sensor"): "ALTIMETER_SENSORS",
    ("SurveillanceConfig", "tracking"): "SURVEILLANCE_TRACKING",
    ("BroadbandConfig", "colours"): "BROADBAND_COLOURS",
    ("InfraredConfig", "scan"): "SCAN_MODES",
    ("InfraredConfig", "detector"): "INFRARED_DETECTORS",
    ("ActivityTypeConfig", "kind"): "ACTIVITY_KINDS",
    ("ActivityTypeConfig", "pointing"): "POINTING_MODES",
    ("ActivityTypeConfig", "frame"): "MANEUVER_FRAMES",
    ("RequestConfig", "per"): "REQUEST_PERIODS",
    ("AgilityConfig", "source"): "AGILITY_SOURCES",
    ("SchedulerConfig", "objective"): "OBJECTIVES",
    ("WhatIfConfig", "kind"): "WHAT_IF_KINDS",
    ("SilFault", "kind"): "SIL_FAULT_KINDS",
    ("BenchFault", "kind"): "BENCH_FAULT_KINDS",
    ("BenchFault", "signal"): "BIT_FLIP_INPUTS",
    ("BusConfig", "kind"): "BUS_KINDS",
    ("SourceConfig", "c_standard"): "C_STANDARDS",
    ("SourceConfig", "warnings"): "WARNING_PROFILES",
    ("CaseConfig", "kind"): "CASE_KINDS",
    ("CaseConfig", "between_runs"): "BETWEEN_RUNS",
    ("SegmentConfig", "kind"): "SEGMENT_KINDS",
    ("SegmentConfig", "scale"): "SCALES",
    ("CriterionConfig", "metric"): "METRICS",
    ("CriterionConfig", "comparator"): "COMPARATORS",
    ("DispersionSpec", "kind"): "DISPERSION_KINDS",
    ("FswModuleConfig", "module"): "CHAIN_MODULE_KINDS",
    ("DesignedControllerConfig", "law"): "LAWS",
    ("TorqueFilterConfig", "kind"): "FILTER_KINDS",
    ("FswModeConfig", "fsw_mode"): "SWITCHED_FSW_MODES",
    ("ModeTransitionConfig", "signal"): "MODE_SIGNAL_NAMES",
    ("ModeTransitionConfig", "test"): "MODE_TESTS",
}
#: What kind of name a field refers to: "spacecraft", "ground_station", "part" or "material".
REFERENCES = {
    ("CommsPointingConfig", "target_ground_station"): "ground_station",
    ("PhasingKeepingConfig", "chief_spacecraft"): "spacecraft",
    ("RoeFormationConfig", "chief_spacecraft"): "spacecraft",
    ("DispersionConfig", "spacecraft"): "spacecraft",
    ("MonteCarloRequirementConfig", "spacecraft"): "spacecraft",
    ("MonteCarloOutcomeConfig", "spacecraft"): "spacecraft",
    ("SolveGoalConfig", "spacecraft"): "spacecraft",
    ("MountConfig", "part"): "part",
    ("PartPoseConfig", "part"): "part",
    ("FacePropertyConfig", "part"): "part",
    ("FacePropertyConfig", "material"): "material",
    ("ModelPartConfig", "material"): "material",
    ("ThermalFaceConfig", "part"): "part",
    ("ThermalFaceConfig", "coating"): "material",
    ("ThermalNodeConfig", "material"): "material",
    ("ThermalConductorConfig", "material"): "material",
    ("RequestConfig", "spacecraft"): "spacecraft",
    ("StationPlanningConfig", "station"): "ground_station",
    ("SpacecraftPlanningConfig", "spacecraft"): "spacecraft",
    ("LockedActivityConfig", "spacecraft"): "spacecraft",
    ("LockedActivityConfig", "station"): "ground_station",
    ("WhatIfConfig", "station"): "ground_station",
    ("WhatIfConfig", "spacecraft"): "spacecraft",
    ("FirmwareProject", "spacecraft"): "spacecraft",
    ("SilSetup", "spacecraft"): "spacecraft",
}


def record(name: str) -> type | None:
    """The record class ``name`` of ``schema/scenario.py`` (or
    ``schema/command.py``'s ``Command``), or None."""
    cls = (getattr(_scenario, name, None) or getattr(_command, name, None) or getattr(_thermal, name, None)
           or getattr(_budgets, name, None) or getattr(_operations, name, None) or getattr(_firmware, name, None)
           or getattr(_sweep, name, None) or getattr(_flight_software, name, None)
           or getattr(_designed_controller, name, None)
           or getattr(_solve, name, None) or getattr(_payloads, name, None)
           or getattr(_ground_link, name, None) or getattr(_cfs, name, None))
    return cls if isinstance(cls, type) and dataclasses.is_dataclass(cls) else None


def constant(name: str):
    """The constant ``name`` of ``schema/scenario.py`` or ``schema/command.py``."""
    return (getattr(_scenario, name, None) or getattr(_command, name, None) or getattr(_thermal, name, None)
            or getattr(_budgets, name, None) or getattr(_operations, name, None) or getattr(_firmware, name, None)
            or getattr(_sweep, name, None) or getattr(_flight_software, name, None)
           or getattr(_designed_controller, name, None)
            or getattr(_solve, name, None) or getattr(_payloads, name, ()))


@cache
def _hints(cls) -> dict:
    return typing.get_type_hints(cls)


def _record_type(hint) -> type | None:
    """The record class a field's type hint names, an optional one included."""
    if isinstance(hint, UnionType) or typing.get_origin(hint) is typing.Union:
        options = [arg for arg in typing.get_args(hint) if arg is not NoneType]
        hint = options[0] if len(options) == 1 else None
    return hint if isinstance(hint, type) and dataclasses.is_dataclass(hint) else None


def field_record(cls, name: str) -> type | None:
    """The record class of field ``name`` of ``cls`` (its own record, or its
    list items' record), or None."""
    item = LIST_ITEMS.get((cls.__name__, name))
    if item is not None:
        return record(item)
    hint = _hints(cls).get(name)
    return _record_type(hint) if hint is not None else None


def record_at(path, root: type | None = None) -> type | None:
    """The record class of the object at ``path`` (module docstring), from
    ``root`` (the scenario when None)."""
    cls = root or _scenario.Scenario
    i = 0
    path = tuple(path)
    while i < len(path):
        key = path[i]
        if not isinstance(key, str) or key not in {f.name for f in dataclasses.fields(cls)}:
            return None
        listed = (cls.__name__, key) in LIST_ITEMS
        cls = field_record(cls, key)
        if cls is None:
            return None
        i += 1
        if listed:
            if i >= len(path) or not isinstance(path[i], int):
                return None  # the list itself, not an item
            i += 1
    return cls


@dataclass(frozen=True)
class FieldInfo:
    """One field of a record: its ``name``, its JSON ``kind`` ("string",
    "number", "boolean", "array", "object", "any"), its ``default`` as JSON
    text ("" when required), the source's ``help``, its ``choices`` and the
    kind of name it ``refers`` to ("" for none)."""

    name: str
    kind: str
    default: str
    required: bool
    help: str
    choices: tuple = ()
    refers: str = ""
    record: str = ""  # the record class it holds, or its list items hold

    def describe(self) -> str:
        """The field in words, for a tooltip."""
        parts = [f"{self.name}: {self.kind}" + (f" of {self.record}" if self.record else "")]
        parts.append("required" if self.required else f"default {self.default}" if self.default else "optional")
        text = ", ".join(parts)
        if self.choices:
            text += "\nOne of: " + ", ".join(self.choices)
        if self.refers:
            text += f"\nThe name of a {self.refers.replace('_', ' ')} of this scenario"
        if self.help:
            text += "\n" + self.help
        return text


@cache
def _help() -> dict:
    try:
        return json.loads(HELP_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _kind(hint) -> str:
    if isinstance(hint, UnionType) or typing.get_origin(hint) is typing.Union:
        options = [arg for arg in typing.get_args(hint) if arg is not NoneType]
        hint = options[0] if len(options) == 1 else object
    origin = typing.get_origin(hint) or hint
    if origin is bool:
        return "boolean"
    if origin in (int, float):
        return "number"
    if origin is str:
        return "string"
    if origin in (list, tuple):
        return "array"
    if origin is dict or (isinstance(origin, type) and dataclasses.is_dataclass(origin)):
        return "object"
    return "any"


def _default(f: dataclasses.Field) -> str:
    if f.default is not dataclasses.MISSING:
        value = f.default
    elif f.default_factory is not dataclasses.MISSING:  # type: ignore[misc]
        value = f.default_factory()  # type: ignore[misc]
    else:
        return ""
    if dataclasses.is_dataclass(value):
        value = dataclasses.asdict(value)
    try:
        return json.dumps(value)
    except (TypeError, ValueError):
        return ""


@cache
def fields(cls) -> tuple[FieldInfo, ...]:
    """The fields of record ``cls`` a scenario file holds, in order."""
    helps = _help().get(cls.__name__, {})
    found = []
    for f in dataclasses.fields(cls):
        if not f.init or f.name == "configuration":  # read from config_file, never written in a scenario
            continue
        hint = _hints(cls).get(f.name, object)
        constant = CHOICES.get((cls.__name__, f.name))
        choices = globals()["constant"](constant) if constant else ()
        held = field_record(cls, f.name)
        default = _default(f)
        found.append(FieldInfo(f.name, _kind(hint), default, default == "", helps.get(f.name, ""),
                               tuple(str(c) for c in choices), REFERENCES.get((cls.__name__, f.name), ""),
                               held.__name__ if held is not None else ""))
    return tuple(found)


def field(cls, name: str) -> FieldInfo | None:
    return next((f for f in fields(cls) if f.name == name), None)


def empty_value(info: FieldInfo) -> str:
    """The JSON text to put after a new key: its default, else an empty
    value of its kind."""
    if info.default and info.default != "null":
        return info.default
    return {"string": '""', "number": "0", "boolean": "false", "array": "[]", "object": "{}"}.get(
        info.kind, "null" if info.default == "null" else '""')


def names(data, refers: str, path=()) -> list[str]:
    """The names of kind ``refers`` that ``data`` (the scenario's JSON)
    holds; for a part or a material, those of the spacecraft ``path``
    is in (its 3D model's parts, its model's materials)."""
    if not isinstance(data, dict):
        return []

    def named(items) -> list[str]:
        return [item["name"] for item in items or [] if isinstance(item, dict) and isinstance(item.get("name"), str)]

    if refers == "spacecraft":
        return named(data.get("spacecraft"))
    if refers == "ground_station":
        return named(data.get("ground_stations"))
    if refers in ("part", "material") and len(path) >= 2 and path[0] == "spacecraft" and isinstance(path[1], int):
        crafts = data.get("spacecraft") or []
        if 0 <= path[1] < len(crafts) and isinstance(crafts[path[1]], dict):
            model = crafts[path[1]].get("model") or {}
            if isinstance(model, dict):
                return named(model.get("parts" if refers == "part" else "materials"))
    return []


def _param(name, kind, default="", help_="", choices=(), refers="", required=False) -> FieldInfo:
    return FieldInfo(name, kind, default, required, help_, tuple(choices), refers)


#: What a mission step's ``params`` hold, by its kind, as ``Command.validate`` reads them
#: (``tests/test_schema_fields.py`` checks the names against it).
COMMAND_PARAMS = {
    "propagate": (
        _param("stop_condition", "string", '"duration"', "What ends the propagation.",
               _command.SUPPORTED_STOP_CONDITIONS),
        _param("duration_days", "number", "", "[day] How long, when stop_condition is \"duration\"."),
        _param("stop_epoch_utc", "string", "", "ISO 8601 UTC, when stop_condition is \"epoch\"."),
        _param("event_kind", "string", "", "The orbital event that ends it, when stop_condition is \"event\".",
               _command.SUPPORTED_EVENT_KINDS),
        _param("spacecraft", "string", "", "The spacecraft the event is evaluated against, when stop_condition "
               "is \"event\".", refers="spacecraft"),
        _param("ground_station", "string", "", "The station whose pass starts or ends it, for pass_start and "
               "pass_end.", refers="ground_station"),
        _param("true_anomaly_deg", "number", "", "[deg] The true anomaly to stop at, for true_anomaly."),
        _param("altitude_km", "number", "", "[km] The height over the central body's equatorial radius, for "
               "altitude_rising and altitude_falling."),
        _param("distance_km", "number", "", "[km] The distance from the central body's centre, for distance_rising "
               "and distance_falling."),
        _param("latitude_deg", "number", "", "[deg] The latitude under the spacecraft (geodetic on the Earth), for "
               "latitude_northbound and latitude_southbound."),
    ),
    "maneuver": (
        _param("spacecraft", "string", "", "The spacecraft that burns.", refers="spacecraft", required=True),
        _param("delta_v_m_s", "array", "[0.0, 0.0, 0.0]", "[m/s] The burn [x, y, z], in frame; with burn_time_s "
               "only its direction counts.", required=True),
        _param("frame", "string", '"inertial"', "The frame of delta_v_m_s.", _command.SUPPORTED_MANEUVER_FRAMES),
        _param("burn", "string", '"impulsive"', "At once, or with thrust over time.", _command.SUPPORTED_BURNS),
        _param("thrust_n", "number", "", "[N] The thrust of a finite burn."),
        _param("isp_s", "number", "", "[s] The specific impulse of a finite burn."),
        _param("burn_time_s", "number", "", "[s] How long a finite burn lasts; left out: as long as delta_v_m_s "
               "takes."),
        _param("timing", "string", '"start"', "Whether a finite burn starts at this step, or has its middle there: "
               "the propagate just before it then stops half the burn time early.", _command.SUPPORTED_BURN_TIMINGS),
        _param("steering", "string", '"inertial"', "Whether the thrust of a finite burn keeps its inertial "
               "direction, or turns with frame.", _command.SUPPORTED_BURN_STEERINGS),
    ),
    "lambert_transfer": (
        _param("spacecraft", "string", "", "The spacecraft that transfers.", refers="spacecraft", required=True),
        _param("target_position_m", "array", "[0.0, 0.0, 0.0]", "[m] Where to arrive, inertial, from the central "
               "body.", required=True),
        _param("time_of_flight_s", "number", "", "[s] From this step until arrival; the burn is applied at once.",
               required=True),
        _param("num_revolutions", "number", "0", "[-] Whole revolutions on the way (an integer >= 0)."),
        _param("max_distance_target_m", "number", "1000.0", "[m] The largest miss distance accepted."),
        _param("min_orbit_radius_m", "number", "0.0", "[m] The lowest radius the transfer may dip to (0: no "
               "check)."),
    ),
    "assignment": (
        _param("target", "string", "", "A dotted path, e.g. \"sat-1.station_keeping.thrust_n\", or "
               "\"sat-1.power.mode\" for the system mode the run's bus load follows.", required=True),
        _param("value", "any", "", "The value to set: a number, or the system mode's name for power.mode.",
               required=True),
    ),
    "report": (
        _param("series", "array", "[]", "The series to record (names); empty: everything."),
    ),
    "if": (_param("condition", "string", "", "An expression; the children run when it is true.", required=True),),
    "while": (_param("condition", "string", "", "An expression; the children run while it is true.",
                     required=True),),
    "script_block": (_param("code", "string", "", "Python code, run only with the user's consent.", required=True),),
}


def command_params(kind) -> tuple[FieldInfo, ...] | None:
    """What a mission step of ``kind`` holds in its ``params``, or None
    for a kind there is not."""
    return COMMAND_PARAMS.get(kind)


# -- a form widget's field (gui.field_paths, the Inspector; slice TR-R1a-20) ---------------------------

#: The unit a field's name ends in, for a field whose help has no "[unit]"
#: (the longest ending first).
NAME_UNITS = (
    ("_km_s", "km/s"), ("_m_s2", "m/s²"), ("_mps2_per_sqrt_hz", "m/s^1.5"), ("_mps", "m/s"), ("_m_s", "m/s"),
    ("_rad_s", "rad/s"), ("_deg_s2", "deg/s²"), ("_deg_s", "deg/s"), ("_arcsec_s", "arcsec/s"), ("_db_k", "dB/K"), ("_kg_m2", "kg·m²"), ("_kg_m3", "kg/m³"),
    ("_j_kg_k", "J/(kg·K)"), ("_j_kg", "J/kg"), ("_w_m2_k", "W/(m²·K)"), ("_w_m_k", "W/(m·K)"), ("_w_m2", "W/m²"),
    ("_w_k", "W/K"), ("_j_k", "J/K"), ("_a_m2", "A·m²"), ("_cm3_atom", "cm³/atom"), ("_m2", "m²"), ("_km", "km"),
    ("_mm", "mm"), ("_um", "µm"), ("_m", "m"), ("_deg", "deg"), ("_rad", "rad"), ("_arcsec", "arcsec"),
    ("_kg", "kg"), ("_s", "s"), ("_days", "day"), ("_years", "year"), ("_hz", "Hz"), ("_bps", "bit/s"),
    ("_gbit", "Gbit"), ("_dbi", "dBi"), ("_db", "dB"), ("_wh", "Wh"), ("_w", "W"), ("_n", "N"), ("_k", "K"),
    ("_c", "°C"), ("_px", "px"), ("_percent", "%"),
)
#: The fields that hold free keys (a dict), whose keys a form edits one by one.
DICT_FIELDS = ("params", "fsw_params", "control_params")
#: Where the fields of each record are written down: the generated field
#: reference of the ICD (a section per record).
FIELD_DOCS = "compliance/docs/ICD_scenario_fields.md"


def parse_path(text: str) -> tuple:
    """A path as :func:`record_at` takes it: ``"spacecraft[0].orbit.raan_deg"``
    gives ``("spacecraft", 0, "orbit", "raan_deg")``."""
    parts: list = []
    for key, index in re.findall(r"([^.\[\]]+)|\[(\d+)\]", text or ""):
        parts.append(int(index) if index else key)
    return tuple(parts)


def unit_of(name: str, help_text: str = "") -> str:
    """A field's unit: the "[unit]" its help starts with, else the unit its
    name ends in, else ""; "-" for a value without a unit."""
    match = re.match(r"\s*\[([^\[\],]+)\]", help_text or "")
    if match:
        return match.group(1).strip()
    return next((unit for ending, unit in NAME_UNITS if name.endswith(ending)), "")


@dataclass(frozen=True)
class FieldAt:
    """The field at a scenario path: the ``record`` class name that holds
    it, its :class:`FieldInfo` (None for a key of a dict field that the
    schema does not list), the dict ``key`` (a device's ``params`` key, ""
    for none), the ``index`` of a vector's component (None for none) and
    the ``unit``."""

    path: str
    record: str
    info: FieldInfo | None
    key: str = ""
    index: int | None = None
    unit: str = ""

    @property
    def name(self) -> str:
        """The field's name, as the file writes it (``params.noise_std``)."""
        base = self.info.name if self.info is not None else ""
        return ".".join(part for part in (base, self.key) if part)

    @property
    def docs(self) -> str:
        """Where the record's fields are written down."""
        return f"{FIELD_DOCS}#{self.record.lower()}"


def field_at(text: str, root: str = "Scenario") -> FieldAt | None:
    """The field that the scenario path ``text`` names, or None when the
    path names no field of a record (a whole list, an unknown key).
    ``root`` names the record the path starts at: a form outside the
    Scenario editor (a spacecraft's dialog) gives paths from its record."""
    base = record(root)
    if base is None:
        return None
    parts = list(parse_path(text))
    index = None
    if parts and isinstance(parts[-1], int):
        index = parts.pop()
    if not parts or not isinstance(parts[-1], str):
        return None
    name, key = parts[-1], ""
    owner = record_at(parts[:-1], base) if len(parts) > 1 else base
    if owner is None and len(parts) >= 2 and parts[-2] in DICT_FIELDS:
        name, key = parts[-2], parts[-1]
        owner = record_at(parts[:-2], base) if len(parts) > 2 else base
    if owner is None:
        return None
    info = field(owner, name)
    if info is None:
        return None
    help_text = "" if key else info.help
    return FieldAt(text, owner.__name__, info, key, index, unit_of(key or name, help_text))


# -- the module attributes that a field sets (the field-usage map; slice TR-R2-19) -------------------


def usage_path(text: str) -> str:
    """The key of a path in the field-usage map: each list index is ``[]``
    (``"spacecraft[1].sensors[0].params.nHat_B"`` gives
    ``"spacecraft[].sensors[].params.nHat_B"``)."""
    return re.sub(r"\[\d+\]", "[]", text or "")


@cache
def field_usage() -> dict:
    """``{usage path: [entry, ...]}`` of ``field_usage.json``; each entry has
    ``module`` (the module's class, or its tag for a tag given as text),
    ``attribute``, ``unit``, ``with`` (the other fields that set the
    attribute with it) and ``templates`` (the numbers of the templates
    whose build sets it). Empty when the file cannot be read."""
    try:
        return json.loads(USAGE_FILE.read_text(encoding="utf-8")).get("fields", {})
    except (OSError, ValueError, AttributeError):
        return {}


def used_by(text: str) -> list[dict]:
    """The module attributes that the field at the scenario path ``text``
    sets, in the templates' builds: the entries of the path itself, then
    those of each object or list above it (a vector's component gives its
    vector's; ``spacecraft[0].orbit.raan_deg`` also gives what
    ``spacecraft[].orbit`` sets). Each entry is a copy with ``field``, the
    usage path it is listed under. Empty for a field that no template's
    build uses."""
    usage = field_usage()
    parts = parse_path(text)
    found = []
    for end in range(len(parts), 0, -1):
        key = "".join(f"[{part}]" if isinstance(part, int) else f".{part}" for part in parts[:end]).lstrip(".")
        key = usage_path(key)
        found += [{**entry, "field": key} for entry in usage.get(key, ())]
    return found


# -- a path as a person reads it (audit UX-11) ---------------------------------------------------

#: Words a field name spells in lower case that a form writes otherwise.
_WORDS = {"raan": "RAAN", "ltan": "LTAN", "tle": "TLE", "fsw": "FSW", "rw": "RW", "id": "ID", "utc": "UTC",
          "srp": "SRP", "j2": "J2", "gps": "GPS", "imu": "IMU", "css": "CSS", "mrp": "MRP", "rng": "RNG",
          "dv": "Δv", "eol": "EOL", "bol": "BOL", "soc": "SoC", "fov": "FOV", "ra": "RA", "dec": "Dec",
          "spice": "SPICE", "cg": "CG", "msis": "MSIS", "ap": "Ap", "f107": "F10.7", "mc": "MC"}
#: Field names a form labels in other words than the name says.
_LABELS = {"semi_major_axis_km": "Semi-major axis", "arg_periapsis_deg": "Argument of periapsis",
           "true_anomaly_deg": "True anomaly", "epoch_utc": "Epoch (UTC)", "dry_mass_kg": "Dry mass",
           "duration_days": "Duration", "dynamics_task_rate_s": "Dynamics step",
           "record_interval_s": "Record every", "central_body": "Central body",
           "environment_task_rate_s": "Environment every", "fsw_task_rate_s": "Flight software every",
           "central_body_order": "Order", "atmosphere_table_file": "Table file",
           "constant_density_kg_m3": "Constant density"}


def _words(name: str) -> str:
    """``"semi_major_axis_km"`` as ``"Semi major axis"``: the unit ending
    dropped, the words spaced, the first one capitalised."""
    if name in _LABELS:
        return _LABELS[name]
    stem = next((name[:-len(ending)] for ending, _unit in NAME_UNITS if name.endswith(ending) and len(name) > len(ending)),
                name)
    words = [_WORDS.get(word, word) for word in stem.split("_") if word]
    if not words:
        return name
    first = words[0]
    words[0] = first if first in _WORDS.values() else first[:1].upper() + first[1:]
    return " ".join(words)


def readable(path: str, root: str = "Scenario") -> tuple[str, str]:
    """``(label, unit)`` of a scenario path as a person reads it (audit
    UX-11: Compare › Inputs and the Undo messages showed
    ``spacecraft[my-sat].orbit.semi_major_axis_km``). The label is the
    field's words, then where it sits ("Semi-major axis (my-sat › orbit)");
    the unit is the field's (:func:`unit_of`), "" when it has none. List
    items may be named (``[my-sat]``, as :func:`engine.scenario_diff.diff`
    and the change history write them) or numbered."""
    text = path or ""
    parts = re.findall(r"([^.\[\]]+)|\[([^\]]*)\]", text)
    if not parts:
        return text, ""
    # The record lookup takes indices: a named item stands for any item of its list.
    numbered = "".join(f"[{item if item.isdigit() else 0}]" if not key else (f".{key}" if i else key)
                       for i, (key, item) in enumerate(parts))
    found = field_at(numbered, root)
    index = None
    if parts[-1][0] == "" and parts[-1][1].isdigit() and found is not None and found.index is not None:
        index = int(parts[-1][1])
        parts = parts[:-1]
    leaf = parts[-1][0] or parts[-1][1]
    where = []
    for key, item in parts[:-1]:
        if key:
            if key not in DICT_FIELDS:
                where.append(_words(key))
        elif item.isdigit():  # an unnamed list item: "spacecraft 1" (counted from 1)
            where[-1:] = [f"{where[-1] if where else ''} {int(item) + 1}".strip()]
        else:  # a named one stands for its list: "my-sat", not "spacecraft my-sat"
            where[-1:] = [item]
    # A named item is the user's own name, kept as it is ("gs-1", not "Gs-1").
    words = _words(leaf) if parts[-1][0] else leaf
    label = words + (f"[{index}]" if index is not None else "")
    if where:
        label += f" ({' › '.join(where)})"
    unit = found.unit if found is not None else unit_of(leaf)
    return label, "" if unit == "-" else unit
