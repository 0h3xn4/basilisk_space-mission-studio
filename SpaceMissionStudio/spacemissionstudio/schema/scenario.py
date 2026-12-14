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
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, UTC
from pathlib import Path
import typing
from typing import Any

from ..engine.findings import Finding
from .epochs import parse_epoch_utc
from . import budgets as budgets_schema
from . import operations as operations_schema
from . import thermal as thermal_schema
from .budgets import BudgetsConfig
from .budgets import PointingConfig, SourcedValue  # noqa: F401 -- the section's type hints resolve in this module's namespace
from .thermal import ThermalConfig
from .tle_format import TLEError, check_lines
from .command import Command, command_dict, report_before_propagate_errors, runs_sequence

CURRENT_SCHEMA_VERSION = 10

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

ORBIT_IC_TYPES = ("classical_elements", "cartesian", "tle")

# classical_elements only: which anomaly field the user supplied (they're
# not interchangeable inputs -- mean anomaly needs Kepler's equation solved
# to get true anomaly, see engine.service._orbit_ic_to_rv).
ANOMALY_TYPES = ("true", "mean")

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
SUPPORTED_SENSOR_KINDS = ("star_tracker", "imu", "coarse_sun_sensor", "magnetometer", "thermal")
SUPPORTED_ACTUATOR_KINDS = ("reaction_wheel", "thruster", "magnetic_torque_rod")

# The only maxMomentum values [N*m*s] simIncludeRW.rwFactory accepts for
# these named wheels; any other value, or none, makes rwFactory.create()
# call exit(1) and take the whole app down with it.
NAMED_RW_MAX_MOMENTUM_OPTIONS = {
    "Honeywell_HR12": (12.0, 25.0, 50.0),
    "Honeywell_HR14": (25.0, 50.0, 75.0),
    "Honeywell_HR16": (50.0, 75.0, 100.0),
}

# Every wheel and thruster type simIncludeRW.rwFactory /
# simIncludeThruster.thrusterFactory build (Basilisk 2.12.0, the methods of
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


def reaction_wheel_param_errors(where: str, params: dict) -> list:
    """What would make ``rwFactory.create()`` exit for these params."""
    errors = []
    rw_type = params.get("rw_type", "custom")
    if rw_type not in RW_TYPES:
        errors.append(f"{where}: params['rw_type'] {rw_type!r} must be one of {RW_TYPES}")
    errors += _factory_param_errors(where, params, _RW_NUMBER_KWARGS, _RW_POSITIVE_KWARGS, _RW_BOOL_KWARGS)
    if "RWModel" in params and not (isinstance(params["RWModel"], int) and not isinstance(params["RWModel"], bool)):
        errors.append(f"{where}: params['RWModel'] must be an integer")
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
SUPPORTED_FSW_MODES = ("inertial3D", "hillPoint", "velocityPoint", "sunSafePoint", "locationPointing")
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
                         "propellant_mass_kg", "center_of_mass_b_m")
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
# The atmosphere models a density scale applies to (decision MC-37): it scales the density each model
# gives, so it applies to every model a run with drag can use. A model not listed here is refused.
DENSITY_SCALE_ATMOSPHERE_MODELS = ("nrlmsise00", "exponential", "tabular")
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


class ScenarioValidationError(ValueError):
    """Raised by :meth:`Scenario.validate` (and the dataclass ``__post_init__``
    hooks it calls) with a specific, actionable message -- never a silent
    NaN or a bare ``KeyError``/``TypeError`` from malformed input, per the
    "clear error messages" requirement this project is built around.

    ``finding`` is the message as an :class:`engine.findings.Finding` when
    the check names its rule (a limit of the scenario file, Phase 5a), else
    None; :func:`problem_text` gives whichever there is.
    """

    def __init__(self, *args, finding: Finding | None = None):
        super().__init__(*args)
        self.finding = finding


def problem_text(exc: ScenarioValidationError) -> str:
    """The error's message, as its Finding when it has a rule."""
    finding = getattr(exc, "finding", None)
    return finding if finding is not None else str(exc)


def _require(condition: bool, message: str, rule_id: str | None = None, actual: str | None = None,
             limit: str | None = None) -> None:
    """Raise ``message`` unless ``condition``. With ``rule_id`` (or a
    ``message`` that is already a Finding) the error carries its rule."""
    if not condition:
        finding = Finding(message, rule_id, actual, limit) if rule_id else (
            message if isinstance(message, Finding) else None)
        raise ScenarioValidationError(str(message), finding=finding)


def _prefixed(prefix: str, message: str) -> str:
    """``f"{prefix}: {message}"``, keeping the rule of a Finding."""
    text = f"{prefix}: {message}"
    if isinstance(message, Finding):
        return Finding(text, message.rule_id, message.actual, message.limit)
    return text


def _is_finite_number(value) -> bool:
    """True for a finite int or float (not a bool)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


# Spacecraft, station, sensor and actuator names become file names (CSV, OEM,
# OPM, events, Monte Carlo archives) and the first parts of "<spacecraft>.<field>"
# series names. A name must not be able to leave the output folder or split a
# series name: no path separators or other characters Windows refuses in file
# names, no '.', no control characters, no leading/trailing spaces, and not a
# name Windows reserves for devices (audit H3).
_NAME_FORBIDDEN = set('/\\:*?"<>|.')
# A name and the longest series after it stay far inside a file name's 255
# characters: a 300-character name ran the whole simulation, then failed
# to write ("File name too long", audit R8).
MAX_NAME_CHARS = 64
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def name_error(what: str, name) -> str | None:
    """Why ``name`` cannot name a ``what`` (a spacecraft, ground station,
    sensor or actuator), or None when it can."""
    if not isinstance(name, str) or not name:
        return f"{what} name must not be empty"
    bad = sorted({ch for ch in name if ch in _NAME_FORBIDDEN or ord(ch) < 32 or ord(ch) == 127})
    if bad:
        shown = ", ".join(repr(ch) for ch in bad)
        return (f"{what} name {name!r} contains {shown}: names become file names, so they cannot contain "
                "/ \\ : * ? \" < > | . or control characters")
    if len(name) > MAX_NAME_CHARS:
        return Finding(f"{what} name {name[:20]!r}... is {len(name)} characters: names become file names, "
                       f"so at most {MAX_NAME_CHARS}", "schema.name_length", actual=f"{len(name)} characters",
                       limit=f"{MAX_NAME_CHARS} characters")
    if name != name.strip():
        return f"{what} name {name!r} must not start or end with a space"
    if name.upper() in _WINDOWS_RESERVED:
        return f"{what} name {name!r} is a name Windows reserves for devices; choose another"
    return None


def _is_direction_vector(values) -> bool:
    """True for a 3-element ``[x, y, z]`` of finite numbers that is not the
    zero vector -- what every body-frame axis/direction field here needs.
    A zero or non-finite vector used to pass validation and only fail
    mid-run, once Basilisk normalized it into a NaN attitude/thrust axis.
    """
    try:
        components = [float(v) for v in values]
    except (TypeError, ValueError):
        return False
    return (len(components) == 3 and all(math.isfinite(v) for v in components)
            and math.sqrt(sum(v * v for v in components)) > 1e-12)


@dataclass
class OrbitIC:
    """One spacecraft's orbit initial condition, in exactly one of three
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

    def validate(self) -> None:
        _require(self.type in ORBIT_IC_TYPES,
                  f"orbit.type {self.type!r} must be one of {ORBIT_IC_TYPES}")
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


# PhasingKeepingConfig.control_law values: the drift-orbit controller
# (engine.orbit_maintenance) or one of Basilisk's formationFlying laws
# (engine.formation_control).
PHASING_CONTROL_LAWS = ("drift_orbit", "mean_oe", "hill_pd")


@dataclass
class PhasingKeepingConfig:
    """Constellation-wide phasing maintenance: holds this (follower)
    spacecraft's along-track separation from a ``chief_spacecraft`` at a
    target value via a drift-orbit maneuver (a temporary semi-major-axis
    offset, natural drift, then a restoring burn) --
    ``engine.orbit_maintenance.PhasingKeepingController``, ported from
    ``../missionAnalysis``'s controller of the same name. Built for
    exactly the constellations ``engine.constellation`` generates (a set
    of co-planar, same-altitude satellites), but works for any two
    spacecraft sharing an orbital plane and altitude.

    Requires ``station_keeping`` to ALSO be set on this same spacecraft:
    phasing and altitude-keeping share ONE physical thruster and
    propellant tank (this config deliberately has no
    ``thrust_n``/``isp_s``/``propellant_kg`` fields of its own --
    ``engine.service`` reads those from ``station_keeping`` instead, so
    there is no way for the two to accidentally disagree about the same
    hardware), with altitude-keeping taking priority whenever both want to
    fire on the same tick -- see the controller's own docstring for why.

    On a phasing follower, that ``station_keeping`` block holds altitude
    RELATIVE TO THE CHIEF, not to its own ``target_altitude_km``: it
    mirrors the chief's reboosts, and its ``deadband_km`` is how far below
    the chief's (smoothed) altitude it may fall before a safety reboost.
    Reboosting the two spacecraft independently was a real bug: one lone
    reboost leaves a km-scale semi-major-axis mismatch, which drifts the
    formation apart by degrees per day (see
    ``engine.orbit_maintenance.StationKeepingController``'s
    "Formation-follower mode" docstring). Give the chief its own
    ``station_keeping`` to hold the formation's altitude.

    ``target_separation_km`` is one or more along-track distances [km]
    ahead of the chief; with more than one entry, the target steps through
    them every ``reconfiguration_interval_days`` (holding at the last one
    once the list is exhausted) -- e.g. ``[1000, 500, 100]`` with
    ``reconfiguration_interval_days=90`` tightens the formation baseline
    roughly every 3 months. A single entry holds that separation for the
    whole mission. The remaining fields are maneuver-tuning knobs with
    reasonable ported defaults (``../missionAnalysis/mission_config.py``)
    -- widen ``tolerance_fraction``/``restore_tolerance_fraction`` for
    fewer, larger corrections, or narrow them for tighter formation
    -keeping at the cost of more frequent burns; there is no single
    "correct" answer, it depends on the mission's own ops concept.

    Caveat found by a real crash investigation: give this spacecraft's
    (and its ``chief_spacecraft``'s) orbit a small, deliberate, NONZERO
    ``eccentricity`` (e.g. ``0.001``) rather than exactly ``0.0``.
    ``engine.orbit_maintenance.PhasingKeepingController`` measures each
    spacecraft's along-track phase via ``orbitalMotion.rv2elem()``, which
    only trusts its stable near-circular formula below ``e < 1e-11`` --
    a genuinely circular scenario's real, propagated eccentricity (from
    third-body gravity, or this very controller's own commanded thrust)
    can easily drift just above that extremely tight threshold, at which
    point ``rv2elem()`` silently falls back to a formula that is
    numerically meaningless that close to zero eccentricity, feeding a
    garbage phasing error into this controller. See
    ``SpaceMissionStudio/HISTORY.md``'s "Template '05' crash" writeups for the
    full investigation (bundled template ``05_formation_flying_phasing``
    hit exactly this and was fixed the same way).
    """

    chief_spacecraft: str
    target_separation_km: list  # [km] one or more along-track distances ahead of the chief
    reconfiguration_interval_days: float = 90.0  # [day] only matters if target_separation_km has >1 entry
    tolerance_fraction: float = 0.10  # [-] trigger threshold, as a fraction of the current target separation
    restore_tolerance_fraction: float = 0.02  # [-] "close enough, stop drifting" threshold, same units
    # 3 days: a 50 km repositioning at ~550 km LEO costs ~0.13 m/s; the
    # delta-V of a correction scales roughly as 1 / window (21 days, the
    # old default, took three weeks to close any error).
    correction_window_days: float = 3.0  # [day] target time to null a fresh phasing error
    max_drift_days: float = 90.0  # [day] safety cap on the drift coast phase
    max_delta_semi_major_axis_km: float = 3.0  # [km] safety clamp on the drift-orbit SMA offset
    # Which flight-software law holds the separation (PHASING_CONTROL_LAWS;
    # engine.formation_control). "drift_orbit" is the controller described
    # above; "mean_oe" and "hill_pd" run Basilisk's own formationFlying
    # modules (meanOEFeedback, hillFrameRelativeControl) unmodified, their
    # force limited to this spacecraft's station_keeping thruster. The
    # tolerance, window and drift fields above apply to "drift_orbit" only.
    control_law: str = "drift_orbit"  # one of PHASING_CONTROL_LAWS: drift_orbit, mean_oe, hill_pd
    # meanOEFeedback outputs a force, so its K is this per-kilogram gain
    # times the follower's mass at the start of the run.
    mean_oe_gain: float = 2500.0  # [m^2/s^3] "mean_oe": diagonal of K per kg of spacecraft
    hill_position_gain: float = 2.0e-6  # [1/s^2] "hill_pd": diagonal of K
    hill_velocity_gain: float = 2.0e-3  # [1/s] "hill_pd": diagonal of P

    def validate(self, spacecraft_name: str) -> None:
        _require(bool(self.chief_spacecraft),
                  f"{spacecraft_name}: phasing_keeping.chief_spacecraft must not be empty")
        _require(self.chief_spacecraft != spacecraft_name,
                  f"{spacecraft_name}: phasing_keeping.chief_spacecraft cannot be the spacecraft itself")
        _require(len(self.target_separation_km) >= 1,
                  f"{spacecraft_name}: phasing_keeping.target_separation_km needs at least one entry")
        _require(all(d > 0 for d in self.target_separation_km),
                  f"{spacecraft_name}: phasing_keeping.target_separation_km entries must all be > 0")
        _require(self.reconfiguration_interval_days >= 0,
                  f"{spacecraft_name}: phasing_keeping.reconfiguration_interval_days must be >= 0")
        _require(0.0 < self.tolerance_fraction,
                  f"{spacecraft_name}: phasing_keeping.tolerance_fraction must be > 0")
        _require(0.0 < self.restore_tolerance_fraction,
                  f"{spacecraft_name}: phasing_keeping.restore_tolerance_fraction must be > 0")
        _require(self.correction_window_days > 0,
                  f"{spacecraft_name}: phasing_keeping.correction_window_days must be > 0")
        _require(self.max_drift_days > 0,
                  f"{spacecraft_name}: phasing_keeping.max_drift_days must be > 0")
        _require(self.max_delta_semi_major_axis_km > 0,
                  f"{spacecraft_name}: phasing_keeping.max_delta_semi_major_axis_km must be > 0")
        _require(self.control_law in PHASING_CONTROL_LAWS,
                  f"{spacecraft_name}: phasing_keeping.control_law {self.control_law!r} must be one of "
                  f"{PHASING_CONTROL_LAWS}")
        for field_name in ("mean_oe_gain", "hill_position_gain", "hill_velocity_gain"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and math.isfinite(value) and value > 0,
                      f"{spacecraft_name}: phasing_keeping.{field_name} must be a finite number > 0")


# RoeFormationConfig.control_law values (engine.roe_formation).
ROE_CONTROL_LAWS = ("impulsive", "continuous")
# The chief's largest eccentricity for ROE formations: the impulsive
# guidance (engine.roe) is the near-circular one.
ROE_MAX_CHIEF_ECCENTRICITY = 0.01  # [-]


@dataclass
class RoeTargetConfig:
    """One ROE target of a :class:`RoeFormationConfig`: from
    ``start_day`` (days after the epoch) on, the follower holds
    ``roe_m``, the six quasi-nonsingular relative orbital elements times
    the chief's semi-major axis (``engine.roe``)."""

    start_day: float = 0.0  # [day] from the epoch
    # [m] a*(da, dlambda, dex, dey, dix, diy): relative semi-major axis,
    # mean longitude, eccentricity vector, inclination vector
    roe_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0])


@dataclass
class RoeFormationConfig:
    """Formation flying in relative orbital elements (ROE): this
    (follower) spacecraft holds, or moves between, ROE targets relative to
    ``chief_spacecraft`` (``engine.roe`` for the math,
    ``engine.roe_formation`` for the controllers).

    ``targets`` is a schedule: each entry's ROE apply from its
    ``start_day`` on (the first at day 0); one entry holds that formation,
    more reconfigure it, e.g. an approach from 2 km behind to a passively
    safe helix.

    ``control_law``:

    * ``"impulsive"``: the tool's own guidance. When the mean ROE leave
      ``tolerance_m``, it plans along-track burns (relative semi-major
      axis, eccentricity vector and, for small errors, the mean longitude
      too), a cross-track burn (inclination vector), and for larger
      along-track errors a drift planned with the J2 state transition
      matrix, and fires them as short arcs at sunlit planned arguments of
      latitude. With ``differential_drag`` it estimates how fast drag
      changes the relative semi-major axis, over the last
      ``drag_estimate_window_days``, and sets that axis so the mean
      longitude swings evenly about its target between corrections.
    * ``"continuous"``: Basilisk's ``meanOEFeedback`` (Lyapunov feedback on
      mean equinoctial elements), its target the ROE target turned into
      element differences, refreshed every ``target_refresh_s``.

    Both fire the follower's ``station_keeping`` thruster and use its tank,
    as phasing keeping does; that controller stops holding altitude on its
    own (the ROE controller holds the relative semi-major axis). Needs a
    near-circular chief around Earth with J2 in the dynamics.
    """

    chief_spacecraft: str
    targets: list  # RoeTargetConfig, start_day increasing from 0
    control_law: str = "impulsive"  # one of ROE_CONTROL_LAWS
    # [m] "impulsive": how far each part of the mean ROE may stray before
    # a correction: a*|d(da)|, a*|d(dlambda)|, a*|d(de)|, a*|d(di)|
    tolerance_m: list = field(default_factory=lambda: [2.0, 20.0, 10.0, 10.0])
    correction_window_days: float = 1.0  # [day] "impulsive": time to bring the mean longitude back by drifting
    max_drift_m: float = 100.0  # [m] "impulsive": largest a*|da| held while drifting
    # [-] "impulsive": a burn longer than this fraction of an orbit is split
    # over several orbits, so it stays close to an impulse
    max_burn_fraction_of_orbit: float = 0.1
    # "impulsive": estimate the steady decay of the relative semi-major
    # axis that differential drag causes (from the measured mean ROE) and
    # plan the hold around it, once it is large enough to matter
    differential_drag: bool = True
    drag_estimate_window_days: float = 1.0  # [day] "impulsive": how far back the decay is fitted
    # [m^2/s^3] "continuous": diagonal of K per kg (as phasing_keeping.mean_oe_gain);
    # ten times phasing's default, which leaves metre-scale ROE errors growing
    continuous_gain: float = 25000.0
    target_refresh_s: float = 600.0  # [s] "continuous": how often the element target follows the chief's J2 drift

    def validate(self, spacecraft_name: str) -> None:
        prefix = f"{spacecraft_name}: roe_formation"
        _require(bool(self.chief_spacecraft), f"{prefix}.chief_spacecraft must not be empty")
        _require(self.chief_spacecraft != spacecraft_name,
                  f"{prefix}.chief_spacecraft cannot be the spacecraft itself")
        _require(self.control_law in ROE_CONTROL_LAWS,
                  f"{prefix}.control_law {self.control_law!r} must be one of {ROE_CONTROL_LAWS}")
        _require(isinstance(self.targets, list) and len(self.targets) >= 1,
                  f"{prefix}.targets needs at least one entry")
        previous = None
        for index, target in enumerate(self.targets):
            _require(isinstance(target, RoeTargetConfig), f"{prefix}.targets[{index}] must be an ROE target")
            _require(isinstance(target.start_day, (int, float)) and math.isfinite(target.start_day),
                      f"{prefix}.targets[{index}].start_day must be a finite number")
            _require(_finite_vector(target.roe_m, 6),
                      f"{prefix}.targets[{index}].roe_m must be 6 finite numbers [m]")
            if previous is None:
                _require(target.start_day == 0.0, f"{prefix}.targets[0].start_day must be 0")
            else:
                _require(target.start_day > previous,
                          f"{prefix}.targets[{index}].start_day must be later than the one before")
            previous = target.start_day
        _require(_finite_vector(self.tolerance_m, 4) and all(t > 0 for t in self.tolerance_m),
                  f"{prefix}.tolerance_m must be 4 finite numbers > 0 [m]")
        _require(isinstance(self.differential_drag, bool), f"{prefix}.differential_drag must be true or false")
        for field_name in ("correction_window_days", "max_drift_m", "max_burn_fraction_of_orbit",
                           "drag_estimate_window_days", "continuous_gain", "target_refresh_s"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and math.isfinite(value) and value > 0,
                      f"{prefix}.{field_name} must be a finite number > 0")
        _require(self.max_burn_fraction_of_orbit <= 0.5,
                  f"{prefix}.max_burn_fraction_of_orbit must be at most 0.5")


@dataclass
class OpticalNavigationConfig:
    """Optical navigation from the central body's disk (``engine.opnav``
    for the camera geometry, ``engine.optical_navigation`` for the run).

    A camera on the spacecraft sees the central body; every
    ``measurement_interval_s`` the tool computes where the body's disk
    falls on the detector and how large it is, from the true geometry with
    Gaussian pixel noise (no image is rendered: the measurement an image
    processing step would report). Basilisk's ``pixelLineConverter`` turns
    it into a position and ``relativeODuKF`` (an unscented Kalman filter
    with two-body dynamics) estimates position and velocity relative to
    the body. The filter starts from the true state off by one draw of
    ``initial_position_sigma_m`` / ``initial_velocity_sigma_mps`` (seeded).

    The central body must be one the two Basilisk modules know: Earth,
    the Mars barycentre or the Jupiter barycentre, and the Sun must be in
    the run (for the phase angle). In an orbit-only run the camera points
    at the body perfectly; with attitude, the spacecraft's attitude and
    ``camera_mrp_cb`` point it (point the boresight with
    ``locationPointing`` at the central body).
    """

    field_of_view_deg: float = 40.0  # [deg] edge to edge along the image's y (line) axis
    resolution_px: list = field(default_factory=lambda: [512, 512])  # [px] width, height
    # [-] MRP of the camera frame (boresight +z) relative to the body frame
    camera_mrp_cb: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    measurement_interval_s: float = 60.0  # [s] one image this often
    center_noise_px: float = 0.5  # [px] 1 sigma on the disk centre, each axis
    radius_noise_px: float = 0.5  # [px] 1 sigma on the disk radius
    min_radius_px: float = 5.0  # [px] a smaller disk is not used
    max_phase_angle_deg: float = 90.0  # [deg] Sun-body-camera angle above which the image is not used
    initial_position_sigma_m: float = 1000.0  # [m] 1 sigma, each axis: the filter's start and its error
    initial_velocity_sigma_mps: float = 1.0  # [m/s] 1 sigma, each axis
    # [m] and [m/s] 1 sigma of the process noise the filter adds at each of its time updates
    process_noise_position_m: float = 0.1
    process_noise_velocity_mps: float = 1.0e-3
    seed: int = 1  # pixel noise and the initial error

    def validate(self, spacecraft_name: str) -> None:
        prefix = f"{spacecraft_name}: optical_navigation"
        for field_name in ("field_of_view_deg", "measurement_interval_s", "min_radius_px", "max_phase_angle_deg",
                           "initial_position_sigma_m", "initial_velocity_sigma_mps"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and value > 0, f"{prefix}.{field_name} must be a finite number > 0")
        for field_name in ("center_noise_px", "radius_noise_px", "process_noise_position_m",
                           "process_noise_velocity_mps"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and value >= 0, f"{prefix}.{field_name} must be a finite number >= 0")
        _require(self.field_of_view_deg < 180.0, f"{prefix}.field_of_view_deg must be under 180")
        _require(self.max_phase_angle_deg <= 180.0, f"{prefix}.max_phase_angle_deg must be at most 180")
        _require(isinstance(self.resolution_px, list) and len(self.resolution_px) == 2
                 and all(isinstance(n, int) and not isinstance(n, bool) and n >= 16 for n in self.resolution_px),
                 f"{prefix}.resolution_px must be two whole numbers of at least 16 [px]")
        _require(_finite_vector(self.camera_mrp_cb, 3), f"{prefix}.camera_mrp_cb must be 3 finite numbers")
        _require(isinstance(self.seed, int) and not isinstance(self.seed, bool) and self.seed >= 0,
                 f"{prefix}.seed must be a whole number >= 0")


@dataclass
class LandmarkNavigationConfig:
    """Navigation from surface landmarks around a small body
    (``engine.landmarks`` for the camera geometry and the filter,
    ``engine.landmark_navigation`` for the run).

    ``landmark_count`` landmarks are placed on facets of the body's shape
    model (area-weighted, seeded). Every ``measurement_interval_s``
    Basilisk's ``pinholeCamera`` reports the whole pixel of each landmark
    it sees (in front of the camera, facing it, on the detector, the Sun
    at least ``min_sun_elevation_deg`` above the landmark's horizon; it
    does not check whether other terrain hides one). The tool's extended
    Kalman filter estimates position and velocity relative to the body
    from them, predicting with the shape's own gravity; it starts from the
    true state off by one draw of the initial sigmas (seeded).

    Needs a small body with ``gravity.polyhedral_gravity`` as the central
    body and the Sun in the run. In an orbit-only run the camera points at
    the body's centre; with attitude, the spacecraft's attitude and
    ``camera_mrp_cb`` point it.
    """

    landmark_count: int = 100
    field_of_view_deg: float = 30.0  # [deg] edge to edge along the image's width (x)
    resolution_px: list = field(default_factory=lambda: [1024, 1024])  # [px] width, height
    # [-] MRP of the camera frame (boresight +z) relative to the body frame
    camera_mrp_cb: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    measurement_interval_s: float = 600.0  # [s] one image this often
    pixel_noise_px: float = 0.0  # [px] 1 sigma added to each pixel coordinate, on top of the rounding
    min_sun_elevation_deg: float = 10.0  # [deg] a landmark in lower light is not seen
    initial_position_sigma_m: float = 100.0  # [m] 1 sigma, each axis: the filter's start and its error
    initial_velocity_sigma_mps: float = 0.05  # [m/s] 1 sigma, each axis
    # [m/s^1.5] spectral density of the filter's white acceleration noise, each axis
    process_noise_mps2_per_sqrt_hz: float = 1.0e-8
    seed: int = 1  # landmark placement, pixel noise and the initial error

    def validate(self, spacecraft_name: str) -> None:
        prefix = f"{spacecraft_name}: landmark_navigation"
        _require(isinstance(self.landmark_count, int) and not isinstance(self.landmark_count, bool)
                 and 1 <= self.landmark_count <= 1000, f"{prefix}.landmark_count must be a whole number from 1 to 1000")
        for field_name in ("field_of_view_deg", "measurement_interval_s", "initial_position_sigma_m",
                           "initial_velocity_sigma_mps"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and value > 0, f"{prefix}.{field_name} must be a finite number > 0")
        for field_name in ("pixel_noise_px", "process_noise_mps2_per_sqrt_hz"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and value >= 0, f"{prefix}.{field_name} must be a finite number >= 0")
        _require(self.field_of_view_deg < 180.0, f"{prefix}.field_of_view_deg must be under 180")
        value = self.min_sun_elevation_deg
        _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                 and -90.0 <= value < 90.0, f"{prefix}.min_sun_elevation_deg must be from -90 to under 90")
        _require(isinstance(self.resolution_px, list) and len(self.resolution_px) == 2
                 and all(isinstance(n, int) and not isinstance(n, bool) and n >= 16 for n in self.resolution_px),
                 f"{prefix}.resolution_px must be two whole numbers of at least 16 [px]")
        _require(_finite_vector(self.camera_mrp_cb, 3), f"{prefix}.camera_mrp_cb must be 3 finite numbers")
        _require(isinstance(self.seed, int) and not isinstance(self.seed, bool) and self.seed >= 0,
                 f"{prefix}.seed must be a whole number >= 0")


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
    spacecraft's ``"magnetic_torque_rod"`` actuators -- Basilisk's
    ``mtbMomentumManagement``, a materially different strategy from
    :class:`MomentumDumpingConfig`'s thruster-based threshold-and-burst
    approach: rather than waiting for total momentum to cross a
    threshold and firing a discrete pulse, this continuously biases the
    commanded RW motor torque (sitting between ``rwMotorTorque`` and the
    RW hardware) so each wheel's speed is driven toward its own entry in
    ``wheel_speed_biases_rad_s``, using whatever magnetic torque the
    real geomagnetic field (Basilisk's WMM model) allows at the
    spacecraft's current position -- see ``examples/scenarioMtbMomentumManagement.py``,
    the real, shipped example this is built from.

    The two desaturation strategies are mutually exclusive alternatives
    (different actuator hardware, different control law) -- a spacecraft
    uses one or the other, never both.

    Requires BOTH ``"reaction_wheel"`` actuators AND
    ``"magnetic_torque_rod"`` actuators configured on this same
    spacecraft (mirroring :class:`MomentumDumpingConfig`'s own
    requirement), and ``gravity.central_body == "earth"`` (Basilisk's
    WMM magnetic field model is Earth-only, same restriction as a
    ``"magnetometer"`` sensor -- see ``engine.fsw``'s module docstring).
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
    those actuators are listed -- Basilisk's ``mtbMomentumManagement``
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

    @property
    def any_error(self) -> bool:
        return any(self.channel(prefix)[0] > 0.0 for prefix, _, _ in _NAV_CHANNELS)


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


# A spacecraft's 3D model (SpacecraftModelConfig): the shapes it is built
# from and the dimensions each takes, in the order forms show them. The
# geometry itself (meshes, mass properties, facets) is model3d's; these
# names live here so validation needs no numpy.
MODEL_SHAPE_DIMENSIONS = {
    "box": ("x", "y", "z"),
    "prism": ("width_across_flats", "height"),
    "cylinder": ("diameter", "height"),
    "cone": ("base_diameter", "height"),
    "sphere": ("diameter",),
    "panel": ("width", "length", "thickness"),
    "mesh": (),
}
MODEL_SHAPES = tuple(MODEL_SHAPE_DIMENSIONS)
# The face names a part can leave out of the surface model; "sides" stands
# for all side faces of a prism, cylinder or cone.
MODEL_SHAPE_FACES = {
    "box": ("+x", "-x", "+y", "-y", "+z", "-z"),
    "prism": ("+z", "-z", "sides"),
    "cylinder": ("+z", "-z", "sides"),
    "cone": ("-z", "sides"),
    "sphere": (),
    "panel": ("+z", "-z"),
    "mesh": (),
}
MODEL_DISTRIBUTIONS = ("solid", "shell")
MASS_PROPERTIES_SOURCES = ("computed", "typed", "imported")
MESH_UNITS = ("m", "mm", "cm", "in")
MESH_UP_AXES = ("z", "y")


def _finite_vector(values, length: int = 3) -> bool:
    return (isinstance(values, list) and len(values) == length
            and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values))


@dataclass
class ModelMeshConfig:
    """An imported ``.obj`` file that a model's ``mesh`` parts come from.
    ``.obj`` files carry no unit or up direction, so both are recorded."""

    path: str  # absolute, or relative to the scenario file
    sha256: str = ""  # [-] of the file when it was imported; "" when not recorded
    units: str = "m"  # one of MESH_UNITS
    up_axis: str = "z"  # one of MESH_UP_AXES: "y" for files exported Y-up

    def validate(self, where: str) -> None:
        _require(isinstance(self.path, str) and bool(self.path.strip()), f"{where}: path must not be empty")
        _require(self.sha256 == "" or (len(self.sha256) == 64 and all(c in "0123456789abcdef" for c in self.sha256)),
                 f"{where}: sha256 must be empty or 64 lowercase hex digits")
        _require(self.units in MESH_UNITS, f"{where}: units {self.units!r} must be one of {MESH_UNITS}")
        _require(self.up_axis in MESH_UP_AXES, f"{where}: up_axis {self.up_axis!r} must be one of {MESH_UP_AXES}")


@dataclass
class ModelPartConfig:
    """One part of a 3D model: a simple shape, or a group of an imported
    mesh, placed in the body frame and given a mass and surface properties.

    The part's local frame is turned by ``rotation_deg = [roll, pitch,
    yaw]`` (yaw about z, then pitch about the new y, then roll about the
    new x) and moved by ``position_b_m``. ``scale`` applies to mesh parts
    only, in the mesh's own axes, before the rotation.
    """

    name: str
    shape: str  # one of MODEL_SHAPES
    dimensions_m: dict = field(default_factory=dict)  # [m] the keys MODEL_SHAPE_DIMENSIONS gives for the shape
    sides: int = 8  # prism only: an octagon by default
    segments: int = 16  # cylinder, cone, sphere: sides they are drawn and faceted with
    mesh_index: int | None = None  # mesh parts: index into SpacecraftModelConfig.meshes
    mesh_group: str = ""  # mesh parts: the group (o/g name) in that file
    position_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m]
    rotation_deg: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [deg] roll, pitch, yaw (3-2-1)
    scale: list = field(default_factory=lambda: [1.0, 1.0, 1.0])  # [-] mesh parts only
    color: list = field(default_factory=lambda: [0.7, 0.7, 0.7])  # [-] RGB, each 0..1
    visible: bool = True
    mass_kg: float = 0.0  # [kg]
    distribution: str = "solid"  # "solid": through the volume; "shell": over the surface
    counts_toward_mass: bool = True  # False for a part whose mass is modelled elsewhere (a flexible array)
    in_surface_model: bool = True  # its outer faces become drag/SRP facets
    excluded_faces: list = field(default_factory=list)  # names from MODEL_SHAPE_FACES left out of the facets
    drag_coeff: float = 2.2  # [-]
    specular_coeff: float = 0.3  # [-]
    diffuse_coeff: float = 0.1  # [-]
    # The analyses built on the model (written only when set): the part's
    # material (config.materials, or one of the model's own), its mass
    # maturity category and its subsystem, for the mass budget.
    material: str = ""
    maturity: str = ""
    subsystem: str = ""
    # Where the part was imported from (written only when set): the source
    # object's identifier, e.g. an IDM-CIC shape occurrence's fullId, which
    # a re-import matches on (the user manual, chapter 15, "A 3D model of the spacecraft").
    source_id: str = ""

    def validate(self, where: str, mesh_count: int) -> None:
        _require(name_error("part", self.name) is None, _prefixed(where, name_error("part", self.name)))
        where = f"{where}: part {self.name!r}"
        _require(self.shape in MODEL_SHAPES, f"{where}: shape {self.shape!r} must be one of {MODEL_SHAPES}")
        expected = set(MODEL_SHAPE_DIMENSIONS[self.shape])
        _require(set(self.dimensions_m) == expected,
                 f"{where}: a {self.shape} needs dimensions_m with exactly {sorted(expected)}, "
                 f"got {sorted(self.dimensions_m)}")
        for key, value in self.dimensions_m.items():
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and 0.0 < value <= 1000.0, f"{where}: dimensions_m[{key!r}] must be in (0, 1000] m")
        _require(isinstance(self.sides, int) and 3 <= self.sides <= 64, f"{where}: sides must be 3 to 64")
        _require(isinstance(self.segments, int) and 8 <= self.segments <= 256, f"{where}: segments must be 8 to 256")
        if self.shape == "mesh":
            _require(isinstance(self.mesh_index, int) and 0 <= self.mesh_index < mesh_count,
                     f"{where}: mesh_index must name one of the model's {mesh_count} mesh file(s)")
            _require(bool(self.mesh_group), f"{where}: mesh_group must name a group of the mesh file")
        _require(_finite_vector(self.position_b_m), f"{where}: position_b_m must be a finite [x, y, z] in m")
        _require(_finite_vector(self.rotation_deg), f"{where}: rotation_deg must be a finite [roll, pitch, yaw]")
        _require(_finite_vector(self.scale) and all(v != 0.0 for v in self.scale),
                 f"{where}: scale must be three finite, non-zero factors")
        _require(_finite_vector(self.color) and all(0.0 <= v <= 1.0 for v in self.color),
                 f"{where}: color must be [r, g, b], each 0 to 1")
        _require(isinstance(self.mass_kg, (int, float)) and math.isfinite(self.mass_kg)
                 and 0.0 <= self.mass_kg <= 1.0e6, f"{where}: mass_kg must be in [0, 1e6]")
        _require(self.distribution in MODEL_DISTRIBUTIONS,
                 f"{where}: distribution {self.distribution!r} must be one of {MODEL_DISTRIBUTIONS}")
        allowed = MODEL_SHAPE_FACES[self.shape]
        bad = [face for face in self.excluded_faces if face not in allowed]
        _require(not bad, f"{where}: excluded_faces {bad} are not faces of a {self.shape}"
                 + (f" (it has {list(allowed)})" if allowed else ""))
        _require(isinstance(self.drag_coeff, (int, float)) and 0.0 <= self.drag_coeff <= 10.0,
                 f"{where}: drag_coeff must be in [0, 10]")
        _require(0.0 <= self.specular_coeff <= 1.0 and 0.0 <= self.diffuse_coeff <= 1.0
                 and self.specular_coeff + self.diffuse_coeff <= 1.0,
                 f"{where}: specular_coeff and diffuse_coeff must each be in [0, 1] and sum to at most 1")
        for name in ("material", "maturity", "subsystem", "source_id"):
            _require(isinstance(getattr(self, name), str), f"{where}: {name} must be text")


@dataclass
class ModelMassPropertiesConfig:
    """Mass properties typed in, or imported from a file, instead of
    computed from the parts: about the center of mass, in body axes."""

    mass_kg: float  # [kg]
    center_of_mass_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] from body point B
    inertia_kg_m2: list = field(default_factory=lambda: [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0])  # about it
    source_file: str = ""  # imported: the file's name
    source_sha256: str = ""  # imported: its SHA-256
    # imported: the file's absolute path, so a later change of it is seen (Phase 8c); written only when set
    source_path: str = ""

    def validate(self, where: str) -> None:
        _require(isinstance(self.mass_kg, (int, float)) and math.isfinite(self.mass_kg)
                 and 0.0 < self.mass_kg <= 1.0e6, f"{where}: mass_kg must be in (0, 1e6]")
        _require(_finite_vector(self.center_of_mass_b_m), f"{where}: center_of_mass_b_m must be a finite [x, y, z]")
        _require(_finite_vector(self.inertia_kg_m2, 9), f"{where}: inertia_kg_m2 must be 9 finite numbers (3x3)")


# The analyses built on the 3D model (docs/developer/model-analyses-design.md):
# mounted equipment, the stowed configuration, materials and face properties,
# the mass budget, the launcher envelope. Every field is optional and written
# only when set (Scenario.to_dict), so a scenario without them saves as before.
EQUIPMENT_KINDS = ("camera", "antenna", "thruster", "star_tracker", "sun_sensor", "solar_cell", "radiator", "unit")
LAUNCHER_SHAPES = ("cylinder", "box", "profile")


def _optional_angle(value, low: float, high: float) -> bool:
    return value is None or (_is_finite_number(value) and low <= value <= high)


@dataclass
class MountConfig:
    """Where a piece of equipment sits on the 3D model: a position and a
    boresight, in the frame of ``part`` when set (it then moves with that
    part, e.g. to its stowed place) or else in the body frame.

    Each value left as None comes from the definition the mount belongs to
    (a thruster's ``r_B`` and ``tHat_B``, a sun sensor's ``nHat_B`` and
    ``fov_deg``, the RF antenna's boresight and beamwidth), so nothing is
    given twice (model-analyses decision D-03). Angles: the field of view
    is the full cone angle; the exclusions and the plume are half-angles.
    """

    part: str = ""
    position_m: list | None = None  # [m]
    boresight: list | None = None  # [-] unit vector (normalized when used)
    field_of_view_deg: float | None = None  # [deg] full cone angle
    exclusion_sun_deg: float | None = None  # [deg] half-angle about the boresight
    exclusion_earth_deg: float | None = None  # [deg] from the Earth's limb, atmosphere margin included
    exclusion_moon_deg: float | None = None  # [deg] from the Moon's limb
    earth_atmosphere_km: float | None = None  # [km] added to the Earth's radius for the limb
    plume_half_angle_deg: float | None = None  # [deg] thrusters: the plume cone, along -boresight

    def validate(self, where: str, part_names) -> None:
        _require(isinstance(self.part, str), f"{where}: mount.part must be a part name or empty")
        if self.part:
            _require(part_names is not None, f"{where}: mount.part {self.part!r} needs a 3D model")
            _require(self.part in part_names, f"{where}: mount.part {self.part!r} is not a part of the model")
        _require(self.position_m is None or _finite_vector(self.position_m),
                 f"{where}: mount.position_m must be a finite [x, y, z] in m")
        _require(self.boresight is None or _is_direction_vector(self.boresight),
                 f"{where}: mount.boresight must be a non-zero, finite [x, y, z]")
        _require(_optional_angle(self.field_of_view_deg, 0.0, 360.0) and self.field_of_view_deg != 0.0,
                 f"{where}: mount.field_of_view_deg must be in (0, 360] deg")
        for name in ("exclusion_sun_deg", "exclusion_earth_deg", "exclusion_moon_deg"):
            _require(_optional_angle(getattr(self, name), 0.0, 180.0), f"{where}: mount.{name} must be in [0, 180] deg")
        _require(self.earth_atmosphere_km is None
                 or (_is_finite_number(self.earth_atmosphere_km) and 0.0 <= self.earth_atmosphere_km <= 1000.0),
                 f"{where}: mount.earth_atmosphere_km must be in [0, 1000] km")
        _require(_optional_angle(self.plume_half_angle_deg, 0.0, 90.0) and self.plume_half_angle_deg != 0.0,
                 f"{where}: mount.plume_half_angle_deg must be in (0, 90] deg")


@dataclass
class MountedEquipmentConfig:
    """Equipment the scenario has no other definition for -- a payload
    camera, an orbit thruster's nozzle, a solar-cell panel, a radiator, a
    unit -- mounted on the model. ``mass_kg`` (point mass at the mount)
    counts in the model's computed mass properties and the mass budget;
    ``thrust_n`` is a thruster's force for the authority matrix."""

    name: str
    kind: str  # one of EQUIPMENT_KINDS
    mount: MountConfig = field(default_factory=MountConfig)
    mass_kg: float = 0.0  # [kg]
    maturity: str = ""  # the mass budget's maturity category; "" for none
    subsystem: str = ""  # the mass budget's grouping; "" for none
    thrust_n: float | None = None  # [N] thrusters only
    source_id: str = ""  # where it was imported from, as ModelPartConfig.source_id; written only when set

    def validate(self, where: str, part_names) -> None:
        _require(name_error("equipment", self.name) is None, _prefixed(where, name_error("equipment", self.name)))
        where = f"{where}: equipment {self.name!r}"
        _require(self.kind in EQUIPMENT_KINDS, f"{where}: kind {self.kind!r} must be one of {EQUIPMENT_KINDS}")
        _require(isinstance(self.mount, MountConfig), f"{where}: mount must be an object")
        self.mount.validate(where, part_names)
        _require(self.mount.position_m is not None, f"{where}: mount.position_m is needed")
        _require(self.mount.boresight is not None, f"{where}: mount.boresight is needed")
        _require(_is_finite_number(self.mass_kg) and 0.0 <= self.mass_kg <= 1.0e5,
                 f"{where}: mass_kg must be in [0, 1e5] kg")
        _require(isinstance(self.subsystem, str), f"{where}: subsystem must be text")
        _require(isinstance(self.source_id, str), f"{where}: source_id must be text")
        _require(self.thrust_n is None or (_is_finite_number(self.thrust_n) and 0.0 < self.thrust_n <= 1.0e5),
                 f"{where}: thrust_n must be in (0, 1e5] N")


@dataclass
class PartPoseConfig:
    """Where a part is in the stowed configuration (arrays and antennas
    folded): its position and rotation then, as ``ModelPartConfig`` gives
    them for the deployed one."""

    part: str
    position_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m]
    rotation_deg: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [deg] roll, pitch, yaw (3-2-1)

    def validate(self, where: str, part_names) -> None:
        _require(self.part in part_names, f"{where}: stowed pose names {self.part!r}, not a part of the model")
        _require(_finite_vector(self.position_b_m), f"{where}: stowed {self.part!r}: position_b_m must be finite")
        _require(_finite_vector(self.rotation_deg), f"{where}: stowed {self.part!r}: rotation_deg must be finite")


@dataclass
class FacePropertyConfig:
    """Surface properties of one face of a part, in place of the part's:
    ``face`` is a face group of the part's shape (``MODEL_SHAPE_FACES``:
    "+x", "sides", ...). Imported meshes take properties per part only
    (their face names change with the mesh, decision D-02)."""

    part: str
    face: str
    material: str = ""
    diffuse_coeff: float | None = None  # [-]
    specular_coeff: float | None = None  # [-]

    def validate(self, where: str, parts_by_name: dict, material_names) -> None:
        _require(self.part in parts_by_name, f"{where}: face property names {self.part!r}, not a part of the model")
        shape = parts_by_name[self.part].shape
        allowed = MODEL_SHAPE_FACES[shape]
        _require(self.face in allowed, f"{where}: face {self.face!r} is not a face of {self.part!r} (a {shape}"
                 + (f": {list(allowed)})" if allowed else ", which takes properties per part only)"))
        _require(self.material == "" or self.material in material_names,
                 f"{where}: material {self.material!r} is not in the library or the model's materials")
        for name in ("diffuse_coeff", "specular_coeff"):
            value = getattr(self, name)
            _require(value is None or (_is_finite_number(value) and 0.0 <= value <= 1.0),
                     f"{where}: {self.part}: {self.face}: {name} must be in [0, 1]")
        diffuse = parts_by_name[self.part].diffuse_coeff if self.diffuse_coeff is None else self.diffuse_coeff
        specular = parts_by_name[self.part].specular_coeff if self.specular_coeff is None else self.specular_coeff
        _require(diffuse + specular <= 1.0, f"{where}: {self.part}: {self.face}: diffuse and specular sum to more than 1")


#: The fields a material may have, with their units (config.materials holds the library).
MATERIAL_FIELDS = (("density_kg_m3", "[kg/m^3]"), ("melting_temperature_k", "[K]"), ("heat_of_fusion_j_kg", "[J/kg]"),
                   ("specific_heat_j_kg_k", "[J/(kg*K)]"), ("emissivity", "[-]"), ("solar_absorptance", "[-]"),
                   ("ao_erosion_yield_cm3_atom", "[cm^3/atom]"))


@dataclass
class MaterialConfig:
    """A material of the user's own, beside the library's
    (``config.materials``). Every value is optional; ``source`` says where
    the values come from."""

    name: str
    density_kg_m3: float | None = None  # [kg/m^3]
    melting_temperature_k: float | None = None  # [K]
    heat_of_fusion_j_kg: float | None = None  # [J/kg]
    specific_heat_j_kg_k: float | None = None  # [J/(kg*K)]
    emissivity: float | None = None  # [-]
    solar_absorptance: float | None = None  # [-]
    ao_erosion_yield_cm3_atom: float | None = None  # [cm^3/atom]
    source: str = ""

    def validate(self, where: str) -> None:
        _require(isinstance(self.name, str) and bool(self.name.strip()), f"{where}: a material needs a name")
        where = f"{where}: material {self.name!r}"
        for name, _unit in MATERIAL_FIELDS:
            value = getattr(self, name)
            _require(value is None or (_is_finite_number(value) and value >= 0.0), f"{where}: {name} must be >= 0")
        for name in ("emissivity", "solar_absorptance"):
            value = getattr(self, name)
            _require(value is None or value <= 1.0, f"{where}: {name} must be in [0, 1]")


@dataclass
class MassBudgetConfig:
    """The mass budget's settings: the margin policy whose maturity
    categories the parts carry (``config.materials.MASS_MARGIN_POLICIES``),
    a system margin in place of the policy's, and the limit to meet."""

    policy: str = ""  # "" for the default policy
    system_margin_percent: float | None = None  # [%] None: the policy's
    mass_limit_kg: float | None = None  # [kg]
    limit_source: str = ""  # where the limit comes from (a launcher's guide, a port's rating)

    def validate(self, where: str, policies) -> None:
        _require(self.policy == "" or self.policy in policies,
                 f"{where}: mass_budget.policy {self.policy!r} must be one of {sorted(policies)}")
        _require(self.system_margin_percent is None
                 or (_is_finite_number(self.system_margin_percent) and 0.0 <= self.system_margin_percent <= 100.0),
                 f"{where}: mass_budget.system_margin_percent must be in [0, 100]")
        _require(self.mass_limit_kg is None or (_is_finite_number(self.mass_limit_kg) and self.mass_limit_kg > 0.0),
                 f"{where}: mass_budget.mass_limit_kg must be > 0")


@dataclass
class LauncherConfig:
    """The launcher's envelope the stowed spacecraft must fit, and its mass
    and centre-of-mass limits. ``envelope`` names one of the sourced
    envelopes (``analyses.envelopes``) or is "custom": then ``shape`` with
    its dimensions -- a ``cylinder`` (``diameter_m``, ``height_m``), a
    ``box`` (``width_m``, ``depth_m``, ``height_m``) or an axisymmetric
    ``profile`` of ``[height_m, radius_m]`` points. The envelope stands on
    the separation plane through ``origin_b_m``, its axis along ``axis_b``
    (the box's width along ``width_axis_b``)."""

    envelope: str = "custom"
    shape: str = "cylinder"  # one of LAUNCHER_SHAPES
    diameter_m: float | None = None  # [m]
    height_m: float | None = None  # [m]
    width_m: float | None = None  # [m]
    depth_m: float | None = None  # [m]
    profile: list = field(default_factory=list)  # [[height_m, radius_m], ...] rising heights
    origin_b_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [m] the separation plane's centre
    axis_b: list = field(default_factory=lambda: [0.0, 0.0, 1.0])  # [-] up the envelope, from the separation plane
    width_axis_b: list = field(default_factory=lambda: [1.0, 0.0, 0.0])  # [-] box only
    mass_limit_kg: float | None = None  # [kg]
    com_height_limit_m: float | None = None  # [m] above the separation plane
    com_lateral_limit_m: float | None = None  # [m] from the envelope's axis
    source: str = ""  # where the limits come from

    def validate(self, where: str, envelopes) -> None:
        where = f"{where}: launcher"
        _require(self.envelope == "custom" or self.envelope in envelopes,
                 f"{where}: envelope {self.envelope!r} must be \"custom\" or one of {sorted(envelopes)}")
        _require(_finite_vector(self.origin_b_m), f"{where}: origin_b_m must be a finite [x, y, z] in m")
        _require(_is_direction_vector(self.axis_b), f"{where}: axis_b must be a non-zero, finite [x, y, z]")
        if self.envelope == "custom":
            _require(self.shape in LAUNCHER_SHAPES, f"{where}: shape {self.shape!r} must be one of {LAUNCHER_SHAPES}")
            needs = {"cylinder": ("diameter_m", "height_m"), "box": ("width_m", "depth_m", "height_m"),
                     "profile": ()}[self.shape]
            for name in needs:
                value = getattr(self, name)
                _require(_is_finite_number(value) and 0.0 < value <= 100.0, f"{where}: a {self.shape} needs {name} "
                         "in (0, 100] m")
            if self.shape == "box":
                _require(_is_direction_vector(self.width_axis_b), f"{where}: width_axis_b must be a non-zero vector")
            if self.shape == "profile":
                points = self.profile
                _require(isinstance(points, list) and len(points) >= 2
                         and all(_finite_vector(p, 2) and p[1] >= 0.0 for p in points),
                         f"{where}: profile needs at least two [height_m, radius_m] points, radii >= 0")
                heights = [p[0] for p in points]
                _require(all(b > a for a, b in zip(heights, heights[1:])) and heights[0] >= 0.0,
                         f"{where}: profile heights must start at or above 0 m and rise")
        for name in ("mass_limit_kg", "com_height_limit_m", "com_lateral_limit_m"):
            value = getattr(self, name)
            _require(value is None or (_is_finite_number(value) and value > 0.0), f"{where}: {name} must be > 0")


@dataclass
class ObserverSiteConfig:
    """A place on the Earth the spacecraft's brightness is computed from,
    beside the ground stations."""

    name: str
    latitude_deg: float  # [deg] geodetic
    longitude_deg: float  # [deg] east
    altitude_m: float = 0.0  # [m] above the WGS-84 ellipsoid
    min_elevation_deg: float = 10.0  # [deg] above the horizon

    def validate(self, where: str) -> None:
        _require(name_error("observer site", self.name) is None,
                 _prefixed(where, name_error("observer site", self.name)))
        where = f"{where}: observer site {self.name!r}"
        _require(_is_finite_number(self.latitude_deg) and -90.0 <= self.latitude_deg <= 90.0,
                 f"{where}: latitude_deg must be in [-90, 90]")
        _require(_is_finite_number(self.longitude_deg) and -180.0 <= self.longitude_deg <= 360.0,
                 f"{where}: longitude_deg must be in [-180, 360]")
        _require(_is_finite_number(self.altitude_m) and -500.0 <= self.altitude_m <= 1.0e4,
                 f"{where}: altitude_m must be in [-500, 1e4] m")
        _require(_is_finite_number(self.min_elevation_deg) and 0.0 <= self.min_elevation_deg < 90.0,
                 f"{where}: min_elevation_deg must be in [0, 90) deg")


#: The analyses of a run (``ModelAnalysesConfig``'s switches): each follows the attitude.
MODEL_RUN_ANALYSES = ("sensor_blinding", "antenna_obstruction", "disturbance_torques", "array_shading",
                      "surface_exposure", "brightness")


@dataclass
class ModelAnalysesConfig:
    """Which analyses of a run use the 3D model and the mounted equipment
    (each off by default), and their inputs. With none of this, a run
    records and computes nothing new (decision D-01)."""

    sensor_blinding: bool = False  # Sun, Earth and Moon in the sensors' exclusion cones
    antenna_obstruction: bool = False  # parts between the antenna and the ground station during passes
    disturbance_torques: bool = False  # aero, SRP, gravity gradient and magnetic torques, recorded in the run
    residual_dipole_a_m2: list = field(default_factory=lambda: [0.0, 0.0, 0.0])  # [A*m^2] body frame
    array_shading: bool = False  # solar-cell panels shaded by other parts
    surface_exposure: bool = False  # atomic oxygen fluence and sun hours per face
    brightness: bool = False  # visual magnitude from the ground stations and observer sites
    observers: list = field(default_factory=list)  # list[ObserverSiteConfig]
    samples: int = 256  # [-] ray samples per face or cone

    def validate(self, where: str) -> None:
        where = f"{where}: model_analyses"
        _require(_finite_vector(self.residual_dipole_a_m2) and all(abs(v) <= 1.0e4 for v in self.residual_dipole_a_m2),
                 f"{where}: residual_dipole_a_m2 must be three finite values within 1e4 A*m^2")
        _require(isinstance(self.samples, int) and not isinstance(self.samples, bool) and 16 <= self.samples <= 65536,
                 f"{where}: samples must be an integer from 16 to 65536")
        names = [site.name for site in self.observers]
        _require(len(names) == len(set(names)), f"{where}: observer site names must be unique")
        for site in self.observers:
            site.validate(where)


@dataclass
class SpacecraftModelConfig:
    """A spacecraft's 3D model (see ``spacemissionstudio.model3d``): parts
    built from simple shapes or imported ``.obj`` groups. Applying it
    (``model3d.model.apply``) writes what it derives into the spacecraft's
    own fields -- ``dry_mass_kg``, ``center_of_mass_b_m``, ``inertia_kg_m2``
    and ``facets`` -- which are what the simulation reads; the model is
    kept so it can be edited again."""

    parts: list = field(default_factory=list)  # list[ModelPartConfig]
    meshes: list = field(default_factory=list)  # list[ModelMeshConfig]
    mass_properties_source: str = "computed"  # one of MASS_PROPERTIES_SOURCES
    mass_properties: ModelMassPropertiesConfig | None = None  # for "typed" and "imported"
    apply_mass_properties: bool = True
    apply_facets: bool = True
    # The analyses built on the model (docs/developer/model-analyses-design.md),
    # each written only when set.
    equipment: list = field(default_factory=list)  # list[MountedEquipmentConfig]
    stowed: list = field(default_factory=list)  # list[PartPoseConfig]: the stowed configuration
    face_properties: list = field(default_factory=list)  # list[FacePropertyConfig]
    materials: list = field(default_factory=list)  # list[MaterialConfig]: the model's own
    mass_budget: MassBudgetConfig | None = None
    launcher: LauncherConfig | None = None

    def material_names(self) -> set:
        """The materials a part or face may name: the library's and the
        model's own."""
        from ..config import materials as library

        return set(library.MATERIALS) | {m.name for m in self.materials}

    def validate(self, spacecraft_name: str) -> None:
        where = f"{spacecraft_name}: model"
        _require(bool(self.parts), f"{where} needs at least one part")
        names = [part.name for part in self.parts]
        _require(len(names) == len(set(names)), f"{where}: part names must be unique, got {names}")
        for k, mesh in enumerate(self.meshes):
            mesh.validate(f"{where}: meshes[{k}]")
        for part in self.parts:
            part.validate(where, len(self.meshes))
        self._validate_analyses(where, names)
        _require(self.mass_properties_source in MASS_PROPERTIES_SOURCES,
                 f"{where}: mass_properties_source {self.mass_properties_source!r} must be one of "
                 f"{MASS_PROPERTIES_SOURCES}")
        if self.mass_properties_source != "computed":
            _require(self.mass_properties is not None,
                     f"{where}: mass_properties_source {self.mass_properties_source!r} needs mass_properties")
        if self.mass_properties is not None:
            self.mass_properties.validate(f"{where}: mass_properties")

    def _validate_analyses(self, where: str, names: list) -> None:
        from ..config import envelopes as envelope_library
        from ..config import materials as library

        own = [m.name for m in self.materials]
        _require(len(own) == len(set(own)), f"{where}: material names must be unique, got {own}")
        for material in self.materials:
            material.validate(where)
        material_names = self.material_names()
        parts = {part.name: part for part in self.parts}
        policy = library.mass_policy(self.mass_budget.policy if self.mass_budget is not None else "") \
            if library.MASS_MARGIN_POLICIES else library.MassMarginPolicy("", "no policy", "")
        for part in self.parts:
            _require(part.material == "" or part.material in material_names,
                     f"{where}: part {part.name!r}: material {part.material!r} is not in the library or the "
                     "model's materials")
            _require(part.maturity == "" or part.maturity in policy.categories,
                     f"{where}: part {part.name!r}: maturity {part.maturity!r} must be one of "
                     f"{list(policy.categories)} ({policy.name})")
        equipment = [item.name for item in self.equipment]
        _require(len(equipment) == len(set(equipment)), f"{where}: equipment names must be unique, got {equipment}")
        for item in self.equipment:
            item.validate(where, names)
            _require(item.maturity == "" or item.maturity in policy.categories,
                     f"{where}: equipment {item.name!r}: maturity {item.maturity!r} must be one of "
                     f"{list(policy.categories)}")
        sources = [item.source_id for item in self.parts + self.equipment if item.source_id]
        _require(len(sources) == len(set(sources)), f"{where}: a source_id names one part or equipment item only")
        posed = [pose.part for pose in self.stowed]
        _require(len(posed) == len(set(posed)), f"{where}: a part has at most one stowed pose")
        for pose in self.stowed:
            pose.validate(where, names)
        faces = [(fp.part, fp.face) for fp in self.face_properties]
        _require(len(faces) == len(set(faces)), f"{where}: a face has at most one face property")
        for face in self.face_properties:
            face.validate(where, parts, material_names)
        if self.mass_budget is not None:
            self.mass_budget.validate(where, library.MASS_MARGIN_POLICIES)
        if self.launcher is not None:
            self.launcher.validate(where, envelope_library.ENVELOPES)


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

    power: PowerConfig | None = None
    rf_link: RFLinkConfig | None = None
    comms_pointing: CommsPointingConfig | None = None
    data_handling: DataHandlingConfig | None = None
    solar_arrays: list = field(default_factory=list)  # SolarArrayConfig: flexible, hinged arrays
    station_keeping: StationKeepingConfig | None = None
    geo_station_keeping: GeoStationKeepingConfig | None = None
    phasing_keeping: PhasingKeepingConfig | None = None
    roe_formation: RoeFormationConfig | None = None  # formation in relative orbital elements
    optical_navigation: OpticalNavigationConfig | None = None  # camera navigation from the central body's disk
    landmark_navigation: LandmarkNavigationConfig | None = None  # camera navigation from a small body's landmarks
    constant_thrust: ConstantThrustConfig | None = None
    momentum_dumping: MomentumDumpingConfig | None = None
    magnetic_momentum_management: MagneticMomentumManagementConfig | None = None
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
        if self.model is not None:
            self.model.validate(self.name)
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
                nHat_B = sensor.params.get("nHat_B")
                _require(nHat_B is not None and _is_direction_vector(nHat_B),
                          f"{self.name}: thermal sensor {sensor.name!r} needs params['nHat_B'] "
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
                          f"{self.name}: thermal sensor {sensor.name!r} needs params['area_m2'] in "
                          "(0, 1000] -- if your intended value is outside this range, check for a units "
                          "mixup (e.g. cm^2 instead of m^2)")
                mass_kg = sensor.params.get("mass_kg")
                if mass_kg is not None:
                    _require(0.0 < mass_kg <= 10000.0,
                              f"{self.name}: thermal sensor {sensor.name!r} params['mass_kg'] must be in "
                              "(0, 10000] if set -- if your intended value is outside this range, check "
                              "for a units mixup (e.g. g instead of kg)")
                absorptivity = sensor.params.get("absorptivity")
                _require(absorptivity is not None and 0.0 < absorptivity <= 1.0,
                          f"{self.name}: thermal sensor {sensor.name!r} needs params['absorptivity'] in (0, 1]")
                emissivity = sensor.params.get("emissivity")
                _require(emissivity is not None and 0.0 < emissivity <= 1.0,
                          f"{self.name}: thermal sensor {sensor.name!r} needs params['emissivity'] in (0, 1]")
                measurement_fault_mode = sensor.params.get("measurement_fault_mode", "none")
                _THERMAL_FAULT_MODES = ("none", "stuck_current", "stuck_value", "spiking")
                _require(measurement_fault_mode in _THERMAL_FAULT_MODES,
                          f"{self.name}: thermal sensor {sensor.name!r} has an unrecognized "
                          f"params['measurement_fault_mode'] {measurement_fault_mode!r} -- must be one of "
                          f"{_THERMAL_FAULT_MODES}")

        if self.geo_station_keeping is not None:
            self.geo_station_keeping.validate(self.name)
            _require(self.station_keeping is None and self.phasing_keeping is None,
                      f"{self.name}: geo_station_keeping replaces station_keeping and phasing_keeping -- "
                      "set only one of them")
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
        if "magnetic_torque_rod" in actuator_kinds_present:
            _require(self.magnetic_momentum_management is not None,
                      f"{self.name}: 'magnetic_torque_rod' actuators need magnetic_momentum_management set "
                      "(no other role for them is simulated); set it, or remove the magnetic_torque_rod "
                      "actuator(s)")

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
#: Basilisk's support data (engine.gravity_field).
GRAVITY_FIELDS = {"earth": ("GGM03S", 180), "mars barycenter": ("GGM2B", 80)}
MAX_GRAVITY_DEGREE = max(degree for _name, degree in GRAVITY_FIELDS.values())
SUPPORTED_SPACE_WEATHER_SOURCES = ("bundled", "local_file")
SUPPORTED_FORECAST_PERCENTILES = (95.0, 50.0, 5.0)  # [%] MSFC's published columns


# The atmosphere models a run with drag can use (SpaceWeatherConfig.atmosphere_model), and the published
# profiles "tabular" interpolates (atmosphere_table; engine.atmosphere_tables has their sources and ranges).
ATMOSPHERE_MODELS = ("nrlmsise00", "exponential", "tabular")
ATMOSPHERE_TABLES = ("us_standard_1976", "earthgram_2016_nominal", "nrlmsise00_nominal")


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
    There is no Jacchia-Roberts model in Basilisk at all, so that specific
    option genuinely cannot be offered here.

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
    atmosphere_model: str = "nrlmsise00"  # "nrlmsise00" | "exponential" | "tabular"
    # The profile "tabular" interpolates (ATMOSPHERE_TABLES); written only
    # with "tabular": a scenario without it saves, and hashes, as before.
    atmosphere_table: str = "us_standard_1976"
    # [%] which of MSFC's predicted percentiles drives the days past the
    # observations: 95 conservative (ESA AD10 Sec. 5.9, operations), 50
    # nominal (AD10, end of life), 5 low
    forecast_percentile: float = 50.0
    msfc_file_path: str | None = None  # your own MSFC prediction table; None = the one shipped with the app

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

    def validate(self) -> None:
        _require(self.quantity in DISPERSION_QUANTITIES,
                  f"dispersion.quantity {self.quantity!r} must be one of {DISPERSION_QUANTITIES}")
        if self.quantity in ATMOSPHERE_DISPERSION_QUANTITIES:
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


def usable_thread_count(requested: int) -> int:
    """Processes a Monte Carlo batch runs in: ``requested``, but at most
    one per CPU (audit R4: more only compete for the same cores)."""
    return max(1, min(requested, os.cpu_count() or 1))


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
    exercised by the test suite against Basilisk 2.12.0; the default stays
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
# this whole project is built around.
SUPPORTED_INTEGRATORS = ("euler", "rk2", "rkf45", "rkf78")


@dataclass
class SimSettings:
    duration_days: float = 1.0
    dynamics_task_rate_s: float = 10.0
    integrator: str = "rkf78"  # see SUPPORTED_INTEGRATORS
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
        _require(self.integrator in SUPPORTED_INTEGRATORS,
                  f"sim_settings.integrator {self.integrator!r} must be one of {SUPPORTED_INTEGRATORS}")
        _require(isinstance(self.seed, int) and not isinstance(self.seed, bool) and 0 <= self.seed < 2 ** 31,
                  "sim_settings.seed must be a whole number from 0 to 2147483647")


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


#: ValueMark.state values (the transparency plan, Phase 5b).
VALUE_MARK_STATES = ("computed", "overridden")

_PATH_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def resolve_value_path(scenario, path: str) -> tuple:
    """``(record, field)`` of the scenario value ``path`` names, such as
    ``"sim_settings.duration_days"`` or
    ``"spacecraft[sat-1].orbit.inclination_deg"``: dotted field names, a
    list item in brackets by its ``name`` (or its index for a list of
    unnamed records). Names cannot hold a ".", so a key ends at the first
    "]" that is followed by "." or ends the path. Raises ValueError, saying
    why, when ``path`` names no field of a record."""
    if not isinstance(path, str) or not path:
        raise ValueError("the path is empty")
    record, position, parts = scenario, 0, []
    while True:
        match = _PATH_NAME.match(path, position)
        if match is None:
            raise ValueError(f"{path!r} is not a path of field names")
        name, position = match.group(0), match.end()
        if not dataclasses.is_dataclass(record) or name not in {f.name for f in dataclasses.fields(record)
                                                                 if f.init}:
            raise ValueError(f"{'.'.join(parts) or 'the scenario'} has no field {name!r}")
        parts.append(name)
        if position == len(path):
            return record, name
        value = getattr(record, name)
        if path[position] == "[":
            end = path.find("].", position)
            end = end if end != -1 else (len(path) - 1 if path.endswith("]") else -1)
            if end == -1 or not isinstance(value, list):
                raise ValueError(f"{'.'.join(parts)} is not a list with an item {path[position:]!r}")
            key = path[position + 1:end]
            named = [item for item in value if getattr(item, "name", None) == key]
            if named:
                value = named[0]
            elif key.isdigit() and int(key) < len(value):
                value = value[int(key)]
            else:
                raise ValueError(f"{'.'.join(parts)} has no item {key!r}")
            position = end + 1
            if position == len(path):
                raise ValueError(f"{path!r} names a list item, not a field")
        if path[position] != ".":
            raise ValueError(f"{path!r} is not a path of field names")
        record, position = value, position + 1


@dataclass
class ValueMark:
    """A value of the scenario that SpaceMissionStudio computed or
    suggested (the transparency plan, Phase 5b).

    ``state`` "computed": the field was filled with ``value`` by
    ``source`` (the Sun-synchronous inclination, a wizard's value, a
    catalog preset), and is shown as computed until it is edited.
    "overridden": the scenario's value replaces ``value`` on purpose, for
    ``reason`` (required). ``author`` and ``time_utc`` say who marked it
    and when, if known. ``path`` is :func:`resolve_value_path`'s."""

    path: str
    state: str
    value: float  # the value computed or suggested, in the field's own unit
    source: str  # what computed or suggested it
    reason: str = ""  # why the scenario's value replaces it: required when overridden
    author: str = ""
    time_utc: str = ""  # ISO 8601 UTC

    def validate(self, scenario, index: int) -> None:
        where = f"value_marks[{index}]"
        _require(isinstance(self.path, str) and bool(self.path), f"{where}.path must name a value")
        where = f"{where} ({self.path})"
        try:
            record, name = resolve_value_path(scenario, self.path)
        except ValueError as exc:
            raise ScenarioValidationError(f"{where}: {exc}") from None
        _require(_is_finite_number(getattr(record, name)),
                 f"{where}: the scenario's value is {getattr(record, name)!r}, not a number -- set it, or remove "
                 "the mark")
        _require(self.state in VALUE_MARK_STATES, f"{where}.state must be one of {VALUE_MARK_STATES}")
        _require(_is_finite_number(self.value), f"{where}.value must be a finite number")
        _require(isinstance(self.source, str) and bool(self.source.strip()),
                 f"{where}.source must say what computed the value")
        for key in ("reason", "author", "time_utc"):
            _require(isinstance(getattr(self, key), str), f"{where}.{key} must be text")
        _require(self.state != "overridden" or bool(self.reason.strip()),
                 f"{where}: an overridden value needs a reason")
        if self.time_utc:
            try:
                datetime.fromisoformat(self.time_utc)
            except ValueError:
                raise ScenarioValidationError(f"{where}.time_utc {self.time_utc!r} is not an ISO 8601 time") from None


def named_value_path(scenario, path: str) -> str:
    """``path`` as a form tags it (list items by index:
    ``spacecraft[0].orbit.inclination_deg``, gui.field_paths) as the value
    marks and the change history name it (items by their ``name``:
    ``spacecraft[sat-1].orbit.inclination_deg``). An item without a name,
    and a list of numbers, keep the index. "" when ``path`` does not
    resolve in ``scenario``."""
    value, out = scenario, ""
    for key, index in re.findall(r"([^.\[\]]+)|\[(\d+)\]", path or ""):
        if key:
            value = value.get(key) if isinstance(value, dict) else getattr(value, key, None)
            out = f"{out}.{key}" if out else key
            continue
        if not isinstance(value, list) or int(index) >= len(value):
            return ""
        value = value[int(index)]
        name = getattr(value, "name", None)
        out += f"[{name}]" if isinstance(name, str) and name else f"[{index}]"
    return out


def number_fields(record, prefix: str = "") -> dict:
    """``{path: number}`` of every finite number in ``record`` (a dataclass),
    by field names: a list item by its ``name`` or index, a dictionary
    entry by its key, as text ("dry_mass_kg", "inertia_kg_m2[0]",
    "sensors[st-1].params.noise_arcsec"). For comparing values, not for
    :func:`resolve_value_path`."""
    found = {}

    def walk(value, path):
        if _is_finite_number(value):
            found[path] = value
        elif dataclasses.is_dataclass(value) and not isinstance(value, type):
            for f in dataclasses.fields(value):
                if f.init:
                    walk(getattr(value, f.name), f"{path}.{f.name}" if path else f.name)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                key = getattr(item, "name", None) or index
                walk(item, f"{path}[{key}]")
        elif isinstance(value, dict):
            for key, item in value.items():
                walk(item, f"{path}.{key}")

    walk(record, prefix)
    return found


# What an import record says was read from a file, and the formats (Phase 8c).
IMPORT_TARGETS = ("orbit", "model", "devices", "power", "budgets")
IMPORT_FORMATS = ("ccsds_opm", "ccsds_omm", "idm_cic")
#: The formats each target is read from.
IMPORT_TARGET_FORMATS = {"orbit": ("ccsds_opm", "ccsds_omm"), "model": ("idm_cic",), "devices": ("idm_cic",),
                         "power": ("idm_cic",), "budgets": ("idm_cic",)}
IMPORT_SOURCE_STATES = ("unchanged", "changed", "missing")


@dataclass
class ImportRecord:
    """A spacecraft's values read from a file (``spacemissionstudio
    ccsds-import`` and ``idm-import``; the transparency plan, Phase 8c):
    what was set (``target``: its orbit, or its 3D model), from which file
    (``source``, its absolute path then) in which format, the file's
    SHA-256 then, and every number set and text as it was read
    (:func:`imported_values`), so a later change of the file, or of the
    values, is seen. ``details`` (written only when set) says how the file
    was read: for a model, its version and the configuration used."""

    spacecraft: str
    target: str  # one of IMPORT_TARGETS
    format: str  # one of IMPORT_FORMATS
    source: str
    sha256: str
    values: dict = field(default_factory=dict)  # {path: number or text}, as imported
    time_utc: str = ""
    author: str = ""
    details: dict = field(default_factory=dict)  # {name: text}

    def validate(self, scenario, index: int) -> None:
        where = f"imports[{index}]"
        _require(isinstance(self.spacecraft, str) and any(sc.name == self.spacecraft for sc in scenario.spacecraft),
                 f"{where}.spacecraft {self.spacecraft!r} is not one of this scenario's spacecraft")
        _require(self.target in IMPORT_TARGETS, f"{where}.target must be one of {IMPORT_TARGETS}")
        _require(self.format in IMPORT_FORMATS, f"{where}.format must be one of {IMPORT_FORMATS}")
        _require(self.target not in IMPORT_TARGET_FORMATS or self.format in IMPORT_TARGET_FORMATS[self.target],
                 f"{where}: a {self.target} is not read from {self.format}")
        _require(isinstance(self.source, str) and bool(self.source.strip()), f"{where}.source must name the file")
        _require(isinstance(self.sha256, str) and len(self.sha256) == 64
                 and all(c in "0123456789abcdef" for c in self.sha256),
                 f"{where}.sha256 must be 64 lowercase hex digits")
        _require(isinstance(self.values, dict) and all(isinstance(k, str) and (_is_finite_number(v) or
                                                                               isinstance(v, str))
                                                       for k, v in self.values.items()),
                 f"{where}.values must map field paths to finite numbers or text")
        for key in ("time_utc", "author"):
            _require(isinstance(getattr(self, key), str), f"{where}.{key} must be text")
        _require(isinstance(self.details, dict) and all(isinstance(k, str) and isinstance(v, str)
                                                        for k, v in self.details.items()),
                 f"{where}.details must map names to text")


def imported_values(config, target: str) -> dict:
    """The numbers of ``config``'s ``target`` (its orbit, or the imported
    items of its 3D model: :func:`model_import_values`), as an
    :class:`ImportRecord` keeps them."""
    if target == "model":
        return model_import_values(config.model) if config.model is not None else {}
    if target == "devices":  # the sensors and actuators an IDM-CIC import found (idm_devices)
        from ..idm_devices import device_import_values

        return device_import_values(config)
    if target == "power":  # the power budget values an IDM-CIC import set (idm_import.apply_power)
        return power_import_values(config)
    if target == "budgets":  # the equipment list and system modes an IDM-CIC import made (idm_import.apply_budgets)
        return budgets_schema.import_values(config)
    if target != "orbit":
        raise ValueError(f"no import target {target!r}")
    if config.orbit is None:
        return {}
    found = number_fields(config.orbit, "orbit")
    for f in dataclasses.fields(config.orbit):  # and its text: the orbit's type, a TLE's lines
        value = getattr(config.orbit, f.name)
        if isinstance(value, str) and value:
            found[f"orbit.{f.name}"] = value
    return found


def power_import_values(config, fields=None) -> dict:
    """``{"power.<field>": value}`` of spacecraft ``config``'s power budget
    (only ``fields`` when given), a list field by index: what an import
    record of its power budget keeps and is compared with."""
    power = getattr(config, "power", None)
    if power is None:
        return {}
    found = {}
    for name in (fields if fields is not None else [f.name for f in dataclasses.fields(power) if f.init]):
        value = getattr(power, name)
        if isinstance(value, list):
            found.update({f"power.{name}[{k}]": v for k, v in enumerate(value)})
        else:
            found[f"power.{name}"] = value
    return found


def model_import_values(model) -> dict:
    """The values of a 3D model's imported items (those with a
    ``source_id``), keyed by that identifier rather than by name, so a
    renamed part keeps its record: ``model.parts[<source_id>].mass_kg``,
    its ``position_b_m``, ``rotation_deg``, ``dimensions_m`` and
    ``distribution``; an equipment item's ``mass_kg`` and
    ``mount.position_m``; and a part's stowed pose
    (``model.stowed[<source_id>]...``)."""
    found = {}
    source_of = {}
    for part in model.parts:
        if not part.source_id:
            continue
        source_of[part.name] = part.source_id
        where = f"model.parts[{part.source_id}]"
        found[f"{where}.shape"] = part.shape
        found[f"{where}.distribution"] = part.distribution
        found[f"{where}.mass_kg"] = part.mass_kg
        for k, value in enumerate(part.position_b_m):
            found[f"{where}.position_b_m[{k}]"] = value
        for k, value in enumerate(part.rotation_deg):
            found[f"{where}.rotation_deg[{k}]"] = value
        for key, value in part.dimensions_m.items():
            found[f"{where}.dimensions_m.{key}"] = value
        if part.shape == "mesh":
            found[f"{where}.mesh_group"] = part.mesh_group
    for item in model.equipment:
        if not item.source_id:
            continue
        where = f"model.equipment[{item.source_id}]"
        found[f"{where}.mass_kg"] = item.mass_kg
        for k, value in enumerate(item.mount.position_m or []):
            found[f"{where}.mount.position_m[{k}]"] = value
    for pose in model.stowed:
        if pose.part in source_of:
            where = f"model.stowed[{source_of[pose.part]}]"
            for k, value in enumerate(pose.position_b_m):
                found[f"{where}.position_b_m[{k}]"] = value
            for k, value in enumerate(pose.rotation_deg):
                found[f"{where}.rotation_deg[{k}]"] = value
    return found


def file_state(path: str, sha256: str) -> str:
    """"unchanged", "changed" or "missing": the file at ``path`` against
    the SHA-256 it had when it was imported."""
    import hashlib

    try:
        with Path(path).expanduser().open("rb") as stream:
            digest = hashlib.sha256()
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
    except OSError:
        return "missing"
    return "unchanged" if digest.hexdigest() == sha256 else "changed"


def import_status(scenario, record: ImportRecord) -> dict:
    """``{"source": state, "kept": n, "changed": [(path, imported, now or
    None)]}``: the file now (:func:`file_state`) and the values as they are
    now against those imported."""
    config = next((sc for sc in scenario.spacecraft if sc.name == record.spacecraft), None)
    now = imported_values(config, record.target) if config is not None else {}
    changed = [(path, value, now.get(path)) for path, value in record.values.items() if now.get(path) != value]
    return {"source": file_state(record.source, record.sha256), "kept": len(record.values) - len(changed),
            "changed": changed}


def put_import(scenario, record: ImportRecord) -> None:
    """``record`` in place of an earlier one of the same spacecraft and target."""
    scenario.imports = [r for r in scenario.imports
                        if (r.spacecraft, r.target) != (record.spacecraft, record.target)] + [record]


def import_records(scenario) -> list[dict]:
    """Every value read from a file, with the file's state now, as the
    provenance records it: the import records, and each imported mass
    properties file (``ModelMassPropertiesConfig.source_path``)."""
    records = []
    for record in scenario.imports:
        status = import_status(scenario, record)
        records.append({"spacecraft": record.spacecraft, "target": record.target, "format": record.format,
                        "source": record.source, "sha256": record.sha256, "time_utc": record.time_utc,
                        "author": record.author, "source_now": status["source"], "values": len(record.values),
                        "kept": status["kept"],
                        "changed": [{"path": path, "imported": value, "now": now}
                                    for path, value, now in status["changed"]]})
    for sc in scenario.spacecraft:
        mass = sc.model.mass_properties if sc.model is not None else None
        if mass is not None and mass.source_path and mass.source_sha256:
            records.append({"spacecraft": sc.name, "target": "model.mass_properties", "format": "mass_properties",
                            "source": mass.source_path, "sha256": mass.source_sha256,
                            "source_now": file_state(mass.source_path, mass.source_sha256)})
    return records


@dataclass
class PresetRecord:
    """A spacecraft made from one of SpaceMissionStudio's presets
    (**New from template...**, engine.spacecraft_templates; the
    transparency plan, Phase 5b): the preset's name and every number it
    gave the spacecraft as added (:func:`number_fields`, its name and orbit
    left out: the orbit is set after), so a value still as the preset gave
    it can be told from one changed since, whatever later versions do to
    the preset."""

    spacecraft: str
    preset: str
    values: dict = field(default_factory=dict)  # {path: number}, as added
    time_utc: str = ""

    def validate(self, scenario, index: int) -> None:
        where = f"presets[{index}]"
        _require(isinstance(self.spacecraft, str) and any(sc.name == self.spacecraft for sc in scenario.spacecraft),
                 f"{where}.spacecraft {self.spacecraft!r} is not one of this scenario's spacecraft")
        _require(isinstance(self.preset, str) and bool(self.preset.strip()), f"{where}.preset must name the preset")
        _require(isinstance(self.values, dict) and all(isinstance(k, str) and _is_finite_number(v)
                                                       for k, v in self.values.items()),
                 f"{where}.values must map field paths to finite numbers")
        _require(isinstance(self.time_utc, str), f"{where}.time_utc must be text")


def preset_values(config) -> dict:
    """The numbers a preset gives ``config``, as :class:`PresetRecord`
    keeps them: its name and orbit left out."""
    return {path: value for path, value in number_fields(config).items()
            if not path.startswith("orbit.") and path != "orbit"}


def preset_status(scenario, record: PresetRecord) -> dict:
    """``{"kept": n, "changed": [(path, preset value, value now or None)]}``
    of the preset's values in the spacecraft as it is now; None once a
    field is gone (a device removed)."""
    config = next((sc for sc in scenario.spacecraft if sc.name == record.spacecraft), None)
    now = preset_values(config) if config is not None else {}
    changed = [(path, value, now.get(path)) for path, value in record.values.items() if now.get(path) != value]
    return {"kept": len(record.values) - len(changed), "changed": changed}


def preset_records(scenario) -> list[dict]:
    """Each preset record with its status, as the provenance records it."""
    records = []
    for record in scenario.presets:
        status = preset_status(scenario, record)
        records.append({"spacecraft": record.spacecraft, "preset": record.preset, "time_utc": record.time_utc,
                        "values": len(record.values), "kept": status["kept"],
                        "changed": [{"path": path, "preset": value, "now": now}
                                    for path, value, now in status["changed"]]})
    return records


def value_mark_status(scenario, mark: ValueMark) -> str:
    """"overridden"; "computed" while the scenario's value is the one
    computed (exactly: the field holds the number that was written); or
    "edited" once it differs, the mark then only recording what was
    computed."""
    if mark.state == "overridden":
        return "overridden"
    record, name = resolve_value_path(scenario, mark.path)
    return "computed" if getattr(record, name) == mark.value else "edited"


def put_value_marks(marks: list, new: list) -> list:
    """``marks`` with each of ``new`` in place of a mark of the same path."""
    paths = {mark.path for mark in new}
    return [mark for mark in marks if mark.path not in paths] + list(new)


def rename_in_value_marks(marks: list, collection: str, old_name: str, new_name: str) -> int:
    """Point the marks of ``collection[old_name]`` (``"spacecraft"`` or
    ``"ground_stations"``) at ``new_name``; returns how many changed."""
    old, new, renamed = f"{collection}[{old_name}].", f"{collection}[{new_name}].", 0
    for mark in marks:
        if mark.path.startswith(old):
            mark.path = new + mark.path[len(old):]
            renamed += 1
    return renamed


def live_value_marks(scenario, marks: list) -> list:
    """The ``marks`` that still name a number of ``scenario``: one whose
    spacecraft or station was removed, or whose field no longer holds a
    number (an orbit given another way), goes with what it marked."""
    live = []
    for mark in marks:
        try:
            record, name = resolve_value_path(scenario, mark.path)
        except ValueError:
            continue
        if _is_finite_number(getattr(record, name)):
            live.append(mark)
    return live


def value_mark_records(scenario) -> list[dict]:
    """Each mark with its status and the value the scenario uses, as the
    provenance records them."""
    from ..engine.value_consequences import consequences  # local: the engine imports this module

    records = []
    for mark in scenario.value_marks:
        record, name = resolve_value_path(scenario, mark.path)
        records.append({"path": mark.path, "status": value_mark_status(scenario, mark),
                        "value_used": getattr(record, name), "value": mark.value, "source": mark.source,
                        "reason": mark.reason, "author": mark.author, "time_utc": mark.time_utc,
                        "consequences": consequences(scenario, mark)})
    return records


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
                  f"scenario.epoch_utc: the planetary ephemeris (DE430) that gives {', '.join(others)} covers "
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
        flexible = [sc.name for sc in self.spacecraft if sc.solar_arrays]
        _require(not flexible or self.sim_settings.integrator in ("rkf45", "rkf78"),
                  f"{flexible[0] if flexible else ''}: flexible solar arrays need an adaptive integrator "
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
        # Same mirroring reasoning as needs_sun just above:
        # engine.fsw.attach_sensors() raises an FswError for a
        # "magnetometer" sensor the moment gravity.central_body != "earth"
        # (magneticFieldWMM is only wired up for Earth) -- but that's an
        # engine-layer check that only runs when a scenario is actually
        # simulated. Mirrored here so validation can't report a clean
        # bill of health for a scenario guaranteed to fail at run time.
        if self.gravity.central_body != "earth":
            for sc in self.spacecraft:
                # A TLE describes an Earth orbit (SGP4, TEME); around another
                # body it was accepted and misread (audit M13).
                _require(sc.orbit.type != "tle",
                          f"{sc.name}: a TLE orbit describes an Earth orbit, but gravity.central_body is "
                          f"{self.gravity.central_body!r} -- give the orbit as cartesian or classical elements")
                _require(not any(sensor.kind == "magnetometer" for sensor in sc.sensors),
                          f"{sc.name}: has a 'magnetometer' sensor, but gravity.central_body is "
                          f"{self.gravity.central_body!r}, not 'earth' -- magneticFieldWMM (the only "
                          "magnetic-field model this app wires up) is Earth-only. Remove the magnetometer "
                          "sensor, or set gravity.central_body to 'earth'")
                # Same Earth-only WMM restriction, same mirroring reasoning
                # -- engine.service.SimulationService.build() raises this
                # exact condition (central_body != "earth" ->
                # self._mag_field_model stays None) as a
                # SimulationServiceError at run time (see that module's
                # own "needs an Earth central body" message); mirrored
                # here, same as magnetic_momentum_management's own
                # docstring already said it SHOULD be (it previously
                # pointed at this exact gap as deferred-to-engine-layer).
                _require(sc.model_analyses is None or not sc.model_analyses.disturbance_torques
                          or not any(sc.model_analyses.residual_dipole_a_m2),
                          f"{sc.name}: model_analyses.residual_dipole_a_m2 needs the Earth's magnetic field (WMM), "
                          f"but gravity.central_body is {self.gravity.central_body!r} -- set the dipole to zero")
                _require(sc.magnetic_momentum_management is None,
                          f"{sc.name}: has magnetic_momentum_management configured, but gravity.central_body "
                          f"is {self.gravity.central_body!r}, not 'earth' -- magneticFieldWMM is Earth-only. "
                          "Remove magnetic_momentum_management, or set gravity.central_body to 'earth'")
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
            if dispersion.quantity in ATMOSPHERE_DISPERSION_QUANTITIES:
                self._validate_atmosphere_dispersion(dispersion)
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
        order_errors = report_before_propagate_errors(self.mission_sequence)
        _require(not order_errors, "; ".join(order_errors))
        self._validate_sequence_time()
        if self.operations is not None:
            _require(isinstance(self.operations, operations_schema.OperationsConfig), "operations must be an object")
            self.operations.validate(self)
        # local import: schema.references only imports schema.scenario
        # under TYPE_CHECKING (never at runtime), so this has no real
        # import cycle to avoid -- kept local anyway, matching
        # load_scenario()'s own "from . import migrations" precedent, so
        # a future change to that TYPE_CHECKING guard can't silently
        # create one here.
        from .references import _PLURAL, _command_references

        for ref in _command_references(self.mission_sequence, "mission_sequence"):
            known = names if ref.resource_kind == "spacecraft" else gs_names
            _require(ref.name in known,
                      f"{ref.path}: {ref.resource_kind} {ref.name!r} is not one of this scenario's "
                      f"{_PLURAL[ref.resource_kind]} {sorted(known)}")

    def _validate_atmosphere_dispersion(self, dispersion) -> None:
        """A dispersion of the atmosphere (decision MC-37): the run must have
        an atmosphere that drag reads, of a model the scale applies to, and
        the scenario at most one such dispersion. Refused, never ignored:
        otherwise the batch would draw a scale that changes nothing."""
        refusal = density_scale_refusal(self)
        _require(not refusal, f"monte_carlo dispersion of the atmosphere's {dispersion.quantity}: {refusal}")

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

    # -- (de)serialization -------------------------------------------------
    def to_dict(self) -> dict:
        data = asdict(self)
        data["mission_sequence"] = [command_dict(command) for command in self.mission_sequence]
        data.pop("configuration")  # read from config_file where the scenario is loaded, never saved
        if not data["scenario_id"]:  # written only when set (audit HF-06): a file without one saves as before
            del data["scenario_id"]
        if data["config_file"] is None:  # written only when set: a scenario without one saves, and hashes, as before
            del data["config_file"]
        if data["space_weather"]["atmosphere_model"] != "tabular":  # the same: only a tabular run names a table
            del data["space_weather"]["atmosphere_table"]
        if not data["monte_carlo"]["requirements"]:  # the same (schema 6, decision MC-4)
            del data["monte_carlo"]["requirements"]
        if data["monte_carlo"]["seed"] is None:  # the same (schema 7, decision MC-20)
            del data["monte_carlo"]["seed"]
        if not data["monte_carlo"]["outcomes"]:  # the same (schema 9, decision MC-48)
            del data["monte_carlo"]["outcomes"]
        if data["monte_carlo"]["sampling"] == "random":  # the same (schema 9, decision MC-52)
            del data["monte_carlo"]["sampling"]
        if not data["value_marks"]:  # the same
            del data["value_marks"]
        if not data["presets"]:  # the same
            del data["presets"]
        if not data["imports"]:  # the same
            del data["imports"]
        for record in data.get("imports", []):  # an import record's details: written only when set
            if not record.get("details"):
                record.pop("details", None)
        if data["operations"] is None:  # the same
            del data["operations"]
        else:
            data["operations"] = operations_schema.compact(data["operations"])
        for sc in data["spacecraft"]:  # a mass properties file's path: written only when recorded (Phase 8c)
            mass = (sc.get("model") or {}).get("mass_properties")
            if mass is not None and not mass.get("source_path"):
                mass.pop("source_path", None)
            _drop_unset_model_analyses(sc)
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
                              ("solar_arrays", SolarArrayConfig)):
                sc[name] = _records(cls, sc.pop(name, []), f"{where}.{name}")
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
                for name, cls in (("mass_budget", MassBudgetConfig), ("launcher", LauncherConfig)):
                    if model_data.get(name) is not None:
                        model_data[name] = _record(cls, model_data[name], f"{where}.model.{name}")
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
        if data.get("operations") is not None:
            data["operations"] = operations_schema.from_dict(data["operations"], "operations", _record, _records,
                                                             _fields_of)

        data.update(gravity=gravity, sim_settings=sim_settings, space_weather=space_weather,
                    ground_stations=ground_stations, spacecraft=spacecraft, monte_carlo=monte_carlo,
                    mission_sequence=mission_sequence, fsw_exports=fsw_exports, value_marks=value_marks,
                    presets=presets, imports=imports)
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


class _StructureError(ValueError):
    """A scenario's JSON has the wrong shape where a record or a list of
    them belongs; :func:`parse_scenario_text` refuses it as malformed,
    naming where (audit R5's notes: "dictionary update sequence element #0
    has length 1; 2 is required" said neither where nor what)."""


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
    if model is None:
        return
    for part in model.get("parts", []):
        for name in ("material", "maturity", "subsystem", "source_id"):
            if part.get(name) == "":
                part.pop(name, None)
    for name in ("equipment", "stowed", "face_properties", "materials"):
        if not model.get(name):
            model.pop(name, None)
    for item in model.get("equipment", []):
        item["mount"] = _compact(item["mount"])
        for name in ("maturity", "subsystem", "source_id"):
            if item.get(name) == "":
                item.pop(name)
        if item.get("thrust_n") is None:
            item.pop("thrust_n")
    for name in ("face_properties", "materials"):
        if name in model:
            model[name] = [_compact(entry) for entry in model[name]]
    for name in ("mass_budget", "launcher"):
        if model.get(name) is None:
            model.pop(name, None)
        else:
            model[name] = _compact(model[name])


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


#: The spacecraft's optional single records, as (field, class).
_SPACECRAFT_RECORDS = (
    ("power", PowerConfig), ("rf_link", RFLinkConfig), ("comms_pointing", CommsPointingConfig),
    ("station_keeping", StationKeepingConfig), ("geo_station_keeping", GeoStationKeepingConfig),
    ("phasing_keeping", PhasingKeepingConfig), ("optical_navigation", OpticalNavigationConfig),
    ("landmark_navigation", LandmarkNavigationConfig), ("constant_thrust", ConstantThrustConfig),
    ("momentum_dumping", MomentumDumpingConfig),
    ("magnetic_momentum_management", MagneticMomentumManagementConfig),
    ("navigation_error", NavigationErrorConfig), ("fuel_tank", FuelTankConfig),
    ("propellant_budget", PropellantBudgetConfig),
)


_TYPE_HINTS: dict[type, dict[str, Any]] = {}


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
        hints = _TYPE_HINTS[type(obj)] = typing.get_type_hints(
            type(obj), vars(sys.modules[type(obj).__module__]) | globals())
    for f in dataclasses.fields(obj):
        value, where = getattr(obj, f.name), f"{path}.{f.name}" if path else f.name
        problem = _type_problem(value, hints.get(f.name, typing.Any))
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


def parse_scenario_text(text: str, source: str) -> Scenario:
    """A scenario file's text, parsed, migrated and type-checked but NOT
    validated (``load_scenario`` validates it; the editor's JSON view loads
    it into the editor, which shows its problems). Raises
    :class:`ScenarioJSONError` for text that is not JSON, and
    :class:`ScenarioValidationError` for one that is not a scenario; both
    messages start with ``source``."""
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


def load_scenario(path: str | Path) -> Scenario:
    """Load, migrate (if needed), and validate a scenario file. Raises
    :class:`ScenarioValidationError` with a specific message on anything
    malformed -- never returns a partially-populated or silently-defaulted
    :class:`Scenario`.
    """
    path = Path(path)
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
    scenario = parse_scenario_text(text, str(path))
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
