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
:class:`SimulationService` is the one GUI-agnostic backend that the GUI,
the CLI, Monte Carlo and the SIL runner use to go from a
:class:`~spacemissionstudio.schema.Scenario` to a
:class:`~spacemissionstudio.engine.results.ResultSet`. It wraps Basilisk's
``SimulationBaseClass`` task/process architecture directly; there is no
other layer between this class and Basilisk.

What :meth:`SimulationService.build` assembles
----------------------------------------------
* Gravity: the central body as a point mass or spherical harmonics
  (Earth GGM03S, Mars GGM2B, Moon, Venus, Mercury, Jupiter;
  engine.gravity_field), plus point-mass third
  bodies
  (``gravity.third_body_perturbers``), all attached through
  ``gravBodyFactory.addBodiesTo``. SPICE ephemerides are zero-based on the
  central body; :mod:`engine.planet_rotation` supplies the mid-step planet
  orientation.
* One or more spacecraft from classical elements, Cartesian state, or a
  TLE (:class:`~spacemissionstudio.schema.OrbitIC`), with mass, inertia and
  the chosen integrator (``SUPPORTED_INTEGRATORS``).
* Environment: NRLMSISE-00 or exponential drag from real space-weather data
  (:mod:`engine.spaceweather`), cannonball or faceted SRP, a shared eclipse
  model, gravity-gradient torque, and the magnetic field: the Earth's (WMM,
  read at the scenario epoch) or Mercury's or Jupiter's dipole
  (:mod:`engine.magnetic_dipole`).
* Attitude sensors, actuators and flight-software modes, built by
  :mod:`engine.fsw`; orbit control (:mod:`engine.orbit_maintenance`,
  :mod:`engine.geo_station_keeping`, :mod:`engine.formation_control`);
  power, flexible solar arrays, thermal sensors and the data-handling chain.
* Ground-station access for every (station, spacecraft) pair.

:meth:`build` takes ``initialize=False`` so :mod:`engine.monte_carlo` can
apply Basilisk's dispersions before ``InitializeSimulation()``; runs longer
than Basilisk's single-run limit are split into segments
(:mod:`engine.long_run`). Mission Sequences run through
:mod:`engine.mission_engine`.

Verification
------------
Verified against Basilisk 2.13.0 (``bsk`` from PyPI, the version pinned in
``packaging/constraints.txt``) by the test suite; the evidence is in
``compliance/docs/SVR.md``. Engine-level checks that only a run can make raise
:class:`SimulationServiceError`; :meth:`Scenario.validate` mirrors them so a
scenario that cannot be built is refused before it is run.
"""

from __future__ import annotations

import dataclasses
import logging
import math
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, UTC
from pathlib import Path
from collections.abc import Callable
from typing import Any

import numpy as np

import Basilisk
from Basilisk.architecture import messaging
from Basilisk.simulation import MtbEffector, spacecraft, svIntegrators
from Basilisk.utilities import SimulationBaseClass, macros, orbitalMotion, simHelpers, simIncludeGravBody
from Basilisk.utilities.supportDataTools.dataFetcher import DataFile

from ..schema import cfs as schema_cfs
from ..schema.arms import all_segments
from ..schema.command import finite_burn_spacecraft, runs_sequence
from ..schema.epochs import parse_epoch_utc
from .. import __version__ as _SPACEMISSIONSTUDIO_VERSION
from .. import constants, dependencies, output_provenance, plugins
from ..config import models as model_registry, registry
from ..schema.scenario import (ALBEDO_MAPS, INTEGRATOR_TOLERANCE_PARAMETERS, MAGNETIC_FIELDS, PLANETARY_EPHEMERIS_SPAN, SMALL_BODY_EPHEMERIS_SPAN, Scenario,
                               import_records, libration_reference, preset_records)
from . import (approach, arms, atmosphere_tables, attitude_timeline, build_journal, data_handling, disturbance_recorder, docking, earth_orientation, earth_radiation_pressure, effective_config, environment_models, facet_shadowing, finite_burn_controller, formation_control, frames, fsw, fsw_chain,
               gaseous_attenuation, geodesy, geodetic_access, geodetic_atmosphere, gravity_field, integrators, joint_loads, kernels, landmark_navigation, libration_series, lineage, link_budget, links, long_run,
               magnetic_dipole,
               mid_step, mode_manager, native_modules,
               optical_navigation, orbit_maintenance, pipeline, pipeline_export, planet_rotation, polyhedron, roe_formation, seeds,
               ephemerides, shadows, slosh, small_bodies, solar_arrays, solar_degradation, time_system, tle)
from .attitude_timeline import AttitudeTimelineReference
from .findings import Finding
from .initial_orbit import orbit_ic_to_rv as _orbit_ic_to_rv
from .mean_elements import cl_mean_osc_map
from .value_consequences import value_mark_records
from .overrides import provenance as overrides_provenance
from .results import ResultSet, RunProvenance, TimeSeries, conservation_drift_warnings
from .seeds import RNG_SEED_NOTE, assign_rng_seeds, link_seeds
from .sensor_models import SMS_SENSOR_KINDS
from . import attitude_modes, blinded_navigation, cmg, power_modes, target_pointing
from .sensor_models import series as sensor_series
from .service_errors import SimulationCancelled, SimulationServiceError  # noqa: F401 -- re-exported

# Maps schema.SimSettings.integrator -> the svIntegrator* class it selects.
# Every entry here is a class this Basilisk checkout actually ships (see
# schema.scenario.SUPPORTED_INTEGRATORS for the matching validation list
# and its provenance note) -- deliberately no "rk4" entry.
_INTEGRATORS = {
    "euler": svIntegrators.svIntegratorEuler,
    "rk2": svIntegrators.svIntegratorRK2,
    "rkf45": svIntegrators.svIntegratorRKF45,
    "rkf78": svIntegrators.svIntegratorRKF78,
    # Prince-Dormand 8(7): Basilisk's generic embedded Runge-Kutta class with
    # the Prince-Dormand table (engine.integrators, decision LRI-1).
    integrators.NAME: integrators.prince_dormand_87,
}

# The tasks that the environment and the attitude flight software get when
# sim_settings gives them a rate longer than the dynamics step, and their
# priorities in the dynamics process: after the dynamics task (priority -1,
# Basilisk's default) on a shared tick, the environment first (decisions
# TRATE-1 to TRATE-3).
ENVIRONMENT_TASK = "envTask"
FSW_TASK = "fswTask"
ENVIRONMENT_TASK_PRIORITY = -2
FSW_TASK_PRIORITY = -3

# The integrators whose once-per-step environment (eclipse, atmosphere
# density, wind) reads the spacecraft state at mid-step, not at the start of
# the step (engine.mid_step): dp87 since it was added (decision LRI-2),
# rkf78 since Burki's yes of 2026-12-20 (decision MSE-1), rkf45 since the
# same day (decision MSE-4). euler and rk2 keep the start-of-step state.
MID_STEP_INTEGRATORS = (integrators.NAME, "rkf78", "rkf45")

# Error tolerances of the adaptive integrators (rkf45, rkf78). Basilisk's
# defaults (relative 1e-4, absolute 1e-8) let a long dynamics step pass in
# one step: a one-day two-body run was 384 m off Kepler's solution at a
# 300 s step and 173 km at 1800 s (audit E3, 2026-10-27). A relative
# tolerance of 1e-10 brings those to 11 m and 8.6 km; the rest comes from
# what is refreshed only once per step, which is why the checks warn
# above 60 s (engine.scenario_checks). At 30 s or less, the steps every
# template uses, the default was met in one step already and results are
# unchanged. The values are the parameters dynamics.integrator_relative_tolerance
# (1e-10) and dynamics.integrator_absolute_tolerance (1e-8, Basilisk's
# default), which a project configuration can change. rkf45 has its own
# pair since 2026-12-25, dynamics.rkf45_relative_tolerance (1e-12) and
# dynamics.rkf45_absolute_tolerance (1e-8): at 1e-10 its own error showed
# at 30-60 s steps once the eclipse and density read the mid-step state
# (decisions MSE-4, RKT-1). dp87 has its own as well (decision LRI-3).


def rule(name: str, scenario=None):
    """The value of ``dynamics.<name>`` in effect for ``scenario``
    (config.parameters): the integrator's tolerances, the re-entry checks
    and the conservation check."""
    return registry.value(f"dynamics.{name}", scenario)


def _integrator(integrator_cls, sc_object, scenario=None):
    """``integrator_cls`` for ``sc_object``, with the scenario's tolerances
    when it is adaptive (Euler and RK2 take fixed steps and have none).
    The build journal gets the class on ``sc_object`` as ``integrator``,
    and the tolerances as ``integrator.relTol`` and ``integrator.absTol``."""
    integrator = integrator_cls(sc_object)
    dp87 = integrator_cls is integrators.prince_dormand_87
    detail = "sim_settings.integrator"
    if scenario is not None and scenario.run_integrator() != scenario.sim_settings.integrator:
        detail += (f" ({scenario.sim_settings.integrator}; {scenario.run_integrator()} because it resolves "
                   "thruster pulses shorter than a step)")
    build_journal.record(sc_object, "integrator", integrators.JOURNAL_NAME if dp87 else integrator_cls.__name__,
                         build_journal.FIELD, detail)
    if hasattr(integrator, "setRelativeTolerance"):
        name = next(key for key, cls in _INTEGRATORS.items() if cls is integrator_cls)
        relative, absolute = integrator_tolerances(name, scenario)
        parameters = INTEGRATOR_TOLERANCE_PARAMETERS[name]
        integrator.setRelativeTolerance(relative)
        integrator.setAbsoluteTolerance(absolute)
        build_journal.record(sc_object, "integrator.relTol", relative, build_journal.PARAMETER,
                             f"dynamics.{parameters[0]}")
        build_journal.record(sc_object, "integrator.absTol", absolute, build_journal.PARAMETER,
                             f"dynamics.{parameters[1]}")
    return integrator


def integrator_tolerances(integrator: str, scenario=None) -> tuple[float | None, float | None]:
    """``(relative, absolute)`` tolerance a run of ``scenario`` with
    ``integrator`` uses; ``(None, None)`` for the fixed-step ones."""
    parameters = INTEGRATOR_TOLERANCE_PARAMETERS.get(integrator)
    if parameters is None:
        return None, None
    return rule(parameters[0], scenario), rule(parameters[1], scenario)



# SimulationService.run_live()'s default chunk count when live_step_s isn't
# given -- about this many on_progress callbacks over the whole run,
# regardless of duration_days. A round number, not tuned to any specific
# scenario; see run_live()'s docstring for the dynamics_task_rate_s clamp
# that keeps a very short run from producing a sub-tick step instead.
#
# Deliberately modest, not e.g. 200+: each callback's _extract_results()
# call redoes O(samples-so-far) work (rebuilds every TimeSeries, including
# the per-sample osculating-elements math, from the FULL recorder history,
# not just this chunk's new samples -- see _extract_results()'s
# docstring), so the total extraction work across a live run scales with
# frame count. 60 still reads as smooth/live to a user watching a plot
# update, while keeping that multiplier small relative to a single
# non-live run() call.
_LIVE_DEFAULT_FRAMES = 60

_logger = logging.getLogger(__name__)


# Below dynamics.reentry_altitude_km (100 km) a spacecraft is flagged as re-entered: the run's own
# criterion, on its altitude; engine.lifetime's is on the orbit's perigee (lifetime.reentry_altitude_km).
# How often a run with drag checks for re-entry: dynamics.reentry_check_s (6 h), and
# dynamics.reentry_near_check_s (300 s) once a perigee is below dynamics.reentry_near_perigee_km (200 km).

# Central bodies without an atmosphere: nothing re-enters there, and an orbit is valid down to the surface (GF-7).
_AIRLESS_BODIES = frozenset({"moon", "mercury"})


def raise_clear_execution_error(exc: Exception) -> None:
    """Re-raises a ``RuntimeError`` out of ``scSim.ExecuteSimulation()`` as
    a :class:`SimulationServiceError` with an actual explanation, instead
    of letting Basilisk's own bare exception message (e.g. ``std::bad_alloc``
    or ``basic_string::_M_create``) be the only thing the user ever sees.

    Real crash, root-caused by reading Basilisk's own C++ source after a
    user hit this twice on the same template scenario: a Python exception
    escaping a SWIG director-overridden ``UpdateState()`` is NOT undefined
    behavior in this Basilisk version, contrary to what an earlier revision
    of this comment (and ``engine.orbit_maintenance``'s matching one)
    assumed -- ``SimThreadExecution``'s worker-thread loop
    (``architecture/system_model/sim_model.cpp``) wraps every tick in
    ``catch (...) { threadException = std::current_exception(); }`` and
    the parent thread re-throws it cleanly via ``std::rethrow_exception``,
    which SWIG surfaces to Python as an ordinary, catchable ``RuntimeError``
    -- exactly what reached here.

    The ACTUAL mechanism (also confirmed by reading
    ``simulation/dynamics/_GeneralModuleFiles/svIntegratorAdaptiveRungeKutta.h``):
    once the integrated state goes non-finite (NaN/inf) partway through a
    dynamics tick, ``computeMaxRelativeError()`` returns NaN; the
    step-acceptance check ``maxRelError <= 1.`` is then always false (every
    comparison against NaN is false), so ``integrate()``'s ``while (time <
    startingTime + desiredTimeStep)`` loop never advances `time` and never
    exits -- ``std::min``/``std::max`` on a NaN argument in that same
    function also always return the NaN side, so the "shrink the step and
    retry" fallback can't recover either. The result is a genuine infinite
    loop, re-evaluating the (still-NaN) state and allocating fresh
    ``Eigen`` temporaries every iteration, until the process's heap is
    exhausted -- which is why this surfaces as ``std::bad_alloc`` (a clean
    allocation failure) on some runs and heap corruption
    (``basic_string::_M_create``, some unrelated allocation elsewhere
    tripping over an already-exhausted/corrupted heap) on others: same
    root cause, whichever allocation happens to be the one that finally
    fails.

    This can't be prevented from Python -- it happens entirely inside one
    C++ call with no hook back into Basilisk's own EOM/integrator -- so
    the best this service can do is turn the resulting crash into a clear,
    actionable message instead of a bare native exception string.
    """
    from . import overrides as override_engine

    failure = override_engine.take_failure()  # a plugin's module override that raised (decision OV-14)
    if failure is not None:
        raise SimulationServiceError(failure) from None
    raise SimulationServiceError(
        f"Basilisk's own simulation stepping failed ({type(exc).__name__}: {exc}). This is almost "
        f"always caused by the simulated state going non-physical (NaN/inf) partway through a "
        f"dynamics tick -- e.g. an orbit decaying into the central body, or a runaway commanded "
        f"force/torque (check any station-keeping/phasing-keeping/constant-thrust configuration, "
        f"and any Mission Sequence attitude-control block, for a sign error or an unrealistic "
        f"magnitude). Basilisk's adaptive integrator (rkf45/rkf78) has no way to detect a "
        f"non-finite local error estimate, so instead of failing cleanly it can spin indefinitely "
        f"trying to shrink its step size below tolerance, exhausting memory rather than raising a "
        f"clear error itself."
    ) from exc


def _runs_model_analyses(sc_config) -> bool:
    """A spacecraft with a model analysis of the run (``MODEL_RUN_ANALYSES``)."""
    from ..schema.scenario import MODEL_RUN_ANALYSES

    analyses = sc_config.model_analyses
    return analyses is not None and any(getattr(analyses, name) for name in MODEL_RUN_ANALYSES)


def _residual_dipole(sc_config) -> bool:
    """A spacecraft whose disturbance torques include a residual dipole
    (model analyses): it needs the magnetic field model."""
    analyses = sc_config.model_analyses
    return analyses is not None and analyses.disturbance_torques and any(analyses.residual_dipole_a_m2)


def _unit_vector(values) -> list[float]:
    """``values`` normalized (schema validation guarantees non-zero and finite)."""
    vector = np.asarray(values, dtype=float)
    return list(vector / np.linalg.norm(vector))


# The integrators that take one fixed step per dynamics step (schema.scenario.SUPPORTED_INTEGRATORS):
# their two-body runs keep the 1 % blow-up check (decision DEC-11445).
FIXED_STEP_INTEGRATORS = ("euler", "rk2")


def conservation_tolerance(scenario: Scenario) -> float:
    """The energy and momentum drift [-] at which a two-body run of
    ``scenario`` warns: ``dynamics.conservation_tolerance`` (1e-6) for the
    adaptive integrators, ``dynamics.conservation_tolerance_fixed_step``
    (1 %) for euler and rk2 (decision DEC-11445)."""
    fixed = scenario.sim_settings.integrator in FIXED_STEP_INTEGRATORS
    return rule("conservation_tolerance_fixed_step" if fixed else "conservation_tolerance", scenario)


def _is_two_body_only(scenario: Scenario, sc_config) -> bool:
    """``True`` only when NOTHING in this scenario/spacecraft can
    legitimately change this spacecraft's own orbital energy/angular
    momentum -- the precondition :func:`engine.results.conservation_drift_warnings`
    needs to be meaningful (see that function's own docstring: a drift
    check is only informative when a drift would be a BUG, not real
    perturbation/thrust physics).

    Deliberately conservative/over-exclusive: every item below is a real
    translational-force or impulsive-delta-V source this app can build,
    so any one of them makes a genuine, non-conserved energy/momentum
    change EXPECTED, not a numerical-health signal -- a false "no
    warning" here is harmless (the check is simply skipped), while a
    false warning on a legitimately-perturbed orbit would train users to
    ignore real ones. ``mission_sequence`` is checked scenario-wide
    (not just for this spacecraft) because ``maneuver``/``lambert_transfer``
    commands apply a deliberate, instantaneous delta-V directly to the
    state -- exactly the kind of real, legitimate "jump" this drift
    check cannot distinguish from a numerical error, so the simplest safe
    choice is to skip the check entirely whenever ANY mission-sequence
    command could possibly run, rather than trying to prove none of them
    target this specific spacecraft.
    """
    gravity = scenario.gravity
    if gravity.central_body_degree != 0 or gravity.third_body_perturbers or gravity.polyhedral_gravity:
        return False
    if runs_sequence(scenario.mission_sequence):
        return False
    if (sc_config.enable_drag or sc_config.enable_srp or sc_config.station_keeping is not None
            or sc_config.geo_station_keeping is not None  # its burns were missed (audit L27)
            or sc_config.libration_station_keeping is not None
            or sc_config.constant_thrust is not None or sc_config.phasing_keeping is not None
            or sc_config.comms_pointing is not None or sc_config.fuel_tank is not None
            or sc_config.momentum_dumping is not None):
        return False
    if any(actuator.kind == "thruster" for actuator in sc_config.actuators):
        return False
    return True


# The scenario blocks whose propellant engine.solar_arrays.hub_mass_offset_kg adds to hub.mHub.
_PROPELLANT_BLOCKS = ("station_keeping", "geo_station_keeping", "libration_station_keeping", "constant_thrust")


def _journal_hub(sc_object, index: int, sc_config, mass_kg: float, inertia, r_N, v_N) -> None:
    """Record in the build journal the hub attributes that the build set on
    ``sc_object``, the ``index``-th spacecraft (engine.build_journal).
    Vectors are flat lists; the build sets them as columns."""
    at = f"spacecraft[{index}]"
    field_kind = build_journal.FIELD
    propellant = [f"{at}.{block}.propellant_kg" for block in _PROPELLANT_BLOCKS
                  if getattr(sc_config, block, None) is not None]
    arrays = [f"{at}.solar_arrays[{k}].mass_kg" for k in range(len(sc_config.solar_arrays))]
    arrays += [f"{at}.slosh[{k}].mass_kg" for k in range(len(sc_config.slosh))]
    arrays += [f"{at}.{name}[{k}].mass_kg" for name, _word in arms.KINDS for k in range(len(getattr(sc_config, name)))]
    mass_fields = [f"{at}.dry_mass_kg", *propellant, *arrays]
    mass_note = " and ".join(part for part, used in (("plus propellant", propellant),
                                                     ("less the flexible arrays, slosh masses, arms and booms", arrays)) if used)
    mass_note = f" (dry mass {mass_note})" if mass_note else ""
    build_journal.record(sc_object, "hub.mHub", mass_kg, field_kind, ", ".join(mass_fields) + mass_note, unit="kg")
    build_journal.record(sc_object, "hub.IHubPntBc_B", inertia, field_kind, f"{at}.inertia_kg_m2", unit="kg*m^2")
    build_journal.record(sc_object, "hub.r_BcB_B", [float(v) for v in sc_config.center_of_mass_b_m], field_kind,
                         f"{at}.center_of_mass_b_m", unit="m")
    build_journal.record(sc_object, "hub.sigma_BNInit", list(sc_config.sigma_bn_init), field_kind,
                         f"{at}.sigma_bn_init")
    build_journal.record(sc_object, "hub.omega_BN_BInit", list(sc_config.omega_bn_b_init_rad_s), field_kind,
                         f"{at}.omega_bn_b_init_rad_s", unit="rad/s")
    orbit = sc_config.orbit
    if orbit.type == "cartesian":
        r_detail = f"{at}.orbit.position_km (km to m)"
        v_detail = f"{at}.orbit.velocity_km_s (km/s to m/s)"
    elif orbit.type == "tle":
        r_detail = v_detail = (f"{at}.orbit.tle_line1, {at}.orbit.tle_line2, epoch_utc "
                               "(SGP4 to the epoch, TEME to EME2000)")
    elif orbit.type == "libration_point" and orbit.libration_family == "lissajous":
        r_detail = v_detail = (f"{at}.orbit.libration_system, {at}.orbit.libration_point, "
                               f"{at}.orbit.libration_family, {at}.orbit.libration_amplitude_km, "
                               f"{at}.orbit.libration_y_amplitude_km, {at}.orbit.libration_phase_deg, "
                               f"{at}.orbit.libration_z_phase_deg, epoch_utc (engine.libration: Lissajous "
                               "three-body orbit, rotating frame to EME2000 on the DE430 Sun and Moon)")
    elif orbit.type == "libration_point":
        r_detail = v_detail = (f"{at}.orbit.libration_system, {at}.orbit.libration_point, "
                               f"{at}.orbit.libration_family, {at}.orbit.libration_branch, "
                               f"{at}.orbit.libration_amplitude_km, {at}.orbit.libration_phase_deg, epoch_utc "
                               "(engine.libration: periodic three-body orbit, rotating frame to EME2000 on the "
                               "DE430 Sun and Moon)")
    else:
        r_detail = v_detail = f"{at}.orbit, gravity.central_body (classical elements to r and v, with the body's mu)"
    build_journal.record(sc_object, "hub.r_CN_NInit", r_N, field_kind, r_detail, unit="m")
    build_journal.record(sc_object, "hub.v_CN_NInit", v_N, field_kind, v_detail, unit="m/s")


def _journal_gravity_bodies(grav_bodies: dict, gravity, small_body) -> None:
    """Record in the build journal each gravity body as the factory made
    it (engine.build_journal). A body has no ModelTag: its tag is
    :func:`engine.gravity_field.body_tag`. A small body's GM and radius
    come from ``engine.small_bodies``; another body's from Basilisk's
    ``gravBodyFactory``."""
    for name, body in grav_bodies.items():
        tag = gravity_field.body_tag(name)
        central = name == gravity.central_body
        path = ("gravity.central_body" if central
                else f"gravity.third_body_perturbers[{gravity.third_body_perturbers.index(name)}]")
        build_journal.record(tag, "planetName", body.planetName, build_journal.FIELD, path)
        if small_body is not None and name == small_body.name:
            source, detail = build_journal.ENGINE_DEFAULT, f"engine.small_bodies: {name}"
        else:
            source, detail = build_journal.BASILISK_DEFAULT, f"simIncludeGravBody.gravBodyFactory: {name}"
        build_journal.record(tag, "mu", body.mu, source, detail, unit="m^3/s^2")
        build_journal.record(tag, "radEquator", body.radEquator, source, detail, unit="m")
        build_journal.record(tag, "displayName", body.displayName, build_journal.BASILISK_DEFAULT,
                             f"simIncludeGravBody.gravBodyFactory: {name} (the name in Vizard)")
        if central:
            build_journal.record(tag, "isCentralBody", True, build_journal.FIELD, path)
        else:
            build_journal.record(tag, "isCentralBody", bool(body.isCentralBody), build_journal.BASILISK_DEFAULT,
                                 "a third body")


def _ephemeris_span(scenario) -> tuple | None:
    """(run start, the end of the ephemeris the run asks SPICE for, its
    name) [naive UTC], or None when it asks for no state from a file (the
    central body alone, a planet). Scenario.validate keeps the Duration
    inside it; this is for a Mission Sequence that runs longer (audit SIM-02)."""
    ends = []
    gravity = scenario.gravity
    if set(gravity.third_body_perturbers) - {gravity.central_body}:
        ends.append((datetime.fromisoformat(PLANETARY_EPHEMERIS_SPAN[1]),
                     f"planetary ephemeris ({scenario.sim_settings.ephemeris})"))
    if gravity.central_body in SMALL_BODY_EPHEMERIS_SPAN:
        ends.append((datetime.fromisoformat(SMALL_BODY_EPHEMERIS_SPAN[gravity.central_body][1]),
                     f"ephemeris of {gravity.central_body}"))
    if not ends:
        return None
    start_utc = parse_epoch_utc(scenario.epoch_utc)
    if start_utc.tzinfo is not None:
        start_utc = start_utc.astimezone(UTC).replace(tzinfo=None)
    until_utc, name = min(ends)
    return start_utc, until_utc, name


def _spice_link(body_names, name: str) -> str:
    """The SPICE state message of the body ``name`` as the journal names a
    link: ``SpiceInterfaceData.planetStateOutMsgs[<index>]``."""
    return f"SpiceInterfaceData.planetStateOutMsgs[{list(body_names).index(name)}]"


def _journal_spice(spice_object, planet_names, spice_time_string: str, loaded=kernels.DEFAULT_KERNELS) -> None:
    """Record in the build journal what ``kernels.build_spice_interface``
    set on the SPICE module (through Basilisk's ``gravBodyFactory``):
    ``planet_names`` are the factory's bodies, in its order; ``loaded`` the
    kernels it loaded from the cache."""
    record = build_journal.record
    record(spice_object, "UTCCalInit", spice_time_string, build_journal.FIELD,
           "epoch_utc (UTC to a SPICE time string, engine.time_system)")
    record(spice_object, "planetNames", list(planet_names), build_journal.FIELD,
           "gravity.central_body, gravity.third_body_perturbers (gravBodyFactory.createSpiceInterface)")
    record(spice_object, "loadSpiceKernel", [getattr(kernel, "value", str(kernel)) for kernel in loaded],
           build_journal.ENGINE_DEFAULT, "engine.kernels.DEFAULT_KERNELS (from the kernel cache, never downloaded)")
    record(spice_object, "SPICEDataPath", spice_object.SPICEDataPath, build_journal.ENGINE_DEFAULT,
           "engine.kernels.build_spice_interface: the folder of the kernel cache")
    record(spice_object, "SPICELoaded", bool(spice_object.SPICELoaded), build_journal.BASILISK_DEFAULT,
           "SpiceInterface sets it when loadSpiceKernel loads the kernels")
    record(spice_object, "epochInMsg", "gravBodyFactory.epochMsg", build_journal.FIELD,
           "epoch_utc (the epoch message of gravBodyFactory.createSpiceInterface)")


def _journal_eclipse(eclipse_object, own_eclipses, occulter_names, own_names, shadow_model: str, body_names,
                     gravity, small_body) -> None:
    """Record in the build journal the shared eclipse module and the
    modules of the bodies with a shadow of their own
    (``dynamics.shadowing_bodies``, engine.shadows). Each module also gets
    one ``addPlanetToModel`` entry (the call that adds its bodies): the
    parameter that picks the bodies, as ``PARAMETER`` (decision TR-99)."""
    record = build_journal.record
    paths = ("gravity.central_body" if occulter_names == [gravity.central_body]
             else "gravity.central_body, gravity.third_body_perturbers")
    note = (f" (the bodies that the parameter dynamics.shadowing_bodies = {shadow_model!r} picks; "
            "eclipse knows each radius by the body's name)")
    sun_link = _spice_link(body_names, "sun")
    links = [f"shadow_{name}.planetOutMsg" if small_body is not None and name == small_body.name
             else _spice_link(body_names, name) for name in occulter_names]
    record(eclipse_object, "sunInMsg", sun_link, build_journal.ENGINE_DEFAULT, "engine.service: the Sun's SPICE state")
    record(eclipse_object, "planetInMsgs", links, build_journal.FIELD, paths + note)
    record(eclipse_object, "addPlanetToModel", list(occulter_names), build_journal.PARAMETER,
           f"dynamics.shadowing_bodies (= {shadow_model!r}: the bodies that shadow in this module)")
    if small_body is not None and small_body.name in occulter_names:
        record(eclipse_object, "rEqCustom", eclipse_object.rEqCustom, build_journal.ENGINE_DEFAULT,
               f"engine.small_bodies: the mean radius of {small_body.name} (the planet name \"custom\")", unit="m")
    for name, own in zip(own_names, own_eclipses):
        path = f"gravity.third_body_perturbers[{gravity.third_body_perturbers.index(name)}]"
        record(own, "sunInMsg", sun_link, build_journal.ENGINE_DEFAULT, "engine.service: the Sun's SPICE state")
        record(own, "planetInMsgs", [_spice_link(body_names, name)], build_journal.FIELD,
               f"{path} (its own shadow: the parameter dynamics.shadowing_bodies = {shadow_model!r})")
        record(own, "addPlanetToModel", [name], build_journal.PARAMETER,
               f"dynamics.shadowing_bodies (= {shadow_model!r}: the body has its own shadow module)")


def _journal_atmosphere(scenario, atmo_module, wind_model, sw_module, resolved_sw, table, central_link: str) -> None:
    """Record in the build journal the wind, space-weather and atmosphere
    modules that the build made for drag. ``resolved_sw`` is the
    ``engine.spaceweather.ResolvedSpaceWeather`` of NRLMSISE-00, ``table``
    the ``(name, path, rows)`` of a tabular atmosphere; else None."""
    record = build_journal.record
    weather = scenario.space_weather
    record(wind_model, "planetPosInMsg", central_link, build_journal.ENGINE_DEFAULT,
           "engine.service: the central body's SPICE state")
    record(wind_model, "useSpiceOmegaFlag", bool(wind_model.getUseSpiceOmegaFlag()), build_journal.BASILISK_DEFAULT,
           "zeroWindModel: the atmosphere turns with the planet's SPICE rate")
    if sw_module is not None:
        paths = ["space_weather.source", "space_weather.forecast_percentile"]
        if weather.source == "local_file":
            paths.insert(1, "space_weather.local_file_path")
        if weather.msfc_file_path:
            paths.append("space_weather.msfc_file_path")
        record(sw_module, "loadSpaceWeatherFile", str(resolved_sw.path), build_journal.FIELD,
               ", ".join(paths) + f" (the CSV that engine.spaceweather.resolve_for makes from "
               f"{Path(resolved_sw.data_file).name}; the parameter space_weather.msfc_repeat_months)")
        record(sw_module, "epochInMsg", "gravBodyFactory.epochMsg", build_journal.FIELD,
               "epoch_utc (the epoch message of gravBodyFactory.createSpiceInterface)")
        record(atmo_module, "epochInMsg", "gravBodyFactory.epochMsg", build_journal.FIELD,
               "epoch_utc (the epoch message of gravBodyFactory.createSpiceInterface)")
        record(atmo_module, "swDataInMsgs", [f"{sw_module.ModelTag}.swDataOutMsgs[{k}]" for k in range(23)],
               build_journal.ENGINE_DEFAULT, "engine.service: the 23 space-weather messages that msisAtmosphere reads")
    if table is not None and table[1] is None:  # the constant atmosphere (decision AT-2)
        record(atmo_module, "planetRadius", atmo_module.planetRadius, build_journal.ENGINE_DEFAULT,
               "spacemissionstudio.constants.EARTH_EQUATORIAL_RADIUS_M (altitudes above the equator, as MSIS)",
               unit="m")
        record(atmo_module, "altList", list(atmo_module.altList), build_journal.ENGINE_DEFAULT,
               "engine.atmosphere_tables.CONSTANT_SPAN_KM (below any orbit to beyond the Moon)", unit="m")
        record(atmo_module, "rhoList", list(atmo_module.rhoList), build_journal.FIELD,
               "space_weather.constant_density_kg_m3 (both rows)", unit="kg/m^3")
        record(atmo_module, "tempList", list(atmo_module.tempList), build_journal.ENGINE_DEFAULT,
               "engine.atmosphere_tables.constant: 0, drag does not use it", unit="K")
    elif table is not None:
        name, path, rows = table
        record(atmo_module, "planetRadius", atmo_module.planetRadius, build_journal.ENGINE_DEFAULT,
               "spacemissionstudio.constants.EARTH_EQUATORIAL_RADIUS_M (altitudes above the equator, as MSIS)",
               unit="m")
        for attribute, unit in (("altList", "m"), ("rhoList", "kg/m^3"), ("tempList", "K")):
            # The rows are not copied (as the gravity coefficients): the entry gives the file.
            record(atmo_module, attribute, Path(path).name, build_journal.FIELD,
                   f"space_weather.atmosphere_table ({name}: {rows} rows, engine.atmosphere_tables.load)", unit=unit)
    elif weather.atmosphere_model == "jacchia_roberts":
        record(atmo_module, "planetRadius", atmo_module.planetRadius, build_journal.ENGINE_DEFAULT,
               "spacemissionstudio.constants.EARTH_EQUATORIAL_RADIUS_M (the sphere of the geodetic proxies)",
               unit="m")
        if resolved_sw is not None:
            record(atmo_module, "weather", str(resolved_sw.path), build_journal.FIELD,
                   "space_weather.source, space_weather.forecast_percentile (the CSV that "
                   f"engine.spaceweather.resolve_for makes from {Path(resolved_sw.data_file).name}: F10.7 of the day "
                   "before, its 81-day mean, Kp 6.7 h earlier)")
        record(atmo_module, "sunPosInMsg", "SpiceInterfaceData.planetStateOutMsgs[sun]", build_journal.ENGINE_DEFAULT,
               "engine.service: the Sun's SPICE state (engine.jacchia_roberts.sun_direction_eci without it)")
    elif sw_module is None:
        detail = "simSetPlanetEnvironment.exponentialAtmosphere: earth"
        record(atmo_module, "planetRadius", atmo_module.planetRadius, build_journal.BASILISK_DEFAULT, detail, unit="m")
        record(atmo_module, "baseDensity", atmo_module.baseDensity, build_journal.BASILISK_DEFAULT, detail,
               unit="kg/m^3")
        record(atmo_module, "scaleHeight", atmo_module.scaleHeight, build_journal.BASILISK_DEFAULT, detail, unit="m")
    else:
        record(atmo_module, "planetRadius", atmo_module.planetRadius, build_journal.BASILISK_DEFAULT,
               "msisAtmosphere", unit="m")
    record(atmo_module, "planetPosInMsg", central_link, build_journal.ENGINE_DEFAULT,
           "engine.service: the central body's SPICE state")
    for attribute in ("envMinReach", "envMaxReach"):
        record(atmo_module, attribute, getattr(atmo_module, attribute), build_journal.BASILISK_DEFAULT,
               "AtmosphereBase (-1: no limit)", unit="m")


def _journal_drag(drag_effector, index: int, sc_config, density_link: str, wind_link: str) -> None:
    """Record in the build journal the drag effector of the ``index``-th
    spacecraft: its facets, or its cannonball area and coefficient, and
    the density and wind it reads."""
    record = build_journal.record
    at = f"spacecraft[{index}]"
    facets = sc_config.facets
    if facets:
        def each(name: str) -> str:
            return ", ".join(f"{at}.facets[{k}].{name}" for k in range(len(facets)))

        record(drag_effector, "numFacets", len(facets), build_journal.FIELD, f"{at}.facets (their count, addFacet)")
        record(drag_effector, "scGeometry.facetAreas", [float(facet.area_m2) for facet in facets],
               build_journal.FIELD, each("area_m2"), unit="m^2")
        record(drag_effector, "scGeometry.facetCoeffs", [float(facet.drag_coeff) for facet in facets],
               build_journal.FIELD, each("drag_coeff"))
        record(drag_effector, "scGeometry.facetNormals_B", [[float(v) for v in _unit_vector(facet.normal_b)] for facet in facets],
               build_journal.FIELD, each("normal_b") + " (each a unit vector)")
        record(drag_effector, "scGeometry.facetLocations_B", [[float(v) for v in facet.location_b] for facet in facets],
               build_journal.FIELD, each("location_b"), unit="m")
    else:
        record(drag_effector, "coreParams.projectedArea", sc_config.drag_area_m2, build_journal.FIELD,
               f"{at}.drag_area_m2", unit="m^2")
        record(drag_effector, "coreParams.dragCoeff", sc_config.drag_coeff, build_journal.FIELD, f"{at}.drag_coeff")
        record(drag_effector, "coreParams.comOffset", [float(v) for v in np.ravel(drag_effector.coreParams.comOffset)],
               build_journal.BASILISK_DEFAULT, "dragDynamicEffector: the force acts at the centre of mass", unit="m")
    record(drag_effector, "atmoDensInMsg", density_link, build_journal.FIELD,
           "space_weather.atmosphere_model (at the geodetic altitude, engine.geodetic_atmosphere)")
    record(drag_effector, "windVelInMsg", wind_link, build_journal.ENGINE_DEFAULT,
           "engine.service: zeroWind, the air turns with the planet")


def _journal_srp(srp_effector, index: int, sc_config, sun_link: str, eclipse_link: str | None) -> None:
    """Record in the build journal the radiation-pressure effector of the
    ``index``-th spacecraft: its facets, or its cannonball area and
    coefficient, the solar flux and the Sun and shadow it reads."""
    from Basilisk.architecture import astroConstants

    record = build_journal.record
    at = f"spacecraft[{index}]"
    facets = sc_config.facets
    if facets:
        def each(name: str) -> str:
            return ", ".join(f"{at}.facets[{k}].{name}" for k in range(len(facets)))

        record(srp_effector, "numFacets", len(facets), build_journal.FIELD, f"{at}.facets (their count)")
        record(srp_effector, "numArticulatedFacets", 0, build_journal.ENGINE_DEFAULT,
               "engine.service: fixed facets, no articulation")
        record(srp_effector, "scGeometry.facetAreaList", [float(facet.area_m2) for facet in facets],
               build_journal.FIELD, each("area_m2"), unit="m^2")
        record(srp_effector, "scGeometry.facetDcm_F0BList", [np.eye(3).tolist() for _ in facets],
               build_journal.ENGINE_DEFAULT, "engine.service: each facet frame is the body frame")
        record(srp_effector, "scGeometry.facetNHat_FList", [[float(v) for v in _unit_vector(facet.normal_b)] for facet in facets],
               build_journal.FIELD, each("normal_b") + " (each a unit vector)")
        record(srp_effector, "scGeometry.facetRotHat_FList", [[0.0, 0.0, 0.0] for _ in facets],
               build_journal.ENGINE_DEFAULT, "engine.service: no rotation axis (fixed facets)")
        record(srp_effector, "scGeometry.facetR_CopB_BList", [[float(v) for v in facet.location_b] for facet in facets],
               build_journal.FIELD, each("location_b"), unit="m")
        record(srp_effector, "scGeometry.facetDiffuseCoeffList", [float(facet.diffuse_coeff) for facet in facets],
               build_journal.FIELD, each("diffuse_coeff"))
        record(srp_effector, "scGeometry.facetSpecularCoeffList", [float(facet.specular_coeff) for facet in facets],
               build_journal.FIELD, each("specular_coeff"))
        record(srp_effector, "sunInMsg", sun_link, build_journal.ENGINE_DEFAULT, "engine.service: the Sun's SPICE state")
        model = "facetSRPDynamicEffector"
    else:
        record(srp_effector, "area", sc_config.srp_area_m2, build_journal.FIELD, f"{at}.srp_area_m2", unit="m^2")
        record(srp_effector, "coefficientReflection", sc_config.srp_coeff, build_journal.FIELD, f"{at}.srp_coeff")
        record(srp_effector, "useCannonballModel", True, build_journal.BASILISK_DEFAULT,
               "radiationPressure: the build does not call setUseCannonballModel")
        record(srp_effector, "sunEphmInMsg", sun_link, build_journal.ENGINE_DEFAULT,
               "engine.service: the Sun's SPICE state")
        model = "radiationPressure"
    # Not settable: the flux at 1 AU the module was compiled with, scaled by the square of the Sun's
    # distance (measured for both models by tests/test_srp_flux.py, audit SIM-14).
    record(srp_effector, "SOLAR_FLUX_EARTH", float(astroConstants.SOLAR_FLUX_EARTH), build_journal.BASILISK_DEFAULT,
           f"astroConstants, at 1 AU, times (1 AU / r_Sun)^2 ({model}, not settable)", unit="W/m^2")
    if eclipse_link is not None:
        record(srp_effector, "sunEclipseInMsg", eclipse_link, build_journal.ENGINE_DEFAULT,
               "engine.service: the spacecraft's shadow (dynamics.shadowing_bodies)")


def _journal_shadowed(module, index: int, sc_config, links: dict) -> None:
    """Record in the build journal the shadowed facet drag or radiation
    pressure of the ``index``-th spacecraft (engine.facet_shadowing): its
    facets, the lit-fraction table and the messages it reads."""
    record = build_journal.record
    at = f"spacecraft[{index}]"
    record(module, "facets", [facet.name for facet in sc_config.facets], build_journal.FIELD,
           f"{at}.facets (each one's area, normal, location and coefficients)")
    record(module, "table", f"{facet_shadowing.DIRECTIONS} directions, {facet_shadowing.SAMPLES} rays per facet",
           build_journal.ENGINE_DEFAULT, f"{at}.facet_shadowing: the lit fractions from {at}.model (deployed)")
    for name, link in links.items():
        if link is not None:
            record(module, name, link, build_journal.ENGINE_DEFAULT, "engine.service")
    record(module, "scStateInMsg", f"{sc_config.name}.scStateOutMsg", build_journal.ENGINE_DEFAULT, "engine.service")


def _journal_earth_radiation(model, module, index: int, sc_config, body_names) -> None:
    """Record in the build journal the Earth radiation pressure of the
    ``index``-th spacecraft (engine.earth_radiation_pressure): Basilisk's
    earthRadiationModel, left at its defaults, and the force that reads it."""
    record = build_journal.record
    at = f"spacecraft[{index}]"
    earth, sun = _spice_link(body_names, "earth"), _spice_link(body_names, "sun")
    for attribute, unit in (("albedoAvg", ""), ("irFluxMean", "W/m^2"), ("defaultNumLat", ""),
                            ("defaultNumLon", "")):
        record(model, attribute, getattr(model, attribute), build_journal.BASILISK_DEFAULT,
               "earthRadiationModel: the build leaves it as Basilisk sets it (decision ERP-2)", unit=unit)
    record(model, "spacecraftStateInMsg", f"{sc_config.name}.scStateOutMsg", build_journal.FIELD,
           f"{at}.earth_radiation_pressure")
    record(model, "planetInMsg", earth, build_journal.ENGINE_DEFAULT, "engine.service: the Earth's SPICE state")
    record(model, "sunPositionInMsg", sun, build_journal.ENGINE_DEFAULT, "engine.service: the Sun's SPICE state")
    if sc_config.facets:
        record(module, "facets", [facet.name for facet in sc_config.facets], build_journal.FIELD,
               f"{at}.facets (each one's area, normal, location and coefficients)")
    else:
        record(module, "area", sc_config.srp_area_m2, build_journal.FIELD,
               f"{at}.srp_area_m2 (read from {sc_config.name}Srp when the run starts)", unit="m^2")
        record(module, "coefficientReflection", sc_config.srp_coeff, build_journal.FIELD,
               f"{at}.srp_coeff (read from {sc_config.name}Srp when the run starts)")
    record(module, "earthRadiationInMsg", f"{model.ModelTag}.earthRadiationOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.service")
    record(module, "planetInMsg", earth, build_journal.ENGINE_DEFAULT, "engine.service: the Earth's centre")
    record(module, "scStateInMsg", f"{sc_config.name}.scStateOutMsg", build_journal.ENGINE_DEFAULT, "engine.service")


def _journal_drag_inputs(atmo_module, wind_model, proxy, sc_object, index: int, drag_index: int) -> None:
    """Record in the build journal the spacecraft that the build added to
    the shared atmosphere and wind models, as their ``drag_index``-th."""
    detail = f"spacecraft[{index}].enable_drag"
    build_journal.record(atmo_module, f"scStateInMsgs[{drag_index}]", f"{proxy.ModelTag}.scStateOutMsg",
                         build_journal.FIELD, f"{detail} (the state at the WGS-84 geodetic altitude and latitude, "
                         "engine.geodetic_atmosphere)")
    build_journal.record(wind_model, f"scStateInMsgs[{drag_index}]", f"{sc_object.ModelTag}.scStateOutMsg",
                         build_journal.FIELD, detail)
    build_journal.record(proxy, "sphere_radius_m", proxy.sphere_radius_m, build_journal.ENGINE_DEFAULT,
                         f"engine.service: the planetRadius of {atmo_module.ModelTag} (the sphere of its altitude)",
                         unit="m")


def _journal_disturbance_recorder(recorder, index: int, sc_config) -> None:
    """Record in the build journal what the build set on the disturbance
    torque recorder of the ``index``-th spacecraft (model analyses). Its
    inertia and centre of mass are the hub's: the entries take the hub's
    sources."""
    record = build_journal.record
    at = f"spacecraft[{index}]"
    record(recorder, "mu", recorder.mu, build_journal.FIELD, orbit_maintenance.MU_DETAIL, unit="m^3/s^2")
    for attribute, hub_attribute, value, unit in (("inertia", "hub.IHubPntBc_B", recorder.inertia, "kg*m^2"),
                                                  ("rC", "hub.r_BcB_B", recorder.rC, "m")):
        hub = build_journal.active().last(sc_config.name, hub_attribute)
        source, detail = (hub.source, hub.detail) if hub is not None else (build_journal.ENGINE_DEFAULT, "")
        record(recorder, attribute, value, source, f"{detail} (the hub's {hub_attribute})", unit=unit)
    record(recorder, "dipole", recorder.dipole, build_journal.FIELD, f"{at}.model_analyses.residual_dipole_a_m2",
           unit="A*m^2")
    record(recorder, "effectors", {source: getattr(effector, "ModelTag", None)
                                   for source, effector in recorder.effectors.items()},
           build_journal.ENGINE_DEFAULT, "engine.service: the spacecraft's drag and radiation-pressure effectors")
    record(recorder, "logThinner.intervalS", recorder.logThinner.intervalS, build_journal.FIELD,
           "sim_settings.record_interval_s (0: every step)", unit="s")


def _journal_power(panel, bus_sink, battery, index: int, power_config, sc_object, sun_link: str,
                   eclipse_link: str | None, run_power=None) -> None:
    """Record in the build journal the body solar panel, the bus load and
    the battery of the power budget of the ``index``-th spacecraft
    (``spacecraft[i].power``), and the two battery inputs. ``run_power``:
    the bus load that follows the spacecraft's budget, or None."""
    record, field_kind = build_journal.record, build_journal.FIELD
    power = f"spacecraft[{index}].power"
    record(panel, "nHat_B", [float(row[0]) for row in panel.nHat_B], field_kind, f"{power}.panel_normal_b")
    record(panel, "panelArea", panel.panelArea, field_kind, f"{power}.panel_area_m2", unit="m^2")
    record(panel, "panelEfficiency", panel.panelEfficiency, field_kind, f"{power}.panel_efficiency")
    record(panel, "stateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.service: the spacecraft's state")
    record(panel, "sunInMsg", sun_link, build_journal.ENGINE_DEFAULT, "engine.service: the Sun's SPICE state")
    if eclipse_link is not None:
        record(panel, "sunEclipseInMsg", eclipse_link, build_journal.ENGINE_DEFAULT,
               "engine.service: the spacecraft's shadow")
    if run_power is None:
        record(bus_sink, "nodePowerOut", bus_sink.nodePowerOut, field_kind,
               f"{power}.bus_idle_power_w (a load: negative)", unit="W")
    else:
        record(bus_sink, "nodePowerOut", bus_sink.nodePowerOut, field_kind,
               f"spacecraft[{index}].budgets.run: the load of system mode {run_power.mode!r} at the start "
               "(engine.power_modes; a load: negative)", unit="W")
    record(battery, "storageCapacity", battery.storageCapacity, field_kind,
           f"{power}.battery_capacity_wh (W*h to W*s)", unit="W*s")
    record(battery, "storedCharge_Init", battery.storedCharge_Init, field_kind,
           f"{power}.battery_initial_soc, {power}.battery_capacity_wh (the charge at the start, W*h to W*s)",
           unit="W*s")
    # A method that adds more each call: one entry per call (engine.build_journal).
    record(battery, "addPowerNodeToModel", f"{panel.ModelTag}.nodePowerOutMsg", field_kind, power)
    record(battery, "addPowerNodeToModel", f"{bus_sink.ModelTag}.nodePowerOutMsg", field_kind, power)


def _journal_comms_sink(sink, battery, index: int) -> None:
    """Record in the build journal the power sink of comms pointing of
    the ``index``-th spacecraft and the battery input it feeds."""
    path = f"spacecraft[{index}].comms_pointing.comms_power_w"
    build_journal.record(sink, "nodePowerOut", sink.nodePowerOut, build_journal.ENGINE_DEFAULT,
                         f"engine.fsw: 0 W; the comms arbitrator sets -{path} while it points at the station",
                         unit="W")
    build_journal.record(battery, "addPowerNodeToModel", f"{sink.ModelTag}.nodePowerOutMsg", build_journal.FIELD, path)


def _journal_ground_station(location, index: int, central_link: str) -> None:
    """Record in the build journal what ``fsw.build_ground_location`` set
    on the ``index``-th ground station."""
    record = build_journal.record
    at = f"ground_stations[{index}]"
    record(location, "planetRadius", location.planetRadius, build_journal.ENGINE_DEFAULT,
           "engine.service: the radEquator of the central body's gravity body", unit="m")
    record(location, "r_LP_P_Init", [float(row[0]) for row in location.r_LP_P_Init], build_journal.FIELD,
           f"{at}.latitude_deg, {at}.longitude_deg, {at}.altitude_m, gravity.central_body (geodetic to "
           "planet-fixed on the reference ellipsoid, engine.geodesy; specifyLocationPCPF)", unit="m")
    record(location, "minimumElevation", location.minimumElevation, build_journal.FIELD,
           f"{at}.min_elevation_deg (deg to rad)", unit="rad")
    record(location, "maximumRange", location.maximumRange, build_journal.ENGINE_DEFAULT,
           "engine.fsw.build_ground_location: -1, no maximum slant range", unit="m")
    record(location, "planetInMsg", central_link, build_journal.ENGINE_DEFAULT,
           "engine.service: the central body's SPICE state")


def _access_links(ground_locations: dict, sc_objects: list, sc_object) -> dict[str, str]:
    """The journal's name of each station's access message to
    ``sc_object``: ``geodeticAccess_<name>.accessOutMsgs[<index>]``
    (engine.geodetic_access re-publishes the station's)."""
    index = next(k for k, other in enumerate(sc_objects) if other is sc_object)
    return {name: f"geodeticAccess_{name}.accessOutMsgs[{index}]" for name in ground_locations}


def _fsw_links(sc_config, index: int, body_names, eclipse_link: str | None) -> dict:
    """The journal's names of the inputs of the ``index``-th spacecraft's
    flight software (``engine.fsw``): the Sun's state, the shadow, the
    guidance message of ``fsw_mode``, and the field paths of the inertia
    of the flight software (key ``"inertia"``)."""
    inertia = f"spacecraft[{index}].inertia_kg_m2"
    if sc_config.solar_arrays:
        inertia += f", spacecraft[{index}].solar_arrays"
    if sc_config.slosh:
        inertia += f", spacecraft[{index}].slosh"
    for name, _word in arms.KINDS:
        if getattr(sc_config, name):
            inertia += f", spacecraft[{index}].{name}"
    links = {"inertia": inertia, "eclipse": eclipse_link}
    if "sun" in body_names:
        links["sun"] = _spice_link(body_names, "sun")
    if sc_config.fsw_mode is not None:
        links["guid"] = fsw.guidance_link(sc_config.name, sc_config.fsw_mode)
    return links


def _indices(items, kind: str) -> list[int]:
    """The places in ``items`` (a spacecraft's sensors or actuators) of
    those of ``kind``, in order: the builders get only those."""
    return [index for index, item in enumerate(items) if item.kind == kind]


def _comms_sun_paths(sc_config, index: int) -> dict:
    """The field path of the Sun-pointing axis of comms pointing (as the
    build chooses it), for the build journal; None: the engine's
    default."""
    block = f"spacecraft[{index}]"
    if sc_config.comms_pointing.sun_pointing_axis_b is not None:
        path = f"{block}.comms_pointing.sun_pointing_axis_b"
    elif sc_config.power is not None:
        path = f"{block}.power.panel_normal_b (comms_pointing.sun_pointing_axis_b is empty)"
    else:
        path = None
    return {"sHatBdyCmd": path}


def _journal_magnetic_field(field_model, central_link: str) -> None:
    """Record in the build journal what ``fsw.build_magnetic_field_wmm``
    set on the shared WMM model. The build makes it when a spacecraft has
    a magnetometer, magnetic momentum management or a residual dipole."""
    record = build_journal.record
    path = str(field_model.wmmDataFullPath)
    model_epoch = environment_models.wmm_model_epoch(path)  # [yr]
    record(field_model, "configureWMMFile", path, build_journal.ENGINE_DEFAULT,
           f"engine.kernels: Basilisk's support file {Path(path).name} (model epoch {model_epoch})")
    record(field_model, "wmmDataFullPath", path, build_journal.ENGINE_DEFAULT,
           "engine.fsw.build_magnetic_field_wmm: configureWMMFile sets it")
    record(field_model, "planetRadius", field_model.planetRadius, build_journal.ENGINE_DEFAULT,
           "engine.fsw.build_magnetic_field_wmm: the radEquator of the Earth's gravity body", unit="m")
    record(field_model, "planetPosInMsg", central_link, build_journal.ENGINE_DEFAULT,
           "engine.service: the Earth's SPICE state")
    record(field_model, "epochInMsg", "gravBodyFactory.epochMsg", build_journal.FIELD,
           "epoch_utc (the field at the run's date, not Basilisk's 2019-01-01)")
    for attribute in ("envMinReach", "envMaxReach"):
        record(field_model, attribute, getattr(field_model, attribute), build_journal.BASILISK_DEFAULT,
               "MagneticFieldBase (-1: no limit)", unit="m")


# Below this eccentricity [-] or inclination [rad] the direction of the perigee or of the node is rounding
# noise: a circular orbit's eccentricity wanders around 1e-12 during a run. Basilisk's own limit is 1e-12
# since 2.13 and was 1e-11 before, so its angles jumped between 0 and noise there (decision B213-4).
_SINGULAR_ANGLE_LIMIT = 1.0e-11


def _fold_singular_angles(e, i, raan, argp, true_anomaly) -> None:
    """Applies, in place, ``rv2elem``'s own convention for circular and
    equatorial orbits from :data:`_SINGULAR_ANGLE_LIMIT` down: a circular
    orbit has ``argp`` 0 and a prograde equatorial one ``raan`` 0, and the
    next angle takes the angle that is left out. The direction to the
    spacecraft does not change."""
    equatorial = i < _SINGULAR_ANGLE_LIMIT
    argp[equatorial] = np.mod(argp[equatorial] + raan[equatorial], 2.0 * math.pi)
    raan[equatorial] = 0.0
    circular = e < _SINGULAR_ANGLE_LIMIT
    true_anomaly[circular] = np.mod(true_anomaly[circular] + argp[circular], 2.0 * math.pi)
    argp[circular] = 0.0


def _osculating_elements(mu: float, r_bn_n: np.ndarray, v_bn_n: np.ndarray,
                         first_sample_index: int = 0) -> dict[str, np.ndarray]:
    """Osculating classical orbital elements (a [m], e [-], i/raan/argp/
    true_anomaly [rad]) at every recorded (r, v) sample, via
    ``orbitalMotion.rv2elem`` -- the exact inverse of ``_orbit_ic_to_rv``'s
    classical-elements branch above, run independently at each sample (not
    a smoothed/mean-element fit), so a result plot can show how the ACTUAL
    simulated orbit's shape/orientation evolves, not just position/velocity.

    Near-circular (e -> 0) and/or near-equatorial (i -> 0) samples are a
    known singularity of the classical elements themselves, not a bug here:
    ``rv2elem`` zeroes ``raan``/``argp`` in those cases and folds their
    angle into ``true_anomaly`` instead (e.g. argument of latitude for a
    circular inclined orbit) -- expect those columns to look degenerate
    (flat at 0, or a discontinuity) for a near-circular/near-equatorial
    scenario. This is inherent to osculating classical elements, not
    something a per-sample computation could avoid.

    A genuinely non-physical (NaN/inf) recorded sample -- the propagated
    dynamics itself having gone numerically unstable, not anything about
    this function -- is checked for explicitly and reported with a clear,
    actionable :class:`SimulationServiceError` instead of being handed to
    ``rv2elem``. Real bug found on an actual run: ``rv2elem``'s own
    NaN-input guard (``src/utilities/orbitalMotion.py``) sets
    ``elements.AN``/``elements.AP``, but ``ClassicElements.__slots__``
    only defines ``Omega``/``omega`` (no ``AN``/``AP`` at all) -- so
    instead of returning a clean all-NaN element set, it crashes with
    ``AttributeError: 'ClassicElements' object has no attribute 'AN'``,
    which is what a spacecraft whose translational state actually
    diverged used to surface as (an upstream Basilisk bug, not fixed
    here, but worked around so it never gets reached).

    ``first_sample_index`` is the recorded index of ``r_bn_n[0]``, for the
    error message when only new samples are passed (see
    ``SimulationService._orbit_elements``).
    """
    n = r_bn_n.shape[0]
    a = np.empty(n)
    e = np.empty(n)
    i = np.empty(n)
    raan = np.empty(n)
    argp = np.empty(n)
    true_anomaly = np.empty(n)
    for k in range(n):
        if not (np.all(np.isfinite(r_bn_n[k])) and np.all(np.isfinite(v_bn_n[k]))):
            raise SimulationServiceError(
                f"the simulated position/velocity became non-physical (NaN/inf) at recorded sample "
                f"{first_sample_index + k} of {first_sample_index + n} -- the propagated dynamics went numerically unstable partway through this "
                f"run. Common causes: attitude control gains too aggressive for the spacecraft's "
                f"inertia/initial body rates, an actuator commanding excessive torque/thrust, or "
                f"sim_settings.dynamics_task_rate_s too coarse for how fast the dynamics involved "
                f"actually evolve -- not a bug in osculating-element extraction itself."
            )
        oe = orbitalMotion.rv2elem(mu, r_bn_n[k], v_bn_n[k])
        a[k] = oe.a
        e[k] = oe.e
        i[k] = oe.i
        raan[k] = oe.Omega
        argp[k] = oe.omega
        true_anomaly[k] = oe.f
    _fold_singular_angles(e, i, raan, argp, true_anomaly)
    return {"a": a, "e": e, "i": i, "raan": raan, "argp": argp, "true_anomaly": true_anomaly}


_MEAN_ELEMENTS_MIN_INCLINATION_RAD = 1.0e-9  # [rad]
_TWO_PI = 2.0 * math.pi  # [rad]


def _wrap_two_pi(angle_rad: float) -> float:
    """``angle_rad`` in [0, 2 pi) [rad] (a tiny negative angle modulo 2 pi
    rounds to 2 pi itself; that is 0)."""
    wrapped = angle_rad % _TWO_PI
    return 0.0 if wrapped >= _TWO_PI else wrapped


def _mean_elements(oe: dict[str, np.ndarray], req: float, j2: float) -> dict[str, np.ndarray]:
    """First-order J2 MEAN classical orbital elements, mapped pointwise
    from the already-computed OSCULATING elements (``_osculating_elements``
    above) via Basilisk's own ``orbitalMotion.clMeanOscMap`` (sign=-1:
    osculating -> mean) -- the exact same analytic short-period-removal
    Basilisk's own ``meanOEFeedback`` FSW module uses for closed-loop mean
    -element control, not a bespoke implementation written for this app.
    Conceptually the same idea as e.g. STK's "Brouwer-Lyddane Mean
    (Short)" data provider the user pointed at when asking for this: strip
    the once-per-orbit J2 wobble from the true (osculating) elements so a
    plot shows how the orbit is actually drifting, not that wobble on top
    of it. Real per-user-request feature, not speculative -- see
    ``SimulationService``'s own gating below for when ``req``/``j2`` are
    even set (only once a real J2 term is actually being modeled).

    The first-order J2 theory (Schaub & Junkins, "Analytical Mechanics of
    Space Systems") has a singularity at the critical inclination (~63.4
    deg / ~116.6 deg, where ``1 - 5*cos(i)^2 == 0``): its long-period
    terms grow without bound there. :func:`.mean_elements.cl_mean_osc_map`
    blends the map's values at the edges of a 1 deg band around it, so a
    sample at or near that inclination gets finite mean elements (audit of
    2026-10-27), and evaluates it at 1 deg for an orbit within 1 deg of
    i = 0 (or 180) deg, where it divides by ``tan i``; elsewhere it is
    Basilisk's map unchanged.
    """
    n = oe["a"].shape[0]
    a = np.empty(n)
    e = np.empty(n)
    i = np.empty(n)
    raan = np.empty(n)
    argp = np.empty(n)
    true_anomaly = np.empty(n)
    osc = orbitalMotion.ClassicElements()
    mean = orbitalMotion.ClassicElements()
    for k in range(n):
        osc.a = oe["a"][k]
        osc.e = oe["e"][k]
        # clMeanOscMap divides by tan(i), so an EXACTLY equatorial sample
        # (e.g. a GEO scenario's first sample at i = 0) came back as NaN
        # mean inclination and RAAN. Keep i a hair off 0/180 deg: 1e-9 rad
        # changes no plotted or reported value.
        osc.i = min(max(oe["i"][k], _MEAN_ELEMENTS_MIN_INCLINATION_RAD),
                    math.pi - _MEAN_ELEMENTS_MIN_INCLINATION_RAD)
        osc.Omega = oe["raan"][k]
        osc.omega = oe["argp"][k]
        osc.f = oe["true_anomaly"][k]
        try:
            if not (0.0 <= osc.e < 1.0 and osc.a > 0.0):
                raise ValueError("not a closed orbit")
            cl_mean_osc_map(req, j2, osc, mean, -1)
        except ValueError:
            # a spacecraft past re-entry, inside the Earth: no closed
            # orbit, or none once J2's terms are removed (clMeanOscMap's
            # Kepler solve raises for e >= 1)
            a[k] = e[k] = i[k] = raan[k] = argp[k] = true_anomaly[k] = np.nan
            continue
        a[k] = mean.a
        e[k] = mean.e
        i[k] = mean.i
        # clMeanOscMap returns the angles unwrapped (a mean RAAN of
        # -100.6 deg next to an osculating 259.4 deg, a mean argument of
        # periapsis up to 920 deg): put them in [0, 2 pi), the range of the
        # osculating set and of the inputs (audit 2026-12 HF-09, SIM-09).
        raan[k] = _wrap_two_pi(mean.Omega)
        argp[k] = _wrap_two_pi(mean.omega)
        true_anomaly[k] = _wrap_two_pi(mean.f)
    return {"a": a, "e": e, "i": i, "raan": raan, "argp": argp, "true_anomaly": true_anomaly}


def _mrp_to_quaternion(sigma: np.ndarray) -> np.ndarray:
    s2 = np.sum(sigma * sigma, axis=1, keepdims=True)
    return np.hstack([(1.0 - s2) / (1.0 + s2), 2.0 * sigma / (1.0 + s2)])


def _navigation_error_series(name: str, handle) -> list[TimeSeries]:
    """What the flight software is told minus the truth, as magnitudes:
    ``<sc>.navigation_error.attitude`` [deg] (the rotation between the two
    attitudes), ``.rate`` [deg/s], ``.sun_heading`` [deg] (the angle between
    the two Sun headings; 0 without a Sun), ``.position`` [m], ``.velocity``
    [m/s]. Also what the flight software believes, for the 3D view's
    on-board estimates (42 review I42-19): ``.believed_attitude_sigma_BN``
    and ``.believed_sun_heading_body``."""
    nav, truth = handle.nav_recorder, handle.truth_nav_recorder
    count = min(len(nav.times()), len(truth.times()))
    t_s = truth.times()[:count] * macros.NANO2SEC
    q_nav = _mrp_to_quaternion(np.asarray(nav.sigma_BN)[:count])
    q_true = _mrp_to_quaternion(np.asarray(truth.sigma_BN)[:count])
    attitude = np.degrees(2.0 * np.arccos(np.clip(np.abs(np.sum(q_nav * q_true, axis=1)), 0.0, 1.0)))
    rate = np.degrees(np.linalg.norm(np.asarray(nav.omega_BN_B)[:count] - np.asarray(truth.omega_BN_B)[:count],
                                     axis=1))
    s_nav, s_true = np.asarray(nav.vehSunPntBdy)[:count], np.asarray(truth.vehSunPntBdy)[:count]
    norms = np.linalg.norm(s_nav, axis=1) * np.linalg.norm(s_true, axis=1)
    cosine = np.divide(np.sum(s_nav * s_true, axis=1), norms, out=np.ones(count), where=norms > 0.0)
    sun = np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0)))
    trans_nav, trans_true = handle.nav_trans_recorder, handle.truth_trans_recorder
    n = min(count, len(trans_nav.times()), len(trans_true.times()))
    position = np.linalg.norm(np.asarray(trans_nav.r_BN_N)[:n] - np.asarray(trans_true.r_BN_N)[:n], axis=1)
    velocity = np.linalg.norm(np.asarray(trans_nav.v_BN_N)[:n] - np.asarray(trans_true.v_BN_N)[:n], axis=1)
    prefix = f"{name}.navigation_error"
    return [TimeSeries(f"{prefix}.attitude", t_s, ("attitude",), attitude[:, None], units="deg"),
            TimeSeries(f"{prefix}.rate", t_s, ("rate",), rate[:, None], units="deg/s"),
            TimeSeries(f"{prefix}.sun_heading", t_s, ("sun_heading",), sun[:, None], units="deg"),
            TimeSeries(f"{prefix}.position", t_s[:n], ("position",), position[:, None], units="m"),
            TimeSeries(f"{prefix}.velocity", t_s[:n], ("velocity",), velocity[:, None], units="m/s"),
            TimeSeries(f"{prefix}.believed_attitude_sigma_BN", t_s, ("s1", "s2", "s3"),
                       np.asarray(nav.sigma_BN)[:count], units="-"),
            TimeSeries(f"{prefix}.believed_sun_heading_body", t_s, ("x", "y", "z"), s_nav, units="-")]


@dataclass
class _SpacecraftHandle:
    name: str
    sc_object: object
    recorder: object
    # Phase 2: all None/empty unless sc_config.fsw_mode/sensors were set.
    nav_recorder: object | None = None
    attitude_msg: object | None = None  # the navigation attitude message nav_recorder records (engine.live_view)
    # With navigation_error: the error-free simpleNav and its recorders, and the
    # navigated position/velocity (see SimulationService._build_truth_nav).
    truth_nav: object | None = None
    truth_nav_recorder: object | None = None
    target_recorder: object | None = None  # where the target of "locationPointing" is (engine.target_pointing)
    truth_trans_recorder: object | None = None
    nav_trans_recorder: object | None = None
    blinded_nav: object | None = None  # engine.blinded_navigation, with navigation_error.blinded_drift_deg_h
    attitude_mode: object | None = None  # engine.attitude_modes' controller (fsw_mode spinStabilised/momentumBias)
    attitude_mode_veh_config: object | None = None
    attitude_mode_mtb_config: object | None = None
    attitude_mode_mtb: object | None = None
    cmg_modules: tuple | None = None  # engine.cmg: (effector, steering, servo, config message)
    cmg_recorder: object | None = None  # the CMG effector's speedOutMsg
    cmg_actuators: list = field(default_factory=list)
    attitude_mode_kind: str = ""
    control_torque_recorder: object | None = None
    rw_speed_recorder: object | None = None
    rw_speed_out_msg: object | None = None  # the wheels' own speed message, read for segmented runs
    # The ReactionWheelStateEffector, wheels in actuator order (a Monte Carlo wheel dispersion's target,
    # decision MC-46), and the torque bias between the command and the wheels when requested.
    rw_state_effector: object | None = None
    wheel_torque_bias: object | None = None
    detumble: object | None = None  # engine.detumble.DetumbleController, with sc_config.detumble
    detumble_kept: list = field(default_factory=list)  # its messages and modules that must outlive build()
    detumble_gain: float | None = None  # [N*m*s] the B-dot gain the run used
    wheel_plant: object | None = None  # the model of wheel_plants (fil.closed_loop), only when requested
    # The gain and delay between the attitude controller and the actuators (engine.loop_margin), when the
    # control margins analysis asked for them.
    loop_margin: object | None = None
    guidance_recorder: object | None = None  # the attitude error the controller reads, with record_guidance
    wheel_command_recorder: object | None = None  # the torques the wheels get, with record_guidance
    num_rw: int = 0
    thruster_on_time_recorder: object | None = None
    num_thrusters: int = 0
    # The ThrusterDynamicEffector of the spacecraft's thrusters, in actuator order (a Monte Carlo
    # thruster dispersion's target, decision MC-45); None when the run builds none.
    thruster_effector: object | None = None
    css_sun_estimate_recorder: object | None = None
    fuel_tank_recorder: object | None = None
    fuel_tank_effector: object | None = None  # Phase 2: the fuelTank.FuelTank() itself (long runs carry its mass)
    # Its FuelTankModelUniformBurn (propMassInit, a Monte Carlo propellant dispersion's target, decision MC-47).
    fuel_tank_models: list = field(default_factory=list)
    mtb_dipole_recorder: object | None = None  # Phase 2: only set if sc_config.magnetic_momentum_management was configured
    num_mtb: int = 0
    sensor_recorders: dict[str, object] = field(default_factory=dict)  # sensor.name -> (kind, recorder)
    # Thermal simulation: actuator.name -> recorder, only for reaction_wheel
    # actuators whose own params set the motor_thermal_* group -- most
    # wheels have none, so this is usually empty.
    rw_motor_thermal_recorders: dict[str, object] = field(default_factory=dict)
    # coarse sun sensor name -> recorder of its albedo (gravity.albedo)
    albedo_recorders: dict[str, object] = field(default_factory=dict)
    albedo_msgs: dict[str, object] = field(default_factory=dict)
    battery_recorder: object | None = None  # Phase 4: only set if sc_config.power was configured
    battery_module: object | None = None  # Phase 4: the simpleBattery.SimpleBattery itself (power nodes, data handling)
    run_power: object | None = None  # power_modes.RunPower, only when the bus load follows the budget (budgets.run)
    bus_load_recorder: object | None = None  # set with run_power: the bus load the battery is given
    bus_load_driver: object | None = None  # set with run_power when the run changes the attitude mode (kept alive)
    station_keeping_controller: object | None = None  # Phase 4: only set if sc_config.station_keeping was configured
    geo_station_keeping_controller: object | None = None  # only set if sc_config.geo_station_keeping is
    libration_station_keeping_controller: object | None = None  # only with sc_config.libration_station_keeping
    eclipse_out_msg: object | None = None  # Phase 4: only set if power or station_keeping was configured
    eclipse_recorder: object | None = None  # set with eclipse_out_msg (the Events tab's eclipses)
    phasing_keeping_controller: object | None = None  # Phase 4: only set if sc_config.phasing_keeping was configured
    roe_formation_controller: object | None = None  # engine.roe_formation, if sc_config.roe_formation is set
    optical_navigation: object | None = None  # engine.optical_navigation chain, if sc_config.optical_navigation
    landmark_navigation: object | None = None  # engine.landmark_navigation chain, if sc_config.landmark_navigation
    constant_thrust_controller: object | None = None  # Phase 5: only set if sc_config.constant_thrust was configured
    finite_burn_controller: object | None = None  # engine.finite_burn_controller, only with a finite burn to fly
    drag_effector: object | None = None  # only set if sc_config.enable_drag
    srp_effector: object | None = None  # only set if sc_config.enable_srp
    earth_radiation: object | None = None  # only set if sc_config.earth_radiation_pressure
    # comms_pointing (schema.scenario.CommsPointingConfig): the two
    # guidance chains + power sink are built in the main per-spacecraft
    # loop, but the arbitrator itself (needs accessOutMsg, which doesn't
    # exist until every spacecraft does -- see build()'s own comment)
    # is built in a deferred second pass, same reasoning as
    # phasing_keeping_controller above. These four are only ever read
    # back within build() itself, between those two passes.
    comms_sun_guid_msg: object | None = None
    comms_station_guid_msg: object | None = None
    comms_nav: object | None = None
    comms_veh_config_msg: object | None = None
    comms_power_sink: object | None = None  # the simplePowerSink.SimplePowerSink() itself, or None
    comms_pointing_arbitrator: object | None = None  # set once the deferred pass runs; owns tLog/modeLog/pointingErrorDegLog
    plan_executor: object | None = None  # operations.execution.ExecutorHandle when the run flies a plan
    attitude_timeline: AttitudeTimelineReference | None = None  # only with fsw_mode attitudeTimeline
    mode_manager: object | None = None  # engine.mode_manager, only with flight_software.modes
    # engine.data_handling: the live link gate (rf_link with data_handling or
    # an antenna pattern) and the data chain (data_handling), both built in
    # a deferred pass once the access messages exist.
    link_gate: object | None = None
    data_handling: object | None = None  # data_handling.DataHandlingHandle
    solar_arrays: object | None = None  # solar_arrays.SolarArrayHandle, only with flexible arrays
    slosh_effectors: list = field(default_factory=list)  # engine.slosh: the modes' state effectors (kept alive)
    slosh_logger: object | None = None  # engine.slosh's logger, only with slosh modes
    arm_chains: list = field(default_factory=list)  # engine.arms.Chain, one for each arm and boom
    solar_panels: list = field(default_factory=list)  # every simpleSolarPanel (the body's, the arrays'), in order
    panel_degradation: object | None = None  # solar_degradation.PanelDegradation, with power.degradation chosen
    disturbance_recorder: object | None = None  # disturbance_recorder.DisturbanceRecorder (model analyses)
    density_recorder: object | None = None  # the drag's density, for the atomic oxygen (model analyses)


def state_sample_times(times_ns, step_ns: int, mid_step: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """``(t [s], kept)`` for the samples of a module that runs before the
    spacecraft in the dynamics task: at tick t it reads the state the
    spacecraft wrote at the previous tick, t - step, so each sample is
    stamped one step earlier (audit 2026-12 SIM-06). The sample of the first
    tick (t = 0) read the initial state, which the spacecraft writes when it
    is reset, so it stays at 0; when the next sample then also falls on 0
    (recording every step), the first is dropped: both came from the initial
    state. ``kept`` selects the rows kept.

    With ``mid_step`` (the integrators of :data:`MID_STEP_INTEGRATORS`) the
    module read that state moved half a step on (engine.mid_step), so each
    sample after the first is stamped half a step earlier (decision MSE-2).
    The first tick's read the initial state unmoved, so it stays at 0, and
    recording every step no two samples fall together."""
    times_ns = np.asarray(times_ns, dtype=np.int64).reshape(-1)
    if mid_step:
        shifted = np.where(times_ns > 0, times_ns - int(step_ns) // 2, times_ns)
    else:
        shifted = np.where(times_ns > 0, times_ns - int(step_ns), times_ns)
    kept = np.ones(times_ns.size, dtype=bool)
    kept[:-1] = shifted[:-1] < shifted[1:]
    return shifted[kept] * 1e-9, kept


@dataclass
class _BuildContext:
    """What the steps of :meth:`SimulationService.build` share while they
    build one run (audit 2026-12 CQ-02). Each step reads the fields it needs
    and sets the ones it makes; nothing is kept after ``build`` returns."""

    scenario: Scenario
    gravity: Any
    sim_settings: Any
    degradation: Any  # solar_degradation.Degradation, or None
    integrator_cls: type
    dyn_process: Any = None
    dyn_task_name: str = ""
    # The tasks of the environment and of the attitude flight software: the
    # dynamics task's name unless sim_settings gives them a rate of their own
    # (decisions TRATE-1 to TRATE-3).
    env_task_name: str = ""
    fsw_task_name: str = ""
    body_names: list = field(default_factory=list)  # the SPICE-tracked bodies, the central body first
    small_body: Any = None  # small_bodies.SmallBody when one is central
    grav_factory: Any = None
    central_body: Any = None  # the central body's GravBodyData
    mu: Any = None  # [m^3/s^2]
    central_body_state_out_msg: Any = None
    atmo_module: Any = None  # the shared atmosphere of the drag
    wind_model: Any = None  # the shared wind model of the drag
    sc_objects_in_order: list = field(default_factory=list)  # every spacecraft.Spacecraft, in scenario order
    eclipse_index: int = 0  # incremented for each spacecraft added to the eclipse model
    drag_index: int = 0  # incremented for each spacecraft that has enable_drag
    eclipse_links: dict = field(default_factory=dict)  # the journal's name of each spacecraft's shadow, by name


@dataclass
class _SpacecraftBuild:
    """What the steps of :meth:`SimulationService._build_spacecraft` share
    while they build one spacecraft (audit 2026-12 CQ-02)."""

    sc_index: int
    sc_config: Any
    sc_object: Any = None
    handle: Any = None
    r_N: Any = None  # [m] initial position
    v_N: Any = None  # [m/s] initial velocity
    fsw_inertia: Any = None  # [kg*m^2] the hub's plus the undeflected arrays'
    sc_eclipse_out_msg: Any = None
    eclipse_link: Any = None  # the journal's name of sc_eclipse_out_msg
    sensor_models: dict = field(default_factory=dict)  # {name: module} of the sun sensors and magnetometers
    fsw_links: Any = None  # the journal's names of the flight software's inputs


def _detumble_warnings(name: str, handle) -> list:
    """A detumble still active at the end of the run (decision BD-6)."""
    module: Any = handle.detumble
    if module is None or not module.state.active:
        return []
    return [Finding(f"{name}: the detumble did not end; the body rate never stayed below its limit for the hold "
                    "time, so the wheels never took over", "detumble.not_ended",
                    actual=f"{math.degrees(module.rateLog[-1]) if module.rateLog else float('nan'):.3g} deg/s")]


def _station_keeping_warnings(name: str, handle) -> list:
    """The findings of a spacecraft's station keeping controllers: each one
    that ran out of propellant, and a libration station keeping's planned
    times with no burn (LP-22)."""
    found = []
    for what, controller in (("station keeping", handle.station_keeping_controller),
                             ("GEO station keeping", handle.geo_station_keeping_controller),
                             ("libration station keeping", handle.libration_station_keeping_controller)):
        depleted_at_s = getattr(controller, "depletedAtS", None)
        if depleted_at_s is not None:
            found.append(Finding(f"{name}: {what} ran out of propellant at t = {depleted_at_s / 86400.0:.2f} days; "
                                 "no further burns were made", "run.propellant_depleted",
                                 actual=f"empty at {depleted_at_s / 86400.0:.2f} days"))
    failures = getattr(handle.libration_station_keeping_controller, "planningFailures", [])
    if failures:
        first_s, reason = failures[0]
        found.append(Finding(f"{name}: libration station keeping planned no burn {len(failures)} time(s), first at "
                             f"t = {first_s / 86400.0:.2f} days ({reason})", "libration.station_keeping_unplanned",
                             actual=f"{len(failures)}"))
    return found


class SimulationService:
    """One instance per run -- create a fresh :class:`SimulationService`
    for each :class:`Scenario` you execute rather than reusing one across
    structurally different scenarios (mirrors Basilisk's own
    ``SimBaseClass``, which is not designed to be reset and rebuilt).
    """

    def __init__(self, scenario: Scenario, simulation_class: type | None = None,
                 model_base_dir: str | None = None, record_orientation: bool = False, plan=None,
                 density_scale: bool = False, wheel_torque_bias: tuple = (), journal: bool = False,
                 loop_margin: dict | None = None, wheel_plants: dict | None = None,
                 record_guidance: tuple = ()):
        self.scenario = scenario
        # {spacecraft name: factory}: a model put between that spacecraft's wheel torque command and its wheels,
        # such as the firmware of firmware in the loop (fil.closed_loop, slice FIL-19). The factory is called as
        # factory(sim, task_name, tag, wheels, command_msg, rw_state_effector, guid_msg) and returns the model
        # whose cmdOutMsg the wheels then read (it adds itself to the task). Every other run is built without it.
        self.wheel_plants_requested = dict(wheel_plants or {})
        # {spacecraft name: (gain, delay in steps)}: a gain and a delay between that spacecraft's attitude
        # controller and its actuators (engine.loop_margin), for the control margins analysis (I42-03).
        self.loop_margin_requested = dict(loop_margin or {})
        # The spacecraft whose attitude error the run records at each step of the flight software, with Basilisk's
        # recorder (analyses.controller_test, decision CTL-4).
        self.record_guidance = tuple(record_guidance)
        # The build journal (engine.build_journal, decision TR-88): each attribute that build() sets, with its
        # value and source. Only with journal=True; else build_journal.OFF, which keeps nothing.
        self.journal = build_journal.BuildJournal() if journal else build_journal.OFF
        # The level of the build summary that initialize() logs (engine.pipeline_export.summary_line, slice
        # TR-R2-12): INFO, so Run > Log shows it; a Monte Carlo case logs it at DEBUG (one line per case).
        self.build_summary_level = logging.INFO
        # The spacecraft whose wheels get a torque bias between the command and the wheels
        # (engine.wheel_torque_bias): a Monte Carlo run whose scenario disperses it (decision MC-46).
        self.wheel_torque_bias_requested = tuple(wheel_torque_bias)
        # Build a scale between the atmosphere and the drag (engine.density_scale): a Monte Carlo run whose
        # scenario disperses the density (decision MC-37). Every other run is built without it.
        self.density_scale_requested = density_scale
        self.density_scale = None  # the density_scale.DensityScale, after build, when requested and drag acts
        # A plan to fly (operations.plan.Plan; operations.execution builds its
        # executor in place of each planned spacecraft's fsw_mode guidance).
        self.plan = plan
        self._plan_keep_alive: list = []
        # Record the central body's and the Sun's positions and the central
        # body's orientation even when no thermal model or operations
        # section asks (the operations planner's propagation, O-03/O-04).
        self.record_orientation = record_orientation
        # The folder a 3D model's relative mesh paths are read from (the
        # app's or the command line's scenario folder); None: the scenario
        # file's own (see _model_base_dir).
        self.model_base_dir = model_base_dir
        # A SimBaseClass subclass to build with instead (sil.runner adds its
        # bridge right after the spacecraft's last flight-software module
        # this way); None: SimBaseClass itself.
        self._simulation_class = simulation_class
        self.scSim: SimulationBaseClass.SimBaseClass | None = None
        self.mu: float | None = None
        # A live_view.LiveFeed: the 3D View shows the run as it goes. Its
        # probe (live_view.attach) is added by initialize(), only then.
        self.live_feed = None
        self._live_probe = None
        # A ground_link.session.GroundLinkSession: the run sends its telemetry to a ground tool. Its modules are
        # added by initialize(), only then.
        self.ground_link = None
        # A cfs.session.CfsSession: the run is on the Software Bus of a cFS. Its modules are added by initialize().
        self.cfs = None
        self.sil_bridges: dict = {}  # spacecraft -> the bridge to its program, in a SIL run (sil.runner)
        # An engine.run_control.DebugSession: a debug run (decision TR-4, slice TR-R5-01). Its parts (the
        # watch probe, the Cancel event) are added by initialize(), only then; a normal run builds none.
        self.debug = None
        # (spacecraft name, t [s]) once a spacecraft with drag re-entered;
        # the run stopped there rather than integrate it through the Earth
        self.reentry: tuple | None = None
        # (run start, end of the Earth orientation files' coverage) [naive
        # UTC] while ITRF93 is used: check_stop_time() keeps a run inside it
        self._earth_orientation_span: tuple | None = None
        # (run start, end of the space weather loaded for drag) [naive UTC]:
        # past it Basilisk holds the last day's values, so check_stop_time()
        # keeps a run inside it too
        self._space_weather_span: tuple | None = None
        # (run start, end of the ephemeris it asks SPICE for, its name) [naive
        # UTC] when a body other than the central one is tracked, or a small
        # body is central: past it SPICE stops the process (audit SIM-02), so
        # check_stop_time() keeps a Mission Sequence inside it
        self._ephemeris_span: tuple | None = None
        self._recorded_params: list = []  # effective_config.RecordedParams of this build
        self._device_parameters: dict = {}  # Basilisk factory values of its wheels and thrusters
        self._space_weather_warnings: list[str] = []  # what the resolved space weather is built from
        self._model_warnings: list[str] = []  # environment models used outside their validity
        self._data_files: dict[str, dict[str, object]] = {}  # reference data used, for RunProvenance
        self._rng_seeds: dict[str, int] = {}  # each model's derived RNGSeed, for RunProvenance
        self._earth_orientation_notes: list[str] = []
        self._geodetic_proxies: list = []
        self._mid_step_states: dict = {}  # {spacecraft name: engine.mid_step.MidStepState}, dp87 only
        self._env_planet_orientation: Any = None  # the proxy's planet orientation in an environment task of its own
        self.earth_frame = "IAU_EARTH"
        self._run_started_utc: str | None = None  # set by build() -- see RunProvenance
        # Set below, during gravity setup, only when a real J2 term is
        # actually being modeled for the central body -- see that
        # assignment's own comment and _mean_elements()'s docstring for
        # why mean-element series are skipped entirely otherwise (None
        # here means "don't compute/publish .orbit_elements_mean.* for
        # this run").
        self.mean_elements_req: float | None = None
        self.mean_elements_j2: float | None = None
        self._handles: dict[str, _SpacecraftHandle] = {}
        # Per-spacecraft (sample count, osculating elements, mean elements)
        # already computed -- see _orbit_elements.
        self._element_cache: dict[str, tuple] = {}
        # Real, reproduced-against-a-real-build requirement: CSSConstellation
        # does not own the CoarseSunSensor Python objects assigned to its
        # sensorList, only a reference -- if nothing keeps them alive past
        # build(), Basilisk segfaults inside InitializeSimulation() on a
        # dangling reference (see engine.fsw.build_css_sun_estimation's own
        # docstring).
        self._css_estimation_devices: list = []
        # (flight-software copy, sensor) of each faulted sun sensor or
        # magnetometer: the copy takes the sensor's seed in initialize()
        # (engine.seeds.link_seeds, decision SF-1)
        self._seed_links: list = []
        self._sun_state_out_msg = None
        # (spacecraft, [(sensorThermal module, raw inputs)]): the sensors'
        # solar flux is set in initialize(), once the Sun's distance is known
        self._sensor_thermal_models: list = []
        # Set in build() for a small central body (engine.small_bodies).
        self.small_body = None
        self.small_body_shape = None
        self._central_body_recorder = None
        self._shadow_copy = None
        self._ground_locations: dict[str, object] = {}
        self._mag_field_model = None
        self._access_recorders: dict[tuple, object] = {}  # (ground_station_name, spacecraft_name) -> recorder
        self._ground_station_latitudes: dict[str, tuple] = {}  # name -> (geocentric, geodetic) [rad]
        self._ground_station_positions: dict[str, np.ndarray] = {}  # name -> [m] r_LP_P, in the central body's frame
        self._access_out_msgs: dict[tuple, object] = {}  # (ground_station_name, spacecraft_name) -> accessOutMsg
        self._geodetic_access: dict[str, object] = {}  # ground station -> engine.geodetic_access.GeodeticAccess
        self._eclipse_object = None  # Phase 4: only built if some spacecraft has power or station_keeping configured
        self._own_eclipses: list = []  # dynamics.shadowing_bodies "tracked_bodies": one eclipse module per other body
        self._combined_eclipses: list = []  # their CombinedEclipse, one per spacecraft (kept alive)
        self._run_models: dict = {}  # the models of this run other than the defaults (provenance "models")
        # [s] The time flown before this run: a long run's earlier segments (engine.long_run sets it), for
        # the solar panels' time in orbit (power.degradation).
        self.mission_elapsed_offset_s = 0.0
        self._record_eclipses = False  # built anyway when the Sun is tracked: every spacecraft's eclipses are recorded
        # The Mission Sequence's impulsive burns (record_impulsive_burn): spacecraft -> [(t [s], r [m],
        # v before [m/s], delta-V [m/s])], recorded as the {sc}.impulsive_burn.* series (audit 2026-12 SIM-04).
        self._impulsive_burns: dict[str, list[tuple[float, np.ndarray, np.ndarray, np.ndarray]]] = {}

    def _state_times(self, times_ns) -> tuple[np.ndarray, np.ndarray]:
        """``(t [s], kept)`` of a recorder of a module that runs before the
        spacecraft in the dynamics task (the eclipse, the solar panels, the
        battery's power, the atmosphere's density): :func:`state_sample_times`
        with this run's step and integrator. The panels read the eclipse at
        mid-step with dp87, rkf78 and rkf45, so their power takes its stamp; their
        Sun angle comes from the start-of-step attitude, which changes slowly
        (decision MSE-2)."""
        sim_settings = self.scenario.sim_settings
        return state_sample_times(times_ns, macros.sec2nano(sim_settings.dynamics_task_rate_s),
                                  mid_step=sim_settings.integrator in MID_STEP_INTEGRATORS)

    def _environment_times(self, times_ns) -> tuple[np.ndarray, np.ndarray]:
        """``(t [s], kept)`` of a recorder of the environment (the eclipse,
        the atmosphere's density). In the dynamics task: :meth:`_state_times`.
        In an environment task of its own the recorder runs after the
        environment, which read the state of its own tick: each sample keeps
        that time, or with dp87 and rkf78 that time plus half the
        environment's step, the state it read (decision TRATE-2)."""
        sim_settings = self.scenario.sim_settings
        if not sim_settings.separate_task(sim_settings.environment_task_rate_s):
            return self._state_times(times_ns)
        times_ns = np.asarray(times_ns, dtype=np.int64).reshape(-1)
        shift_ns = (macros.sec2nano(sim_settings.environment_rate_s()) // 2
                    if sim_settings.integrator in MID_STEP_INTEGRATORS else 0)
        return (times_ns + shift_ns) * 1e-9, np.ones(times_ns.size, dtype=bool)

    def record_impulsive_burn(self, spacecraft: str, r_m, v_before_m_s, delta_v_m_s) -> None:
        """Keeps an impulsive burn that ``engine.mission_engine`` applied now:
        the position, the velocity before it and the delta-V executed, all
        in N. They become the ``<spacecraft>.impulsive_burn.*`` series, where
        a CCSDS OEM starts a new segment (audit 2026-12 SIM-04). A burn
        before the first recorded sample (a maneuver ahead of any propagate)
        is not a break in the record: it is left out."""
        handle = self._handles.get(spacecraft)
        if handle is None or not len(handle.recorder.times()):
            return
        t_s = float(self.scSim.TotalSim.CurrentNanos) * macros.NANO2SEC  # [s]
        self._impulsive_burns.setdefault(spacecraft, []).append(
            (t_s, np.array(r_m, dtype=float), np.array(v_before_m_s, dtype=float), np.array(delta_v_m_s, dtype=float)))
        if self.live_feed is not None:
            self.live_feed.burned(spacecraft, float(np.linalg.norm(delta_v_m_s)))

    @property
    def spacecraft_handles(self) -> dict[str, _SpacecraftHandle]:
        """Read-only view of this run's per-spacecraft handles (``sc_object``,
        recorders, ...), keyed by spacecraft name. Only populated after
        :meth:`build`. ``engine.monte_carlo`` uses this to attach dispersion
        accessor methods to the sim object -- everything else should go
        through :meth:`run`'s :class:`~spacemissionstudio.engine.results.ResultSet`
        instead.
        """
        return dict(self._handles)

    @property
    def access_messages(self) -> dict[tuple[str, str], object]:
        """The access message of each (ground station, spacecraft), after :meth:`build`."""
        return dict(self._access_out_msgs)

    @property
    def sun_is_tracked(self) -> bool:
        """Whether this run has the Sun's position, after :meth:`build`."""
        return self._sun_state_out_msg is not None

    @build_journal.journaled
    def build(self, initialize: bool = True) -> None:
        """Assemble the Basilisk simulation from ``self.scenario`` without
        running it. Safe to call at most once per instance (see the class
        docstring); :meth:`run` calls this automatically if it hasn't been
        called yet. While it builds, ``self.journal`` is the active build
        journal (``engine.build_journal.record`` writes to it), and so in
        :meth:`initialize`.

        Args:
            initialize: when ``True`` (the default), calls
                ``InitializeSimulation()``/``ConfigureStopTime()`` before
                returning, exactly as Phase 0/1/2 always did. Pass
                ``False`` only when the caller needs to mutate the built
                sim (e.g. apply Monte Carlo dispersions -- see
                ``engine/monte_carlo.py``) BEFORE those are called; the
                caller is then responsible for calling them itself once
                ready.
        """
        if self.scSim is not None:
            raise SimulationServiceError(
                "build() was already called on this SimulationService -- create a new instance per run"
            )

        # Captured here, not lazily in _extract_results(), so it reflects
        # when this run actually STARTED (build() is called exactly once,
        # immediately before ExecuteSimulation() in every call path --
        # run()/run_live()/MissionEngine.run() -- see RunProvenance's own
        # docstring for why this matters).
        self._run_started_utc = datetime.now(UTC).isoformat()
        self._dependency_versions = dependencies.dependency_versions()
        self._scenario_sha256 = output_provenance.scenario_sha256(self.scenario)
        version_note = dependencies.basilisk_check(Basilisk.__version__)
        if version_note:
            _logger.warning("%s", version_note)

        scenario = self.scenario
        scenario.validate()  # re-validate: the scenario object may have been mutated after load
        # Solar-array degradation (power.degradation): checked before anything is built.
        try:
            degradation = solar_degradation.from_scenario(scenario)
        except solar_degradation.DegradationError as exc:
            raise SimulationServiceError(str(exc)) from exc
        if degradation is not None and any(sc.power is not None for sc in scenario.spacecraft):
            choice = solar_degradation.CHOICE
            self._run_models[choice] = model_registry.record(model_registry.model(choice, degradation.model))
        # From here on the engine's reads of the open params are noted: the
        # defaults it applies are the run's effective configuration (Phase 2c).
        self._recorded_params = effective_config.record(scenario)
        gravity = scenario.gravity
        sim_settings = scenario.sim_settings

        run_integrator = scenario.run_integrator()
        if run_integrator != sim_settings.integrator:
            _logger.info("this run uses the %s integrator instead of %s: it has thrusters that fire in pulses, and "
                         "%s gives a pulse shorter than a dynamics step the wrong strength",
                         run_integrator, sim_settings.integrator, sim_settings.integrator)
        integrator_cls = _INTEGRATORS.get(run_integrator)
        if integrator_cls is None:  # unreachable if sim_settings.validate() passed; kept for a clear error anyway
            raise SimulationServiceError(
                f"integrator {sim_settings.integrator!r} has no engine.service mapping "
                f"(known: {sorted(_INTEGRATORS)})"
            )
        ctx = _BuildContext(scenario=scenario, gravity=gravity, sim_settings=sim_settings,
                            degradation=degradation, integrator_cls=integrator_cls)
        self._build_simulation(ctx)
        self._build_gravity(ctx)
        self._build_spice(ctx)
        self._build_earth_orientation(ctx)
        self._build_planet_rotation(ctx)
        self._build_ground_stations(ctx)
        self._build_analysis_recorders(ctx)
        self._build_magnetic_field(ctx)
        self._build_eclipse(ctx)
        self._build_atmosphere(ctx)
        self._flights: dict[str, approach.Flight] = {}  # the approaches, by docking
        for sc_index, sc_config in enumerate(scenario.spacecraft):
            self._build_spacecraft(ctx, sc_index, sc_config)
        self._build_dockings(ctx)
        self._build_joint_loads(ctx)
        self._build_phasing_keeping(ctx)
        self._build_roe_formations(ctx)
        self._build_optical_navigation(ctx)
        self._build_landmark_navigation(ctx)
        self._build_access(ctx)
        self._connect_attitude_timelines(ctx)
        self._build_comms_arbitration(ctx)
        self._build_data_handling(ctx)

        # Every controller's own Python-side telemetry thins to the same
        # sim_settings.record_interval_s as the Basilisk recorders above.
        for handle in self._handles.values():
            for controller in (handle.station_keeping_controller, handle.geo_station_keeping_controller,
                               handle.libration_station_keeping_controller,
                               handle.phasing_keeping_controller, handle.roe_formation_controller,
                               handle.constant_thrust_controller, handle.finite_burn_controller,
                               handle.comms_pointing_arbitrator,
                               handle.plan_executor.arbitrator if handle.plan_executor is not None else None,
                               handle.attitude_timeline, handle.mode_manager):
                if controller is not None:
                    controller.logThinner.intervalS = sim_settings.record_interval_s
                    if build_journal.enabled():
                        build_journal.record(controller, "logThinner.intervalS", controller.logThinner.intervalS,
                                             build_journal.FIELD, "sim_settings.record_interval_s (0: every step)",
                                             unit="s")

        self.dyn_task_name = ctx.dyn_task_name
        self.env_task_name = ctx.env_task_name
        self.fsw_task_name = ctx.fsw_task_name
        self._apply_overrides()
        if initialize:
            self.initialize()

    def _apply_overrides(self) -> None:
        """Apply ``scenario.overrides`` to the built simulation, last, so
        each replaces what the build made (transparency R6, decisions OV-1
        to OV-9). ``override_records`` keeps what each did."""
        self.override_records: list[dict] = []
        if not self.scenario.overrides:
            return
        from . import overrides as override_engine

        try:
            self.override_records = override_engine.apply(
                self.scSim, self.scenario.overrides, self._model_base_dir() or ".",
                self.scenario.sim_settings.duration_days * 86400.0)  # [s]
        except override_engine.OverrideError as error:
            raise SimulationServiceError(str(error)) from None

    def _build_simulation(self, ctx: _BuildContext) -> None:
        """Create the simulation, its dynamics process and the dynamics task."""
        sim_settings = ctx.sim_settings
        # sim_settings.dynamics_task_rate_s is also how often the SPICE
        # planet states the gravity model uses are refreshed (the SPICE
        # interface runs on this task). Inside a step Basilisk extrapolates
        # the planet orientation linearly (GravBodyData::computeGravityInertial),
        # which is not a rotation and stretched every gravity evaluation by
        # about (omega dt)^2 / 2: in two-body runs the error grew with the
        # square of this rate (Phase 3: 148 m after one day at 10 s, 1.2 km
        # at 30 s, in a 400 km orbit) whatever the integrator tolerance.
        # engine.planet_rotation now gives the gravity model the mid-step
        # orientation instead (two-body at 10 s: < 1 mm per day against
        # Kepler); the planet positions need no correction because zeroBase
        # puts the central body at the origin.
        self.scSim = (self._simulation_class or SimulationBaseClass.SimBaseClass)()
        dyn_process = self.scSim.CreateNewProcess("dynProcess", priority=100)
        dyn_task_name = "dynTask"
        dyn_period_ns = macros.sec2nano(sim_settings.dynamics_task_rate_s)
        dyn_process.addTask(self.scSim.CreateNewTask(dyn_task_name, dyn_period_ns))
        # The integrator's step is the period of the dynamics task (a task, not a module: its name is the tag).
        build_journal.record(dyn_task_name, "TaskData.TaskPeriod", dyn_period_ns, build_journal.FIELD,
                             "sim_settings.dynamics_task_rate_s (s to ns)", unit="ns")
        ctx.dyn_process, ctx.dyn_task_name = dyn_process, dyn_task_name
        # The environment and the attitude flight software run in the
        # dynamics task unless they have a longer rate of their own. Then each
        # gets a task in the same process that runs after the dynamics task on
        # the ticks they share (a lower priority): the environment reads the
        # state the step has just reached and holds its output until its next
        # run; the flight software reads the sensors of that state, and the
        # actuators read its commands at the next dynamics step, as in the one
        # task (decisions TRATE-1 to TRATE-3).
        ctx.env_task_name = ctx.fsw_task_name = dyn_task_name
        for attribute, task_name, rate_s, priority, source in (
                ("env_task_name", ENVIRONMENT_TASK, sim_settings.environment_task_rate_s, ENVIRONMENT_TASK_PRIORITY,
                 "sim_settings.environment_task_rate_s (s to ns)"),
                ("fsw_task_name", FSW_TASK, sim_settings.fsw_task_rate_s, FSW_TASK_PRIORITY,
                 "sim_settings.fsw_task_rate_s (s to ns)")):
            if not sim_settings.separate_task(rate_s):
                continue
            period_ns = macros.sec2nano(rate_s)
            dyn_process.addTask(self.scSim.CreateNewTask(task_name, period_ns), priority)
            build_journal.record(task_name, "TaskData.TaskPeriod", period_ns, build_journal.FIELD, source, unit="ns")
            setattr(ctx, attribute, task_name)

    def _build_gravity(self, ctx: _BuildContext) -> None:
        """Create the gravity bodies: the central body (a small body, a polyhedron, a spherical-harmonics
        field) and the third bodies; the J2 constants of the mean elements."""
        gravity = ctx.gravity
        grav_factory = simIncludeGravBody.gravBodyFactory()
        body_names = [gravity.central_body]
        for name in gravity.third_body_perturbers:
            if name not in body_names:
                body_names.append(name)
        small_body = small_bodies.body(gravity.central_body)
        self.small_body = small_body
        if small_body is None:
            grav_bodies = grav_factory.createBodies(body_names)
        else:
            # Created first, so its SPICE state is planetStateOutMsgs[0] as
            # body_names says; planetFrame, or the SPICE interface gives it
            # the next body's frame (a custom body records none).
            grav_bodies = {small_body.name: grav_factory.createCustomGravObject(
                small_body.name, mu=small_body.gm_m3_s2, radEquator=small_body.mean_radius_m,
                planetFrame=small_body.frame)}
            grav_bodies.update(grav_factory.createBodies(body_names[1:]))
        central_body = grav_bodies[gravity.central_body]
        central_body.isCentralBody = True
        if build_journal.enabled():
            _journal_gravity_bodies(grav_bodies, gravity, small_body)
        if gravity.polyhedral_gravity:
            shape_file = small_bodies.shape_path(small_body) if small_body is not None else None
            if shape_file is None:
                raise SimulationServiceError(
                    f"the shape model of {small_body.title if small_body else gravity.central_body} is not "
                    "installed -- download it in Reference data, or run 'spacemissionstudio small-bodies --fetch'")
            central_body.usePolyhedralGravityModel(str(shape_file))
            build_journal.record(gravity_field.body_tag(gravity.central_body), "usePolyhedralGravityModel",
                                 str(shape_file), build_journal.FIELD,
                                 "gravity.polyhedral_gravity (the shape model of engine.small_bodies)")
            self.small_body_shape = polyhedron.load(shape_file)
            self._data_files["shape_model"] = dependencies.file_record(shape_file)

        self.gravity_field = None
        if gravity.central_body_degree > 0:
            if gravity.central_body not in gravity_field.FIELD_FILES:
                raise SimulationServiceError(
                    "spherical-harmonics gravity (gravity.central_body_degree > 0) has a field for "
                    f"{', '.join(sorted(gravity_field.FIELD_FILES))} only, not {gravity.central_body!r}; "
                    "set gravity.central_body_degree to 0 (point mass)."
                )
            # The field keeps its own reference radius (engine.gravity_field, SRelD K-04).
            self.gravity_field = gravity_field.attach(central_body, gravity.central_body,
                                                      gravity.central_body_degree, gravity.central_body_order)
            self._data_files["gravity_field"] = dependencies.file_record(self.gravity_field.path)
        mu = central_body.mu
        self.mu = mu
        self.grav_factory = grav_factory
        self.central_radius_m = central_body.radEquator  # [m] for the re-entry warning

        if gravity.central_body == "earth" and gravity.central_body_degree >= 2:
            # A real J2 (degree-2 zonal) term is only actually present in
            # the propagated dynamics once spherical-harmonics gravity is
            # active with degree >= 2 (the GGM03S field attached above)
            # -- a point-mass-only
            # central body has no J2 short-period oscillation in its
            # simulated motion for clMeanOscMap to remove, so computing
            # "mean elements" there would inject an artificial correction
            # rather than strip out a real one. central_body.radEquator is
            # the exact equatorial radius this run's own gravity model
            # uses (not a separately-looked-up constant, so it can never
            # drift out of sync with it); J2_EARTH is Basilisk's own
            # standard constant (orbitalMotion.py), matching the standard
            # value (~1.08263e-3) to the precision this first-order theory
            # needs.
            self.mean_elements_req = central_body.radEquator
            self.mean_elements_j2 = orbitalMotion.J2_EARTH
        ctx.body_names = body_names
        ctx.small_body = small_body
        ctx.grav_factory = grav_factory
        ctx.central_body = central_body
        ctx.mu = mu

    def _build_spice(self, ctx: _BuildContext) -> None:
        """Create the SPICE interface and load a small body's ephemeris."""
        scenario, small_body, grav_factory = ctx.scenario, ctx.small_body, ctx.grav_factory
        spice_time_string = time_system.utc_iso_to_spice_string(scenario.epoch_utc)
        # DE440 (decision EPH-2): the cached kernels without de430.bsp, then NAIF's de440.bsp from where the
        # user installed it, so the planets come from the one ephemeris chosen.
        planetary = None
        loaded = kernels.DEFAULT_KERNELS
        if scenario.sim_settings.ephemeris != ephemerides.DEFAULT:
            ephemeris = ephemerides.DOWNLOADABLE[scenario.sim_settings.ephemeris]
            planetary = ephemerides.installed(ephemeris.name)
            if planetary is None:
                raise SimulationServiceError(
                    f"the planetary ephemeris {ephemeris.name} ({ephemeris.file_name}) is not installed -- download "
                    "it in Reference data, or run 'spacemissionstudio ephemeris --fetch'")
            loaded = tuple(kernel for kernel in kernels.DEFAULT_KERNELS if kernel != kernels.PLANETARY_KERNEL)
        self.spice_object = kernels.build_spice_interface(grav_factory, spice_time_string, kernels=loaded,
                                                          epoch_in_msg=True)
        if build_journal.enabled():
            _journal_spice(self.spice_object, grav_factory.gravBodies, spice_time_string, loaded)
        for status in kernels.cached_statuses(loaded):
            self._data_files[f"spice:{status.filename}"] = dependencies.file_record(status.path)
        if planetary is not None:
            planetary_path = Path(planetary.path)
            self.spice_object.loadSpiceKernel(planetary_path.name, str(planetary_path.parent) + os.sep)
            build_journal.record(self.spice_object, "loadSpiceKernel", [planetary_path.name], build_journal.FIELD,
                                 "sim_settings.ephemeris (the SPK of engine.ephemerides)")
            self._data_files[f"spice:{planetary_path.name}"] = dependencies.installed_file_record(
                planetary.path, planetary.sha256, source=planetary.source)
        if small_body is not None:
            installed_spk = small_bodies.installed(small_body.name)
            if installed_spk is None:
                raise SimulationServiceError(
                    f"the ephemeris of {small_body.title} ({small_body.spk_name}) is not installed -- download "
                    "it in Reference data, or run 'spacemissionstudio small-bodies --fetch'")
            spk_path = Path(installed_spk.path)
            self.spice_object.loadSpiceKernel(spk_path.name, str(spk_path.parent) + os.sep)
            # A method that loads: each call is one more entry, and all of them hold.
            build_journal.record(self.spice_object, "loadSpiceKernel", [spk_path.name], build_journal.FIELD,
                                 "gravity.central_body (the SPK of engine.small_bodies)")
            self._data_files[f"spice:{spk_path.name}"] = dependencies.installed_file_record(
                installed_spk.path, installed_spk.sha256, source=installed_spk.source)
        self._ephemeris_span = _ephemeris_span(scenario)

    def _build_earth_orientation(self, ctx: _BuildContext) -> None:
        """Choose the Earth-fixed frame: ITRF93 from the IERS files that cover the run, else IAU_EARTH, with
        the notes that say which."""
        scenario, gravity, sim_settings, body_names = ctx.scenario, ctx.gravity, ctx.sim_settings, ctx.body_names
        # Earth-fixed frame: ITRF93 from the IERS-based NAIF Earth PCKs when
        # installed (engine.earth_orientation, ECSS-E-ST-10-09C 5.4.9f),
        # else Basilisk's default IAU_EARTH. Combined file first, so the
        # high-precision one, loaded last, takes precedence.
        self.earth_frame = earth_orientation.FALLBACK_EARTH_FRAME
        if "earth" in body_names:
            start_utc = parse_epoch_utc(scenario.epoch_utc)
            if start_utc.tzinfo is not None:
                start_utc = start_utc.astimezone(UTC).replace(tzinfo=None)
            end_utc = start_utc + timedelta(days=sim_settings.duration_days)
            installed_eop = earth_orientation.installed()
            # Only files that cover the whole run: outside every loaded
            # Earth PCK, SPICE stops the process (audit of 2026-10-27, R1)
            eop_kernels = earth_orientation.covering(installed_eop, start_utc, end_utc)
            for eop in eop_kernels:
                eop_path = Path(eop.path)
                self.spice_object.loadSpiceKernel(eop_path.name, str(eop_path.parent) + os.sep)
                self._data_files[f"earth_orientation:{eop_path.name}"] = dependencies.installed_file_record(
                    eop.path, eop.sha256, source=eop.source, last_datum_utc=eop.last_datum_utc)
            if eop_kernels:
                self._earth_orientation_span = (start_utc, earth_orientation.covered_until(eop_kernels, start_utc))
                self.earth_frame = earth_orientation.EARTH_FIXED_FRAME
                self.spice_object.planetFrames = [self.earth_frame if name == "earth" else "" for name in body_names]
                if build_journal.enabled():
                    build_journal.record(self.spice_object, "loadSpiceKernel", [Path(eop.path).name for eop in eop_kernels],
                                         build_journal.ENGINE_DEFAULT, "engine.earth_orientation: the installed IERS "
                                         "Earth PCKs that cover the run (combined file first)")
            if installed_eop and not eop_kernels:
                self._earth_orientation_notes = [Finding(
                    f"Earth orientation: IAU rotation model; the installed IERS files cover "
                    f"{earth_orientation.coverage_text(installed_eop)}, not this run", "earth_orientation.not_covered",
                    actual=f"files cover {earth_orientation.coverage_text(installed_eop)}")]
            else:
                self._earth_orientation_notes = earth_orientation.notes(start_utc, end_utc, eop_kernels)
            if not eop_kernels and gravity.central_body == "earth" and gravity.central_body_degree > 0:
                # Phase 3 V-04: degree 20 at 400 km is ~160 m from GMAT after a day with IAU_EARTH
                why = "the IERS files do not cover this run" if installed_eop else "no IERS data"
                self._earth_orientation_notes.append(Finding(
                    f"Earth gravity field oriented by the IAU model ({why}): ~160 m/day "
                    "position error at degree 20, 400 km",
                    "earth_orientation.not_covered" if installed_eop else "earth_orientation.none"))

    def _build_planet_rotation(self, ctx: _BuildContext) -> None:
        """Put the SPICE states relative to the central body and give the gravity model the planet orientation
        at mid-step."""
        gravity = ctx.gravity
        sim_settings = ctx.sim_settings
        dyn_task_name = ctx.dyn_task_name
        body_names = ctx.body_names
        grav_factory = ctx.grav_factory
        # Re-zero every SPICE ephemeris output on the central body (SPICE's
        # own observer/"zeroBase" concept -- see spiceInterface.cpp's
        # spkezr_c call, which queries each body's state relative to
        # `zeroBase`, defaulting to the solar system barycenter "SSB").
        # Without this, GravityEffector::updateInertialPosAndVel() (see
        # gravityEffector.cpp) computes r_BN_N/v_BN_N as the CENTRAL BODY'S
        # OWN (SSB-relative, heliocentric-scale) position/velocity PLUS the
        # true central-body-relative integrated state, because it adds
        # r_CN_N (the central body's own SPICE position) on top of the
        # propagated r_BF_N whenever a central body is set -- every
        # consumer of r_BN_N/v_BN_N in this codebase (osculating-element
        # computation below, engine/orbit_maintenance.py's controllers,
        # engine/fsw.py's hillPoint/velocityPoint) assumes r_BN_N is
        # purely central-body-relative, which is only true when the
        # central body's own SPICE position is zero. Setting zeroBase to
        # the central body makes exactly that true (the central body's own
        # planetStateOutMsg reports (0, 0, 0) relative to itself), the
        # same fix Basilisk's own official example applies for the same
        # reason -- see examples/scenarioHohmann.py's
        # `gravFactory.spiceObject.zeroBase = 'Earth'` (SPICE body-name
        # lookup is case-insensitive, so the lowercase
        # gravity.central_body value used here resolves the same way).
        if build_journal.enabled():
            if self.earth_frame == earth_orientation.EARTH_FIXED_FRAME:
                build_journal.record(self.spice_object, "planetFrames", list(self.spice_object.planetFrames),
                                     build_journal.ENGINE_DEFAULT, f"engine.earth_orientation: {self.earth_frame} for "
                                     "the Earth, from the IERS files that cover the run; \"\" keeps a body's frame")
            else:
                build_journal.record(self.spice_object, "planetFrames", list(self.spice_object.planetFrames),
                                     build_journal.BASILISK_DEFAULT, "simIncludeGravBody.gravBodyFactory: the IAU frame "
                                     "of each body")
        self.spice_object.zeroBase = gravity.central_body
        build_journal.record(self.spice_object, "zeroBase", gravity.central_body, build_journal.FIELD,
                             "gravity.central_body (each SPICE state relative to the central body)")
        self.scSim.AddModelToTask(dyn_task_name, self.spice_object, 500)
        # The gravity model reads the planet orientation at mid-step, not
        # Basilisk's linear extrapolation of it (engine.planet_rotation).
        self._planet_orientation_modules = planet_rotation.attach(
            self.scSim, dyn_task_name, self.spice_object, grav_factory.gravBodies, body_names,
            sim_settings.dynamics_task_rate_s, exact=sim_settings.integrator == integrators.NAME,
            turns=gravity_field.frame_turns(gravity.central_body, gravity.central_body_degree))
        if build_journal.enabled():
            for orientation in self._planet_orientation_modules:
                name = orientation.ModelTag.removeprefix("midStepOrientation_")
                build_journal.record(gravity_field.body_tag(name), "planetBodyInMsg",
                                     f"{orientation.ModelTag}.planetOutMsg", build_journal.ENGINE_DEFAULT,
                                     f"engine.planet_rotation: the SPICE state of {name!r} at mid-step")
                build_journal.record(orientation, "planetInMsg", _spice_link(body_names, name),
                                     build_journal.ENGINE_DEFAULT, f"engine.planet_rotation: the SPICE state of {name!r}")
                build_journal.record(orientation, "shift_s", orientation.shift_s, build_journal.FIELD,
                                     "sim_settings.dynamics_task_rate_s (minus half the step: the orientation at "
                                     "mid-step)", unit="s")
                if orientation.frame_turn is not None:
                    build_journal.record(orientation, "frame_turn", orientation.frame_turn,
                                         build_journal.ENGINE_DEFAULT, "engine.gravity_field.frame_turns: the axes "
                                         "of SPICE's IAU frame to those of the body's gravity field")

    def _build_ground_stations(self, ctx: _BuildContext) -> None:
        """Keep the SPICE messages of the tracked bodies and build every ground station."""
        scenario = ctx.scenario
        gravity = ctx.gravity
        dyn_task_name = ctx.dyn_task_name
        body_names = ctx.body_names
        small_body = ctx.small_body
        central_body = ctx.central_body
        # -- Phase 2 shared (scenario-level) infrastructure, built once before
        # the per-spacecraft loop below: the "sun" SPICE ephemeris message
        # (for simpleNav's vehSunPntBdy / coarse_sun_sensor -- only present
        # if "sun" is actually SPICE-tracked, see engine.fsw's docstring for
        # why this is a precondition rather than something added silently),
        # locationPointing's ground-station targets, and a shared Earth
        # magnetic-field model for any magnetometer sensors.
        if "sun" in body_names:
            self._sun_state_out_msg = self.spice_object.planetStateOutMsgs[body_names.index("sun")]

        # Every SPICE-tracked body's own SpicePlanetStateMsg, by name -- the
        # general form of the sun-specific message above, used by
        # fsw_params['target_body'] (any of gravity.central_body/
        # third_body_perturbers) to build a dedicated
        # fsw.build_ephemeris_converter() for direct celestial-body
        # pointing. Scenario.validate() already guarantees target_body is
        # one of body_names whenever it's set.
        self._planet_state_out_msgs: dict[str, object] = {
            name: self.spice_object.planetStateOutMsgs[idx] for idx, name in enumerate(body_names)
        }

        central_body_state_out_msg = self.spice_object.planetStateOutMsgs[body_names.index(gravity.central_body)]
        if small_body is not None:
            # Its orientation, sampled with the spacecraft, for positions in its frame.
            self._central_body_recorder = self._record(central_body_state_out_msg)
            self.scSim.AddModelToTask(dyn_task_name, self._central_body_recorder)

        # Phase 3: every ground station is built (used as both a possible
        # locationPointing target and an access-analysis station), not just
        # ones a spacecraft's fsw_params actually targets -- access analysis
        # is a per-station question independent of pointing.
        for gs_config in scenario.ground_stations:
            ground_location = fsw.build_ground_location(
                self.scSim, dyn_task_name, gs_config, central_body.radEquator,
                central_body_state_out_msg, sc_state_out_msgs=[], central_body=gravity.central_body,
            )
            self._ground_locations[gs_config.name] = ground_location
            if build_journal.enabled():
                _journal_ground_station(ground_location, scenario.ground_stations.index(gs_config),
                                        _spice_link(body_names, gravity.central_body))
            ellipsoid = geodesy.ellipsoid_for(gravity.central_body, central_body.radEquator)
            r_LP_P = geodesy.geodetic_to_pcpf(math.radians(gs_config.latitude_deg),
                                              math.radians(gs_config.longitude_deg), gs_config.altitude_m, ellipsoid)
            # (geocentric, geodetic) latitude: Basilisk reports geocentric
            # elevation/azimuth; the recorded series are geodetic.
            self._ground_station_positions[gs_config.name] = np.asarray(r_LP_P, dtype=float)
            self._ground_station_latitudes[gs_config.name] = (geodesy.geocentric_latitude(r_LP_P),
                                                              math.radians(gs_config.latitude_deg))
            # Access is decided on the geodetic elevation (engine.geodetic_access, audit 2026-12 SIM-08):
            # Basilisk's geocentric test passes every sample.
            ground_location.minimumElevation = -math.pi / 2.0  # [rad]
            if build_journal.enabled():
                build_journal.record(ground_location, "minimumElevation", ground_location.minimumElevation,
                                     build_journal.ENGINE_DEFAULT, "engine.geodetic_access: -90 deg; geodeticAccess_"
                                     f"{gs_config.name} applies ground_stations[{scenario.ground_stations.index(gs_config)}]"
                                     ".min_elevation_deg to the geodetic elevation", unit="rad")
        self._check_atmospheric_loss(scenario)
        ctx.central_body_state_out_msg = central_body_state_out_msg

    def _build_analysis_recorders(self, ctx: _BuildContext) -> None:
        """Record what the model analyses, the thermal analysis and the operations planner take from a run."""
        scenario = ctx.scenario
        gravity = ctx.gravity
        dyn_task_name = ctx.dyn_task_name
        central_body = ctx.central_body
        central_body_state_out_msg = ctx.central_body_state_out_msg
        # Model analyses after the run (analyses.run_analyses): the central body's, the Sun's and the
        # Moon's positions and the stations', recorded only when a spacecraft asks for one.
        self._analysis_recorders: dict = {}
        analyses = any(_runs_model_analyses(sc) for sc in scenario.spacecraft)
        # The thermal analysis after the run (thermal/): the central body's and the Sun's
        # positions, and the central body's orientation (decision T-16).
        # The operations planner (operations/) takes the same from a run (decision O-04).
        self._records_orientation = (any(sc.thermal is not None for sc in scenario.spacecraft)
                                     or getattr(scenario, "operations", None) is not None
                                     or self.record_orientation)
        sources: dict = {}
        if analyses or self._records_orientation:
            sources = {f"ephemeris.{body}": self._planet_state_out_msgs[body]
                       for body in dict.fromkeys((gravity.central_body, "sun", "moon"))
                       if body in self._planet_state_out_msgs}
        # The links after the run (engine.links, schema 12) need the inertial positions of their ground
        # ends and the ephemerides of the bodies that block them: recorded only when a link needs one.
        sources.update({f"ephemeris.{body}": self._planet_state_out_msgs[body]
                        for body in links.needed_bodies(scenario)})
        stations = set(self._ground_locations) if analyses else set(links.needed_stations(scenario))
        sources.update({f"{gs}.station": location.currentGroundStateOutMsg
                        for gs, location in self._ground_locations.items() if gs in stations})
        if analyses:
            self._observer_locations = {}  # the brightness's observer sites, placed as ground stations are
            for sc in scenario.spacecraft:
                if sc.model_analyses is None or not sc.model_analyses.brightness:
                    continue
                for site in sc.model_analyses.observers:
                    if site.name in self._observer_locations or site.name in self._ground_locations:
                        continue
                    self._observer_locations[site.name] = fsw.build_ground_location(
                        self.scSim, dyn_task_name, site, central_body.radEquator, central_body_state_out_msg,
                        sc_state_out_msgs=[], central_body=gravity.central_body)
                    sources[f"{site.name}.station"] = self._observer_locations[site.name].currentGroundStateOutMsg
        for key, msg in sources.items():
            self._analysis_recorders[key] = self._record(msg)
            self.scSim.AddModelToTask(dyn_task_name, self._analysis_recorders[key])

    def _build_magnetic_field(self, ctx: _BuildContext) -> None:
        """Build the shared magnetic field when a spacecraft needs one: the Earth's WMM, or the dipole of Mercury
        or Jupiter (engine.magnetic_dipole)."""
        scenario = ctx.scenario
        gravity = ctx.gravity
        sim_settings = ctx.sim_settings
        body_names = ctx.body_names
        grav_factory = ctx.grav_factory
        central_body = ctx.central_body
        central_body_state_out_msg = ctx.central_body_state_out_msg
        needs_magnetometer = any(
            sensor.kind == "magnetometer" for sc in scenario.spacecraft for sensor in sc.sensors
        ) or any(sc.magnetic_momentum_management is not None or sc.detumble is not None
                 for sc in scenario.spacecraft) or any(
            _residual_dipole(sc) for sc in scenario.spacecraft) or any(  # model analyses' disturbance torques
            sc.fsw_mode == "momentumBias" and any(a.kind == "magnetic_torque_rod" for a in sc.actuators)
            for sc in scenario.spacecraft)  # engine.attitude_modes
        if needs_magnetometer and gravity.central_body in magnetic_dipole.SOURCES:
            self._mag_field_model = magnetic_dipole.build(self.scSim, ctx.env_task_name, gravity.central_body,
                                                          central_body_state_out_msg)
            if build_journal.enabled():
                magnetic_dipole.journal(self._mag_field_model, gravity.central_body,
                                        _spice_link(body_names, gravity.central_body))
        elif needs_magnetometer and gravity.central_body == "earth":
            self._mag_field_model = fsw.build_magnetic_field_wmm(
                self.scSim, ctx.env_task_name, central_body_state_out_msg, central_body.radEquator,
                epoch_in_msg=grav_factory.epochMsg,
            )
            self._data_files["magnetic_field"] = dependencies.file_record(kernels.cached_path(DataFile.MagneticFieldData.WMM))
            if build_journal.enabled():
                _journal_magnetic_field(self._mag_field_model, _spice_link(body_names, gravity.central_body))
            self._model_warnings.extend(environment_models.wmm_validity_warnings(
                scenario.epoch_utc, sim_settings.duration_days, kernels.cached_path(DataFile.MagneticFieldData.WMM)))

    def _build_eclipse(self, ctx: _BuildContext) -> None:
        """Build the shared eclipse model and the bodies that can shadow the Sun."""
        scenario = ctx.scenario
        gravity = ctx.gravity
        body_names = ctx.body_names
        small_body = ctx.small_body
        # Phase 4: power budget (schema.scenario.PowerConfig),
        # station-keeping's eclipse-gated reboost burn
        # (schema.scenario.StationKeepingConfig), and SRP (enable_srp,
        # below) all need the real eclipse shadow factor -- built once,
        # shared by every spacecraft that has ANY of them configured (see
        # the per-spacecraft loop below), exactly like the ground
        # locations/magnetic-field model above. Unlike the WMM
        # magnetic-field model, eclipse geometry isn't Earth-specific, so
        # this isn't gated on gravity.central_body == "earth".
        needs_eclipse = any(
            sc.power is not None or sc.station_keeping is not None or sc.enable_srp
            or any(sensor.kind == "thermal" for sensor in sc.sensors)
            for sc in scenario.spacecraft
        )
        # Events tab (UX/UI guidelines): every spacecraft's eclipses are
        # recorded whenever the Sun is tracked, even when nothing above
        # needs them. The eclipse model only writes messages; adding a
        # spacecraft to it changes no dynamics.
        self._record_eclipses = self._sun_state_out_msg is not None and gravity.central_body != "sun"
        # The bodies that can shadow the Sun: the central body, except in a
        # heliocentric run, where the Sun cannot shadow itself (audit L27)
        # and only the other tracked bodies can.
        # Which: dynamics.shadowing_bodies (engine.shadows). The default,
        # "central_body", is the list above; "tracked_bodies" gives every
        # other tracked body a module of its own.
        shadow_model = rule("shadowing_bodies", scenario)
        occulter_names, own_names, cannot_shadow = shadows.occulters(
            shadow_model, gravity.central_body, body_names, small_body.name if small_body is not None else None)
        if shadow_model != registry.default(shadows.CHOICE):
            self._run_models[shadows.CHOICE] = dict(model_registry.record(model_registry.model(shadows.CHOICE, shadow_model)),
                                                    bodies=occulter_names + own_names,
                                                    cannot_shadow=cannot_shadow)
            if cannot_shadow:
                self._model_warnings.append(Finding(
                    f"{', '.join(cannot_shadow)} cannot shadow the spacecraft: Basilisk's eclipse knows no radius "
                    f"for {'it' if len(cannot_shadow) == 1 else 'them'} ({shadows.CHOICE})", "run.cannot_shadow",
                    actual=", ".join(cannot_shadow)))
        if (needs_eclipse or self._record_eclipses) and occulter_names:
            if self._sun_state_out_msg is None:
                raise SimulationServiceError(
                    "a spacecraft has a power budget, station-keeping, SRP (enable_srp), or a 'thermal' sensor "
                    "configured, but 'sun' is not one of this scenario's SPICE-tracked bodies -- "
                    "simpleSolarPanel/the eclipse gate/SRP/sensorThermal needs a sun ephemeris. Add 'sun' to "
                    "gravity.third_body_perturbers."
                )
            from Basilisk.simulation import eclipse

            self._eclipse_object = eclipse.Eclipse()
            self._eclipse_object.ModelTag = "eclipse"
            self._eclipse_object.sunInMsg.subscribeTo(self._sun_state_out_msg)
            for name in occulter_names:
                if small_body is not None and name == small_body.name:
                    # A sphere of the body's mean radius casts its shadow:
                    # eclipse knows only planets by name (planet_rotation.RenamedPlanetState).
                    self._shadow_copy = planet_rotation.RenamedPlanetState(f"shadow_{name}", "custom")
                    self._shadow_copy.planetInMsg.subscribeTo(self._planet_state_out_msgs[name])
                    self.scSim.AddModelToTask(ctx.env_task_name, self._shadow_copy, 460)
                    self._eclipse_object.rEqCustom = small_body.mean_radius_m  # [m]
                    self._eclipse_object.addPlanetToModel(self._shadow_copy.planetOutMsg)
                    continue
                self._eclipse_object.addPlanetToModel(self._planet_state_out_msgs[name])
            self.scSim.AddModelToTask(ctx.env_task_name, self._eclipse_object, 370)
            for name in own_names:
                own = eclipse.Eclipse()
                own.ModelTag = f"eclipse_{name.replace(' ', '_')}"
                own.sunInMsg.subscribeTo(self._sun_state_out_msg)
                own.addPlanetToModel(self._planet_state_out_msgs[name])
                self.scSim.AddModelToTask(ctx.env_task_name, own, 370)
                self._own_eclipses.append(own)
            if build_journal.enabled():
                _journal_eclipse(self._eclipse_object, self._own_eclipses, occulter_names, own_names, shadow_model,
                                 body_names, gravity, small_body)

    def _build_atmosphere(self, ctx: _BuildContext) -> None:
        """Build the shared atmosphere and wind models of the drag."""
        scenario = ctx.scenario
        gravity = ctx.gravity
        sim_settings = ctx.sim_settings
        body_names = ctx.body_names
        grav_factory = ctx.grav_factory
        central_body_state_out_msg = ctx.central_body_state_out_msg
        # Phase 4: atmospheric drag (schema.scenario.SpacecraftConfig.enable_drag)
        # -- built once, shared by every spacecraft that enables it. Ported
        # from ../missionAnalysis/run_constellation_mission.py's identical
        # space-weather -> MSIS atmosphere -> drag-effector chain (NRLMSISE
        # -00, Earth-only, hence the central_body == "earth" requirement
        # below -- there is no non-Earth atmosphere model wired up here,
        # matching the spherical-harmonics-gravity/magnetometer precedent
        # above). Reuses engine.spaceweather's already-built resolver
        # (previously computed but never actually connected to a drag
        # model -- see this module's own "Phase 0 scope" docstring note,
        # now out of date since this fixes exactly that gap) rather than
        # loading a space-weather file ad hoc.
        needs_drag = any(sc.enable_drag for sc in scenario.spacecraft)
        atmo_module = None
        wind_model = None
        sw_module = resolved_sw = None  # for the build journal
        atmosphere_table: tuple | None = None  # (name, path, rows) of a tabular atmosphere, for the journal
        self.atmosphere_module = None  # the atmosphere drag reads, after build (its envOutMsgs: one per drag spacecraft)
        if needs_drag:
            if gravity.central_body != "earth":
                raise SimulationServiceError(
                    "atmospheric drag (enable_drag) is only wired up for 'earth' (neither atmosphere model "
                    f"here has a non-Earth data set); {gravity.central_body!r} needs enable_drag=False "
                    "on every spacecraft."
                )
            from Basilisk.simulation import zeroWindModel

            wind_model = zeroWindModel.ZeroWindModel()
            wind_model.ModelTag = "zeroWind"
            wind_model.planetPosInMsg.subscribeTo(central_body_state_out_msg)
            self.scSim.AddModelToTask(ctx.env_task_name, wind_model, 380)

            # Two atmosphere models, per schema.scenario.SpaceWeatherConfig's
            # own docstring on why exactly these two (Basilisk has no
            # Jacchia-Roberts model at all, checked directly against its
            # source tree -- not guessed): "nrlmsise00" (the original,
            # only model this project used to wire up) needs the full
            # space-weather resolution chain below; "exponential" is a
            # simple per-planet scale-height model with no F10.7/Ap
            # dependence, configured via Basilisk's own
            # simSetPlanetEnvironment.exponentialAtmosphere() helper (the
            # same one a real shipped Basilisk example --
            # examples/scenarioDragDeorbit.py -- uses, not hand-picked
            # constants). Both plug into the SAME addSpacecraftToModel()/
            # envOutMsgs[] pattern below (both inherit Basilisk's common
            # AtmosphereBase), so the per-spacecraft wiring further down
            # this function needs no atmosphere_model branch of its own.
            if scenario.space_weather.atmosphere_model == "exponential":
                from Basilisk.simulation import exponentialAtmosphere
                from Basilisk.utilities import simSetPlanetEnvironment

                atmo_module = exponentialAtmosphere.ExponentialAtmosphere()
                atmo_module.ModelTag = "exponentialAtmosphere"
                simSetPlanetEnvironment.exponentialAtmosphere(atmo_module, "earth")
                # Optional per AtmosphereBase's own read logic (an
                # unlinked planetPosInMsg defaults to planet-at-origin,
                # confirmed directly against atmosphereBase.cpp) -- wired
                # explicitly anyway, matching msisAtmosphere's own
                # already-verified wiring below rather than relying on
                # this project's central body always sitting exactly at
                # the inertial origin.
                atmo_module.planetPosInMsg.subscribeTo(central_body_state_out_msg)
                self.scSim.AddModelToTask(ctx.env_task_name, atmo_module, 390)
            elif scenario.space_weather.atmosphere_model == "jacchia_roberts":
                # GMAT's Jacchia-Roberts, ported (engine.jacchia_roberts): the same real space weather as
                # NRLMSISE-00, read by SMS's own module.
                from . import jacchia_roberts

                resolved_sw = self._resolve_space_weather(scenario, sim_settings)
                start_utc = parse_epoch_utc(scenario.epoch_utc)
                naive_start = start_utc.astimezone(UTC).replace(tzinfo=None) if start_utc.tzinfo else start_utc
                atmo_module = jacchia_roberts.make_module(naive_start,
                                                          jacchia_roberts.SpaceWeather.load(resolved_sw.path),
                                                          constants.EARTH_EQUATORIAL_RADIUS_M)
                atmo_module.planetPosInMsg.subscribeTo(central_body_state_out_msg)
                if self._sun_state_out_msg is not None:
                    atmo_module.sunPosInMsg.subscribeTo(self._sun_state_out_msg)
                self._sim().AddModelToTask(ctx.env_task_name, atmo_module, 390)
            elif scenario.space_weather.atmosphere_model == "nrlmsise00":
                from Basilisk.simulation import msisAtmosphere, spaceWeatherData

                resolved_sw = self._resolve_space_weather(scenario, sim_settings)
                sw_module = spaceWeatherData.SpaceWeatherData()
                sw_module.ModelTag = "spaceWeatherData"
                sw_module.loadSpaceWeatherFile(str(resolved_sw.path))
                sw_module.epochInMsg.subscribeTo(grav_factory.epochMsg)
                self.scSim.AddModelToTask(ctx.env_task_name, sw_module, 400)

                atmo_module = msisAtmosphere.MsisAtmosphere()
                atmo_module.ModelTag = "msisAtmosphere"
                atmo_module.epochInMsg.subscribeTo(grav_factory.epochMsg)
                atmo_module.planetPosInMsg.subscribeTo(central_body_state_out_msg)
                for msg_index in range(23):  # fixed count of space-weather sub-messages msisAtmosphere reads
                    atmo_module.swDataInMsgs[msg_index].subscribeTo(sw_module.swDataOutMsgs[msg_index])
                self.scSim.AddModelToTask(ctx.env_task_name, atmo_module, 390)
            elif scenario.space_weather.atmosphere_model in ("tabular", "constant"):
                # One of the published profiles Basilisk ships (engine.atmosphere_tables), a table of your own
                # (decision AT-1) or one density everywhere (decision AT-2), interpolated in altitude by
                # Basilisk's TabularAtmosphere; no space weather, 0 outside the table.
                from Basilisk.simulation import tabularAtmosphere

                altitudes_m, densities, temperatures, atmosphere_table = self._atmosphere_rows(scenario.space_weather)
                atmo_module = tabularAtmosphere.TabularAtmosphere()
                atmo_module.ModelTag = ("constantAtmosphere" if scenario.space_weather.atmosphere_model == "constant"
                                        else "tabularAtmosphere")
                # Altitudes above the equatorial radius, as MSIS's (AtmosphereBase's own default is 0)
                atmo_module.planetRadius = constants.EARTH_EQUATORIAL_RADIUS_M  # [m]
                atmo_module.altList = tabularAtmosphere.DoubleVector(altitudes_m)
                atmo_module.rhoList = tabularAtmosphere.DoubleVector(densities)
                atmo_module.tempList = tabularAtmosphere.DoubleVector(temperatures)
                atmo_module.planetPosInMsg.subscribeTo(central_body_state_out_msg)
                self.scSim.AddModelToTask(ctx.env_task_name, atmo_module, 390)
            else:
                raise SimulationServiceError(
                    f"unknown space_weather.atmosphere_model {scenario.space_weather.atmosphere_model!r}"
                )

        self.atmosphere_module = atmo_module
        if atmo_module is not None and build_journal.enabled():
            _journal_atmosphere(scenario, atmo_module, wind_model, sw_module, resolved_sw, atmosphere_table,
                                _spice_link(body_names, gravity.central_body))
        if atmo_module is not None and self.density_scale_requested:
            from . import density_scale

            self.density_scale = density_scale.attach(self.scSim, ctx.env_task_name)
        ctx.atmo_module, ctx.wind_model = atmo_module, wind_model

    def _atmosphere_rows(self, space_weather) -> tuple:
        """The rows of a tabular or constant atmosphere: ``(altitudes [m],
        densities [kg/m^3], temperatures [K], (name, path, row count))``.
        A constant density is two rows (decision AT-2); a table of your own
        and a published table are read and hashed (decision AT-1)."""
        table_name = space_weather.atmosphere_table
        if space_weather.atmosphere_model == "constant":
            altitudes_m, densities, temperatures = atmosphere_tables.constant(
                float(space_weather.constant_density_kg_m3 or 0.0))
            return altitudes_m, densities, temperatures, ("constant", None, len(altitudes_m))
        if table_name == atmosphere_tables.USER:
            table_path = atmosphere_tables.user_table_path(space_weather, self._model_base_dir())
            try:
                altitudes_m, densities, temperatures = atmosphere_tables.load_user(table_path)
            except atmosphere_tables.UserTableError as exc:
                raise SimulationServiceError(str(exc)) from None
        else:
            try:
                table_path = kernels.cached_path(atmosphere_tables.data_file(table_name))
            except Exception as exc:  # noqa: BLE001 -- name the file, never a bare fetch traceback
                raise SimulationServiceError(
                    f"the atmosphere table {table_name!r} is not installed ({exc}): run the installer "
                    "again to fetch Basilisk's support data") from exc
            altitudes_m, densities, temperatures = atmosphere_tables.load(table_name, table_path)
        self._data_files["atmosphere_table"] = dependencies.file_record(table_path)
        return altitudes_m, densities, temperatures, (table_name, table_path, len(altitudes_m))

    def _resolve_space_weather(self, scenario, sim_settings):
        """The real space weather over the run for NRLMSISE-00 or
        Jacchia-Roberts (``engine.spaceweather.resolve_for``); records its
        files, warnings and the span it covers."""
        from . import spaceweather as sw

        start_utc = parse_epoch_utc(scenario.epoch_utc)
        end_utc = start_utc + timedelta(days=sim_settings.duration_days)
        try:
            resolved_sw = sw.resolve_for(scenario.space_weather, start_utc, end_utc, scenario=scenario)
            self._space_weather_warnings = list(resolved_sw.warnings)
            if resolved_sw.last_day is not None:
                naive_start = start_utc.astimezone(UTC).replace(tzinfo=None) if start_utc.tzinfo else start_utc
                until = datetime(resolved_sw.last_day.year, resolved_sw.last_day.month,
                                 resolved_sw.last_day.day) + timedelta(days=1)
                self._space_weather_span = (naive_start, until)
            self._data_files["space_weather"] = dependencies.file_record(resolved_sw.data_file)
            if resolved_sw.forecast_file is not None:
                self._data_files["space_weather_forecast"] = dependencies.file_record(resolved_sw.forecast_file)
        except sw.SpaceWeatherError as exc:
            raise SimulationServiceError(f"could not resolve space weather for atmospheric drag: {exc}") from exc
        return resolved_sw

    def _build_spacecraft(self, ctx: _BuildContext, sc_index: int, sc_config) -> None:
        """Build one spacecraft: its hub, environment, sensors, power, orbit control and flight
        software. The passes after every spacecraft exists are separate steps of :meth:`build`."""
        craft = _SpacecraftBuild(sc_index=sc_index, sc_config=sc_config)
        self._build_hub(ctx, craft)
        self._build_spacecraft_eclipse(ctx, craft)
        self._build_sensors(ctx, craft)
        self._build_power(ctx, craft)
        self._build_orbit_control(ctx, craft)
        self._build_drag(ctx, craft)
        self._build_srp(ctx, craft)
        self._build_torques(ctx, craft)
        # The journal's names of the flight software's inputs (engine.fsw).
        craft.fsw_links = _fsw_links(sc_config, sc_index, ctx.body_names, craft.eclipse_link) if build_journal.enabled() else None
        if sc_config.fsw_mode is not None:
            self._build_flight_software(ctx, craft)
        elif sc_config.comms_pointing is not None:
            self._build_comms_pointing_chains(ctx, craft)
        self._handles[sc_config.name] = craft.handle

    def _build_dockings(self, ctx: _BuildContext) -> None:
        """The joints between spacecraft (``engine.docking``, schema 41)."""
        self._joints = []
        if not ctx.scenario.dockings:
            return
        try:
            self._joints = docking.build(self.scSim, ctx.dyn_task_name, ctx.scenario,
                                         {name: handle.sc_object for name, handle in self._handles.items()}, self._record,
                                         {name: handle.arm_chains for name, handle in self._handles.items()})
        except ValueError as problem:
            raise SimulationServiceError(str(problem)) from None
        for joint in self._joints:
            flight = self._flights.get(joint.docking.name)
            if flight is not None:
                approach.connect(flight, joint.carrier, joint.control)
                joint.flight = flight

    def _build_joint_loads(self, ctx: _BuildContext) -> None:
        """What each joint of the arms and booms carries (``engine.joint_loads``), a grabbed spacecraft included."""
        joints = {joint.docking.name: joint for joint in self._joints}
        for sc_index, config in enumerate(ctx.scenario.spacecraft):
            handle = self._handles[config.name]
            for chain in handle.arm_chains:
                on = joint_loads.dockings_on(ctx.scenario.dockings, config.name, chain.segments)
                chain.loads = joint_loads.build_loads(self.scSim, ctx.dyn_task_name, config.name, chain, handle.sc_object,
                                                      [segment for _docking, segment in on],
                                                      self.scenario.sim_settings.record_interval_s)
                if build_journal.enabled():
                    joint_loads.journal(chain.loads, chain, config.name, f"spacecraft[{sc_index}].{chain.kind}_segments")
                for number, (index, _segment) in enumerate(on):
                    joint = joints[ctx.scenario.dockings[index].name]
                    joint_loads.hold(chain.loads, number, joint)
                    if build_journal.enabled():
                        joint_loads.journal_hold(chain.loads, number, joint, f"dockings[{index}]")

    def _build_hub(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Create the spacecraft's hub, its initial state, integrator, gravity and recorder."""
        scenario = ctx.scenario
        integrator_cls = ctx.integrator_cls
        dyn_task_name = ctx.dyn_task_name
        grav_factory = ctx.grav_factory
        mu = ctx.mu
        sc_objects_in_order = ctx.sc_objects_in_order
        sc_index, sc_config = craft.sc_index, craft.sc_config
        sc_object = spacecraft.Spacecraft()
        sc_object.ModelTag = sc_config.name
        # See SpacecraftConfig.dry_mass_kg's docstring: station-keeping/
        # constant-thrust propellant is additional mass on top of the
        # dry mass, not already counted in it -- independent propellant
        # budgets, so both are added if both are configured (see
        # ConstantThrustConfig's docstring). Flexible solar arrays are
        # part of the dry mass but their own state effectors, so the
        # hub carries the rest (engine.solar_arrays.hub_mass_kg).
        hub_mass_kg = solar_arrays.hub_mass_kg(sc_config)  # [kg]
        sc_object.hub.mHub = hub_mass_kg
        fsw_inertia = solar_arrays.fsw_inertia_kg_m2(sc_config)  # the hub's plus the undeflected arrays'
        hub_inertia = simHelpers.np2EigenMatrix3d(sc_config.inertia_kg_m2)  # [kg*m^2]
        sc_object.hub.IHubPntBc_B = hub_inertia
        # The center of mass from B (a 3D model's, or typed in); facet,
        # thruster and sensor positions are from B, so their torques act
        # about this point.
        sc_object.hub.r_BcB_B = [[float(v)] for v in sc_config.center_of_mass_b_m]
        sc_object.hub.sigma_BNInit = [[v] for v in sc_config.sigma_bn_init]
        sc_object.hub.omega_BN_BInit = [[v] for v in sc_config.omega_bn_b_init_rad_s]

        r_N, v_N = _orbit_ic_to_rv(mu, sc_config.orbit, scenario.epoch_utc, scenario.gravity.central_body)
        if sc_config.orbit.type == "tle":
            age_days = tle.state_at(sc_config.orbit.tle_line1, sc_config.orbit.tle_line2,
                                    scenario.epoch_utc).age_days
            _logger.info("%s: TLE propagated by SGP4 %.2f d to the scenario epoch, TEME -> EME2000",
                        sc_config.name, age_days)
        sc_object.hub.r_CN_NInit = r_N
        sc_object.hub.v_CN_NInit = v_N
        if build_journal.enabled():
            _journal_hub(sc_object, sc_index, sc_config, hub_mass_kg, hub_inertia, r_N, v_N)

        sc_object.setIntegrator(_integrator(integrator_cls, sc_object, scenario))
        grav_factory.addBodiesTo(sc_object)
        if build_journal.enabled():
            build_journal.record(sc_object, "gravField.gravBodies",
                                 [gravity_field.body_tag(name) for name in grav_factory.gravBodies],
                                 build_journal.FIELD, "gravity.central_body, gravity.third_body_perturbers")
        self.scSim.AddModelToTask(dyn_task_name, sc_object, 10)

        recorder = self._record(sc_object.scStateOutMsg)
        self.scSim.AddModelToTask(dyn_task_name, recorder)

        handle = _SpacecraftHandle(sc_config.name, sc_object, recorder)
        sc_objects_in_order.append(sc_object)

        # Phase 4: this spacecraft's eclipse output message, shared by
        # the power-budget and station-keeping blocks below (and, as of
        # the thermal-simulation feature, a "thermal" sensor's own
        # optional sunEclipseInMsg) -- added to the shared eclipse model
        # at most once per spacecraft (adding it twice would desync
        # eclipseOutMsgs' indexing from sc_objects_in_order for every
        # spacecraft after it). Computed BEFORE the sensor-attachment
        # block below (moved up from its original position after it)
        # specifically so a "thermal" sensor can be given this
        # spacecraft's real eclipse message instead of always reading
        # "fully lit" -- sensorThermal.sunEclipseInMsg is optional
        # (confirmed against sensorThermal.cpp), so this reordering
        # changes nothing for every pre-existing power/station_keeping/
        # enable_srp use of sc_eclipse_out_msg below.
        craft.sc_object = sc_object
        craft.handle = handle
        craft.r_N = r_N
        craft.v_N = v_N
        craft.fsw_inertia = fsw_inertia

    def _environment_state_msg(self, ctx: _BuildContext, sc_config, sc_object):
        """The spacecraft state message the once-per-step environment
        (eclipse, atmosphere density and wind) reads: the spacecraft's own,
        or with dp87, rkf78 and rkf45 its state at mid-step (engine.mid_step,
        decisions LRI-2, MSE-1 and MSE-4), one copy per spacecraft."""
        if ctx.sim_settings.integrator not in MID_STEP_INTEGRATORS:
            return sc_object.scStateOutMsg
        module = self._mid_step_states.get(sc_config.name)
        if module is None:
            if self.mu is None:
                raise RuntimeError("the mid-step state needs the central body's gravity parameter")
            separate = ctx.env_task_name != ctx.dyn_task_name
            module = mid_step.attach(self.scSim, ctx.env_task_name, sc_config.name, sc_object.scStateOutMsg,
                                     ctx.sim_settings.environment_rate_s(), self.mu, shift_at_start=separate)
            self._mid_step_states[sc_config.name] = module
            if build_journal.enabled():
                build_journal.record(module, "scStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg",
                                     build_journal.ENGINE_DEFAULT, "engine.mid_step: the spacecraft state")
                build_journal.record(module, "shift_s", module.shift_s, build_journal.FIELD,
                                     "sim_settings.environment_task_rate_s (half the environment's step: the state "
                                     "in the middle of the steps that hold its values)" if separate else
                                     "sim_settings.dynamics_task_rate_s (half the step: the state at mid-step)",
                                     unit="s")
                build_journal.record(module, "mu_m3_s2", module.mu_m3_s2, build_journal.ENGINE_DEFAULT,
                                     "the central body's gravity parameter (the Kepler orbit of the half-step shift)",
                                     unit="m^3/s^2")
        return module.scStateOutMsg

    def _mid_step_planet_msg(self, ctx: _BuildContext, central_body_state_out_msg):
        """The central body's SPICE message for the geodetic proxy: as
        SPICE writes it, or with dp87, rkf78 and rkf45 the mid-step copy the
        gravity model reads (engine.planet_rotation), to match the mid-step
        state."""
        if ctx.sim_settings.integrator not in MID_STEP_INTEGRATORS:
            return central_body_state_out_msg
        if ctx.env_task_name != ctx.dyn_task_name:
            # The environment's own task runs after the dynamics at t, where
            # SPICE has just written the orientation of t; its values hold
            # until t + its step, so the proxy takes the orientation half its
            # step on (decision TRATE-2). One copy for every spacecraft.
            if self._env_planet_orientation is None:
                module = planet_rotation.MidStepPlanetOrientation(
                    f"envOrientation_{ctx.gravity.central_body}", ctx.sim_settings.environment_rate_s(), exact=True)
                module.shift_s = 0.5 * ctx.sim_settings.environment_rate_s()  # [s] forward to the hold's middle
                module.planetInMsg.subscribeTo(central_body_state_out_msg)
                simulation: Any = self.scSim
                simulation.AddModelToTask(ctx.env_task_name, module, planet_rotation.PRIORITY)
                self._env_planet_orientation = module
                if build_journal.enabled():
                    build_journal.record(module, "shift_s", module.shift_s, build_journal.FIELD,
                                         "sim_settings.environment_task_rate_s (half the environment's step)",
                                         unit="s")
            return self._env_planet_orientation.planetOutMsg
        for module in self._planet_orientation_modules:
            if module.ModelTag == f"midStepOrientation_{ctx.gravity.central_body}":
                return module.planetOutMsg
        return central_body_state_out_msg

    def _build_spacecraft_eclipse(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Add the spacecraft to the eclipse model."""
        eclipse_index, eclipse_links = ctx.eclipse_index, ctx.eclipse_links
        sc_config, sc_object, handle = craft.sc_config, craft.sc_object, craft.handle
        sc_eclipse_out_msg = None
        eclipse_link = None  # the journal's name of sc_eclipse_out_msg
        needs_eclipse_for_this_sc = (
            sc_config.power is not None or sc_config.station_keeping is not None or sc_config.enable_srp
            or any(sensor.kind in ("thermal", "coarse_sun_sensor") for sensor in sc_config.sensors)
        )
        if (needs_eclipse_for_this_sc or self._record_eclipses) and self._eclipse_object is not None:
            environment_state_msg = self._environment_state_msg(ctx, sc_config, sc_object)
            self._eclipse_object.addSpacecraftToModel(environment_state_msg)
            sc_eclipse_out_msg = self._eclipse_object.eclipseOutMsgs[eclipse_index]
            eclipse_link = f"eclipse.eclipseOutMsgs[{eclipse_index}]"
            if self._own_eclipses:  # dynamics.shadowing_bodies: every body's shadow, combined
                combined = shadows.CombinedEclipse(f"combinedEclipse_{sc_config.name}")
                combined.add(sc_eclipse_out_msg)
                for own in self._own_eclipses:
                    own.addSpacecraftToModel(environment_state_msg)
                    combined.add(own.eclipseOutMsgs[eclipse_index])
                self.scSim.AddModelToTask(ctx.env_task_name, combined, shadows.PRIORITY)
                self._combined_eclipses.append(combined)
                sc_eclipse_out_msg = combined.eclipseOutMsg
                eclipse_link = f"{combined.ModelTag}.eclipseOutMsg"
            if build_journal.enabled():
                shadows.journal_spacecraft(self._eclipse_object, self._own_eclipses,
                                           combined if self._own_eclipses else None, sc_object, eclipse_index)
            eclipse_index += 1
            handle.eclipse_out_msg = sc_eclipse_out_msg
            eclipse_links[sc_config.name] = eclipse_link
            handle.eclipse_recorder = self._record(sc_eclipse_out_msg)
            self.scSim.AddModelToTask(ctx.env_task_name, handle.eclipse_recorder)

        # -- Phase 2: sensors are independent of fsw_mode (they read
        # truth spacecraft state / SPICE / the magnetic-field model
        # directly, not simpleNav -- see engine.fsw.attach_sensors), so
        # they're attached regardless of whether attitude control is on.
        ctx.eclipse_index = eclipse_index
        craft.sc_eclipse_out_msg, craft.eclipse_link = sc_eclipse_out_msg, eclipse_link

    def _build_sensors(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Build the spacecraft's sensors."""
        scenario = ctx.scenario
        gravity = ctx.gravity
        dyn_task_name = ctx.dyn_task_name
        body_names = ctx.body_names
        central_body_state_out_msg = ctx.central_body_state_out_msg
        sc_index = craft.sc_index
        sc_config = craft.sc_config
        sc_object = craft.sc_object
        handle = craft.handle
        sc_eclipse_out_msg = craft.sc_eclipse_out_msg
        eclipse_link = craft.eclipse_link
        sensor_models: dict = {}  # {name: module} of the sun sensors and magnetometers (attach_sensors)
        sensor_links = None  # the journal's names of the sensors' inputs (only with the journal on)
        if build_journal.enabled():
            sensor_links = {"eclipse": eclipse_link, "planet": _spice_link(body_names, gravity.central_body)}
            if "sun" in body_names:
                sensor_links["sun"] = _spice_link(body_names, "sun")
        if sc_config.sensors:
            thermal_models: list = []
            self._sensor_thermal_models.append((sc_object, thermal_models))
            css_configs = [sensor for sensor in sc_config.sensors if sensor.kind == "coarse_sun_sensor"]
            if gravity.albedo and css_configs and self._sun_state_out_msg is not None:
                albedo_map = kernels.cached_path(getattr(DataFile.AlbedoData, ALBEDO_MAPS[gravity.central_body]))
                self._data_files["albedo_map"] = dependencies.file_record(albedo_map)
                handle.albedo_msgs = fsw.build_albedo(
                    self.scSim, ctx.env_task_name, sc_config.name, sc_object, css_configs, self._sun_state_out_msg,
                    central_body_state_out_msg, str(albedo_map), sc_index=sc_index,
                    indices=_indices(sc_config.sensors, "coarse_sun_sensor") if sensor_links else None,
                    links=sensor_links)
                for css_name, albedo_msg in handle.albedo_msgs.items():
                    handle.albedo_recorders[css_name] = self._record(albedo_msg)
                    self.scSim.AddModelToTask(ctx.env_task_name, handle.albedo_recorders[css_name])
            try:
                sensor_out_msgs = fsw.attach_sensors(
                    self.scSim, dyn_task_name, sc_config.name, sc_object, sc_config.sensors,
                    sun_state_out_msg=self._sun_state_out_msg, mag_field_model=self._mag_field_model,
                    sun_eclipse_in_msg=sc_eclipse_out_msg,
                    solar_flux_w_m2=environment_models.solar_flux_w_m2(scenario.epoch_utc),
                    thermal_models=thermal_models, albedo_msgs=handle.albedo_msgs,
                    sensor_models=sensor_models, sc_index=sc_index, links=sensor_links,
                    record_interval_s=float(scenario.sim_settings.record_interval_s or 0.0),
                )
            except fsw.FswError as exc:
                raise SimulationServiceError(str(exc)) from exc
            for sensor in sc_config.sensors:
                if sensor.kind in SMS_SENSOR_KINDS:  # an SMS module that logs itself (engine.sensor_models)
                    handle.sensor_recorders[sensor.name] = (sensor.kind, sensor_out_msgs[sensor.name])
                    continue
                handle.sensor_recorders[sensor.name] = (sensor.kind, self._record(sensor_out_msgs[sensor.name]))
                self.scSim.AddModelToTask(dyn_task_name, handle.sensor_recorders[sensor.name][1])

        # -- Phase 4: power budget, independent of fsw_mode/sensors like
        # the sensor block above -- a real simpleSolarPanel/battery, not
        # an analytical estimate, so generated power tracks the actual
        # simulated attitude (panel-normal-to-sun angle) and eclipse
        # state (see schema.scenario.PowerConfig's docstring). Ported
        # from ../missionAnalysis/power_budget.py's wiring pattern,
        # trimmed to a constant bus load (no per-subsystem duty-cycle
        # loads -- SpaceMissionStudio has no EO-instrument/downlink data
        # model to gate them against).
        craft.sensor_models = sensor_models

    def _run_power(self, sc_config, bus_sink) -> power_modes.RunPower:
        """The bus load that follows the spacecraft's power budget
        (``budgets.run``), on ``bus_sink``."""
        try:
            loads = power_modes.run_loads(sc_config)
            power_modes.check_known(self.scenario, sc_config, loads)
            return power_modes.RunPower(loads, bus_sink, power_modes.first_attitude_mode(sc_config))
        except power_modes.PowerModeError as exc:
            raise SimulationServiceError(f"{sc_config.name}: budgets.run: {exc}") from exc

    def _drive_bus_load(self, dyn_task_name: str, name: str, handle, source) -> None:
        """Let the bus load follow the attitude mode of the module
        ``source``, in a run that changes it. Without hold powers there is
        nothing to follow, and no module is added."""
        if handle.run_power is None or not handle.run_power.loads.holds:
            return
        handle.bus_load_driver = power_modes.make_driver(f"{name}BusLoadDriver", handle.run_power, source)
        sim: Any = self.scSim  # built by now
        sim.AddModelToTask(dyn_task_name, handle.bus_load_driver, power_modes.DRIVER_PRIORITY)

    def _build_power(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Build the spacecraft's power system and solar arrays."""
        scenario = ctx.scenario
        degradation = ctx.degradation
        dyn_task_name = ctx.dyn_task_name
        body_names = ctx.body_names
        sc_index = craft.sc_index
        sc_config = craft.sc_config
        sc_object = craft.sc_object
        handle = craft.handle
        sc_eclipse_out_msg = craft.sc_eclipse_out_msg
        eclipse_link = craft.eclipse_link
        if sc_config.power is not None:
            from Basilisk.simulation import simpleBattery, simplePowerSink, simpleSolarPanel

            power_config = sc_config.power

            panel = simpleSolarPanel.SimpleSolarPanel()
            panel.ModelTag = f"{sc_config.name}SolarPanel"
            panel.setPanelParameters(power_config.panel_normal_b, power_config.panel_area_m2,
                                      power_config.panel_efficiency)
            panel.stateInMsg.subscribeTo(sc_object.scStateOutMsg)
            panel.sunInMsg.subscribeTo(self._sun_state_out_msg)
            if sc_eclipse_out_msg is not None:  # None: nothing can shadow the Sun (heliocentric run)
                panel.sunEclipseInMsg.subscribeTo(sc_eclipse_out_msg)
            self.scSim.AddModelToTask(dyn_task_name, panel, 50)

            bus_sink = simplePowerSink.SimplePowerSink()
            bus_sink.ModelTag = f"{sc_config.name}BusPowerSink"
            if power_modes.follows_budget(sc_config):
                handle.run_power = self._run_power(sc_config, bus_sink)
            else:
                bus_sink.nodePowerOut = -power_config.bus_idle_power_w  # [W] static always-on load
            self.scSim.AddModelToTask(dyn_task_name, bus_sink, 50)

            battery = simpleBattery.SimpleBattery()
            battery.ModelTag = f"{sc_config.name}Battery"
            battery.storageCapacity = power_config.battery_capacity_wh * 3600.0  # [W*s]
            battery.storedCharge_Init = (
                power_config.battery_initial_soc * power_config.battery_capacity_wh * 3600.0
            )  # [W*s]
            battery.addPowerNodeToModel(panel.nodePowerOutMsg)
            battery.addPowerNodeToModel(bus_sink.nodePowerOutMsg)
            if build_journal.enabled():
                _journal_power(panel, bus_sink, battery, sc_index, power_config, sc_object,
                               _spice_link(body_names, "sun"), eclipse_link, handle.run_power)
            # Lower priority than the panel/sink above (50) so it reads
            # this tick's fresh generation/load values, not last tick's.
            self.scSim.AddModelToTask(dyn_task_name, battery, 40)

            handle.battery_recorder = self._record_on(dyn_task_name, battery.batPowerOutMsg)
            handle.battery_module = battery
            handle.solar_panels.append(panel)
            if handle.run_power is not None:
                handle.bus_load_recorder = self._record_on(dyn_task_name, bus_sink.nodePowerOutMsg)

        # Flexible solar arrays (engine.solar_arrays): after the power
        # budget, so a power-generating array can feed its battery.
        if sc_config.solar_arrays:
            handle.solar_arrays = solar_arrays.build_solar_arrays(
                self.scSim, dyn_task_name, sc_config.name, sc_config, sc_object, self._record,
                battery=handle.battery_module, sun_state_msg=self._sun_state_out_msg,
                eclipse_msg=sc_eclipse_out_msg,
                panel_efficiency=sc_config.power.panel_efficiency if sc_config.power is not None else 0.0,
                sc_index=sc_index, links=({"sun": _spice_link(body_names, "sun"), "eclipse": eclipse_link}
                                          if build_journal.enabled() and "sun" in body_names else None),
                record_interval_s=scenario.sim_settings.record_interval_s,
            )
            handle.solar_panels += [module for module in handle.solar_arrays.effectors
                                    if hasattr(module, "panelEfficiency")]
        # Propellant slosh (engine.slosh): state effectors on the hub, and a
        # logger of their motion.
        if sc_config.slosh:
            handle.slosh_effectors, handle.slosh_logger = slosh.build(
                self.scSim, dyn_task_name, sc_config.name, sc_config, sc_object,
                scenario.sim_settings.record_interval_s)
            if build_journal.enabled():
                for k, (mode, effector) in enumerate(zip(sc_config.slosh, handle.slosh_effectors)):
                    build_journal.record(effector, "massInit", float(mode.mass_kg), build_journal.FIELD,
                                         f"spacecraft[{sc_index}].slosh[{k}].mass_kg", unit="kg")
        self._build_arms(ctx, craft)
        # Solar-array degradation (power.degradation, engine.solar_degradation): each panel's efficiency,
        # set every step before the panels (50) read it.
        if degradation is not None and handle.solar_panels:
            handle.panel_degradation = solar_degradation.PanelDegradation(
                f"{sc_config.name}PanelDegradation", degradation, handle.solar_panels,
                self.mission_elapsed_offset_s, scenario.sim_settings.record_interval_s)
            self.scSim.AddModelToTask(dyn_task_name, handle.panel_degradation, solar_degradation.PRIORITY)
            if build_journal.enabled():
                solar_degradation.journal(handle.panel_degradation, sc_index)

        # -- Phase 4: station-keeping (schema.scenario.StationKeepingConfig)
        # -- independent of fsw_mode/sensors/power like the blocks
        # above; see engine.orbit_maintenance's module docstring.

    def _build_arms(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """The spacecraft's arms and booms (``engine.arms``, schema 39) and
        their solar cells (schema 40). A dynamics step too long for their
        motors is refused (decision MB-5)."""
        sc_config = craft.sc_config
        if not all_segments(sc_config):
            return
        step_s = float(self.scenario.sim_settings.dynamics_task_rate_s)
        longest_s = arms.longest_step(sc_config, solar_arrays.hub_mass_kg(sc_config))
        if step_s > longest_s:
            raise SimulationServiceError(arms.step_problem(sc_config.name, step_s, longest_s))
        craft.handle.arm_chains = arms.build(self.scSim, ctx.dyn_task_name, sc_config.name, sc_config, craft.sc_object,
                                             self._record, sc_index=craft.sc_index)
        if sc_config.power is None:
            return
        body_names = ctx.body_names
        craft.handle.solar_panels += arms.build_cells(
            self.scSim, ctx.dyn_task_name, sc_config.name, craft.handle.arm_chains, self._record,
            craft.handle.battery_module, self._sun_state_out_msg, craft.sc_eclipse_out_msg,
            sc_config.power.panel_efficiency, sc_index=craft.sc_index,
            links=({"sun": _spice_link(body_names, "sun"), "eclipse": craft.eclipse_link}
                   if build_journal.enabled() and "sun" in body_names else None))

    def _build_orbit_control(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Build the spacecraft's station keeping and constant thrust."""
        scenario = ctx.scenario
        gravity = ctx.gravity
        dyn_task_name = ctx.dyn_task_name
        body_names = ctx.body_names
        central_body = ctx.central_body
        mu = ctx.mu
        central_body_state_out_msg = ctx.central_body_state_out_msg
        sc_index = craft.sc_index
        sc_config = craft.sc_config
        sc_object = craft.sc_object
        handle = craft.handle
        sc_eclipse_out_msg = craft.sc_eclipse_out_msg
        eclipse_link = craft.eclipse_link
        if sc_config.station_keeping is not None:
            handle.station_keeping_controller = orbit_maintenance.build_station_keeping(
                self.scSim, dyn_task_name, sc_config.name, sc_object, mu, central_body.radEquator,
                sc_config.dry_mass_kg, sc_config.station_keeping, eclipse_out_msg=sc_eclipse_out_msg,
                scenario=scenario, sc_index=sc_index, links={"eclipse": eclipse_link},
            )

        # GEO east-west/north-south station-keeping
        # (schema.scenario.GeoStationKeepingConfig): measured in the
        # central body's own rotating frame, from its SPICE state.
        if sc_config.geo_station_keeping is not None:
            from .geo_station_keeping import build_geo_station_keeping

            handle.geo_station_keeping_controller = build_geo_station_keeping(
                self.scSim, dyn_task_name, sc_config.name, sc_object, mu, central_body.radEquator,
                sc_config.dry_mass_kg, sc_config.geo_station_keeping, central_body_state_out_msg,
                scenario=scenario, sc_index=sc_index,
                links={"planet": _spice_link(body_names, gravity.central_body)},
            )

        # Station keeping on a libration-point orbit (schema.scenario.LibrationStationKeepingConfig): burns
        # planned with the real Earth, Moon and Sun from the ephemeris (LP-19).
        if sc_config.libration_station_keeping is not None:
            from .libration_station_keeping import build_libration_station_keeping

            handle.libration_station_keeping_controller = build_libration_station_keeping(
                self.scSim, dyn_task_name, sc_config.name, sc_object, libration_reference(sc_config),
                sc_config.dry_mass_kg, sc_config.libration_station_keeping, scenario.epoch_utc, scenario=scenario,
                sc_index=sc_index,
            )

        # -- Phase 5: continuous constant-frame thrust
        # (schema.scenario.ConstantThrustConfig) -- independent of
        # fsw_mode/sensors/power/station_keeping like the blocks above;
        # see engine.orbit_maintenance's ConstantFrameThrustController
        # docstring. Uses its OWN extForceTorque effector (not shared
        # with station_keeping's), so both may be configured together.
        if sc_config.constant_thrust is not None:
            handle.constant_thrust_controller = orbit_maintenance.build_constant_thrust(
                self.scSim, dyn_task_name, sc_config.name, sc_object,
                sc_config.dry_mass_kg, sc_config.constant_thrust, sc_index=sc_index,
            )

        # The Mission Sequence's finite burns (maneuver, burn "finite"; FB-1): only for a spacecraft that has one.
        if sc_config.name in finite_burn_spacecraft(scenario.mission_sequence):
            handle.finite_burn_controller = finite_burn_controller.build(
                self.scSim, dyn_task_name, sc_config.name, sc_object, mu, sc_index=sc_index)

        # -- Phase 4: atmospheric drag (schema.scenario.SpacecraftConfig
        # .enable_drag) -- see the needs_drag/atmo_module/wind_model
        # setup above this loop. addSpacecraftToModel() must only be
        # called for spacecraft that enable it, so drag_index stays in
        # lockstep with atmo_module.envOutMsgs/wind_model.envOutMsgs.

    def _build_drag(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Build the spacecraft's drag."""
        scenario = ctx.scenario
        dyn_task_name = ctx.dyn_task_name
        mu = ctx.mu
        central_body_state_out_msg = ctx.central_body_state_out_msg
        atmo_module = ctx.atmo_module
        wind_model = ctx.wind_model
        drag_index = ctx.drag_index
        sc_index = craft.sc_index
        sc_config = craft.sc_config
        sc_object = craft.sc_object
        handle = craft.handle
        r_N = craft.r_N
        v_N = craft.v_N
        if sc_config.enable_drag:
            if scenario.space_weather.atmosphere_model == "tabular":
                table_name = scenario.space_weather.atmosphere_table
                if table_name == atmosphere_tables.USER:
                    title, top_km = "your atmosphere table", float(atmo_module.altList[-1]) / 1e3  # [km]
                else:
                    table = atmosphere_tables.table(table_name)
                    title, top_km = f"the {table.title} table", table.top_km
                perigee_km = (orbitalMotion.rv2elem(mu, np.asarray(r_N, float).reshape(3),
                                                      np.asarray(v_N, float).reshape(3)).rPeriap
                              - atmo_module.planetRadius) / 1e3  # [km]
                if atmosphere_tables.above_the_table(table_name, {sc_config.name: perigee_km}, top_km):
                    self._model_warnings.append(Finding(
                        f"{sc_config.name}: its perigee ({perigee_km:.0f} km) is above the top of "
                        f"{title} ({top_km:g} km): no drag acts on it while it stays above "
                        "(space_weather.atmosphere_table)", "run.above_atmosphere_table",
                        actual=f"{perigee_km:.0f} km", limit=f"{top_km:g} km"))
            if sc_config.facets and sc_config.facet_shadowing:
                # The same, with each facet's area cut to the part the 3D model
                # leaves open to the flow (engine.facet_shadowing, schema 22).
                drag_effector = facet_shadowing.attach(self._sim(), dyn_task_name, sc_object, "drag", sc_config.facets,
                                                       self._lit_table(sc_config),
                                                       scenario.sim_settings.record_interval_s)
            elif sc_config.facets:
                # Attitude-dependent drag and its torque: each facet
                # facing the flow pushes at its own centre of pressure.
                from Basilisk.simulation import facetDragDynamicEffector

                drag_effector = facetDragDynamicEffector.FacetDragDynamicEffector()
                for facet in sc_config.facets:
                    drag_effector.addFacet(float(facet.area_m2), float(facet.drag_coeff),
                                           _unit_vector(facet.normal_b), [float(v) for v in facet.location_b])
            else:
                from Basilisk.simulation import dragDynamicEffector

                drag_effector = dragDynamicEffector.DragDynamicEffector()
                drag_effector.coreParams.projectedArea = sc_config.drag_area_m2  # [m^2]
                drag_effector.coreParams.dragCoeff = sc_config.drag_coeff  # [-]
            if not sc_config.facet_shadowing:
                drag_effector.ModelTag = f"{sc_config.name}Drag"
                sc_object.addDynamicEffector(drag_effector)
            handle.drag_effector = drag_effector  # engine.monte_carlo disperses its coefficient
            # Density at the WGS-84 geodetic altitude and latitude (engine.geodetic_atmosphere);
            # the wind and the drag force use the real state.
            # With dp87 both read the state and the planet orientation at mid-step (engine.mid_step).
            environment_state_msg = self._environment_state_msg(ctx, sc_config, sc_object)
            proxy = geodetic_atmosphere.attach(self.scSim, ctx.env_task_name, sc_config.name, environment_state_msg,
                                               self._mid_step_planet_msg(ctx, central_body_state_out_msg),
                                               atmo_module.planetRadius)
            self._geodetic_proxies.append(proxy)
            atmo_module.addSpacecraftToModel(proxy.scStateOutMsg)
            wind_model.addSpacecraftToModel(environment_state_msg)
            density_msg = atmo_module.envOutMsgs[drag_index]
            if self.density_scale is not None:  # the density drag reads, scaled (decision MC-37)
                density_msg = self.density_scale.add(density_msg)
            drag_effector.atmoDensInMsg.subscribeTo(density_msg)
            if sc_config.model_analyses is not None and sc_config.model_analyses.surface_exposure:
                handle.density_recorder = self._record(density_msg)
                self.scSim.AddModelToTask(ctx.env_task_name, handle.density_recorder)
            drag_effector.windVelInMsg.subscribeTo(wind_model.envOutMsgs[drag_index])
            if build_journal.enabled():
                density_link = (f"{self.density_scale.ModelTag}.atmoOutMsgs[{drag_index}]"
                                if self.density_scale is not None else f"{atmo_module.ModelTag}.envOutMsgs[{drag_index}]")
                wind_link = f"{wind_model.ModelTag}.envOutMsgs[{drag_index}]"
                if sc_config.facet_shadowing:
                    _journal_shadowed(drag_effector, sc_index, sc_config, {"atmoDensInMsg": density_link,
                                                                           "windVelInMsg": wind_link})
                else:
                    _journal_drag(drag_effector, sc_index, sc_config, density_link, wind_link)
                _journal_drag_inputs(atmo_module, wind_model, proxy, sc_object, sc_index, drag_index)
            drag_index += 1
            if not sc_config.facet_shadowing:
                self._sim().AddModelToTask(dyn_task_name, drag_effector, 100)

        # -- Phase 4: solar radiation pressure (schema.scenario.
        # SpacecraftConfig.enable_srp) -- shares the eclipse model/
        # sc_eclipse_out_msg computed above; it is None only in a
        # heliocentric run with no other body to cast a shadow, where
        # the spacecraft is always lit.
        ctx.drag_index = drag_index

    def _build_srp(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Build the spacecraft's solar radiation pressure."""
        dyn_task_name, body_names = ctx.dyn_task_name, ctx.body_names
        sc_index = craft.sc_index
        sc_config = craft.sc_config
        sc_object = craft.sc_object
        handle = craft.handle
        sc_eclipse_out_msg = craft.sc_eclipse_out_msg
        eclipse_link = craft.eclipse_link
        if sc_config.enable_srp:
            if sc_config.facets and sc_config.facet_shadowing:
                # The same, with each facet's area cut to the part the 3D model
                # leaves in sunlight (engine.facet_shadowing, schema 22).
                srp_effector = facet_shadowing.attach(self._sim(), dyn_task_name, sc_object, "srp", sc_config.facets,
                                                      self._lit_table(sc_config),
                                                      ctx.scenario.sim_settings.record_interval_s)
                srp_effector.sunInMsg.subscribeTo(self._sun_state_out_msg)
            elif sc_config.facets:
                # Attitude-dependent SRP and its torque, from each lit
                # facet's own reflection fractions. Fixed facets: no
                # articulation, so each facet frame is the body frame.
                from Basilisk.simulation import facetSRPDynamicEffector

                srp_effector = facetSRPDynamicEffector.FacetSRPDynamicEffector()
                srp_effector.setNumFacets(len(sc_config.facets))
                srp_effector.setNumArticulatedFacets(0)
                for facet in sc_config.facets:
                    srp_effector.addFacet(float(facet.area_m2), np.eye(3), _unit_vector(facet.normal_b),
                                          [0.0, 0.0, 0.0], [float(v) for v in facet.location_b],
                                          float(facet.diffuse_coeff), float(facet.specular_coeff))
                srp_effector.sunInMsg.subscribeTo(self._sun_state_out_msg)
            else:
                from Basilisk.simulation import radiationPressure

                srp_effector = radiationPressure.RadiationPressure()
                srp_effector.area = sc_config.srp_area_m2  # [m^2]
                srp_effector.coefficientReflection = sc_config.srp_coeff  # [-]
                srp_effector.sunEphmInMsg.subscribeTo(self._sun_state_out_msg)
            if not sc_config.facet_shadowing:
                srp_effector.ModelTag = f"{sc_config.name}Srp"
                sc_object.addDynamicEffector(srp_effector)
            handle.srp_effector = srp_effector  # engine.monte_carlo disperses its coefficient
            if sc_eclipse_out_msg is not None:
                srp_effector.sunEclipseInMsg.subscribeTo(sc_eclipse_out_msg)
            if build_journal.enabled() and sc_config.facet_shadowing:
                _journal_shadowed(srp_effector, sc_index, sc_config, {"sunInMsg": _spice_link(body_names, "sun"),
                                                                      "sunEclipseInMsg": eclipse_link})
            elif build_journal.enabled():
                _journal_srp(srp_effector, sc_index, sc_config, _spice_link(body_names, "sun"), eclipse_link)
            if not sc_config.facet_shadowing:
                self._sim().AddModelToTask(dyn_task_name, srp_effector, 100)
            if sc_config.earth_radiation_pressure:
                self._build_earth_radiation_pressure(ctx, craft, srp_effector)

    def _build_earth_radiation_pressure(self, ctx: _BuildContext, craft: _SpacecraftBuild, srp_effector) -> None:
        """Build the spacecraft's Earth albedo and infrared pressure
        (engine.earth_radiation_pressure, schema 34): Basilisk's
        earthRadiationModel and the force that reads it, on the same area
        and coefficient, or the same facets, as the solar pressure."""
        sc_config = craft.sc_config
        shaded = bool(sc_config.facets and sc_config.facet_shadowing)
        model, module = earth_radiation_pressure.attach(
            self._sim(), ctx.dyn_task_name, craft.sc_object, ctx.central_body_state_out_msg, self._sun_state_out_msg,
            facets=sc_config.facets or None, table=self._lit_table(sc_config) if shaded else None,
            srp_effector=srp_effector, record_interval_s=ctx.scenario.sim_settings.record_interval_s)
        craft.handle.earth_radiation = module
        if build_journal.enabled():
            _journal_earth_radiation(model, module, craft.sc_index, sc_config, ctx.body_names)

        # -- gravity gradient torque (schema.scenario.SpacecraftConfig
        # .enable_gravity_gradient) -- reads the spacecraft's own
        # hub state (inertia/position/attitude) directly out of the
        # DynParamManager once attached, same as every other
        # DynamicEffector here; only needs the central body's own
        # already-registered planet properties (grav_factory.addBodiesTo()
        # above already put them there for every spacecraft), so no
        # extra message wiring -- confirmed against
        # GravityGradientEffector/_UnitTest/test_gravityGradient.py's
        # own call sequence (addPlanetName() + addDynamicEffector()),
        # not guessed; class/attribute names additionally confirmed to
        # exist against a real built Basilisk module directly (not
        # just the test source). Same verification status as the rest
        # of this file (see kernels.py's own docstring): a full
        # dynamics RUN could not be exercised in this development
        # sandbox, because every scenario's build() needs SPICE
        # kernels (see build_spice_interface() above) and this
        # sandbox's network egress to naif.jpl.nasa.gov/the
        # hanspeterschaub.info backup mirror is blocked -- confirmed
        # this is the exact same pre-existing limitation, not
        # something new (an already-passing test elsewhere in this
        # suite, test_service_run_live.py, fails with the identical
        # blocked-kernel-download error when re-run here). See
        # tests/test_gravity_gradient.py for the regression test this
        # would run given SPICE kernel access.
        # Only the CENTRAL body's contribution is added:
        # a third-body perturber's gravity-gradient torque is smaller
        # than the central body's by roughly (central body's distance /
        # third body's distance)^3 -- negligible for every perturber
        # this schema supports (sun/moon/planets at real mission
        # distances), so adding it would cost an extra import per
        # third body for no measurable effect.

    def _build_torques(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Build the spacecraft's gravity-gradient and disturbance torques; refuse actuators without flight
        software."""
        scenario = ctx.scenario
        dyn_task_name = ctx.dyn_task_name
        central_body = ctx.central_body
        mu = ctx.mu
        central_body_state_out_msg = ctx.central_body_state_out_msg
        sc_index, sc_config, sc_object, handle = craft.sc_index, craft.sc_config, craft.sc_object, craft.handle
        if sc_config.enable_gravity_gradient:
            from Basilisk.simulation import GravityGradientEffector

            gg_effector = GravityGradientEffector.GravityGradientEffector()
            gg_effector.ModelTag = f"{sc_config.name}GravityGradient"
            gg_effector.addPlanetName(central_body.planetName)
            sc_object.addDynamicEffector(gg_effector)
            self.scSim.AddModelToTask(dyn_task_name, gg_effector, 100)

        # Model analyses: the disturbance torques, recorded only (engine.disturbance_recorder).
        if sc_config.model_analyses is not None and sc_config.model_analyses.disturbance_torques:
            field_msg = None
            if _residual_dipole(sc_config) and self._mag_field_model is not None:
                env_index = len(self._mag_field_model.scStateInMsgs)
                self._mag_field_model.addSpacecraftToModel(sc_object.scStateOutMsg)
                field_msg = self._mag_field_model.envOutMsgs[env_index]
                if build_journal.enabled():
                    build_journal.record(self._mag_field_model, f"scStateInMsgs[{env_index}]",
                                         f"{sc_config.name}.scStateOutMsg", build_journal.FIELD,
                                         f"spacecraft[{sc_index}].model_analyses.residual_dipole_a_m2 (the "
                                         "disturbance torque of the residual dipole)")
            handle.disturbance_recorder = disturbance_recorder.DisturbanceRecorder(
                f"{sc_config.name}Disturbances", sc_object, mu, central_body_state_out_msg,
                handle.drag_effector, handle.srp_effector, field_msg,
                sc_config.model_analyses.residual_dipole_a_m2, scenario.sim_settings.record_interval_s)
            if build_journal.enabled():
                _journal_disturbance_recorder(handle.disturbance_recorder, sc_index, sc_config)
            self.scSim.AddModelToTask(dyn_task_name, handle.disturbance_recorder, disturbance_recorder.PRIORITY)

        if sc_config.actuators and sc_config.fsw_mode is None:
            raise SimulationServiceError(
                f"{sc_config.name}: actuators are configured but fsw_mode is None -- an actuator needs a "
                "guidance+control chain (fsw_mode) commanding it, or it will never receive a torque "
                "command. Set fsw_mode, or remove the actuator(s)."
            )

    def _build_flight_software(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Build the spacecraft's flight software (fsw_mode): navigation, guidance, control and actuators.
        The navigation sensor and the actuators are in the dynamics task; guidance, the controller and the
        commands in the flight software's task (decision TRATE-3)."""
        dyn_task_name, fsw_task_name, mu = ctx.dyn_task_name, ctx.fsw_task_name, ctx.mu
        sc_index = craft.sc_index
        sc_config = craft.sc_config
        sc_object = craft.sc_object
        handle = craft.handle
        fsw_inertia = craft.fsw_inertia
        sc_eclipse_out_msg = craft.sc_eclipse_out_msg
        sensor_models = craft.sensor_models
        fsw_links = craft.fsw_links
        if sc_config.magnetic_momentum_management is not None and self._mag_field_model is None:
            raise SimulationServiceError(
                f"{sc_config.name}: magnetic_momentum_management needs a central body with a magnetic field model "
                f"({', '.join(MAGNETIC_FIELDS)}), not {ctx.gravity.central_body!r}, as a 'magnetometer' sensor does"
            )

        nav = fsw.build_simple_nav(
            self.scSim, dyn_task_name, sc_config.name, sc_object, sun_state_out_msg=self._sun_state_out_msg,
            navigation_error=sc_config.navigation_error, sc_index=sc_index, links=fsw_links,
        )
        self._build_truth_nav(handle, sc_config, sc_object, nav, dyn_task_name, fsw_links)
        nav = self._build_blinded_nav(handle, sc_config, sc_object, nav, dyn_task_name, sc_eclipse_out_msg)
        veh_config_msg = fsw.build_vehicle_config_msg(fsw_inertia)

        # Real sun-heading ESTIMATION (schema.scenario's
        # fsw_params['use_css_estimation']) instead of reading
        # simpleNav's truth vehSunPntBdy -- Scenario.validate()
        # already guarantees a coarse_sun_sensor sensor is present
        # whenever this is set. Built BEFORE build_guidance() so its
        # output message can be passed straight in, rather than
        # re-subscribing sunSafePoint's input after the fact (the
        # pattern build_mtb_desaturation uses for rwMotorCmdInMsg,
        # not needed here since nothing else has already subscribed
        # to sunDirectionInMsg yet at this point).
        sun_direction_override_msg = None
        if sc_config.fsw_mode == "sunSafePoint" and sc_config.fsw_params.get("use_css_estimation"):
            if self._sun_state_out_msg is None:
                raise SimulationServiceError(
                    f"{sc_config.name}: fsw_params['use_css_estimation'] needs 'sun' to be SPICE-tracked "
                    "-- add 'sun' to gravity.third_body_perturbers (or set it as gravity.central_body)"
                )
            css_sensors = [s for s in sc_config.sensors if s.kind == "coarse_sun_sensor"]
            sun_direction_override_msg, css_devices = fsw.build_css_sun_estimation(
                self.scSim, dyn_task_name, sc_config.name, sc_object, css_sensors, self._sun_state_out_msg,
                sun_eclipse_in_msg=sc_eclipse_out_msg, albedo_msgs=handle.albedo_msgs,
                sensor_models=sensor_models, seed_links=self._seed_links, sc_index=sc_index,
                indices=_indices(sc_config.sensors, "coarse_sun_sensor") if fsw_links is not None else None,
                links=fsw_links, fsw_task_name=fsw_task_name,
            )
            # Must outlive build() -- see engine.fsw.build_css_sun_estimation's
            # docstring and self._css_estimation_devices's own comment.
            self._css_estimation_devices.append(css_devices)
            handle.css_sun_estimate_recorder = self._record(sun_direction_override_msg)
            self.scSim.AddModelToTask(fsw_task_name, handle.css_sun_estimate_recorder)

        if sc_config.fsw_mode == "attitudeTimeline":
            guid_msg = self._build_attitude_timeline(ctx, craft, nav)
        elif sc_config.fsw_mode in attitude_modes.SMS_ATTITUDE_MODES:
            guid_msg = None  # the controller writes it (engine.attitude_modes), built with the actuators
        else:
            guid_msg = self._build_mode_guidance(
                ctx, craft, nav, sc_config.name, sc_config.fsw_mode, sc_config.fsw_params,
                sun_direction_override_msg=sun_direction_override_msg, references=self._references(ctx, craft))

        if self._flies_plan(sc_config):
            from ..operations import execution

            handle.plan_executor = execution.build(self, dyn_task_name, sc_config, nav, mu, self.plan,
                                                   handle.battery_module)
            guid_msg = handle.plan_executor.arbitrator.attGuidOutMsg
            self._drive_bus_load(dyn_task_name, sc_config.name, handle, handle.plan_executor.writer)
            if fsw_links is not None:
                fsw_links["guid"] = f"{handle.plan_executor.arbitrator.ModelTag}.attGuidOutMsg"

        if sc_config.flight_software is not None and sc_config.flight_software.modes:
            guid_msg = self._build_mode_manager(ctx, craft, nav, guid_msg)

        guid_msg = self._build_approach(ctx, craft, nav, guid_msg)
        if sc_config.fsw_mode in attitude_modes.SMS_ATTITUDE_MODES:
            mrp = self._build_attitude_mode(ctx, craft, nav)
        else:
            mrp = self._build_actuators(ctx, craft, guid_msg, veh_config_msg, nav)

        target = target_pointing.recorder_message(sc_config.fsw_mode, sc_config.fsw_params, self._planet_state_out_msgs,
                                                  self._ground_locations)
        if target is not None:
            handle.target_recorder = self._record_on(dyn_task_name, target)
        handle.nav_recorder = self._record(nav.attOutMsg)
        handle.attitude_msg = nav.attOutMsg
        handle.control_torque_recorder = self._record(mrp.cmdTorqueOutMsg)
        self.scSim.AddModelToTask(dyn_task_name, handle.nav_recorder)
        self.scSim.AddModelToTask(fsw_task_name, handle.control_torque_recorder)

    def _build_approach(self, ctx: _BuildContext, craft: _SpacecraftBuild, nav, guid_msg):
        """The guided approach that the spacecraft flies as spacecraft 2 of a docking (engine.approach, schema 43).
        Returns the guidance message in force: ``guid_msg`` without one."""
        found = next((d for d in ctx.scenario.dockings
                      if d.approach is not None and d.spacecraft_2 == craft.sc_config.name), None)
        if found is None:
            return guid_msg
        step_s = ctx.scenario.sim_settings.fsw_rate_s()
        if step_s > approach.longest_step(found.approach):
            raise SimulationServiceError(approach.step_problem(found, step_s))
        links = craft.fsw_links
        config_1 = next(sc for sc in ctx.scenario.spacecraft if sc.name == found.spacecraft_1)
        flight = approach.build(self.scSim, ctx.fsw_task_name, ctx.dyn_task_name, found, (config_1, craft.sc_config),
                                craft.sc_object, nav, guid_msg, ctx.mu, ctx.scenario.sim_settings.record_interval_s)
        self._flights[found.name] = flight
        if links is not None:
            approach.journal(flight, f"dockings[{ctx.scenario.dockings.index(found)}]", f"spacecraft[{craft.sc_index}]",
                             ".".join(docking.carrier_link(found, config_1)), nav.ModelTag, links.get("guid", ""))
            links["guid"] = f"{flight.thrust.ModelTag}.attGuidOutMsg"
        return flight.thrust.attGuidOutMsg

    def _build_mode_guidance(self, ctx: _BuildContext, craft: _SpacecraftBuild, nav, tag: str, fsw_mode: str,
                             fsw_params: dict, **options):
        """The guidance of one pointing mode (``fsw.build_guidance``, which takes ``options``), with the
        ephemeris of the body it points at. Returns its guidance message."""
        target_body = fsw_params.get("target_body")
        eph_msg = None
        if fsw_mode == "locationPointing" and target_body:
            # Scenario.validate() already guarantees target_body
            # is one of self._planet_state_out_msgs's keys (gravity
            # .central_body or a third_body_perturbers entry).
            eph_msg = fsw.build_ephemeris_converter(
                self.scSim, ctx.fsw_task_name, tag, target_body, self._planet_state_out_msgs[target_body],
                sc_index=craft.sc_index,
                links={"planet": _spice_link(ctx.body_names, target_body)} if craft.fsw_links is not None else None)
        try:
            return fsw.build_guidance(self.scSim, ctx.fsw_task_name, tag, fsw_mode, fsw_params, nav, ctx.mu,
                                      self._ground_locations, target_body_eph_msg=eph_msg, sc_index=craft.sc_index,
                                      **options)
        except fsw.FswError as exc:
            raise SimulationServiceError(str(exc)) from exc

    def _references(self, ctx: _BuildContext, craft: _SpacecraftBuild):
        """What puts the spacecraft's own reference modules after the guidance's reference attitude
        (engine.fsw_chain), or None without any."""
        section = craft.sc_config.flight_software
        if section is None or not section.modules("reference"):
            return None
        return lambda message, module: fsw_chain.build_references(
            self.scSim, ctx.fsw_task_name, craft.sc_config.name, section, message, module, craft.sc_index)

    def _mode_manager_class(self):
        """The mode manager, or the same in C++ for a run with cFS, where a command can set the mode."""
        if self.cfs is None:
            return native_modules.of(mode_manager.ModeManager)
        from ..cfs import mode_switch

        return mode_switch.make

    def _build_mode_manager(self, ctx: _BuildContext, craft: _SpacecraftBuild, nav, guid_msg):
        """The spacecraft's further pointing modes and the switch between them and ``guid_msg``, the
        guidance of its own ``fsw_mode`` (engine.mode_manager). Returns the guidance message in force."""
        sc_config, handle, index = craft.sc_config, craft.handle, craft.sc_index
        section = sc_config.flight_software
        manager = self._mode_manager_class()(f"{sc_config.name}_modeManager", section.mode_names(), section.transitions,
                                             float(ctx.scenario.sim_settings.record_interval_s or 0.0))
        messages = [guid_msg]
        for number, mode in enumerate(section.modes):
            at = f"spacecraft[{index}].flight_software.modes[{number}].fsw_params"
            messages.append(self._build_mode_guidance(
                ctx, craft, nav, f"{sc_config.name}_mode{number + 1}", mode.fsw_mode, mode.fsw_params,
                param_paths={key: f"{at}.{key}" for key in mode.fsw_params}))
        for reader, message in zip(manager.guidInMsgs, messages):
            reader.subscribeTo(message)
        manager.navInMsg.subscribeTo(nav.attOutMsg)
        signals = {t.signal for t in section.transitions}
        if "battery_fraction" in signals:
            battery: Any = handle.battery_module
            manager.batteryInMsg.subscribeTo(battery.batPowerOutMsg)
            manager.battery_capacity_ws = sc_config.power.battery_capacity_wh * 3600.0  # [W*s]
        if "sunlight_fraction" in signals:
            if craft.sc_eclipse_out_msg is None:
                raise SimulationServiceError(f"{sc_config.name}: flight_software: sunlight_fraction needs the "
                                             "spacecraft's shadow, and this run has none")
            manager.eclipseInMsg.subscribeTo(craft.sc_eclipse_out_msg)
        self._sim().AddModelToTask(ctx.fsw_task_name, manager)
        handle.mode_manager = manager
        if craft.fsw_links is not None:
            self._journal_mode_manager(craft, manager, signals, nav)
        return manager.attGuidOutMsg

    @staticmethod
    def _journal_mode_manager(craft: _SpacecraftBuild, manager, signals: set[str], nav) -> None:
        """Record in the build journal what the mode manager has and reads."""
        record, links, at = build_journal.record, craft.fsw_links, f"spacecraft[{craft.sc_index}]"
        section = craft.sc_config.flight_software
        record(manager, "names", manager.names, build_journal.FIELD, f"{at}.fsw_mode, {at}.flight_software.modes")
        record(manager, "transitions", [f"{t.from_mode} to {t.to_mode}" for t in section.transitions],
               build_journal.FIELD, f"{at}.flight_software.transitions")
        sources = [links.get("guid", "")] + [fsw.guidance_link(f"{craft.sc_config.name}_mode{number}", mode.fsw_mode)
                                             for number, mode in enumerate(section.modes, 1)]
        for number, source in enumerate(sources):
            record(manager, f"guidInMsgs[{number}]", source, build_journal.ENGINE_DEFAULT,
                   f"engine.service: the guidance of the mode {manager.names[number]!r}")
        record(manager, "navInMsg", f"{nav.ModelTag}.attOutMsg", build_journal.ENGINE_DEFAULT,
               "engine.service: the navigation's attitude")
        if "battery_fraction" in signals:
            battery: Any = craft.handle.battery_module
            record(manager, "batteryInMsg", f"{battery.ModelTag}.batPowerOutMsg", build_journal.ENGINE_DEFAULT,
                   "engine.service: the charge of the battery")
            record(manager, "battery_capacity_ws", manager.battery_capacity_ws, build_journal.FIELD,
                   f"{at}.power.battery_capacity_wh (W*h to W*s)", unit="W*s")
        if "sunlight_fraction" in signals:
            record(manager, "eclipseInMsg", craft.eclipse_link, build_journal.ENGINE_DEFAULT,
                   "engine.service: the spacecraft's shadow")
        links["guid"] = f"{manager.ModelTag}.attGuidOutMsg"

    @staticmethod
    def _give_wheel_speeds(craft: _SpacecraftBuild, wheels) -> None:
        """The wheels are built after the mode manager, which may look at their speeds."""
        manager: Any = craft.handle.mode_manager
        if manager is None or not any(t.signal == "wheel_speed_fraction" for t in manager.transitions):
            return
        manager.rwSpeedsInMsg.subscribeTo(craft.handle.rw_speed_out_msg)
        manager.wheel_limits_rad_s = [float(wheel.Omega_max) for wheel in wheels]
        if min(manager.wheel_limits_rad_s) <= 0.0:
            raise SimulationServiceError(f"{craft.sc_config.name}: flight_software: wheel_speed_fraction needs the "
                                         "largest speed (Omega_max) of each wheel")
        if craft.fsw_links is not None:
            build_journal.record(manager, "rwSpeedsInMsg", f"{craft.sc_config.name}_reactionWheels.rwSpeedOutMsg",
                                 build_journal.ENGINE_DEFAULT, "engine.service: the speeds of the wheels")
            build_journal.record(manager, "wheel_limits_rad_s", manager.wheel_limits_rad_s, build_journal.ENGINE_DEFAULT,
                                 "engine.service: the largest speed of each wheel", unit="rad/s")

    def _build_controller(self, craft: _SpacecraftBuild, task_name: str, guid_msg, veh_config_msg, step_s: float,
                          rw_config_msg=None, rw_speed_msg=None):
        """The attitude controller: mrpFeedback, or the spacecraft's own chain (engine.fsw_chain) with or
        without it. Returns the module that writes the torque command."""
        sc_config, links = craft.sc_config, craft.fsw_links
        section = sc_config.flight_software
        mrp = None
        if fsw_chain.needs_app_controller(section):
            mrp = fsw.build_mrp_feedback(
                self.scSim, task_name, sc_config.name, guid_msg, veh_config_msg, sc_config.control_params,
                rw_config_msg=rw_config_msg, rw_speed_out_msg=rw_speed_msg, inertia_kg_m2=craft.fsw_inertia,
                sc_index=craft.sc_index, links=links)
        if not fsw_chain.has_control(section):
            return mrp
        return fsw_chain.build_control(
            self.scSim, task_name, sc_config.name, section, (guid_msg, (links or {}).get("guid", "")), veh_config_msg,
            step_s, craft.fsw_inertia, craft.sc_index, mrp, rw_config_msg, rw_speed_msg,
            inertia_paths=(links or {}).get("inertia", ""))

    def _build_attitude_timeline(self, ctx: _BuildContext, craft: _SpacecraftBuild, nav):
        """The attitude timeline's reference (engine.attitude_timeline) and its attTrackingError; returns
        the guidance message. Its spacecraft targets and pass events are linked once every spacecraft
        and access message exists (:meth:`_connect_attitude_timelines`)."""
        sc_config, handle = craft.sc_config, craft.handle
        module = attitude_timeline.build(
            self.scSim, ctx.fsw_task_name, sc_config.name, sc_config.attitude_timeline, nav, ctx.mu,
            central_state_msg=ctx.central_body_state_out_msg, sun_state_msg=self._sun_state_out_msg,
            eclipse_msg=craft.sc_eclipse_out_msg, body_state_msgs=self._planet_state_out_msgs,
            station_positions=self._ground_station_positions)
        handle.attitude_timeline = module
        if build_journal.enabled():
            at = f"spacecraft[{craft.sc_index}].attitude_timeline"
            build_journal.record(module, "entries", [entry.name for entry in module.entries], build_journal.FIELD,
                                 f"{at} (the entries' names, in order)")
            build_journal.record(module, "mu", module.mu, build_journal.FIELD,
                                 "gravity.central_body (the gravity body's mu)", unit="m^3/s^2")
            build_journal.record(module, "transInMsg", f"{nav.ModelTag}.transOutMsg", build_journal.ENGINE_DEFAULT,
                                 "engine.attitude_timeline: the navigation's position and velocity")
        return fsw._wrap_with_att_tracking_error(self.scSim, ctx.fsw_task_name, sc_config.name,
                                                 module.attRefOutMsg, nav, module, self._references(ctx, craft))

    def _connect_attitude_timelines(self, ctx: _BuildContext) -> None:
        """Link each attitude timeline's spacecraft targets and pass events, now that every spacecraft
        and access message exists."""
        state_msgs = {}
        for name, handle in self._handles.items():
            sc_object: Any = handle.sc_object
            state_msgs[name] = sc_object.scStateOutMsg
        for name, handle in self._handles.items():
            if handle.attitude_timeline is None:
                continue
            attitude_timeline.link_spacecraft(handle.attitude_timeline, state_msgs)
            attitude_timeline.link_access(handle.attitude_timeline, self._access_out_msgs, name)

    def _lit_table(self, sc_config):
        """The facet lit-fraction table of ``sc_config`` (engine.facet_shadowing),
        made once for its drag and its radiation pressure."""
        from ..analyses.common import AnalysisError, scene

        tables = self.__dict__.setdefault("_lit_tables", {})
        if sc_config.name not in tables:
            try:
                found = scene(sc_config, base_dir=self._model_base_dir())
            except AnalysisError as exc:
                raise SimulationServiceError(f"{sc_config.name}: facet_shadowing: {exc}") from exc
            table = facet_shadowing.lit_table(sc_config.facets, found)
            if table.unmatched:
                self._model_warnings.append(Finding(
                    f"{sc_config.name}: facet_shadowing: no face of the 3D model has the name of facet(s) "
                    f"{', '.join(table.unmatched)}: they are never shadowed (name a facet 'part: face' to match)",
                    "run.facet_shadowing_unmatched"))
            tables[sc_config.name] = table
        return tables[sc_config.name]

    def _sim(self):
        """The Basilisk simulation, which build() makes before any step
        adds a module to it."""
        if self.scSim is None:
            raise RuntimeError("the simulation is not built yet")
        return self.scSim

    def _build_attitude_mode(self, ctx: _BuildContext, craft: _SpacecraftBuild, nav):
        """``fsw_mode`` ``spinStabilised`` or ``momentumBias``: SMS's own
        controller (engine.attitude_modes) and the actuators it drives.
        Returns the controller, whose ``cmdTorqueOutMsg`` is recorded as for
        mrpFeedback."""
        scenario, dyn_task_name = ctx.scenario, ctx.dyn_task_name
        sc_index, sc_config, sc_object, handle = craft.sc_index, craft.sc_config, craft.sc_object, craft.handle
        record_interval = float(scenario.sim_settings.record_interval_s or 0.0)
        at = f"spacecraft[{sc_index}]"
        handle.attitude_mode_kind = sc_config.fsw_mode
        if sc_config.fsw_mode == "spinStabilised":
            module = attitude_modes.SpinController(f"{sc_config.name}_spinControl", craft.fsw_inertia,
                                                   sc_config.fsw_params, record_interval)
            module.navAttInMsg.subscribeTo(nav.attOutMsg)
            self._sim().AddModelToTask(dyn_task_name, module)
            self._journal_attitude_mode(module, nav, at)
            handle.attitude_mode = module
            thrusters = [a for a in sc_config.actuators if a.kind == "thruster"]
            command = self._command_of(dyn_task_name, module, module.attGuidOutMsg, sc_config.name, handle)
            if thrusters:
                veh_config_msg = fsw.build_vehicle_config_msg(craft.fsw_inertia)
                handle.attitude_mode_veh_config = veh_config_msg  # must outlive build()
                thr_factory, thruster_effector, thr_config_msg = fsw.build_thrusters(
                    self.scSim, dyn_task_name, sc_config.name, sc_object, thrusters, sc_index=sc_index,
                    indices=_indices(sc_config.actuators, "thruster") if craft.fsw_links is not None else None)
                self._device_parameters.update(effective_config.factory_devices(
                    thr_factory.thrusterList, thrusters, f"spacecraft[{sc_config.name}].actuators",
                    effective_config.THRUSTER_ATTRIBUTES))
                handle.num_thrusters = len(thrusters)
                handle.thruster_effector = thruster_effector
                _, firing_logic = fsw.build_thruster_force_mapping(
                    self.scSim, dyn_task_name, sc_config.name, command, thr_config_msg, veh_config_msg,
                    thruster_effector, scenario=scenario)
                handle.thruster_on_time_recorder = self._record(firing_logic.onTimeOutMsg)
                self._sim().AddModelToTask(dyn_task_name, handle.thruster_on_time_recorder)
                if sc_config.fuel_tank is not None:
                    handle.fuel_tank_effector = fsw.build_fuel_tank(
                        self.scSim, dyn_task_name, sc_config.name, sc_object, thruster_effector,
                        sc_config.fuel_tank, models=handle.fuel_tank_models, sc_index=sc_index)
                    handle.fuel_tank_recorder = self._record(handle.fuel_tank_effector.fuelTankOutMsg)
                    self._sim().AddModelToTask(dyn_task_name, handle.fuel_tank_recorder)
            else:
                fsw.build_idealized_actuation(self.scSim, dyn_task_name, sc_config.name, sc_object, command)
            return module

        wheels = [a for a in sc_config.actuators if a.kind == "reaction_wheel"]
        rods = [a for a in sc_config.actuators if a.kind == "magnetic_torque_rod"]
        rw_factory, rw_state_effector, _ = fsw.build_reaction_wheels(
            self.scSim, dyn_task_name, sc_config.name, sc_object, wheels, sc_index=sc_index,
            indices=_indices(sc_config.actuators, "reaction_wheel") if craft.fsw_links is not None else None)
        self._device_parameters.update(effective_config.factory_devices(
            rw_factory.rwList, wheels, f"spacecraft[{sc_config.name}].actuators", effective_config.RW_ATTRIBUTES))
        wheel = next(iter(rw_factory.rwList.values()))
        module = attitude_modes.MomentumBiasController(
            f"{sc_config.name}_momentumBias", craft.fsw_inertia, sc_config.fsw_params,
            [float(v[0]) if isinstance(v, (list, tuple)) else float(v) for v in wheel.gsHat_B], float(wheel.Js),
            float(wheel.Omega), [a.params["gtHat_B"] for a in rods], [a.params["max_dipole_a_m2"] for a in rods],
            record_interval)
        module.navAttInMsg.subscribeTo(nav.attOutMsg)
        module.navTransInMsg.subscribeTo(nav.transOutMsg)
        module.rwSpeedsInMsg.subscribeTo(rw_state_effector.rwSpeedOutMsg)
        rw_state_effector.rwMotorCmdInMsg.subscribeTo(module.rwMotorTorqueOutMsg)
        if rods:
            if self._mag_field_model is None:  # unreachable if Scenario.validate() passed
                raise SimulationServiceError(f"{sc_config.name}: momentum-bias torque rods need a magnetic field")
            env_index = len(self._mag_field_model.scStateInMsgs)
            self._mag_field_model.addSpacecraftToModel(sc_object.scStateOutMsg)
            module.magInMsg.subscribeTo(self._mag_field_model.envOutMsgs[env_index])
            config = messaging.MTBArrayConfigMsgPayload()
            axes = [[float(v) for v in a.params["gtHat_B"]] for a in rods]
            config.numMTB = len(rods)
            config.GtMatrix_B = [g[0] for g in axes] + [g[1] for g in axes] + [g[2] for g in axes]
            config.maxMtbDipoles = [float(a.params["max_dipole_a_m2"]) for a in rods]
            handle.attitude_mode_mtb_config = messaging.MTBArrayConfigMsg().write(config)  # must outlive build()
            mtb_effector = MtbEffector.MtbEffector()
            mtb_effector.ModelTag = f"{sc_config.name}_mtbEffector"
            mtb_effector.mtbCmdInMsg.subscribeTo(module.mtbCmdOutMsg)
            mtb_effector.mtbParamsInMsg.subscribeTo(handle.attitude_mode_mtb_config)
            mtb_effector.magInMsg.subscribeTo(self._mag_field_model.envOutMsgs[env_index])
            sc_object.addDynamicEffector(mtb_effector)
            self.scSim.AddModelToTask(dyn_task_name, mtb_effector)
            handle.attitude_mode_mtb = mtb_effector
            handle.num_mtb = len(rods)
            handle.mtb_dipole_recorder = self._record(module.mtbCmdOutMsg)
            self.scSim.AddModelToTask(dyn_task_name, handle.mtb_dipole_recorder)
        self._sim().AddModelToTask(dyn_task_name, module)
        self._journal_attitude_mode(module, nav, at)
        handle.attitude_mode = module
        handle.num_rw = 1
        handle.rw_state_effector = rw_state_effector
        handle.rw_speed_recorder = self._record(rw_state_effector.rwSpeedOutMsg)
        handle.rw_speed_out_msg = rw_state_effector.rwSpeedOutMsg
        self._sim().AddModelToTask(dyn_task_name, handle.rw_speed_recorder)
        return module

    @staticmethod
    def _journal_attitude_mode(module, nav, at: str) -> None:
        """The build journal's entries for an engine.attitude_modes controller."""
        if not build_journal.enabled():
            return
        build_journal.record(module, "navAttInMsg", f"{nav.ModelTag}.attOutMsg", build_journal.ENGINE_DEFAULT,
                             "engine.attitude_modes: the navigation's attitude")
        for key, value in module.settings.items():
            build_journal.record(module, key, value, build_journal.FIELD, f"{at}.fsw_params.{key} (or its default, "
                                 "engine.attitude_modes)")

    def _build_actuators(self, ctx: _BuildContext, craft: _SpacecraftBuild, guid_msg, veh_config_msg, nav=None):
        """Build the spacecraft's control and actuators (reaction wheels, thrusters, magnetic torque
        bars, or ideal actuation) that follow the guidance ``guid_msg``. Returns the attitude
        controller (mrpFeedback), whose torque command is recorded."""
        scenario, dyn_task_name, fsw_task_name = ctx.scenario, ctx.dyn_task_name, ctx.fsw_task_name
        sc_index, sc_config, sc_object, handle = craft.sc_index, craft.sc_config, craft.sc_object, craft.handle
        fsw_inertia, sensor_models, fsw_links = craft.fsw_inertia, craft.sensor_models, craft.fsw_links
        fsw_step_s = scenario.sim_settings.fsw_rate_s()  # [s]
        rw_actuators = [a for a in sc_config.actuators if a.kind == "reaction_wheel"]
        cmg_actuators = [a for a in sc_config.actuators if a.kind == cmg.KIND]
        if cmg_actuators:
            largest = cmg.largest_step([a.params for a in cmg_actuators], fsw_inertia)
            step = float(scenario.sim_settings.dynamics_task_rate_s)
            if step > largest:
                raise SimulationServiceError(
                    f"{sc_config.name}: the control moment gyros need a dynamics step of at most {largest:.3g} s "
                    f"(sim_settings.dynamics_task_rate_s is {step:g} s): the gimbals and the body exchange momentum "
                    "faster than a larger step can follow (engine.cmg)")
            mrp = self._build_controller(craft, dyn_task_name, guid_msg, veh_config_msg, step)
            command = self._command_of(dyn_task_name, mrp, guid_msg, sc_config.name, handle)
            effector, steering, servo, config_msg = cmg.build(self.scSim, dyn_task_name, sc_config.name, sc_object,
                                                              cmg_actuators, command, nav, guid_msg)
            handle.cmg_modules = (effector, steering, servo, config_msg)  # the config message must outlive build()
            handle.cmg_actuators = list(cmg_actuators)
            handle.cmg_recorder = self._record(effector.speedOutMsg)
            self._sim().AddModelToTask(dyn_task_name, handle.cmg_recorder)
            if build_journal.enabled():
                build_journal.record(steering, "W0_s", cmg.W0_S, build_journal.ENGINE_DEFAULT,
                                     "engine.cmg: vscmgVelocitySteering's documented weight")
                build_journal.record(steering, "W_g", cmg.W_G, build_journal.ENGINE_DEFAULT,
                                     "engine.cmg: vscmgVelocitySteering's documented weight")
                build_journal.record(steering, "mu", cmg.MU, build_journal.ENGINE_DEFAULT,
                                     "engine.cmg: vscmgVelocitySteering's documented value")
                build_journal.record(servo, "K_gammaDot", cmg.K_GAMMA_DOT, build_journal.ENGINE_DEFAULT,
                                     "engine.cmg: vscmgGimbalRateServo's documented gain", unit="1/s")
                build_journal.record(effector, "VSCMGs", [a.name for a in cmg_actuators], build_journal.FIELD,
                                     f"spacecraft[{sc_index}].actuators (the control_moment_gyro entries)")
        elif rw_actuators:
            rw_indices = _indices(sc_config.actuators, "reaction_wheel") if fsw_links is not None else None
            rw_factory, rw_state_effector, rw_config_msg = fsw.build_reaction_wheels(
                self.scSim, dyn_task_name, sc_config.name, sc_object, rw_actuators, sc_index=sc_index,
                indices=rw_indices,
            )
            self._device_parameters.update(effective_config.factory_devices(
                rw_factory.rwList, rw_actuators, f"spacecraft[{sc_config.name}].actuators",
                effective_config.RW_ATTRIBUTES))
            handle.num_rw = len(rw_actuators)
            handle.rw_state_effector = rw_state_effector
            mrp = self._build_controller(craft, fsw_task_name, guid_msg, veh_config_msg, fsw_step_s, rw_config_msg,
                                         rw_state_effector.rwSpeedOutMsg)
            command = self._command_of(fsw_task_name, mrp, guid_msg, sc_config.name, handle)
            rw_motor_torque_mod = fsw.build_rw_motor_torque(
                self.scSim, fsw_task_name, sc_config.name, command, rw_config_msg, rw_state_effector
            )
            handle.rw_speed_recorder = self._record(rw_state_effector.rwSpeedOutMsg)
            handle.rw_speed_out_msg = rw_state_effector.rwSpeedOutMsg
            self.scSim.AddModelToTask(dyn_task_name, handle.rw_speed_recorder)
            self._give_wheel_speeds(craft, rw_factory.rwList.values())

            # Thermal simulation: an OPTIONAL motor-thermal model
            # (motorThermal.MotorThermal) for whichever wheels in
            # rw_actuators actually set the motor_thermal_* param
            # group -- most have none, so this is usually a no-op.
            # Must pass rw_actuators (the exact list/order just used
            # to build rw_state_effector above), not sc_config.actuators,
            # since rwOutMsgs is indexed by THAT creation order --
            # see build_reaction_wheel_motor_thermal's own docstring.
            rw_thermal_out_msgs = fsw.build_reaction_wheel_motor_thermal(
                self.scSim, dyn_task_name, sc_config.name, rw_state_effector, rw_actuators,
                sc_index=sc_index, indices=rw_indices,
            )
            for actuator_name, temp_msg in rw_thermal_out_msgs.items():
                handle.rw_motor_thermal_recorders[actuator_name] = self._record(temp_msg)
                self.scSim.AddModelToTask(dyn_task_name, handle.rw_motor_thermal_recorders[actuator_name])

            # Reaction-wheel momentum desaturation via thrusters
            # (schema.scenario.MomentumDumpingConfig) -- a SEPARATE
            # actuation path from the "thruster" actuator kind's own
            # control chain (build_thruster_force_mapping), built
            # only here because reaction wheels remain the PRIMARY
            # control actuator; Scenario.validate() already
            # guarantees "thruster" actuators are present whenever
            # momentum_dumping is set.
            if sc_config.momentum_dumping is not None:
                desat_thruster_actuators = [a for a in sc_config.actuators if a.kind == "thruster"]
                thruster_indices = _indices(sc_config.actuators, "thruster") if fsw_links is not None else None
                desat_factory, desat_thruster_effector, desat_thr_config_msg = fsw.build_thrusters(
                    self.scSim, dyn_task_name, f"{sc_config.name}_desat", sc_object, desat_thruster_actuators,
                    sc_index=sc_index, indices=thruster_indices,
                )
                self._device_parameters.update(effective_config.factory_devices(
                    desat_factory.thrusterList, desat_thruster_actuators,
                    f"spacecraft[{sc_config.name}].actuators", effective_config.THRUSTER_ATTRIBUTES))
                _, _, desat_dumping = fsw.build_momentum_dumping(
                    self.scSim, fsw_task_name, sc_config.name, rw_config_msg,
                    rw_state_effector.rwSpeedOutMsg, desat_thr_config_msg, veh_config_msg,
                    desat_thruster_effector, sc_config.momentum_dumping, sc_index=sc_index,
                )
                handle.num_thrusters = len(desat_thruster_actuators)
                handle.thruster_effector = desat_thruster_effector
                handle.thruster_on_time_recorder = self._record(desat_dumping.thrusterOnTimeOutMsg)
                self.scSim.AddModelToTask(fsw_task_name, handle.thruster_on_time_recorder)
                if sc_config.fuel_tank is not None:
                    fuel_tank_effector = fsw.build_fuel_tank(
                        self.scSim, dyn_task_name, sc_config.name, sc_object, desat_thruster_effector,
                        sc_config.fuel_tank, models=handle.fuel_tank_models, sc_index=sc_index,
                    )
                    handle.fuel_tank_effector = fuel_tank_effector
                    handle.fuel_tank_recorder = self._record(fuel_tank_effector.fuelTankOutMsg)
                    self.scSim.AddModelToTask(dyn_task_name, handle.fuel_tank_recorder)

            # Reaction-wheel momentum management via magnetic torque
            # rods (schema.scenario.MagneticMomentumManagementConfig)
            # -- the alternative desaturation hardware to
            # momentum_dumping's thrusters above; Scenario.validate()
            # guarantees these are mutually exclusive and that
            # "magnetic_torque_rod" actuators are present whenever
            # this is set.
            if sc_config.magnetic_momentum_management is not None:
                mtb_actuators = [a for a in sc_config.actuators if a.kind == "magnetic_torque_rod"]
                rod_indices = (_indices(sc_config.actuators, "magnetic_torque_rod") if fsw_links is not None
                               else None)
                mtb_effector, mtb_management = fsw.build_mtb_desaturation(
                    self.scSim, dyn_task_name, sc_config.name, sc_object, mtb_actuators,
                    rw_motor_torque_mod, rw_config_msg, rw_state_effector, self._mag_field_model,
                    sc_config.magnetic_momentum_management, sensor_configs=sc_config.sensors,
                    sensor_models=sensor_models, seed_links=self._seed_links, sc_index=sc_index,
                    indices=rod_indices, fsw_task_name=fsw_task_name,
                )
                handle.num_mtb = len(mtb_actuators)
                handle.mtb_dipole_recorder = self._record(mtb_management.mtbCmdOutMsg)
                self.scSim.AddModelToTask(fsw_task_name, handle.mtb_dipole_recorder)
            command_module = (mtb_management if sc_config.magnetic_momentum_management is not None
                              else rw_motor_torque_mod)
            if sc_config.detumble is not None:  # B-dot first, then this control (decisions BD-1 to BD-8)
                command_module = self._build_detumble(
                    ctx, craft, nav, command_module, rw_state_effector,
                    mtb_effector if sc_config.magnetic_momentum_management is not None else None,
                    mtb_management if sc_config.magnetic_momentum_management is not None else None)
            if sc_config.name in self.wheel_torque_bias_requested:  # decision MC-46
                from . import wheel_torque_bias

                command_msg = command_module.rwMotorTorqueOutMsg
                handle.wheel_torque_bias = wheel_torque_bias.attach(
                    self.scSim, dyn_task_name, sc_config.name, len(rw_actuators), command_msg,
                    rw_state_effector)
            if sc_config.name in self.record_guidance:
                sim: Any = self.scSim
                handle.wheel_command_recorder = command_module.rwMotorTorqueOutMsg.recorder()
                sim.AddModelToTask(fsw_task_name, handle.wheel_command_recorder)
            self._attach_wheel_plant(dyn_task_name, sc_config.name, handle, rw_actuators, guid_msg, command_module)
        else:
            thruster_actuators = [a for a in sc_config.actuators if a.kind == "thruster"]
            if thruster_actuators:
                mrp = self._build_controller(craft, fsw_task_name, guid_msg, veh_config_msg, fsw_step_s)
                thruster_indices = _indices(sc_config.actuators, "thruster") if fsw_links is not None else None
                thr_factory, thruster_effector, thr_config_msg = fsw.build_thrusters(
                    self.scSim, dyn_task_name, sc_config.name, sc_object, thruster_actuators,
                    sc_index=sc_index, indices=thruster_indices,
                )
                self._device_parameters.update(effective_config.factory_devices(
                    thr_factory.thrusterList, thruster_actuators, f"spacecraft[{sc_config.name}].actuators",
                    effective_config.THRUSTER_ATTRIBUTES))
                handle.num_thrusters = len(thruster_actuators)
                handle.thruster_effector = thruster_effector
                command = self._command_of(fsw_task_name, mrp, guid_msg, sc_config.name, handle)
                _, firing_logic = fsw.build_thruster_force_mapping(
                    self.scSim, fsw_task_name, sc_config.name, command, thr_config_msg, veh_config_msg,
                    thruster_effector, scenario=scenario,
                )
                handle.thruster_on_time_recorder = self._record(firing_logic.onTimeOutMsg)
                self.scSim.AddModelToTask(fsw_task_name, handle.thruster_on_time_recorder)
                if sc_config.fuel_tank is not None:
                    fuel_tank_effector = fsw.build_fuel_tank(
                        self.scSim, dyn_task_name, sc_config.name, sc_object, thruster_effector,
                        sc_config.fuel_tank, models=handle.fuel_tank_models, sc_index=sc_index,
                    )
                    handle.fuel_tank_effector = fuel_tank_effector
                    handle.fuel_tank_recorder = self._record(fuel_tank_effector.fuelTankOutMsg)
                    self.scSim.AddModelToTask(dyn_task_name, handle.fuel_tank_recorder)
            else:
                mrp = self._build_controller(craft, fsw_task_name, guid_msg, veh_config_msg, fsw_step_s)
                command = self._command_of(fsw_task_name, mrp, guid_msg, sc_config.name, handle)
                fsw.build_idealized_actuation(self.scSim, dyn_task_name, sc_config.name, sc_object, command)
        return mrp

    def _build_detumble(self, ctx: _BuildContext, craft: _SpacecraftBuild, nav, command_module, rw_state_effector,
                        mtb_effector, mtb_management):
        """The B-dot detumble of ``craft`` (``engine.detumble.attach``) between
        ``command_module``'s wheel command and the wheels. Returns the detumble
        controller, which now gives the wheels' command."""
        from . import detumble

        sc_config, handle = craft.sc_config, craft.handle
        config = sc_config.detumble
        if self._mag_field_model is None:
            raise SimulationServiceError(
                f"{sc_config.name}: detumble needs a central body with a magnetic field model "
                f"({', '.join(MAGNETIC_FIELDS)}), not {ctx.gravity.central_body!r}")
        gain = config.gain_n_m_s
        if gain is None:
            gain = detumble.start_gain(ctx.mu, np.asarray(craft.r_N, dtype=float).reshape(3),
                                       np.asarray(craft.v_N, dtype=float).reshape(3), craft.fsw_inertia)
        start_rate = math.degrees(float(np.linalg.norm(sc_config.omega_bn_b_init_rad_s)))  # [deg/s]
        for note in detumble.step_notes(sc_config.name, gain, craft.fsw_inertia,
                                        ctx.scenario.sim_settings.fsw_rate_s(), start_rate):
            self._model_warnings.append(Finding(note, "detumble.unstable_step", actual=f"{gain:.3g} N*m*s"))
        rods = [a for a in sc_config.actuators if a.kind == "magnetic_torque_rod"]
        controller, kept = detumble.attach(
            self.scSim, ctx.fsw_task_name, ctx.dyn_task_name, sc_config.name, craft.sc_object,
            self._mag_field_model, rods, config, gain, nav.attOutMsg, command_module, rw_state_effector,
            mtb_effector, mtb_management, ctx.scenario.sim_settings.record_interval_s, f"spacecraft[{craft.sc_index}]",
            [k for k, a in enumerate(sc_config.actuators) if a.kind == "magnetic_torque_rod"], f"{nav.ModelTag}.attOutMsg")
        handle.detumble = controller
        handle.detumble_kept = kept
        handle.detumble_gain = gain
        if mtb_effector is None:
            handle.num_mtb = len(rods)
            handle.mtb_dipole_recorder = self._record(controller.mtbCmdOutMsg)
            self.scSim.AddModelToTask(ctx.fsw_task_name, handle.mtb_dipole_recorder)
        return controller

    def _attach_wheel_plant(self, task_name: str, name: str, handle: _SpacecraftHandle, wheels: list, guid_msg,
                            command_module) -> None:
        """Put the requested wheel plant (``wheel_plants``) between the wheel torque command and the wheels:
        after the torque bias when there is one, so the plant sees the command the wheels would have read."""
        factory = self.wheel_plants_requested.get(name)
        if factory is None:
            return
        bias: Any = handle.wheel_torque_bias
        effector: Any = handle.rw_state_effector
        command_msg = bias.cmdOutMsg if bias is not None else command_module.rwMotorTorqueOutMsg
        plant: Any = factory(self.scSim, task_name, name, wheels, command_msg, effector, guid_msg)
        handle.wheel_plant = plant
        effector.rwMotorCmdInMsg.subscribeTo(plant.cmdOutMsg)

    def _command_of(self, task_name: str, mrp, guid_msg, name: str, handle: _SpacecraftHandle):
        """What the actuators read the torque command from: the controller
        ``mrp``, or, for a spacecraft that the control margins analysis
        names (``loop_margin``), an ``engine.loop_margin.LoopMargin`` with its
        gain and delay put after it (added to the task here, so between the
        controller and the actuators)."""
        if name in self.record_guidance:
            handle.guidance_recorder = guid_msg.recorder()
            sim: Any = self.scSim
            sim.AddModelToTask(task_name, handle.guidance_recorder)
        request = self.loop_margin_requested.get(name)
        if request is None:
            return mrp
        from . import loop_margin

        gain, delay_steps = request
        handle.loop_margin = loop_margin.attach(self.scSim, task_name, name, mrp, guid_msg, gain, delay_steps)
        return handle.loop_margin

    def _build_comms_pointing_chains(self, ctx: _BuildContext, craft: _SpacecraftBuild) -> None:
        """Build the two guidance chains and the power sink of comms pointing (no fsw_mode)."""
        dyn_task_name, fsw_task_name, mu = ctx.dyn_task_name, ctx.fsw_task_name, ctx.mu
        sc_index = craft.sc_index
        sc_config = craft.sc_config
        sc_object = craft.sc_object
        handle = craft.handle
        fsw_inertia = craft.fsw_inertia
        fsw_links = craft.fsw_links
        # schema.scenario.CommsPointingConfig -- mutually exclusive
        # with fsw_mode (Scenario.validate() enforces this), so this
        # is its own top-level branch, not nested under the
        # `fsw_mode is not None` block above. Builds BOTH guidance
        # chains (ordinary fsw.build_guidance() calls -- sunSafePoint
        # for Sun-pointing, locationPointing for ground-station
        # -pointing) plus the comms power sink here; the arbitrator
        # that actually switches between them, and the mrpFeedback/
        # idealized-actuation chain it feeds, are built in a
        # deferred second pass below (needs accessOutMsg, which
        # doesn't exist until every spacecraft does -- same
        # constraint phasing_keeping already works around).
        #
        # Scope note: only idealized-torque actuation is wired for
        # comms_pointing spacecraft (matching fsw_mode's own
        # "no actuators configured" path, fsw.build_idealized_actuation)
        # -- reaction-wheel/thruster actuation for this mode is a
        # reasonable follow-on, not built here; Scenario.validate()
        # doesn't need to reject actuators on a comms_pointing
        # spacecraft today because this project's templates simply
        # don't configure any (documented in the new template's own
        # description).
        comms_config = sc_config.comms_pointing

        nav = fsw.build_simple_nav(
            self.scSim, dyn_task_name, sc_config.name, sc_object, sun_state_out_msg=self._sun_state_out_msg,
            navigation_error=sc_config.navigation_error, sc_index=sc_index, links=fsw_links,
        )
        self._build_truth_nav(handle, sc_config, sc_object, nav, dyn_task_name, fsw_links)
        nav = self._build_blinded_nav(handle, sc_config, sc_object, nav, dyn_task_name, craft.sc_eclipse_out_msg)
        veh_config_msg = fsw.build_vehicle_config_msg(fsw_inertia)

        sun_axis_b = comms_config.sun_pointing_axis_b
        if sun_axis_b is None:
            sun_axis_b = sc_config.power.panel_normal_b if sc_config.power is not None else [0.0, 0.0, 1.0]

        try:
            sun_guid_msg = fsw.build_guidance(
                self.scSim, fsw_task_name, f"{sc_config.name}_sun", "sunSafePoint",
                {"sHatBdyCmd": sun_axis_b}, nav, mu, self._ground_locations,
                sc_index=sc_index,
                param_paths=_comms_sun_paths(sc_config, sc_index) if fsw_links is not None else None,
            )
            station_guid_msg = fsw.build_guidance(
                self.scSim, fsw_task_name, f"{sc_config.name}_comms", "locationPointing",
                {"target_ground_station": comms_config.target_ground_station,
                 "pHat_B": comms_config.antenna_boresight_b},
                nav, mu, self._ground_locations, sc_index=sc_index,
                param_paths={"target_ground_station": f"spacecraft[{sc_index}].comms_pointing.target_ground_station",
                             "pHat_B": f"spacecraft[{sc_index}].comms_pointing.antenna_boresight_b"}
                if fsw_links is not None else None,
            )
        except fsw.FswError as exc:
            raise SimulationServiceError(str(exc)) from exc

        comms_power_sink = None
        if comms_config.comms_power_w > 0.0:
            # Scenario.validate() already guarantees sc_config.power
            # is set whenever comms_power_w > 0 -- so handle.battery_module
            # (built earlier in THIS SAME loop iteration, in the
            # power-budget block above) already exists here.
            from Basilisk.simulation import simplePowerSink

            comms_power_sink = simplePowerSink.SimplePowerSink()
            comms_power_sink.ModelTag = f"{sc_config.name}CommsPowerSink"
            comms_power_sink.nodePowerOut = 0.0  # arbitrator drives this live once built below
            self.scSim.AddModelToTask(dyn_task_name, comms_power_sink, 50)
            handle.battery_module.addPowerNodeToModel(comms_power_sink.nodePowerOutMsg)
            if build_journal.enabled():
                _journal_comms_sink(comms_power_sink, handle.battery_module, sc_index)

        handle.comms_sun_guid_msg = sun_guid_msg
        handle.comms_station_guid_msg = station_guid_msg
        handle.comms_nav = nav
        handle.comms_veh_config_msg = veh_config_msg
        handle.comms_power_sink = comms_power_sink
        handle.nav_recorder = self._record(nav.attOutMsg)
        handle.attitude_msg = nav.attOutMsg
        self.scSim.AddModelToTask(dyn_task_name, handle.nav_recorder)

    def _build_phasing_keeping(self, ctx: _BuildContext) -> None:
        """Build constellation phasing keeping, once every spacecraft exists."""
        scenario, dyn_task_name, mu, eclipse_links = ctx.scenario, ctx.dyn_task_name, ctx.mu, ctx.eclipse_links
        # Phase 4: constellation phasing-keeping (schema.scenario.PhasingKeepingConfig)
        # -- needs every spacecraft's sc_object/StationKeepingController to
        # already exist (a follower's chief may be defined later in
        # scenario.spacecraft than the follower itself), so this is its
        # own pass after the main per-spacecraft loop above, mirroring
        # access analysis below. Scenario.validate() already
        # guarantees phasing_keeping implies station_keeping on the same
        # spacecraft and that chief_spacecraft names a real spacecraft.
        spacecraft_by_name = {sc_config.name: sc_config for sc_config in scenario.spacecraft}
        index_by_name = {sc_config.name: index for index, sc_config in enumerate(scenario.spacecraft)}
        for sc_index, sc_config in enumerate(scenario.spacecraft):
            if sc_config.phasing_keeping is None:
                continue
            follower_links = {"eclipse": eclipse_links.get(sc_config.name)}  # for the build journal
            chief_config = spacecraft_by_name[sc_config.phasing_keeping.chief_spacecraft]
            if chief_config.orbit.type != "classical_elements":
                raise SimulationServiceError(
                    f"{sc_config.name}: phasing_keeping.chief_spacecraft "
                    f"{chief_config.name!r}'s orbit must be type 'classical_elements' (phasing needs its "
                    f"semi-major axis) -- got {chief_config.orbit.type!r}"
                )
            follower_handle = self._handles[sc_config.name]
            chief_handle = self._handles[chief_config.name]
            if sc_config.phasing_keeping.control_law == "drift_orbit":
                follower_handle.phasing_keeping_controller = orbit_maintenance.build_phasing_keeping(
                    self.scSim, dyn_task_name, sc_config.name, mu,
                    chief_sc_object=chief_handle.sc_object, follower_sc_object=follower_handle.sc_object,
                    follower_station_keeping_controller=follower_handle.station_keeping_controller,
                    follower_eclipse_out_msg=follower_handle.eclipse_out_msg,
                    chief_semi_major_axis_km=chief_config.orbit.semi_major_axis_km,
                    config=sc_config.phasing_keeping,
                    chief_station_keeping_controller=chief_handle.station_keeping_controller,
                    scenario=scenario, sc_index=sc_index, chief_index=index_by_name[chief_config.name],
                    links=follower_links,
                )
            else:
                # Basilisk's own formationFlying laws (engine.formation_control);
                # Scenario.validate() limits "mean_oe" to Earth with J2.
                follower_handle.phasing_keeping_controller = formation_control.build_formation_control(
                    self.scSim, dyn_task_name, sc_config.name, mu,
                    chief_sc_object=chief_handle.sc_object, follower_sc_object=follower_handle.sc_object,
                    follower_station_keeping_controller=follower_handle.station_keeping_controller,
                    follower_eclipse_out_msg=follower_handle.eclipse_out_msg,
                    chief_semi_major_axis_km=chief_config.orbit.semi_major_axis_km,
                    config=sc_config.phasing_keeping, central_radius_m=self.central_radius_m,
                    j2=self.mean_elements_j2, sc_index=sc_index, chief_index=index_by_name[chief_config.name],
                    links=follower_links,
                )

    def _build_roe_formations(self, ctx: _BuildContext) -> None:
        """Build the ROE formations, once every spacecraft exists."""
        scenario, dyn_task_name, mu, eclipse_links = ctx.scenario, ctx.dyn_task_name, ctx.mu, ctx.eclipse_links
        # ROE formations (engine.roe_formation): like phasing keeping, a pass
        # once every spacecraft exists. Scenario.validate() guarantees the
        # follower's station keeping, a near-circular inclined chief with
        # classical elements, and Earth with J2 (so mean_elements_j2 is set).
        for sc_index, sc_config in enumerate(scenario.spacecraft):
            if sc_config.roe_formation is None:
                continue
            follower_handle = self._handles[sc_config.name]
            chief_handle = self._handles[sc_config.roe_formation.chief_spacecraft]
            follower_handle.roe_formation_controller = roe_formation.build_roe_formation(
                self.scSim, dyn_task_name, sc_config.name, mu,
                chief_sc_object=chief_handle.sc_object, follower_sc_object=follower_handle.sc_object,
                follower_station_keeping_controller=follower_handle.station_keeping_controller,
                follower_eclipse_out_msg=follower_handle.eclipse_out_msg,
                config=sc_config.roe_formation, central_radius_m=self.central_radius_m,
                j2=self.mean_elements_j2, scenario=scenario, sc_index=sc_index,
                links={"eclipse": eclipse_links.get(sc_config.name)},
            )

    def _build_optical_navigation(self, ctx: _BuildContext) -> None:
        """Build optical navigation."""
        scenario, gravity, dyn_process, body_names = ctx.scenario, ctx.gravity, ctx.dyn_process, ctx.body_names
        # Optical navigation (engine.optical_navigation): a camera model,
        # Basilisk's pixelLineConverter and relativeODuKF on a task of
        # their own at the measurement interval. Scenario.validate()
        # guarantees a central body those two know and the Sun in the run.
        for sc_index, sc_config in enumerate(scenario.spacecraft):
            if sc_config.optical_navigation is None:
                continue
            handle = self._handles[sc_config.name]
            handle.optical_navigation = optical_navigation.build_optical_navigation(
                self.scSim, dyn_process, sc_config.name, handle.sc_object, self._sun_state_out_msg,
                sc_config.optical_navigation, gravity.central_body,
                ideal_pointing=scenario.simulation_mode == "orbit_only", scenario=scenario, sc_index=sc_index,
                sun_link=_spice_link(body_names, "sun") if self._sun_state_out_msg is not None else None)

    def _build_landmark_navigation(self, ctx: _BuildContext) -> None:
        """Build landmark navigation."""
        scenario = ctx.scenario
        dyn_process = ctx.dyn_process
        small_body = ctx.small_body
        central_body_state_out_msg = ctx.central_body_state_out_msg
        # Landmark navigation (engine.landmark_navigation): Basilisk's
        # pinholeCamera and the tool's filter on a task of their own.
        # Scenario.validate() guarantees a small body with its shape's
        # gravity and the Sun in the run.
        for sc_config in scenario.spacecraft:
            if sc_config.landmark_navigation is None:
                continue
            handle = self._handles[sc_config.name]
            handle.landmark_navigation = landmark_navigation.build_landmark_navigation(
                self.scSim, dyn_process, sc_config.name, handle.sc_object, self._sun_state_out_msg,
                central_body_state_out_msg, sc_config.landmark_navigation, small_body, self.small_body_shape,
                ideal_pointing=scenario.simulation_mode == "orbit_only", scenario=scenario)

    def _build_access(self, ctx: _BuildContext) -> None:
        """Build access analysis: every ground station sees every spacecraft."""
        scenario, dyn_task_name, sc_objects_in_order = ctx.scenario, ctx.dyn_task_name, ctx.sc_objects_in_order
        # Phase 3: access analysis -- every ground station sees every
        # spacecraft, now that all spacecraft exist (see fsw.add_access_analysis).
        # accessOutMsgs[i] corresponds to sc_objects_in_order[i]: fsw.add_access_analysis
        # calls addSpacecraftToModel in exactly that order (verified indexing
        # convention, see that function's docstring).
        for observer in getattr(self, "_observer_locations", {}).values():  # model analyses' sites track them too
            fsw.add_access_analysis(observer, sc_objects_in_order)
        for gs_name, ground_location in self._ground_locations.items():
            fsw.add_access_analysis(ground_location, sc_objects_in_order)
            gs_index = next(k for k, gs in enumerate(scenario.ground_stations) if gs.name == gs_name)
            access = geodetic_access.build(self.scSim, dyn_task_name, ground_location, len(sc_objects_in_order),
                                           scenario.ground_stations[gs_index].min_elevation_deg,
                                           self._ground_station_latitudes[gs_name], f"geodeticAccess_{gs_name}")
            self._geodetic_access[gs_name] = access
            if build_journal.enabled():
                for index, sc_object in enumerate(sc_objects_in_order):
                    build_journal.record(ground_location, f"scStateInMsgs[{index}]", f"{sc_object.ModelTag}.scStateOutMsg",
                                         build_journal.ENGINE_DEFAULT, "engine.service: every spacecraft, for access")
                    build_journal.record(access, f"accessInMsgs[{index}]",
                                         f"{ground_location.ModelTag}.accessOutMsgs[{index}]",
                                         build_journal.ENGINE_DEFAULT, "engine.geodetic_access: the station's access")
                build_journal.record(access, "minimumElevation", access.minimumElevation, build_journal.FIELD,
                                     f"ground_stations[{gs_index}].min_elevation_deg (deg to rad)", unit="rad")
                at = f"ground_stations[{gs_index}]"
                build_journal.record(access, "latitudes", list(access.latitudes), build_journal.FIELD,
                                     f"{at}.latitude_deg, {at}.longitude_deg, {at}.altitude_m, gravity.central_body "
                                     "(the site's geocentric and geodetic latitudes, engine.geodesy)", unit="rad")
            for index, sc_object in enumerate(sc_objects_in_order):
                access_out_msg = access.accessOutMsgs[index]
                recorder = self._record(access_out_msg)
                self.scSim.AddModelToTask(dyn_task_name, recorder)
                self._access_recorders[(gs_name, sc_object.ModelTag)] = recorder
                self._access_out_msgs[(gs_name, sc_object.ModelTag)] = access_out_msg

    def _build_comms_arbitration(self, ctx: _BuildContext) -> None:
        """Build comms pointing's arbitrator, once every access message exists."""
        scenario = ctx.scenario
        dyn_task_name = ctx.dyn_task_name
        body_names = ctx.body_names
        sc_objects_in_order = ctx.sc_objects_in_order
        # Phase: comms_pointing (schema.scenario.CommsPointingConfig) --
        # the arbitrator needs this spacecraft/target-ground-station pair's
        # REAL accessOutMsg, which (see the access-analysis pass just
        # above) doesn't exist until every ground station has seen every
        # spacecraft -- so, like phasing_keeping above, this is its own
        # pass after the main per-spacecraft loop, not inside it. Finishes
        # what that loop started: the two guidance chains + power sink
        # already exist on the handle (handle.comms_*); this builds the
        # arbitrator that switches between them, plus the mrpFeedback/
        # idealized-actuation chain the arbitrator's own output feeds.
        for sc_index, sc_config in enumerate(scenario.spacecraft):
            if sc_config.comms_pointing is None:
                continue
            handle = self._handles[sc_config.name]
            comms_config = sc_config.comms_pointing
            access_out_msg = self._access_out_msgs[(comms_config.target_ground_station, sc_config.name)]
            fsw_links = None
            if build_journal.enabled():
                fsw_links = _fsw_links(sc_config, sc_index, body_names, None)
                fsw_links["access"] = _access_links(self._ground_locations, sc_objects_in_order,
                                                    handle.sc_object)[comms_config.target_ground_station]
                fsw_links["guid"] = f"{sc_config.name}_commsPointing.attGuidOutMsg"

            arbitrator = fsw.build_comms_pointing(
                self.scSim, ctx.fsw_task_name, sc_config.name, comms_config,
                sun_guid_msg=handle.comms_sun_guid_msg, comms_guid_msg=handle.comms_station_guid_msg,
                access_out_msg=access_out_msg, comms_power_sink=handle.comms_power_sink,
                sc_index=sc_index, links=fsw_links,
            )
            handle.comms_pointing_arbitrator = arbitrator
            self._drive_bus_load(dyn_task_name, sc_config.name, handle, arbitrator)

            mrp = fsw.build_mrp_feedback(
                self.scSim, ctx.fsw_task_name, sc_config.name, arbitrator.attGuidOutMsg, handle.comms_veh_config_msg,
                sc_config.control_params, inertia_kg_m2=solar_arrays.fsw_inertia_kg_m2(sc_config),
                sc_index=sc_index, links=fsw_links,
            )
            command = self._command_of(ctx.fsw_task_name, mrp, arbitrator.attGuidOutMsg, sc_config.name, handle)
            fsw.build_idealized_actuation(self.scSim, dyn_task_name, sc_config.name, handle.sc_object, command)
            handle.control_torque_recorder = self._record(mrp.cmdTorqueOutMsg)
            self.scSim.AddModelToTask(ctx.fsw_task_name, handle.control_torque_recorder)

    def _build_data_handling(self, ctx: _BuildContext) -> None:
        """Build data handling and the live link gate."""
        scenario, dyn_task_name, sc_objects_in_order = ctx.scenario, ctx.dyn_task_name, ctx.sc_objects_in_order
        # Phase: data handling and the live link gate (engine.data_handling)
        # -- like comms_pointing above, they need every access message.
        gs_configs_by_name = {gs.name: gs for gs in scenario.ground_stations}
        for sc_index, sc_config in enumerate(scenario.spacecraft):
            handle = self._handles[sc_config.name]
            gate = None
            if link_budget.needs_link_gate(sc_config) and gs_configs_by_name:
                gate = data_handling.build_link_gate(
                    self.scSim, dyn_task_name, sc_config.name, sc_config, handle.sc_object,
                    list(gs_configs_by_name.values()),
                    {gs: self._access_out_msgs[(gs, sc_config.name)] for gs in gs_configs_by_name},
                    {gs: loc.currentGroundStateOutMsg for gs, loc in self._ground_locations.items()},
                    scenario.sim_settings.record_interval_s, scenario, self._ground_station_latitudes,
                    sc_index=sc_index,
                    access_links=(_access_links(self._ground_locations, sc_objects_in_order, handle.sc_object)
                                  if build_journal.enabled() else None),
                )
                handle.link_gate = gate
            if sc_config.data_handling is not None:
                handle.data_handling = data_handling.build_data_handling(
                    self.scSim, dyn_task_name, sc_config.name, sc_config.data_handling, gate,
                    sc_config.rf_link.data_rate_bps if sc_config.rf_link is not None else 0.0,
                    handle.battery_module, self._record, scenario.sim_settings.record_interval_s, scenario,
                    device_status=handle.plan_executor.device_msgs if handle.plan_executor is not None else None,
                    sc_index=sc_index,
                )
                if handle.plan_executor is not None:
                    from ..operations import execution

                    execution.attach(handle.plan_executor, handle.data_handling)

    def _flies_plan(self, sc_config) -> bool:
        """Whether this run flies a plan for ``sc_config``."""
        section = getattr(self.scenario, "operations", None)
        return (self.plan is not None and section is not None and section.planned(sc_config.name) is not None
                and sc_config.fsw_mode is not None)

    def _build_truth_nav(self, handle, sc_config, sc_object, nav, dyn_task_name: str,
                         links: dict | None = None) -> None:
        """With navigation errors on, a second, error-free simpleNav right
        after the first, feeding nothing: the attitude, rate and Sun-heading
        series stay the true ones, and the navigation-error series compare
        the two. ``links`` (the journal's names of the inputs) is for the
        build journal only."""
        if sc_config.navigation_error is None or not sc_config.navigation_error.any_error:
            return
        truth = fsw.build_simple_nav(self.scSim, dyn_task_name, sc_config.name, sc_object,
                                     sun_state_out_msg=self._sun_state_out_msg, model_tag="simpleNavTruth",
                                     links=links)
        handle.truth_nav = truth
        for attribute, msg in (("truth_nav_recorder", truth.attOutMsg), ("truth_trans_recorder", truth.transOutMsg),
                               ("nav_trans_recorder", nav.transOutMsg)):
            recorder = self._record(msg)
            setattr(handle, attribute, recorder)
            self.scSim.AddModelToTask(dyn_task_name, recorder)

    def _build_blinded_nav(self, handle, sc_config, sc_object, nav, dyn_task_name: str, eclipse_msg):
        """With ``navigation_error.blinded_drift_deg_h`` set: the module that
        adds the drift while every star tracker is blinded
        (:mod:`engine.blinded_navigation`), right after ``simpleNav``; the
        flight software reads it in place of ``nav``. Otherwise ``nav``."""
        error = sc_config.navigation_error
        if error is None or error.blinded_drift_deg_h <= 0.0:
            return nav
        module = blinded_navigation.BlindedNavigation(
            f"{sc_config.name}_blindedNav", nav, blinded_navigation.trackers_of(sc_config), error.blinded_drift_deg_h,
            float(self.central_radius_m), float(self.scenario.sim_settings.record_interval_s or 0.0))
        module.navAttInMsg.subscribeTo(nav.attOutMsg)
        module.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
        if self._sun_state_out_msg is not None:
            module.sunInMsg.subscribeTo(self._sun_state_out_msg)
        if "moon" in self._planet_state_out_msgs and self.scenario.gravity.central_body != "moon":
            module.moonInMsg.subscribeTo(self._planet_state_out_msgs["moon"])
        if eclipse_msg is not None:
            module.sunEclipseInMsg.subscribeTo(eclipse_msg)
        if build_journal.enabled():
            record = build_journal.record
            record(module, "navAttInMsg", f"{nav.ModelTag}.attOutMsg", build_journal.ENGINE_DEFAULT,
                   "engine.blinded_navigation: simpleNav's attitude")
            record(module, "driftRadS", module.driftRadS, build_journal.FIELD,
                   f"spacecraft[{[sc.name for sc in self.scenario.spacecraft].index(sc_config.name)}]"
                   ".navigation_error.blinded_drift_deg_h "
                   "(deg/h to rad/s)", "rad/s")
            record(module, "trackers", [tracker.name for tracker in module.trackers], build_journal.ENGINE_DEFAULT,
                   "engine.blinded_navigation: the star trackers with a boresight and exclusion angles")
        if self.scSim is None:  # built in build(), before this step
            raise RuntimeError("blinded navigation: the simulation is not built yet")
        self.scSim.AddModelToTask(dyn_task_name, module)
        handle.blinded_nav = module
        return module

    @build_journal.journaled
    def initialize(self) -> None:
        """``InitializeSimulation()`` and the start-up steps that go with it.
        ``build(initialize=False)`` leaves this to the caller, so a module
        can be added to the task in between (``fsw_export.capture`` adds
        its recorder this way)."""
        sim_settings = self.scenario.sim_settings
        self._rng_seeds = assign_rng_seeds(self.scSim, sim_settings.seed)
        link_seeds(self._seed_links, self._rng_seeds)  # after a Monte Carlo run's dispersed seeds too
        if build_journal.enabled():
            seeds.journal(self.scSim, self._rng_seeds, sim_settings.seed, self._seed_links)
        from . import live_view

        if self.live_feed is not None:  # after the seeds: the probe has none, and is not in the provenance
            self._live_probe = live_view.attach(self, self.live_feed)
        if self.ground_link is not None:  # after the seeds, as the probe: it has none and changes no result
            self.ground_link.attach(self)
        if self.cfs is not None:  # after the seeds and the ground link: it has none and changes no result
            self.cfs.attach(self)
        else:
            schema_cfs.require_cfs(self.scenario)
        if self.debug is not None:  # after the seeds and the live probe: last in the task, not in the provenance
            self.debug.attach(self)
        try:
            self.scSim.InitializeSimulation()
        except RuntimeError:
            from . import overrides as override_engine

            failure = override_engine.take_failure()  # a plugin's module override that raised (decision OV-14)
            if failure is not None:
                raise SimulationServiceError(failure) from None
            raise
        if self._live_probe is not None:
            live_view.start(self._live_probe)
        for sc_object, thermal_models in self._sensor_thermal_models:
            if not thermal_models:
                continue
            # SPICE and the spacecraft write their positions on Reset: the
            # flux at the spacecraft's own distance from the Sun, not
            # Earth's (a Mars orbit gets about 43 % of it)
            sun_distance_m = float(np.linalg.norm(np.array(self._sun_state_out_msg.read().PositionVector)
                                                  - np.array(sc_object.scStateOutMsg.read().r_BN_N)))  # [m]
            fsw.set_sensor_thermal_flux(thermal_models, environment_models.solar_flux_at_distance_w_m2(sun_distance_m))
        stop_time_s = sim_settings.duration_days * 86400.0
        self.check_stop_time(macros.sec2nano(stop_time_s))
        self.scSim.ConfigureStopTime(macros.sec2nano(stop_time_s))
        self._log_build_summary()

    def _log_build_summary(self) -> None:
        """Log the build summary (``engine.pipeline_export.summary_line``)
        at :attr:`build_summary_level`, once the simulation is complete: a
        caller of ``build(initialize=False)`` adds its modules before
        :meth:`initialize`. The snapshot is the one that the results read
        later (:meth:`pipeline_snapshot`), so the graph is read once a run.
        Nothing when the simulation gives no graph (a test double)."""
        try:
            record = pipeline_export.build(self.pipeline_snapshot(), self.scenario)
        except Exception as error:  # noqa: BLE001 - a summary is a record, it never stops a run
            _logger.debug("no build summary: %s", error)
            return
        if record:
            _logger.log(self.build_summary_level, "%s", pipeline_export.summary_line(record))

    def check_stop_time(self, stop_ns: int, space_weather: bool = True) -> None:
        """Refuse to run past the end of the Earth orientation files'
        coverage while the Earth-fixed frame is ITRF93: past every loaded
        Earth PCK, SPICE stops the whole process (audit of 2026-10-27, R1).
        A run's own span is checked when it is built; this catches a
        Mission Sequence that propagates beyond it. The same for the space
        weather loaded for drag (unless ``space_weather`` is False: an event
        search checks where it stopped instead, :meth:`check_space_weather`)."""
        if self._earth_orientation_span is not None:
            start_utc, until_utc = self._earth_orientation_span
            if stop_ns * macros.NANO2SEC > (until_utc - start_utc).total_seconds():
                raise SimulationServiceError(
                    f"the run would go past {until_utc:%Y-%m-%d %H:%M} UTC, where the installed Earth orientation "
                    f"files ({earth_orientation.EARTH_FIXED_FRAME}) end -- shorten it, or install newer files in "
                    "Settings > Reference data")
        if self._ephemeris_span is not None:
            start_utc, until_utc, name = self._ephemeris_span
            if stop_ns * macros.NANO2SEC > (until_utc - start_utc).total_seconds():
                raise SimulationServiceError(
                    f"the run would go past {until_utc:%Y-%m-%d %H:%M} UTC, where the {name} ends -- shorten the "
                    "Mission Sequence, or move the epoch")
        if space_weather:
            self.check_space_weather(stop_ns, ahead=True)

    def check_space_weather(self, stop_ns: int, ahead: bool = False) -> None:
        """Refuse a run that reaches past the space weather loaded for it
        (the Duration and 10 days either side): Basilisk's spaceWeatherData
        then holds the last day's values, data no one measured or forecast.
        A Mission Sequence can run longer than the Duration. ``ahead``: the
        run is about to go there (else it went there, and its results are
        not kept)."""
        if self._space_weather_span is None:
            return
        start_utc, until_utc = self._space_weather_span
        if stop_ns * macros.NANO2SEC > (until_utc - start_utc).total_seconds():
            raise SimulationServiceError(
                f"the run {'would go' if ahead else 'went'} past {until_utc:%Y-%m-%d %H:%M} UTC, the end of the space "
                "weather loaded for its drag (the Duration and 10 days after it) -- set the Duration to cover the "
                "whole Mission Sequence")

    def _record(self, msg):
        """A recorder for ``msg`` sampling every
        ``sim_settings.record_interval_s`` (0: every dynamics step)."""
        interval_s = self.scenario.sim_settings.record_interval_s  # [s]
        return msg.recorder(macros.sec2nano(interval_s)) if interval_s > 0.0 else msg.recorder()

    def _record_on(self, task_name: str, msg):
        """:meth:`_record`'s recorder for ``msg``, on the task ``task_name``."""
        recorder = self._record(msg)
        self.scSim.AddModelToTask(task_name, recorder)
        return recorder

    def _run_segmented(self, on_progress=None, should_cancel=None) -> ResultSet:
        try:
            return long_run.run_segmented(self.scenario, on_progress, should_cancel, self.model_base_dir,
                                          live_feed=self.live_feed, debug=self.debug, ground_link=self.ground_link,
                                          service_class=type(self))
        except long_run.LongRunError as exc:
            raise SimulationServiceError(str(exc)) from None

    def run(self) -> ResultSet:
        """Build (if not already built) and execute the simulation, then
        extract every spacecraft's logged time histories into a
        :class:`~spacemissionstudio.engine.results.ResultSet`: always
        position/velocity plus osculating Keplerian elements (semi-major
        axis, eccentricity, inclination, RAAN, argument of periapsis, true
        anomaly -- see :func:`_osculating_elements`), plus (only for a
        spacecraft that actually has them configured) attitude/
        body-rate/sun-heading, commanded control torque, reaction wheel
        speeds or per-thruster on-times (whichever actuator kind the
        spacecraft uses), and one series per attached sensor.

        See :meth:`run_live` for a variant that streams intermediate
        results back while the simulation is still running (e.g. to drive
        a live-updating plot), rather than only once at the end.

        A run longer than ``SimSettings._MAX_SINGLE_RUN_DAYS`` is split
        into a chain of shorter simulations (see :mod:`.long_run`).
        """
        if self.scSim is None and long_run.needs_segments(self.scenario):
            return self._run_segmented()
        if self.scSim is None:
            self.build()
        try:
            self._execute_until(macros.sec2nano(self.scenario.sim_settings.duration_days * 86400.0))
        except RuntimeError as exc:
            self.log_last_known_state()
            raise_clear_execution_error(exc)
        return self._extract_results()

    def run_live(self, on_progress: Callable[[ResultSet, float], None],
                 live_step_s: float | None = None,
                 should_cancel: Callable[[], bool] | None = None) -> ResultSet:
        """Same as :meth:`run`, except the simulation is executed in small
        time chunks and ``on_progress(partial_result, fraction_complete)``
        is called after each one, so a caller (SpaceMissionStudio's GUI) can
        redraw a plot while the run is still in flight instead of only
        once it finishes.

        This relies on a documented, supported Basilisk pattern: repeated
        ``ConfigureStopTime()``/``ExecuteSimulation()`` pairs. ``ExecuteSimulation()``
        always resumes from wherever ``TotalSim.NextTaskTime`` currently
        is (see ``SimulationBaseClass.ExecuteSimulation()``'s
        ``CheckStopCondition()`` loop) rather than restarting from t=0, so
        calling it again with a larger stop time just continues the same
        run. Recorders keep accumulating samples across chunks exactly as
        they would across one uninterrupted call, so each chunk's
        :meth:`_extract_results` is simply "whatever has been logged so
        far" -- not a separate bookkeeping path from :meth:`run`. Which
        series exist is decided once by ``self.scenario``/:meth:`build`,
        never by how much data has been recorded yet, so the set of series
        names is identical across every ``on_progress`` call (including
        the first) and matches :meth:`run`'s -- only the amount of data in
        each grows.

        Args:
            on_progress: called after each chunk with
                ``(partial_result, fraction_complete)``, ``fraction_complete``
                in ``[0, 1]`` (exactly ``1.0`` on the final call). Any
                exception it raises propagates out of ``run_live`` and
                aborts the run, same as an exception anywhere else in the
                simulation would.
            live_step_s: how much sim time to advance per chunk/callback
                [s]. Defaults to
                ``duration_days * 86400 / _LIVE_DEFAULT_FRAMES`` (about
                ``_LIVE_DEFAULT_FRAMES`` callbacks over the whole run),
                clamped to never be smaller than one dynamics tick
                (``sim_settings.dynamics_task_rate_s``) -- ``ExecuteSimulation()``
                has real per-call overhead, so a sub-tick step would only
                add Python-loop cost with no extra simulated time to show
                for it.
            should_cancel: checked after every chunk (after ``on_progress``
                runs); if it returns ``True``, raises
                :class:`SimulationCancelled` (carrying that chunk's
                ``ResultSet``) instead of continuing to the next one --
                the "abort a running simulation" GUI feature. There is no
                way to interrupt ``ExecuteSimulation()`` itself mid-chunk
                (Basilisk's own C++ loop, no Python-level hook into it),
                so cancellation always takes effect at the next chunk
                boundary, not instantly -- this is the same reason
                ``live_step_s`` matters for responsiveness here as it
                already does for plot-update smoothness. ``None`` (the
                default) means never cancel, matching every existing
                caller's behavior unchanged.

        Longer than ``SimSettings._MAX_SINGLE_RUN_DAYS``: as :meth:`run`.
        """
        if self.scSim is None and long_run.needs_segments(self.scenario):
            return self._run_segmented(on_progress, should_cancel)
        if self.scSim is None:
            self.build()

        stop_time_s = self.scenario.sim_settings.duration_days * 86400.0  # [s]
        stop_time_ns = macros.sec2nano(stop_time_s)
        if stop_time_ns <= 0:
            # sim_settings.validate() only requires duration_days > 0, not
            # that it's large enough to round to at least 1 ns once
            # converted -- reachable from a scenario built/edited outside
            # the GUI's spinbox floor (e.g. a hand-written or scripted
            # scenario JSON). Without this guard, fraction_complete's
            # division below would raise a bare ZeroDivisionError instead
            # of a clear, actionable error.
            raise SimulationServiceError(
                f"sim_settings.duration_days={self.scenario.sim_settings.duration_days!r} is too small to "
                f"simulate (rounds to 0 ns) -- use a larger duration"
            )
        if live_step_s is None:
            live_step_s = max(
                self.scenario.sim_settings.dynamics_task_rate_s,
                stop_time_s / _LIVE_DEFAULT_FRAMES,
            )  # [s]
        step_ns = max(1, macros.sec2nano(live_step_s))

        next_stop_ns = min(step_ns, stop_time_ns)
        while True:
            try:
                finished = self._execute_until(next_stop_ns)
            except RuntimeError as exc:
                # Log how far the run actually got before this -- see
                # raise_clear_execution_error's own docstring for why this
                # can otherwise look like an immediate, unexplained crash:
                # the failure is a genuine infinite loop inside Basilisk's
                # own C++ integrator once triggered, so it always dies
                # quickly in wall-clock time regardless of how much SIM
                # time (visible here) had already completed cleanly.
                _logger.error(
                    "run_live: ExecuteSimulation failed at t=%.1f s of %.1f s (%.1f%% complete)",
                    next_stop_ns * macros.NANO2SEC, stop_time_s, 100.0 * next_stop_ns / stop_time_ns,
                )
                self.log_last_known_state()
                raise_clear_execution_error(exc)
            fraction_complete = 1.0 if not finished else min(1.0, next_stop_ns / stop_time_ns)
            # DEBUG, not INFO (UI audit UI-31): the status bar shows the progress, the
            # log file keeps these lines, and the window's Log keeps the records that matter.
            _logger.debug(
                "run_live: %.1f%% complete (t=%.1f s of %.1f s)",
                100.0 * fraction_complete, next_stop_ns * macros.NANO2SEC, stop_time_s,
            )
            partial_result = self._extract_results()
            on_progress(partial_result, fraction_complete)
            if should_cancel is not None and should_cancel():
                raise SimulationCancelled(partial_result)
            if next_stop_ns >= stop_time_ns or not finished:
                break
            next_stop_ns = min(next_stop_ns + step_ns, stop_time_ns)

        return self._extract_results()

    def _execute_until(self, stop_ns: int) -> bool:
        """Runs to ``stop_ns``. With drag, in chunks: every
        ``dynamics.reentry_check_s`` (6 h), or every
        ``dynamics.reentry_near_check_s`` (5 minutes) once a perigee is below
        ``dynamics.reentry_near_perigee_km`` (200 km), and stops early
        (setting :attr:`reentry`, returning False) once a spacecraft is
        below ``dynamics.reentry_altitude_km`` (100 km) -- integrating it on through the Earth goes
        non-physical and would lose the whole run. The check's step is how
        precisely the re-entry time is known."""
        watched = [(name, handle) for name, handle in self._handles.items()
                   if self._sc_has_drag(name)] if self.reentry is None else []
        if not watched:
            if self.reentry is not None:
                return False
            self.check_stop_time(stop_ns)
            self.scSim.ConfigureStopTime(stop_ns)
            self.scSim.ExecuteSimulation()
            return True
        now_ns = self.scSim.TotalSim.CurrentNanos
        check_s, near_check_s = rule("reentry_check_s", self.scenario), rule("reentry_near_check_s", self.scenario)
        reentry_m = rule("reentry_altitude_km", self.scenario) * 1000.0  # [m]
        near_perigee_m = rule("reentry_near_perigee_km", self.scenario) * 1000.0  # [m]
        while now_ns < stop_ns:
            step_s = check_s  # [s]
            for name, handle in watched:
                state = handle.sc_object.scStateOutMsg.read()
                r_m, v_m_s = np.array(state.r_BN_N), np.array(state.v_BN_N)
                radius_m = float(np.linalg.norm(r_m))
                if radius_m - self.central_radius_m < reentry_m:
                    self.reentry = (name, now_ns * macros.NANO2SEC)
                    _logger.warning("%s re-entered at t=%.0f s; stopping the run there", name, self.reentry[1])
                    return False
                energy = 0.5 * float(v_m_s @ v_m_s) - self.mu / radius_m  # [m^2/s^2]
                if energy < 0.0:
                    a_m = -self.mu / (2.0 * energy)
                    h2 = float(np.sum(np.cross(r_m, v_m_s) ** 2))
                    e = math.sqrt(max(0.0, 1.0 - h2 / (self.mu * a_m)))
                    if a_m * (1.0 - e) - self.central_radius_m < near_perigee_m:
                        step_s = near_check_s
            next_ns = min(stop_ns, now_ns + macros.sec2nano(step_s))
            self.check_stop_time(next_ns)
            self.scSim.ConfigureStopTime(next_ns)
            self.scSim.ExecuteSimulation()
            now_ns = next_ns
        return True

    def _add_small_body_results(self, result: ResultSet, name: str, handle, t_s: np.ndarray) -> None:
        """Position in the small body's frame, and a warning when the
        spacecraft is inside its shape (an impact: later results are not
        physical, the run integrates on through the body)."""
        r_n = np.asarray(handle.recorder.r_BN_N).reshape(-1, 3)
        dcm_pn = np.asarray(self._central_body_recorder.J20002Pfix).reshape(-1, 3, 3)
        r_p = np.einsum("kij,kj->ki", dcm_pn, r_n)
        result.add(TimeSeries(f"{name}.position_P", t_s, ("x", "y", "z"), r_p, units="m"))
        result.add(TimeSeries(f"{name}.small_body.distance", t_s, ("r",), np.linalg.norm(r_p, axis=1), units="m"))
        if self.small_body_shape is None:
            return
        inside = np.nonzero(self.small_body_shape.contains(r_p))[0]
        if len(inside):
            result.warnings.append(Finding(f"{name} hit {self.small_body.title}: inside its shape from "
                                           f"t = {t_s[inside[0]] / 86400.0:.3f} days -- later results are not "
                                           "physical", "run.small_body_impact",
                                           actual=f"inside from {t_s[inside[0]] / 86400.0:.3f} days"))

    def _sc_has_drag(self, name: str) -> bool:
        sc_config = next((sc for sc in self.scenario.spacecraft if sc.name == name), None)
        return sc_config is not None and sc_config.enable_drag

    def _element_frame_dcm(self, name: str) -> np.ndarray | None:
        """``dcm_NE`` when spacecraft ``name``'s elements are on the central
        body's equator (``orbit.element_frame`` "body_equator", audit 2026-12
        SIM-07), else None: its element series are then in E, as its inputs."""
        sc_config = next((sc for sc in self.scenario.spacecraft if sc.name == name), None)
        if sc_config is None:
            return None
        from . import body_frames

        return body_frames.element_dcm(sc_config.orbit, self.scenario.gravity.central_body, self.scenario.epoch_utc)

    def _orbit_elements(self, name: str, r_bn_n: np.ndarray, v_bn_n: np.ndarray):
        """Osculating (and, when enabled, mean) elements for every recorded
        sample, computed only for samples not already computed by an
        earlier call. Real performance bug, found in a real user's 30-day
        run log: :meth:`run_live` extracts results 60 times per run, and
        recomputing every sample's elements each time (a Python loop of
        ``rv2elem``/``clMeanOscMap`` calls, ~13 s per spacecraft for 30
        days) made the run's cost grow with the square of its duration --
        the last progress steps took ~22 s each against ~3 s at the start.
        Both mappings are pointwise, so extending is exact.
        """
        dcm = self._element_frame_dcm(name)
        if dcm is not None:  # elements on the central body's equator (SIM-07): rows r_E = r_N dcm_NE
            r_bn_n, v_bn_n = r_bn_n @ dcm, v_bn_n @ dcm
        count, oe, mean_oe = self._element_cache.get(name, (0, None, None))
        n = r_bn_n.shape[0]
        if n < count:  # fewer samples than before (a recorder was reset): start over
            count, oe, mean_oe = 0, None, None
        if n > count:
            new_oe = _osculating_elements(self.mu, r_bn_n[count:], v_bn_n[count:], first_sample_index=count)
            new_mean = (_mean_elements(new_oe, self.mean_elements_req, self.mean_elements_j2)
                        if self.mean_elements_req is not None else None)
            oe = new_oe if oe is None else {key: np.concatenate([oe[key], new_oe[key]]) for key in oe}
            if new_mean is not None:
                mean_oe = new_mean if mean_oe is None else {
                    key: np.concatenate([mean_oe[key], new_mean[key]]) for key in mean_oe}
            self._element_cache[name] = (n, oe, mean_oe)
        if oe is None:  # no samples yet
            oe = _osculating_elements(self.mu, r_bn_n, v_bn_n)
            mean_oe = (_mean_elements(oe, self.mean_elements_req, self.mean_elements_j2)
                       if self.mean_elements_req is not None else None)
        return oe, mean_oe

    def _run_provenance(self) -> RunProvenance:
        """The record of how this run was made (:class:`RunProvenance`), as
        of its build."""
        return RunProvenance(
            spacemissionstudio_version=_SPACEMISSIONSTUDIO_VERSION,
            basilisk_version=Basilisk.__version__,
            run_started_utc=self._run_started_utc,
            integrator=self.scenario.run_integrator(),
            dynamics_task_rate_s=self.scenario.sim_settings.dynamics_task_rate_s,
            integrator_relative_tolerance=integrator_tolerances(self.scenario.run_integrator(), self.scenario)[0],
            integrator_absolute_tolerance=integrator_tolerances(self.scenario.run_integrator(), self.scenario)[1],
            record_interval_s=self.scenario.sim_settings.record_interval_s,
            effective_record_interval_s=self.scenario.sim_settings.effective_record_interval_s(),
            rng_seed=self.scenario.sim_settings.seed,
            rng_seeds=dict(self._rng_seeds),
            rng_seed_note=RNG_SEED_NOTE,
            qualified_basilisk_version=dependencies.QUALIFIED_BASILISK_VERSION,
            basilisk_qualified=Basilisk.__version__ == dependencies.QUALIFIED_BASILISK_VERSION,
            dependency_versions=self._dependency_versions,
            scenario_sha256=self._scenario_sha256,
            data_files=dict(self._data_files),
            time_system=time_system.time_scales(self.scenario.epoch_utc),
            frames=frames.for_run(self.scenario, self.earth_frame)[0],
            transformations=frames.for_run(self.scenario, self.earth_frame)[1],
            central_body=self.scenario.gravity.central_body,
            central_body_mu_m3_s2=float(self.mu) if self.mu is not None else 0.0,
            effective_defaults=effective_config.defaults_used(self._recorded_params),
            effective_config_note=effective_config.NOTE,
            device_parameters=dict(self._device_parameters),
            configuration=registry.record(self.scenario),
            value_marks=value_mark_records(self.scenario),
            presets=preset_records(self.scenario),
            imports=import_records(self.scenario),
            models=dict(self._run_models),
            plugins=plugins.records(self.scenario),
            # Values set by hand in a debug run (TR-R5-19); a run that is not a debug run has none.
            debug_edits=[dict(edit) for edit in getattr(self.debug, "edits", ())] if self.debug is not None else [],
            overrides=overrides_provenance(getattr(self, "override_records", [])),
        )

    def nominal_provenance(self) -> RunProvenance:
        """The record a run of this scenario would carry, from a build that
        is not run: the integrator, the seeds, the reference data files.
        A Monte Carlo archive keeps what its runs share from it, without the
        seeds, which each run draws (``monte_carlo.archive_record``);
        building once costs about what a run's set-up does (transparency
        audit, Phase 2g)."""
        if self.scSim is None:
            self.build(initialize=False)
        if not self._rng_seeds:  # initialize() assigns them; this build is never initialised or run
            self._rng_seeds = assign_rng_seeds(self.scSim, self.scenario.sim_settings.seed)
            link_seeds(self._seed_links, self._rng_seeds)
        return self._run_provenance()

    def _extract_results(self) -> ResultSet:
        """Reads every recorder currently attached in ``self._handles``
        into a fresh :class:`~spacemissionstudio.engine.results.ResultSet` --
        whatever has been logged so far, whether that's a full run's worth
        (:meth:`run`) or one chunk's worth mid-run (:meth:`run_live`)."""
        result = ResultSet(scenario_name=self.scenario.name)
        if self._run_started_utc is not None:  # always true once build() has run; guards a hand-built test double
            result.provenance = self._run_provenance()
        result.warnings.extend(self._space_weather_warnings)
        result.warnings.extend(self._model_warnings)
        result.warnings.extend(dependencies.changed_since_install(self._data_files))
        for name, handle in self._handles.items():
            result.warnings.extend(_station_keeping_warnings(name, handle))
            result.warnings.extend(_detumble_warnings(name, handle))
        # Every note, the predicted (low-accuracy) Earth orientation too: in
        # 1.3.1 and earlier that one reached only the Explain tab, never the
        # run (audit 3.6).
        result.warnings.extend(self._earth_orientation_notes)
        spacecraft_by_name = {sc_config.name: sc_config for sc_config in self.scenario.spacecraft}
        for name, handle in self._handles.items():
            t_s = self._add_orbit_results(result, name, handle, spacecraft_by_name)
            self._add_attitude_results(result, name, handle, t_s)
            self._add_power_results(result, name, handle)
            self._add_controller_results(result, name, handle)
        # A libration-point orbit's rotating-frame position (engine.libration_series, I42-12); the
        # ephemeris cache lives as long as the service, so each chunk of run_live reads only new samples. It
        # adds nothing for a scenario without one.
        libration_series.add_series(result, self.scenario, self.__dict__.setdefault("_libration_caches", {}))
        for (gs_name, sc_name), recorder in self._access_recorders.items():
            access_t_s = recorder.times() * macros.NANO2SEC
            series_name = f"{gs_name}.access_to_{sc_name}"
            result.add(TimeSeries(f"{series_name}.has_access", access_t_s, ("has_access",),
                                   recorder.hasAccess, units="-"))
            result.add(TimeSeries(f"{series_name}.slant_range", access_t_s, ("slant_range",),
                                   recorder.slantRange, units="m"))
            # Basilisk measures elevation/azimuth from the site's geocentric
            # direction; convert to the geodetic (WGS-84 normal) horizon.
            elevation, azimuth = geodesy.geodetic_elevation_azimuth(
                np.asarray(recorder.r_BL_L).reshape(-1, 3), *self._ground_station_latitudes[gs_name])
            result.add(TimeSeries(f"{series_name}.elevation", access_t_s, ("elevation",),
                                   elevation, units="rad"))
            result.add(TimeSeries(f"{series_name}.azimuth", access_t_s, ("azimuth",),
                                   azimuth, units="rad"))

        # Phase 4: link-budget margin -- a reported estimate computed from
        # the access-analysis series just added above (see
        # engine.link_budget's module docstring for what this does and does
        # NOT account for), only for spacecraft that opted in via
        # schema.scenario.RFLinkConfig. A spacecraft with a live link gate
        # (engine.data_handling) has its margin from the gate instead.
        for sc_config in self.scenario.spacecraft:
            if sc_config.rf_link is None or self._handles[sc_config.name].link_gate is not None:
                continue
            comms_target = sc_config.comms_pointing.target_ground_station \
                if sc_config.comms_pointing is not None else None
            for gs_config in self.scenario.ground_stations:
                result.add(link_budget.link_margin_series(
                    result, gs_config.name, sc_config.name, link_budget.effective_link(sc_config), gs_config,
                    comms_pointing_target_ground_station=comms_target, scenario=self.scenario,
                ))
        for key, recorder in getattr(self, "_analysis_recorders", {}).items():
            times = recorder.times() * macros.NANO2SEC
            data = recorder.PositionVector if key.startswith("ephemeris.") else recorder.r_LN_N
            result.add(TimeSeries(f"{key}.position_N", times, ("x", "y", "z"), data, units="m"))
            if getattr(self, "_records_orientation", False) and key == f"ephemeris.{self.scenario.gravity.central_body}":
                dcm = np.asarray(recorder.J20002Pfix, dtype=float).reshape(len(times), 9)  # [-] row-major [PN]
                result.add(TimeSeries(f"{key}.dcm_PN", times, tuple(f"c{i}{j}" for i in range(3) for j in range(3)),
                                      dcm, units="-"))
        for docking_series in docking.series(getattr(self, "_joints", []),  # joined spacecraft (engine.docking)
                                             {name: handle.recorder for name, handle in self._handles.items()}):
            result.add(docking_series)
        if self.scenario.links:  # radio links between two terminals (engine.links, schema 12)
            links.add_to(result, self.scenario, self.central_radius_m)
        if any(_runs_model_analyses(sc) for sc in self.scenario.spacecraft):
            from ..analyses import run_analyses

            run_analyses.add_to(result, self.scenario, self._model_base_dir())
        if result.provenance is not None:
            result.provenance = dataclasses.replace(result.provenance,
                                                    series_frames=frames.series_frames(
                                                        result.series, frames.body_equator_spacecraft(self.scenario)))
        result.lineage = lineage.for_result(result, self.scenario, self.pipeline_snapshot(), self.journal)
        # The modules, tasks and connections of this run, for pipeline.json (slice TR-R2-12).
        result.pipeline = pipeline_export.build(self.pipeline_snapshot(), self.scenario, self.journal)
        result.decisions = self._debug_decisions()
        outside: list = [self.ground_link, self.cfs]
        for session in filter(None, outside):
            session.note(result)
        return result

    def _debug_decisions(self) -> list[dict]:
        """The controllers' decisions of a debug run, in time order; none
        in any other run (TR-R5-17)."""
        if self.debug is None:
            return []
        from . import decision_log

        return decision_log.records(self.debug.decision_logs)

    def _add_orbit_results(self, result: ResultSet, name: str, handle, spacecraft_by_name: dict) -> np.ndarray:
        """The spacecraft's state, re-entry, Kepler check and orbit elements. Returns the state's times [s]."""
        t_s = handle.recorder.times() * macros.NANO2SEC
        result.add(TimeSeries(f"{name}.position_N", t_s, ("x", "y", "z"), handle.recorder.r_BN_N, units="m"))
        result.add(TimeSeries(f"{name}.velocity_N", t_s, ("x", "y", "z"), handle.recorder.v_BN_N, units="m/s"))
        burns = self._impulsive_burns.get(name)
        if burns:  # audit 2026-12 SIM-04: where an OEM starts a new segment
            burn_t_s = [burn[0] for burn in burns]
            for leaf, index, unit in (("position_at_burn_N", 1, "m"), ("velocity_before_burn_N", 2, "m/s"),
                                      ("delta_v_N", 3, "m/s")):
                result.add(TimeSeries(f"{name}.impulsive_burn.{leaf}", burn_t_s, ("x", "y", "z"),
                                      np.array([burn[index] for burn in burns]).reshape(-1, 3), units=unit))
        altitude_m = np.linalg.norm(np.asarray(handle.recorder.r_BN_N).reshape(-1, 3), axis=1) - self.central_radius_m
        reentry_km = rule("reentry_altitude_km", self.scenario)  # [km]
        airless = self.scenario.gravity.central_body in _AIRLESS_BODIES
        floor_m = 0.0 if airless else reentry_km * 1000.0  # [m]
        below = np.nonzero(altitude_m < floor_m)[0] if self.small_body is None else []
        if self.small_body is not None:
            self._add_small_body_results(result, name, handle, t_s)
        elif self.reentry is not None and self.reentry[0] == name:
            result.warnings.append(Finding(f"{name} re-entered: below {reentry_km:g} km at "
                                           f"t = {self.reentry[1] / 86400.0:.2f} days -- the run stopped there",
                                           "run.reentry_stopped", limit=f"{reentry_km:g} km"))
        elif len(below) and airless:
            result.warnings.append(Finding(f"{name} hit the surface: below 0 km from "
                                           f"t = {t_s[below[0]] / 86400.0:.2f} days -- later results are not "
                                           "physical", "run.surface_impact",
                                           actual=f"{float(np.min(altitude_m)) / 1000.0:.1f} km lowest",
                                           limit="0 km"))
        elif len(below):
            result.warnings.append(Finding(f"{name} re-entered: below {reentry_km:g} km from "
                                           f"t = {t_s[below[0]] / 86400.0:.2f} days -- later results are not "
                                           "physical", "run.reentry_after",
                                           actual=f"{float(np.min(altitude_m)) / 1000.0:.1f} km lowest",
                                           limit=f"{reentry_km:g} km"))

        # Conservation/drift diagnostic -- see _is_two_body_only's own
        # docstring for the (deliberately conservative) gate, and
        # conservation_drift_warnings's for the math/tolerances.
        # self.mu is already Earth/the central body's real GM, set
        # during build()'s gravity setup.
        sc_config = spacecraft_by_name.get(name)
        if sc_config is not None and self.mu is not None and _is_two_body_only(self.scenario, sc_config):
            tolerance = conservation_tolerance(self.scenario)  # [-]
            result.warnings.extend(conservation_drift_warnings(
                name, self.mu, np.asarray(handle.recorder.r_BN_N), np.asarray(handle.recorder.v_BN_N),
                tolerance, tolerance,
            ))

        # Osculating Keplerian elements -- see _osculating_elements()'s
        # docstring for the near-circular/near-equatorial caveat. One
        # TimeSeries per element (not one combined series), matching
        # this method's own convention for mixed-unit quantities below
        # (e.g. station_keeping's separate .burn_on/.delta_v series).
        oe, mean_oe = self._orbit_elements(name, np.asarray(handle.recorder.r_BN_N),
                                           np.asarray(handle.recorder.v_BN_N))
        result.add(TimeSeries(f"{name}.orbit_elements.semi_major_axis", t_s, ("a",), oe["a"], units="m"))
        result.add(TimeSeries(f"{name}.orbit_elements.eccentricity", t_s, ("e",), oe["e"], units="-"))
        result.add(TimeSeries(f"{name}.orbit_elements.inclination", t_s, ("i",), oe["i"], units="rad"))
        result.add(TimeSeries(f"{name}.orbit_elements.raan", t_s, ("raan",), oe["raan"], units="rad"))
        result.add(TimeSeries(f"{name}.orbit_elements.arg_periapsis", t_s, ("argp",), oe["argp"], units="rad"))
        result.add(TimeSeries(f"{name}.orbit_elements.true_anomaly", t_s, ("true_anomaly",),
                               oe["true_anomaly"], units="rad"))

        # Mean (first-order J2, osc -> mean) elements alongside the
        # osculating ones above -- see _mean_elements()'s own
        # docstring for what this is/isn't, and self.mean_elements_req's
        # assignment above for when it's actually computed. Per-user
        # request: "plots of averaged orbital elements, not only the
        # 'true' ones".
        if mean_oe is not None:
            result.add(TimeSeries(f"{name}.orbit_elements_mean.semi_major_axis", t_s, ("a",),
                                   mean_oe["a"], units="m"))
            result.add(TimeSeries(f"{name}.orbit_elements_mean.eccentricity", t_s, ("e",),
                                   mean_oe["e"], units="-"))
            result.add(TimeSeries(f"{name}.orbit_elements_mean.inclination", t_s, ("i",),
                                   mean_oe["i"], units="rad"))
            result.add(TimeSeries(f"{name}.orbit_elements_mean.raan", t_s, ("raan",),
                                   mean_oe["raan"], units="rad"))
            result.add(TimeSeries(f"{name}.orbit_elements_mean.arg_periapsis", t_s, ("argp",),
                                   mean_oe["argp"], units="rad"))
            result.add(TimeSeries(f"{name}.orbit_elements_mean.true_anomaly", t_s, ("true_anomaly",),
                                   mean_oe["true_anomaly"], units="rad"))
        return t_s

    def _target_pointing_series(self, name: str, handle, attitude, t_s: np.ndarray) -> TimeSeries:
        """The angle between the pointing axis and the target, from the recorder ``attitude`` of the true
        attitude with the times ``t_s`` (engine.target_pointing)."""
        params = next(sc for sc in self.scenario.spacecraft if sc.name == name).fsw_params
        error = target_pointing.error_deg(attitude.sigma_BN, handle.recorder.r_BN_N,
                                          target_pointing.target_position_n(handle.target_recorder),
                                          params.get("pHat_B", [0.0, 0.0, 1.0]))
        return TimeSeries(f"{name}.{target_pointing.LEAF}", t_s, ("pointing_error",), error, units="deg")

    def _add_attitude_results(self, result: ResultSet, name: str, handle, t_s: np.ndarray) -> None:
        """The spacecraft's attitude, control and actuators."""
        if handle.nav_recorder is not None:
            # With navigation errors the error-free instance gives the true attitude.
            att = handle.truth_nav_recorder if handle.truth_nav_recorder is not None else handle.nav_recorder
            nav_t_s = att.times() * macros.NANO2SEC
            result.add(TimeSeries(f"{name}.attitude_sigma_BN", nav_t_s, ("s1", "s2", "s3"),
                                   att.sigma_BN, units="-"))
            result.add(TimeSeries(f"{name}.body_rate_omega_BN_B", nav_t_s, ("x", "y", "z"),
                                   att.omega_BN_B, units="rad/s"))
            result.add(TimeSeries(f"{name}.sun_heading_body", nav_t_s, ("x", "y", "z"),
                                   att.vehSunPntBdy, units="-"))
            if handle.target_recorder is not None:
                result.add(self._target_pointing_series(name, handle, att, nav_t_s))
            if handle.truth_nav_recorder is not None:
                for series in _navigation_error_series(name, handle):
                    result.add(series)
            if handle.blinded_nav is not None:  # engine.blinded_navigation
                for series in blinded_navigation.series(name, handle.blinded_nav):
                    result.add(series)
        elif self.scenario.simulation_mode == "full_attitude":
            # No attitude control, so no navigation recorder -- but the
            # attitude still evolves (template 10's gravity-gradient
            # drift), and the spacecraft-state message already carries
            # it. Without this the drift would not be in the results.
            result.add(TimeSeries(f"{name}.attitude_sigma_BN", t_s, ("s1", "s2", "s3"),
                                   handle.recorder.sigma_BN, units="-"))
            result.add(TimeSeries(f"{name}.body_rate_omega_BN_B", t_s, ("x", "y", "z"),
                                   handle.recorder.omega_BN_B, units="rad/s"))
        if handle.css_sun_estimate_recorder is not None:
            css_t_s = handle.css_sun_estimate_recorder.times() * macros.NANO2SEC
            result.add(TimeSeries(f"{name}.sun_heading_body_estimated", css_t_s, ("x", "y", "z"),
                                   handle.css_sun_estimate_recorder.vehSunPntBdy, units="-"))
        if handle.control_torque_recorder is not None:
            ctrl_t_s = handle.control_torque_recorder.times() * macros.NANO2SEC
            result.add(TimeSeries(f"{name}.control_torque", ctrl_t_s, ("x", "y", "z"),
                                   handle.control_torque_recorder.torqueRequestBody, units="N*m"))
        self._add_actuator_results(result, name, handle)

        self._add_sensor_results(result, name, handle)

    @staticmethod
    def _add_actuator_results(result: ResultSet, name: str, handle) -> None:
        """The spacecraft's wheels, thrusters, tank, CMGs, attitude mode
        controller and torque rods."""
        if handle.rw_speed_recorder is not None:
            rw_t_s = handle.rw_speed_recorder.times() * macros.NANO2SEC
            wheel_speeds = np.asarray(handle.rw_speed_recorder.wheelSpeeds)[:, :handle.num_rw]
            columns = tuple(f"wheel_{i}" for i in range(handle.num_rw))
            result.add(TimeSeries(f"{name}.rw_speeds", rw_t_s, columns, wheel_speeds, units="rad/s"))
        if handle.thruster_on_time_recorder is not None:
            thr_t_s = handle.thruster_on_time_recorder.times() * macros.NANO2SEC
            on_times = np.asarray(handle.thruster_on_time_recorder.OnTimeRequest)[:, :handle.num_thrusters]
            columns = tuple(f"thruster_{i}" for i in range(handle.num_thrusters))
            result.add(TimeSeries(f"{name}.thruster_on_time", thr_t_s, columns, on_times, units="s"))
        if handle.fuel_tank_recorder is not None:
            fuel_t_s = handle.fuel_tank_recorder.times() * macros.NANO2SEC
            result.add(TimeSeries(f"{name}.fuel_mass_remaining", fuel_t_s, ("fuel_mass_remaining",),
                                   handle.fuel_tank_recorder.fuelMass, units="kg"))
        if handle.cmg_recorder is not None:
            for series in cmg.series(name, handle.cmg_actuators, handle.cmg_recorder):
                result.add(series)
        if handle.attitude_mode is not None:
            for series in attitude_modes.series(name, handle.attitude_mode_kind, handle.attitude_mode):
                result.add(series)
        if handle.detumble is not None:
            from . import detumble

            for series in detumble.series(name, handle.detumble):
                result.add(series)
        if handle.mtb_dipole_recorder is not None:
            mtb_t_s = handle.mtb_dipole_recorder.times() * macros.NANO2SEC
            dipoles = np.asarray(handle.mtb_dipole_recorder.mtbDipoleCmds)[:, :handle.num_mtb]
            columns = tuple(f"mtb_{i}" for i in range(handle.num_mtb))
            result.add(TimeSeries(f"{name}.mtb_dipole_commanded", mtb_t_s, columns, dipoles, units="A*m^2"))

    def _add_sensor_results(self, result: ResultSet, name: str, handle) -> None:
        """The spacecraft's sensors, albedo inputs and wheel motor temperatures."""
        for sensor_name, (kind, recorder) in handle.sensor_recorders.items():
            series_name = f"{name}.sensor.{sensor_name}"
            if kind in SMS_SENSOR_KINDS:  # the module's own logs (engine.sensor_models)
                for series in sensor_series(kind, series_name, recorder):
                    result.add(series)
                continue
            sensor_t_s = recorder.times() * macros.NANO2SEC
            if kind == "accelerometer":
                result.add(TimeSeries(f"{series_name}.accel", sensor_t_s, ("x", "y", "z"),
                                       recorder.AccelPlatform, units="m/s^2"))
            elif kind == "star_tracker":
                result.add(TimeSeries(series_name, sensor_t_s, ("q0", "q1", "q2", "q3"),
                                       recorder.qInrtl2Case, units="-"))
            elif kind == "imu":
                result.add(TimeSeries(f"{series_name}.accel", sensor_t_s, ("x", "y", "z"),
                                       recorder.AccelPlatform, units="m/s^2"))
                result.add(TimeSeries(f"{series_name}.gyro", sensor_t_s, ("x", "y", "z"),
                                       recorder.AngVelPlatform, units="rad/s"))
            elif kind == "coarse_sun_sensor":
                result.add(TimeSeries(series_name, sensor_t_s, ("output",), recorder.OutputData, units="-"))
            elif kind == "magnetometer":
                result.add(TimeSeries(series_name, sensor_t_s, ("x", "y", "z"), recorder.tam_S, units="T"))
            elif kind == "thermal":
                result.add(TimeSeries(series_name, sensor_t_s, ("temperature",), recorder.temperature,
                                       units="C"))

        for css_name, albedo_recorder in handle.albedo_recorders.items():
            # the albedo the sensor adds to its output: reflected flux / solar flux, through its field of view
            result.add(TimeSeries(f"{name}.sensor.{css_name}.albedo", albedo_recorder.times() * macros.NANO2SEC,
                                   ("albedo",), albedo_recorder.albedoAtInstrument, units="-"))

        for actuator_name, rw_thermal_recorder in handle.rw_motor_thermal_recorders.items():
            rwt_t_s = rw_thermal_recorder.times() * macros.NANO2SEC
            result.add(TimeSeries(f"{name}.actuator.{actuator_name}.motor_temperature", rwt_t_s,
                                   ("temperature",), rw_thermal_recorder.temperature, units="C"))

    def _add_power_results(self, result: ResultSet, name: str, handle) -> None:
        """The spacecraft's eclipse, environment recorders, solar-array degradation and battery."""
        if handle.eclipse_recorder is not None:
            recorder = handle.eclipse_recorder
            # 1 in full Sun, 0 in umbra; the older field name on builds without
            # illuminationFactor (see orbit_maintenance._eclipse_illumination_fraction)
            sunlight = getattr(recorder, "illuminationFactor", None)
            # The eclipse runs before the spacecraft: stamped with the time of the state it read (SIM-06).
            eclipse_t_s, kept = self._environment_times(recorder.times())
            result.add(TimeSeries(f"{name}.eclipse.illumination_factor", eclipse_t_s, ("illumination_factor",),
                                   np.asarray(recorder.shadowFactor if sunlight is None else sunlight,
                                              dtype=float).reshape(-1)[kept], units="-"))

        if handle.density_recorder is not None:
            # The atmosphere runs before the spacecraft: stamped with the time of the state it read (SIM-06).
            density_t_s, kept = self._environment_times(handle.density_recorder.times())
            result.add(TimeSeries(f"{name}.atmosphere.density", density_t_s, ("density",),
                                   np.asarray(handle.density_recorder.neutralDensity,
                                              dtype=float).reshape(-1, 1)[kept], units="kg/m^3"))
        if handle.disturbance_recorder is not None:
            for series in disturbance_recorder.series(name, handle.disturbance_recorder):
                result.add(series)
        shadowed = [effector if hasattr(effector, "shadedLog") else None
                    for effector in (handle.drag_effector, handle.srp_effector)]
        for series in facet_shadowing.series(name, *shadowed):
            result.add(series)
        for series in earth_radiation_pressure.series(name, handle.earth_radiation):
            result.add(series)
        if handle.panel_degradation is not None:
            result.add(TimeSeries(f"{name}.power.degradation_factor", np.asarray(handle.panel_degradation.tLog),
                                   ("degradation_factor",), np.asarray(handle.panel_degradation.factorLog),
                                   units="-"))
        if handle.battery_recorder is not None:
            battery_t_s = handle.battery_recorder.times() * macros.NANO2SEC
            result.add(TimeSeries(f"{name}.battery_charge", battery_t_s, ("charge",),
                                   np.asarray(handle.battery_recorder.storageLevel) / 3600.0, units="W*hr"))
            # The net power is the panels' and loads' of the state the panels read, one step earlier (SIM-06);
            # the charge integrates it up to the tick, so it keeps the tick's time.
            power_t_s, kept = self._state_times(handle.battery_recorder.times())
            result.add(TimeSeries(f"{name}.battery_net_power", power_t_s, ("net_power",),
                                   np.asarray(handle.battery_recorder.currentNetPower, dtype=float).reshape(-1)[kept],
                                   units="W"))
        if handle.bus_load_recorder is not None:  # the bus load of the net power, on the same times
            load_t_s, kept = self._state_times(handle.bus_load_recorder.times())
            load_w = -np.asarray(handle.bus_load_recorder.netPower, dtype=float).reshape(-1)[kept]
            result.add(TimeSeries(f"{name}.power.bus_load", load_t_s, ("bus_load",), load_w, units="W"))
            result.add(TimeSeries(f"{name}.power.mode", load_t_s, ("mode",), handle.run_power.mode_index(load_t_s),
                                   units="-"))

    def _add_controller_results(self, result: ResultSet, name: str, handle) -> None:
        """The spacecraft's orbit controllers and navigation filters."""
        if handle.station_keeping_controller is not None:
            controller = handle.station_keeping_controller
            sk_t_s = np.asarray(controller.tLog)
            result.add(TimeSeries(f"{name}.station_keeping.altitude", sk_t_s, ("raw", "smoothed"),
                                   np.column_stack([controller.altLog, controller.smoothAltLog]), units="m"))
            result.add(TimeSeries(f"{name}.station_keeping.burn_on", sk_t_s, ("burn_on",),
                                   np.asarray(controller.burnLog), units="-"))
            result.add(TimeSeries(f"{name}.station_keeping.propellant_remaining", sk_t_s,
                                   ("propellant_remaining",), np.asarray(controller.propellantLog), units="kg"))
            result.add(TimeSeries(f"{name}.station_keeping.delta_v", sk_t_s, ("cumulative_delta_v",),
                                   np.asarray(controller.deltaVLog), units="m/s"))

        if handle.geo_station_keeping_controller is not None:
            geo = handle.geo_station_keeping_controller
            geo_t_s = np.asarray(geo.tLog)
            result.add(TimeSeries(f"{name}.geo_station_keeping.longitude", geo_t_s, ("raw", "smoothed"),
                                   np.column_stack([geo.lonLog, geo.smoothLonLog]), units="rad"))
            result.add(TimeSeries(f"{name}.geo_station_keeping.inclination", geo_t_s, ("inclination",),
                                   np.asarray(geo.inclinationLog).reshape(-1, 1), units="rad"))
            result.add(TimeSeries(f"{name}.geo_station_keeping.burn_on", geo_t_s,
                                   ("east_west", "north_south"),
                                   np.column_stack([geo.ewBurnLog, geo.nsBurnLog]), units="-"))
            result.add(TimeSeries(f"{name}.geo_station_keeping.propellant_remaining", geo_t_s,
                                   ("propellant_remaining",), np.asarray(geo.propellantLog), units="kg"))
            result.add(TimeSeries(f"{name}.geo_station_keeping.delta_v", geo_t_s, ("cumulative_delta_v",),
                                   np.asarray(geo.deltaVLog), units="m/s"))
            # split for budgets (ESA AD10 Sec. 6.2.2 reports in- and out-of-plane control apart)
            result.add(TimeSeries(f"{name}.geo_station_keeping.east_west.delta_v", geo_t_s,
                                   ("cumulative_delta_v",), np.asarray(geo.ewDeltaVLog), units="m/s"))
            result.add(TimeSeries(f"{name}.geo_station_keeping.north_south.delta_v", geo_t_s,
                                   ("cumulative_delta_v",), np.asarray(geo.nsDeltaVLog), units="m/s"))

        if handle.libration_station_keeping_controller is not None:
            lib = handle.libration_station_keeping_controller
            lib_t_s = np.asarray(lib.tLog)
            result.add(TimeSeries(f"{name}.libration_station_keeping.burn_on", lib_t_s, ("burn_on",),
                                   np.asarray(lib.burnLog), units="-"))
            result.add(TimeSeries(f"{name}.libration_station_keeping.propellant_remaining", lib_t_s,
                                   ("propellant_remaining",), np.asarray(lib.propellantLog), units="kg"))
            result.add(TimeSeries(f"{name}.libration_station_keeping.delta_v", lib_t_s, ("cumulative_delta_v",),
                                   np.asarray(lib.deltaVLog), units="m/s"))

        if handle.phasing_keeping_controller is not None:
            phase_controller = handle.phasing_keeping_controller
            pk_t_s = np.asarray(phase_controller.tLog)
            result.add(TimeSeries(f"{name}.phasing_keeping.separation_error", pk_t_s, ("error_deg",),
                                   np.asarray(phase_controller.errorDegLog), units="deg"))
            result.add(TimeSeries(f"{name}.phasing_keeping.state", pk_t_s, ("state",),
                                   np.asarray(phase_controller.stateLog, dtype=float), units="-"))
            # This controller's OWN delta-V only -- see
            # engine.orbit_maintenance.PhasingKeepingController's
            # docstring: propellant/tank is shared with (and already
            # fully reflected in) {name}.station_keeping.propellant_remaining
            # above, but each controller tracks its own delta-V
            # separately, so total delta-V for this spacecraft is the
            # sum of this series' final value and
            # {name}.station_keeping.delta_v's.
            result.add(TimeSeries(f"{name}.phasing_keeping.delta_v", pk_t_s, ("cumulative_delta_v",),
                                   np.asarray(phase_controller.deltaVLog), units="m/s"))
            # One-orbit-mean (follower - chief) semi-major axis -- the
            # quantity that actually sets the formation's along-track
            # drift rate (~0.14 km/day of drift per metre of mismatch
            # at a ~550 km LEO altitude).
            result.add(TimeSeries(f"{name}.phasing_keeping.relative_semi_major_axis", pk_t_s,
                                   ("relative_semi_major_axis",),
                                   np.asarray(phase_controller.relativeSmaLog), units="m"))
            if hasattr(phase_controller, "commandedForceLog"):  # a Basilisk formation law
                result.add(TimeSeries(f"{name}.phasing_keeping.force", pk_t_s, ("commanded", "applied"),
                                       np.column_stack([phase_controller.commandedForceLog,
                                                        phase_controller.appliedForceLog]), units="N"))

        if handle.roe_formation_controller is not None:
            for series in roe_formation.result_series(name, handle.roe_formation_controller):
                result.add(series)
        if handle.optical_navigation is not None:
            for series in optical_navigation.result_series(name, handle.optical_navigation):
                result.add(series)
        if handle.landmark_navigation is not None:
            for series in landmark_navigation.result_series(name, handle.landmark_navigation):
                result.add(series)

        if handle.constant_thrust_controller is not None:
            ct_controller = handle.constant_thrust_controller
            ct_t_s = np.asarray(ct_controller.tLog)
            result.add(TimeSeries(f"{name}.constant_thrust.propellant_remaining", ct_t_s,
                                   ("propellant_remaining",), np.asarray(ct_controller.propellantLog),
                                   units="kg"))
            result.add(TimeSeries(f"{name}.constant_thrust.delta_v", ct_t_s, ("cumulative_delta_v",),
                                   np.asarray(ct_controller.deltaVLog), units="m/s"))

        if handle.finite_burn_controller is not None:
            burns = handle.finite_burn_controller
            fb_t_s = np.asarray(burns.tLog)
            for leaf, column, log, unit in (
                    ("burn_on", "burn_on", burns.burnOnLog, "-"), ("thrust", "thrust", burns.thrustLog, "N"),
                    ("delta_v", "cumulative_delta_v", burns.deltaVLog, "m/s"),
                    ("propellant_used", "propellant_used", burns.propellantUsedLog, "kg"),
                    ("gravity_loss", "cumulative_gravity_loss", burns.gravityLossLog, "m/s")):
                result.add(TimeSeries(f"{name}.finite_burn.{leaf}", fb_t_s, (column,), np.asarray(log), units=unit))

        self._add_mission_results(result, name, handle)

    def _add_solar_array_results(self, result: ResultSet, name: str, arrays) -> None:
        """Each flexible array's deflection and power, and each driven array's drive angle and Sun angle;
        a two-axis drive's tip, the flexing then counted from it (SAD-9)."""
        for array_name, recorder, power_recorder, elevation_recorder in zip(
                arrays.names, arrays.state_recorders, arrays.power_recorders, arrays.elevation_recorders):
            prefix = f"{name}.solar_array.{array_name}"
            array_t_s = recorder.times() * macros.NANO2SEC
            theta = np.asarray(recorder.theta, dtype=float)
            theta_dot = np.asarray(recorder.thetaDot, dtype=float)
            if elevation_recorder is not None:
                tip_t_s = elevation_recorder.times() * macros.NANO2SEC
                tip = np.interp(array_t_s, tip_t_s, np.asarray(elevation_recorder.theta, dtype=float))
                tip_rate = np.interp(array_t_s, tip_t_s, np.asarray(elevation_recorder.thetaDot, dtype=float))
                result.add(TimeSeries(f"{prefix}.drive_elevation", array_t_s, ("drive_elevation",), tip,
                                       units="rad"))
                theta, theta_dot = theta - tip, theta_dot - tip_rate
            result.add(TimeSeries(f"{prefix}.deflection", array_t_s, ("deflection",), theta, units="rad"))
            result.add(TimeSeries(f"{prefix}.deflection_rate", array_t_s, ("deflection_rate",), theta_dot,
                                   units="rad/s"))
            if power_recorder is not None:  # the panel runs before the spacecraft (SIM-06)
                power_t_s, kept = self._state_times(power_recorder.times())
                result.add(TimeSeries(f"{prefix}.power", power_t_s, ("power",),
                                       np.asarray(power_recorder.netPower, dtype=float).reshape(-1)[kept],
                                       units="W"))
        for array_name, drive_recorder, drive in zip(arrays.names, arrays.drive_recorders, arrays.drives):
            prefix = f"{name}.solar_array.{array_name}"
            if drive_recorder is not None:  # an array with a drive (engine.array_drive)
                angle = np.asarray(drive_recorder.theta, dtype=float)
                result.add(TimeSeries(f"{prefix}.drive_angle", drive_recorder.times() * macros.NANO2SEC,
                                       ("drive_angle",), np.remainder(angle + np.pi, 2.0 * np.pi) - np.pi,
                                       units="rad"))
            if drive is not None and drive.tLog:  # a Sun-tracking one
                result.add(TimeSeries(f"{prefix}.sun_angle", np.asarray(drive.tLog), ("sun_angle",),
                                       np.asarray(drive.sunAngleLog, dtype=float), units="rad"))

    def _add_moving_part_results(self, result: ResultSet, name: str, handle) -> None:
        """What moves on the body: the flexible arrays, the slosh modes, the arms and booms."""
        if handle.solar_arrays is not None:
            self._add_solar_array_results(result, name, handle.solar_arrays)
        if handle.slosh_logger is not None:
            for series in slosh.series(name, handle.slosh_logger):
                result.add(series)
        loads = [series for chain in handle.arm_chains for series in joint_loads.series(chain.loads, name, chain)]
        for series in [*arms.series(name, handle.arm_chains), *loads]:
            result.add(series)

    def _add_mission_results(self, result: ResultSet, name: str, handle) -> None:
        """The spacecraft's plan, comms pointing, flexible arrays, live link and data handling."""
        if handle.plan_executor is not None:
            from ..operations import execution

            for series in execution.result_series(handle.plan_executor, name):
                result.add(series)
        if handle.comms_pointing_arbitrator is not None:
            arbitrator = handle.comms_pointing_arbitrator
            cp_t_s = np.asarray(arbitrator.tLog)
            result.add(TimeSeries(f"{name}.comms_pointing.active_mode", cp_t_s, ("active_mode",),
                                   np.asarray(arbitrator.modeLog, dtype=float), units="-"))
            result.add(TimeSeries(f"{name}.comms_pointing.pointing_error_deg", cp_t_s, ("pointing_error_deg",),
                                   np.asarray(arbitrator.pointingErrorDegLog), units="deg"))

        if handle.mode_manager is not None:
            for series in mode_manager.result_series(handle.mode_manager, name):
                result.add(series)
        if handle.attitude_timeline is not None:
            for series in attitude_timeline.result_series(handle.attitude_timeline, name):
                result.add(series)

        self._add_moving_part_results(result, name, handle)

        if handle.link_gate is not None:
            gate = handle.link_gate
            gate_t_s = np.asarray(gate.tLog)
            for index, station in enumerate(gate.stations):
                prefix = f"{station.name}.access_to_{name}"
                result.add(TimeSeries(f"{prefix}.link_margin_db", gate_t_s, ("link_margin_db",),
                                       np.asarray(gate.marginDbLog[index]), units="dB"))
                result.add(TimeSeries(f"{prefix}.antenna_off_boresight", gate_t_s, ("antenna_off_boresight",),
                                       np.asarray(gate.offBoresightDegLog[index]), units="deg"))
                result.add(TimeSeries(f"{prefix}.link_closed", gate_t_s, ("link_closed",),
                                       np.asarray(gate.linkClosedLog[index]), units="-"))

        if handle.data_handling is not None:
            dh = handle.data_handling
            recorder = dh.storage_recorder
            stored_t_s = recorder.times() * macros.NANO2SEC
            level = np.asarray(recorder.storageLevel, dtype=float).reshape(-1, 1)  # [bit]
            count = len(dh.instrument_names)
            partitions = (np.asarray(recorder.storedData, dtype=float).reshape(len(stored_t_s), -1)[:, :count]
                          if len(stored_t_s) else np.zeros((0, count)))  # [bit] one partition per instrument
            result.add(TimeSeries(f"{name}.data_handling.stored", stored_t_s, ("total", *dh.instrument_names),
                                   np.hstack([level, partitions]), units="bit"))
            ledger = dh.ledger
            ledger_t_s = np.asarray(ledger.tLog)
            result.add(TimeSeries(f"{name}.data_handling.downlink_rate", ledger_t_s, ("downlink_rate",),
                                   np.asarray(ledger.downlinkRateLog), units="bit/s"))
            for field_name, log in (("data_generated", ledger.generatedLog),
                                    ("data_downlinked", ledger.downlinkedLog),
                                    ("data_lost", ledger.lostLog)):
                result.add(TimeSeries(f"{name}.data_handling.{field_name}", ledger_t_s, (field_name,),
                                       np.asarray(log), units="bit"))

    def pipeline_snapshot(self) -> dict:
        """The simulation's modules and connections (``engine.pipeline``),
        read once after the build (by :meth:`initialize`, or when first
        asked); ``{}`` before the build, or when the simulation class cannot
        give its graph (a test double)."""
        found = getattr(self, "_pipeline_snapshot", None)
        if found is None:
            sim = getattr(self, "scSim", None)
            found = {}
            if sim is not None and hasattr(sim, "GetMessageConnectionGraph"):
                try:
                    found = pipeline.snapshot(sim)
                except Exception as error:  # noqa: BLE001 - the lineage is a record, it never stops a run
                    _logger.debug("no connection graph: %s", error)
            self._pipeline_snapshot = found
        return found

    def _model_base_dir(self):
        """The folder a model's relative mesh paths are read from: the one
        given (the app's), else the scenario file's."""
        if self.model_base_dir is not None:
            return self.model_base_dir
        return getattr(self.scenario, "_base_dir", None)

    def _check_atmospheric_loss(self, scenario) -> None:
        """With ``link.atmospheric_loss: itu_r_p676`` and a link to budget:
        ITU-R P.676-13 Part 1 is installed and is the ITU's, and every link
        is within the method's 350 GHz, before the run starts; the file is
        recorded, and a station or link outside the method's range warns."""
        choice = gaseous_attenuation.CHOICE
        chosen = link_budget.atmospheric_model(scenario)
        links = [sc for sc in scenario.spacecraft if sc.rf_link is not None]
        if chosen == registry.default(choice) or not links or not scenario.ground_stations:
            return
        self._run_models[choice] = model_registry.record(model_registry.model(choice, chosen))
        if chosen != "itu_r_p676":  # a plugin's model (spacemissionstudio.plugins): its own data, its own checks
            return
        try:
            for sc_config in links:
                link_budget.atmospheric_zenith(sc_config.rf_link, scenario)
        except gaseous_attenuation.GaseousAttenuationError as exc:
            raise SimulationServiceError(f"{sc_config.name}: {exc}") from exc
        found = gaseous_attenuation.installed()
        self._data_files["itu_p676_part1"] = dependencies.installed_file_record(found.path, found.sha256,
                                                                                source=found.source)
        low_deg = gaseous_attenuation.MIN_ELEVATION_DEG  # [deg]
        low_stations = [gs.name for gs in scenario.ground_stations if gs.min_elevation_deg < low_deg]
        if low_stations:
            self._model_warnings.append(Finding(
                f"{', '.join(low_stations)}: below {low_deg:g} deg elevation the gases' attenuation is the one at "
                f"{low_deg:g} deg, ITU-R P.676-13 Annex 2's lowest: less than the real one ({choice})",
                "link.atmospheric_low_elevation",
                actual=", ".join(f"{gs.min_elevation_deg:g} deg" for gs in scenario.ground_stations
                                 if gs.name in low_stations), limit=f"{low_deg:g} deg"))
        low_ghz = gaseous_attenuation.MIN_FREQUENCY_GHZ  # [GHz]
        low_links = [sc for sc in links if sc.rf_link.frequency_hz / 1e9 < low_ghz]
        if low_links:
            self._model_warnings.append(Finding(
                f"{', '.join(sc.name for sc in low_links)}: below {low_ghz:g} GHz the gases' attenuation is the one "
                f"at {low_ghz:g} GHz, ITU-R P.676-13 Annex 2's lowest: more than the real one ({choice})",
                "link.atmospheric_low_frequency",
                actual=", ".join(f"{sc.rf_link.frequency_hz / 1e9:g} GHz" for sc in low_links),
                limit=f"{low_ghz:g} GHz"))

    def log_last_known_state(self) -> None:
        """Best-effort diagnostic, called right before
        :func:`raise_clear_execution_error` re-raises a caught
        ``ExecuteSimulation()`` failure: logs (``ERROR``) the LAST
        successfully recorded state for every spacecraft, straight from
        each handle's own recorder/controller logs -- deliberately NOT
        through :meth:`_extract_results`/``_osculating_elements`` (which
        would itself raise on a non-finite sample -- see that function's
        own finite-check), since the whole point here is to see the state
        even if it's already non-finite.

        The dynamics tick that actually triggered the failure never
        finishes and is never recorded at all (see
        :func:`raise_clear_execution_error`'s own docstring for why), so
        this is the LAST GOOD tick right before whatever went wrong --
        the most direct diagnostic available for narrowing down a
        divergence without a debugger, especially combined with
        :meth:`run_live`'s own per-chunk progress log (this method reports
        the exact time within that chunk, not just which chunk failed).

        Never raises itself -- a diagnostic that can fail must never mask
        the real error it was trying to help explain.
        """
        for name, handle in self._handles.items():
            try:
                t_ns = handle.recorder.times()
                if len(t_ns) == 0:
                    _logger.error("%s: no samples recorded yet at failure time", name)
                    continue
                last_t_s = float(t_ns[-1]) * macros.NANO2SEC
                last_r = np.asarray(handle.recorder.r_BN_N)[-1].tolist()
                last_v = np.asarray(handle.recorder.v_BN_N)[-1].tolist()
                _logger.error(
                    "%s: last recorded state before failure -- t=%.3f s, r_BN_N=%s m, v_BN_N=%s m/s",
                    name, last_t_s, last_r, last_v,
                )
            except Exception:
                _logger.exception("%s: failed to read last recorded position/velocity for diagnostics", name)

            # Guarded too, not just the recorder read above: this method's
            # whole contract is "never raises", and a controller log read
            # can fail just as well (e.g. one list shorter than another).
            try:
                controller = handle.station_keeping_controller
                if controller is not None and controller.tLog:
                    _logger.error(
                        "%s: station_keeping last tick -- t=%.3f s, alt=%.1f m (smoothed %.1f m), burn_on=%s, "
                        "propellant=%.4f kg, cumulative_dv=%.4f m/s",
                        name, controller.tLog[-1], controller.altLog[-1], controller.smoothAltLog[-1],
                        bool(controller.burnLog[-1]), controller.propellantLog[-1], controller.deltaVLog[-1],
                    )

                phase_controller = handle.phasing_keeping_controller
                if phase_controller is not None and phase_controller.tLog:
                    state_names = {0: "IDLE", 1: "BURN_OUT", 2: "DRIFT", 3: "BURN_RESTORE", 4: "FIRING"}
                    _logger.error(
                        "%s: phasing_keeping last tick -- t=%.3f s, error=%.4f deg, state=%s, propellant=%.4f kg, "
                        "cumulative_dv=%.4f m/s",
                        name, phase_controller.tLog[-1], phase_controller.errorDegLog[-1],
                        state_names.get(phase_controller.stateLog[-1], phase_controller.stateLog[-1]),
                        phase_controller.propellantLog[-1], phase_controller.deltaVLog[-1],
                    )
            except Exception:
                _logger.exception("%s: failed to read the orbit-maintenance controller logs for diagnostics", name)
