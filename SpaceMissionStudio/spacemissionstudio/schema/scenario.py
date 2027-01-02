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
The scenario file format: a versioned, human-readable JSON schema for
everything needed to define and run a mission-analysis case (spacecraft
config, orbit initial conditions, epoch, central body, sensors/actuators,
FSW mode, ground stations).

Deliberately dependency-light: standard-library ``dataclasses`` + hand
-written validation, not a pickled Python object and not a third-party
schema library (pydantic, etc.) -- consistent with keeping the backend
service layer's own dependency footprint small (Basilisk itself, plus
whatever the GUI needs, is already enough surface area). This module has
NO Basilisk import and is fully unit-testable without a Basilisk build --
see ``tests/test_scenario_schema.py``.

Versioning
----------
Every scenario file carries a top-level ``schema_version`` integer.
``load_scenario()`` runs the file through ``migrations.MIGRATIONS`` before
constructing a :class:`Scenario`, so old scenario files keep loading as the
schema grows -- see ``migrations.py``. Bump ``CURRENT_SCHEMA_VERSION`` and
add a migration function whenever a field is added, renamed, or removed in
a way that would break an older file.

Phase 0 scope note
-------------------
This schema is intentionally more complete than what Phase 0's
``engine.service.SimulationService`` actually consumes (see that module's
docstring for exactly what Phase 0 wires up: central-body point-mass/
spherical-harmonics gravity, one or more spacecraft with classical
-elements/Cartesian/TLE initial conditions, propagation only). Fields for
sensors, actuators, FSW modes, and ground stations are validated here and
carried through save/load round-trips starting now, precisely so the
schema does not need a disruptive reshape once Phase 2/3 start consuming
them -- retrofitting schema versioning after the fact is much more
painful than reserving the shape up front.
"""

from __future__ import annotations

import re

import dataclasses
import json
import math
import os
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, UTC
from pathlib import Path
import typing
from typing import Any

from .findings import Finding
# Re-exported: the shared pieces (schema.base) and the 3D model section
# (schema.model) were in this module (audit CQ-04, CQ-08).
from .base import (CURRENT_SCHEMA_VERSION, MAX_NAME_CHARS, ScenarioValidationError, _NAME_FORBIDDEN,  # noqa: F401
                   _StructureError, _WINDOWS_RESERVED, _finite_vector, _is_direction_vector, _is_finite_number,
                   _prefixed, _require, name_error, problem_text)
from .attitude_names import SCHEMA_18_FSW_MODES, SUPPORTED_FSW_MODES
from .epochs import parse_epoch_utc
from .plain_dict import plain_dict
from . import budgets as budgets_schema
from . import cfs as cfs_schema
from . import firmware as firmware_schema
from . import flight_software as flight_software_schema
from . import ground_link as ground_link_schema
from . import operations as operations_schema
from . import payloads as payloads_schema
from . import solve as solve_schema
from . import sweep as sweep_schema
from . import thermal as thermal_schema
from .budgets import BudgetsConfig
from .budgets import LinkTablesConfig, PointingConfig, RunPowerConfig, SourcedValue  # noqa: F401 -- the section's type hints resolve in this module's namespace
from .thermal import ThermalConfig
from .model import (EQUIPMENT_KINDS, FacePropertyConfig, JOINT_ANGLE_LIMIT_DEG, LAUNCHER_SHAPES,  # noqa: F401
                    LauncherConfig, MASS_PROPERTIES_SOURCES, MassBudgetConfig, MATERIAL_FIELDS,
                    MATERIAL_LIBRARY_FIELDS, MaterialConfig, MaterialLibraryConfig, MESH_UNITS,
                    MESH_UP_AXES, MODEL_DISTRIBUTIONS, MODEL_RUN_ANALYSES, MODEL_SHAPE_DIMENSIONS, MODEL_SHAPE_FACES,
                    MODEL_SHAPES, ModelAnalysesConfig, ModelGroupConfig, ModelJointConfig, ModelMassPropertiesConfig,
                    ModelMeshConfig, ModelPartConfig, MountConfig, MountedEquipmentConfig, ObserverSiteConfig,
                    _optional_angle, PartPoseConfig, SpacecraftModelConfig)
from .records import (device_import_values, device_values, equipment_values, file_state, IMPORT_FORMATS,  # noqa: F401
                      import_records, IMPORT_SOURCE_STATES, import_status, IMPORT_TARGET_FORMATS,
                      IMPORT_TARGETS, IMPORTED_EQUIPMENT_KINDS, imported_values, ImportRecord, live_value_marks,
                      model_import_values, named_value_path, number_fields, _PATH_NAME, power_import_values,
                      preset_records, preset_status, preset_values, PresetRecord, put_import, put_value_marks,
                      resolve_value_path, VALUE_MARK_STATES, value_mark_status, ValueMark)
from .formations import (LandmarkNavigationConfig, OpticalNavigationConfig, PHASING_CONTROL_LAWS,  # noqa: F401
                         PhasingKeepingConfig, ROE_CONTROL_LAWS, ROE_MAX_CHIEF_ECCENTRICITY, RoeFormationConfig,
                         RoeTargetConfig)
from .references import rename_in_value_marks  # noqa: F401 -- re-exported
from .links import LINK_KINDS, LinkConfig, validate_links  # noqa: F401 -- re-exported (schema 12, decision XL-1)
from .links import compact as compact_link
from .docking import ApproachConfig, DockingConfig, validate_dockings  # noqa: F401 -- re-exported (schema 41, decision MB-13)
from .contact import ContactStudyConfig, validate_contact_studies  # noqa: F401 -- re-exported (schema 42, decision MB-19)
from . import arms as arms_schema
from .arms import HingedSegmentConfig, SlidingSegmentConfig, all_segments  # noqa: F401 -- re-exported (schema 39, decision MB-1)
from .overrides import OVERRIDE_KINDS, OverrideConfig, validate_overrides  # noqa: F401 -- re-exported (schema 32, OV-1)
from .overrides import is_attribute_path
from .tle_format import TLEError, check_lines
from .command import Command, command_dict, eclipse_stops, order_errors, runs_sequence


# Limits on what a scenario may ask for (audit R9): far above any template
# (at most 6 spacecraft, 27 kB) and the editor's own ranges, so that a shared
# file cannot fill the memory or run for ever before it is refused.
MAX_SPACECRAFT = 1000
MAX_DESCRIPTION_CHARS = 100_000
MAX_SCENARIO_FILE_BYTES = 20_000_000  # [byte]
MIN_DYNAMICS_TASK_RATE_S = 0.001  # [s] the editor's least

# Central bodies (and third bodies) a run can use: Basilisk's
# simIncludeGravBody.gravBodyFactory names whose SPICE states the bundled
# planetary ephemeris (DE430, engine.kernels) holds -- see engine/service.py
# for where this list is consumed. DE430 has the Mars and Jupiter system
# barycentres, not the planets themselves, so those two are offered as
# their barycentres (Basilisk gives them the planet's own mass and radius):
# a run around "mars" stopped the whole process with SPICE(SPKINSUFFDATA),
# and Basilisk has no body named "jupiter" (UNRUNNABLE_BODIES).
SUPPORTED_CENTRAL_BODIES = (
    "sun", "mercury", "venus", "earth", "moon", "mars barycenter", "jupiter barycenter",
)
# Small bodies a run can orbit but not take as third bodies: their
# ephemeris is a separate NAIF kernel and their gravity can be a shape
# model (engine.small_bodies, engine.polyhedron).
SMALL_BODY_CENTRAL_BODIES = ("eros",)
# Central bodies with an albedo map in Basilisk's support data, and the
# map's file stem (DataFile.AlbedoData): CERES 2018, all-sky, for Earth;
# MGS TES for Mars. 5 x 5 deg cells.
ALBEDO_MAPS = {"earth": "Earth_ALB_2018_CERES_All_5x5", "mars barycenter": "Mars_ALB_TES_5x5"}
# The span of the planetary ephemeris (DE430, engine.kernels), UTC, a
# little inside the kernel's own coverage (1549-12-31 to 2650-01-25 TDB, as
# its segments say; tests/test_validation_integrators.py reads them): SPICE
# takes a date before 1582-10-15 as Julian, and TDB runs about a minute
# ahead of UTC. Past it SPICE stops the whole process (GUI included) with
# SPICE(SPKINSUFFDATA) as soon as a body other than the central one is
# asked for (audit SIM-02); a run that tracks the central body alone asks
# for no state from the file.
PLANETARY_EPHEMERIS_SPAN = ("1550-01-01T00:00:00", "2650-01-24T00:00:00")
# The planetary ephemerides a run can read (sim_settings.ephemeris, schema 30, decision EPH-1): DE430 from
# Basilisk's support data, DE440 a consented download (engine.ephemerides). DE440 covers 1549-12-31 to
# 2650-01-25, so the span above holds for both.
EPHEMERIDES = ("DE430", "DE440")
# The span the small bodies' ephemeris kernels cover (eros_1900_2100.bsp), UTC.
SMALL_BODY_EPHEMERIS_SPAN = {"eros": ("1900-01-01T00:00:00", "2100-01-01T00:00:00")}
# Central bodies optical navigation can use: the ones Basilisk's
# pixelLineConverter and relativeODuKF know by number (engine.opnav.BODY_IDS).
OPTICAL_NAVIGATION_BODIES = ("earth", "mars barycenter", "jupiter barycenter")
# Names an older file may hold that no run can use, and the body to use instead.
UNRUNNABLE_BODIES = {
    "mars": ("mars barycenter", "the bundled planetary ephemeris (DE430) has the Mars system barycentre, "
             "about 0.2 m from Mars's centre, not Mars itself"),
    "jupiter": ("jupiter barycenter", "the bundled planetary ephemeris (DE430) has the Jupiter system "
                "barycentre, not Jupiter itself, and Basilisk has no body named 'jupiter'"),
}


def _body_problem(where: str, name: str, small_bodies: bool = False) -> str:
    """Why ``name`` cannot be used at ``where``, naming the body to use instead."""
    if name in UNRUNNABLE_BODIES:
        instead, reason = UNRUNNABLE_BODIES[name]
        return f"{where} {name!r} cannot be run: {reason}; use {instead!r}"
    if name in SMALL_BODY_CENTRAL_BODIES and not small_bodies:
        return f"{where} {name!r} can only be the central body"
    allowed = SUPPORTED_CENTRAL_BODIES + (SMALL_BODY_CENTRAL_BODIES if small_bodies else ())
    return f"{where} {name!r} must be one of {allowed}"

ORBIT_IC_TYPES = ("classical_elements", "cartesian", "tle", "libration_point")

# libration_point only (engine.libration, idea I42-12): the three-body
# system, the point, the orbit family and the halo's branch.
LIBRATION_SYSTEMS = ("sun_earth", "earth_moon")
LIBRATION_POINTS = ("L1", "L2", "L3", "L4", "L5")
LIBRATION_COLLINEAR_POINTS = ("L1", "L2", "L3")
LIBRATION_FAMILIES = ("halo", "lyapunov", "lissajous", "short_period")
# The points each family exists at (engine.libration.FAMILY_POINTS, LP-15 to LP-17).
LIBRATION_FAMILY_POINTS = {"halo": ("L1", "L2"), "lyapunov": ("L1", "L2", "L3"), "lissajous": ("L1", "L2"),
                           "short_period": ("L4", "L5")}
LIBRATION_BRANCHES = ("north", "south")
# The bodies each system's run needs as gravity.third_body_perturbers (the
# Earth is the central body).
LIBRATION_SYSTEM_BODIES = {"sun_earth": ("sun",), "earth_moon": ("moon",)}
# The largest amplitude [km]: 0.9 x the distance from the smaller primary to
# the point at the primaries' mean distance (engine.libration checks the same);
# a quarter of the primaries' distance at L3, and 0.05 of it around L4 and L5
# (engine.libration.TRIANGULAR_MAX_AMPLITUDE).
LIBRATION_MAX_AMPLITUDE_KM = {("sun_earth", "L1"): 1_340_000.0, ("sun_earth", "L2"): 1_350_000.0,
                              ("earth_moon", "L1"): 52_000.0, ("earth_moon", "L2"): 58_000.0,
                              ("sun_earth", "L3"): 37_000_000.0, ("earth_moon", "L3"): 96_000.0,
                              ("sun_earth", "L4"): 7_400_000.0, ("sun_earth", "L5"): 7_400_000.0,
                              ("earth_moon", "L4"): 19_000.0, ("earth_moon", "L5"): 19_000.0}
#: The libration_point fields, written only for that type (older files and
#: their hashes stay as they were); the last two only for a Lissajous orbit.
LIBRATION_FIELDS = ("libration_system", "libration_point", "libration_family", "libration_branch",
                    "libration_amplitude_km", "libration_phase_deg", "libration_y_amplitude_km",
                    "libration_z_phase_deg")
LISSAJOUS_FIELDS = ("libration_y_amplitude_km", "libration_z_phase_deg")

# classical_elements only: which anomaly field the user supplied (they're
# not interchangeable inputs -- mean anomaly needs Kepler's equation solved
# to get true anomaly, see engine.service._orbit_ic_to_rv).
ANOMALY_TYPES = ("true", "mean")

# classical_elements only (schema 28, audit 2026-12 SIM-07, decision EF-1):
# the plane the elements are referred to. "eme2000": the Earth's mean equator
# of J2000 (frame N), whatever the central body, as before; "body_equator":
# the central body's equator at the scenario epoch (IAU pole, node on the
# EME2000 equator; engine.body_frames). Written only when not "eme2000", so
# older files and their hashes stay as they were.
ELEMENT_FRAMES = ("eme2000", "body_equator")
# The central bodies that offer "body_equator": every one but the Earth, whose
# IAU pole at J2000 is N's own z axis (engine.body_frames.POLE_FRAMES).
BODY_EQUATOR_CENTRAL_BODIES = ("sun", "mercury", "venus", "moon", "mars barycenter", "jupiter barycenter", "eros")

# Sensor/actuator/FSW-mode kinds engine.service.SimulationService actually
# wires up -- see that module's docstring for the exact Basilisk module
# each one maps to and for engine.fsw's guidance-chain construction.
# "reaction_wheel" (mrpFeedback + rwMotorTorque + reactionWheelStateEffector)
# and "thruster" (mrpFeedback + thrForceMapping + thrFiringSchmitt +
# thrusterDynamicEffector) are both real control-torque actuation paths --
# see SpacecraftConfig.validate() for why a spacecraft may use one or the
# other but not both. "magnetic_torque_rod" (MtbEffector + tamComm +
# mtbMomentumManagement) is wired up too, but ONLY for continuous
# reaction-wheel momentum management (see MagneticMomentumManagementConfig)
# -- there is no standalone attitude-control/detumble mode built on
# magnetic torque rods alone (Basilisk ships no ready-made B-dot-style
# controller for it), so a "magnetic_torque_rod" actuator with
# magnetic_momentum_management unset would simply never receive a
# command; SpacecraftConfig.validate() rejects that combination early
# rather than silently building a dead actuator (unlike Phase 0's drag/SRP
# flags, which stayed inert booleans, an actuator kind that silently did
# nothing would be a live foot-gun -- a spacecraft configured to detumble
# on magnetic torque rods that simply never fire).
# How a solar array is held about its deploy direction (``SolarArrayConfig.drive``): "fixed" at
# ``drive_initial_angle_deg`` (0 by default: as configured), or "sun_tracking", turned by a solar array drive
# toward the Sun at no more than ``drive_max_rate_deg_s`` (engine.array_drive, decision SAD-1), or
# "sun_tracking_two_axis", turned about the deploy direction and tipped about the hinge line (decision SAD-9).
SOLAR_ARRAY_DRIVES = ("fixed", "sun_tracking", "sun_tracking_two_axis")
SUN_TRACKING_DRIVES = ("sun_tracking", "sun_tracking_two_axis")
# "gnss_receiver" and "fine_sun_sensor" are SMS modules (engine.sensor_models), "accelerometer" Basilisk's imuSensor
# with only its accelerometer read (schema 18; 42 review I42-07, decisions SEN-1 to SEN-8).
SUPPORTED_SENSOR_KINDS = ("star_tracker", "imu", "coarse_sun_sensor", "magnetometer", "thermal", "gnss_receiver",
                          "fine_sun_sensor", "accelerometer")
#: The sensor kinds schema 18 added: a file with one is written as version 18 or later.
SCHEMA_17_SENSOR_KINDS = ("gnss_receiver", "fine_sun_sensor", "accelerometer")
SUPPORTED_ACTUATOR_KINDS = ("reaction_wheel", "thruster", "magnetic_torque_rod", "control_moment_gyro")

# The only maxMomentum values [N*m*s] simIncludeRW.rwFactory accepts for
# these named wheels; any other value, or none, makes rwFactory.create()
# call exit(1) and take the whole app down with it.
NAMED_RW_MAX_MOMENTUM_OPTIONS = {
    "Honeywell_HR12": (12.0, 25.0, 50.0),
    "Honeywell_HR14": (25.0, 50.0, 75.0),
    "Honeywell_HR16": (50.0, 75.0, 100.0),
}

# Every wheel and thruster type simIncludeRW.rwFactory /
# simIncludeThruster.thrusterFactory build (Basilisk 2.13.0, the methods of
# each factory class): any other name makes create() call exit(1).
RW_TYPES = ("custom", "Honeywell_HR16", "Honeywell_HR14", "Honeywell_HR12", "BCT_RWP015", "NanoAvionics_RW0")
THRUSTER_TYPES = ("MOOG_Monarc_1", "MOOG_Monarc_5", "MOOG_Monarc_22_6", "MOOG_Monarc_22_12", "MOOG_Monarc_90LT",
                  "MOOG_Monarc_90HT", "MOOG_Monarc_445", "SEP", "TEST_Thruster", "EPSS_C2", "Blank_Thruster")

# rwFactory.create() / thrusterFactory.create() keyword arguments by the type
# each must have (engine.fsw coerces the numbers to float): a wrong type, a
# non-positive limit, a zero betaStatic or a label over 5 characters makes
# the factory call exit(1) instead of raising (simIncludeRW.py,
# simIncludeThruster.py).
_RW_NUMBER_KWARGS = ("Omega", "Omega_max", "maxMomentum", "P_max", "betaStatic", "fCoulomb", "fStatic", "cViscous",
                     "u_min", "u_max", "Js")
_RW_POSITIVE_KWARGS = ("Omega_max", "maxMomentum", "Js")
_RW_BOOL_KWARGS = ("useRWfriction", "useMinTorque", "useMaxTorque")
_THRUSTER_NUMBER_KWARGS = ("areaNozzle", "steadyIsp", "MaxThrust", "thrusterMagDisp", "MinOnTime", "cutoffFrequency",
                           "MaxSwirlTorque")
_THRUSTER_POSITIVE_KWARGS = ("steadyIsp", "MaxThrust")
_THRUSTER_BOOL_KWARGS = ("useMinPulseTime",)


def _factory_param_errors(where: str, params: dict, numbers, positive, bools) -> list:
    """What in ``params`` would make a Basilisk device factory exit."""
    errors = []
    for key in numbers:
        if key in params and not _is_finite_number(params[key]):
            errors.append(f"{where}: params[{key!r}] must be a finite number, got {params[key]!r}")
        elif key in positive and key in params and params[key] <= 0:
            errors.append(f"{where}: params[{key!r}] must be > 0, got {params[key]!r}")
    for key in bools:
        if key in params and not isinstance(params[key], bool):
            errors.append(f"{where}: params[{key!r}] must be true or false, got {params[key]!r}")
    label = params.get("label")
    if label is not None and not (isinstance(label, str) and len(label) <= 5):
        errors.append(f"{where}: params['label'] must be text of at most 5 characters (Basilisk's limit)")
    return errors


def _harmonic_errors(where: str, harmonics) -> list[str]:
    """What is wrong with a wheel's ``U_harmonics`` (decision WJ-10): a
    list of ``[ratio to the speed, U_s [kg*m], U_d [kg*m^2]]``, the ratio
    > 0 and not 1 (the fundamental is ``U_s`` and ``U_d``), the
    coefficients finite and >= 0."""
    shape = (f"{where}: params['U_harmonics'] must be a list of [ratio, U_s, U_d] (ratio to the speed > 0 and not "
             f"1, U_s [kg*m] and U_d [kg*m^2] >= 0)")
    if not isinstance(harmonics, list):
        return [f"{shape}, got {harmonics!r}"]
    for entry in harmonics:
        if not (isinstance(entry, list) and len(entry) == 3 and all(_is_finite_number(v) for v in entry)
                and entry[0] > 0 and entry[0] != 1 and entry[1] >= 0 and entry[2] >= 0):
            return [f"{shape}, got {entry!r}"]
    return []


def _rotor_mode_errors(where: str, params: dict) -> list[str]:
    """What is wrong with a wheel's rotor modes (decision WJ-11), for the
    jitter estimate only: ``radial_mode_hz`` > 0 needs ``radial_damping``,
    ``rocking_mode_hz`` > 0 needs ``rocking_damping`` and
    ``rotor_inertia_ratio``; each damping ratio is in (0, 1), the inertia
    ratio ``I_p / I_t`` in (0, 2] (an axisymmetric body's polar inertia is
    at most twice its transverse one). A damping or ratio without its mode
    is refused too."""
    errors = []
    for mode, others in (("radial_mode_hz", ("radial_damping",)),
                         ("rocking_mode_hz", ("rocking_damping", "rotor_inertia_ratio"))):
        if mode in params:
            if not (_is_finite_number(params[mode]) and params[mode] > 0):
                errors.append(f"{where}: params[{mode!r}] must be a frequency > 0 [Hz], got {params[mode]!r}")
            for key in others:
                if key not in params:
                    errors.append(f"{where}: params[{key!r}] is needed with params[{mode!r}]")
        else:
            errors += [f"{where}: params[{key!r}] needs params[{mode!r}]" for key in others if key in params]
    for key in ("radial_damping", "rocking_damping"):
        if key in params and not (_is_finite_number(params[key]) and 0 < params[key] < 1):
            errors.append(f"{where}: params[{key!r}] must be a damping ratio between 0 and 1, got {params[key]!r}")
    ratio = params.get("rotor_inertia_ratio")
    if "rotor_inertia_ratio" in params and not (_is_finite_number(ratio) and 0 < params["rotor_inertia_ratio"] <= 2):
        errors.append(f"{where}: params['rotor_inertia_ratio'] must be the rotor's I_p / I_t, more than 0 and at "
                      f"most 2, got {ratio!r}")
    return errors


def reaction_wheel_param_errors(where: str, params: dict) -> list:
    """What would make ``rwFactory.create()`` exit for these params."""
    errors = []
    rw_type = params.get("rw_type", "custom")
    if rw_type not in RW_TYPES:
        errors.append(f"{where}: params['rw_type'] {rw_type!r} must be one of {RW_TYPES}")
    errors += _factory_param_errors(where, params, _RW_NUMBER_KWARGS, _RW_POSITIVE_KWARGS, _RW_BOOL_KWARGS)
    if "RWModel" in params and not (isinstance(params["RWModel"], int) and not isinstance(params["RWModel"], bool)):
        errors.append(f"{where}: params['RWModel'] must be an integer")
    for key, unit in (("U_s", "kg*m"), ("U_d", "kg*m^2")):  # the imbalance, set after create() (WJ-1)
        if key in params and not (_is_finite_number(params[key]) and params[key] >= 0):
            errors.append(f"{where}: params[{key!r}] must be a finite number >= 0 [{unit}], got {params[key]!r}")
    if "U_harmonics" in params:  # the wheel's harmonics, for the jitter estimate only (WJ-10)
        errors += _harmonic_errors(where, params["U_harmonics"])
    errors += _rotor_mode_errors(where, params)  # the rotor's modes, for the jitter estimate only (WJ-11)
    if _is_finite_number(params.get("betaStatic")) and params["betaStatic"] == 0:
        errors.append(f"{where}: params['betaStatic'] must not be 0 (positive turns Stribeck friction on, "
                      "negative off)")
    if _is_finite_number(params.get("u_max")) and params["u_max"] <= 0 and params.get("useMaxTorque", True):
        errors.append(f"{where}: params['u_max'] must be > 0 [N*m] (or set useMaxTorque false)")
    if _is_finite_number(params.get("u_min")) and params["u_min"] <= 0 and params.get("useMinTorque", False):
        errors.append(f"{where}: params['u_min'] must be > 0 [N*m] when useMinTorque is true")
    if "rWB_B" in params and not (isinstance(params["rWB_B"], list) and len(params["rWB_B"]) == 3
                                  and all(_is_finite_number(v) for v in params["rWB_B"])):
        errors.append(f"{where}: params['rWB_B'] must be 3 finite numbers [m]")
    return errors


def thruster_param_errors(where: str, params: dict) -> list:
    """What would make ``thrusterFactory.create()`` exit, or build a thruster
    that pushes along a NaN axis, for these params."""
    errors = []
    thruster_type = params.get("thruster_type", "Blank_Thruster")
    if thruster_type not in THRUSTER_TYPES:
        errors.append(f"{where}: params['thruster_type'] {thruster_type!r} must be one of {THRUSTER_TYPES}")
    errors += _factory_param_errors(where, params, _THRUSTER_NUMBER_KWARGS, _THRUSTER_POSITIVE_KWARGS,
                                    _THRUSTER_BOOL_KWARGS)
    if _is_finite_number(params.get("MinOnTime")) and params["MinOnTime"] < 0:
        errors.append(f"{where}: params['MinOnTime'] must be >= 0 [s]")
    for key in ("thrBlowDownCoeff", "ispBlowDownCoeff"):
        if key in params and not (isinstance(params[key], list) and all(_is_finite_number(v) for v in params[key])):
            errors.append(f"{where}: params[{key!r}] must be a list of finite numbers")
    r_B = params.get("r_B")
    if r_B is not None and not (isinstance(r_B, list) and all(_is_finite_number(v) for v in r_B)):
        errors.append(f"{where}: params['r_B'] must be 3 finite numbers [m]")
    tHat_B = params.get("tHat_B")
    if tHat_B is not None and len(tHat_B) == 3 and not _is_direction_vector(tHat_B):
        errors.append(f"{where}: params['tHat_B'] must be a non-zero, finite thrust direction")
    return errors


# "thermal" (sensorThermal.SensorThermal, optionally chained into
# tempMeasurement.TempMeasurement for measurement noise/bias/fault) models
# the temperature of any flat-plate component -- a generic thermal sensor,
# not tied to one specific piece of hardware the way star_tracker/imu/
# coarse_sun_sensor/magnetometer each map to a real physical device. Real
# radiative heating from the sun (gated on the real simulated attitude and,
# when a power/station_keeping/enable_srp spacecraft's own eclipse model is
# shared with it, real eclipse shadowing) plus any configured internal
# power-to-heat dissipation, not an analytical estimate -- see
# engine.fsw.attach_sensors's own "thermal" branch and
# engine.service.SimulationService.build()'s eclipse-sharing comment.
# "reaction_wheel" actuators separately gain an OPTIONAL motor-thermal
# model (motorThermal.MotorThermal, one per wheel) when a wheel's own
# params set the motor_thermal_* group below -- a reaction wheel's spin
# losses/friction generate real heat, independent of whether this
# spacecraft has any "thermal" sensor configured at all.
SUPPORTED_ANTENNA_PATTERNS = ("fixed", "cosine", "table")
_MIN_COSINE_GAIN_DBI = 10.0 * math.log10(2.0) - 1e-9  # [dBi] cos^0 over a hemisphere, the least a "cosine" pattern can have

# Phase 3: Monte Carlo dispersion quantities engine.monte_carlo actually
# builds a Basilisk.utilities.MonteCarlo.Dispersions class for, and which
# dispersion "kind" each quantity accepts -- see engine/monte_carlo.py's
# module docstring for exactly which Dispersions class each pairing maps
# to and why (e.g. a Cartesian position/velocity dispersion is deliberately
# NOT offered: Dispersions.UniformVectorCartDispersion/NormalVectorCartDispersion
# replace each component with an ABSOLUTE random value, not a perturbation
# around the nominal orbit, which would silently produce a physically
# nonsensical "dispersed" orbit).
#
# The orbit is dispersed as orbital elements around the spacecraft's own
# initial orbit (Dispersions.OrbitalElementDispersion), never as raw
# Cartesian components; the vector Cartesian classes are used only for the
# initial body rate, as a spread added to the nominal rate.
DISPERSION_QUANTITIES = ("dry_mass_kg", "attitude_sigma_bn", "orbit_elements", "inertia_kg_m2",
                         "angular_rate_bn_b", "drag_coeff", "srp_coeff", "density_scale",
                         "burn_magnitude_error", "burn_direction_error", "thruster_force_error",
                         "thruster_misalignment", "wheel_coulomb_friction", "wheel_torque_bias",
                         "propellant_mass_kg", "center_of_mass_b_m", "attribute")
DISPERSION_KINDS_BY_QUANTITY = {
    "dry_mass_kg": ("uniform", "normal"),
    "attitude_sigma_bn": ("uniform_euler_mrp",),
    "orbit_elements": ("normal", "uniform"),
    "inertia_kg_m2": ("normal",),
    "angular_rate_bn_b": ("normal", "uniform"),
    "drag_coeff": ("uniform", "normal"),
    "srp_coeff": ("uniform", "normal"),
    "density_scale": ("uniform", "normal"),
    "burn_magnitude_error": ("normal", "uniform"),
    "burn_direction_error": ("normal",),
    "thruster_force_error": ("normal", "uniform"),
    "thruster_misalignment": ("normal",),
    "wheel_coulomb_friction": ("normal", "uniform"),
    "wheel_torque_bias": ("normal", "uniform"),
    "propellant_mass_kg": ("uniform", "normal"),
    "center_of_mass_b_m": ("normal", "uniform"),
    "attribute": ("uniform", "normal"),
}
# Execution errors of a spacecraft's burns (schema 9, decision MC-42): the
# Mission Sequence draws them for each executed burn (BURN_COMMAND_KINDS) of
# that spacecraft, from a seed the batch draws per run (engine.burn_errors).
# burn_magnitude_error: a percentage of the commanded delta-V [%], added to
# it; burn_direction_error: the 1-sigma [deg] of the angle about each of the
# two axes across the commanded direction.
BURN_DISPERSION_QUANTITIES = ("burn_magnitude_error", "burn_direction_error")
BURN_COMMAND_KINDS = ("maneuver", "lambert_transfer")
# The lowest magnitude error [%]: -100 % is no burn; below it the burn would turn round.
MIN_BURN_MAGNITUDE_ERROR_PCT = -100.0  # [%]
# Errors of each thruster of a spacecraft (schema 9, decision MC-45): each thruster draws its own.
# thruster_force_error: a percentage of the thruster's MaxThrust [%], added to it (force and mass flow,
# the specific impulse kept); thruster_misalignment: the 1-sigma [deg] of the turn of its direction
# about each of the two axes across it.
THRUSTER_DISPERSION_QUANTITIES = ("thruster_force_error", "thruster_misalignment")
# Errors of each reaction wheel of a spacecraft (schema 9, decision MC-46): each wheel draws its own,
# once per run. wheel_coulomb_friction: the wheel's Coulomb friction torque [N*m] (fCoulomb, >= 0);
# wheel_torque_bias: a constant torque [N*m] added to the wheel's commanded motor torque.
WHEEL_DISPERSION_QUANTITIES = ("wheel_coulomb_friction", "wheel_torque_bias")
# The propellant in a spacecraft's fuel tank [kg] at the start (propellant_mass_kg, the drawn value itself,
# from 0 to the tank's capacity) and the hub's centre of mass [m] (center_of_mass_b_m, an offset on each
# axis added to the configured one); schema 9, decision MC-47.
# Quantities whose value is a percentage error that cannot go below -100 % (no burn, no thrust).
PERCENT_ERROR_QUANTITIES = ("burn_magnitude_error", "thruster_force_error")
# Quantities of the atmosphere, not of one spacecraft (schema 8, decision MC-37): their
# DispersionConfig.spacecraft is empty, and one draw per run scales the density that every spacecraft
# with drag reads (engine.density_scale).
ATMOSPHERE_DISPERSION_QUANTITIES = ("density_scale",)
# A module attribute as Run › Pipeline names it (``DispersionConfig.target``; schema 33, decision MCA-1):
# no spacecraft, the value written absolutely in Basilisk's unit.
ATTRIBUTE_DISPERSION_QUANTITIES = ("attribute",)
# The atmosphere models a density scale applies to (decision MC-37): it scales the density each model
# gives, so it applies to every model a run with drag can use. A model not listed here is refused.
DENSITY_SCALE_ATMOSPHERE_MODELS = ("nrlmsise00", "exponential", "tabular", "jacchia_roberts", "constant")
# The models that read real space weather (source, forecast_percentile and the files apply).
SPACE_WEATHER_ATMOSPHERE_MODELS = ("nrlmsise00", "jacchia_roberts")
# DispersionConfig.element_spread keys ("orbit_elements"), each a 1-sigma
# ("normal") or half-width ("uniform") around the nominal element.
ORBIT_ELEMENT_SPREAD_KEYS = ("semi_major_axis_km", "eccentricity", "inclination_deg", "raan_deg",
                             "arg_periapsis_deg", "true_anomaly_deg")
# Quantities whose "normal" kind takes a spread only (no mean): the vector
# and tensor ones, dispersed around their nominal values.
SPREAD_ONLY_DISPERSION_QUANTITIES = ("orbit_elements", "inertia_kg_m2", "angular_rate_bn_b", "burn_direction_error",
                                     "thruster_misalignment", "center_of_mass_b_m")

# The outcomes a Monte Carlo run records (decision MC-2): the keys of its
# Overview figures (engine.run_summary.overview_figures), per spacecraft,
# with the unit of each. "altitude" (a run whose altitude does not vary)
# becomes both "lowest_altitude" and "highest_altitude", so every run has the
# same keys. "run_length" is the run's, not a spacecraft's.
# tests/test_monte_carlo_requirements.py keeps this in step with run_summary.
MONTE_CARLO_OUTCOME_UNITS = {
    "run_length": "h",
    "orbital_period": "min",
    "lowest_altitude": "km",
    "highest_altitude": "km",
    "delta_v": "m/s",
    "propellant_used": "kg",
    "mean_sma_change": "km",
    "lowest_link_margin": "dB",
    "lowest_battery_charge": "W*h",
    "passes": "-",
    "contact_time": "min",
    "eclipses": "-",
    "eclipse_time": "min",
    "data_downlinked": "Gbit",
}
MONTE_CARLO_OUTCOMES = tuple(MONTE_CARLO_OUTCOME_UNITS)
MONTE_CARLO_OUTCOME_TITLES = {
    "run_length": "Run length", "orbital_period": "Orbital period", "lowest_altitude": "Lowest altitude",
    "highest_altitude": "Highest altitude", "delta_v": "Delta-V", "propellant_used": "Propellant used",
    "mean_sma_change": "Mean semi-major axis change", "lowest_link_margin": "Lowest link margin",
    "lowest_battery_charge": "Lowest battery charge", "passes": "Passes", "contact_time": "Contact time",
    "eclipses": "Eclipses", "eclipse_time": "Eclipse time", "data_downlinked": "Data downlinked",
}
# The outcomes that are the run's, not a spacecraft's: their key has no spacecraft.
RUN_OUTCOMES = ("run_length",)


def monte_carlo_outcome_key(spacecraft: str, outcome: str) -> str:
    """The key of ``outcome`` of ``spacecraft`` in a batch's outcomes:
    ``"<spacecraft>.<outcome>"``, or the outcome alone for one of the run's."""
    return outcome if outcome in RUN_OUTCOMES else f"{spacecraft}.{outcome}"


@dataclass
class OrbitIC:
    """One spacecraft's orbit initial condition, in exactly one of four
    forms. Only the fields for ``type`` need to be set; the others are
    left ``None`` and ignored -- this keeps the JSON readable (no
    all-fields-always-present clutter) while still being one dataclass, so
    ``engine.service.SimulationService`` has a single type to switch on.
    """

    type: str  # one of ORBIT_IC_TYPES

    # type == "classical_elements" (angles in degrees, matching the rest of
    # this codebase's convention -- see mission_config.py in ../missionAnalysis).
    # Exactly one of true_anomaly_deg/mean_anomaly_deg is used, chosen by
    # anomaly_type -- mean anomaly is the natural input for a mission
    # design spec (e.g. "M0 at epoch"), true anomaly for a specific
    # geometric snapshot; engine.service converts mean -> true via Kepler's
    # equation before calling elem2rv (which only accepts true anomaly).
    semi_major_axis_km: float | None = None
    eccentricity: float | None = None
    inclination_deg: float | None = None
    raan_deg: float | None = None
    arg_periapsis_deg: float | None = None
    anomaly_type: str = "true"  # one of ANOMALY_TYPES
    true_anomaly_deg: float | None = None
    mean_anomaly_deg: float | None = None

    # type == "cartesian" (inertial frame of the scenario's central body)
    position_km: list | None = None  # [x, y, z]
    velocity_km_s: list | None = None  # [vx, vy, vz]

    # type == "tle"
    tle_line1: str | None = None
    tle_line2: str | None = None

    # type == "libration_point" (schema 14, engine.libration): a periodic
    # orbit near L1 or L2, found in the circular restricted three-body
    # problem and started at the scenario epoch on the real Sun's and
    # Moon's geometry. The amplitude is the halo's largest out-of-plane
    # distance from the point, or the planar Lyapunov orbit's largest
    # distance along the Sun-Earth (Earth-Moon) line, at the primaries'
    # mean distance. The phase is where on the orbit the run starts, from
    # the x-z plane crossing farther from the Earth (Moon), in the
    # direction of motion. Around L4 and L5 (short-period family) the
    # amplitude is the largest distance from the point, and phase 0 is
    # where the orbit is farthest from it. A Lissajous orbit (L1, L2) has
    # two amplitudes: libration_amplitude_km out of the plane and
    # libration_y_amplitude_km in it (largest |y|), and two phases of its
    # linear solution at the start: libration_phase_deg in the plane and
    # libration_z_phase_deg out of it (LP-17).
    libration_system: str | None = None  # one of LIBRATION_SYSTEMS
    libration_point: str | None = None  # one of LIBRATION_POINTS
    libration_family: str | None = None  # one of LIBRATION_FAMILIES
    libration_branch: str = "north"  # halo only: one of LIBRATION_BRANCHES
    libration_amplitude_km: float | None = None  # [km]
    libration_phase_deg: float = 0.0  # [deg]
    libration_y_amplitude_km: float | None = None  # [km] Lissajous only
    libration_z_phase_deg: float = 0.0  # [deg] Lissajous only

    # type == "classical_elements": the plane of the elements, one of
    # ELEMENT_FRAMES (schema 28). Written only when not "eme2000".
    element_frame: str = "eme2000"  # one of ELEMENT_FRAMES: "eme2000" or "body_equator" (schema 28)

    def validate(self) -> None:
        _require(self.type in ORBIT_IC_TYPES,
                  f"orbit.type {self.type!r} must be one of {ORBIT_IC_TYPES}")
        _require(self.element_frame in ELEMENT_FRAMES,
                 f"orbit.element_frame {self.element_frame!r} must be one of {ELEMENT_FRAMES}")
        _require(self.element_frame == "eme2000" or self.type == "classical_elements",
                 f"orbit.element_frame {self.element_frame!r} applies to classical_elements only; "
                 f"a {self.type} orbit has no elements")
        if self.type == "classical_elements":
            # NaN and Infinity pass the comparisons below unnoticed (NaN) or
            # look valid (Infinity), and Basilisk then misbehaves (audit M16).
            for name in ("semi_major_axis_km", "eccentricity", "inclination_deg", "raan_deg", "arg_periapsis_deg",
                         "true_anomaly_deg", "mean_anomaly_deg"):
                value = getattr(self, name)
                _require(value is None or _is_finite_number(value),
                          f"classical_elements orbit: {name} must be a finite number, got {value!r}")
            _require(self.semi_major_axis_km is not None and self.semi_major_axis_km > 0,
                      "classical_elements orbit needs semi_major_axis_km > 0")
            _require(self.eccentricity is not None and 0.0 <= self.eccentricity < 1.0,
                      "classical_elements orbit needs 0 <= eccentricity < 1 (elliptical only)")
            for name in ("inclination_deg", "raan_deg", "arg_periapsis_deg"):
                _require(getattr(self, name) is not None, f"classical_elements orbit needs {name}")
            _require(self.anomaly_type in ANOMALY_TYPES,
                      f"orbit.anomaly_type {self.anomaly_type!r} must be one of {ANOMALY_TYPES}")
            anomaly_field = "true_anomaly_deg" if self.anomaly_type == "true" else "mean_anomaly_deg"
            _require(getattr(self, anomaly_field) is not None,
                      f"classical_elements orbit with anomaly_type={self.anomaly_type!r} needs {anomaly_field}")
        elif self.type == "cartesian":
            for name in ("position_km", "velocity_km_s"):
                value = getattr(self, name)
                _require(value is not None and len(value) == 3,
                          f"cartesian orbit needs {name} as a 3-element [x, y, z] list")
                _require(all(_is_finite_number(v) for v in value),
                          f"cartesian orbit: {name} must hold finite numbers, got {value!r}")
            _require(any(v != 0.0 for v in self.position_km), "cartesian orbit: position_km must not be [0, 0, 0]")
        elif self.type == "tle":
            _require(bool(self.tle_line1) and bool(self.tle_line2),
                      "tle orbit needs both tle_line1 and tle_line2")
            # The line format is checked here, not first by SGP4 at run
            # time (audit M16).
            try:
                check_lines(self.tle_line1, self.tle_line2)
            except TLEError as exc:
                raise ScenarioValidationError(f"tle orbit: {exc}") from None
        elif self.type == "libration_point":
            _require(self.libration_system in LIBRATION_SYSTEMS,
                     f"libration_point orbit: libration_system {self.libration_system!r} must be one of "
                     f"{LIBRATION_SYSTEMS}")
            _require(self.libration_point in LIBRATION_POINTS,
                     f"libration_point orbit: libration_point {self.libration_point!r} must be one of "
                     f"{LIBRATION_POINTS}")
            _require(self.libration_family in LIBRATION_FAMILIES,
                     f"libration_point orbit: libration_family {self.libration_family!r} must be one of "
                     f"{LIBRATION_FAMILIES}")
            _require(self.libration_branch in LIBRATION_BRANCHES,
                     f"libration_point orbit: libration_branch {self.libration_branch!r} must be one of "
                     f"{LIBRATION_BRANCHES}")
            for name in ("libration_amplitude_km", "libration_phase_deg"):
                value = getattr(self, name)
                _require(_is_finite_number(value), f"libration_point orbit: {name} must be a finite number, "
                         f"got {value!r}")
            _require(self.libration_point in LIBRATION_FAMILY_POINTS[str(self.libration_family)],
                     f"libration_point orbit: {self.libration_point} has no {self.libration_family} orbits; use "
                     f"one of {tuple(f for f, p in LIBRATION_FAMILY_POINTS.items() if self.libration_point in p)}")
            limit = LIBRATION_MAX_AMPLITUDE_KM[(str(self.libration_system), str(self.libration_point))]
            names = ("libration_amplitude_km", "libration_y_amplitude_km") if self.libration_family == "lissajous" \
                else ("libration_amplitude_km",)
            for name in names:
                value = getattr(self, name)
                _require(_is_finite_number(value) and 0.0 < float(value) <= limit,
                         f"libration_point orbit: {name} must be > 0 and <= {limit:,.0f} km for "
                         f"{self.libration_system} {self.libration_point}, got {value!r}")
            _require(_is_finite_number(self.libration_z_phase_deg),
                     f"libration_point orbit: libration_z_phase_deg must be a finite number, got "
                     f"{self.libration_z_phase_deg!r}")


def _number_in(params: dict, key: str, low: float, high: float, low_open: bool = False) -> bool:
    """True when ``params[key]`` is unset or a finite number in ``[low, high]``
    (``(low, high]`` with ``low_open``)."""
    value = params.get(key)
    if value is None:
        return True
    if not _is_finite_number(value):
        return False
    return (low < value if low_open else low <= value) and value <= high


def _validate_thermal_sensor(spacecraft: str, sensor) -> None:
    """The params of a ``thermal`` sensor (Basilisk's ``sensorThermal``)."""
    nHat_B = sensor.params.get("nHat_B")
    _require(nHat_B is not None and _is_direction_vector(nHat_B),
              f"{spacecraft}: thermal sensor {sensor.name!r} needs params['nHat_B'] "
              "as a non-zero, finite 3-element body-frame face-normal unit vector")
    # Confirmed directly against sensorThermal.cpp's own Reset():
    # a non-positive sensorArea/sensorMass/sensorSpecificHeat, or
    # an absorptivity/emissivity outside (0, 1], each hard-exits
    # the whole process via bskLogger.bskError (not a catchable
    # exception) -- area/absorptivity/emissivity have no sane
    # Basilisk-side default (constructor sets them to -1)
    # precisely so a forgotten value is caught here instead of
    # silently building a sensor that can never radiate/absorb
    # anything. mass_kg/specific_heat_j_kg_k DO have real,
    # physically reasonable Basilisk defaults (1 kg, 890 J/kg/K,
    # aluminum) and so stay optional.
    area_m2 = sensor.params.get("area_m2")
    # Generous plausibility ceiling (docs/ux_audit.md, "units
    # enforced only by naming convention") on top of
    # sensorThermal's own required-positive check above --
    # 1000 m^2 is already far larger than any real
    # externally-mounted component's radiative surface.
    _require(area_m2 is not None and 0.0 < area_m2 <= 1000.0,
              f"{spacecraft}: thermal sensor {sensor.name!r} needs params['area_m2'] in "
              "(0, 1000] -- if your intended value is outside this range, check for a units "
              "mixup (e.g. cm^2 instead of m^2)")
    mass_kg = sensor.params.get("mass_kg")
    if mass_kg is not None:
        _require(0.0 < mass_kg <= 10000.0,
                  f"{spacecraft}: thermal sensor {sensor.name!r} params['mass_kg'] must be in "
                  "(0, 10000] if set -- if your intended value is outside this range, check "
                  "for a units mixup (e.g. g instead of kg)")
    absorptivity = sensor.params.get("absorptivity")
    _require(absorptivity is not None and 0.0 < absorptivity <= 1.0,
              f"{spacecraft}: thermal sensor {sensor.name!r} needs params['absorptivity'] in (0, 1]")
    emissivity = sensor.params.get("emissivity")
    _require(emissivity is not None and 0.0 < emissivity <= 1.0,
              f"{spacecraft}: thermal sensor {sensor.name!r} needs params['emissivity'] in (0, 1]")
    measurement_fault_mode = sensor.params.get("measurement_fault_mode", "none")
    _THERMAL_FAULT_MODES = ("none", "stuck_current", "stuck_value", "spiking")
    _require(measurement_fault_mode in _THERMAL_FAULT_MODES,
              f"{spacecraft}: thermal sensor {sensor.name!r} has an unrecognized "
              f"params['measurement_fault_mode'] {measurement_fault_mode!r} -- must be one of "
              f"{_THERMAL_FAULT_MODES}")


def _validate_schema_17_sensor(spacecraft: str, sensor) -> None:
    """The params of a ``gnss_receiver``, ``fine_sun_sensor`` or
    ``accelerometer`` (schema 18, ``engine.sensor_models``)."""
    params, where = sensor.params, f"{spacecraft}: {sensor.kind} {sensor.name!r}"
    if sensor.kind == "fine_sun_sensor":
        _require(_is_direction_vector(params.get("nHat_B")),
                 f"{where} needs params['nHat_B'] as a non-zero [x, y, z] boresight")
        _require(params.get("x_axis_B") is None or _is_direction_vector(params["x_axis_B"]),
                 f"{where}: params['x_axis_B'] must be a non-zero [x, y, z]")
        _require(_number_in(params, "fov_deg", 0.0, 180.0, low_open=True),
                 f"{where}: params['fov_deg'] must be in (0, 180] deg (the full cone)")
        for key in ("noise_arcsec", "lsb_arcsec"):
            _require(_number_in(params, key, 0.0, 36000.0), f"{where}: params['{key}'] must be in [0, 36000] arcsec")
    elif sensor.kind == "gnss_receiver":
        _require(params.get("nHat_B") is None or _is_direction_vector(params["nHat_B"]),
                 f"{where}: params['nHat_B'] (the antenna's direction) must be a non-zero [x, y, z]")
        _require(_number_in(params, "position_noise_m", 0.0, 1.0e5), f"{where}: params['position_noise_m'] must be "
                 "in [0, 1e5] m")
        _require(_number_in(params, "velocity_noise_m_s", 0.0, 1.0e3), f"{where}: params['velocity_noise_m_s'] must "
                 "be in [0, 1e3] m/s")
        _require(_number_in(params, "update_interval_s", 0.0, 86400.0, low_open=True),
                 f"{where}: params['update_interval_s'] must be in (0, 86400] s")
        _require(_number_in(params, "max_altitude_km", 0.0, 1.0e6, low_open=True),
                 f"{where}: params['max_altitude_km'] must be in (0, 1e6] km")
        _require(_number_in(params, "max_zenith_angle_deg", 0.0, 180.0, low_open=True),
                 f"{where}: params['max_zenith_angle_deg'] must be in (0, 180] deg")
    else:  # accelerometer
        _require(_number_in(params, "noise_m_s2", 0.0, 1.0e3), f"{where}: params['noise_m_s2'] must be in [0, 1e3] "
                 "m/s^2")
        _require(params.get("bias_m_s2") is None or _finite_vector(params["bias_m_s2"]),
                 f"{where}: params['bias_m_s2'] must be a finite [x, y, z] in m/s^2")
        _require(_number_in(params, "saturation_m_s2", 0.0, 1.0e7, low_open=True),
                 f"{where}: params['saturation_m_s2'] must be in (0, 1e7] m/s^2")
        _require(_number_in(params, "lsb_m_s2", 0.0, 1.0e3), f"{where}: params['lsb_m_s2'] must be in [0, 1e3] m/s^2")


def _validate_cmg(spacecraft: str, actuator) -> None:
    """The params of a ``control_moment_gyro`` (schema 19, ``engine.cmg``)."""
    params, where = actuator.params, f"{spacecraft}: control_moment_gyro {actuator.name!r}"
    gimbal, spin = params.get("gimbal_axis_b"), params.get("spin_axis_b")
    _require(_is_direction_vector(gimbal), f"{where} needs params['gimbal_axis_b'] as a non-zero [x, y, z]")
    _require(_is_direction_vector(spin), f"{where} needs params['spin_axis_b'] as a non-zero [x, y, z] (the wheel's "
             "spin axis at gimbal angle 0)")
    g = [float(v) for v in gimbal]
    w = [float(v) for v in spin]
    cos = abs(sum(a * b for a, b in zip(g, w))) / (math.sqrt(sum(a * a for a in g)) * math.sqrt(sum(b * b for b in w)))
    _require(cos < 0.01, f"{where}: params['spin_axis_b'] must be at right angles to params['gimbal_axis_b']")
    for key, high in (("wheel_inertia_kg_m2", 100.0), ("gimbal_inertia_kg_m2", 100.0)):
        _require(params.get(key) is not None and _number_in(params, key, 0.0, high, low_open=True),
                 f"{where} needs params['{key}'] in (0, {high:g}] kg*m^2")
    speed = params.get("wheel_speed_rpm")
    _require(_is_finite_number(speed) and speed != 0 and abs(speed) <= 1.0e5,
             f"{where} needs params['wheel_speed_rpm'], the wheel's nominal speed, non-zero and at most 1e5 rpm")
    _require(_number_in(params, "mass_kg", 0.0, 1.0e4), f"{where}: params['mass_kg'] must be in [0, 1e4] kg")
    _require(_number_in(params, "max_gimbal_rate_deg_s", 0.0, 3600.0),
             f"{where}: params['max_gimbal_rate_deg_s'] must be in [0, 3600] deg/s (0: no limit)")
    _require(_number_in(params, "initial_gimbal_angle_deg", -360.0, 360.0),
             f"{where}: params['initial_gimbal_angle_deg'] must be in [-360, 360] deg")
    _require(params.get("position_b") is None or _finite_vector(params["position_b"]),
             f"{where}: params['position_b'] must be a finite [x, y, z] in m")


def _validate_control_actuators(sc, kinds: set) -> None:
    """Control moment gyros (schema 19) and torque rods against the other
    actuators and the flight software mode, and a ``spinStabilised`` or
    ``momentumBias`` mode's own needs."""
    if "control_moment_gyro" in kinds:
        for actuator in sc.actuators:
            if actuator.kind == "control_moment_gyro":
                _validate_cmg(sc.name, actuator)
        cmgs = sum(1 for a in sc.actuators if a.kind == "control_moment_gyro")
        _require(cmgs >= 2, f"{sc.name}: control moment gyros come at least in pairs (got {cmgs}); the "
                 "steering law needs two or more")
        _require(not kinds & {"reaction_wheel", "thruster", "magnetic_torque_rod"},
                 f"{sc.name}: control moment gyros are the only control-torque actuators simulated on a "
                 "spacecraft; remove its reaction wheels, thrusters and torque rods")
        _require(sc.fsw_mode not in SCHEMA_18_FSW_MODES,
                 f"{sc.name}: fsw_mode {sc.fsw_mode!r} has its own actuators; control moment gyros follow "
                 "the pointing modes (mrpFeedback)")
    if sc.fsw_mode in SCHEMA_18_FSW_MODES:
        _validate_schema_18_mode(sc)
    if sc.detumble is not None:
        _validate_detumble(sc, kinds)
    if "magnetic_torque_rod" in kinds and sc.fsw_mode != "momentumBias" and sc.detumble is None:
        _require(sc.magnetic_momentum_management is not None,
                  f"{sc.name}: 'magnetic_torque_rod' actuators need magnetic_momentum_management set "
                  "(their only other role is a detumble); set one of them, or remove the magnetic_torque_rod "
                  "actuator(s)")


def _validate_detumble(sc, kinds: set) -> None:
    """``detumble`` (schema 37, decision BD-2): torque rods, and a
    pointing mode with reaction wheels to hand over to."""
    sc.detumble.validate(sc.name)
    _require("magnetic_torque_rod" in kinds,
             f"{sc.name}: detumble needs at least one 'magnetic_torque_rod' actuator")
    _require("control_moment_gyro" not in kinds and ("thruster" not in kinds or "reaction_wheel" in kinds),
             f"{sc.name}: detumble hands over to reaction wheels; thrusters or control moment gyros as the "
             "control actuators are not supported with it")
    _require(sc.fsw_mode not in DETUMBLE_EXCLUDED_FSW_MODES,
             f"{sc.name}: fsw_mode {sc.fsw_mode!r} drives its own actuators from the start; detumble hands "
             "over to a pointing mode with reaction wheels")
    _require(bool(sc.fsw_mode) and "reaction_wheel" in kinds,
             f"{sc.name}: detumble needs an fsw_mode and reaction wheels to hand over to")


def _validate_facet_shadowing(sc) -> None:
    """``facet_shadowing`` (schema 22, decision FS-2): the facets it cuts and
    the 3D model that shades them."""
    if not sc.facet_shadowing:
        return
    _require(isinstance(sc.facet_shadowing, bool), f"{sc.name}: facet_shadowing must be true or false")
    _require(bool(sc.facets), f"{sc.name}: facet_shadowing needs facets, the plates it shades")
    _require(sc.model is not None, f"{sc.name}: facet_shadowing needs a 3D model (model), whose parts cast "
             "the shadows")
    _require(sc.enable_drag or sc.enable_srp, f"{sc.name}: facet_shadowing shades the drag and the solar "
             "radiation pressure: enable at least one of them")


def _validate_earth_radiation_pressure(sc) -> None:
    """``earth_radiation_pressure`` (schema 34, decision ERP-5): the
    optical properties it pushes on are the solar radiation pressure's."""
    if not sc.earth_radiation_pressure:
        return
    _require(isinstance(sc.earth_radiation_pressure, bool),
             f"{sc.name}: earth_radiation_pressure must be true or false")
    _require(sc.enable_srp, f"{sc.name}: earth_radiation_pressure pushes on the solar radiation pressure's area "
             "and coefficient (or its facets): set enable_srp too")


def _validate_slosh(sc) -> None:
    """A spacecraft's slosh modes (schema 20): each mode, unique names, and
    the arrays, slosh masses and moving segments lighter than the whole dry
    spacecraft."""
    for mode in sc.slosh:
        mode.validate(sc.name)
    slosh_names = [mode.name for mode in sc.slosh]
    _require(len(set(slosh_names)) == len(slosh_names), f"{sc.name}: slosh mode names must be unique")
    _require(sum(array.mass_kg for array in sc.solar_arrays) + sum(mode.mass_kg for mode in sc.slosh)
             < sc.dry_mass_kg,
             f"{sc.name}: the solar arrays and slosh masses weigh as much as dry_mass_kg or more -- "
             "dry_mass_kg is the whole spacecraft, those included")
    segments = arms_schema.all_segments(sc)
    _require(not segments or sum(part.mass_kg for part in [*sc.solar_arrays, *sc.slosh, *segments]) < sc.dry_mass_kg,
             f"{sc.name}: the solar arrays, slosh masses and moving segments weigh as much as dry_mass_kg or more -- "
             "dry_mass_kg is the whole spacecraft, those included")


_TIME_CONSTANT_KEYS = {
    "spinStabilised": ("precession_time_constant_s", "nutation_time_constant_s", "spin_rate_time_constant_s"),
    "momentumBias": ("pitch_time_constant_s", "roll_yaw_time_constant_s", "nutation_time_constant_s",
                     "wheel_speed_time_constant_s"),
}


def _validate_schema_18_mode(sc) -> None:
    """``fsw_mode`` ``spinStabilised`` or ``momentumBias`` (schema 19,
    ``engine.attitude_modes``, decisions ATM-1 to ATM-4): its
    ``fsw_params`` and the actuators it drives."""
    params, where = sc.fsw_params, f"{sc.name}: fsw_mode {sc.fsw_mode!r}"
    kinds = [a.kind for a in sc.actuators]
    for key in _TIME_CONSTANT_KEYS[sc.fsw_mode]:
        _require(_number_in(params, key, 0.0, 1.0e7, low_open=True), f"{where}: fsw_params['{key}'] must be in "
                 "(0, 1e7] s")
    if sc.fsw_mode == "spinStabilised":
        _require(params.get("spin_axis_b") is None or _is_direction_vector(params["spin_axis_b"]),
                 f"{where}: fsw_params['spin_axis_b'] must be a non-zero [x, y, z]")
        _require(params.get("spin_axis_target_n") is None or _is_direction_vector(params["spin_axis_target_n"]),
                 f"{where}: fsw_params['spin_axis_target_n'] must be a non-zero [x, y, z]")
        _require(_number_in(params, "spin_rate_rpm", -600.0, 600.0), f"{where}: fsw_params['spin_rate_rpm'] must be "
                 "in [-600, 600] rpm")
        _require(_number_in(params, "max_torque_nm", 0.0, 1.0e4), f"{where}: fsw_params['max_torque_nm'] must be in "
                 "[0, 1e4] N*m (0: no limit)")
        _require(isinstance(params.get("point_spin_axis_at_sun", False), bool),
                 f"{where}: fsw_params['point_spin_axis_at_sun'] must be true or false")
        _require(all(kind == "thruster" for kind in kinds),
                 f"{where} drives thrusters or, without actuators, an ideal torque; remove its "
                 f"{', '.join(sorted({k for k in kinds if k != 'thruster'}))} actuators")
        return
    wheels = [a for a in sc.actuators if a.kind == "reaction_wheel"]
    _require(len(wheels) == 1, f"{where} needs exactly one reaction_wheel, the bias wheel (got {len(wheels)})")
    _require(all(kind in ("reaction_wheel", "magnetic_torque_rod") for kind in kinds),
             f"{where} drives one reaction wheel and, optionally, magnetic torque rods; remove the other actuators")
    _require(sc.momentum_dumping is None and sc.magnetic_momentum_management is None,
             f"{where} holds its wheel's speed itself (with torque rods); remove momentum_dumping and "
             "magnetic_momentum_management")
    speed = wheels[0].params.get("Omega")
    _require(_is_finite_number(speed) and speed != 0,
             f"{where}: the bias wheel {wheels[0].name!r} needs params['Omega'], its bias speed in rpm, non-zero")
    nadir = params.get("nadir_axis_b", [0.0, 0.0, 1.0])
    _require(_is_direction_vector(nadir), f"{where}: fsw_params['nadir_axis_b'] must be a non-zero [x, y, z]")
    g = [float(v) for v in wheels[0].params["gsHat_B"]]
    n = [float(v) for v in nadir]
    cos = abs(sum(a * b for a, b in zip(g, n))) / (math.sqrt(sum(a * a for a in g)) * math.sqrt(sum(b * b for b in n)))
    _require(cos < 0.01, f"{where}: fsw_params['nadir_axis_b'] must be at right angles to the bias wheel's axis "
             "(gsHat_B)")


@dataclass
class SensorConfig:
    """One sensor instance. ``kind`` is one of :data:`SUPPORTED_SENSOR_KINDS`
    (see the capability matrix for which Basilisk module each one maps to:
    ``starTracker``, ``imuSensor``, ``coarseSunSensor``, ``magnetometer``,
    ``sensorThermal`` -- see :data:`SUPPORTED_SENSOR_KINDS`'s own comment
    for ``"thermal"``'s extra ``tempMeasurement`` measurement-noise layer).
    ``params`` is an open dict of module-specific settings (noise std devs,
    mounting direction, ...) -- kept generic here rather than one dataclass
    per sensor type so new sensor kinds can be added without another schema
    migration; :meth:`SpacecraftConfig.validate` checks the kind-specific
    params it can check early (e.g. ``coarse_sun_sensor`` needs ``nHat_B``).

    ``simpleNav`` (the truth-to-navigation-message bridge every FSW mode
    needs) is deliberately NOT a selectable sensor kind here: engine.service
    creates exactly one automatically for any spacecraft with ``fsw_mode``
    set, since every FSW guidance mode needs it and it is not itself a
    piece of hardware the user configures.
    """

    kind: str
    name: str
    params: dict = field(default_factory=dict)
    mount: MountConfig | None = None  # where it sits on the 3D model; written only when set


@dataclass
class ActuatorConfig:
    """One actuator instance. ``kind`` is one of
    :data:`SUPPORTED_ACTUATOR_KINDS`. See :class:`SensorConfig` for why
    ``params`` is an open dict, and the module-level note above
    :data:`SUPPORTED_ACTUATOR_KINDS` for why ``"thruster"``/
    ``"magnetic_torque_rod"`` are accepted here but rejected by
    engine.service at run time.
    """

    kind: str
    name: str
    params: dict = field(default_factory=dict)
    mount: MountConfig | None = None  # where it sits on the 3D model; written only when set


#: A new power budget's panel efficiency [-]: the spacecraft editor's, and
#: an IDM-CIC import's when it makes one (the file does not give it).
DEFAULT_PANEL_EFFICIENCY = 0.29  # [-]


@dataclass
class PowerConfig:
    """A spacecraft's power budget: a body-fixed solar panel, a constant
    "bus" housekeeping load, and a battery -- Basilisk's real
    ``simpleSolarPanel``/``simplePowerSink``/``simpleBattery`` modules
    (see ``engine.service``, ported from the same wiring pattern
    ``../missionAnalysis/power_budget.py`` already uses), not an
    analytical estimate: generated power depends on the scenario's actual
    simulated attitude (panel-normal-to-sun angle) and eclipse state, so
    this needs a spacecraft's orbit to actually pass through sunlight and
    shadow -- there is no separate "power budget mode" to turn on beyond
    setting this field. ``None`` (the default) means no power budget is
    simulated for that spacecraft at all, matching every scenario written
    before this field existed.
    """

    panel_area_m2: float  # [m^2] total deployed solar panel area
    panel_efficiency: float  # [-] fraction of incident solar power converted to electrical power, 0 < x <= 1
    panel_normal_b: list = field(default_factory=lambda: [0.0, 0.0, 1.0])  # body-frame unit vector
    bus_idle_power_w: float = 0.0  # [W] constant always-on avionics/thermal/ADCS housekeeping load
    battery_capacity_wh: float = 100.0  # [W*hr]
    battery_initial_soc: float = 1.0  # [-] initial state of charge, fraction of capacity, 0 <= x <= 1

    def validate(self, spacecraft_name: str) -> None:
        # Design-philosophy audit finding (docs/ux_audit.md, "units
        # enforced only by naming convention"): a plain, generous
        # upper-bound plausibility check -- 2000 m^2 is already far
        # larger than any real single spacecraft's solar array (ISS's
        # own combined 8 arrays total ~2500 m^2, and this field is ONE
        # spacecraft here) -- catches the likely magnitude typo (a
        # units mixup, e.g. cm^2 typed where m^2 was meant) without
        # rejecting anything physically real. Not a type-level unit
        # system (see that finding's own "decision needed" in
        # docs/ux_roadmap.md) -- just a sanity floor/ceiling, same
        # spirit as panel_efficiency's existing (0, 1] check just below.
        _require(0.0 < self.panel_area_m2 <= 2000.0,
                  f"{spacecraft_name}: power.panel_area_m2 must be in (0, 2000] m^2 -- if your intended "
                  "value is outside this range, check for a units mixup (e.g. cm^2 instead of m^2)")
        _require(0.0 < self.panel_efficiency <= 1.0,
                  f"{spacecraft_name}: power.panel_efficiency must be in (0, 1]")
        _require(_is_direction_vector(self.panel_normal_b),
                  f"{spacecraft_name}: power.panel_normal_b must be a non-zero, finite 3-element [x, y, z] list")
        _require(self.bus_idle_power_w >= 0, f"{spacecraft_name}: power.bus_idle_power_w must be >= 0")
        _require(0.0 < self.battery_capacity_wh <= 1.0e6,
                  f"{spacecraft_name}: power.battery_capacity_wh must be in (0, 1e6] W*hr -- if your "
                  "intended value is outside this range, check for a units mixup (e.g. Wh entered as J)")
        _require(0.0 <= self.battery_initial_soc <= 1.0,
                  f"{spacecraft_name}: power.battery_initial_soc must be in [0, 1]")


@dataclass
class RFLinkConfig:
    """A spacecraft's downlink transmitter and antenna, for the link margin
    (``engine.link_budget``): a free-space-path-loss Eb/N0 budget, first
    ported from ``../missionAnalysis``'s
    ``run_constellation_mission.py::_rf_link_margin_db()``, evaluated at the
    real simulated slant range of ``engine.service``'s ground-station access
    analysis. No atmospheric, rain or coding-gain term is modelled;
    ``implementation_loss_db`` is a fixed allowance.

    The margin is not only reported:

    * **Pointing loss:** with ``antenna_beamwidth_deg`` set (and
      :class:`CommsPointingConfig`), the antenna's simulated pointing error
      costs ``12 * (error / beamwidth)^2`` dB, capped (``engine.link_budget``);
      with an ``antenna_pattern``
      other than ``"fixed"``, the gain toward the station follows the
      simulated attitude through that pattern.
    * **Downlink:** with a :class:`DataHandlingConfig`, data leaves the
      onboard storage at ``data_rate_bps`` only while the margin toward a
      station in view is at least ``link.required_margin_db``, 0 dB unless
      a project configuration sets it (``engine.data_handling``).

    ``None`` (the default) means no link margin is computed and no data is
    downlinked for that spacecraft.

    (Transparency audit 3.10: this docstring said there was no pointing loss
    and no effect on the simulation; both have been added since.)
    """

    tx_power_w: float  # [W] downlink transmitter RF output power
    frequency_hz: float  # [Hz] downlink carrier frequency
    data_rate_bps: float  # [bit/s] downlink data rate
    tx_antenna_gain_dbi: float = 0.0  # [dBi] spacecraft downlink antenna gain
    implementation_loss_db: float = 2.0  # [dB] combined pointing/polarization/implementation loss
    required_ebno_db: float = 6.0  # [dB] required Eb/N0 for the assumed modulation/coding
    # [deg] half-power beamwidth of the spacecraft's downlink antenna pattern.
    # None (the default) keeps every existing scenario's exact prior behavior
    # (no pointing-loss term at all -- same as before this field existed).
    # Set together with CommsPointingConfig to make the link margin respond
    # to the spacecraft's own actual achieved antenna pointing error (see
    # engine.link_budget's module docstring for the parabolic-pattern
    # approximation this applies: L_point_dB = 12*(pointing_error_deg /
    # antenna_beamwidth_deg)^2, the standard textbook falloff for a
    # Gaussian/parabolic-reflector main lobe).
    antenna_beamwidth_deg: float | None = None
    # How the spacecraft antenna's gain falls off away from boresight, used
    # wherever the downlink is evaluated live (engine.data_handling's link
    # gate: a DataHandlingConfig, or any pattern other than "fixed"):
    #   "fixed"  -- tx_antenna_gain_dbi in every direction (minus the
    #               antenna_beamwidth_deg pointing loss above, if set);
    #   "cosine" -- a patch antenna: gain G0*cos^n(theta) in front of the
    #               ground plane, n from the peak gain (engine.link_budget.
    #               cosine_exponent), antenna_front_to_back_db below the
    #               peak behind it;
    #   "table"  -- antenna_gain_table, read off the antenna's datasheet.
    antenna_pattern: str = "fixed"
    # [off-boresight angle deg, gain dBi] pairs, angles rising from 0;
    # linear in dB between them, the last gain beyond the last angle.
    antenna_gain_table: list = field(default_factory=list)
    antenna_front_to_back_db: float = 15.0  # [dB] "cosine" only: gain behind the ground plane, below the peak
    # Body-frame boresight of the downlink antenna. None falls back to
    # comms_pointing.antenna_boresight_b; "cosine" and "table" need one of
    # the two, since the gain then depends on the real attitude.
    antenna_boresight_b: list | None = None
    # Where the antenna sits on the 3D model (its boresight and beamwidth
    # default to the two above); written only when set.
    antenna_mount: MountConfig | None = None

    def validate(self, spacecraft_name: str) -> None:
        # Generous plausibility ceiling (docs/ux_audit.md, "units
        # enforced only by naming convention") -- 10 kW is already far
        # above any real spacecraft downlink transmitter (typically well
        # under 100 W); catches a likely magnitude typo without
        # rejecting anything physically real.
        _require(0.0 < self.tx_power_w <= 1.0e4,
                  f"{spacecraft_name}: rf_link.tx_power_w must be in (0, 1e4] W -- if your intended value "
                  "is outside this range, check for a units mixup (e.g. mW instead of W)")
        _require(self.frequency_hz > 0, f"{spacecraft_name}: rf_link.frequency_hz must be > 0")
        _require(self.data_rate_bps > 0, f"{spacecraft_name}: rf_link.data_rate_bps must be > 0")
        _require(self.implementation_loss_db >= 0,
                  f"{spacecraft_name}: rf_link.implementation_loss_db must be >= 0")
        _require(self.antenna_beamwidth_deg is None or self.antenna_beamwidth_deg > 0,
                  f"{spacecraft_name}: rf_link.antenna_beamwidth_deg must be None or > 0")
        _require(self.antenna_pattern in SUPPORTED_ANTENNA_PATTERNS,
                  f"{spacecraft_name}: rf_link.antenna_pattern must be one of {SUPPORTED_ANTENNA_PATTERNS}")
        if self.antenna_pattern == "cosine":
            # cos^n over the forward hemisphere has directivity 2(n + 1):
            # n >= 0 needs a peak gain of at least 2 (3.01 dBi).
            _require(self.tx_antenna_gain_dbi >= _MIN_COSINE_GAIN_DBI,
                      f"{spacecraft_name}: rf_link.tx_antenna_gain_dbi must be >= 3.01 dBi for a \"cosine\" "
                      "(patch) pattern -- a lower peak gain is not a patch; use \"fixed\" or a gain table")
            _require(_is_finite_number(self.antenna_front_to_back_db) and self.antenna_front_to_back_db >= 0,
                      f"{spacecraft_name}: rf_link.antenna_front_to_back_db must be >= 0")
        if self.antenna_pattern == "table":
            table = self.antenna_gain_table
            _require(isinstance(table, list) and len(table) >= 2
                      and all(isinstance(row, (list, tuple)) and len(row) == 2
                              and all(_is_finite_number(v) for v in row) for row in table),
                      f"{spacecraft_name}: rf_link.antenna_gain_table needs at least two "
                      "[off-boresight angle deg, gain dBi] pairs")
            angles = [row[0] for row in table]
            _require(angles[0] == 0 and all(b > a for a, b in zip(angles, angles[1:])) and angles[-1] <= 180,
                      f"{spacecraft_name}: rf_link.antenna_gain_table angles must start at 0 deg and rise "
                      "to at most 180 deg")
        _require(self.antenna_boresight_b is None or _is_direction_vector(self.antenna_boresight_b),
                  f"{spacecraft_name}: rf_link.antenna_boresight_b must be None or a non-zero, finite "
                  "3-element [x, y, z] list")


@dataclass
class CommsPointingConfig:
    """Automatic, geometry-driven attitude mode switching between Sun
    -pointing (the spacecraft's normal operating state) and ground
    -station antenna pointing (whenever this spacecraft is in real,
    simulated access to ``target_ground_station``) --
    ``engine.fsw.build_comms_pointing``'s mode arbitrator.

    When set, this field OWNS the spacecraft's attitude control --
    ``fsw_mode`` must be left ``None`` (``Scenario.validate()`` enforces
    this), since there is no single static guidance mode to combine it
    with. Internally this builds BOTH a ``sunSafePoint`` chain (tracking
    the real, live sun ephemeris, same as setting ``fsw_mode:
    "sunSafePoint"`` directly would) and a ``locationPointing`` chain
    targeting ``target_ground_station`` (same as ``fsw_mode:
    "locationPointing"`` with ``fsw_params['target_ground_station']``
    would), then switches which one feeds the shared ``mrpFeedback``
    control loop based on the REAL ``groundLocation.GroundLocation``
    access state for that station -- never a fixed/manually-specified
    time window. Only the attitude REFERENCE switches; the spacecraft's
    own integrated attitude state is untouched by the switch itself, so
    the existing closed-loop controller physically slews from one
    target to the other across the transition, exactly like commanding
    any other new reference -- there is no instantaneous attitude jump.

    ``comms_power_w`` (if set) draws that much additional electrical
    power -- via its own ``simplePowerSink``, on top of whatever
    ``PowerConfig.bus_idle_power_w`` already draws -- for exactly as
    long as the ground-station-pointing mode is actually active, a
    stand-in for a downlink transmitter's own power draw. Requires
    ``SpacecraftConfig.power`` to also be set (nothing to draw from
    otherwise); leave ``comms_power_w`` at its default ``0.0`` to model
    the attitude-switching behavior alone with no extra power draw.
    """

    target_ground_station: str
    antenna_boresight_b: list = field(default_factory=lambda: [0.0, 0.0, 1.0])  # body-frame unit vector
    # None (the default) falls back to PowerConfig.panel_normal_b (the
    # solar panel's own normal is the natural Sun-pointing axis whenever
    # a power budget is also configured); with no power budget, falls
    # back to [0, 0, 1]. Set explicitly to point a DIFFERENT body axis
    # at the sun than the panel normal.
    sun_pointing_axis_b: list | None = None
    comms_power_w: float = 0.0  # [W] additional transmitter draw while ground-station-pointing is active

    def validate(self, spacecraft_name: str) -> None:
        _require(bool(self.target_ground_station),
                  f"{spacecraft_name}: comms_pointing.target_ground_station must not be empty")
        _require(_is_direction_vector(self.antenna_boresight_b),
                  f"{spacecraft_name}: comms_pointing.antenna_boresight_b must be a non-zero, finite 3-element "
                  "[x, y, z] list")
        _require(self.sun_pointing_axis_b is None or _is_direction_vector(self.sun_pointing_axis_b),
                  f"{spacecraft_name}: comms_pointing.sun_pointing_axis_b must be None or a non-zero, finite "
                  "3-element [x, y, z] list")
        _require(self.comms_power_w >= 0, f"{spacecraft_name}: comms_pointing.comms_power_w must be >= 0")


MAX_DATA_NAME_CHARS = 127  # Basilisk's DataNodeUsageMsgPayload.dataName is char[128]


@dataclass
class InstrumentConfig:
    """One source of onboard data -- a payload instrument, or the
    platform's housekeeping telemetry -- as Basilisk's
    ``simpleInstrument``: a constant data rate, so give the instrument's
    orbit-average rate if it does not run all the time."""

    name: str
    data_rate_bps: float  # [bit/s]
    power_w: float = 0.0  # [W] constant electrical draw; needs SpacecraftConfig.power when > 0
    initial_data_gbit: float = 0.0  # [Gbit] already in the instrument's memory partition at the start

    def validate(self, spacecraft_name: str) -> None:
        label = f"{spacecraft_name}: data_handling instrument {self.name!r}"
        _require(bool(self.name), f"{spacecraft_name}: every data_handling instrument needs a name of 1 to "
                                  f"{MAX_DATA_NAME_CHARS} characters")
        _require(len(self.name) <= MAX_DATA_NAME_CHARS,
                  f"{spacecraft_name}: every data_handling instrument needs a name of 1 to "
                  f"{MAX_DATA_NAME_CHARS} characters", "schema.data_name_length",
                  actual=f"{len(self.name)} characters", limit=f"{MAX_DATA_NAME_CHARS} characters")
        _require(_is_finite_number(self.data_rate_bps) and 0.0 < self.data_rate_bps <= 1.0e11,
                  f"{label}: data_rate_bps must be in (0, 1e11] bit/s")
        _require(_is_finite_number(self.power_w) and self.power_w >= 0, f"{label}: power_w must be >= 0")
        _require(_is_finite_number(self.initial_data_gbit) and self.initial_data_gbit >= 0,
                  f"{label}: initial_data_gbit must be >= 0")


@dataclass
class DataHandlingConfig:
    """Onboard data generation, storage and downlink (``engine.data_handling``),
    built from Basilisk's ``simpleInstrument``, ``partitionedStorageUnit``
    (one partition per instrument) and ``spaceToGroundTransmitter``.

    Data a full memory cannot take is lost. With ``SpacecraftConfig.rf_link``
    set, the transmitter downlinks at ``rf_link.data_rate_bps`` to any
    ground station whose link closes: in access, and with a non-negative
    Eb/N0 margin for the real slant range and the antenna's gain toward the
    station (``rf_link.antenna_pattern``). Without ``rf_link`` nothing is
    downlinked and the memory only fills.
    """

    storage_capacity_gbit: float  # [Gbit] 8 Gbit = 1 GB
    instruments: list = field(default_factory=list)  # InstrumentConfig
    transmitter_power_w: float = 0.0  # [W] DC draw while transmitting; needs SpacecraftConfig.power when > 0

    def validate(self, spacecraft_name: str) -> None:
        _require(_is_finite_number(self.storage_capacity_gbit) and 0.0 < self.storage_capacity_gbit <= 1.0e6,
                  f"{spacecraft_name}: data_handling.storage_capacity_gbit must be in (0, 1e6] Gbit")
        _require(len(self.instruments) > 0,
                  f"{spacecraft_name}: data_handling needs at least one instrument (housekeeping counts)")
        for instrument in self.instruments:
            instrument.validate(spacecraft_name)
        names = [instrument.name for instrument in self.instruments]
        _require(len(set(names)) == len(names), f"{spacecraft_name}: data_handling instrument names must be unique")
        initial = sum(instrument.initial_data_gbit for instrument in self.instruments)
        _require(initial <= self.storage_capacity_gbit,
                  f"{spacecraft_name}: data_handling instruments start with {initial:g} Gbit, more than the "
                  f"{self.storage_capacity_gbit:g} Gbit storage capacity")
        _require(_is_finite_number(self.transmitter_power_w) and self.transmitter_power_w >= 0,
                  f"{spacecraft_name}: data_handling.transmitter_power_w must be >= 0")

    @property
    def needs_power(self) -> bool:
        return self.transmitter_power_w > 0 or any(i.power_w > 0 for i in self.instruments)


DEFAULT_DRIVE_MAX_RATE_DEG_S = 0.5  # [deg/s] SolarArrayConfig.drive_max_rate_deg_s (decision SAD-3)
DEFAULT_DRIVE_ELEVATION_LIMIT_DEG = 60.0  # [deg] SolarArrayConfig.drive_elevation_limit_deg (decision SAD-9)


@dataclass
class SolarArrayConfig:
    """A deployed solar array that flexes: a rigid flat panel on a
    torsional spring-damper hinge at its root (Basilisk's
    ``hingedRigidBodyStateEffector``, the Allard, Schaub and Piggott hinged
    panel model of a structure's first flexing mode). Its mass and inertia
    move with it and act on the hub, so slews and torques excite it and
    its oscillation shows in the hub's attitude.

    The hinge stiffness and damping come from ``first_mode_hz`` and
    ``damping_ratio``: the array's first bending frequency with the hub
    held fixed (cantilevered), as a structural analysis or test gives it.
    Free in orbit, the hub swings with the array, so the coupled frequency
    the run shows is somewhat higher.

    ``mass_kg`` is part of ``SpacecraftConfig.dry_mass_kg`` (the hub gets
    the rest); ``SpacecraftConfig.inertia_kg_m2`` is the hub's own, without
    the arrays. With ``generates_power`` and a power budget, the array is
    a solar panel of ``span_m * width_m`` facing ``normal_b``, following its
    own flexed orientation.

    ``drive`` "sun_tracking" (schema 11, decision SAD-1) puts a solar array
    drive at the root: the array then turns about ``deploy_direction_b``
    so that its cell side faces the Sun as closely as that one axis
    allows, at no more than ``drive_max_rate_deg_s``, and still flexes
    about its hinge (Basilisk's ``spinningBodyTwoDOFStateEffector``,
    ``engine.array_drive``). ``drive_initial_angle_deg`` is the drive's
    angle at the start, positive about ``deploy_direction_b`` (right
    hand): a "fixed" array with a non-zero angle is held turned by it.
    With "fixed" and angle 0 (the defaults) the array is as before, and
    none of the three fields is written to the file.

    A Sun-tracking drive can have end stops (``drive_min_angle_deg`` and
    ``drive_max_angle_deg``, both or neither, decision SAD-8): it then
    turns only between them, and goes the way round that stays between
    them. "sun_tracking_two_axis" (decision SAD-9) also tips the array
    about its hinge line, within ``drive_elevation_limit_deg`` of the
    unturned panel, from ``drive_initial_elevation_deg``; the panel still
    flexes about that line. ``drive_power_w`` is what the drive's motor
    and electronics draw from the battery while it tracks (decision
    SAD-10). Each of these is written only when set.
    """

    name: str
    mass_kg: float  # [kg]
    span_m: float  # [m] hinge to tip
    width_m: float  # [m] along the hinge
    hinge_position_b: list  # [m] body frame
    deploy_direction_b: list  # body-frame direction from the hinge to the tip
    normal_b: list  # body-frame normal of the cell side, perpendicular to deploy_direction_b
    first_mode_hz: float  # [Hz] first bending frequency, hub held fixed
    damping_ratio: float  # [-] of that mode
    initial_deflection_deg: float = 0.0  # [deg] about the hinge, positive toward normal_b
    initial_rate_deg_s: float = 0.0  # [deg/s]
    generates_power: bool = True
    drive: str = "fixed"  # one of SOLAR_ARRAY_DRIVES: "fixed", or "sun_tracking" (turned toward the Sun)
    drive_max_rate_deg_s: float = DEFAULT_DRIVE_MAX_RATE_DEG_S  # [deg/s] the drive's fastest turn
    drive_initial_angle_deg: float = 0.0  # [deg] the drive's angle at the start, about deploy_direction_b
    drive_min_angle_deg: float | None = None  # [deg] end stop, with drive_max_angle_deg; None: none (a slip ring)
    drive_max_angle_deg: float | None = None  # [deg] end stop, with drive_min_angle_deg
    drive_elevation_limit_deg: float = DEFAULT_DRIVE_ELEVATION_LIMIT_DEG  # [deg] two-axis: the farthest it tips
    drive_initial_elevation_deg: float = 0.0  # [deg] two-axis: the tip at the start, about the hinge line
    drive_power_w: float = 0.0  # [W] drawn from the battery while the drive tracks

    def validate(self, spacecraft_name: str) -> None:
        label = f"{spacecraft_name}: solar array {self.name!r}"
        _require(bool(self.name), f"{spacecraft_name}: every solar array needs a name")
        for key in ("mass_kg", "span_m", "width_m", "first_mode_hz"):
            value = getattr(self, key)
            _require(_is_finite_number(value) and value > 0, f"{label}: {key} must be > 0")
        _require(self.span_m <= 100.0 and self.width_m <= 100.0,
                  f"{label}: span_m and width_m must be at most 100 m -- check for a units mixup")
        _require(self.first_mode_hz <= 100.0, f"{label}: first_mode_hz must be at most 100 Hz")
        _require(_is_finite_number(self.damping_ratio) and 0.0 <= self.damping_ratio < 1.0,
                  f"{label}: damping_ratio must be in [0, 1)")
        for key in ("hinge_position_b",):
            vector = getattr(self, key)
            _require(isinstance(vector, list) and len(vector) == 3 and all(_is_finite_number(v) for v in vector),
                      f"{label}: {key} must be a finite 3-element [x, y, z] list")
        for key in ("deploy_direction_b", "normal_b"):
            _require(_is_direction_vector(getattr(self, key)),
                      f"{label}: {key} must be a non-zero, finite 3-element [x, y, z] list")
        e = [v / math.sqrt(sum(c * c for c in self.deploy_direction_b)) for v in self.deploy_direction_b]
        n = [v / math.sqrt(sum(c * c for c in self.normal_b)) for v in self.normal_b]
        _require(abs(sum(a * b for a, b in zip(e, n))) < 1e-3,
                  f"{label}: normal_b must be perpendicular to deploy_direction_b (the hinge runs along both "
                  "faces' common edge)")
        for key in ("initial_deflection_deg", "initial_rate_deg_s"):
            _require(_is_finite_number(getattr(self, key)), f"{label}: {key} must be a finite number")
        _require(abs(self.initial_deflection_deg) < 90.0, f"{label}: initial_deflection_deg must be within 90 deg")
        _require(self.drive in SOLAR_ARRAY_DRIVES,
                  f"{label}: drive must be one of {', '.join(SOLAR_ARRAY_DRIVES)}, got {self.drive!r}")
        _require(_is_finite_number(self.drive_max_rate_deg_s) and 0.0 < self.drive_max_rate_deg_s <= 10.0,
                  f"{label}: drive_max_rate_deg_s must be > 0 and at most 10 deg/s -- a solar array drive turns "
                  "slowly; check for a units mixup")
        _require(_is_finite_number(self.drive_initial_angle_deg) and abs(self.drive_initial_angle_deg) <= 360.0,
                  f"{label}: drive_initial_angle_deg must be a finite number within 360 deg")
        self._validate_drive_options(label)

    def _validate_drive_options(self, label: str) -> None:
        """End stops, the second axis and the drive's power (SAD-8 to SAD-10)."""
        tracking = self.drive in SUN_TRACKING_DRIVES
        low, high = self.drive_min_angle_deg, self.drive_max_angle_deg
        if low is not None or high is not None:
            if low is None or high is None:
                _require(False, f"{label}: set drive_min_angle_deg and drive_max_angle_deg together")
                return
            _require(all(_is_finite_number(v) and -180.0 <= v <= 180.0 for v in (low, high)),
                      f"{label}: drive_min_angle_deg and drive_max_angle_deg must be within 180 deg")
            _require(low < high, f"{label}: drive_min_angle_deg must be less than drive_max_angle_deg")
            _require(tracking, f"{label}: end stops need a Sun-tracking drive (a fixed drive does not turn)")
            _require(low <= self.drive_initial_angle_deg <= high,
                      f"{label}: drive_initial_angle_deg must be between the end stops")
        two_axis = self.drive == "sun_tracking_two_axis"
        limit = self.drive_elevation_limit_deg
        _require(_is_finite_number(limit) and 0.0 < limit <= 90.0,
                  f"{label}: drive_elevation_limit_deg must be > 0 and at most 90 deg")
        _require(_is_finite_number(self.drive_initial_elevation_deg)
                  and abs(self.drive_initial_elevation_deg) <= limit,
                  f"{label}: drive_initial_elevation_deg must be within drive_elevation_limit_deg")
        _require(two_axis or (limit == DEFAULT_DRIVE_ELEVATION_LIMIT_DEG and self.drive_initial_elevation_deg == 0.0),
                  f"{label}: drive_elevation_limit_deg and drive_initial_elevation_deg need drive "
                  "sun_tracking_two_axis")
        _require(abs(self.drive_initial_elevation_deg + self.initial_deflection_deg) < 90.0,
                  f"{label}: drive_initial_elevation_deg and initial_deflection_deg together must be within 90 deg")
        _require(_is_finite_number(self.drive_power_w) and 0.0 <= self.drive_power_w <= 1000.0,
                  f"{label}: drive_power_w must be at least 0 and at most 1000 W")
        _require(tracking or self.drive_power_w == 0.0,
                  f"{label}: drive_power_w needs a Sun-tracking drive (a fixed drive draws nothing)")

    @property
    def has_drive(self) -> bool:
        """True when the array sits on a drive (``engine.array_drive``):
        it tracks the Sun, or is held turned from its configured
        orientation; False for an array as before schema 11."""
        return self.drive != "fixed" or self.drive_initial_angle_deg != 0.0

    @property
    def has_end_stops(self) -> bool:
        """True when the drive turns only between end stops (SAD-8)."""
        return self.drive_min_angle_deg is not None


@dataclass
class StationKeepingConfig:
    """Automated altitude/semi-major-axis station-keeping for one
    spacecraft, with delta-V and propellant bookkeeping
    (``engine.orbit_maintenance``, ported from
    ``../missionAnalysis``'s ``AltitudeKeepingController``): fires a
    continuous low-thrust reboost burn (prograde, along the inertial
    velocity direction) whenever a smoothed altitude estimate decays past
    ``deadband_km`` below ``target_altitude_km``, holding the burn until
    altitude is restored -- simple deadband/hysteresis control, gated off
    during eclipse (approximates a solar-electric bus that can't run the
    thruster off battery alone) and inhibited once propellant is
    depleted. Propellant use is tracked via the rocket equation and fed
    back into the spacecraft's simulated mass every tick, so thrust-to
    -mass stays physically consistent as propellant burns off -- see
    ``SpacecraftConfig.dry_mass_kg``'s docstring for how that interacts
    with ``propellant_kg`` below.

    This assumes something is actually decaying the orbit -- with only
    point-mass gravity (this schema's default), altitude never decays and
    the burn simply never fires. Enable atmospheric drag
    (``SpacecraftConfig.enable_drag``) for this to have any effect.
    ``None`` (the default) means no station-keeping is simulated for that
    spacecraft.
    """

    target_altitude_km: float  # [km] altitude above the central body's equatorial radius to maintain
    deadband_km: float  # [km] how far below target_altitude_km before a reboost burn starts
    thrust_n: float  # [N] reboost thruster thrust
    isp_s: float  # [s] reboost thruster specific impulse
    propellant_kg: float  # [kg] initial propellant mass available for station-keeping
    eclipse_sunlit_threshold: float = 0.99  # [-] shadow factor above which the spacecraft is treated as sunlit
    # Thruster hardware/firing realism, shared by a co-located
    # phasing_keeping (one physical thruster) -- see
    # engine.orbit_maintenance.ThrusterOnTimeModel. 0.0 = an ideal thruster
    # that can fire for arbitrarily short times.
    min_on_time_s: float = 0.0  # [s] minimum firing duration (minimum impulse bit = thrust_n * min_on_time_s)
    # Gate firings so a multi-orbit, eclipse-interrupted burn doesn't
    # accumulate an eccentricity change (it waits for the balancing side
    # of the orbit instead).
    eccentricity_neutral_burns: bool = False

    def validate(self, spacecraft_name: str) -> None:
        _require(self.target_altitude_km > 0, f"{spacecraft_name}: station_keeping.target_altitude_km must be > 0")
        _require(math.isfinite(self.min_on_time_s) and 0.0 <= self.min_on_time_s <= 86400.0,
                  f"{spacecraft_name}: station_keeping.min_on_time_s must be in [0, 86400] s")
        _require(isinstance(self.eccentricity_neutral_burns, bool),
                  f"{spacecraft_name}: station_keeping.eccentricity_neutral_burns must be true or false")
        _require(0.0 < self.deadband_km < self.target_altitude_km,
                  f"{spacecraft_name}: station_keeping.deadband_km must be > 0 and < target_altitude_km")
        _require(self.thrust_n > 0, f"{spacecraft_name}: station_keeping.thrust_n must be > 0")
        _require(self.isp_s > 0, f"{spacecraft_name}: station_keeping.isp_s must be > 0")
        _require(self.propellant_kg >= 0, f"{spacecraft_name}: station_keeping.propellant_kg must be >= 0")
        _require(0.0 < self.eclipse_sunlit_threshold <= 1.0,
                  f"{spacecraft_name}: station_keeping.eclipse_sunlit_threshold must be in (0, 1]")


@dataclass
class GeoStationKeepingConfig:
    """GEO station-keeping (``engine.geo_station_keeping``): east-west
    control holds the longitude within ``longitude_deadband_deg`` of
    ``target_longitude_deg``, north-south control keeps the inclination
    below ``inclination_max_deg``. Both measured in Earth's own rotating
    frame. Earth only (it uses Earth's J22 term to plan east-west burns).
    """

    target_longitude_deg: float  # [deg] east longitude of the slot
    thrust_n: float  # [N]
    isp_s: float  # [s]
    propellant_kg: float  # [kg] initial propellant, on top of dry_mass_kg
    longitude_deadband_deg: float = 0.05  # [deg] half-width of the longitude box
    inclination_max_deg: float = 0.05  # [deg]

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: geo_station_keeping"
        _require(-180.0 <= self.target_longitude_deg <= 360.0,
                  f"{where}.target_longitude_deg must be in [-180, 360] deg")
        _require(0.0 < self.longitude_deadband_deg <= 5.0, f"{where}.longitude_deadband_deg must be in (0, 5] deg")
        _require(0.0 < self.inclination_max_deg <= 10.0, f"{where}.inclination_max_deg must be in (0, 10] deg")
        _require(self.thrust_n > 0, f"{where}.thrust_n must be > 0")
        _require(self.isp_s > 0, f"{where}.isp_s must be > 0")
        _require(self.propellant_kg >= 0, f"{where}.propellant_kg must be >= 0")


#: The attribute a segmented run (engine.long_run) sets on a later segment's spacecraft: the libration-point orbit
#: its station keeping holds, as the segment starts on the carried Cartesian state (decision LP-21). Never saved.
LIBRATION_REFERENCE_ATTRIBUTE = "_libration_reference"


def libration_reference(sc) -> OrbitIC:
    """The libration-point orbit a spacecraft's station keeping holds: its own orbit, or in a later segment of a
    segmented run the first segment's (:data:`LIBRATION_REFERENCE_ATTRIBUTE`)."""
    return getattr(sc, LIBRATION_REFERENCE_ATTRIBUTE, None) or sc.orbit


@dataclass
class LibrationStationKeepingConfig:
    """Station keeping on a libration-point orbit (``engine.libration_station_keeping``, decisions LP-19
    to LP-22): every ``maneuver_interval_days`` the smallest burn that removes the unstable part of the
    spacecraft's error from the orbit. Needs a ``libration_point`` orbit of a collinear point (L1, L2 or
    L3); the triangular points' orbits are stable and need none.
    """

    thrust_n: float  # [N]
    isp_s: float  # [s]
    propellant_kg: float  # [kg] initial propellant, on top of dry_mass_kg
    min_delta_v_m_s: float = 0.0  # [m/s] smaller planned burns are skipped
    # [day] time between planned burns; None: half the e-folding time of the orbit's unstable mode
    maneuver_interval_days: float | None = None

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: libration_station_keeping"
        _require(math.isfinite(self.thrust_n) and self.thrust_n > 0, f"{where}.thrust_n must be > 0")
        _require(math.isfinite(self.isp_s) and self.isp_s > 0, f"{where}.isp_s must be > 0")
        _require(math.isfinite(self.propellant_kg) and self.propellant_kg >= 0,
                  f"{where}.propellant_kg must be >= 0")
        _require(math.isfinite(self.min_delta_v_m_s) and 0.0 <= self.min_delta_v_m_s <= 100.0,
                  f"{where}.min_delta_v_m_s must be in [0, 100] m/s")
        _require(self.maneuver_interval_days is None or (_is_finite_number(self.maneuver_interval_days)
                                                         and 0.01 <= self.maneuver_interval_days <= 365.0),
                  f"{where}.maneuver_interval_days must be empty (automatic) or in [0.01, 365] days")


SUPPORTED_THRUST_FRAMES = ("VNB", "RTN")


@dataclass
class ConstantThrustConfig:
    """Continuous (always-on), constant-magnitude thrust with a fixed
    DIRECTION IN A ROTATING FRAME (``frame``: ``"VNB"`` -- velocity/orbit
    -normal/binormal -- or ``"RTN"`` -- radial/transverse/orbit-normal;
    see ``engine.orbit_maintenance``'s ``_vnb_basis``/``_rtn_basis`` for
    the exact axis definitions), with delta-V and propellant bookkeeping
    (same rocket-equation approach as ``StationKeepingConfig`` -- see that
    class's docstring). Built for
    :data:`Scenario.simulation_mode`\\ 's ``"orbit_only"`` use case: a
    delta-V/propellant budget for a maneuver whose direction is defined
    relative to the orbit (e.g. always-prograde, or a fixed out-of-plane
    component) rather than needing any attitude model to point a specific
    body axis -- an INERTIALLY-fixed thrust direction would drift
    relative to the orbit as the spacecraft moves, which is why this is
    VNB/RTN-relative, re-evaluated every simulation tick from the
    spacecraft's current state, not a fixed inertial vector.

    Independent of ``StationKeepingConfig`` -- both may be set on the same
    spacecraft (separate propellant budgets/tanks, unlike
    ``StationKeepingConfig``/``PhasingKeepingConfig``'s deliberately
    shared one -- see ``PhasingKeepingConfig``'s docstring for that case)
    and not restricted to orbit-only mode; a full-attitude scenario can
    use this too if a simple always-on maneuver (rather than an
    altitude-deadband-triggered one) is what's wanted.

    ``None`` (the default) means no constant-frame thrust is simulated for
    that spacecraft.
    """

    frame: str = "VNB"  # one of SUPPORTED_THRUST_FRAMES
    direction: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # unit vector in `frame` [-]
    thrust_n: float = 0.01  # [N]
    isp_s: float = 1500.0  # [s]
    propellant_kg: float = 2.0  # [kg] initial propellant mass available

    def validate(self, spacecraft_name: str) -> None:
        _require(self.frame in SUPPORTED_THRUST_FRAMES,
                  f"{spacecraft_name}: constant_thrust.frame {self.frame!r} must be one of "
                  f"{SUPPORTED_THRUST_FRAMES}")
        _require(_is_direction_vector(self.direction),
                  f"{spacecraft_name}: constant_thrust.direction must be a non-zero, finite 3-element vector")
        _require(self.thrust_n > 0, f"{spacecraft_name}: constant_thrust.thrust_n must be > 0")
        _require(self.isp_s > 0, f"{spacecraft_name}: constant_thrust.isp_s must be > 0")
        _require(self.propellant_kg >= 0, f"{spacecraft_name}: constant_thrust.propellant_kg must be >= 0")


@dataclass
class MomentumDumpingConfig:
    """Periodic reaction-wheel momentum desaturation via this spacecraft's
    ``"thruster"`` actuators -- Basilisk's ``thrMomentumManagement`` +
    ``thrForceMapping`` (momentum-dump mode) + ``thrMomentumDumping``,
    firing thrusters ONLY to bleed off accumulated wheel momentum, never
    for primary attitude control (that stays on ``"reaction_wheel"``
    actuators via the existing control path -- see ``engine.fsw``'s
    module docstring for why the two would otherwise need a control
    -allocation module this app doesn't build).

    Requires BOTH ``"reaction_wheel"`` actuators AND ``"thruster"``
    actuators configured on this same spacecraft: reaction wheels for
    the control they're already doing, thrusters as the desaturation
    hardware. ``SpacecraftConfig.validate()`` otherwise REJECTS mixing
    the two actuator kinds on one spacecraft (see that method) -- this
    is the one case where mixing them is well-defined and required,
    since the two are not competing for the same torque authority.

    ``hs_max`` is the total reaction-wheel angular-momentum magnitude
    [N*m*s] that triggers a desaturation burn; a spacecraft with
    :class:`ActuatorConfig` ``"reaction_wheel"`` entries carrying
    ``maxMomentum`` params should typically set this somewhat below the
    sum of those wheels' capacities, so desaturation fires before any
    wheel actually saturates, not after.

    ``None`` (the default) means no desaturation is simulated -- reaction
    wheels accumulate momentum indefinitely for the whole run, exactly as
    before this feature existed.
    """

    hs_max: float  # [N*m*s] total RW angular momentum magnitude that triggers desaturation
    thr_min_fire_time: float = 0.02  # [s] thruster firing pulse resolution
    max_counter_value: int = 100  # [-] control periods to wait between desaturation firings

    def validate(self, spacecraft_name: str) -> None:
        _require(self.hs_max > 0, f"{spacecraft_name}: momentum_dumping.hs_max must be > 0")
        _require(self.thr_min_fire_time > 0, f"{spacecraft_name}: momentum_dumping.thr_min_fire_time must be > 0")
        _require(self.max_counter_value >= 1, f"{spacecraft_name}: momentum_dumping.max_counter_value must be >= 1")


@dataclass
class MagneticMomentumManagementConfig:
    """Continuous reaction-wheel momentum management via this
    spacecraft's ``"magnetic_torque_rod"`` actuators -- the
    module ``rodMomentumManagement`` (``engine.rod_momentum``: the law of
    Basilisk's ``mtbMomentumManagement``), a materially different strategy from
    :class:`MomentumDumpingConfig`'s thruster-based threshold-and-burst
    approach: rather than waiting for total momentum to cross a
    threshold and firing a discrete pulse, this continuously biases the
    commanded RW motor torque (sitting between ``rwMotorTorque`` and the
    RW hardware) so each wheel's speed is driven toward its own entry in
    ``wheel_speed_biases_rad_s``, using whatever magnetic torque the
    central body's magnetic field (:data:`MAGNETIC_FIELDS`) allows at the
    spacecraft's current position -- see ``examples/scenarioMtbMomentumManagement.py``,
    the real, shipped example this is built from.

    The two desaturation strategies are mutually exclusive alternatives
    (different actuator hardware, different control law) -- a spacecraft
    uses one or the other, never both.

    Requires BOTH ``"reaction_wheel"`` actuators AND
    ``"magnetic_torque_rod"`` actuators configured on this same
    spacecraft (mirroring :class:`MomentumDumpingConfig`'s own
    requirement), and a ``gravity.central_body`` of
    :data:`MAGNETIC_FIELDS`, as a ``"magnetometer"`` sensor does.
    That central-body check is enforced twice: once here for immediate,
    in-dialog feedback, and once more at the engine layer
    (``engine.service.SimulationService.build()``) when the scenario
    actually runs, which is what this is mirroring -- see
    :meth:`Scenario.validate`'s own central_body != "earth" block,
    which checks this field (and the analogous ``"magnetometer"``
    sensor case) directly, since neither this class nor
    :class:`SensorConfig` has access to the scenario's own
    ``gravity.central_body`` on their own.

    ``wheel_speed_biases_rad_s`` needs exactly one entry per
    ``"reaction_wheel"`` actuator on this spacecraft, in the same order
    those actuators are listed -- ``rodMomentumManagement``
    maps them positionally, not by name. ``None`` (the default) means no
    magnetic momentum management is simulated -- reaction wheels
    accumulate momentum indefinitely, exactly as before this feature
    existed.
    """

    wheel_speed_biases_rad_s: list  # [rad/s] one entry per reaction_wheel actuator, in listed order
    c_gain: float = 0.003  # [-] control gain mapping wheel speed error to desired magnetic torque

    def validate(self, spacecraft_name: str, num_reaction_wheels: int) -> None:
        _require(len(self.wheel_speed_biases_rad_s) == num_reaction_wheels,
                  f"{spacecraft_name}: magnetic_momentum_management.wheel_speed_biases_rad_s needs exactly "
                  f"{num_reaction_wheels} entries (one per reaction_wheel actuator), got "
                  f"{len(self.wheel_speed_biases_rad_s)}")
        _require(self.c_gain > 0, f"{spacecraft_name}: magnetic_momentum_management.c_gain must be > 0")


@dataclass
class DetumbleConfig:
    """B-dot detumble with the spacecraft's ``"magnetic_torque_rod"``
    actuators from the start of the run, then its own attitude control
    (``engine.detumble``; second-pass 42 review I42-32, decisions BD-1 to
    BD-8; schema 37).

    The rods get ``m = -(k / |B|^2) dB/dt`` from the magnetometer's body
    field while the wheels get no torque. When the body rate stays below
    ``until_rate_deg_s`` for ``hold_s``, the detumble ends for the rest of
    the run: the wheels follow the flight software again and the rods
    follow magnetic momentum management, or rest without it.
    ``gain_n_m_s`` None takes Avanzini and Giulietti's ``2 n (1 + sin i)
    J_min`` from the orbit at the start and the inertia."""

    until_rate_deg_s: float  # [deg/s] the body rate below which the detumble ends
    hold_s: float = 60.0  # [s] how long the rate must stay below it
    gain_n_m_s: float | None = None  # [N*m*s] the B-dot gain k; None: the published gain

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: detumble"
        _require(_is_finite_number(self.until_rate_deg_s) and self.until_rate_deg_s > 0,
                 f"{where}.until_rate_deg_s must be a rate > 0 [deg/s], got {self.until_rate_deg_s!r}")
        _require(_is_finite_number(self.hold_s) and self.hold_s >= 0,
                 f"{where}.hold_s must be a time >= 0 [s], got {self.hold_s!r}")
        _require(self.gain_n_m_s is None or (_is_finite_number(self.gain_n_m_s) and self.gain_n_m_s > 0),
                 f"{where}.gain_n_m_s must be a gain > 0 [N*m*s] or null (the published gain), got "
                 f"{self.gain_n_m_s!r}")


#: The flight software modes a detumble hands over to: the pointing modes, whose controller drives the wheels.
DETUMBLE_EXCLUDED_FSW_MODES = ("spinStabilised", "momentumBias")


#: The moments of inertia a control design can use (engine.control_gains.DESIGN_AXES).
CONTROL_DESIGN_AXES = ("largest", "mean", "smallest")
MAX_CONTROL_DESIGN_FREQUENCY_HZ = 1000.0  # [Hz] above this, a units mix-up (rad/s or a period) is likelier
MAX_CONTROL_DESIGN_DAMPING = 10.0  # [-]


@dataclass
class ControlDesignConfig:
    """The bandwidth and damping ratio that a spacecraft's attitude gains
    ``control_params`` K and P were worked out from (42 review I42-02
    step 2; schema 15, decision GD-1). K and P stay what the simulation
    applies: this says where they came from, so the app can show the
    design and say when the gains no longer match it (the inertia changed,
    or a gain was typed over). The small-angle loop gives
    K = 4 I w_n^2 and P = 2 zeta I w_n (``engine.control_gains``), with I
    the moment of inertia of ``inertia_axis``: the largest, the mean or the
    smallest of the hub's diagonal. Written only when set."""

    natural_frequency_hz: float = 0.05  # [Hz] the loop's natural frequency (its bandwidth)
    damping_ratio: float = 0.7  # [-] 1: no overshoot; 0.7: about 5 % overshoot
    inertia_axis: str = "largest"  # the "largest", "mean" or "smallest" moment of inertia to design on

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: control_design"
        for value, label, upper, unit in (
                (self.natural_frequency_hz, "natural_frequency_hz", MAX_CONTROL_DESIGN_FREQUENCY_HZ, " [Hz]"),
                (self.damping_ratio, "damping_ratio", MAX_CONTROL_DESIGN_DAMPING, "")):
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and 0.0 < value <= upper, f"{where} {label} must be a number above 0 and at most {upper:g}{unit}")
        _require(self.inertia_axis in CONTROL_DESIGN_AXES,
                 f"{where} inertia_axis {self.inertia_axis!r} must be one of {list(CONTROL_DESIGN_AXES)}")


_NAV_CHANNELS = (  # (field prefix, unit, what it perturbs)
    ("attitude", "deg", "attitude"),
    ("rate", "deg/s", "body rate"),
    ("sun", "deg", "Sun heading"),
    ("position", "m", "position"),
    ("velocity", "m/s", "velocity"),
)


@dataclass
class NavigationErrorConfig:
    """Errors on what the flight software is told, by Basilisk's
    ``simpleNav`` (its Gauss-Markov error model, ``PMatrix`` and
    ``walkBounds``). Without this, the navigation messages are the true
    state.

    Each error, per axis, is a random walk: every flight-software step it
    changes by a normal draw of standard deviation ``<channel>_step`` and is
    held within ``<channel>_bound`` (Basilisk clamps at the bound). A
    channel with a step needs a bound: Basilisk treats a zero bound as no
    bound at all, and the error would drift without limit. Attitude and
    Sun-heading errors are small rotations, given here in degrees per axis
    (``simpleNav`` applies them as MRPs, ``tan(angle/4)``). ``seed`` is
    Basilisk's random-number seed (``None``: its default), so a run is
    repeatable.
    """

    attitude_step_deg: float = 0.0  # [deg] 1-sigma change per step, per axis
    attitude_bound_deg: float = 0.0  # [deg] per axis
    rate_step_deg_s: float = 0.0  # [deg/s]
    rate_bound_deg_s: float = 0.0  # [deg/s]
    sun_step_deg: float = 0.0  # [deg]
    sun_bound_deg: float = 0.0  # [deg]
    position_step_m: float = 0.0  # [m]
    position_bound_m: float = 0.0  # [m]
    velocity_step_m_s: float = 0.0  # [m/s]
    velocity_bound_m_s: float = 0.0  # [m/s]
    seed: int | None = None
    # While every star tracker is blinded the attitude the flight software reads turns away from the truth at
    # this rate (engine.blinded_navigation, schema 18, 42 review I42-08). Written only when set.
    blinded_drift_deg_h: float = 0.0  # [deg/h] the gyros' drift while blinded; 0: off

    def channel(self, prefix: str) -> tuple:
        """``(step, bound)`` of one channel, in this config's units."""
        unit = next(u for p, u, _ in _NAV_CHANNELS if p == prefix).replace("/", "_")
        return getattr(self, f"{prefix}_step_{unit}"), getattr(self, f"{prefix}_bound_{unit}")

    def validate(self, spacecraft_name: str) -> None:
        for prefix, unit, label in _NAV_CHANNELS:
            step, bound = self.channel(prefix)
            for value, what in ((step, "step"), (bound, "bound")):
                _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                         and value >= 0.0,
                         f"{spacecraft_name}: navigation_error {label} {what} must be a number >= 0 [{unit}]")
            _require(step == 0.0 or bound > 0.0,
                     f"{spacecraft_name}: navigation_error {label} needs a bound > 0 when its step is set "
                     "(without one Basilisk lets the error grow without limit)")
        _require(self.attitude_bound_deg < 180.0 and self.sun_bound_deg < 180.0,
                 f"{spacecraft_name}: navigation_error attitude and Sun bounds must be below 180 deg")
        _require(self.seed is None or (isinstance(self.seed, int) and not isinstance(self.seed, bool)
                                       and 0 <= self.seed < 2 ** 32),
                 f"{spacecraft_name}: navigation_error seed must be an integer from 0 to 2^32 - 1")
        _require(_is_finite_number(self.blinded_drift_deg_h) and 0.0 <= self.blinded_drift_deg_h <= 3600.0,
                 f"{spacecraft_name}: navigation_error blinded_drift_deg_h must be in [0, 3600] deg/h")

    @property
    def any_error(self) -> bool:
        """True when the flight software is told something other than the
        truth: a channel with a step, or the drift while blinded."""
        return self.blinded_drift_deg_h > 0.0 or any(self.channel(prefix)[0] > 0.0 for prefix, _, _ in _NAV_CHANNELS)


@dataclass
class FuelTankConfig:
    """Real propellant depletion for this spacecraft's ``"thruster"``
    actuators -- Basilisk's ``fuelTank`` state effector
    (``FuelTankModelUniformBurn``) tied to the thruster hardware via
    ``fuelTank.addThrusterSet()``, confirmed against
    ``examples/MultiSatBskSim/modelsMultiSat/BSK_MultiSatDynamics.py``'s
    own ``SetFuelTank()``. Every tick, the tank reads the SAME mass-flow
    rate (derived from each firing thruster's own ``steadyIsp`` and
    commanded thrust -- the standard rocket equation, ``mDot = F /
    (steadyIsp * g0)``) the thruster hardware itself already computes for
    its own physics, and depletes ``hub.mHub`` by exactly that amount --
    unlike this app's existing hand-rolled propellant bookkeeping
    (``engine.orbit_maintenance``'s station-keeping/phasing/
    constant-thrust controllers, which track an explicit-Euler rocket
    -equation estimate in Python and feed it back into ``hub.mHub``
    themselves), this is Basilisk's own state effector doing the real
    physics, including the resulting center-of-mass shift as propellant
    depletes (``r_TcT_TInit``), which the hand-rolled scalar-mass
    approach cannot capture at all.

    Requires at least one ``"thruster"`` actuator on this spacecraft --
    a tank with nothing drawing from it is schema-valid (just inert) in
    Basilisk itself, but almost certainly not what was intended, so this
    schema rejects it with a specific message instead.

    ``None`` (the default) means no fuel tank is simulated -- thrusters
    fire with unlimited propellant, exactly as before this feature
    existed (this app's pre-existing behavior for ACS/desaturation
    thrusters specifically; station-keeping/phasing/constant-thrust
    propellant bookkeeping is unrelated and unaffected either way).
    """

    propellant_mass_kg: float  # [kg] initial propellant mass loaded in the tank
    max_propellant_mass_kg: float  # [kg] tank capacity -- propellant_mass_kg must not exceed this
    tank_position_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] r_TB_B, tank position in body frame

    def validate(self, spacecraft_name: str) -> None:
        _require(self.max_propellant_mass_kg > 0, f"{spacecraft_name}: fuel_tank.max_propellant_mass_kg must be > 0")
        _require(0.0 <= self.propellant_mass_kg <= self.max_propellant_mass_kg,
                  f"{spacecraft_name}: fuel_tank.propellant_mass_kg must be between 0 and "
                  "max_propellant_mass_kg")
        _require(len(self.tank_position_b_m) == 3,
                  f"{spacecraft_name}: fuel_tank.tank_position_b_m must be a 3-element [x, y, z] list [m]")


SUPPORTED_DISPOSALS = ("uncontrolled_reentry", "controlled_reentry", "graveyard", "none")


@dataclass
class PropellantBudgetConfig:
    """Inputs for a delta-V and propellant budget in the manner of ESA's
    AD10 guideline (EOP-FM/2024-07-177 v3.0; see
    engine/propellant_budget.py). Contributors left as None are taken
    from the spacecraft's last run (in- and out-of-plane orbit control,
    formation keeping); the rest are entered here or computed (collision
    avoidance, clearance, injection corrections, disposal)."""

    mission_years: float = 5.0  # [year] nominal operations from the epoch (AD10 Sec. 5.7)
    dry_mass_includes_margin: bool = False  # else the system margin below is added (Sec. 5.10)
    system_margin_fraction: float = 0.15  # [-] Sec. 5.10 default
    tank_capacity_kg: float = 0.0  # [kg] maximum propellant load (Sec. 5.8); 0 = the budget's own total
    isp_s: float | None = None  # [s] None = the orbit thruster's (station keeping etc.)
    thrust_angle_deg: float = 0.0  # [deg] thruster axis vs wanted thrust direction (Sec. 5.11)
    misalignment_deg: float = 0.0  # [deg] incl. attitude error while thrusting
    plume_efficiency: float = 1.0  # [-]
    modulation_efficiency: float = 1.0  # [-]
    # Beginning of life (Sec. 6.1), 2-sigma launcher injection errors
    injection_sma_error_km: float = 0.0  # [km]
    injection_eccentricity_error: float = 0.0  # [-] eccentricity-vector error to correct (frozen orbit)
    injection_inclination_error_deg: float = 0.0  # [deg]
    injection_raan_delta_v_m_s: float = 0.0  # [m/s] RAAN/MLST correction, strategy-specific
    orbit_acquisition_delta_v_m_s: float = 0.0  # [m/s]
    # Mission operations (Sec. 6.2); None = from the last run
    transfer_delta_v_m_s: float = 0.0  # [m/s]
    in_plane_control_delta_v_m_s: float | None = None  # [m/s]
    out_of_plane_control_delta_v_m_s: float | None = None  # [m/s]
    formation_delta_v_m_s: float | None = None  # [m/s]
    collision_avoidance_count: float = 0.0  # [-] e.g. from ESA DRAMA, before the x4 margin
    attitude_thruster_propellant_kg: float = 0.0  # [kg] before the 100% margin
    # End of life (Sec. 6.3)
    disposal: str = "uncontrolled_reentry"  # see SUPPORTED_DISPOSALS
    clearance_sma_drop_km: float = 0.0  # [km] AD10 suggests >= 5 km for formation flyers
    disposal_lifetime_years: float = 5.0  # [year] orbit lifetime after the disposal burn
    controlled_reentry_delta_v_m_s: float = 0.0  # [m/s] burns before the last
    controlled_reentry_last_burn_m_s: float = 0.0  # [m/s] the last burn, before its 15% margin
    hall_thruster_ignition_kg: float = 0.0  # [kg] cathode start-up losses over the mission

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: propellant_budget"
        _require(0.0 < self.mission_years <= 30.0, f"{where}.mission_years must be in (0, 30]")
        _require(0.0 <= self.system_margin_fraction < 1.0, f"{where}.system_margin_fraction must be in [0, 1)")
        _require(self.tank_capacity_kg >= 0.0, f"{where}.tank_capacity_kg must be >= 0")
        _require(self.isp_s is None or self.isp_s > 0.0, f"{where}.isp_s must be > 0")
        _require(0.0 <= self.thrust_angle_deg < 90.0 and 0.0 <= self.misalignment_deg < 90.0,
                  f"{where}: thrust_angle_deg and misalignment_deg must be in [0, 90)")
        _require(0.0 < self.plume_efficiency <= 1.0 and 0.0 < self.modulation_efficiency <= 1.0,
                  f"{where}: plume_efficiency and modulation_efficiency must be in (0, 1]")
        for name in ("injection_sma_error_km", "injection_eccentricity_error", "injection_inclination_error_deg",
                     "injection_raan_delta_v_m_s", "orbit_acquisition_delta_v_m_s", "transfer_delta_v_m_s",
                     "collision_avoidance_count", "attitude_thruster_propellant_kg", "clearance_sma_drop_km",
                     "controlled_reentry_delta_v_m_s", "controlled_reentry_last_burn_m_s",
                     "hall_thruster_ignition_kg"):
            _require(getattr(self, name) >= 0.0, f"{where}.{name} must be >= 0")
        for name in ("in_plane_control_delta_v_m_s", "out_of_plane_control_delta_v_m_s", "formation_delta_v_m_s"):
            value = getattr(self, name)
            _require(value is None or value >= 0.0, f"{where}.{name} must be >= 0 (or unset: from the last run)")
        _require(self.disposal in SUPPORTED_DISPOSALS,
                  f"{where}.disposal {self.disposal!r} must be one of {SUPPORTED_DISPOSALS}")
        _require(0.0 < self.disposal_lifetime_years <= 25.0, f"{where}.disposal_lifetime_years must be in (0, 25]")


@dataclass
class FacetConfig:
    """One flat plate of the spacecraft's outer surface, for attitude
    -dependent drag and solar radiation pressure -- Basilisk's
    ``facetDragDynamicEffector``/``facetSRPDynamicEffector``. Each plate
    pushes only on its lit (or wind-facing) side, at its own centre of
    pressure, so the force depends on attitude and an offset between that
    centre and the centre of mass gives a disturbance torque. A two-sided
    panel (a solar array) is two facets with opposite normals.
    """

    name: str
    area_m2: float  # [m^2]
    normal_b: list  # [-] outward normal, body frame (normalized when built)
    location_b: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] centre of pressure from point B
    drag_coeff: float = 2.2  # [-]
    specular_coeff: float = 0.3  # [-] fraction of sunlight reflected mirror-like
    diffuse_coeff: float = 0.1  # [-] fraction reflected diffusely; the rest is absorbed

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: facet {self.name!r}"
        _require(bool(self.name), f"{spacecraft_name}: every facet needs a name")
        _require(isinstance(self.area_m2, (int, float)) and 0.0 < self.area_m2 <= 1.0e4,
                  f"{where}: area_m2 must be in (0, 1e4] m^2")
        _require(_is_direction_vector(self.normal_b),
                  f"{where}: normal_b must be a non-zero, finite 3-element body-frame vector")
        _require(isinstance(self.location_b, list) and len(self.location_b) == 3
                  and all(isinstance(v, (int, float)) and math.isfinite(v) for v in self.location_b),
                  f"{where}: location_b must be a finite 3-element [x, y, z] in m")
        _require(isinstance(self.drag_coeff, (int, float)) and 0.0 <= self.drag_coeff <= 10.0,
                  f"{where}: drag_coeff must be in [0, 10]")
        _require(0.0 <= self.specular_coeff <= 1.0 and 0.0 <= self.diffuse_coeff <= 1.0
                  and self.specular_coeff + self.diffuse_coeff <= 1.0,
                  f"{where}: specular_coeff and diffuse_coeff must each be in [0, 1] and sum to at most 1")


#: What an attitude timeline entry can point a body axis at (decision AT-2).
ATTITUDE_TARGET_KINDS = ("sun", "nadir", "velocity", "orbit_normal", "ground_station", "body", "spacecraft",
                         "inertial")
#: The target kinds that name something: a ground station, a SPICE body, another spacecraft.
ATTITUDE_NAMED_TARGETS = ("ground_station", "body", "spacecraft")
#: How an attitude timeline entry starts: at a time, or each time an event happens (decision AT-3).
ATTITUDE_ENTRY_STARTS = ("time", "eclipse_entry", "eclipse_exit", "pass_start", "pass_end", "periapsis",
                         "apoapsis")
#: The starts that need a ground station.
ATTITUDE_PASS_STARTS = ("pass_start", "pass_end")
#: The starts that need the Sun (the eclipse of the spacecraft).
ATTITUDE_ECLIPSE_STARTS = ("eclipse_entry", "eclipse_exit")
#: The smallest angle between an entry's primary and secondary body axes [deg]: two axes closer than
#: this do not fix the attitude about the primary axis.
ATTITUDE_MIN_AXIS_ANGLE_DEG = 1.0


@dataclass
class AttitudeTargetConfig:
    """What a body axis of an attitude timeline entry points at
    (``engine.attitude_timeline``; decision AT-2).

    ``kind`` is one of :data:`ATTITUDE_TARGET_KINDS`: the Sun, nadir (the
    centre of the central body), the inertial velocity, the orbit normal
    (``r x v``), a ground station, a SPICE body or another spacecraft of
    the scenario (by ``name``), or a fixed direction in the inertial frame
    (``vector_n``, J2000). Zenith is nadir with the body axis reversed.
    """

    kind: str
    name: str | None = None  # ground_station, body or spacecraft: its name
    vector_n: list | None = None  # inertial: [-] the direction in the inertial frame (J2000), normalised when built

    def validate(self, where: str) -> None:
        _require(self.kind in ATTITUDE_TARGET_KINDS,
                 f"{where}: kind {self.kind!r} must be one of {ATTITUDE_TARGET_KINDS}")
        if self.kind in ATTITUDE_NAMED_TARGETS:
            _require(isinstance(self.name, str) and bool(self.name.strip()),
                     f"{where}: a {self.kind!r} target needs a name")
        else:
            _require(self.name is None, f"{where}: a {self.kind!r} target takes no name")
        if self.kind == "inertial":
            _require(self.vector_n is not None and _is_direction_vector(self.vector_n),
                     f"{where}: an 'inertial' target needs vector_n, a non-zero, finite 3-element direction")
        else:
            _require(self.vector_n is None, f"{where}: only an 'inertial' target takes vector_n")


@dataclass
class AttitudeEntryConfig:
    """One entry of a spacecraft's attitude timeline
    (``SpacecraftConfig.attitude_timeline``, ``fsw_mode
    "attitudeTimeline"``; ``engine.attitude_timeline``, decisions AT-1 to
    AT-6).

    The entry points ``primary_axis_b`` exactly at ``primary_target`` and
    turns the spacecraft about that axis so that ``secondary_axis_b`` comes
    as close as it can to ``secondary_target`` (the two-vector, or TRIAD,
    construction). The controller and the actuators slew to it: the entry
    sets the reference attitude, not the attitude.

    ``start`` is one of :data:`ATTITUDE_ENTRY_STARTS`. ``"time"`` starts the
    entry once, ``time_s`` after the start of the run. An event starts it
    each time the event happens: the spacecraft enters or leaves the
    eclipse, a pass over ``ground_station`` starts or ends, or the
    spacecraft passes periapsis or apoapsis. The entry that started last is
    the one in force; one of the timeline starts at time 0.
    """

    name: str
    start: str
    primary_axis_b: list  # [-] body frame, normalised when built
    primary_target: AttitudeTargetConfig
    secondary_axis_b: list  # [-] body frame, normalised when built; at least 1 deg from primary_axis_b
    secondary_target: AttitudeTargetConfig
    time_s: float | None = None  # [s] after the start of the run; start "time" only
    ground_station: str | None = None  # pass_start, pass_end: the station whose passes start the entry

    def validate(self, where: str) -> None:
        _require(isinstance(self.name, str) and bool(self.name.strip()), f"{where}: every entry needs a name")
        where = f"{where} {self.name!r}"
        _require(self.start in ATTITUDE_ENTRY_STARTS,
                 f"{where}: start {self.start!r} must be one of {ATTITUDE_ENTRY_STARTS}")
        if self.start == "time":
            _require(self.time_s is not None and _is_finite_number(self.time_s) and self.time_s >= 0.0,
                     f"{where}: a 'time' entry needs time_s, the seconds after the start of the run (0 or more)")
        else:
            _require(self.time_s is None, f"{where}: only a 'time' entry takes time_s")
        if self.start in ATTITUDE_PASS_STARTS:
            _require(isinstance(self.ground_station, str) and bool(self.ground_station.strip()),
                     f"{where}: a {self.start!r} entry needs ground_station")
        else:
            _require(self.ground_station is None, f"{where}: only a pass entry takes ground_station")
        for key in ("primary_axis_b", "secondary_axis_b"):
            _require(_is_direction_vector(getattr(self, key)),
                     f"{where}: {key} must be a non-zero, finite 3-element body-frame vector")
        primary = [float(v) for v in self.primary_axis_b]
        secondary = [float(v) for v in self.secondary_axis_b]
        cos_angle = sum(p * s for p, s in zip(primary, secondary)) / (math.hypot(*primary) * math.hypot(*secondary))
        angle = math.degrees(math.acos(max(-1.0, min(1.0, cos_angle))))
        _require(ATTITUDE_MIN_AXIS_ANGLE_DEG <= angle <= 180.0 - ATTITUDE_MIN_AXIS_ANGLE_DEG,
                 f"{where}: primary_axis_b and secondary_axis_b are {angle:.2f} deg apart; they must be at least "
                 f"{ATTITUDE_MIN_AXIS_ANGLE_DEG:g} deg from parallel, or the secondary axis does not fix the "
                 "attitude about the primary one")
        for key in ("primary_target", "secondary_target"):
            target = getattr(self, key)
            _require(isinstance(target, AttitudeTargetConfig), f"{where}: {key} must be an object")
            target.validate(f"{where}: {key}")


def attitude_timeline_errors(spacecraft) -> list[str]:
    """The problems of ``spacecraft``'s attitude timeline that need only the
    spacecraft (decision AT-1): its use with ``fsw_mode``, the entries,
    unique names and an entry at time 0. :meth:`Scenario.validate` checks the
    names of stations, bodies and spacecraft."""
    timeline = spacecraft.attitude_timeline
    name = spacecraft.name
    errors: list[str] = []
    if spacecraft.fsw_mode == "attitudeTimeline":
        if not timeline:
            errors.append(f"{name}: fsw_mode 'attitudeTimeline' needs at least one attitude_timeline entry")
    elif timeline:
        errors.append(f"{name}: attitude_timeline is set but fsw_mode is {spacecraft.fsw_mode!r}; set fsw_mode to "
                      "'attitudeTimeline', or remove the timeline")
    if not isinstance(timeline, list):
        return [f"{name}: attitude_timeline must be a list"]
    for index, entry in enumerate(timeline):
        if not isinstance(entry, AttitudeEntryConfig):
            errors.append(f"{name}: attitude_timeline[{index}] must be an object")
            continue
        try:
            entry.validate(f"{name}: attitude_timeline[{index}]")
        except ScenarioValidationError as exc:
            errors.append(str(exc))
    entries = [e for e in timeline if isinstance(e, AttitudeEntryConfig)]
    names = [e.name for e in entries]
    duplicates = sorted({n for n in names if names.count(n) > 1})
    if duplicates:
        errors.append(f"{name}: attitude_timeline entry names must be unique, got {duplicates} more than once")
    if entries and not any(e.start == "time" and e.time_s == 0 for e in entries):
        errors.append(f"{name}: attitude_timeline needs an entry with start 'time' and time_s 0, the attitude "
                      "at the start of the run")
    return errors


def attitude_timeline_reference_errors(scenario, spacecraft) -> list[str]:
    """The problems of ``spacecraft``'s attitude timeline that need the whole
    ``scenario``: the ground stations, SPICE bodies and spacecraft that its
    entries name, and the Sun that Sun targets and eclipse events need."""
    errors: list[str] = []
    stations = [gs.name for gs in scenario.ground_stations]
    others = [sc.name for sc in scenario.spacecraft if sc.name != spacecraft.name]
    tracked = {scenario.gravity.central_body, *scenario.gravity.third_body_perturbers}
    sun_tracked = "sun" in tracked
    for entry in spacecraft.attitude_timeline:
        where = f"{spacecraft.name}: attitude_timeline entry {entry.name!r}"
        if entry.start in ATTITUDE_PASS_STARTS and entry.ground_station not in stations:
            errors.append(f"{where}: ground_station {entry.ground_station!r} is not one of this scenario's "
                          f"ground_stations {stations}")
        if entry.start in ATTITUDE_ECLIPSE_STARTS:
            if not sun_tracked:
                errors.append(f"{where}: an eclipse start needs 'sun' in gravity.third_body_perturbers")
            elif scenario.gravity.central_body == "sun":
                errors.append(f"{where}: an eclipse start needs a central body other than the Sun")
        for key in ("primary_target", "secondary_target"):
            target = getattr(entry, key)
            if target.kind == "sun" and not sun_tracked:
                errors.append(f"{where}: {key} 'sun' needs 'sun' in gravity.third_body_perturbers")
            elif target.kind == "ground_station" and target.name not in stations:
                errors.append(f"{where}: {key} ground station {target.name!r} is not one of this scenario's "
                              f"ground_stations {stations}")
            elif target.kind == "body" and target.name not in tracked:
                errors.append(f"{where}: {key} body {target.name!r} needs a SPICE ephemeris: it must be "
                              f"gravity.central_body or one of gravity.third_body_perturbers, got {sorted(tracked)}")
            elif target.kind == "body" and target.name == scenario.gravity.central_body:
                errors.append(f"{where}: {key} body {target.name!r} is the central body: use the 'nadir' target")
            elif target.kind == "spacecraft" and target.name not in others:
                errors.append(f"{where}: {key} spacecraft {target.name!r} is not one of the other spacecraft "
                              f"of this scenario {others}")
    return errors


SLOSH_MODELS = ("spring_mass", "pendulum")


@dataclass
class SloshConfig:
    """One propellant slosh mode (schema 20, ``engine.slosh``; 42 review
    I42-10, decisions SL-1 to SL-6): the part of a tank's liquid that moves,
    as an equivalent mechanical model coupled to the hub. ``"spring_mass"``
    (Basilisk's ``linearSpringMassDamper``) moves along ``axis_b`` from
    ``position_b_m`` with ``frequency_hz`` and ``damping_ratio``;
    ``"pendulum"`` (``sphericalPendulum``) swings on a rod of ``length_m``
    from the tank centre ``position_b_m``, resting along ``axis_b``, with a
    viscous ``damping_n_s_m``. ``mass_kg`` is part of
    ``SpacecraftConfig.dry_mass_kg``."""

    name: str
    model: str = "spring_mass"  # one of SLOSH_MODELS
    mass_kg: float = 1.0  # [kg] the liquid that sloshes
    position_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] rest point (spring) or tank centre
    axis_b: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # [-] spring axis, or the pendulum's rest direction
    frequency_hz: float = 0.1  # [Hz] spring-mass: the frequency with the hub held
    damping_ratio: float = 0.001  # [-] spring-mass: the damping ratio with the hub held
    initial_displacement_m: float = 0.0  # [m] spring-mass: the offset at the start
    length_m: float = 0.1  # [m] pendulum: from the tank centre to the mass
    damping_n_s_m: float = 0.0  # [N*s/m] pendulum: viscous damping of the mass's motion

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: slosh {self.name!r}"
        bad_name = name_error("slosh mode", self.name)
        _require(bad_name is None, _prefixed(spacecraft_name, bad_name or ""))
        _require(self.model in SLOSH_MODELS, f"{where}: model {self.model!r} must be one of {SLOSH_MODELS}")
        _require(_is_finite_number(self.mass_kg) and self.mass_kg > 0, f"{where}: mass_kg must be > 0")
        _require(_finite_vector(self.position_b_m), f"{where}: position_b_m must be a finite [x, y, z] in m")
        _require(_is_direction_vector(self.axis_b), f"{where}: axis_b must be a non-zero [x, y, z]")
        if self.model == "spring_mass":
            _require(_is_finite_number(self.frequency_hz) and 0 < self.frequency_hz <= 100,
                     f"{where}: frequency_hz must be in (0, 100] Hz")
            _require(_is_finite_number(self.damping_ratio) and 0 <= self.damping_ratio <= 10,
                     f"{where}: damping_ratio must be in [0, 10]")
            _require(_is_finite_number(self.initial_displacement_m) and abs(self.initial_displacement_m) <= 10,
                     f"{where}: initial_displacement_m must be within 10 m")
        else:
            _require(_is_finite_number(self.length_m) and 0 < self.length_m <= 50, f"{where}: length_m must be in "
                     "(0, 50] m")
            _require(_is_finite_number(self.damping_n_s_m) and 0 <= self.damping_n_s_m <= 1.0e6,
                     f"{where}: damping_n_s_m must be in [0, 1e6] N*s/m")


@dataclass
class SpacecraftConfig:
    name: str
    orbit: OrbitIC
    # [kg] The spacecraft's mass WITHOUT station-keeping propellant. With
    # station_keeping unset (the default), this is simply the whole
    # spacecraft's simulated mass, exactly as before StationKeepingConfig
    # existed. With station_keeping set, engine.service initializes the
    # simulated mass to dry_mass_kg + station_keeping.propellant_kg, and
    # the station-keeping controller depletes it back toward dry_mass_kg
    # as propellant burns -- see StationKeepingConfig's docstring.
    dry_mass_kg: float = 100.0
    inertia_kg_m2: list = field(default_factory=lambda: [10.0, 0.0, 0.0, 0.0, 10.0, 0.0, 0.0, 0.0, 10.0])
    # [m] The center of mass from body point B, in body axes (Basilisk's
    # hub.r_BcB_B); inertia_kg_m2 is about this point. Facet locations,
    # thruster and sensor positions stay measured from B, so an offset
    # here gives drag, SRP and thrust their torque about the center of mass.
    # An orbit-only run has no attitude and does not use it: B is the center
    # of mass there.
    center_of_mass_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    sigma_bn_init: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    omega_bn_b_init_rad_s: list = field(default_factory=lambda: [0.0, 0.0, 0.0])

    # Perturbations -- Phase 0's service only ever consumes central-body
    # gravity; these flags are validated/round-tripped now and read starting
    # Phase 1, matching the "reserve the shape, don't wire it all up yet" note.
    enable_drag: bool = False
    drag_coeff: float = 2.2
    drag_area_m2: float = 1.0
    enable_srp: bool = False
    srp_coeff: float = 1.3
    srp_area_m2: float = 1.0
    # Optional flat-plate model of the outer surface (list[FacetConfig]).
    # When set, enabled drag and SRP use it (attitude-dependent forces plus
    # their torques) instead of the sphere-like drag_area_m2/drag_coeff and
    # srp_area_m2/srp_coeff above. Needs simulation_mode 'full_attitude'.
    facets: list = field(default_factory=list)
    # With facets taken from the 3D model: each facet's area is cut to the
    # part that the model's other parts leave open to the Sun or the flow
    # (engine.facet_shadowing; schema 22). Written only when set.
    facet_shadowing: bool = False
    # The push of the sunlight the Earth reflects and of the infrared it
    # emits (engine.earth_radiation_pressure; schema 34): Basilisk's
    # earthRadiationModel, with the SRP area and coefficient or the facets
    # above. Needs enable_srp and the Earth as the central body. Written
    # only when set.
    earth_radiation_pressure: bool = False

    # Torque from the central body's (and, if present, any third-body
    # perturber's) gravity gradient across the spacecraft's own mass
    # distribution -- Basilisk's real GravityGradientEffector, not an
    # approximation: it reads the spacecraft's actual simulated inertia/
    # position/attitude every tick (see engine.service), so it stays
    # correct through inertia changes (e.g. FuelTank depletion, once that
    # exists) rather than being computed once from initial conditions.
    # Negligible in LEO for an actively-controlled spacecraft (the RW/MRP
    # feedback loop simply rejects it as one more disturbance torque), but
    # real for anything coasting without active control (fsw_mode=None) or
    # in a large/elongated inertia configuration -- exactly the case this
    # schema previously had no way to model at all. False by default:
    # every scenario written before this field existed keeps its exact
    # previous dynamics.
    enable_gravity_gradient: bool = False

    sensors: list = field(default_factory=list)  # list[SensorConfig]
    actuators: list = field(default_factory=list)  # list[ActuatorConfig]
    # One of SUPPORTED_FSW_MODES, or None for no attitude control (attitude
    # still integrates -- see engine.service -- it just isn't commanded).
    fsw_mode: str | None = None
    # Mode-specific settings engine.fsw needs to build the guidance chain,
    # e.g. {"sigma_R0N": [...]} for "inertial3D" or
    # {"target_ground_station": "dsn-goldstone", "pHat_B": [0, 0, 1]} for
    # "locationPointing" -- see engine/fsw.py's per-mode builder docstrings
    # for the full set each mode reads.
    fsw_params: dict = field(default_factory=dict)
    # {"K": ..., "P": ...} MRP feedback control gains; see
    # engine.fsw.DEFAULT_MRP_GAINS for the defaults used when a key is absent.
    control_params: dict = field(default_factory=dict)
    # The bandwidth and damping that K and P above were worked out from
    # (ControlDesignConfig; schema 15, decision GD-1). Written only when set.
    control_design: ControlDesignConfig | None = None
    # With fsw_mode "attitudeTimeline": the pointing entries, in force from
    # their start time or event (list[AttitudeEntryConfig]; schema 13,
    # decision AT-1). Written only when set.
    attitude_timeline: list = field(default_factory=list)
    # Modules of the user's in the attitude chain, and further pointing
    # modes with the conditions that switch between them
    # (schema.flight_software.FlightSoftwareConfig, slice SW-22). Written
    # only when set.
    flight_software: flight_software_schema.FlightSoftwareConfig | None = None
    # What its ground link sends, and the arguments of its flight software
    # program's commands (schema.ground_link.GroundLinkConfig, schema 46).
    # Written only when set.
    ground_link: ground_link_schema.GroundLinkConfig | None = None
    # Its message IDs, intervals and time on the Software Bus of NASA cFS
    # (schema.cfs.CfsConfig, schema 47). Written only when set.
    cfs: cfs_schema.CfsConfig | None = None

    power: PowerConfig | None = None
    rf_link: RFLinkConfig | None = None
    comms_pointing: CommsPointingConfig | None = None
    data_handling: DataHandlingConfig | None = None
    solar_arrays: list = field(default_factory=list)  # SolarArrayConfig: flexible, hinged arrays
    slosh: list = field(default_factory=list)  # SloshConfig: propellant slosh modes (schema 20); written only when set
    # Arms and booms (schema.arms, schema 39); each list is written only when set.
    hinged_segments: list = field(default_factory=list)  # HingedSegmentConfig: the segments of jointed arms
    sliding_segments: list = field(default_factory=list)  # SlidingSegmentConfig: the segments of telescopic booms
    station_keeping: StationKeepingConfig | None = None
    geo_station_keeping: GeoStationKeepingConfig | None = None
    # Station keeping on a libration-point orbit (LibrationStationKeepingConfig, schema 24); written only when set.
    libration_station_keeping: LibrationStationKeepingConfig | None = None
    phasing_keeping: PhasingKeepingConfig | None = None
    roe_formation: RoeFormationConfig | None = None  # formation in relative orbital elements
    optical_navigation: OpticalNavigationConfig | None = None  # camera navigation from the central body's disk
    landmark_navigation: LandmarkNavigationConfig | None = None  # camera navigation from a small body's landmarks
    constant_thrust: ConstantThrustConfig | None = None
    momentum_dumping: MomentumDumpingConfig | None = None
    magnetic_momentum_management: MagneticMomentumManagementConfig | None = None
    detumble: DetumbleConfig | None = None  # B-dot detumble with the torque rods, then attitude control (schema 37); written only when set
    # What simpleNav tells the flight software; None: the true state.
    navigation_error: NavigationErrorConfig | None = None
    fuel_tank: FuelTankConfig | None = None
    propellant_budget: PropellantBudgetConfig | None = None  # see engine/propellant_budget.py

    # The spacecraft's 3D model, if one was built or imported in the model
    # editor; see SpacecraftModelConfig.
    model: SpacecraftModelConfig | None = None
    # The run analyses built on the model and the mounted equipment
    # (ModelAnalysesConfig); None, as every scenario before them: none.
    model_analyses: ModelAnalysesConfig | None = None
    # The thermal model built on the 3D model (schema.thermal.ThermalConfig;
    # docs/developer/thermal-design.md); None, as every scenario before it.
    thermal: ThermalConfig | None = None  # the thermal model on the 3D model (schema/thermal.py, SRS-F-29)
    # The equipment list, system modes and static power budget
    # (schema.budgets.BudgetsConfig; docs/developer/system-budget-phase1-design.md);
    # None, as every scenario before schema version 5. No run uses it yet (B-14).
    budgets: BudgetsConfig | None = None  # equipment list, system modes, power budget (schema/budgets.py, SRS-F-31)

    def mounted_definitions(self) -> list:
        """``(where, mount)`` for every sensor, actuator and RF antenna with
        a mount, in that order."""
        found = [(f"sensor {s.name!r}", s.mount) for s in self.sensors if getattr(s, "mount", None) is not None]
        found += [(f"actuator {a.name!r}", a.mount) for a in self.actuators if getattr(a, "mount", None) is not None]
        if self.rf_link is not None and self.rf_link.antenna_mount is not None:
            found.append(("rf_link antenna", self.rf_link.antenna_mount))
        return found

    def _validate_model(self) -> None:
        """The 3D model, and that each joint's solar array (slice S13) is
        one of the spacecraft's."""
        if self.model is None:
            return
        self.model.validate(self.name)
        arrays = {array.name for array in self.solar_arrays}
        for joint in self.model.joints:
            _require(joint.solar_array == "" or joint.solar_array in arrays,
                     f"{self.name}: model: joint {joint.name!r}: solar_array {joint.solar_array!r} is not a "
                     "solar array of the spacecraft")

    def _validate_mounts(self) -> None:
        part_names = None if self.model is None else [part.name for part in self.model.parts]
        for where, mount in self.mounted_definitions():
            _require(isinstance(mount, MountConfig), f"{self.name}: {where}: mount must be an object")
            mount.validate(f"{self.name}: {where}", part_names)
        if self.model_analyses is not None:
            analyses = self.model_analyses
            analyses.validate(self.name)
            needs_model = [name for name in ("antenna_obstruction", "array_shading", "surface_exposure", "brightness")
                           if getattr(analyses, name)]
            _require(not needs_model or self.model is not None,
                     f"{self.name}: model_analyses: {', '.join(needs_model)} need a 3D model")

    def _validate_libration_station_keeping(self) -> None:
        """``libration_station_keeping``: its own checks, an orbit around
        L1, L2 or L3, and no other station keeping (LP-19 to LP-21); nothing
        without it."""
        if self.libration_station_keeping is None:
            return
        self.libration_station_keeping.validate(self.name)
        reference = libration_reference(self)
        _require(reference.type == "libration_point",
                  f"{self.name}: libration_station_keeping needs a libration_point orbit, not {reference.type!r}")
        _require(reference.libration_point in LIBRATION_COLLINEAR_POINTS,
                  f"{self.name}: libration_station_keeping works on orbits around L1, L2 or L3; the orbits "
                  f"around {reference.libration_point} are stable and need none")
        _require(self.station_keeping is None and self.geo_station_keeping is None and self.phasing_keeping is None,
                  f"{self.name}: libration_station_keeping replaces station_keeping, geo_station_keeping and "
                  "phasing_keeping -- set only one of them")

    def validate(self) -> None:
        _require(name_error("spacecraft", self.name) is None, name_error("spacecraft", self.name) or "")
        # Generous plausibility ceiling (docs/ux_audit.md, "units
        # enforced only by naming convention") -- 1e6 kg is already far
        # above any single real spacecraft (the ISS, the largest
        # crewed structure ever assembled, is about 4.2e5 kg); catches a
        # likely magnitude typo (e.g. grams instead of kilograms)
        # without rejecting anything physically real.
        _require(0.0 < self.dry_mass_kg <= 1.0e6,
                  f"{self.name}: dry_mass_kg must be in (0, 1e6] -- if your intended value is outside "
                  "this range, check for a units mixup (e.g. g instead of kg)")
        _require(len(self.inertia_kg_m2) == 9, f"{self.name}: inertia_kg_m2 must have 9 elements (3x3, row-major)")
        # Real bug, found against a real (newer) Basilisk build: Basilisk's
        # own HubEffector::validateConfiguration() -- added after this
        # project's verified 2.12.0 baseline, see
        # src/architecture/utilities/avsEigenSupport.cpp's
        # eigenIsValidInertiaMatrix() -- now rejects an inertia tensor
        # whose principal moments violate the triangle inequality (no
        # rigid body's principal moment may exceed the sum of the other
        # two), previously only caught deep inside InitializeSimulation()
        # with a cryptic C++ message ("IHubPntBc_B is not a valid inertia
        # tensor") rather than at scenario-validation time. Confirmed
        # directly: tests/test_gravity_gradient.py shipped exactly this
        # mistake (diag(5, 10, 20): 5+10 < 20), undetected against 2.12.0.
        # Scoped to the diagonal case -- every inertia_kg_m2 across this
        # project's own bundled templates/scenarios is diagonal (confirmed
        # by sweeping all of them), and a diagonal matrix's diagonal
        # entries ARE its principal moments directly, with no eigenvalue
        # decomposition needed (this module deliberately has no numpy
        # dependency -- see its own "standalone, no Basilisk needed"
        # design). A fully general (off-diagonal-populated) tensor still
        # reaches Basilisk's own runtime check unvalidated here, just
        # without this earlier, clearer message.
        inertia_diag = (self.inertia_kg_m2[0], self.inertia_kg_m2[4], self.inertia_kg_m2[8])
        inertia_off_diag = (self.inertia_kg_m2[1], self.inertia_kg_m2[2], self.inertia_kg_m2[3],
                             self.inertia_kg_m2[5], self.inertia_kg_m2[6], self.inertia_kg_m2[7])
        if all(v == 0.0 for v in inertia_off_diag):
            ix, iy, iz = inertia_diag
            _require(ix > 0.0 and iy > 0.0 and iz > 0.0,
                      f"{self.name}: inertia_kg_m2's diagonal entries (principal moments) must be positive")
            _require(ix + iy >= iz and iy + iz >= ix and ix + iz >= iy,
                      f"{self.name}: inertia_kg_m2's diagonal entries ({ix:g}, {iy:g}, {iz:g}) violate the "
                      "triangle inequality -- no rigid body's principal moment of inertia can exceed the "
                      "sum of the other two; check for a units/axis mixup")
        _require(_finite_vector(self.center_of_mass_b_m)
                 and math.sqrt(sum(v * v for v in self.center_of_mass_b_m)) <= 100.0,
                 f"{self.name}: center_of_mass_b_m must be a finite [x, y, z] within 100 m of point B")
        self._validate_model()
        self._validate_mounts()
        if self.thermal is not None:
            _require(isinstance(self.thermal, ThermalConfig), f"{self.name}: thermal must be an object")
            self.thermal.validate(self.name, thermal_schema.context_for(self))
        if self.budgets is not None:
            _require(isinstance(self.budgets, BudgetsConfig), f"{self.name}: budgets must be an object")
            self.budgets.validate(self.name, self)
        _require(len(self.sigma_bn_init) == 3, f"{self.name}: sigma_bn_init must have 3 elements")
        _require(len(self.omega_bn_b_init_rad_s) == 3, f"{self.name}: omega_bn_b_init_rad_s must have 3 elements")
        # drag_coeff/drag_area_m2/srp_coeff/srp_area_m2 feed straight into
        # Basilisk's exponentialAtmosphere drag effector/SRP effector as a
        # physical coefficient/projected area (engine.service) -- neither
        # effector itself rejects a non-positive value (no crash, no
        # exception), so a <= 0 area/coefficient here would otherwise
        # silently produce a reversed or zero drag/SRP force instead of a
        # clear error, including when the other three are left at their
        # schema defaults and only one was mistyped. Validated
        # unconditionally (not just when enable_drag/enable_srp is True)
        # so toggling either flag on later can't resurface an
        # already-invalid value unnoticed.
        _require(self.drag_coeff > 0, f"{self.name}: drag_coeff must be > 0")
        # Generous plausibility ceilings (docs/ux_audit.md, "units
        # enforced only by naming convention") -- 10,000 m^2 is already
        # far above any real spacecraft's cross-sectional area (even the
        # ISS's combined structure/arrays is a few thousand m^2); catches
        # a likely magnitude typo without rejecting anything real.
        _require(0.0 < self.drag_area_m2 <= 1.0e4,
                  f"{self.name}: drag_area_m2 must be in (0, 1e4] -- if your intended value is outside "
                  "this range, check for a units mixup (e.g. cm^2 instead of m^2)")
        _require(self.srp_coeff > 0, f"{self.name}: srp_coeff must be > 0")
        _require(0.0 < self.srp_area_m2 <= 1.0e4,
                  f"{self.name}: srp_area_m2 must be in (0, 1e4] -- if your intended value is outside "
                  "this range, check for a units mixup (e.g. cm^2 instead of m^2)")
        try:
            self.orbit.validate()
        except ScenarioValidationError as exc:  # name the spacecraft: the orbit's own messages cannot
            raise ScenarioValidationError(f"{self.name}: orbit: {exc}") from None

        _require(self.fsw_mode is None or self.fsw_mode in SUPPORTED_FSW_MODES,
                  f"{self.name}: fsw_mode {self.fsw_mode!r} must be None or one of {SUPPORTED_FSW_MODES}")
        if self.fsw_mode == "locationPointing":
            has_gs = bool(self.fsw_params.get("target_ground_station"))
            has_body = bool(self.fsw_params.get("target_body"))
            _require(has_gs != has_body,  # xor: exactly one target
                      f"{self.name}: fsw_mode 'locationPointing' needs exactly one of "
                      "fsw_params['target_ground_station'] or fsw_params['target_body']")
        timeline_errors = attitude_timeline_errors(self)
        _require(not timeline_errors, timeline_errors[0] if timeline_errors else "")
        flight_software_schema.validate_spacecraft(self)
        ground_link_schema.validate_spacecraft(self)
        cfs_schema.validate_spacecraft(self)
        if self.fsw_mode == "sunSafePoint" and self.fsw_params.get("use_css_estimation"):
            _require(any(s.kind == "coarse_sun_sensor" for s in self.sensors),
                      f"{self.name}: fsw_params['use_css_estimation'] is set but this spacecraft has no "
                      "'coarse_sun_sensor' sensors to estimate sun-heading from")
        if self.comms_pointing is not None:
            _require(self.fsw_mode is None,
                      f"{self.name}: comms_pointing and fsw_mode cannot both be set -- comms_pointing "
                      "already builds its own Sun-pointing/ground-station-pointing guidance chains "
                      f"internally (got fsw_mode={self.fsw_mode!r})")
            # Comms pointing drives an idealised torque, not actuators; with
            # actuators the run failed asking for fsw_mode, which this
            # check above forbids (audit M16).
            _require(not self.actuators,
                      f"{self.name}: comms_pointing commands an idealised control torque and cannot drive "
                      "actuators -- remove the actuators from this spacecraft, or use an fsw_mode instead")

        sensor_names = [s.name for s in self.sensors]
        _require(len(sensor_names) == len(set(sensor_names)),
                  f"{self.name}: sensor names must be unique, got {sensor_names}")
        for sensor in self.sensors:
            _require(bool(sensor.kind) and bool(sensor.name), f"{self.name}: every sensor needs kind and name")
            _require(name_error("sensor", sensor.name) is None, _prefixed(self.name, name_error("sensor", sensor.name)))
            _require(sensor.kind in SUPPORTED_SENSOR_KINDS,
                      f"{self.name}: sensor {sensor.name!r} kind {sensor.kind!r} must be one of "
                      f"{SUPPORTED_SENSOR_KINDS}")
            if sensor.kind == "coarse_sun_sensor":
                nHat_B = sensor.params.get("nHat_B")
                _require(nHat_B is not None and _is_direction_vector(nHat_B),
                          f"{self.name}: coarse_sun_sensor {sensor.name!r} needs params['nHat_B'] "
                          "as a non-zero, finite 3-element body-frame boresight unit vector")
            if sensor.kind == "thermal":
                _validate_thermal_sensor(self.name, sensor)
            if sensor.kind in SCHEMA_17_SENSOR_KINDS:
                _validate_schema_17_sensor(self.name, sensor)

        if self.geo_station_keeping is not None:
            self.geo_station_keeping.validate(self.name)
            _require(self.station_keeping is None and self.phasing_keeping is None,
                      f"{self.name}: geo_station_keeping replaces station_keeping and phasing_keeping -- "
                      "set only one of them")
        self._validate_libration_station_keeping()
        facet_names = [f.name for f in self.facets]
        _require(len(facet_names) == len(set(facet_names)),
                  f"{self.name}: facet names must be unique, got {facet_names}")
        for facet in self.facets:
            facet.validate(self.name)
        actuator_names = [a.name for a in self.actuators]
        _require(len(actuator_names) == len(set(actuator_names)),
                  f"{self.name}: actuator names must be unique, got {actuator_names}")
        for actuator in self.actuators:
            _require(bool(actuator.kind) and bool(actuator.name), f"{self.name}: every actuator needs kind and name")
            _require(name_error("actuator", actuator.name) is None,
                     _prefixed(self.name, name_error("actuator", actuator.name)))
            _require(actuator.kind in SUPPORTED_ACTUATOR_KINDS,
                      f"{self.name}: actuator {actuator.name!r} kind {actuator.kind!r} must be one of "
                      f"{SUPPORTED_ACTUATOR_KINDS}")
            if actuator.kind == "reaction_wheel":
                gsHat_B = actuator.params.get("gsHat_B")
                _require(gsHat_B is not None and _is_direction_vector(gsHat_B),
                          f"{self.name}: reaction_wheel {actuator.name!r} needs params['gsHat_B'] "
                          "as a non-zero, finite 3-element body-frame spin-axis unit vector")
                rw_errors = reaction_wheel_param_errors(f"{self.name}: reaction_wheel {actuator.name!r}", actuator.params)
                _require(not rw_errors, "; ".join(rw_errors))
                rw_type = actuator.params.get("rw_type", "custom")
                if rw_type == "custom":
                    # Confirmed directly against simIncludeRW.py's rwFactory.create(): the
                    # "custom" type's own method (unlike every named hardware type, e.g.
                    # "Honeywell_HR16") does nothing -- it relies entirely on these two
                    # kwargs. Missing either one makes rwFactory.create() call exit(1)
                    # directly (not a raised exception) -- which kills the whole
                    # SpaceMissionStudio process with no traceback, not just this one
                    # simulation run -- so this schema requires them explicitly instead
                    # of ever reaching that call with a bare rw_type="custom".
                    has_u_max_guard = (actuator.params.get("u_max") is not None
                                       or actuator.params.get("useMaxTorque") is False)
                    _require(has_u_max_guard,
                              f"{self.name}: reaction_wheel {actuator.name!r} uses rw_type='custom' (the "
                              "default) but has no params['u_max'] [N*m] -- rwFactory.create() hard-exits "
                              "the whole process (not a catchable error) on a non-positive u_max for a "
                              "default-saturating custom wheel; set params['u_max'], set "
                              "params['useMaxTorque']=False, or use a named params['rw_type'] (e.g. "
                              "'Honeywell_HR16') with its own built-in default instead")
                    has_inertia = (actuator.params.get("Js") is not None
                                   or (actuator.params.get("Omega_max") is not None
                                       and actuator.params.get("maxMomentum") is not None))
                    _require(has_inertia,
                              f"{self.name}: reaction_wheel {actuator.name!r} uses rw_type='custom' (the "
                              "default) but has no params['Js'] [kg*m^2] (spin-axis inertia) and no "
                              "params['Omega_max']+params['maxMomentum'] pair to derive it from -- "
                              "rwFactory.create() cannot build this wheel's inertia without one of those; "
                              "set one, or use a named params['rw_type'] with its own built-in default")
                    # Confirmed directly against simIncludeRW.py: giving Js
                    # AND the Omega_max+maxMomentum pair together is a
                    # SEPARATE exit(1) hard-crash (rwFactory.create() builds
                    # the wheel's inertia exactly one way, never both) --
                    # found by exactly this combination in a real, already
                    # -shipped params dict (engine.spacecraft_templates.py's
                    # _RW_EXAMPLE_PARAMS, fixed alongside this check).
                    _require(not (actuator.params.get("Js") is not None
                                  and actuator.params.get("Omega_max") is not None
                                  and actuator.params.get("maxMomentum") is not None),
                              f"{self.name}: reaction_wheel {actuator.name!r} uses rw_type='custom' (the "
                              "default) with params['Js'] AND both params['Omega_max']/params['maxMomentum'] "
                              "set -- rwFactory.create() hard-exits the whole process because it builds this "
                              "wheel's inertia exactly one way, never both; remove params['Js'] (let it be "
                              "derived from Omega_max/maxMomentum) or remove the Omega_max/maxMomentum pair")
                options = NAMED_RW_MAX_MOMENTUM_OPTIONS.get(rw_type)
                if options is not None:
                    max_momentum = actuator.params.get("maxMomentum")
                    _require(isinstance(max_momentum, (int, float)) and float(max_momentum) in options,
                              f"{self.name}: reaction_wheel {actuator.name!r} is a {rw_type}, which Basilisk "
                              f"builds only with params['maxMomentum'] set to one of {options} N*m*s (got "
                              f"{max_momentum!r}); for another size, use rw_type 'custom' with maxMomentum, "
                              "Omega_max and u_max")
                # Optional motor-thermal model (motorThermal.MotorThermal,
                # see engine.fsw.build_reaction_wheel_motor_thermal) -- an
                # all-or-nothing group, confirmed directly against
                # motorThermal.cpp's own Reset(): currentTemperature at or
                # below absolute zero (its constructor default, -273.15),
                # a non-positive ambientThermalResistance/motorHeatCapacity
                # (both default to -1.0), or an efficiency outside the
                # OPEN interval (0, 1) -- note 1.0 itself is rejected, not
                # just values above it; its own constructor default is
                # exactly 1.0, which would otherwise hard-exit the whole
                # process the moment ANY motor-thermal field was set -- all
                # hard-exit the whole process via bskLogger.bskError (not a
                # catchable exception), so every field in this group is
                # required together the moment any one of them is set,
                # rather than ever reaching Basilisk with a partially
                # -configured motor-thermal model.
                _MOTOR_THERMAL_KEYS = (
                    "motor_thermal_initial_temp_c", "motor_thermal_efficiency",
                    "motor_thermal_ambient_resistance_w_c", "motor_thermal_heat_capacity_j_c",
                )
                if any(key in actuator.params for key in _MOTOR_THERMAL_KEYS):
                    missing = [key for key in _MOTOR_THERMAL_KEYS if key not in actuator.params]
                    _require(not missing,
                              f"{self.name}: reaction_wheel {actuator.name!r} has some but not all of "
                              f"{_MOTOR_THERMAL_KEYS} set -- motorThermal.MotorThermal hard-exits the whole "
                              f"process on an unset field in this group; missing {missing}")
                    _require(_is_finite_number(actuator.params["motor_thermal_initial_temp_c"])
                             and actuator.params["motor_thermal_initial_temp_c"] > -273.15,
                             f"{self.name}: reaction_wheel {actuator.name!r} needs "
                             "params['motor_thermal_initial_temp_c'] above absolute zero (-273.15 C)")
                    efficiency = actuator.params["motor_thermal_efficiency"]
                    _require(0.0 < efficiency < 1.0,
                              f"{self.name}: reaction_wheel {actuator.name!r} needs "
                              "0 < params['motor_thermal_efficiency'] < 1 (1.0 itself is rejected by "
                              "motorThermal.MotorThermal, which models it as a real inefficiency)")
                    _require(actuator.params["motor_thermal_ambient_resistance_w_c"] > 0,
                              f"{self.name}: reaction_wheel {actuator.name!r} needs "
                              "params['motor_thermal_ambient_resistance_w_c'] > 0")
                    _require(actuator.params["motor_thermal_heat_capacity_j_c"] > 0,
                              f"{self.name}: reaction_wheel {actuator.name!r} needs "
                              "params['motor_thermal_heat_capacity_j_c'] > 0")
            if actuator.kind == "thruster":
                r_B = actuator.params.get("r_B")
                _require(r_B is not None and len(r_B) == 3,
                          f"{self.name}: thruster {actuator.name!r} needs params['r_B'] as a 3-element "
                          "body-frame location [m]")
                tHat_B = actuator.params.get("tHat_B")
                _require(tHat_B is not None and len(tHat_B) == 3,
                          f"{self.name}: thruster {actuator.name!r} needs params['tHat_B'] as a 3-element "
                          "body-frame thrust-direction unit vector [-]")
                _require(actuator.params.get("MaxThrust") is not None,
                          f"{self.name}: thruster {actuator.name!r} needs params['MaxThrust'] [N] -- "
                          "simIncludeThruster.thrusterFactory()'s own default (0.2 N) is easy to mistake "
                          "for a wiring bug rather than a deliberately tiny thruster, so this schema "
                          "requires it explicitly rather than silently falling back to it")
                thruster_errors = thruster_param_errors(f"{self.name}: thruster {actuator.name!r}", actuator.params)
                _require(not thruster_errors, "; ".join(thruster_errors))
            if actuator.kind == "magnetic_torque_rod":
                gtHat_B = actuator.params.get("gtHat_B")
                _require(gtHat_B is not None and _is_direction_vector(gtHat_B),
                          f"{self.name}: magnetic_torque_rod {actuator.name!r} needs params['gtHat_B'] as a "
                          "non-zero, finite 3-element body-frame dipole-axis unit vector [-]")
                _require(_is_finite_number(actuator.params.get("max_dipole_a_m2"))
                         and actuator.params["max_dipole_a_m2"] > 0,
                          f"{self.name}: magnetic_torque_rod {actuator.name!r} needs params['max_dipole_a_m2'] "
                          "> 0 [A*m^2] (maximum commandable dipole magnitude)")

        # engine.fsw/engine.service build exactly one PRIMARY control-torque
        # path per spacecraft (reaction wheels via rwMotorTorque, OR
        # thrusters via thrForceMapping/thrFiringSchmitt) -- mixing both for
        # primary control would need a control-allocation module (e.g.
        # Basilisk's torqueScheduler) this app does not build yet. The one
        # exception is momentum_dumping (below), where thrusters have a
        # DIFFERENT, non-competing job (bleeding off RW momentum, not
        # attitude control) -- so the mix is required there, not rejected.
        actuator_kinds_present = {a.kind for a in self.actuators}
        if (self.momentum_dumping is None
                and "reaction_wheel" in actuator_kinds_present and "thruster" in actuator_kinds_present):
            _require(False,
                      f"{self.name}: actuators mix 'reaction_wheel' and 'thruster' kinds -- only one control "
                      "-torque actuator type per spacecraft is simulated (unless momentum_dumping is set, which "
                      "requires exactly this mix); remove one kind's actuators, or set momentum_dumping")
        # "magnetic_torque_rod" has no PRIMARY attitude-control role in this
        # app at all (no B-dot-style detumble/pointing controller is built
        # -- see engine.fsw's module docstring) -- its only simulated job is
        # magnetic_momentum_management's continuous RW desaturation, so a
        # magnetic_torque_rod actuator with that config unset would simply
        # never receive a command.
        _validate_control_actuators(self, actuator_kinds_present)

        if self.power is not None:
            self.power.validate(self.name)
        if self.rf_link is not None:
            self.rf_link.validate(self.name)
        if self.rf_link is not None and self.rf_link.antenna_pattern != "fixed":
            _require(self.rf_link.antenna_boresight_b is not None or self.comms_pointing is not None,
                      f"{self.name}: rf_link.antenna_pattern {self.rf_link.antenna_pattern!r} needs "
                      "rf_link.antenna_boresight_b (or comms_pointing's): the gain toward the station depends "
                      "on where the antenna points")
        for array in self.solar_arrays:
            array.validate(self.name)
        array_names = [array.name for array in self.solar_arrays]
        _require(len(set(array_names)) == len(array_names), f"{self.name}: solar array names must be unique")
        _require(sum(array.mass_kg for array in self.solar_arrays) < self.dry_mass_kg,
                  f"{self.name}: the solar arrays weigh as much as dry_mass_kg or more -- dry_mass_kg is the "
                  "whole dry spacecraft, arrays included")
        arms_schema.validate_segments(self)
        _validate_slosh(self)
        _validate_facet_shadowing(self)
        _validate_earth_radiation_pressure(self)
        if self.data_handling is not None:
            self.data_handling.validate(self.name)
            _require(self.power is not None or not self.data_handling.needs_power,
                      f"{self.name}: data_handling draws power (an instrument's power_w or transmitter_power_w "
                      "> 0) but this spacecraft has no power budget -- add one, or set those to 0")
        if self.comms_pointing is not None:
            self.comms_pointing.validate(self.name)
            _require(self.power is not None or self.comms_pointing.comms_power_w == 0.0,
                      f"{self.name}: comms_pointing.comms_power_w > 0 needs this spacecraft's power "
                      "also set (nothing to draw that power from otherwise)")
        if self.station_keeping is not None:
            self.station_keeping.validate(self.name)
        if self.phasing_keeping is not None:
            _require(self.station_keeping is not None,
                      f"{self.name}: phasing_keeping requires station_keeping to also be set on this spacecraft "
                      "-- they share one physical thruster/propellant tank (see PhasingKeepingConfig's docstring)")
            self.phasing_keeping.validate(self.name)
        if self.roe_formation is not None:
            _require(self.station_keeping is not None,
                      f"{self.name}: roe_formation requires station_keeping to also be set on this spacecraft "
                      "-- the ROE controller fires its thruster and uses its tank")
            _require(self.phasing_keeping is None,
                      f"{self.name}: roe_formation and phasing_keeping both control the same formation -- "
                      "keep one of them")
            self.roe_formation.validate(self.name)
        if self.optical_navigation is not None:
            self.optical_navigation.validate(self.name)
        if self.landmark_navigation is not None:
            self.landmark_navigation.validate(self.name)
        if self.constant_thrust is not None:
            self.constant_thrust.validate(self.name)
        if self.momentum_dumping is not None:
            _require("reaction_wheel" in actuator_kinds_present,
                      f"{self.name}: momentum_dumping needs at least one 'reaction_wheel' actuator (momentum to "
                      "dump) on this spacecraft")
            _require("thruster" in actuator_kinds_present,
                      f"{self.name}: momentum_dumping needs at least one 'thruster' actuator (desaturation "
                      "hardware) on this spacecraft")
            # engine.service builds BOTH desaturation control paths with no
            # runtime guard against this -- two independent controllers would
            # silently fight over the same reaction wheels (confirmed by
            # direct audit: momentum_dumping and magnetic_momentum_management
            # are each handled in their own independent `if` block, not
            # elif). This schema check is what engine.service's own comment
            # ("Scenario.validate() guarantees these are mutually exclusive")
            # already assumed existed; it didn't until now.
            _require(self.magnetic_momentum_management is None,
                      f"{self.name}: momentum_dumping and magnetic_momentum_management are mutually exclusive "
                      "RW-desaturation strategies -- set at most one (both would independently command the "
                      "same reaction wheels)")
            self.momentum_dumping.validate(self.name)
        if self.magnetic_momentum_management is not None:
            _require("reaction_wheel" in actuator_kinds_present,
                      f"{self.name}: magnetic_momentum_management needs at least one 'reaction_wheel' actuator "
                      "(momentum to manage) on this spacecraft")
            _require("magnetic_torque_rod" in actuator_kinds_present,
                      f"{self.name}: magnetic_momentum_management needs at least one 'magnetic_torque_rod' "
                      "actuator (desaturation hardware) on this spacecraft")
            num_reaction_wheels = sum(1 for a in self.actuators if a.kind == "reaction_wheel")
            self.magnetic_momentum_management.validate(self.name, num_reaction_wheels)
        _validate_control_design(self)
        if self.navigation_error is not None:
            _require(self.fsw_mode is not None or self.comms_pointing is not None,
                     f"{self.name}: navigation_error needs attitude flight software (a pointing mode or comms "
                     "pointing): only then is there navigation to perturb")
            self.navigation_error.validate(self.name)
        if self.propellant_budget is not None:
            self.propellant_budget.validate(self.name)
        if self.fuel_tank is not None:
            _require("thruster" in actuator_kinds_present,
                      f"{self.name}: fuel_tank needs at least one 'thruster' actuator on this spacecraft to "
                      "draw propellant from")
            self.fuel_tank.validate(self.name)


@dataclass
class GravityConfig:
    central_body: str = "earth"
    central_body_degree: int = 0  # 0 == point-mass only
    # The highest order of the field's terms, 0 to the degree: 0 keeps the
    # zonal terms only (J2, J3, ...). Empty (the default) = the degree, a
    # full field. Written only when set (schema 27, decision GO-1).
    central_body_order: int | None = None
    third_body_perturbers: list = field(default_factory=list)  # e.g. ["sun", "moon"]
    # A small body's gravity from its shape model at constant density
    # (Basilisk's polyhedralGravityModel) instead of a point mass.
    polyhedral_gravity: bool = False
    # Sunlight the central body reflects onto the coarse sun sensors
    # (Basilisk's albedo module with the body's measured albedo map).
    albedo: bool = False

    def validate(self) -> None:
        _require(self.central_body in SUPPORTED_CENTRAL_BODIES + SMALL_BODY_CENTRAL_BODIES,
                  _body_problem("gravity.central_body", self.central_body, small_bodies=True))
        _require(isinstance(self.polyhedral_gravity, bool), "gravity.polyhedral_gravity must be true or false")
        _require(not self.polyhedral_gravity or self.central_body in SMALL_BODY_CENTRAL_BODIES,
                  f"gravity.polyhedral_gravity needs a small body with a shape model as the central body "
                  f"({', '.join(SMALL_BODY_CENTRAL_BODIES)}), not {self.central_body!r}")
        _require(isinstance(self.albedo, bool), "gravity.albedo must be true or false")
        _require(not self.albedo or self.central_body in ALBEDO_MAPS,
                  f"gravity.albedo needs a central body with an albedo map ({', '.join(ALBEDO_MAPS)}), "
                  f"not {self.central_body!r}")
        _require(self.central_body_degree >= 0, "gravity.central_body_degree must be >= 0")
        # The fields engine.gravity_field loads; checked here too so that
        # `spacemissionstudio validate` and Save refuse what a run would.
        field = GRAVITY_FIELDS.get(self.central_body)
        _require(self.central_body_degree == 0 or field is not None,
                  f"gravity.central_body_degree > 0 (spherical-harmonics gravity) needs a central body with a "
                  f"gravity field ({', '.join(GRAVITY_FIELDS)}), not {self.central_body!r} -- set "
                  f"central_body_degree = 0 (point mass)")
        if field is not None:
            _require(self.central_body_degree <= field[1],
                     f"gravity.central_body_degree must be <= {field[1]} (the {field[0]} field's maximum)")
        if self.central_body_order is not None:
            order = self.central_body_order
            _require(isinstance(order, int) and not isinstance(order, bool) and 0 <= order <= self.central_body_degree
                     and self.central_body_degree > 0,
                     f"gravity.central_body_order must be a whole number from 0 to the degree "
                     f"({self.central_body_degree}), or empty for the degree; it needs a degree above 0",
                     "schema.gravity_order", actual=str(order), limit=str(self.central_body_degree))
        for name in self.third_body_perturbers:
            _require(name in SUPPORTED_CENTRAL_BODIES,
                      _body_problem("gravity.third_body_perturbers entry", name))


@dataclass
class GroundStationConfig:
    """A ground station. Coordinates are geodetic on the WGS-84 ellipsoid
    for Earth (planetocentric on a sphere for other bodies); longitude is
    east positive; see :mod:`engine.geodesy` (ECSS-E-ST-10-09C 5.4.6a)."""

    name: str
    latitude_deg: float  # [deg] geodetic latitude, north positive
    longitude_deg: float  # [deg] east positive
    altitude_m: float = 0.0  # [m] height above the ellipsoid
    min_elevation_deg: float = 10.0
    # Receive-side link-budget parameters -- only meaningful for a
    # spacecraft that also has RFLinkConfig set (see engine.link_budget);
    # harmless, unused defaults otherwise.
    rx_antenna_gain_dbi: float = 0.0  # [dBi] ground station receive antenna gain
    system_noise_temp_k: float = 290.0  # [K] ground receiver system noise temperature

    def validate(self) -> None:
        _require(name_error("ground station", self.name) is None, name_error("ground station", self.name) or "")
        _require(-90.0 <= self.latitude_deg <= 90.0, f"{self.name}: latitude_deg must be in [-90, 90]")
        _require(-180.0 <= self.longitude_deg <= 180.0, f"{self.name}: longitude_deg must be in [-180, 180]")
        _require(0.0 <= self.min_elevation_deg < 90.0, f"{self.name}: min_elevation_deg must be in [0, 90)")
        _require(self.system_noise_temp_k > 0, f"{self.name}: system_noise_temp_k must be > 0")


#: Central body -> (gravity field, its maximum degree and order); the files are
#: Basilisk's support data and the package's data/gravity (engine.gravity_field).
GRAVITY_FIELDS = {"earth": ("GGM03S", 180), "mars barycenter": ("GGM2B", 80), "moon": ("GRGM900C", 180),
                  "venus": ("MGNP180U", 70), "mercury": ("HgM008", 100), "jupiter barycenter": ("JUP365", 10)}
#: Central body -> the highest degree with tesseral terms, where its field has the zonal terms only above it.
ZONAL_ABOVE_DEGREE = {"jupiter barycenter": 1}
#: Central body -> its magnetic field model: Basilisk's World Magnetic Model of the Earth, or its centred dipole
#: (engine.magnetic_dipole). A magnetometer, magnetic momentum management, a residual dipole and momentum-bias torque
#: rods need one.
MAGNETIC_FIELDS = {"earth": "WMM", "mercury": "centred dipole", "jupiter barycenter": "centred dipole"}
MAX_GRAVITY_DEGREE = max(degree for _name, degree in GRAVITY_FIELDS.values())
SUPPORTED_SPACE_WEATHER_SOURCES = ("bundled", "local_file")
SUPPORTED_FORECAST_PERCENTILES = (95.0, 50.0, 5.0)  # [%] MSFC's published columns


# The atmosphere models a run with drag can use (SpaceWeatherConfig.atmosphere_model), and the published
# profiles "tabular" interpolates (atmosphere_table; engine.atmosphere_tables has their sources and ranges).
# "constant" (decision AT-2) is one density everywhere; "user" (decision AT-1) is a table of your own
# (atmosphere_table_file).
ATMOSPHERE_MODELS = ("nrlmsise00", "exponential", "tabular", "jacchia_roberts", "constant")
ATMOSPHERE_TABLES = ("us_standard_1976", "earthgram_2016_nominal", "nrlmsise00_nominal", "user")
#: [kg/m^3] The largest constant density: above sea level's (about 1.2), a mistyped value.
MAX_CONSTANT_DENSITY_KG_M3 = 10.0


@dataclass
class SpaceWeatherConfig:
    """See engine/spaceweather.py and engine/service.py. Real data only
    (user requirement): ``source`` is ``"bundled"`` (the default:
    CelesTrak's SW-All file shipped with the app -- observed since 1957,
    a 45-day forecast, NOAA's monthly F10.7 forecast to 2041 -- or a newer
    one the startup prompt downloaded) or ``"local_file"`` (your own
    CelesTrak ``.txt``/``.csv`` file, used only when
    ``local_file_path`` is set). SpaceMissionStudio never accesses the
    network at runtime. The ``"synthetic"`` profile of schema versions
    1-2 was removed; ``schema.migrations`` moves old files to
    ``"bundled"``.

    ``atmosphere_model`` selects which Basilisk atmosphere-density model
    ``engine.service`` builds for ``enable_drag`` spacecraft:
    ``"nrlmsise00"`` (the original, only model this project used to wire
    up -- needs the ``source``/``forecast_percentile`` space-weather machinery
    below) or ``"exponential"`` (Basilisk's ``ExponentialAtmosphere``, a
    simple per-planet scale-height model that ignores ``source``/
    ``forecast_percentile``/``local_file_path`` entirely -- no F10.7/Ap
    dependence at all). ``engine.service`` configures it with Basilisk's
    own ``simSetPlanetEnvironment.exponentialAtmosphere()`` helper (the
    same sea-level Earth baseDensity/scaleHeight a real shipped Basilisk
    example, ``examples/scenarioDragDeorbit.py``, uses for its own
    exponential-model deorbit case -- not hand-picked constants). Confirmed
    directly against real Basilisk (a standalone density-recorder run, not
    guessed) that a single sea-level exponential decay under-predicts
    density at typical LEO altitudes by many orders of magnitude compared
    to NRLMSISE-00 -- an inherent limitation of this simple model, not a
    wiring bug: pick ``"exponential"`` for speed/simplicity (e.g. a quick
    order-of-magnitude check with no space-weather dependency), never for
    an accurate drag/decay estimate, which needs ``"nrlmsise00"``. Real
    user question: "why can't I select the
    atmospheric drag model, other tools let me choose Jacchia-Roberts or
    NRLMSISE-00" -- Basilisk (checked directly against its own
    ``src/simulation/environment/`` tree, not assumed) ships exactly
    three atmosphere models: ``MsisAtmosphere`` (NRLMSISE-00),
    ``ExponentialAtmosphere``, and ``TabularAtmosphere`` (an altitude/
    density/temperature table): ``"tabular"`` interpolates one of the
    published profiles Basilisk ships, named by ``atmosphere_table``
    (``ATMOSPHERE_TABLES``: the US Standard Atmosphere 1976, Earth-GRAM 2016's
    and NRLMSISE-00's nominal profiles; ``engine.atmosphere_tables``), with
    no space-weather dependence and zero density above the table's top.
    Basilisk has no Jacchia-Roberts model; ``"jacchia_roberts"`` (schema
    20) is GMAT's, ported to an SMS module (``engine.jacchia_roberts``,
    decisions JR-1 to JR-7). It reads the same real space weather as
    NRLMSISE-00: ``source``, ``forecast_percentile`` and the files apply.

    ``forecast_percentile`` sets how active the predicted Sun is: past
    the observations, every day uses NASA MSFC's prediction at its 95th
    (conservative: ESA AD10 Sec. 5.9 for operations), 50th (nominal; AD10
    for end of life) or 5th percentile. Observed days are always the
    observations. (Schema v3 also had a "conservative" ``activity_level``
    holding F10.7/Ap at a percentile of the historical record;
    ``schema.migrations`` turns it into the 95th percentile.)
    """

    source: str = "bundled"  # "bundled" | "local_file"
    local_file_path: str | None = None
    cache_dir: str | None = None  # defaults to engine.spaceweather's own cache dir when None
    # "nrlmsise00" | "exponential" | "tabular" | "jacchia_roberts" (schema 21) | "constant" (decision AT-2)
    atmosphere_model: str = "nrlmsise00"
    # The profile "tabular" interpolates (ATMOSPHERE_TABLES); written only
    # with "tabular": a scenario without it saves, and hashes, as before.
    atmosphere_table: str = "us_standard_1976"
    # [%] which of MSFC's predicted percentiles drives the days past the
    # observations: 95 conservative (ESA AD10 Sec. 5.9, operations), 50
    # nominal (AD10, end of life), 5 low
    forecast_percentile: float = 50.0
    msfc_file_path: str | None = None  # your own MSFC prediction table; None = the one shipped with the app
    # Your own table of density against altitude for atmosphere_table
    # "user": a CSV file of altitude [km], density [kg/m^3] and optionally
    # temperature [K], absolute or relative to the scenario file. Written
    # only with that table (schema 27, decision AT-1).
    atmosphere_table_file: str | None = None
    # [kg/m^3] The density everywhere for atmosphere_model "constant".
    # Written only with that model (schema 27, decision AT-2).
    constant_density_kg_m3: float | None = None

    def validate(self) -> None:
        _require(self.source in SUPPORTED_SPACE_WEATHER_SOURCES,
                  f"space_weather.source {self.source!r} must be one of {SUPPORTED_SPACE_WEATHER_SOURCES}")
        if self.source == "local_file":
            _require(bool(self.local_file_path),
                      "space_weather.source is 'local_file' but local_file_path was not set")
        _require(self.atmosphere_model in ATMOSPHERE_MODELS,
                  f"space_weather.atmosphere_model {self.atmosphere_model!r} must be one of "
                  f"{', '.join(repr(m) for m in ATMOSPHERE_MODELS)}")
        _require(self.atmosphere_table in ATMOSPHERE_TABLES,
                  f"space_weather.atmosphere_table {self.atmosphere_table!r} must be one of "
                  f"{', '.join(repr(t) for t in ATMOSPHERE_TABLES)}")
        if self.atmosphere_model == "tabular" and self.atmosphere_table == "user":
            _require(isinstance(self.atmosphere_table_file, str) and bool(self.atmosphere_table_file.strip()),
                     "space_weather.atmosphere_table is 'user' but atmosphere_table_file was not set",
                     "schema.atmosphere_table_file")
        if self.atmosphere_model == "constant":
            density = self.constant_density_kg_m3
            _require(_is_finite_number(density) and 0.0 < float(density or 0.0) <= MAX_CONSTANT_DENSITY_KG_M3,
                     f"space_weather.constant_density_kg_m3 must be above 0 and at most "
                     f"{MAX_CONSTANT_DENSITY_KG_M3:g} kg/m^3 for the 'constant' atmosphere",
                     "schema.constant_density", actual=f"{density}", limit=f"{MAX_CONSTANT_DENSITY_KG_M3:g} kg/m^3")
        # Text such as "95" gave a bare ValueError (audit L29).
        _require(_is_finite_number(self.forecast_percentile)
                  and float(self.forecast_percentile) in SUPPORTED_FORECAST_PERCENTILES,
                  f"space_weather.forecast_percentile {self.forecast_percentile!r} must be one of "
                  f"{SUPPORTED_FORECAST_PERCENTILES} (MSFC's published percentiles)")


@dataclass
class DispersionConfig:
    """One dispersed quantity for one spacecraft in a Monte Carlo batch, or
    for the atmosphere (``density_scale``, schema 8, decision MC-37) --
    see :data:`DISPERSION_QUANTITIES`/:data:`DISPERSION_KINDS_BY_QUANTITY`
    for what's supported and ``engine/monte_carlo.py`` for how each pairing
    maps onto a ``Basilisk.utilities.MonteCarlo.Dispersions`` class.
    """

    spacecraft: str  # must match a SpacecraftConfig.name in this scenario; empty for density_scale (the atmosphere's)
    quantity: str  # one of DISPERSION_QUANTITIES
    kind: str  # one of DISPERSION_KINDS_BY_QUANTITY[quantity]
    # [lo, hi]; required for "uniform"/"uniform_euler_mrp". In the quantity's
    # unit: kg, rad (Euler angles), [-] (coefficients and the density scale),
    # deg/s added to the nominal rate ("angular_rate_bn_b"), % of the
    # commanded delta-V ("burn_magnitude_error") or of each thruster's
    # MaxThrust ("thruster_force_error"), N*m ("wheel_coulomb_friction",
    # "wheel_torque_bias"), kg ("propellant_mass_kg"), m added to each axis
    # of the centre of mass ("center_of_mass_b_m"); for "inertia_kg_m2" an
    # optional clip [kg*m^2] on each diagonal offset.
    bounds: list | None = None  # [lo, hi] in the quantity's unit (User Manual chapter 11)
    mean: float | None = None  # required for "normal" on dry_mass_kg, drag_coeff, srp_coeff, density_scale, burn_magnitude_error, thruster_force_error, wheel_coulomb_friction, wheel_torque_bias, propellant_mass_kg
    # required for "normal": kg, [-], kg*m^2 (each diagonal element of the
    # inertia), deg/s (each axis of the initial rate), % (a burn's magnitude,
    # a thruster's force), deg (a burn's or a thruster's direction, about
    # each axis across it), N*m (a wheel's friction or torque bias), m (each
    # axis of the centre of mass)
    std_deviation: float | None = None  # 1-sigma in the quantity's unit (User Manual chapter 11)
    # "orbit_elements": {key in ORBIT_ELEMENT_SPREAD_KEYS: spread}, in km,
    # [-] or deg; elements left out are not dispersed
    element_spread: dict | None = None  # "orbit_elements": {element key: spread}
    angle_std_deg: float | None = None  # [deg] "inertia_kg_m2": 1-sigma rotation that mixes in off-diagonal terms
    # "attribute": the module attribute, "<module tag>.<attribute>" as Run › Pipeline names it (schema 33,
    # decision MCA-1); its bounds, mean and std_deviation are in Basilisk's unit of it. Written only when set.
    target: str = ""

    def validate(self) -> None:
        _require(self.quantity in DISPERSION_QUANTITIES,
                  f"dispersion.quantity {self.quantity!r} must be one of {DISPERSION_QUANTITIES}")
        _require(self.quantity in ATTRIBUTE_DISPERSION_QUANTITIES or not self.target,
                 f"dispersion on {self.spacecraft}.{self.quantity}: target is for an 'attribute' dispersion only, "
                 f"got {self.target!r}")
        if self.quantity in ATTRIBUTE_DISPERSION_QUANTITIES:
            where = f"dispersion of {self.target or 'an attribute'}"
            _require(is_attribute_path(self.target),
                     f"{where}: target is <module tag>.<attribute>, as Run › Pipeline names it, got {self.target!r}")
            _require("[" not in self.target,
                     f"{where}: give an attribute that holds one number, not an element of a list: Basilisk sets "
                     "the element in a copy of the list")
            _require(self.spacecraft == "",
                     f"{where}: leave spacecraft empty, got {self.spacecraft!r}: the target names the module")
        elif self.quantity in ATMOSPHERE_DISPERSION_QUANTITIES:
            where = f"dispersion of the atmosphere's {self.quantity}"
            _require(self.spacecraft == "",
                     f"{where}: leave spacecraft empty, got {self.spacecraft!r}: the scale applies to the atmosphere "
                     "that every spacecraft with drag flies through")
        else:
            where = f"dispersion on {self.spacecraft}.{self.quantity}"
            _require(bool(self.spacecraft), "dispersion.spacecraft must not be empty")
        allowed_kinds = DISPERSION_KINDS_BY_QUANTITY.get(self.quantity, ())
        _require(self.kind in allowed_kinds,
                  f"dispersion.kind {self.kind!r} for quantity {self.quantity!r} must be one of {allowed_kinds}")
        if self.quantity == "orbit_elements":
            spread = self.element_spread
            _require(isinstance(spread, dict) and spread,
                      f"{where}: needs element_spread, e.g. {{'semi_major_axis_km': 0.5}}")
            for key, value in spread.items():
                _require(key in ORBIT_ELEMENT_SPREAD_KEYS,
                          f"{where}: element_spread key {key!r} must be one of {ORBIT_ELEMENT_SPREAD_KEYS}")
                _require(_is_finite_number(value) and value >= 0,
                          f"{where}: element_spread[{key!r}] must be a finite number >= 0")
            return
        if self.kind in ("uniform", "uniform_euler_mrp"):
            _require(isinstance(self.bounds, (list, tuple)) and len(self.bounds) == 2,
                      f"{where}: kind {self.kind!r} needs bounds as a 2-element [lo, hi] list")
        if self.bounds is not None:
            # Reversed or non-numeric bounds reached Basilisk's sampler
            # unchecked (audit L29).
            _require(isinstance(self.bounds, (list, tuple)) and len(self.bounds) == 2
                      and all(_is_finite_number(value) for value in self.bounds),
                      f"{where}: bounds must be two finite numbers [lo, hi], got {self.bounds!r}")
            _require(self.bounds[0] <= self.bounds[1],
                      f"{where}: bounds [lo, hi] must have lo <= hi, got {self.bounds!r}")
        if self.kind == "normal":
            if self.quantity in SPREAD_ONLY_DISPERSION_QUANTITIES:
                _require(self.std_deviation is not None and _is_finite_number(self.std_deviation)
                          and self.std_deviation >= 0, f"{where}: kind 'normal' needs std_deviation >= 0")
            else:
                _require(self.mean is not None and self.std_deviation is not None,
                          f"{where}: kind 'normal' needs mean and std_deviation")
                _require(_is_finite_number(self.mean), f"{where}: mean must be a finite number")
                _require(_is_finite_number(self.std_deviation) and self.std_deviation >= 0,
                          f"{where}: std_deviation must be a finite number >= 0")
        if self.quantity == "density_scale":
            # A scale on the density cannot be negative (decision MC-37).
            _require(self.bounds is None or self.bounds[0] >= 0,
                     f"{where}: bounds must not be below 0 (the scale multiplies the density), got {self.bounds!r}")
            _require(self.mean is None or self.mean > 0,
                     f"{where}: mean must be above 0 (the scale multiplies the density), got {self.mean!r}")
        if self.quantity == "wheel_coulomb_friction":
            # A friction torque magnitude cannot be negative (decision MC-46).
            _require(self.bounds is None or self.bounds[0] >= 0,
                     f"{where}: bounds must not be below 0 N*m (a friction magnitude), got {self.bounds!r}")
            _require(self.mean is None or self.mean >= 0,
                     f"{where}: mean must not be below 0 N*m (a friction magnitude), got {self.mean!r}")
        if self.quantity in PERCENT_ERROR_QUANTITIES:
            # Below -100 % the burn would turn round, the thruster pull (decisions MC-42, MC-45).
            _require(self.bounds is None or self.bounds[0] >= MIN_BURN_MAGNITUDE_ERROR_PCT,
                     f"{where}: bounds must not be below {MIN_BURN_MAGNITUDE_ERROR_PCT:g} % (none), "
                     f"got {self.bounds!r}")
            _require(self.mean is None or self.mean > MIN_BURN_MAGNITUDE_ERROR_PCT,
                     f"{where}: mean must be above {MIN_BURN_MAGNITUDE_ERROR_PCT:g} % (none), got {self.mean!r}")
        if self.quantity == "inertia_kg_m2":
            _require(self.bounds is None or len(self.bounds) == 2,
                      f"{where}: bounds, if given, must be a 2-element [lo, hi] list")
            _require(self.angle_std_deg is None or (_is_finite_number(self.angle_std_deg)
                                                    and self.angle_std_deg >= 0),
                      f"{where}: angle_std_deg must be a finite number >= 0")


def _burns_of(commands, spacecraft: str) -> int:
    """The enabled burn commands (:data:`BURN_COMMAND_KINDS`) of ``spacecraft``
    in ``commands`` and the children of the enabled ones."""
    count = 0
    for command in commands:
        if not command.enabled:
            continue
        if command.kind in BURN_COMMAND_KINDS and command.params.get("spacecraft") == spacecraft:
            count += 1
        count += _burns_of(command.children, spacecraft)
    return count


def burn_error_refusal(scenario, dispersion) -> str:
    """Why ``scenario`` cannot disperse the burns of ``dispersion.spacecraft``
    with ``dispersion`` (decision MC-42), or "" when it can: the Mission
    Sequence must have an enabled burn of that spacecraft (a ``maneuver`` or a
    ``lambert_transfer``), and the batch one dispersion of each burn quantity
    per spacecraft at most (two would draw one error twice)."""
    count = sum(d.quantity == dispersion.quantity and d.spacecraft == dispersion.spacecraft
                for d in scenario.monte_carlo.dispersions)
    if count > 1:
        return f"the scenario has {count} {dispersion.quantity} dispersions for {dispersion.spacecraft!r}; give one"
    if not _burns_of(scenario.mission_sequence, dispersion.spacecraft):
        return (f"the Mission Sequence has no enabled maneuver or lambert_transfer of {dispersion.spacecraft!r}, so "
                "the error would change nothing; add a burn, or remove the dispersion")
    return ""


def thrusters_built(sc) -> bool:
    """Whether a run builds the thrusters of the spacecraft ``sc``
    (``engine.service``): it has ``thruster`` actuators and a flight
    software mode, and either no reaction wheels (the thrusters control the
    attitude) or ``momentum_dumping`` (they unload the wheels)."""
    kinds = [actuator.kind for actuator in sc.actuators]
    return ("thruster" in kinds and sc.fsw_mode is not None
            and ("reaction_wheel" not in kinds or sc.momentum_dumping is not None))


def thruster_error_refusal(scenario, dispersion) -> str:
    """Why ``scenario`` cannot disperse the thrusters of
    ``dispersion.spacecraft`` with ``dispersion`` (decision MC-45), or ""
    when it can: the run must build its thrusters (:func:`thrusters_built`),
    a force error needs thrusters without blow-down coefficients (their
    thrust is absolute, so a scale on ``MaxThrust`` would be undone), and the
    batch has one dispersion of each thruster quantity per spacecraft."""
    sc = next((item for item in scenario.spacecraft if item.name == dispersion.spacecraft), None)
    if sc is None:
        return f"{dispersion.spacecraft!r} is not one of this scenario's spacecraft"
    count = sum(d.quantity == dispersion.quantity and d.spacecraft == dispersion.spacecraft
                for d in scenario.monte_carlo.dispersions)
    if count > 1:
        return f"the scenario has {count} {dispersion.quantity} dispersions for {sc.name!r}; give one"
    if not thrusters_built(sc):
        return (f"{sc.name!r} has no thrusters that the run builds (thruster actuators with an fsw_mode, and "
                "momentum_dumping when it has reaction wheels), so the error would change nothing")
    if dispersion.quantity == "thruster_force_error":
        blowdown = [a.name for a in sc.actuators if a.kind == "thruster" and a.params.get("thrBlowDownCoeff")]
        if blowdown:
            return (f"thrusters {blowdown} have thrBlowDownCoeff: their thrust follows the tank pressure, not "
                    "MaxThrust, so the force error would be undone")
    return ""


def wheel_error_refusal(scenario, dispersion) -> str:
    """Why ``scenario`` cannot disperse the reaction wheels of
    ``dispersion.spacecraft`` with ``dispersion`` (decision MC-46), or ""
    when it can: the run must build its wheels (``reaction_wheel``
    actuators and an ``fsw_mode``), and the batch has one dispersion of each
    wheel quantity per spacecraft."""
    sc = next((item for item in scenario.spacecraft if item.name == dispersion.spacecraft), None)
    if sc is None:
        return f"{dispersion.spacecraft!r} is not one of this scenario's spacecraft"
    count = sum(d.quantity == dispersion.quantity and d.spacecraft == dispersion.spacecraft
                for d in scenario.monte_carlo.dispersions)
    if count > 1:
        return f"the scenario has {count} {dispersion.quantity} dispersions for {sc.name!r}; give one"
    if sc.fsw_mode is None or not any(actuator.kind == "reaction_wheel" for actuator in sc.actuators):
        return (f"{sc.name!r} has no reaction wheels that the run builds (reaction_wheel actuators with an "
                "fsw_mode), so the error would change nothing")
    return ""


def propellant_refusal(scenario, dispersion) -> str:
    """Why ``scenario`` cannot disperse the propellant of
    ``dispersion.spacecraft`` (decision MC-47), or "" when it can: the
    spacecraft needs a ``fuel_tank`` that the run builds (its thrusters fly,
    :func:`thrusters_built`), the draw must stay from 0 to the tank's
    capacity, and the batch has one propellant dispersion per spacecraft."""
    sc = next((item for item in scenario.spacecraft if item.name == dispersion.spacecraft), None)
    if sc is None:
        return f"{dispersion.spacecraft!r} is not one of this scenario's spacecraft"
    count = sum(d.quantity == dispersion.quantity and d.spacecraft == dispersion.spacecraft
                for d in scenario.monte_carlo.dispersions)
    if count > 1:
        return f"the scenario has {count} {dispersion.quantity} dispersions for {sc.name!r}; give one"
    if sc.fuel_tank is None or not thrusters_built(sc):
        return (f"{sc.name!r} has no fuel tank that the run builds (a fuel_tank with thrusters that fly), so the "
                "draw would change nothing; the station-keeping and constant-thrust propellant is not dispersed")
    capacity = sc.fuel_tank.max_propellant_mass_kg  # [kg]
    if dispersion.bounds is not None and not (0.0 <= dispersion.bounds[0] and dispersion.bounds[1] <= capacity):
        return f"bounds {dispersion.bounds!r} must be from 0 to the tank's capacity, {capacity:g} kg"
    if dispersion.mean is not None and not 0.0 <= dispersion.mean <= capacity:
        return f"mean {dispersion.mean!r} must be from 0 to the tank's capacity, {capacity:g} kg"
    return ""


def density_scale_refusal(scenario) -> str:
    """Why ``scenario`` cannot disperse the atmospheric density (decision
    MC-37), or "" when it can: the scale multiplies the density that drag
    reads, so the run needs a spacecraft with drag, the Earth as the central
    body (the only body with an atmosphere model here), an atmosphere model
    of :data:`DENSITY_SCALE_ATMOSPHERE_MODELS`, and one density dispersion at
    most (two would write the same scale)."""
    count = sum(d.quantity == "density_scale" for d in scenario.monte_carlo.dispersions)
    if count > 1:
        return f"the scenario has {count} density_scale dispersions; one scale applies to the whole atmosphere"
    if not any(sc.enable_drag for sc in scenario.spacecraft):
        return ("no spacecraft has enable_drag, so no drag reads the density and the scale would change nothing; "
                "switch drag on for a spacecraft, or remove the dispersion")
    if scenario.gravity.central_body != "earth":
        return (f"the central body is {scenario.gravity.central_body!r}; drag and its atmosphere models are "
                "wired up for 'earth' only")
    model = scenario.space_weather.atmosphere_model
    if model not in DENSITY_SCALE_ATMOSPHERE_MODELS:
        return (f"space_weather.atmosphere_model {model!r} does not take a density scale; it applies to "
                f"{', '.join(repr(m) for m in DENSITY_SCALE_ATMOSPHERE_MODELS)}")
    return ""


# A shared scenario must not start a billion runs or a million processes
# (audit R4): validate refuses more. The run itself uses at most one
# process per CPU (usable_thread_count).
MAX_MONTE_CARLO_RUNS = 100_000
MAX_MONTE_CARLO_THREADS = 256
# The largest batch seed: the editor's whole-number field, as sim_settings.seed (decision MC-20).
MAX_MONTE_CARLO_SEED = 2 ** 31 - 1


# How many CPU cores the batches leave free: the app sets it from the user's preference (gui.preferences,
# decision PREF-5), and the processes it starts inherit it.
CORES_FREE_ENV = "SPACEMISSIONSTUDIO_CORES_FREE"


def usable_cpu_count() -> int:
    """The CPUs a batch can use: all but those that the user keeps free, at least one."""
    free = os.environ.get(CORES_FREE_ENV, "")
    return max(1, (os.cpu_count() or 1) - (int(free) if free.isdecimal() else 0))


def usable_thread_count(requested: int) -> int:
    """Processes a Monte Carlo batch runs in: ``requested``, but at most
    one per CPU (audit R4: more only compete for the same cores) that the
    user does not keep free. The number never changes a result."""
    return max(1, min(requested, usable_cpu_count()))


@dataclass
class MonteCarloRequirementConfig:
    """A requirement on one outcome of every Monte Carlo run (decision
    MC-4): the batch counts the runs that do not meet it and bounds the
    probability of not meeting it (``engine.monte_carlo_requirements``)."""

    name: str  # the requirement's label, unique in the list, e.g. "R-ALT-01"
    spacecraft: str  # must match a SpacecraftConfig.name in this scenario
    outcome: str  # one of MONTE_CARLO_OUTCOMES, or the name of one of monte_carlo.outcomes of this spacecraft
    at_least: float | None = None  # a run meets it with the outcome at or above this, in the outcome's unit
    at_most: float | None = None  # a run meets it with the outcome at or below this, in the outcome's unit
    confidence: float | None = None  # [-] the bound's confidence, in (0, 1); required, no default (decision MC-5)
    max_probability: float | None = None  # [-] optional: the allowed probability of not meeting it, in [0, 1)

    def validate(self, custom: frozenset = frozenset()) -> None:
        """``custom``: the (spacecraft, name) of each of ``monte_carlo.outcomes``
        (decision MC-48), which a requirement may limit as well."""
        where = f"monte_carlo.requirements {self.name!r}"
        _require(isinstance(self.name, str) and bool(self.name.strip()),
                 "monte_carlo.requirements: name must not be empty")
        _require(isinstance(self.spacecraft, str) and bool(self.spacecraft), f"{where}: spacecraft must not be empty")
        own = sorted(name for spacecraft, name in custom if spacecraft == self.spacecraft)
        _require(self.outcome in MONTE_CARLO_OUTCOMES or (self.spacecraft, self.outcome) in custom,
                 f"{where}: outcome {self.outcome!r} must be one of {MONTE_CARLO_OUTCOMES}"
                 + (f" or one of this spacecraft's monte_carlo.outcomes {own}" if own else ""))
        limits = [key for key in ("at_least", "at_most") if getattr(self, key) is not None]
        _require(len(limits) == 1, f"{where}: give exactly one of at_least and at_most, got "
                                   f"{' and '.join(limits) if limits else 'neither'}")
        _require(_is_finite_number(getattr(self, limits[0])),
                 f"{where}: {limits[0]} must be a finite number, got {getattr(self, limits[0])!r}")
        _require(self.confidence is not None, f"{where}: confidence is required: the confidence of the bound, "
                                              "a number between 0 and 1 that you choose")
        _require(_is_finite_number(self.confidence) and 0.0 < self.confidence < 1.0,
                 f"{where}: confidence must be a number between 0 and 1 (both excluded), got {self.confidence!r}")
        _require(self.max_probability is None
                 or (_is_finite_number(self.max_probability) and 0.0 <= self.max_probability < 1.0),
                 f"{where}: max_probability must be a number from 0 up to (not including) 1, "
                 f"got {self.max_probability!r}")


# How a custom outcome reduces a recorded series to one number per run (decision MC-48).
MONTE_CARLO_REDUCTIONS = ("minimum", "maximum", "maximum_magnitude", "final", "mean")
# How a batch gives its one-number uniform and normal dispersions their values (schema 9, decision MC-52):
# Basilisk's random draws, or a Latin hypercube design of the batch's runs (engine.monte_carlo.latin_hypercube).
MONTE_CARLO_SAMPLING = ("random", "latin_hypercube")
_OUTCOME_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


@dataclass
class MonteCarloOutcomeConfig:
    """A custom outcome of every Monte Carlo run (schema 9, decision MC-48):
    one recorded series of a spacecraft reduced to one number, kept beside
    the built-in outcomes and usable in requirements under ``name``.

    ``series`` is the series' name after ``"<spacecraft>."`` (for example
    ``rw_speeds``, ``attitude_sigma_BN``, ``body_rate_omega_BN_B``); a run
    that does not record it has no value. ``maximum_magnitude`` takes the
    largest length of the row vector (all columns); the other reductions
    take one ``column`` (needed when the series has several)."""

    name: str  # unique in the list; letters, digits and "_", starting with a letter; not a built-in outcome
    spacecraft: str  # must match a SpacecraftConfig.name in this scenario
    series: str  # a recorded series of the spacecraft, e.g. "rw_speeds"
    reduction: str  # one of MONTE_CARLO_REDUCTIONS
    column: str | None = None  # one column of the series; not with "maximum_magnitude"

    def validate(self) -> None:
        where = f"monte_carlo.outcomes {self.name!r}"
        _require(isinstance(self.name, str) and bool(_OUTCOME_NAME.fullmatch(self.name or "")),
                 f"{where}: name must start with a letter and hold only letters, digits and '_'")
        _require(self.name not in MONTE_CARLO_OUTCOMES,
                 f"{where}: name is a built-in outcome; choose another name")
        _require(isinstance(self.spacecraft, str) and bool(self.spacecraft), f"{where}: spacecraft must not be empty")
        _require(isinstance(self.series, str) and bool(self.series.strip()), f"{where}: series must not be empty")
        _require(self.reduction in MONTE_CARLO_REDUCTIONS,
                 f"{where}: reduction {self.reduction!r} must be one of {MONTE_CARLO_REDUCTIONS}")
        _require(self.column is None or (isinstance(self.column, str) and bool(self.column)),
                 f"{where}: column must be a column name or empty")
        _require(not (self.reduction == "maximum_magnitude" and self.column is not None),
                 f"{where}: maximum_magnitude takes every column (the length of the vector); leave column empty")


@dataclass
class MonteCarloConfig:
    """Batch execution settings -- see ``engine/monte_carlo.py``.
    ``thread_count`` > 1 runs the batch in parallel processes
    (``Basilisk.utilities.MonteCarlo.Controller``'s ``multiprocessing.Pool``),
    exercised by the test suite against Basilisk 2.13.0; the default stays
    ``1``. Every run flies the scenario's Mission Sequence when it has one.
    """

    enabled: bool = False
    num_runs: int = 10
    thread_count: int = 1
    verbose: bool = False
    dispersions: list = field(default_factory=list)  # list[DispersionConfig]
    # Requirements on the runs' outcomes, judged after the batch (decision MC-4).
    requirements: list = field(default_factory=list)  # list[MonteCarloRequirementConfig]
    # Optional, 0 to 2147483647: the batch seed (schema 7, decision MC-20).
    # Empty: each run draws what Basilisk's own seeding gives it, as before;
    # a number: each run's draws come from it and the run's index, so
    # another seed gives other draws (engine.monte_carlo._reseed).
    seed: int | None = None
    # Custom outcomes: recorded series reduced to one number per run (schema 9, decision MC-48).
    outcomes: list = field(default_factory=list)  # list[MonteCarloOutcomeConfig]
    # One of MONTE_CARLO_SAMPLING (schema 9, decision MC-52): "random" (Basilisk's draws, as before) or
    # "latin_hypercube" (one run in each stratum of each one-number uniform or normal dispersion).
    sampling: str = "random"

    def validate(self) -> None:
        self.validate_settings()
        for outcome in self.outcomes:
            outcome.validate()
        outcome_names = [outcome.name for outcome in self.outcomes]
        repeated = sorted({name for name in outcome_names if outcome_names.count(name) > 1})
        _require(not repeated, f"monte_carlo.outcomes: each name must be unique, {repeated} repeat")
        custom = frozenset((outcome.spacecraft, outcome.name) for outcome in self.outcomes)
        names = [requirement.name for requirement in self.requirements]
        for requirement in self.requirements:
            requirement.validate(custom)
        repeated = sorted({name for name in names if names.count(name) > 1})
        _require(not repeated, f"monte_carlo.requirements: each name must be unique, {repeated} repeat")

    def validate_settings(self) -> None:
        """The batch's own settings and its dispersions: what the editor
        checks as they are typed (a requirement can be incomplete there
        until the scenario is checked)."""
        # A float or text count reached the batch unchecked (audit L29).
        for key in ("num_runs", "thread_count"):
            value = getattr(self, key)
            _require(isinstance(value, int) and not isinstance(value, bool),
                      f"monte_carlo.{key} must be a whole number, got {value!r}")
        _require(1 <= self.num_runs <= MAX_MONTE_CARLO_RUNS,
                 f"monte_carlo.num_runs must be between 1 and {MAX_MONTE_CARLO_RUNS}, got {self.num_runs}",
                 "schema.monte_carlo_runs" if self.num_runs > MAX_MONTE_CARLO_RUNS else None,
                 actual=f"{self.num_runs}", limit=f"{MAX_MONTE_CARLO_RUNS}")
        _require(1 <= self.thread_count <= MAX_MONTE_CARLO_THREADS,
                 f"monte_carlo.thread_count must be between 1 and {MAX_MONTE_CARLO_THREADS}, "
                 f"got {self.thread_count}", "schema.monte_carlo_threads" if self.thread_count > MAX_MONTE_CARLO_THREADS
                 else None, actual=f"{self.thread_count}", limit=f"{MAX_MONTE_CARLO_THREADS}")
        _require(self.seed is None or (isinstance(self.seed, int) and not isinstance(self.seed, bool)
                                       and 0 <= self.seed <= MAX_MONTE_CARLO_SEED),
                 f"monte_carlo.seed must be empty or a whole number from 0 to {MAX_MONTE_CARLO_SEED}, "
                 f"got {self.seed!r}")
        _require(self.sampling in MONTE_CARLO_SAMPLING,
                 f"monte_carlo.sampling must be one of {MONTE_CARLO_SAMPLING}, got {self.sampling!r}")
        for dispersion in self.dispersions:
            dispersion.validate()


# Matches the svIntegrator* classes this Basilisk checkout actually ships
# (src/simulation/dynamics/Integrators/) -- verified by directly listing
# that directory, not assumed. There is deliberately no "rk4" option: this
# checkout has no svIntegratorRK4 (only Euler/RK2 fixed-step and the
# RKF45/RKF78 adaptive pair), and fabricating one here would violate the
# "map every feature to a module Basilisk actually provides" requirement
# this whole project is built around. "dp87" (schema 16) is the
# Prince-Dormand 8(7) table on Basilisk's own generic embedded Runge-Kutta
# class, svIntegratorAdaptiveRungeKutta (engine.integrators, decision
# LRI-1), for orbit-only runs only (LRI-4).
SUPPORTED_INTEGRATORS = ("euler", "rk2", "rkf45", "rkf78", "dp87")
ORBIT_ONLY_INTEGRATORS = ("dp87",)
# The integrator that flies a run with thrusters when sim_settings.integrator
# is the key (Scenario.run_integrator, decision TPI-1). rkf78 estimates its
# error from derivatives at the start and the end of the step only. A pulse
# that starts with the step and ends inside it cancels there: rkf78 sees no
# error and counts the pulse as 41/840 of the step, whatever its length.
PULSE_INTEGRATORS = {"rkf78": "rkf45"}
# The dynamics.* parameters (config.parameters) holding each adaptive
# integrator's (relative, absolute) error tolerance: dp87 has its own pair,
# so tuning it for long runs leaves rkf45 and rkf78 runs as they were.
INTEGRATOR_TOLERANCE_PARAMETERS = {
    "rkf45": ("rkf45_relative_tolerance", "rkf45_absolute_tolerance"),
    "rkf78": ("integrator_relative_tolerance", "integrator_absolute_tolerance"),
    "dp87": ("prince_dormand_relative_tolerance", "prince_dormand_absolute_tolerance"),
}


@dataclass
class SimSettings:
    duration_days: float = 1.0
    dynamics_task_rate_s: float = 10.0
    integrator: str = "rkf78"  # see SUPPORTED_INTEGRATORS; "dp87" since schema 16
    # [s] How often results are recorded; 0 = every dynamics step. Long
    # runs need this: a 5-year run at a 30 s step is ~5 million samples per
    # series. Controller burn flags record "fired since the last sample", so
    # short burns still show; positions, angles and access flags are
    # snapshots, so anything shorter than this (e.g. a ground-station
    # pass) can fall between two samples.
    record_interval_s: float = 0.0
    # The run's random seed. Every model with a random generator (sensor
    # noise, navigation error, faults) gets its own seed derived from this
    # one and its name (engine.seeds.assign_rng_seeds), so two sensors
    # never draw the same noise, and the same scenario gives the same run.
    # Change it for another realisation of the noise.
    seed: int = 0
    # [s] How often the environment is refreshed: the eclipse, the
    # atmosphere, the space weather, the wind, the magnetic field and the
    # albedo; a whole number of dynamics steps. Empty (the default) = every
    # dynamics step, in the dynamics task; longer, they run in a task of
    # their own and hold their values in between (decision TRATE-2).
    # Written only when set (schema 27).
    environment_task_rate_s: float | None = None
    # [s] How often the attitude flight software runs: guidance, the
    # attitude controller, the wheel and thruster commands, momentum
    # management and the Sun estimator; a whole number of dynamics steps.
    # Empty (the default) = every dynamics step; longer, its commands are
    # held between its runs (decision TRATE-3). Written only when set.
    fsw_task_rate_s: float | None = None
    # The planetary ephemeris the run reads the Sun, Moon and planets from
    # (EPHEMERIDES): "DE430" (the default, Basilisk's) or "DE440" (JPL's of
    # 2020, a download). Written only when not DE430 (schema 30, decision
    # EPH-1).
    ephemeris: str = "DE430"

    # NOTE: gravity-field degree/order lives on GravityConfig.central_body_degree,
    # not here -- an earlier draft of this schema had a second,
    # SimSettings.earth_grav_degree field that duplicated it, which meant
    # the two could disagree (one saying "point-mass", the other holding a
    # stale nonzero degree) with no validation catching it. Fixed before
    # anything (the GUI, saved scenario files) came to depend on the
    # redundant field -- there is deliberately only one place to set this now.

    # _MAX_SINGLE_RUN_DAYS: a real Basilisk platform limit, not a
    # stylistic choice. Basilisk's own nanoToSec() (C++,
    # src/architecture/utilities/macroDefinitions.h) converts simulated
    # nanoseconds to a double, which can only exactly represent integers up
    # to 2**53 (DBL_MANT_DIG) -- 9007199254740992 ns, ~104.25 days. Past
    # that it prints a stderr error on EVERY call and returns NaN, which
    # poisons every downstream time-dependent calculation for the rest of
    # the run -- confirmed directly: a 180-day test run hit this and became
    # severely degraded. 100.0 days keeps a safety margin under the cliff.
    # A longer duration (up to _MAX_DURATION_DAYS) runs as a chain of
    # shorter simulations -- see engine/long_run.py -- which mission
    # sequences and phasing keeping cannot do (Scenario.validate()).
    _MAX_SINGLE_RUN_DAYS = 100.0  # [day]
    _MAX_DURATION_DAYS = 3660.0  # [day] about 10 years

    def effective_record_interval_s(self) -> float:
        """[s] How often results are actually recorded: Basilisk records on
        dynamics steps only, so ``record_interval_s`` is rounded up to the
        next whole number of steps (45 s at a 30 s step records every 60 s;
        audit SIM-10); 0 records every step. In nanoseconds, as Basilisk
        counts time."""
        if self.record_interval_s <= 0.0:
            return float(self.dynamics_task_rate_s)
        step_ns = max(1, round(self.dynamics_task_rate_s * 1e9))
        interval_ns = round(self.record_interval_s * 1e9)
        return -(-interval_ns // step_ns) * step_ns / 1e9

    def environment_rate_s(self) -> float:
        """[s] How often the environment runs: ``environment_task_rate_s``,
        or the dynamics step when it is empty."""
        return float(self.environment_task_rate_s or self.dynamics_task_rate_s)

    def fsw_rate_s(self) -> float:
        """[s] How often the attitude flight software runs:
        ``fsw_task_rate_s``, or the dynamics step when it is empty."""
        return float(self.fsw_task_rate_s or self.dynamics_task_rate_s)

    def separate_task(self, rate_s: float | None) -> bool:
        """True when ``rate_s`` (one of the two task rates) asks for a task
        of its own: set and longer than the dynamics step. Empty or equal
        keeps the models in the dynamics task, as before the rates existed
        (decision TRATE-1)."""
        return rate_s is not None and round(rate_s * 1e9) > round(self.dynamics_task_rate_s * 1e9)

    def validate(self) -> None:
        _require(self.duration_days > 0, "sim_settings.duration_days must be > 0")
        _require(self.duration_days <= self._MAX_DURATION_DAYS,
                  f"sim_settings.duration_days must be <= {self._MAX_DURATION_DAYS:g} days (about 10 years)",
                  "schema.duration_max", actual=f"{self.duration_days:g} days",
                  limit=f"{self._MAX_DURATION_DAYS:g} days")
        # 1 ms, the editor's least: 1e-9 s validated and asked for 86 400 billion steps a day (audit R9).
        _require(self.dynamics_task_rate_s >= MIN_DYNAMICS_TASK_RATE_S,
                  f"sim_settings.dynamics_task_rate_s must be at least {MIN_DYNAMICS_TASK_RATE_S:g} s",
                  "schema.step_min", actual=f"{self.dynamics_task_rate_s:g} s",
                  limit=f"{MIN_DYNAMICS_TASK_RATE_S:g} s")
        _require(0.0 <= self.record_interval_s <= 86400.0,
                  "sim_settings.record_interval_s must be in [0, 86400] s (0 = every dynamics step)")
        step_ns = max(1, round(self.dynamics_task_rate_s * 1e9))
        for name in ("environment_task_rate_s", "fsw_task_rate_s"):
            rate = getattr(self, name)
            if rate is None:
                continue
            _require(isinstance(rate, (int, float)) and not isinstance(rate, bool) and math.isfinite(rate),
                     f"sim_settings.{name} must be a number of seconds or empty")
            _require(self.dynamics_task_rate_s <= rate <= 86400.0,
                     f"sim_settings.{name} must be from the dynamics step ({self.dynamics_task_rate_s:g} s) "
                     "to 86400 s, or empty for every dynamics step",
                     "schema.task_rate_range", actual=f"{rate:g} s", limit=f"{self.dynamics_task_rate_s:g} s")
            _require(round(rate * 1e9) % step_ns == 0,
                     f"sim_settings.{name} must be a whole number of dynamics steps "
                     f"({self.dynamics_task_rate_s:g} s): {rate:g} s is not",
                     "schema.task_rate_multiple", actual=f"{rate:g} s", limit=f"{self.dynamics_task_rate_s:g} s")
        _require(self.integrator in SUPPORTED_INTEGRATORS,
                  f"sim_settings.integrator {self.integrator!r} must be one of {SUPPORTED_INTEGRATORS}")
        _require(isinstance(self.seed, int) and not isinstance(self.seed, bool) and 0 <= self.seed < 2 ** 31,
                  "sim_settings.seed must be a whole number from 0 to 2147483647")
        _require(self.ephemeris in EPHEMERIDES,
                 f"sim_settings.ephemeris {self.ephemeris!r} must be one of {', '.join(map(repr, EPHEMERIDES))}",
                 "schema.ephemeris", actual=f"{self.ephemeris!r}", limit=", ".join(EPHEMERIDES))


@dataclass
class FswExportRecord:
    """Where a spacecraft's flight software was last exported
    (``spacemissionstudio.fsw_export``): the folder, and the configuration
    hash it was exported with, so the GUI can say when the scenario's
    flight-software settings have changed since (a stale export).
    ``parts`` holds one short hash per setting group, to name what changed.
    The export folder's own ``manifest.json`` holds the full provenance."""

    spacecraft: str
    path: str  # the export folder, absolute or relative to the scenario file
    config_digest: str  # 64 hex digits (fsw_export.digest.fsw_config_digest)
    exported_utc: str = ""
    basilisk_revision: str = ""
    parts: dict = field(default_factory=dict)  # setting group -> 16 hex digits

    def validate(self) -> None:
        _require(bool(self.spacecraft), "fsw_exports[].spacecraft must not be empty")
        _require(bool(self.path), f"fsw_exports[{self.spacecraft}].path must not be empty")
        _require(isinstance(self.config_digest, str) and re.fullmatch(r"[0-9a-f]{64}", self.config_digest) is not None,
                 f"fsw_exports[{self.spacecraft}].config_digest must be 64 lower-case hex digits")
        _require(isinstance(self.parts, dict), f"fsw_exports[{self.spacecraft}].parts must be a mapping")


SUPPORTED_SIMULATION_MODES = ("full_attitude", "orbit_only")


@dataclass
class Scenario:
    name: str
    epoch_utc: str  # ISO 8601, e.g. "2030-01-01T00:00:00" -- single source of
    # truth for time; TAI/TT/ET are DERIVED (see engine/time_system.py), never
    # separately stored, so they cannot drift out of sync with epoch_utc.
    # Chosen up front (the GUI's scenario editor puts it at the top of the
    # form, "before starting with anything else" per the feature request
    # this responds to): "full_attitude" (the default, and everything this
    # schema always supported) simulates attitude/sensors/actuators/FSW/
    # power normally. "orbit_only" is a beginner-friendly, deliberately
    # STRICTER mode for pure orbit-propagation questions (delta-V budgets,
    # orbit lifetime, station-keeping cadence, ...) where attitude doesn't
    # matter and modeling it is only friction: no spacecraft may set
    # fsw_mode/sensors/actuators/power in this mode (Scenario.validate()
    # rejects it with a specific error naming the offending spacecraft and
    # field, same "don't let something look configured that isn't" honesty
    # as everywhere else in this schema) -- the spacecraft is simulated as
    # a cannonball with SpacecraftConfig.drag_area_m2/srp_area_m2 as its
    # average cross-section. station_keeping/phasing_keeping/
    # constant_thrust remain available in EITHER mode: none of them need
    # attitude knowledge (their thrust directions are prograde or
    # orbit-frame-relative, not a commanded body axis).
    simulation_mode: str = "full_attitude"
    gravity: GravityConfig = field(default_factory=GravityConfig)
    spacecraft: list = field(default_factory=list)  # list[SpacecraftConfig], >= 1 required
    ground_stations: list = field(default_factory=list)  # list[GroundStationConfig]
    space_weather: SpaceWeatherConfig = field(default_factory=SpaceWeatherConfig)
    sim_settings: SimSettings = field(default_factory=SimSettings)
    monte_carlo: MonteCarloConfig = field(default_factory=MonteCarloConfig)
    # Ordered "Mission Sequence" commands (Propagate/Maneuver/Assignment/
    # Report/If/While/ScriptBlock -- see schema.command.Command), walked in
    # order by engine.mission_engine. Empty (the default) for every
    # scenario written before this field existed, and for any scenario
    # that still just wants "propagate once for sim_settings.duration_days"
    # -- engine.service.SimulationService's existing run()/run_live()
    # behavior is completely unchanged and is still what an empty
    # mission_sequence means; engine.mission_engine is an ADDITIVE,
    # separate execution path only used when this is non-empty.
    mission_sequence: list = field(default_factory=list)  # list[Command]
    fsw_exports: list = field(default_factory=list)  # list[FswExportRecord], at most one per spacecraft
    description: str = ""
    schema_version: int = CURRENT_SCHEMA_VERSION
    # Which study this file is (audit HF-06, schema 10): a random ID
    # (:func:`new_scenario_id`) the app writes on a file's first save and
    # gives anew on Save As, so a copy is a study of its own. The app lists
    # a file's earlier runs by it, not by the scenario's name. Written only
    # when set; left out of the scenario's hash and of comparisons, as it
    # says nothing about what is flown.
    scenario_id: str = ""
    # The project configuration file this scenario uses (transparency audit,
    # Phase 3b; spacemissionstudio.config.files): YAML naming parameters
    # and the values the project gives them. Absolute, or relative to the
    # scenario file's folder; None: every parameter has its default.
    config_file: str | None = None
    # That file, read (config.registry.Configuration): set where the
    # scenario is loaded (load_scenario, the GUI's editor), never saved,
    # left out of the scenario's hash and of comparisons; the run's
    # provenance records the file's SHA-256 and each value it changes.
    configuration: object = field(default=None, init=False, compare=False, repr=False, metadata={"transient": True})
    # The values SpaceMissionStudio computed or suggested, and those that
    # replace one on purpose (ValueMark; the transparency plan, Phase 5b).
    # Written only when there is one: a scenario without saves, and
    # hashes, as before.
    value_marks: list = field(default_factory=list)  # list[ValueMark]
    # The spacecraft made from a preset (PresetRecord, Phase 5b); written
    # only when there is one, as value_marks.
    presets: list = field(default_factory=list)  # list[PresetRecord]
    # The values read from a file, with the file's SHA-256 (ImportRecord,
    # Phase 8c); written only when there is one, as value_marks.
    imports: list = field(default_factory=list)  # list[ImportRecord]
    # The operations planner's inputs (schema.operations.OperationsConfig;
    # the user manual, chapter 14, "Operations planning"); None, as every
    # scenario before it, and then not written.
    operations: operations_schema.OperationsConfig | None = None
    # Radio links between two terminals, each a spacecraft or a ground
    # station (schema.links.LinkConfig; schema 12, decision XL-1):
    # crosslinks, downlinks and uplinks with range, range rate, light time,
    # Doppler, line of sight, margin and data volume, evaluated after the
    # run (engine.links). Written only when there is one.
    links: list = field(default_factory=list)  # list[LinkConfig]
    # Two spacecraft joined at their ports for a part of the run
    # (schema.docking.DockingConfig; schema 41, decision MB-13), built by
    # engine.docking. Written only when there is one.
    dockings: list = field(default_factory=list)  # list[DockingConfig]
    # Studies of two bodies that touch (schema.contact.ContactStudyConfig;
    # schema 42, decision MB-19), which engine.contact simulates beside the
    # run. Written only when there is one.
    contact_studies: list = field(default_factory=list)  # list[ContactStudyConfig]
    # The payloads and who carries them (schema 45, decision PAY-1):
    # schema.payloads.PayloadsConfig; None (the default) saves and hashes
    # as before.
    payloads: payloads_schema.PayloadsConfig | None = None
    # The parameter sweep (schema 29, decision PS-1): schema.sweep.SweepConfig;
    # None (the default) saves and hashes as before.
    sweep: sweep_schema.SweepConfig | None = None
    # Values to solve for and goals to meet (schema 31, decision TG-1):
    # schema.solve.SolveConfig; None (the default) saves and hashes as before.
    solve: solve_schema.SolveConfig | None = None
    # The firmware projects of the firmware-in-the-loop bench
    # (schema.firmware.FirmwareConfig; schema 23, decision FWS-1): device
    # firmware and the attitude flight software with their sources,
    # plants and test cases. None, as every scenario before it, and then
    # not written.
    firmware: firmware_schema.FirmwareConfig | None = None

    # Values, messages and modules of the built simulation replaced on
    # purpose, each with its reason (schema.overrides.OverrideConfig;
    # schema 32, transparency R6-01, decision OV-1). The build applies them
    # (engine.overrides). Written only when there is one.
    overrides: list = field(default_factory=list)  # list[OverrideConfig]

    def _validate_small_body(self) -> None:
        """Checks for a run around a small body (``SMALL_BODY_CENTRAL_BODIES``)."""
        body = self.gravity.central_body
        first, last = (datetime.fromisoformat(part) for part in SMALL_BODY_EPHEMERIS_SPAN[body])
        start = parse_epoch_utc(self.epoch_utc)
        if start.tzinfo is not None:
            start = start.astimezone(UTC).replace(tzinfo=None)
        end = start + timedelta(days=self.sim_settings.duration_days)
        _require(first <= start and end <= last,
                  f"gravity.central_body {body!r}: its ephemeris covers {first:%Y-%m-%d} to {last:%Y-%m-%d}; "
                  f"this run goes from {start:%Y-%m-%d} to {end:%Y-%m-%d}")
        _require(not self.ground_stations,
                  f"gravity.central_body {body!r}: ground stations are only for planets, remove them")

    def has_pulsed_thrusters(self) -> bool:
        """True when the run simulates thrusters that a controller fires in
        pulses: any ``thruster`` actuator of a full-attitude run."""
        return self.simulation_mode == "full_attitude" and any(
            actuator.kind == "thruster" for sc in self.spacecraft for actuator in sc.actuators)

    def run_integrator(self) -> str:
        """The integrator the run uses: ``sim_settings.integrator``, or for
        a run with pulsed thrusters its stand-in in
        :data:`PULSE_INTEGRATORS`, which resolves pulses shorter than a
        step (decision TPI-1)."""
        selected = self.sim_settings.integrator
        return PULSE_INTEGRATORS.get(selected, selected) if self.has_pulsed_thrusters() else selected

    def _validate_planetary_ephemeris(self) -> None:
        """A run that asks SPICE for a body other than its central one stays
        inside the planetary ephemeris (:data:`PLANETARY_EPHEMERIS_SPAN`):
        outside it SPICE ends the process (audit SIM-02). A Mission Sequence
        that runs past the Duration is stopped at the same date when it
        gets there (engine.service.SimulationService.check_stop_time)."""
        others = sorted(set(self.gravity.third_body_perturbers) - {self.gravity.central_body})
        if not others:
            return
        first, last = (datetime.fromisoformat(part) for part in PLANETARY_EPHEMERIS_SPAN)
        start = parse_epoch_utc(self.epoch_utc)
        if start.tzinfo is not None:
            start = start.astimezone(UTC).replace(tzinfo=None)
        try:
            end = start + timedelta(days=self.sim_settings.duration_days)
        except OverflowError:
            end = datetime.max
        _require(first <= start and end <= last,
                  f"scenario.epoch_utc: the planetary ephemeris ({self.sim_settings.ephemeris}) that gives {', '.join(others)} covers "
                  f"{first:%Y-%m-%d} to {last:%Y-%m-%d}; this run goes from {start:%Y-%m-%d} to {end:%Y-%m-%d} -- "
                  "check the epoch's year, or remove the third bodies",
                  "schema.ephemeris_span", actual=f"{start:%Y-%m-%d} to {end:%Y-%m-%d}",
                  limit=f"{first:%Y-%m-%d} to {last:%Y-%m-%d}")

    def validate(self) -> None:
        _require(bool(self.name), "scenario.name must not be empty")
        _require(isinstance(self.scenario_id, str) and (self.scenario_id == "" or re.fullmatch(
                     r"[A-Za-z0-9_-]{1,64}", self.scenario_id) is not None),
                 "scenario.scenario_id must be 1 to 64 letters, digits, '-' or '_' (the app writes it), or absent")
        _require(self.config_file is None or (isinstance(self.config_file, str) and self.config_file.strip() != ""),
                 "scenario.config_file must name a file, or be null for the default parameters")
        error = getattr(self.configuration, "error", "")
        _require(not error, f"scenario.config_file: {error}")
        try:
            parse_epoch_utc(self.epoch_utc)
        except ValueError as exc:
            # Python's "Invalid isoformat string: ..." only repeats the value: it is
            # left out (audit 2026-12 UX-15); a reason such as "month must be in
            # 1..12" is kept. The whole exception stays chained, for the Log.
            detail = "" if str(exc).startswith("Invalid isoformat string") else f": {exc}"
            raise ScenarioValidationError(
                f"scenario.epoch_utc {self.epoch_utc!r} is not a valid ISO 8601 datetime "
                f"(e.g. '2030-01-01T00:00:00'){detail}"
            ) from exc
        _require(self.simulation_mode in SUPPORTED_SIMULATION_MODES,
                  f"scenario.simulation_mode {self.simulation_mode!r} must be one of {SUPPORTED_SIMULATION_MODES}")
        self.gravity.validate()
        _require(len(self.spacecraft) >= 1, "scenario needs at least one spacecraft")
        _require(len(self.spacecraft) <= MAX_SPACECRAFT,
                  f"scenario has {len(self.spacecraft)} spacecraft; at most {MAX_SPACECRAFT}", "schema.spacecraft_max",
                  actual=f"{len(self.spacecraft)} spacecraft", limit=f"{MAX_SPACECRAFT}")
        _require(len(self.description) <= MAX_DESCRIPTION_CHARS,
                  f"scenario.description is {len(self.description)} characters; at most {MAX_DESCRIPTION_CHARS}",
                  "schema.description_max", actual=f"{len(self.description)} characters",
                  limit=f"{MAX_DESCRIPTION_CHARS} characters")
        names = [sc.name for sc in self.spacecraft]
        _require(len(names) == len(set(names)), f"spacecraft names must be unique, got {names}")
        # Two names that differ only in case overwrite each other's files on
        # Windows, and two that differ only in punctuation share one
        # Monte Carlo accessor (engine.monte_carlo._accessor_name).
        folded: dict = {}
        for name in names:
            key = re.sub(r"\W+", "_", name).casefold()
            _require(key not in folded, f"spacecraft names {folded.get(key)!r} and {name!r} differ only in case or "
                                        "punctuation; their output files would collide -- rename one")
            folded[key] = name
        for sc in self.spacecraft:
            sc.validate()
            _require(sc.orbit.element_frame != "body_equator"
                     or self.gravity.central_body in BODY_EQUATOR_CENTRAL_BODIES,
                     f"spacecraft {sc.name!r}: orbit.element_frame 'body_equator' needs a central body other than "
                     f"the Earth (the Earth's equator is EME2000's); the central body is "
                     f"{self.gravity.central_body!r}")
        for record in self.fsw_exports:
            record.validate()
        exported = [record.spacecraft for record in self.fsw_exports]
        _require(len(exported) == len(set(exported)),
                 f"fsw_exports lists a spacecraft more than once: {exported}")
        for index, mark in enumerate(self.value_marks):
            _require(isinstance(mark, ValueMark), f"value_marks[{index}] must be a value mark")
            mark.validate(self, index)
        marked = [mark.path for mark in self.value_marks]
        _require(len(marked) == len(set(marked)), f"value_marks marks a value more than once: {marked}")
        for index, record in enumerate(self.presets):
            _require(isinstance(record, PresetRecord), f"presets[{index}] must be a preset record")
            record.validate(self, index)
        for index, record in enumerate(self.imports):
            _require(isinstance(record, ImportRecord), f"imports[{index}] must be an import record")
            record.validate(self, index)
        imported = [(record.spacecraft, record.target) for record in self.imports]
        _require(len(imported) == len(set(imported)), f"imports records a value more than once: {imported}")
        preset_for = [record.spacecraft for record in self.presets]
        _require(len(preset_for) == len(set(preset_for)), f"presets names a spacecraft more than once: {preset_for}")
        flexible = [sc.name for sc in self.spacecraft
                    if sc.solar_arrays or sc.slosh or arms_schema.all_segments(sc)]
        _require(self.simulation_mode == "orbit_only" or self.sim_settings.integrator not in ORBIT_ONLY_INTEGRATORS,
                  f"sim_settings.integrator {self.sim_settings.integrator!r} is for orbit-only runs: its long steps "
                  "would skip the attitude control -- set simulation_mode to orbit_only, or use rkf78")
        _require(not flexible or self.sim_settings.integrator in ("rkf45", "rkf78"),
                  f"{flexible[0] if flexible else ''}: flexible solar arrays, slosh, arms and booms need an adaptive integrator "
                  f"(rkf45 or rkf78) -- with {self.sim_settings.integrator!r} a hinge oscillating faster than the "
                  "step diverges")
        if self.simulation_mode == "orbit_only":
            for sc in self.spacecraft:
                running = [name for name in MODEL_RUN_ANALYSES
                           if sc.model_analyses is not None and getattr(sc.model_analyses, name)]
                _require(not running,
                          f"{sc.name}: model_analyses {', '.join(running)} follow the attitude, but "
                          "scenario.simulation_mode is 'orbit_only' -- use 'full_attitude' mode, or turn them off")
                _require(not sc.solar_arrays,
                          f"{sc.name}: solar arrays are set but scenario.simulation_mode is 'orbit_only' -- their "
                          "flexing moves the attitude 'full_attitude' mode simulates, or remove them")
                _require(sc.fsw_mode is None,
                          f"{sc.name}: fsw_mode is set but scenario.simulation_mode is 'orbit_only' -- attitude "
                          "control needs 'full_attitude' mode, or remove fsw_mode from this spacecraft")
                _require(not sc.sensors,
                          f"{sc.name}: sensors are set but scenario.simulation_mode is 'orbit_only' -- sensors "
                          "need 'full_attitude' mode, or remove them from this spacecraft")
                _require(not sc.actuators,
                          f"{sc.name}: actuators are set but scenario.simulation_mode is 'orbit_only' -- "
                          "actuators need 'full_attitude' mode, or remove them from this spacecraft")
                _require(not sc.slosh,
                         f"{sc.name}: slosh is set but scenario.simulation_mode is 'orbit_only' -- the liquid moves "
                         "with the attitude 'full_attitude' mode simulates, or remove the slosh modes")
                _require(not arms_schema.all_segments(sc),
                         f"{sc.name}: arms or booms are set but scenario.simulation_mode is 'orbit_only' -- they move "
                         "the attitude 'full_attitude' mode simulates, or remove the hinged and sliding segments")
                _require(not sc.facets,
                          f"{sc.name}: facets are set but scenario.simulation_mode is 'orbit_only' -- their "
                          "drag and SRP depend on the attitude 'full_attitude' mode simulates, or remove them")
                _require(sc.power is None,
                          f"{sc.name}: power is set but scenario.simulation_mode is 'orbit_only' -- a real solar"
                          "-panel power budget needs the simulated attitude 'full_attitude' mode provides, or "
                          "remove power from this spacecraft")
                _require(sc.rf_link is None or sc.rf_link.antenna_pattern == "fixed",
                          f"{sc.name}: rf_link.antenna_pattern {getattr(sc.rf_link, 'antenna_pattern', '')!r} "
                          "needs the simulated attitude 'full_attitude' mode provides -- use \"fixed\" in "
                          "'orbit_only' mode")
        gs_names = [gs.name for gs in self.ground_stations]
        _require(len(gs_names) == len(set(gs_names)), f"ground_station names must be unique, got {gs_names}")
        folded_gs = [name.casefold() for name in gs_names]
        _require(len(folded_gs) == len(set(folded_gs)),
                 f"ground_station names {gs_names} differ only in case; their output files would collide")
        for gs in self.ground_stations:
            gs.validate()
        for sc in self.spacecraft:
            target_gs = sc.fsw_params.get("target_ground_station") if sc.fsw_mode == "locationPointing" else None
            if target_gs is not None:
                _require(target_gs in gs_names,
                          f"{sc.name}: fsw_params['target_ground_station'] {target_gs!r} is not one of "
                          f"this scenario's ground_stations {gs_names}")
        for sc in self.spacecraft:
            if sc.comms_pointing is not None:
                _require(sc.comms_pointing.target_ground_station in gs_names,
                          f"{sc.name}: comms_pointing.target_ground_station "
                          f"{sc.comms_pointing.target_ground_station!r} is not one of this scenario's "
                          f"ground_stations {gs_names}")
        problems = [p for sc in self.spacecraft for p in (*attitude_timeline_reference_errors(self, sc),
                                                          *flight_software_schema.reference_problems(self, sc))]
        _require(not problems, problems[0] if problems else "")
        for sc in self.spacecraft:
            target_body = sc.fsw_params.get("target_body") if sc.fsw_mode == "locationPointing" else None
            if target_body is not None:
                spice_tracked = {self.gravity.central_body, *self.gravity.third_body_perturbers}
                _require(target_body in spice_tracked,
                          f"{sc.name}: fsw_params['target_body'] {target_body!r} needs a real SPICE "
                          f"ephemeris -- it must be gravity.central_body or one of "
                          f"gravity.third_body_perturbers, got {sorted(spice_tracked)}")
        for sc in self.spacecraft:
            if sc.phasing_keeping is not None:
                _require(sc.phasing_keeping.chief_spacecraft in names,
                          f"{sc.name}: phasing_keeping.chief_spacecraft {sc.phasing_keeping.chief_spacecraft!r} "
                          f"is not one of this scenario's spacecraft {names}")
                # Phasing reads the chief's semi-major axis from its elements;
                # any other orbit type failed at build (audit M16).
                chief = next(other for other in self.spacecraft if other.name == sc.phasing_keeping.chief_spacecraft)
                _require(chief.orbit.type == "classical_elements",
                          f"{sc.name}: phasing_keeping.chief_spacecraft {chief.name!r} must have a "
                          f"'classical_elements' orbit (phasing needs its semi-major axis), not {chief.orbit.type!r}")
                # meanOEFeedback maps osculating to mean elements with
                # Earth's J2; with point-mass gravity there is no J2 motion
                # for that mapping to remove, and it would add a false one.
                if sc.phasing_keeping.control_law == "mean_oe":
                    _require(self.gravity.central_body == "earth" and self.gravity.central_body_degree >= 2,
                              f"{sc.name}: phasing_keeping.control_law 'mean_oe' needs Earth's J2 in the "
                              "dynamics -- set gravity.central_body to 'earth' and central_body_degree to 2 "
                              "or more, or choose 'drift_orbit' or 'hill_pd'")
            if sc.optical_navigation is not None:
                # pixelLineConverter and relativeODuKF know these bodies by
                # number (engine.opnav.BODY_IDS); the phase angle needs the Sun.
                _require(self.gravity.central_body in OPTICAL_NAVIGATION_BODIES,
                          f"{sc.name}: optical_navigation needs gravity.central_body to be one of "
                          f"{OPTICAL_NAVIGATION_BODIES} (the bodies Basilisk's pixelLineConverter and "
                          f"relativeODuKF know), not {self.gravity.central_body!r}")
                _require("sun" in self.gravity.third_body_perturbers,
                          f"{sc.name}: optical_navigation needs 'sun' in gravity.third_body_perturbers "
                          "(the image is used only on the lit side)")
            if sc.landmark_navigation is not None:
                # The filter predicts with the shape's gravity; the lighting needs the Sun.
                _require(self.gravity.central_body in SMALL_BODY_CENTRAL_BODIES and self.gravity.polyhedral_gravity,
                          f"{sc.name}: landmark_navigation needs a small body ({', '.join(SMALL_BODY_CENTRAL_BODIES)}) "
                          "as gravity.central_body with gravity.polyhedral_gravity (landmarks sit on its shape)")
                _require("sun" in self.gravity.third_body_perturbers,
                          f"{sc.name}: landmark_navigation needs 'sun' in gravity.third_body_perturbers "
                          "(a landmark is seen only in sunlight)")
            if sc.roe_formation is not None:
                prefix = f"{sc.name}: roe_formation.chief_spacecraft {sc.roe_formation.chief_spacecraft!r}"
                _require(sc.roe_formation.chief_spacecraft in names,
                          f"{prefix} is not one of this scenario's spacecraft {names}")
                chief = next(other for other in self.spacecraft if other.name == sc.roe_formation.chief_spacecraft)
                # The ROE are taken from mean elements around the chief's
                # orbit, and the impulsive guidance is the near-circular one.
                _require(chief.orbit.type == "classical_elements",
                          f"{prefix} must have a 'classical_elements' orbit, not {chief.orbit.type!r}")
                _require((chief.orbit.eccentricity or 0.0) <= ROE_MAX_CHIEF_ECCENTRICITY,
                          f"{prefix} must be near-circular (eccentricity at most "
                          f"{ROE_MAX_CHIEF_ECCENTRICITY:g}), not {chief.orbit.eccentricity or 0.0:g}",
                          "schema.roe_chief_eccentricity", actual=f"{chief.orbit.eccentricity or 0.0:g}",
                          limit=f"{ROE_MAX_CHIEF_ECCENTRICITY:g}")
                _require(0.0 < (chief.orbit.inclination_deg or 0.0) < 180.0,
                          f"{prefix} must be inclined: the relative inclination vector needs a node")
                # Mean elements (clMeanOscMap) and the J2 state transition
                # matrix are Earth's J2 theory.
                _require(self.gravity.central_body == "earth" and self.gravity.central_body_degree >= 2,
                          f"{sc.name}: roe_formation needs Earth's J2 in the dynamics -- set "
                          "gravity.central_body to 'earth' and central_body_degree to 2 or more")
        # Past one Basilisk run's limit the run is split into segments
        # (engine/long_run.py); these two cannot be split.
        single_run_days = SimSettings._MAX_SINGLE_RUN_DAYS
        if self.sim_settings.duration_days > single_run_days:
            one_run = {"rule_id": "schema.single_run", "actual": f"{self.sim_settings.duration_days:g} days",
                       "limit": f"{single_run_days:g} days"}
            _require(self.gravity.central_body not in SMALL_BODY_CENTRAL_BODIES,
                      f"a run around {self.gravity.central_body!r} is one simulation, at most {single_run_days:g} "
                      "days (sim_settings.duration_days; longer, segmented runs are not verified around small "
                      "bodies) -- shorten the run", **one_run)
            _require(not runs_sequence(self.mission_sequence),
                      f"sim_settings.duration_days is over {single_run_days:g} days, which a mission sequence "
                      "cannot run -- shorten the run or remove the mission sequence", **one_run)
            for sc in self.spacecraft:
                _require(sc.phasing_keeping is None,
                          f"{sc.name}: phasing_keeping runs at most {single_run_days:g} days "
                          "(sim_settings.duration_days) -- shorten the run", **one_run)
                _require(sc.roe_formation is None,
                          f"{sc.name}: roe_formation runs at most {single_run_days:g} days "
                          "(sim_settings.duration_days) -- shorten the run", **one_run)
                _require(sc.optical_navigation is None,
                          f"{sc.name}: optical_navigation runs at most {single_run_days:g} days "
                          "(sim_settings.duration_days; its filter is not carried between segments) "
                          "-- shorten the run", **one_run)
                _require(not arms_schema.all_segments(sc),
                         f"{sc.name}: arms and booms run at most {single_run_days:g} days "
                         "(sim_settings.duration_days; the times of their moves count from the start of the run) "
                         "-- shorten the run", **one_run)
        # engine.service.SimulationService.build() raises a
        # SimulationServiceError for this same condition (power/
        # station_keeping/enable_srp all need the real eclipse shadow
        # factor, which needs a sun ephemeris) -- but that's an
        # engine-layer check that only runs when a scenario is actually
        # simulated. Mirrored here for the same reason
        # GravityConfig.validate() mirrors the central_body_degree/
        # central_body check above: without this, `spacemissionstudio
        # validate`/the GUI's live "valid" indicator would report a
        # clean bill of health for a scenario guaranteed to fail the
        # moment it's actually run (caught for real: two of this
        # project's own bundled templates had exactly this bug).
        needs_sun = any(sc.power is not None or sc.station_keeping is not None or sc.enable_srp
                         or sc.comms_pointing is not None
                         for sc in self.spacecraft)
        # A heliocentric run tracks the Sun as its central body (audit L27).
        sun_tracked = "sun" in self.gravity.third_body_perturbers or self.gravity.central_body == "sun"
        if needs_sun:
            _require(sun_tracked,
                      "a spacecraft has power, station_keeping, enable_srp, or comms_pointing configured, "
                      "but 'sun' is not one of gravity.third_body_perturbers -- simpleSolarPanel/the eclipse "
                      "gate/SRP/comms_pointing's own sunSafePoint chain all need a sun ephemeris. Add 'sun' "
                      "to gravity.third_body_perturbers, or remove power/station_keeping/enable_srp/"
                      "comms_pointing from every spacecraft")
        # A thermal sensor needs the Sun's position (sensorThermal); without
        # a tracked Sun the build failed (audit M16).
        for sc in self.spacecraft:
            thermal = [sensor.name for sensor in sc.sensors if sensor.kind == "thermal"]
            _require(not thermal or sun_tracked,
                      f"{sc.name}: thermal sensor {thermal[0] if thermal else ''!r} needs the Sun's position -- add "
                      "'sun' to gravity.third_body_perturbers")
            fine = [sensor.name for sensor in sc.sensors if sensor.kind == "fine_sun_sensor"]
            _require(not fine or sun_tracked,
                      f"{sc.name}: fine_sun_sensor {fine[0] if fine else ''!r} needs the Sun's position -- add "
                      "'sun' to gravity.third_body_perturbers")
            gnss = [sensor.name for sensor in sc.sensors if sensor.kind == "gnss_receiver"]
            _require(not gnss or self.gravity.central_body == "earth",
                      f"{sc.name}: gnss_receiver {gnss[0] if gnss else ''!r} needs the Earth as the central body "
                      "(the GNSS satellites orbit the Earth)")
        _require_sun_for_tracking(self.spacecraft, sun_tracked)
        _require(not eclipse_stops(self.mission_sequence)
                 or ("sun" in self.gravity.third_body_perturbers and self.gravity.central_body != "sun"),
                 "mission_sequence: a propagate that stops at eclipse_start or eclipse_end needs the Sun's position "
                 "-- add 'sun' to gravity.third_body_perturbers")
        self._validate_schema_18_modes(sun_tracked)
        # Same mirroring reasoning as needs_sun just above:
        # engine.fsw.attach_sensors() raises an FswError for a
        # "magnetometer" sensor the moment gravity.central_body != "earth"
        # (magneticFieldWMM is only wired up for Earth) -- but that's an
        # engine-layer check that only runs when a scenario is actually
        # simulated. Mirrored here so validation can't report a clean
        # bill of health for a scenario guaranteed to fail at run time.
        self._validate_libration_orbits()
        if self.gravity.central_body != "earth":
            for sc in self.spacecraft:
                # A TLE describes an Earth orbit (SGP4, TEME); around another
                # body it was accepted and misread (audit M13).
                _require(sc.orbit.type != "tle",
                          f"{sc.name}: a TLE orbit describes an Earth orbit, but gravity.central_body is "
                          f"{self.gravity.central_body!r} -- give the orbit as cartesian or classical elements")
                _require(not sc.earth_radiation_pressure,
                          f"{sc.name}: earth_radiation_pressure is the Earth's albedo and infrared, but "
                          f"gravity.central_body is {self.gravity.central_body!r} -- set it to 'earth', or turn "
                          "earth_radiation_pressure off")
                field = self.gravity.central_body in MAGNETIC_FIELDS
                bodies = " or ".join(repr(name) for name in MAGNETIC_FIELDS)
                _require(field or not any(sensor.kind == "magnetometer" for sensor in sc.sensors),
                          f"{sc.name}: has a 'magnetometer' sensor, but gravity.central_body is "
                          f"{self.gravity.central_body!r}, which has no magnetic field model. Remove the "
                          f"magnetometer sensor, or set gravity.central_body to {bodies}")
                # The same field, the same refusal: engine.service raises it
                # too when it builds a run without a field model.
                _require(field or sc.model_analyses is None or not sc.model_analyses.disturbance_torques
                          or not any(sc.model_analyses.residual_dipole_a_m2),
                          f"{sc.name}: model_analyses.residual_dipole_a_m2 needs a magnetic field model, but "
                          f"gravity.central_body {self.gravity.central_body!r} has none -- set the dipole to zero, or "
                          f"set gravity.central_body to {bodies}")
                _require(field or sc.detumble is None,
                          f"{sc.name}: has detumble configured, but gravity.central_body is "
                          f"{self.gravity.central_body!r}, which has no magnetic field model. Remove detumble, "
                          f"or set gravity.central_body to {bodies}")
                _require(field or sc.magnetic_momentum_management is None,
                          f"{sc.name}: has magnetic_momentum_management configured, but gravity.central_body "
                          f"is {self.gravity.central_body!r}, which has no magnetic field model. Remove "
                          f"magnetic_momentum_management, or set gravity.central_body to {bodies}")
                _require(sc.geo_station_keeping is None,
                          f"{sc.name}: geo_station_keeping is Earth-only (it plans east-west burns from "
                          f"Earth's J22 term), but gravity.central_body is {self.gravity.central_body!r}")
        if self.gravity.central_body in SMALL_BODY_CENTRAL_BODIES:
            self._validate_small_body()
        _require(not self.gravity.albedo or sun_tracked,
                  "gravity.albedo needs 'sun' in gravity.third_body_perturbers: the reflected light is the Sun's")
        thermal = [sc.name for sc in self.spacecraft if sc.thermal is not None]
        if thermal:
            _require(self.gravity.central_body in thermal_schema.THERMAL_CENTRAL_BODIES,
                      f"{thermal[0]}: thermal needs Earth or Mars as gravity.central_body (it models their albedo and "
                      f"infrared, decision T-17), not {self.gravity.central_body!r}")
            _require(sun_tracked, f"{thermal[0]}: thermal needs 'sun' in gravity.third_body_perturbers: "
                                  "sunlight heats the spacecraft")
        self.space_weather.validate()
        self.sim_settings.validate()
        self._validate_planetary_ephemeris()
        self.monte_carlo.validate()
        by_name = {sc.name: sc for sc in self.spacecraft}
        for dispersion in self.monte_carlo.dispersions:
            if self._validate_dispersion_of_no_spacecraft(dispersion):
                continue
            _require(dispersion.spacecraft in names,
                      f"monte_carlo dispersion.spacecraft {dispersion.spacecraft!r} is not one of "
                      f"this scenario's spacecraft {names}")
            sc = by_name[dispersion.spacecraft]
            where = f"monte_carlo dispersion on {sc.name}.{dispersion.quantity}"
            if dispersion.quantity in ("inertia_kg_m2", "angular_rate_bn_b"):
                _require(self.simulation_mode == "full_attitude",
                          f"{where}: attitude is not simulated in simulation_mode {self.simulation_mode!r}")
            if dispersion.quantity == "drag_coeff":
                _require(sc.enable_drag and not sc.facets,
                          f"{where}: needs enable_drag and no facets (facets carry their own coefficients)")
            if dispersion.quantity == "srp_coeff":
                _require(sc.enable_srp and not sc.facets,
                          f"{where}: needs enable_srp and no facets (facets carry their own coefficients)")
            if dispersion.quantity in BURN_DISPERSION_QUANTITIES:
                refusal = burn_error_refusal(self, dispersion)
                _require(not refusal, f"{where}: {refusal}")
            if dispersion.quantity in THRUSTER_DISPERSION_QUANTITIES:
                refusal = thruster_error_refusal(self, dispersion)
                _require(not refusal, f"{where}: {refusal}")
            if dispersion.quantity in WHEEL_DISPERSION_QUANTITIES:
                refusal = wheel_error_refusal(self, dispersion)
                _require(not refusal, f"{where}: {refusal}")
            if dispersion.quantity == "center_of_mass_b_m":
                _require(self.simulation_mode == "full_attitude",
                         f"{where}: attitude is not simulated in simulation_mode {self.simulation_mode!r}")
            if dispersion.quantity == "propellant_mass_kg":
                refusal = propellant_refusal(self, dispersion)
                _require(not refusal, f"{where}: {refusal}")
        for outcome in self.monte_carlo.outcomes:
            _require(outcome.spacecraft in names,
                     f"monte_carlo.outcomes {outcome.name!r}: spacecraft {outcome.spacecraft!r} is not one of this "
                     f"scenario's spacecraft {names}")
        for requirement in self.monte_carlo.requirements:
            _require(requirement.spacecraft in names,
                      f"monte_carlo.requirements {requirement.name!r}: spacecraft {requirement.spacecraft!r} is not "
                      f"one of this scenario's spacecraft {names}")

        # Mission sequence (schema.command.Command) -- structural
        # validation only (each command's own .validate() already
        # collects every problem IN that command into one combined
        # message here; raise-fast ACROSS commands, i.e. this stops at
        # the first bad command, same as every other check in this
        # method). schema.validation.validate_all() is the fully
        # -collecting, "every command's every problem" entry point --
        # see that module's docstring for why this method doesn't
        # attempt that itself.
        for i, command in enumerate(self.mission_sequence):
            command_errors = command.validate(f"mission_sequence[{i}]")
            _require(not command_errors, "; ".join(command_errors))
        wrong_order = order_errors(self.mission_sequence)
        _require(not wrong_order, "; ".join(wrong_order))
        self._validate_sequence_time()
        self._validate_optional_sections()
        firmware_schema.validate_section(self.firmware, self)
        validate_links(self.links, [sc.name for sc in self.spacecraft], gs_names,
                       [body for body in self.gravity.third_body_perturbers if body != self.gravity.central_body],
                       SUPPORTED_CENTRAL_BODIES)  # each has a radius in constants (tests/test_links.py)
        _require_attitude_for_body_fixed_antennas(self.links, self.simulation_mode)
        self._validate_dockings()
        validate_contact_studies(self.contact_studies, [docking.name for docking in self.dockings],
                                 [sc.name for sc in self.spacecraft])
        _require(isinstance(self.overrides, list), "overrides must be a list")
        validate_overrides(self.overrides)
        # local import: schema.references only imports schema.scenario
        # under TYPE_CHECKING (never at runtime), so this has no real
        # import cycle to avoid -- kept local anyway, matching
        # load_scenario()'s own "from . import migrations" precedent, so
        # a future change to that TYPE_CHECKING guard can't silently
        # create one here.
        from .power_modes import power_mode_errors
        from .references import _PLURAL, _command_references

        for ref in _command_references(self.mission_sequence, "mission_sequence"):
            known = names if ref.resource_kind == "spacecraft" else gs_names
            _require(ref.name in known,
                      f"{ref.path}: {ref.resource_kind} {ref.name!r} is not one of this scenario's "
                      f"{_PLURAL[ref.resource_kind]} {sorted(known)}")
        mode_errors = power_mode_errors(self)
        _require(not mode_errors, "; ".join(mode_errors))

    def _validate_dispersion_of_no_spacecraft(self, dispersion) -> bool:
        """Check a dispersion of the atmosphere or of a module attribute;
        False for a spacecraft's, which the caller checks."""
        if dispersion.quantity in ATMOSPHERE_DISPERSION_QUANTITIES:
            self._validate_atmosphere_dispersion(dispersion)
        elif dispersion.quantity in ATTRIBUTE_DISPERSION_QUANTITIES:
            self._validate_attribute_dispersion(dispersion)
        else:
            return False
        return True

    def _validate_attribute_dispersion(self, dispersion) -> None:
        """A dispersion of a module attribute (schema 33, decision MCA-2):
        at most one per target, and none of a target that an override sets
        or of a module that a module override replaces, since the draw
        would write over the override."""
        where = f"monte_carlo dispersion of {dispersion.target}"
        count = sum(d.quantity in ATTRIBUTE_DISPERSION_QUANTITIES and d.target == dispersion.target
                    for d in self.monte_carlo.dispersions)
        _require(count == 1, f"{where}: the scenario has {count} dispersions of it; give one",
                 "schema.dispersion_attribute")
        module = dispersion.target.split(".", 1)[0]
        clash = next((f"overrides[{index}]" for index, override in enumerate(self.overrides)
                      if override.target == dispersion.target or (override.kind == "module"
                                                                  and override.target == module)), None)
        _require(clash is None, f"{where}: {clash} already sets it; a draw would write over the override -- keep one",
                 "schema.dispersion_attribute")

    def _validate_atmosphere_dispersion(self, dispersion) -> None:
        """A dispersion of the atmosphere (decision MC-37): the run must have
        an atmosphere that drag reads, of a model the scale applies to, and
        the scenario at most one such dispersion. Refused, never ignored:
        otherwise the batch would draw a scale that changes nothing."""
        refusal = density_scale_refusal(self)
        _require(not refusal, f"monte_carlo dispersion of the atmosphere's {dispersion.quantity}: {refusal}")

    def _validate_dockings(self) -> None:
        """The dockings (schema 41), and what a run with them cannot have (decision MB-18)."""
        validate_dockings(self.dockings, [sc.name for sc in self.spacecraft], [gs.name for gs in self.ground_stations])
        if not self.dockings:
            return
        _require(self.simulation_mode == "full_attitude",
                 "dockings are set but scenario.simulation_mode is 'orbit_only' -- a joined pair turns as one body, "
                 "which 'full_attitude' mode simulates, or remove the dockings")
        _require(self.sim_settings.integrator in ("rkf45", "rkf78"),
                 f"dockings need an adaptive integrator (rkf45 or rkf78), not {self.sim_settings.integrator!r}")
        _require(not runs_sequence(self.mission_sequence),
                 "dockings do not run with a mission sequence: its burns change the speed of one spacecraft at once, "
                 "which would tear a joined pair apart -- remove the sequence or the dockings")
        self._validate_approaches()
        configs = {sc.name: sc for sc in self.spacecraft}
        for docking in self.dockings:
            names = [segment.name for segment in all_segments(configs[docking.spacecraft_1])]
            _require(not docking.port_1_segment or docking.port_1_segment in names,
                     f"dockings[{docking.name}].port_1_segment {docking.port_1_segment!r} is not a segment of the arms and "
                     f"booms of {docking.spacecraft_1}: {names}")
        limit_days = SimSettings._MAX_SINGLE_RUN_DAYS  # [day]
        _require(self.sim_settings.duration_days <= limit_days,
                 f"a run with dockings is one simulation, at most {limit_days:g} days (sim_settings.duration_days; "
                 "the time of a separation counts from the start of the run) -- shorten the run",
                 rule_id="schema.single_run", actual=f"{self.sim_settings.duration_days:g} days",
                 limit=f"{limit_days:g} days")

    def _validate_approaches(self) -> None:
        """What spacecraft 2 of a guided approach (schema 43) needs, and what would fly against it (decision MB-28)."""
        configs = {sc.name: sc for sc in self.spacecraft}
        for docking in self.dockings:
            if docking.approach is None:
                continue
            craft, where = configs[docking.spacecraft_2], f"dockings[{docking.name}].approach"
            _require(craft.fsw_mode is not None and craft.fsw_mode not in SCHEMA_18_FSW_MODES,
                     f"{where}: {craft.name} needs an attitude control that can point (fsw_mode), to turn its port to "
                     "the other one")
            others = [name for name in ("station_keeping", "geo_station_keeping", "libration_station_keeping",
                                        "phasing_keeping", "roe_formation") if getattr(craft, name) is not None]
            _require(not others, f"{where}: {craft.name} also has {', '.join(others)}, whose thrust would work against the "
                     "approach -- remove it")

    def _validate_sequence_time(self) -> None:
        """A Mission Sequence is one Basilisk run, so its clock may not pass
        SimSettings._MAX_SINGLE_RUN_DAYS (audit M3). Fixed-duration
        propagates are added up (both branches of an ``if`` counted, a
        ``while`` body once) and every stop epoch is checked; how long a
        loop or an event search runs is checked as the sequence runs."""
        limit_days = SimSettings._MAX_SINGLE_RUN_DAYS  # [day]
        start = parse_epoch_utc(self.epoch_utc)

        def fixed_days(commands) -> float:
            total = 0.0  # [day]
            for command in commands:
                if not command.enabled:
                    continue
                params = command.params
                if command.kind == "propagate" and params.get("stop_condition", "duration") == "duration":
                    total += float(params.get("duration_days", 0.0))
                elif command.kind == "propagate" and params.get("stop_condition") == "epoch":
                    stop = parse_epoch_utc(params["stop_epoch_utc"])
                    days = (stop - start).total_seconds() / 86400.0  # [day]
                    _require(days <= limit_days,
                             f"mission_sequence: propagate.stop_epoch_utc {params['stop_epoch_utc']!r} is "
                             f"{days:.1f} days after the scenario epoch; a Mission Sequence runs at most "
                             f"{limit_days:g} days")
                total += fixed_days(command.children)
            return total

        total_days = fixed_days(self.mission_sequence)
        _require(total_days <= limit_days,
                 f"mission_sequence: its fixed-duration propagates add up to {total_days:.1f} days; a Mission "
                 f"Sequence runs at most {limit_days:g} days (one Basilisk run)")

    def _validate_schema_18_modes(self, sun_tracked: bool) -> None:
        """The scenario-wide needs of ``spinStabilised`` and ``momentumBias``
        (schema 19): no operations plan (its guidance arbitration needs
        mrpFeedback), the Sun for a spin axis pointed at it, and a magnetic
        field for momentum-bias torque rods."""
        operations = getattr(self, "operations", None)
        for sc in self.spacecraft:
            if sc.fsw_mode not in SCHEMA_18_FSW_MODES:
                continue
            _require(operations is None or operations.planned(sc.name) is None,
                     f"{sc.name}: fsw_mode {sc.fsw_mode!r} cannot fly an operations plan; plans switch between "
                     "the pointing modes")
            if sc.fsw_mode == "spinStabilised" and sc.fsw_params.get("point_spin_axis_at_sun"):
                _require(sun_tracked, f"{sc.name}: fsw_params['point_spin_axis_at_sun'] needs the Sun's position "
                         "-- add 'sun' to gravity.third_body_perturbers")
            if sc.fsw_mode == "momentumBias" and any(a.kind == "magnetic_torque_rod" for a in sc.actuators):
                _require(self.gravity.central_body in MAGNETIC_FIELDS,
                         f"{sc.name}: momentum-bias torque rods need a central body with a magnetic field model: "
                         + " or ".join(repr(name) for name in MAGNETIC_FIELDS))

    def _validate_libration_orbits(self) -> None:
        """A libration-point orbit starts on the real Sun's and Moon's geometry around the Earth and needs the
        system's other primary as a gravity body (engine.libration, I42-12)."""
        for sc in self.spacecraft:
            if sc.orbit.type != "libration_point":
                continue
            _require(self.gravity.central_body == "earth",
                     f"{sc.name}: a libration-point orbit needs gravity.central_body 'earth', not "
                     f"{self.gravity.central_body!r}")
            for body in LIBRATION_SYSTEM_BODIES[sc.orbit.libration_system]:
                _require(body in self.gravity.third_body_perturbers,
                         f"{sc.name}: a {sc.orbit.libration_system.replace('_', '-')} libration-point orbit needs "
                         f"{body!r} in gravity.third_body_perturbers")
            if sc.libration_station_keeping is not None:  # it plans in the frame of the real Sun and Moon (LP-19)
                for body in ("sun", "moon"):
                    _require(body in self.gravity.third_body_perturbers,
                             f"{sc.name}: libration_station_keeping needs {body!r} in "
                             "gravity.third_body_perturbers (it plans burns in the real Sun's and Moon's frame)")

    # -- (de)serialization -------------------------------------------------
    def _validate_optional_sections(self) -> None:
        """Each set optional section (operations, payloads, sweep, solve) is its config
        record, valid against this scenario."""
        for name, _module, config_class in _optional_sections():
            section = getattr(self, name)
            if section is not None:
                _require(isinstance(section, config_class), f"{name} must be an object")
                section.validate(self)

    def to_dict(self) -> dict:
        data = plain_dict(self)
        data["mission_sequence"] = [command_dict(command) for command in self.mission_sequence]
        data.pop("configuration")  # read from config_file where the scenario is loaded, never saved
        if not data["scenario_id"]:  # written only when set (audit HF-06): a file without one saves as before
            del data["scenario_id"]
        if data["config_file"] is None:  # written only when set: a scenario without one saves, and hashes, as before
            del data["config_file"]
        _drop_unset_models(data)
        if not data["monte_carlo"]["requirements"]:  # the same (schema 6, decision MC-4)
            del data["monte_carlo"]["requirements"]
        if data["monte_carlo"]["seed"] is None:  # the same (schema 7, decision MC-20)
            del data["monte_carlo"]["seed"]
        if not data["monte_carlo"]["outcomes"]:  # the same (schema 9, decision MC-48)
            del data["monte_carlo"]["outcomes"]
        if data["monte_carlo"]["sampling"] == "random":  # the same (schema 9, decision MC-52)
            del data["monte_carlo"]["sampling"]
        for key in ("value_marks", "presets", "imports", "links", "dockings", "contact_studies", "overrides"):  # the same
            if not data[key]:
                del data[key]
        _compact_dockings(data.get("dockings", []))
        for record in data.get("links", []):  # a link's schema 25 fields: written only when set (XL-7, XL-8)
            compact_link(record)
        _compact_overrides(data.get("overrides", []))
        for record in data.get("imports", []):  # an import record's details: written only when set
            if not record.get("details"):
                record.pop("details", None)
        _compact_optional_sections(data)  # the same: operations, sweep (schema 29, PS-1), solve (schema 31, TG-1)
        firmware_schema.compact_into(data)  # the same (schema 23, decision FWS-1)
        for sc in data["spacecraft"]:
            _compact_spacecraft(sc)
        return data

    @staticmethod
    def from_dict(data: dict) -> Scenario:
        from .migrations import drop_retired_model_fields, drop_retired_spacecraft_fields  # avoids an import cycle

        data = _fields_of(data, "the scenario")  # a copy: the caller's dict is not changed
        if "configuration" in data and data["configuration"] is None:
            # dataclasses.asdict() writes the transient field as null; that carries nothing. Any other value is
            # refused below, as the configuration is read from config_file, never from the scenario.
            del data["configuration"]
        gravity = _record(GravityConfig, data.pop("gravity", {}), "gravity")
        sim_settings = _record(SimSettings, data.pop("sim_settings", {}), "sim_settings")
        space_weather = _record(SpaceWeatherConfig, data.pop("space_weather", {}), "space_weather")
        ground_stations = _records(GroundStationConfig, data.pop("ground_stations", []), "ground_stations")

        mc_data = _fields_of(data.pop("monte_carlo", {}), "monte_carlo")
        mc_data["dispersions"] = _records(DispersionConfig, mc_data.pop("dispersions", []), "monte_carlo.dispersions")
        mc_data["requirements"] = _records(MonteCarloRequirementConfig, mc_data.pop("requirements", []),
                                           "monte_carlo.requirements")
        mc_data["outcomes"] = _records(MonteCarloOutcomeConfig, mc_data.pop("outcomes", []), "monte_carlo.outcomes")
        monte_carlo = _record(MonteCarloConfig, mc_data, "monte_carlo")

        spacecraft = []
        for index, sc in enumerate(_items(data.pop("spacecraft", []), "spacecraft")):
            where = f"spacecraft[{index}]"
            sc = _fields_of(sc, where)
            drop_retired_spacecraft_fields(sc)  # a stored run's scenario may still have them
            if "orbit" not in sc:
                raise _StructureError(f"{where}: missing field 'orbit'")
            sc["orbit"] = _record(OrbitIC, sc["orbit"], f"{where}.orbit")
            for name, cls in (("sensors", SensorConfig), ("facets", FacetConfig), ("actuators", ActuatorConfig),
                              ("solar_arrays", SolarArrayConfig), ("slosh", SloshConfig),
                              ("hinged_segments", HingedSegmentConfig), ("sliding_segments", SlidingSegmentConfig)):
                sc[name] = _records(cls, sc.pop(name, []), f"{where}.{name}")
            sc["attitude_timeline"] = _attitude_timeline(sc.pop("attitude_timeline", []), f"{where}.attitude_timeline")
            sc["flight_software"] = flight_software_schema.from_dict(
                sc.pop("flight_software", None), f"{where}.flight_software", _record, _records, _fields_of)
            sc["ground_link"] = ground_link_schema.from_dict(
                sc.pop("ground_link", None), f"{where}.ground_link", _record, _records, _fields_of)
            sc["cfs"] = cfs_schema.from_dict(sc.pop("cfs", None), f"{where}.cfs", _record, _records, _fields_of)
            for name in ("sensors", "actuators"):
                for k, item in enumerate(sc[name]):
                    if item.mount is not None:
                        item.mount = _record(MountConfig, item.mount, f"{where}.{name}[{k}].mount")
            if sc.get("model") is not None:
                model_data = _fields_of(sc["model"], f"{where}.model")
                drop_retired_model_fields(model_data)
                model_data["parts"] = _records(ModelPartConfig, model_data.pop("parts", []), f"{where}.model.parts")
                model_data["meshes"] = _records(ModelMeshConfig, model_data.pop("meshes", []),
                                                f"{where}.model.meshes")
                if model_data.get("mass_properties") is not None:
                    model_data["mass_properties"] = _record(ModelMassPropertiesConfig, model_data["mass_properties"],
                                                            f"{where}.model.mass_properties")
                equipment = []
                for k, item in enumerate(_items(model_data.pop("equipment", []), f"{where}.model.equipment")):
                    item = _fields_of(item, f"{where}.model.equipment[{k}]")
                    item["mount"] = _record(MountConfig, item.get("mount", {}), f"{where}.model.equipment[{k}].mount")
                    equipment.append(_record(MountedEquipmentConfig, item, f"{where}.model.equipment[{k}]"))
                model_data["equipment"] = equipment
                for name, cls in (("stowed", PartPoseConfig), ("face_properties", FacePropertyConfig),
                                  ("materials", MaterialConfig)):
                    model_data[name] = _records(cls, model_data.pop(name, []), f"{where}.model.{name}")
                model_data["groups"] = _records(ModelGroupConfig, model_data.pop("groups", []), f"{where}.model.groups")
                model_data["joints"] = _records(ModelJointConfig, model_data.pop("joints", []), f"{where}.model.joints")
                section: type
                for name, section in (("mass_budget", MassBudgetConfig), ("launcher", LauncherConfig),
                                      ("material_library", MaterialLibraryConfig)):
                    if model_data.get(name) is not None:
                        model_data[name] = _record(section, model_data[name], f"{where}.model.{name}")
                sc["model"] = _record(SpacecraftModelConfig, model_data, f"{where}.model")
            if sc.get("model_analyses") is not None:
                analyses = _fields_of(sc["model_analyses"], f"{where}.model_analyses")
                analyses["observers"] = _records(ObserverSiteConfig, analyses.pop("observers", []),
                                                 f"{where}.model_analyses.observers")
                sc["model_analyses"] = _record(ModelAnalysesConfig, analyses, f"{where}.model_analyses")
            if sc.get("thermal") is not None:
                sc["thermal"] = thermal_schema.from_dict(sc["thermal"], f"{where}.thermal", _record, _records,
                                                         _fields_of)
            if sc.get("budgets") is not None:
                sc["budgets"] = budgets_schema.from_dict(sc["budgets"], f"{where}.budgets", _record, _records,
                                                         _fields_of)
            if sc.get("data_handling") is not None:
                handling = _fields_of(sc["data_handling"], f"{where}.data_handling")
                handling["instruments"] = _records(InstrumentConfig, handling.pop("instruments", []),
                                                   f"{where}.data_handling.instruments")
                sc["data_handling"] = _record(DataHandlingConfig, handling, f"{where}.data_handling")
            if sc.get("roe_formation") is not None:
                formation = _fields_of(sc["roe_formation"], f"{where}.roe_formation")
                formation["targets"] = _records(RoeTargetConfig, formation.pop("targets", []),
                                                f"{where}.roe_formation.targets")
                sc["roe_formation"] = _record(RoeFormationConfig, formation, f"{where}.roe_formation")
            for name, cls in _SPACECRAFT_RECORDS:
                if sc.get(name) is not None:
                    sc[name] = _record(cls, sc[name], f"{where}.{name}")
            if sc.get("rf_link") is not None and sc["rf_link"].antenna_mount is not None:
                sc["rf_link"].antenna_mount = _record(MountConfig, sc["rf_link"].antenna_mount,
                                                      f"{where}.rf_link.antenna_mount")
            spacecraft.append(_record(SpacecraftConfig, sc, where))

        mission_sequence = [Command.from_dict(_fields_of(c, f"mission_sequence[{index}]"))
                            for index, c in enumerate(_items(data.pop("mission_sequence", []), "mission_sequence"))]
        fsw_exports = _records(FswExportRecord, data.pop("fsw_exports", []), "fsw_exports")
        value_marks = _records(ValueMark, data.pop("value_marks", []), "value_marks")
        presets = _records(PresetRecord, data.pop("presets", []), "presets")
        imports = _records(ImportRecord, data.pop("imports", []), "imports")
        links = _records(LinkConfig, data.pop("links", []), "links")
        dockings = _docking_records(data.pop("dockings", []))
        contact_studies = _records(ContactStudyConfig, data.pop("contact_studies", []), "contact_studies")
        overrides = _records(OverrideConfig, data.pop("overrides", []), "overrides")
        _optional_sections_from_dict(data)
        data["firmware"] = firmware_schema.section_from_dict(data.get("firmware"), _record, _records, _fields_of)

        data.update(gravity=gravity, sim_settings=sim_settings, space_weather=space_weather,
                    ground_stations=ground_stations, spacecraft=spacecraft, monte_carlo=monte_carlo,
                    mission_sequence=mission_sequence, fsw_exports=fsw_exports, value_marks=value_marks,
                    presets=presets, imports=imports, links=links, dockings=dockings, contact_studies=contact_studies,
                    overrides=overrides)
        return _record(Scenario, data, "the scenario")

    def save(self, path: str | Path) -> None:
        """Validate, then write the scenario as JSON. The text goes to a
        temporary file in the same folder, which then replaces ``path`` in
        one step, so a failed or interrupted save leaves the previous file
        as it was (audit M9). Raises OSError when the file cannot be
        written."""
        self.validate()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        text = scenario_text(self)
        # mkstemp makes an owner-only file; keep the replaced file's mode, or
        # the usual rw-r--r-- for a new one.
        mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
        handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(text)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, mode)
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise


def _attitude_timeline(data, where: str) -> list:
    """The entries of a spacecraft's ``attitude_timeline`` (schema 13), each
    with its two targets as records."""
    timeline = []
    for k, item in enumerate(_items(data, where)):
        item = _fields_of(item, f"{where}[{k}]")
        for key in ("primary_target", "secondary_target"):
            if key in item:
                item[key] = _record(AttitudeTargetConfig, item[key], f"{where}[{k}].{key}")
        timeline.append(_record(AttitudeEntryConfig, item, f"{where}[{k}]"))
    return timeline


def _fields_of(data, where: str) -> dict:
    """A copy of ``data``, which must be a JSON object."""
    if not isinstance(data, dict):
        raise _StructureError(f"{where} must be an object ({{...}}), not {_describe(data)}")
    return dict(data)


def _items(data, where: str) -> list:
    """``data``, which must be a JSON list."""
    if not isinstance(data, list):
        raise _StructureError(f"{where} must be a list ([...]), not {_describe(data)}")
    return data


def _compact(record: dict) -> dict:
    """``record`` without its None values (the analyses' optional fields)."""
    return {key: value for key, value in record.items() if value is not None}


def _optional_sections() -> tuple:
    """The scenario's optional sections, each ``(name, schema module, its
    config class)``: None (the default) is left out of a saved file, so a
    scenario without one saves, and hashes, as before."""
    return (("operations", operations_schema, operations_schema.OperationsConfig),
            ("payloads", payloads_schema, payloads_schema.PayloadsConfig),
            ("sweep", sweep_schema, sweep_schema.SweepConfig),
            ("solve", solve_schema, solve_schema.SolveConfig))


def _optional_sections_from_dict(data: dict) -> None:
    """Read each optional section that ``data`` sets into its config record,
    in place."""
    for name, module, _config_class in _optional_sections():
        if data.get(name) is not None:
            data[name] = module.from_dict(data[name], name, _record, _records, _fields_of)


def _compact_optional_sections(data: dict) -> None:
    """Leave each unset optional section out of ``data``, and write each set
    one in its compact form."""
    for name, module, _config_class in _optional_sections():
        if data[name] is None:
            del data[name]
        else:
            data[name] = module.compact(data[name])


def _compact_orbit(orbit: dict) -> None:
    """Leave out of a saved orbit what it does not set: the ``libration_*``
    fields of any other orbit, and ``element_frame`` when it is the default
    "eme2000" (schema 28, audit SIM-07). An orbit without them saves, and
    hashes, as before."""
    _drop_unset_libration_fields(orbit)
    if orbit.get("element_frame") == "eme2000":
        orbit.pop("element_frame")
def _require_attitude_for_body_fixed_antennas(links: list, simulation_mode: str) -> None:
    """A body-fixed antenna needs the spacecraft's attitude, which an
    orbit-only run has not (decision XL-7)."""
    if simulation_mode != "orbit_only":
        return
    for link in links:
        _require(not link.antenna_ends,
                 f"links[{link.name}]: a body-fixed antenna needs the spacecraft's attitude; an orbit-only run has "
                 "none -- set simulation_mode to full_attitude, or clear the antenna's boresight")


def _drop_unset_libration_fields(orbit: dict) -> None:
    """An orbit's ``libration_*`` fields are written only for a libration-point orbit (schema 14): every
    other orbit saves, and hashes, as before. The Lissajous fields are written only for a Lissajous orbit
    (LP-17), so every other libration-point orbit saves as before too."""
    if orbit.get("type") != "libration_point":
        for name in LIBRATION_FIELDS:
            orbit.pop(name, None)
    elif orbit.get("libration_family") != "lissajous":
        for name in LISSAJOUS_FIELDS:
            orbit.pop(name, None)


def _compact_overrides(records: list) -> None:
    """Each override written with its own source only (schema 32,
    decision OV-1): the empty ``value``, ``file`` and ``plugin`` left out."""
    for record in records:
        for key, empty in (("value", None), ("file", ""), ("plugin", "")):
            if record[key] == empty:
                del record[key]


def _drop_unset_models(data: dict) -> None:
    """Leave out of a scenario dict the model settings that are not set,
    so a file without them saves, and hashes, as before: the environment
    and flight-software task rates (schema 27, decision TRATE-1), the
    default ephemeris (schema 30, EPH-1), the gravity order (GO-1), the table of a non-tabular atmosphere, the file
    of a table that is not your own (AT-1) and the density of a
    non-constant atmosphere (AT-2)."""
    for key in ("environment_task_rate_s", "fsw_task_rate_s"):
        if data["sim_settings"][key] is None:
            del data["sim_settings"][key]
    if data["sim_settings"]["ephemeris"] == "DE430":  # the default (schema 30, decision EPH-1)
        del data["sim_settings"]["ephemeris"]
    if data["gravity"]["central_body_order"] is None:
        del data["gravity"]["central_body_order"]
    for dispersion in data["monte_carlo"]["dispersions"]:  # an attribute dispersion's target only (schema 33)
        if not dispersion["target"]:
            del dispersion["target"]
    weather = data["space_weather"]
    if weather["atmosphere_model"] != "tabular":
        del weather["atmosphere_table"]
    if weather.get("atmosphere_table") != "user":
        del weather["atmosphere_table_file"]
    if weather["atmosphere_model"] != "constant":
        del weather["constant_density_kg_m3"]


def _compact_spacecraft(sc: dict) -> None:
    """Drop a saved spacecraft's fields that are written only when set: a
    mass properties file's path (Phase 8c), the blinded drift (schema 18)
    and the sections the helpers below name."""
    _compact_orbit(sc["orbit"])
    _compact_solar_arrays(sc)
    section = flight_software_schema.compact(sc.pop("flight_software", None) or {})
    if section:  # written only when set (slice SW-22)
        sc["flight_software"] = section
    link = ground_link_schema.compact(sc.pop("ground_link", None) or {})
    if link:  # written only when set (schema 46)
        sc["ground_link"] = link
    bus = cfs_schema.compact(sc.pop("cfs", None) or {})
    if bus:  # written only when set (schema 47)
        sc["cfs"] = bus
    if not sc.get("slosh"):  # written only when set (schema 20)
        sc.pop("slosh", None)
    arms_schema.compact(sc)
    if not sc.get("facet_shadowing"):  # written only when set (schema 22)
        sc.pop("facet_shadowing", None)
    if not sc.get("earth_radiation_pressure"):  # written only when set (schema 34)
        sc.pop("earth_radiation_pressure", None)
    mass = (sc.get("model") or {}).get("mass_properties")
    if mass is not None and not mass.get("source_path"):
        mass.pop("source_path", None)
    _drop_unset_model_analyses(sc)
    _drop_unset_timeline(sc)
    _drop_unset_control_design(sc)
    if sc.get("navigation_error") is not None and not sc["navigation_error"].get("blinded_drift_deg_h"):
        sc["navigation_error"].pop("blinded_drift_deg_h", None)
    if sc.get("libration_station_keeping") is None:  # written only when set (schema 24, decision LP-21)
        sc.pop("libration_station_keeping", None)
    if sc.get("detumble") is None:  # written only when set (schema 37, decision BD-2)
        sc.pop("detumble", None)


def _drop_unset_timeline(sc: dict) -> None:
    """Leave an empty ``attitude_timeline`` out of a saved spacecraft: it is
    written only when set (schema 13, decision AT-1), so a scenario without
    it saves, and hashes, as before."""
    if not sc.get("attitude_timeline"):
        sc.pop("attitude_timeline", None)


def _validate_control_design(sc) -> None:
    """A spacecraft's ``control_design`` (decision GD-1): its own fields, and
    K and P in ``control_params``, which the run applies."""
    if sc.control_design is None:
        return
    sc.control_design.validate(sc.name)
    _require(all(key in sc.control_params for key in ("K", "P")),
             f"{sc.name}: control_design needs control_params K and P, the gains it gave: the run applies K and P, "
             "never the design itself")


def _drop_unset_control_design(sc: dict) -> None:
    """Leave an unset ``control_design`` out of a saved spacecraft: it is
    written only when set (schema 15, decision GD-1), so a scenario without
    it saves, and hashes, as before."""
    if sc.get("control_design") is None:
        sc.pop("control_design", None)


def _require_sun_for_tracking(spacecraft: list, sun_tracked: bool) -> None:
    """A Sun-tracking array turns toward the Sun's position
    (engine.array_drive, decision SAD-2): refused without a tracked Sun."""
    for sc in spacecraft:
        tracking = [array.name for array in sc.solar_arrays if array.drive in SUN_TRACKING_DRIVES]
        _require(not tracking or sun_tracked,
                  f"{sc.name}: solar array {tracking[0] if tracking else ''!r} tracks the Sun, which needs the "
                  "Sun's position -- add 'sun' to gravity.third_body_perturbers")


def _compact_solar_arrays(sc: dict) -> None:
    """Each solar array of one spacecraft's dict through
    :func:`compact_solar_array`: a drive is written only when set
    (schema 11, decision SAD-1)."""
    for array in sc.get("solar_arrays", []):
        compact_solar_array(array)


def compact_solar_array(array: dict) -> None:
    """Drops from one solar array's dict (``asdict`` of a
    :class:`SolarArrayConfig`) the drive fields left at their defaults,
    so an array without a drive saves, and hashes, as before schema 11
    (``tests/test_scenario_hashes.py``)."""
    if array.get("drive") == "fixed":
        del array["drive"]
    if array.get("drive_max_rate_deg_s") == DEFAULT_DRIVE_MAX_RATE_DEG_S:
        del array["drive_max_rate_deg_s"]
    if array.get("drive_initial_angle_deg") == 0.0:
        del array["drive_initial_angle_deg"]
    for key, default in (("drive_min_angle_deg", None), ("drive_max_angle_deg", None),
                         ("drive_elevation_limit_deg", DEFAULT_DRIVE_ELEVATION_LIMIT_DEG),
                         ("drive_initial_elevation_deg", 0.0), ("drive_power_w", 0.0)):
        if key in array and array[key] == default:
            del array[key]


def _drop_unset_model_analyses(sc: dict) -> None:
    """Leave out of a saved spacecraft the fields of the analyses built on
    the model that are not set, so a scenario without them saves, and
    hashes, as before (decision D-01)."""
    for name in ("sensors", "actuators"):
        for item in sc.get(name, []):
            if item.get("mount") is None:
                item.pop("mount", None)
            else:
                item["mount"] = _compact(item["mount"])
    rf_link = sc.get("rf_link")
    if rf_link is not None:
        if rf_link.get("antenna_mount") is None:
            rf_link.pop("antenna_mount", None)
        else:
            rf_link["antenna_mount"] = _compact(rf_link["antenna_mount"])
    if sc.get("model_analyses") is None:
        sc.pop("model_analyses", None)
    if sc.get("thermal") is None:
        sc.pop("thermal", None)
    else:
        sc["thermal"] = thermal_schema.compact(sc["thermal"])
    if sc.get("budgets") is None:
        sc.pop("budgets", None)
    else:
        sc["budgets"] = budgets_schema.compact(sc["budgets"])
    model = sc.get("model")
    if model is not None:
        _drop_unset_model_fields(model)


def _drop_unset_model_fields(model: dict) -> None:
    """The model's own part of :func:`_drop_unset_model_analyses`: empty
    texts, lists and records left out (groups too: slice S12, GR-1)."""
    for part in model.get("parts", []):
        for name in ("material", "maturity", "subsystem", "source_id", "group"):
            if part.get(name) == "":
                part.pop(name, None)
    for name in ("equipment", "stowed", "face_properties", "materials", "groups", "joints"):
        if not model.get(name):
            model.pop(name, None)
    _drop_unset_group_and_joint_fields(model)
    for item in model.get("equipment", []):
        _drop_unset_equipment_fields(item)
    for name in ("face_properties", "materials"):
        if name in model:
            model[name] = [_compact(entry) for entry in model[name]]
    for name in ("mass_budget", "launcher", "material_library"):
        if model.get(name) is None:
            model.pop(name, None)
        else:
            model[name] = _compact(model[name])


def _drop_unset_group_and_joint_fields(model: dict) -> None:
    """A group's empty parent, and a joint's default carried parts, groups,
    stowed angle and solar array (slice S13), left out."""
    for group in model.get("groups", []):
        if group.get("parent") == "":
            group.pop("parent")
    for joint in model.get("joints", []):
        for name, unset in (("parts", []), ("groups", []), ("stowed_angle_deg", None), ("solar_array", "")):
            if joint.get(name) == unset:
                joint.pop(name)


def _drop_unset_equipment_fields(item: dict) -> None:
    """An equipment item of the model, saved without its unset fields."""
    item["mount"] = _compact(item["mount"])
    for name in ("maturity", "subsystem", "source_id"):
        if item.get(name) == "":
            item.pop(name)
    if item.get("thrust_n") is None:
        item.pop("thrust_n")


def _record(cls, data, where: str):
    """``cls(**data)``: ``data`` must be an object with only fields of
    ``cls`` and every field that has no default."""
    data = _fields_of(data, where)
    fields = [f for f in dataclasses.fields(cls) if f.init]
    names = {f.name for f in fields}
    unknown = [name for name in data if name not in names]
    if unknown:
        raise _StructureError(f"{where}: unexpected field {unknown[0]!r}, not one this version knows")
    missing = [f.name for f in fields if f.name not in data
               and f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING]
    if missing:
        raise _StructureError(f"{where}: missing field {missing[0]!r}")
    return cls(**data)


def _records(cls, data, where: str) -> list:
    """``data``, a list of objects, as records of ``cls``."""
    return [_record(cls, item, f"{where}[{index}]") for index, item in enumerate(_items(data, where))]


def _compact_dockings(records: list) -> None:
    """A docking's approach (schema 43) and the segment that carries its port (schema 44): written only when set."""
    for record in records:
        for key in ("approach", "port_1_segment"):
            if not record[key]:
                del record[key]


def _docking_records(data) -> list:
    """The scenario's dockings, each with its approach (schema 43) if it has one."""
    dockings = _records(DockingConfig, data, "dockings")
    for index, item in enumerate(dockings):
        if item.approach is not None:
            item.approach = _record(ApproachConfig, item.approach, f"dockings[{index}].approach")
    return dockings


#: The spacecraft's optional single records, as (field, class).
_SPACECRAFT_RECORDS: tuple[tuple[str, type], ...] = (
    ("power", PowerConfig), ("rf_link", RFLinkConfig), ("comms_pointing", CommsPointingConfig),
    ("station_keeping", StationKeepingConfig), ("geo_station_keeping", GeoStationKeepingConfig),
    ("libration_station_keeping", LibrationStationKeepingConfig),
    ("phasing_keeping", PhasingKeepingConfig), ("optical_navigation", OpticalNavigationConfig),
    ("landmark_navigation", LandmarkNavigationConfig), ("constant_thrust", ConstantThrustConfig),
    ("momentum_dumping", MomentumDumpingConfig),
    ("magnetic_momentum_management", MagneticMomentumManagementConfig),
    ("detumble", DetumbleConfig),
    ("navigation_error", NavigationErrorConfig), ("control_design", ControlDesignConfig),
    ("fuel_tank", FuelTankConfig),
    ("propellant_budget", PropellantBudgetConfig),
)


_TYPE_HINTS: dict[type, list[tuple[str, Any]]] = {}  # each field of a dataclass with its declared type
_PLAIN_TYPES = (str, float, int, bool)  # a value of exactly its declared one of these fits


def _describe(value) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true/false"
    if isinstance(value, (int, float)):
        return "a number"
    if isinstance(value, str):
        return "text"
    if isinstance(value, (list, tuple)):
        return "a list"
    if isinstance(value, dict):
        return "an object"
    return type(value).__name__


def _type_problem(value, annotation) -> str | None:
    """Why ``value`` (as read from JSON) does not fit ``annotation``, or None.
    Only the shapes JSON can get wrong are checked; anything else passes."""
    origin, args = typing.get_origin(annotation), typing.get_args(annotation)
    if annotation is typing.Any or annotation is object:
        return None
    if origin is typing.Union:
        if value is None and type(None) in args:
            return None
        problems = [_type_problem(value, a) for a in args if a is not type(None)]
        return None if any(p is None for p in problems) else problems[0]
    if annotation is float:
        ok = isinstance(value, (int, float)) and not isinstance(value, bool)
        return None if ok else f"expected a number, got {_describe(value)}"
    if annotation is int:
        ok = isinstance(value, int) and not isinstance(value, bool)
        return None if ok else f"expected a whole number, got {_describe(value)}"
    if annotation is bool:
        return None if isinstance(value, bool) else f"expected true or false, got {_describe(value)}"
    if annotation is str:
        return None if isinstance(value, str) else f"expected text, got {_describe(value)}"
    if annotation is list or origin is list:
        if not isinstance(value, (list, tuple)):
            return f"expected a list, got {_describe(value)}"
        for index, item in enumerate(value):
            problem = _type_problem(item, args[0]) if args else None
            if problem:
                return f"item {index}: {problem}"
        return None
    if annotation is tuple or origin is tuple:
        return None if isinstance(value, (list, tuple)) else f"expected a list, got {_describe(value)}"
    if annotation is dict or origin is dict:
        return None if isinstance(value, dict) else f"expected an object, got {_describe(value)}"
    if isinstance(annotation, type) and dataclasses.is_dataclass(annotation):
        return None if isinstance(value, annotation) else f"expected an object, got {_describe(value)}"
    return None


def _check_types(obj, path: str, errors: list[str]) -> None:
    """Every field of ``obj`` (a loaded dataclass) and of the dataclasses in
    it against its declared type, so a hand-edited file with, say, a list
    where a number belongs is refused naming the field, before validate()
    compares it with something."""
    hints = _TYPE_HINTS.get(type(obj))
    if hints is None:
        declared = typing.get_type_hints(type(obj), vars(sys.modules[type(obj).__module__]) | globals())
        hints = _TYPE_HINTS[type(obj)] = [(f.name, declared.get(f.name, typing.Any)) for f in dataclasses.fields(obj)]
    for name, annotation in hints:
        value = getattr(obj, name)
        if annotation in _PLAIN_TYPES and type(value) is annotation:
            continue
        where = f"{path}.{name}" if path else name
        problem = _type_problem(value, annotation)
        if problem:
            errors.append(f"{where}: {problem}")
            continue
        if dataclasses.is_dataclass(value):
            _check_types(value, where, errors)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                if dataclasses.is_dataclass(item):
                    _check_types(item, f"{where}[{index}]", errors)


class ScenarioJSONError(ScenarioValidationError):
    """The text is not valid JSON; ``line`` and ``column`` (from 1) say
    where, ``reason`` what is wrong there."""

    def __init__(self, message: str, line: int, column: int, reason: str) -> None:
        super().__init__(message)
        self.line, self.column, self.reason = line, column, reason


def new_scenario_id() -> str:
    """A fresh :attr:`Scenario.scenario_id`: 32 random hexadecimal digits
    (a UUID 4), so two files never get the same one by chance."""
    import uuid

    return uuid.uuid4().hex


def scenario_text(scenario: Scenario) -> str:
    """``scenario`` as :meth:`Scenario.save` writes it."""
    return json.dumps(scenario.to_dict(), indent=2) + "\n"


def parse_scenario_text(text: str, source: str, *, leave_out_models: bool = False) -> Scenario:
    """A scenario file's text, parsed, migrated and type-checked but NOT
    validated (``load_scenario`` validates it; the editor's JSON view loads
    it into the editor, which shows its problems). Raises
    :class:`ScenarioJSONError` for text that is not JSON, and
    :class:`ScenarioValidationError` for one that is not a scenario; both
    messages start with ``source``. ``leave_out_models``: each spacecraft's
    3D model is dropped after the migration, for a list that shows only
    what the scenario is (:func:`load_scenario_summary`, decision PERF-1)."""
    from . import migrations  # local import: avoids a cycle at module load time

    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ScenarioJSONError(f"{source}: not valid JSON ({exc})", exc.lineno, exc.colno, exc.msg) from exc
    except RecursionError as exc:  # valid JSON the parser cannot read: a refusal, not a traceback (audit R5)
        raise ScenarioValidationError(f"{source}: not a scenario file (nested more deeply than can be read)") from exc
    except ValueError as exc:  # Python's 4300-digit limit on integers
        raise ScenarioValidationError(f"{source}: not a scenario file (a number with more digits than can be read: "
                                      f"{sys.get_int_max_str_digits()} at most)") from exc

    if not isinstance(raw, dict) or "schema_version" not in raw:
        raise ScenarioValidationError(f"{source}: missing required top-level 'schema_version' field")

    try:
        raw = migrations.migrate(raw)
        if leave_out_models:
            for spacecraft in raw.get("spacecraft") or []:
                if isinstance(spacecraft, dict):
                    spacecraft.pop("model", None)
        scenario = Scenario.from_dict(raw)
    except ScenarioValidationError:
        raise
    except (TypeError, KeyError, ValueError, AttributeError) as exc:
        raise ScenarioValidationError(f"{source}: malformed scenario structure ({exc})") from exc
    errors: list[str] = []
    _check_types(scenario, "", errors)
    if errors:
        raise ScenarioValidationError(f"{source}: " + "; ".join(errors[:10]))
    return scenario


def _read_scenario_file(path: Path) -> str:
    """The text of the scenario file ``path``, read at most
    ``MAX_SCENARIO_FILE_BYTES`` deep; a refusal naming the file when it
    cannot be read, is too large or is not UTF-8."""
    try:
        with path.open("rb") as stream:  # bounded: a 50 MB file, or /dev/zero, is refused, not read (audit R9)
            data = stream.read(MAX_SCENARIO_FILE_BYTES + 1)
        if len(data) > MAX_SCENARIO_FILE_BYTES:
            text = f"{path}: larger than {MAX_SCENARIO_FILE_BYTES // 1_000_000} MB: not a scenario file"
            raise ScenarioValidationError(text, finding=Finding(
                text, "schema.file_size_max", actual=f"more than {MAX_SCENARIO_FILE_BYTES} bytes",
                limit=f"{MAX_SCENARIO_FILE_BYTES} bytes"))
        text = data.decode("utf-8")  # as save() writes it, on every platform
    except OSError as exc:
        # Covers a missing file, a directory given by mistake, a
        # permissions error, etc. -- all "can't read this path" failures,
        # not just the literal FileNotFoundError case.
        raise ScenarioValidationError(f"{path}: could not read file ({exc.strerror or exc})") from exc
    except UnicodeDecodeError as exc:
        raise ScenarioValidationError(f"{path}: not a scenario file (not UTF-8 text: {exc.reason})") from exc
    return text


def load_scenario_summary(path: str | Path) -> Scenario:
    """The scenario file ``path`` for a list that shows what it is (Home's
    template cards: name, description, mode, spacecraft, orbit): read,
    migrated and type-checked like :func:`load_scenario`, but without the
    spacecraft's 3D models and NOT validated. Opening a scenario still
    goes through :func:`load_scenario`, which checks the whole model. A
    detailed model made the 54 templates 17 MB, and Home took 0.8 s to
    read them all in full (decision PERF-1)."""
    path = Path(path)
    return parse_scenario_text(_read_scenario_file(path), str(path), leave_out_models=True)


def load_scenario(path: str | Path) -> Scenario:
    """Load, migrate (if needed), and validate a scenario file. Raises
    :class:`ScenarioValidationError` with a specific message on anything
    malformed -- never returns a partially-populated or silently-defaulted
    :class:`Scenario`.
    """
    path = Path(path)
    scenario = parse_scenario_text(_read_scenario_file(path), str(path))
    from ..config import files as config_files  # local import: config is a sibling package

    config_files.attach(scenario, path.resolve().parent)
    scenario._base_dir = path.resolve().parent  # not saved: where its model's relative mesh paths are read from
    try:
        scenario.validate()
    except ScenarioValidationError:
        raise
    except (TypeError, KeyError, ValueError, AttributeError, OverflowError) as exc:
        # A wrong-typed value inside a free-form block (e.g. a device's params) that the type check above
        # cannot see: still a refusal naming the file, never a traceback.
        raise ScenarioValidationError(f"{path}: malformed value ({exc})") from exc
    return scenario
