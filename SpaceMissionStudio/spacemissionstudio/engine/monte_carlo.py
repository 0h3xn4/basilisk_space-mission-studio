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
Phase 3: Monte Carlo batch execution, wrapping the real, already-native
``Basilisk.utilities.MonteCarlo`` framework (``Controller``,
``Dispersions``, ``RetentionPolicy``) -- this module does not reimplement
any dispersion math or batch-execution logic; it only translates
:class:`schema.scenario.MonteCarloConfig`/``DispersionConfig`` into calls
against that framework, matching the pattern already `.md` documented in
``src/utilities/MonteCarlo/README.md`` and exercised end-to-end in
``examples/scenarioMonteCarloAttRW.py``.

Why ``SimulationService.build(initialize=False)``
---------------------------------------------------
``Controller`` calls, per run: creation function (no args, returns a
``SimBaseClass``) -> apply dispersions (mutating attributes directly on
that returned sim object, via dotted/indexed/zero-arg-method path strings
-- see ``Controller.SimulationExecutor.getNestedAttr``/``setNestedAttr``)
-> configure function (optional) -> execution function. Basilisk's
``InitializeSimulation()`` calls ``Reset()`` on every module using
whatever attribute values are set AT THAT MOMENT -- if it already ran
(which ``SimulationService.build()`` always used to do, Phase 0 through
Phase 2), a dispersion applied afterward would silently have no effect,
since Reset() already latched in the un-dispersed nominal values. So the
creation function here calls ``service.build(initialize=False)`` and the
execution function finishes the job AFTER the Controller has applied every
dispersion: ``SimulationService.initialize()`` (the same start-up as a
plain run), then the scenario's Mission Sequence (``MissionEngine``) when
it has one, else the set duration. Each run therefore flies what
``spacemissionstudio run`` flies.

A ``dry_mass_kg`` dispersion writes directly to ``hub.mHub`` (see
``_QUANTITY_PATHS`` below), which survives ``Reset()`` fine (no module's
``Reset()`` touches ``hub.mHub``) -- but a real bug, found by audit and
fixed in ``engine.orbit_maintenance``, used to silently UNDO it on the
first tick for any spacecraft with ``station_keeping``/``constant_thrust``
configured: those controllers used to recompute ``hub.mHub`` from their
own construction-time-captured, undispersed ``dry_mass_kg`` every tick,
discarding whatever this dispersion had just set. See
``engine.orbit_maintenance``'s "Shared mass bookkeeping" docstring note --
those controllers now read ``hub.mHub`` back and only subtract what they
themselves burn, so a dispersion applied here is preserved correctly.

A second, DIFFERENT ``dry_mass_kg`` bug (also found by audit, also fixed):
Basilisk's dispersion classes write their generated value ABSOLUTELY to
the target path, with no way to add anything on top -- but
``schema.scenario.SpacecraftConfig.dry_mass_kg`` is documented as the
mass WITHOUT station-keeping/constant-thrust propellant, while
``hub.mHub`` (this dispersion's actual target) is ``dry_mass_kg +
propellant`` (see ``service.py``'s own ``initial_mass_kg`` computation).
Applying a plain ``UniformDispersion``/``NormalDispersion`` straight to
``hub.mHub`` under the name "dry_mass_kg" would therefore silently
disperse the TOTAL mass under that name for any spacecraft with
``station_keeping``/``constant_thrust`` configured -- bounds the user
picked to disperse just the dry mass would actually disperse dry mass +
propellant, quietly shrinking the effective dry-mass spread by exactly
the propellant amount. Fixed with
:class:`_DryMassPlusPropellantUniformDispersion`/
:class:`_DryMassPlusPropellantNormalDispersion`, which add that
spacecraft's configured propellant back on top of the generated
dry-mass value before it's written to ``hub.mHub``.

Dispersed quantities
--------------------
Each ``schema.scenario.DISPERSION_QUANTITIES`` entry uses one of
Basilisk's own ``Dispersions`` classes, unmodified, except that a uniform
draw of one number or of the rate takes equal bounds (a fixed value, as the
form starts a new dispersion): Basilisk 2.12.0 divides by the half-width
there, and every run failed (:class:`_UniformDispersion`):

* ``dry_mass_kg``: ``UniformDispersion``/``NormalDispersion`` on
  ``hub.mHub``, plus the propellant (below).
* ``attitude_sigma_bn``: ``UniformEulerAngleMRPDispersion``.
* ``orbit_elements``: ``OrbitalElementDispersion`` on ``hub.r_CN_NInit``
  and ``hub.v_CN_NInit``. It draws every element absolutely and sets one
  with no entry to zero, so each element gets an entry: the nominal value
  (:func:`nominal_elements`, from the same state the service starts the
  run in) with the configured spread, or none.
* ``inertia_kg_m2``: ``InertiaTensorDispersion``, which adds a normal
  offset to each diagonal element and rotates the tensor by small random
  angles. Without bounds it clips each offset to [-1, 1] kg*m^2, so this
  module passes infinite bounds unless the scenario sets its own.
* ``angular_rate_bn_b``: ``NormalVectorCartDispersion``/
  ``UniformVectorCartDispersion``, which draw an absolute vector; the
  subclasses here add the nominal rate back, so the spread is a
  perturbation (deg/s in the scenario, rad/s in Basilisk).
* ``drag_coeff``/``srp_coeff``: ``UniformDispersion``/``NormalDispersion``
  on the sphere ``dragDynamicEffector``'s ``coreParams.dragCoeff`` or the
  ``radiationPressure`` effector's ``coefficientReflection``, reached
  through ``sim.get_drag_<name>()``/``sim.get_srp_<name>()`` (below).
* ``density_scale`` (a quantity of the atmosphere, no spacecraft; decision
  MC-37): ``UniformDispersion``/``NormalDispersion`` on the ``scale`` of
  ``engine.density_scale.DensityScale``, reached through
  ``sim.get_density_scale()``; a uniform one with equal bounds gives that
  value (:class:`_UniformDensityScale`). The service builds that module, between the
  atmosphere model and every drag effector, only for a batch that disperses
  the density. A normal draw without bounds is held at 0 or above (bounds
  [0, inf]): a scale on the density cannot be negative.
* ``burn_magnitude_error``/``burn_direction_error`` (decision MC-42): the
  execution errors of a spacecraft's burns. The Controller cannot reach a
  command of the Mission Sequence, so it draws one seed per run and
  quantity (:class:`_BurnErrorSeed`, from ``random`` as Basilisk draws a
  model's ``RNGSeed``) on ``sim.get_burn_errors_<name>()``, an
  ``engine.burn_errors.BurnErrors`` that the Mission Sequence draws each
  executed burn's errors from. The seeds are in ``run<N>.json``, so a batch
  seed draws them again and a case run again flies the same errors; the
  errors each run drew are retained with its outcomes and are its drawn
  values (``"<name> burn <n> magnitude error [%]"``,
  ``"<name> burn <n> direction error [deg]"``).
* ``thruster_force_error``/``thruster_misalignment`` (decision MC-45): one
  draw per thruster of the spacecraft, on its ``THRSimConfig`` in the
  ``ThrusterDynamicEffector`` (``sim.get_thrusters_<name>().thrusterData[i]``;
  the effector holds the factory's own objects, so the value set is the one
  it flies). The force error sets ``MaxThrust`` to the nominal times
  ``1 + e / 100`` (:class:`_ThrusterForceError`): the force and the mass
  flow change together, the specific impulse is kept. The misalignment sets
  ``thrDir_B`` to the nominal direction turned about the two axes across it
  (:class:`_ThrusterMisalignment`). The flight software keeps the nominal
  values: its configuration message is built from the factory before the
  draw. Labels: ``"<name> thruster <thruster> force error [%]"`` and
  ``"<name> thruster <thruster> misalignment [deg]"``.
* ``wheel_coulomb_friction``/``wheel_torque_bias`` (decision MC-46): one
  draw per reaction wheel of the spacecraft. The friction is the wheel's
  ``fCoulomb`` [N*m] in the ``ReactionWheelStateEffector``
  (``sim.get_wheels_<name>().ReactionWheelData[i]``, the factory's own
  objects, as for the thrusters), held at 0 or above. The bias is the
  torque [N*m] that ``engine.wheel_torque_bias`` adds to the wheel's
  commanded torque (``sim.get_wheel_bias_<name>().wheels[i].torque``); the
  service builds that module only for a batch with the bias. Labels:
  ``"<name> wheel <wheel> Coulomb friction [N*m]"`` and
  ``"<name> wheel <wheel> torque bias [N*m]"``.
* ``propellant_mass_kg`` (decision MC-47): ``UniformDispersion``/
  ``NormalDispersion`` on ``propMassInit`` of the spacecraft's
  ``FuelTankModelUniformBurn`` (``sim.get_fuel_tank_<name>()``; the tank
  has no accessor for it, so the service keeps it on the handle). A normal
  draw without bounds is held from 0 to the tank's capacity. Label:
  ``"<name> propellant mass [kg]"``.
* ``center_of_mass_b_m`` (decision MC-47): a spread on each axis of
  ``hub.r_BcB_B`` added to the configured centre of mass, with the same
  classes as the body rate (no unit change). Labels:
  ``"<name> centre of mass x [m]"`` (and y, z).

Dispersion path resolution
---------------------------
Basilisk's dispersion path strings resolve via attribute access, integer
indexing, and zero-argument method calls ONLY -- no string-keyed lookups
(confirmed by reading ``Controller._parseAttributePath``/``_resolvePathPart``
directly: a path segment is either ``.name``, ``[int]``, or ``name()``).
Since a scenario can have several spacecraft, and there is no
string-keyed way to reach "the sc_object for spacecraft named X" from the
sim object, the creation function attaches one dynamically-named,
zero-argument accessor method per spacecraft directly onto the returned
sim object (``sim.get_spacecraft_<sanitized name>()`` -> that spacecraft's
``spacecraft.Spacecraft`` instance) -- a dispersion path like
``"get_spacecraft_sat_1().hub.mHub"`` then resolves exactly per the rules
above. This is not a Basilisk API; it is this module's own bridge, built
entirely from the documented, verified path-resolution rules.

Retained data
-------------
V1 scope: every run retains each spacecraft's position/velocity
(``r_BN_N``/``v_BN_N`` off its ``scStateOutMsg`` recorder, via
``sim.msgRecList`` + one ``RetentionPolicy.addMessageLog`` call per
spacecraft -- both documented, verified mechanisms, see
``MonteCarlo/README.md``'s "Retain simulation data" section). There is no
per-run custom retention selection in the schema yet (e.g. "also retain
attitude" or "also retain a specific sensor") -- a reasonable v1 scope
given position/velocity dispersion spread is the headline Monte Carlo
question for a mission-analysis tool, extendable later without a schema
break (``MonteCarloConfig`` is a dataclass like everything else here).

Each run also retains its outcomes (Monte Carlo plan A1, decision MC-2):
the headline figures of Results › Overview for a single run
(``engine.run_summary.overview_figures``), computed by
:func:`_execute_sim` from the ``ResultSet`` the run returns and handed to
the Controller by a retention function (:func:`_retained_outcomes`,
``RetentionPolicy.addRetentionFunction``), which Basilisk puts in the run's
retained ``custom`` data, in the same ``run<N>.data`` file. A figure is
there only when the run recorded its source, as for a single run.

Running one case again
----------------------
:func:`replay_case` (Monte Carlo plan A3, decisions MC-7 and MC-17) runs one
case of a batch again as a plain run, with every series, the events and
the Overview: it builds the run as :func:`_create_sim` does, applies each
entry of the case's ``run<N>.json`` (JSON, written by the Controller
before the case ran; never the pickles, S-04) in the file's order with the
Controller's own setter, ``SimulationExecutor.applyModification``, then
starts and flies it as :func:`_execute_sim` does. The entries hold the
case's draws and the RNG seeds the Controller gave every model, so the
run is the batch's case. It is refused when the scenario's hash differs
from the batch's (``archive.provenance.json``, ``scenario_sha256``): the
same case number would then be a different case. It is also refused when
a reference data file the case uses (``SimulationService._data_files``:
the space weather, the Earth orientation files, the SPICE kernels, ...)
is not the one the case used in the batch (decision MC-19): each run keeps
the SHA-256 of its data files in the batch summary (``data_files``).

Batch seed
----------
Before each run Basilisk's worker seeds NumPy's legacy global generator
and Python's ``random`` with the run index times 10, then calls the
creation function, then draws every model's ``RNGSeed`` (``random``) and
every dispersion (NumPy), in that order (Basilisk 2.12.0,
``Controller.SimulationExecutor.__call__``). Without
``monte_carlo.seed`` nothing else happens: two batches of one scenario draw
the same values (SRelD K-24). With a seed, the creation function first
reseeds both generators (:func:`_reseed`) from the batch seed and the run
index, which it reads back from the state Basilisk's seeding just left
(Monte Carlo plan B1, decision MC-20): another seed gives other draws,
the same seed the same draws. A case run again (:func:`prepare_case`)
does not reseed: its draws and seeds come from its ``run<N>.json``.

Thread count
------------
``Controller.setThreadCount(n)`` for ``n > 1`` uses ``multiprocessing.Pool``
(confirmed by reading ``Controller.py`` directly). Python's
``multiprocessing`` needs the worker's target callables to be importable
(pickle-based "spawn"/"forkserver" start methods) or merely needs the
parent process state duplicated (fork). This module's creation/execution
functions are plain module-level functions (not closures) specifically so
they pickle cleanly either way, but the SCENARIO itself is threaded through
via ``functools.partial`` (also picklable, since :class:`Scenario` is a
plain dataclass tree of built-in types). It is exercised with
``thread_count > 1`` by this project's own tests against a real Basilisk
build; :data:`schema.scenario.MonteCarloConfig.thread_count` still defaults
to ``1``.

A worker process imports the engine again, so the folders the engine reads
reference data from (module-level settings such as
``spaceweather.DEFAULT_CACHE_DIR``, computed from the home folder at
import) would be the worker's own. :func:`run_monte_carlo` therefore keeps
them (:func:`data_folders`) and the creation function sets them in the
worker before it builds (:func:`apply_data_folders`, decision MC-19): every
case resolves its data as the process that starts the batch does.
"""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import gc
import gzip
import json
import logging
import pickle  # noqa: S403 -- reads back only the run files this same call wrote (security analysis S-04)
import random
import re
import shutil
import statistics
from pathlib import Path

import math
import os
import stat
from typing import Any

import numpy as np

from Basilisk.utilities import orbitalMotion, simIncludeGravBody
from Basilisk.utilities.MonteCarlo.Controller import Controller, SimulationExecutor
from Basilisk.utilities.MonteCarlo.Dispersions import (
    InertiaTensorDispersion,
    NormalDispersion,
    NormalVectorCartDispersion,
    OrbitalElementDispersion,
    SingleVariableDispersion,
    UniformDispersion,
    UniformEulerAngleMRPDispersion,
    UniformVectorCartDispersion,
)
from Basilisk.utilities.MonteCarlo.RetentionPolicy import RetentionPolicy

from .. import output_provenance
from ..config import models, registry
from ..schema.command import runs_sequence, script_blocks
from ..schema.scenario import (ATTRIBUTE_DISPERSION_QUANTITIES, BURN_DISPERSION_QUANTITIES, MAX_MONTE_CARLO_RUNS, MONTE_CARLO_SAMPLING, MIN_BURN_MAGNITUDE_ERROR_PCT, THRUSTER_DISPERSION_QUANTITIES,
                               WHEEL_DISPERSION_QUANTITIES, DispersionConfig, MonteCarloConfig, Scenario, SimSettings,
                               burn_error_refusal, density_scale_refusal, propellant_refusal, thruster_error_refusal,
                               usable_thread_count, wheel_error_refusal)
from . import burn_errors, monte_carlo_case, monte_carlo_results, monte_carlo_statistics, pointing_budget
from .solar_arrays import hub_mass_offset_kg
from .service import SimulationService, _orbit_ic_to_rv

_logger = logging.getLogger(__name__)

# spacecraft.name -> attribute path suffix on that spacecraft's sc_object,
# rooted after the "get_spacecraft_<name>()." accessor -- see module
# docstring. Kept in lock-step with schema.scenario.DISPERSION_QUANTITIES.
_QUANTITY_PATHS = {
    "dry_mass_kg": "hub.mHub",
    "attitude_sigma_bn": "hub.sigma_BNInit",
    "inertia_kg_m2": "hub.IHubPntBc_B",
    "angular_rate_bn_b": "hub.omega_BN_BInit",
    # rooted after the drag/SRP effector accessor instead (_EFFECTOR_ACCESSORS)
    "drag_coeff": "coreParams.dragCoeff",
    "srp_coeff": "coefficientReflection",
    "center_of_mass_b_m": "hub.r_BcB_B",
}
# Effector accessor prefix for the coefficient quantities (see _create_sim).
_EFFECTOR_ACCESSORS = {"drag_coeff": "get_drag_", "srp_coeff": "get_srp_"}
# The atmosphere's density scale (decision MC-37): one per run, not a spacecraft's (see _create_sim).
DENSITY_SCALE_ACCESSOR = "get_density_scale"
# A module whose attribute a dispersion draws (schema 33, decision MCA-3): "get_module_<tag>()".
MODULE_ACCESSOR_PREFIX = "get_module_"
DENSITY_SCALE_PATH = f"{DENSITY_SCALE_ACCESSOR}().scale"
# Its drawn value's label in the summary, the Runs table and the report.
DENSITY_SCALE_LABEL = "atmospheric density scale [-]"
# OrbitalElementDispersion's element names for each element_spread key,
# and the factor from the key's unit (km, [-], deg) to Basilisk's (m, rad).
_ELEMENT_KEYS = {
    "semi_major_axis_km": ("a", 1000.0),
    "eccentricity": ("e", 1.0),
    "inclination_deg": ("i", math.pi / 180.0),
    "raan_deg": ("Omega", math.pi / 180.0),
    "arg_periapsis_deg": ("omega", math.pi / 180.0),
    "true_anomaly_deg": ("f", math.pi / 180.0),
}


# The module-level folders the engine reads reference data from (decision
# MC-19): (module of spacemissionstudio.engine, attribute). tests/conftest.py
# and tests/golden_capture.py set the same ones.
_DATA_FOLDER_SETTINGS = (
    ("spaceweather", "DEFAULT_CACHE_DIR"),
    ("earth_orientation", "DEFAULT_DIR"),
    ("earth_orientation", "SYSTEM_DIR"),
    ("small_bodies", "DEFAULT_DIR"),
    ("small_bodies", "SYSTEM_DIR"),
    ("gaseous_attenuation", "DEFAULT_DIR"),
    ("gaseous_attenuation", "SYSTEM_DIR"),
)


def _data_folder_modules() -> dict:
    from . import earth_orientation, gaseous_attenuation, small_bodies, spaceweather

    return {"spaceweather": spaceweather, "earth_orientation": earth_orientation, "small_bodies": small_bodies,
            "gaseous_attenuation": gaseous_attenuation}


def data_folders() -> dict[str, str]:
    """The folders this process reads reference data from, as
    ``{"<module>.<attribute>": path}`` (:data:`_DATA_FOLDER_SETTINGS`): plain
    text, so it pickles with the creation function into a worker process,
    where :func:`apply_data_folders` sets them again (decision MC-19)."""
    modules = _data_folder_modules()
    return {f"{module}.{name}": str(getattr(modules[module], name)) for module, name in _DATA_FOLDER_SETTINGS}


def apply_data_folders(folders: dict[str, str] | None) -> None:
    """Set the folders of :func:`data_folders` in this process, so a worker
    resolves reference data (space weather, Earth orientation, small-body
    kernels, ITU-R P.676-13) as the process that started the batch. None
    changes nothing. In that process itself the values are already the same."""
    if not folders:
        return
    modules = _data_folder_modules()
    for module, name in _DATA_FOLDER_SETTINGS:
        value = folders.get(f"{module}.{name}")
        if value is not None:
            setattr(modules[module], name, Path(value))


class MonteCarloError(Exception):
    """Raised for anything that prevents building or running the Monte
    Carlo batch -- always a specific, actionable message.
    """


class AddCasesRefused(MonteCarloError):
    """:func:`add_cases` refuses the batch before anything runs: it is not a
    batch of the scenario as it is, it would have too many cases, or it has
    no summary that holds its cases (audit 2026-12 BLD-01). The command line
    exits with status 1 for it, as the manual says."""


def _accessor_name(spacecraft_name: str) -> str:
    """A valid, unique-enough Python identifier for
    ``sim.get_spacecraft_<...>()`` -- see module docstring. Uniqueness
    relies on ``schema.scenario.Scenario.validate()`` already requiring
    spacecraft names to be unique; two names that only differ by
    non-identifier characters (e.g. ``"sat 1"`` and ``"sat-1"``) would
    collide here, which is a real but narrow edge case worth knowing about
    rather than silently mishandling -- callers with such names should
    rename them.
    """
    safe = re.sub(r"\W+", "_", spacecraft_name)
    if not safe or safe[0].isdigit():
        safe = f"sc_{safe}"
    return f"get_spacecraft_{safe}"


def _propellant_offset_kg(sc_config) -> float:
    """How much MORE than ``dry_mass_kg`` ``engine.service.build()`` itself
    puts in ``hub.mHub`` for this spacecraft at t=0 -- the shared
    ``engine.solar_arrays.hub_mass_offset_kg`` both use: the station-keeping,
    GEO station-keeping and constant-thrust propellant, less any flexible
    arrays (their own state effectors). It used to leave out the GEO
    station-keeping propellant that service.py adds."""
    return hub_mass_offset_kg(sc_config)


class _UniformDispersion(UniformDispersion):
    """``UniformDispersion`` that also takes equal bounds (a fixed value).
    Basilisk 2.12.0's class divides by the half-width to note the draw's
    place in the bounds, so equal bounds fail the run with a
    ``ZeroDivisionError``. The form starts a new dispersion at [nominal,
    nominal] (no spread yet), so an untouched new one failed every run of
    the batch. Here equal bounds give that value; the draw still takes one
    number from ``random`` (the same ``random.uniform`` call), so the draws
    after it do not change, and notes "0.0 %" as its place in the bounds."""

    def generate(self, sim):
        low, high = self.bounds
        if low != high:
            return super().generate(sim)
        value = random.uniform(low, high)  # noqa: S311 -- the draw Basilisk makes, not a secret
        self.magnitude.append("0.0 %")
        return value


class _DryMassPlusPropellantUniformDispersion(_UniformDispersion):
    """A ``dry_mass_kg`` dispersion writes its generated value ABSOLUTELY
    to ``hub.mHub`` (Basilisk's dispersion framework has no notion of
    "add this on top of whatever's already there" -- see
    ``Controller.applyModification``/``setNestedAttr``). But
    ``hub.mHub`` is not the dry mass for a spacecraft with
    ``station_keeping``/``constant_thrust`` configured -- it's
    ``dry_mass_kg + propellant`` (``service.py``'s own
    ``initial_mass_kg``). Without this adjustment, a
    ``dry_mass_kg`` dispersion on such a spacecraft would silently
    disperse the TOTAL mass under that name instead: bounds the user
    picked to disperse just the dry mass would actually disperse dry
    mass + propellant, quietly shrinking the effective dry-mass spread
    by exactly the propellant amount on every run. ``generate()``'s
    ``self.magnitude``/percent-of-bounds bookkeeping (from the base
    class) still reflects the DRY-mass draw, since only the final
    returned value gets the offset added.
    """

    def __init__(self, varName, bounds, propellant_offset_kg: float):
        super().__init__(varName, bounds=bounds)
        self._propellant_offset_kg = propellant_offset_kg

    def generate(self, sim):
        return super().generate(sim) + self._propellant_offset_kg


class _DryMassPlusPropellantNormalDispersion(NormalDispersion):
    """Same adjustment as :class:`_DryMassPlusPropellantUniformDispersion`,
    for ``kind="normal"`` dispersions."""

    def __init__(self, varName, mean, stdDeviation, bounds, propellant_offset_kg: float):
        super().__init__(varName, mean=mean, stdDeviation=stdDeviation, bounds=bounds)
        self._propellant_offset_kg = propellant_offset_kg

    def generate(self, sim):
        return super().generate(sim) + self._propellant_offset_kg


class _AddedToNominalNormalRate(NormalVectorCartDispersion):
    """``NormalVectorCartDispersion`` draws an absolute vector; the initial
    body rate is dispersed around its nominal value instead."""

    def __init__(self, varName, stdDeviation, nominal):
        super().__init__(varName, mean=0.0, stdDeviation=stdDeviation)
        self._nominal = np.asarray(nominal, dtype=float)

    def generate(self, sim=None):
        return list(self._nominal + np.asarray(super().generate(sim), dtype=float))


class _AddedToNominalUniformRate(UniformVectorCartDispersion):
    """Same as :class:`_AddedToNominalNormalRate`, uniform per axis. Equal
    bounds give that offset on every axis (as :class:`_UniformDispersion`:
    Basilisk's class divides by the half-width); the three draws still take
    their numbers from ``random``, and the notes keep their count."""

    def __init__(self, varName, bounds, nominal):
        super().__init__(varName, bounds=bounds)
        self._nominal = np.asarray(nominal, dtype=float)

    def generate(self, sim=None):
        low, high = self.bounds
        if low != high:
            return list(self._nominal + np.asarray(super().generate(sim), dtype=float))
        offsets = [random.uniform(low, high) for _ in range(3)]  # noqa: S311 -- the draws Basilisk makes
        self.magnitude.extend(["0.0 %"] * 9)  # Basilisk's class notes three per axis
        return list(self._nominal + np.asarray(offsets, dtype=float))


class _UniformDensityScale(_UniformDispersion):
    """The density scale's uniform draw (decision MC-37): a new scale starts
    at [1, 1], so it takes equal bounds as :class:`_UniformDispersion` does."""


# The largest seed of a burn error stream: as a model's RNGSeed (Controller.disperseSeeds).
_MAX_BURN_SEED = (1 << 32) - 1


class _BurnErrorSeed(SingleVariableDispersion):
    """The seed of one burn error stream of a run (decision MC-42): one
    number from ``random``, as Basilisk's Controller draws a model's
    ``RNGSeed``. The Mission Sequence draws each burn's error from it
    (``engine.burn_errors``)."""

    def __init__(self, varName):
        super().__init__(varName, bounds=None)

    def generate(self, sim=None):
        value = random.randint(0, _MAX_BURN_SEED)  # noqa: S311 -- a simulation seed, not a secret
        self.magnitude.append("seed")
        return value


def _burn_accessor_name(spacecraft_name: str) -> str:
    """``sim.get_burn_errors_<...>()`` of a spacecraft (as :func:`_accessor_name`)."""
    return _accessor_name(spacecraft_name).replace("get_spacecraft_", burn_errors.ACCESSOR_PREFIX, 1)


THRUSTERS_ACCESSOR_PREFIX = "get_thrusters_"


def _thrusters_accessor_name(spacecraft_name: str) -> str:
    """``sim.get_thrusters_<...>()`` of a spacecraft: its ``ThrusterDynamicEffector`` (decision MC-45)."""
    return _accessor_name(spacecraft_name).replace("get_spacecraft_", THRUSTERS_ACCESSOR_PREFIX, 1)


def _thrusters_of(sc_config) -> list:
    """The spacecraft's thruster actuators, in the order the run builds them (``thrusterData[i]``)."""
    return [actuator for actuator in sc_config.actuators if actuator.kind == "thruster"]


def _percent_error(config: DispersionConfig) -> float:
    """[%] one draw of a percentage error (``random``, as Basilisk's own
    classes draw): uniform in the bounds, or normal, clipped to the bounds or
    else held at -100 % or above."""
    if config.kind == "uniform":
        low, high = config.bounds
        return random.uniform(low, high)  # noqa: S311 -- a simulation draw, not a secret
    value = random.gauss(config.mean, config.std_deviation)  # noqa: S311 -- a simulation draw
    low, high = config.bounds if config.bounds is not None else (MIN_BURN_MAGNITUDE_ERROR_PCT, math.inf)
    return min(max(value, low), high)


class _ThrusterForceError(SingleVariableDispersion):
    """One thruster's ``MaxThrust`` [N]: the nominal times ``1 + e / 100``,
    ``e`` [%] drawn from the scenario's ``thruster_force_error`` (decision MC-45)."""

    def __init__(self, varName, nominal_n: float, config: DispersionConfig):
        super().__init__(varName, bounds=None)
        self._nominal_n = float(nominal_n)  # [N]
        self._config = config

    def generate(self, sim=None):
        error_pct = _percent_error(self._config)
        self.magnitude.append(f"{error_pct:.4g} %")
        return self._nominal_n * (1.0 + error_pct / 100.0)


class _ThrusterMisalignment(SingleVariableDispersion):
    """One thruster's ``thrDir_B``: the nominal direction turned about the two
    axes across it, each angle normal with mean 0 and the scenario's 1-sigma
    [deg] (``thruster_misalignment``, decision MC-45). Basilisk's
    ``NormalThrusterUnitDirectionVectorDispersion`` is not used: it takes its
    turn axis from a random vector of the positive octant only, so the turn
    does not point in every direction around the thruster."""

    def __init__(self, varName, nominal_b, std_deg: float):
        super().__init__(varName, bounds=None)
        self._nominal = np.asarray(nominal_b, dtype=float)
        self._std_rad = math.radians(std_deg)  # [rad]

    def generate(self, sim=None):
        size = float(np.linalg.norm(self._nominal))
        first, second = burn_errors.across(self._nominal / size)
        angles = [random.gauss(0.0, self._std_rad) for _ in range(2)]  # noqa: S311 -- [rad] a simulation draw
        turned = burn_errors.rotate(self._nominal, angles[0] * first + angles[1] * second)
        self.magnitude.append(f"{math.degrees(math.hypot(*angles)):.4g} deg")
        return [float(value) for value in turned]


def _thruster_dispersions(dispersion: DispersionConfig, scenario: Scenario) -> list:
    """One dispersion per thruster of ``dispersion.spacecraft`` (decision MC-45)."""
    refusal = thruster_error_refusal(scenario, dispersion)
    if refusal:
        raise MonteCarloError(f"monte_carlo dispersion on {dispersion.spacecraft}.{dispersion.quantity}: {refusal}")
    sc_config = next(sc for sc in scenario.spacecraft if sc.name == dispersion.spacecraft)
    accessor = _thrusters_accessor_name(sc_config.name)
    built = []
    for index, thruster in enumerate(_thrusters_of(sc_config)):
        root = f"{accessor}().thrusterData[{index}]"
        if dispersion.quantity == "thruster_force_error":
            built.append(_ThrusterForceError(f"{root}.MaxThrust", float(thruster.params["MaxThrust"]), dispersion))
        else:
            built.append(_ThrusterMisalignment(f"{root}.thrDir_B", [float(v) for v in thruster.params["tHat_B"]],
                                               dispersion.std_deviation))
    return built


WHEELS_ACCESSOR_PREFIX = "get_wheels_"
FUEL_TANK_ACCESSOR_PREFIX = "get_fuel_tank_"
WHEEL_BIAS_ACCESSOR_PREFIX = "get_wheel_bias_"


def _wheels_of(sc_config) -> list:
    """The spacecraft's reaction wheels, in the order the run builds them (``ReactionWheelData[i]``)."""
    return [actuator for actuator in sc_config.actuators if actuator.kind == "reaction_wheel"]


class _WheelValue(SingleVariableDispersion):
    """One wheel's friction or torque bias [N*m] (decision MC-46): uniform in
    the bounds, or normal clipped to the bounds; a friction without bounds is
    held at 0 or above."""

    def __init__(self, varName, config: DispersionConfig):
        super().__init__(varName, bounds=None)
        self._config = config

    def generate(self, sim=None):
        config = self._config
        if config.kind == "uniform":
            value = random.uniform(*config.bounds)  # noqa: S311 -- a simulation draw, not a secret
        else:
            value = random.gauss(config.mean, config.std_deviation)  # noqa: S311 -- a simulation draw
            floor = 0.0 if config.quantity == "wheel_coulomb_friction" else -math.inf
            low, high = config.bounds if config.bounds is not None else (floor, math.inf)
            value = min(max(value, low), high)
        self.magnitude.append(f"{value:.4g} N*m")
        return value


def _wheel_dispersions(dispersion: DispersionConfig, scenario: Scenario) -> list:
    """One dispersion per reaction wheel of ``dispersion.spacecraft`` (decision MC-46)."""
    refusal = wheel_error_refusal(scenario, dispersion)
    if refusal:
        raise MonteCarloError(f"monte_carlo dispersion on {dispersion.spacecraft}.{dispersion.quantity}: {refusal}")
    sc_config = next(sc for sc in scenario.spacecraft if sc.name == dispersion.spacecraft)
    base = _accessor_name(sc_config.name)
    if dispersion.quantity == "wheel_coulomb_friction":
        root = base.replace("get_spacecraft_", WHEELS_ACCESSOR_PREFIX, 1) + "().ReactionWheelData[{}].fCoulomb"
    else:
        root = base.replace("get_spacecraft_", WHEEL_BIAS_ACCESSOR_PREFIX, 1) + "().wheels[{}].torque"
    return [_WheelValue(root.format(index), dispersion) for index in range(len(_wheels_of(sc_config)))]


def _build_dispersions(dispersion: DispersionConfig, scenario: Scenario) -> list:
    """The Basilisk dispersions of one scenario dispersion: one per thruster
    or wheel for their quantities, else the one of :func:`_build_dispersion`."""
    if dispersion.quantity in THRUSTER_DISPERSION_QUANTITIES:
        return _thruster_dispersions(dispersion, scenario)
    if dispersion.quantity in WHEEL_DISPERSION_QUANTITIES:
        return _wheel_dispersions(dispersion, scenario)
    if dispersion.quantity in ATTRIBUTE_DISPERSION_QUANTITIES:
        return [_attribute_dispersion(dispersion)]
    return [_build_dispersion(dispersion, scenario)]


def _attribute_dispersion(dispersion: DispersionConfig):
    """The draw of a module attribute: one number in Basilisk's unit (decision MCA-3)."""
    path = attribute_path(dispersion.target)
    if dispersion.kind == "uniform":
        return _UniformDispersion(path, bounds=dispersion.bounds)
    return NormalDispersion(path, mean=dispersion.mean, stdDeviation=dispersion.std_deviation,
                            bounds=dispersion.bounds)


# What each accessor of a run's sim gives, for the paths the Monte Carlo page shows (TR-R6-20, MCP-2).
# "{sc}" is the dispersion's spacecraft, "{module}" the module of its target.
_ACCESSOR_WORDS = (
    ("get_spacecraft_", "the Basilisk Spacecraft of {sc}"),
    (_EFFECTOR_ACCESSORS["drag_coeff"], "the drag effector of {sc}"),
    (_EFFECTOR_ACCESSORS["srp_coeff"], "the radiation-pressure effector of {sc}"),
    (THRUSTERS_ACCESSOR_PREFIX, "the thruster effector of {sc}"),
    (WHEELS_ACCESSOR_PREFIX, "the reaction wheel effector of {sc}"),
    (WHEEL_BIAS_ACCESSOR_PREFIX, "the wheel torque bias of {sc}"),
    (FUEL_TANK_ACCESSOR_PREFIX, "the fuel tank of {sc}"),
    (burn_errors.ACCESSOR_PREFIX, "the burn errors of {sc}: the seed that draws each burn's error"),
    (DENSITY_SCALE_ACCESSOR, "the scale on the atmospheric density"),
    (MODULE_ACCESSOR_PREFIX, "the module {module}"),
)


def written_paths(dispersion: DispersionConfig, scenario: Scenario) -> list[str]:
    """The Controller paths that ``dispersion`` writes in each run of
    ``scenario``, from the dispersions the batch builds (TR-R6-20, decision
    MCP-1). Raises :class:`MonteCarloError` with the reason when the batch
    cannot draw it."""
    paths = []
    for built in _build_dispersions(dispersion, scenario):
        if isinstance(built, OrbitalElementDispersion):
            paths += [built.getName(1), built.getName(2)]
        else:
            paths.append(built.getName())
    return paths


def path_object(path: str, dispersion: DispersionConfig) -> str:
    """What the accessor at the start of ``path`` gives, in words; "" for one
    not known (decision MCP-2)."""
    accessor = path.split("(", 1)[0]
    words = next((text for prefix, text in _ACCESSOR_WORDS if accessor.startswith(prefix)), "")
    return words.format(sc=dispersion.spacecraft, module=dispersion.target.split(".", 1)[0])


def _wheel_biased(scenario: Scenario) -> tuple:
    """The spacecraft whose wheels the scenario's batch gives a torque bias (decision MC-46)."""
    return tuple(d.spacecraft for d in scenario.monte_carlo.dispersions if d.quantity == "wheel_torque_bias")


def _central_body_mu(scenario: Scenario) -> float:
    """[m^3/s^2] the central body's mu, from the same gravity factory the
    service builds the run with."""
    body = scenario.gravity.central_body
    return simIncludeGravBody.gravBodyFactory().createBodies([body])[body].mu


def nominal_elements(scenario: Scenario, sc_config):
    """The spacecraft's initial orbit as Basilisk ``ClassicElements`` in the
    simulation frame, from the same position and velocity the service
    gives the run (so any orbit type, frame or anomaly works)."""
    mu = _central_body_mu(scenario)
    r_n, v_n = _orbit_ic_to_rv(mu, sc_config.orbit, scenario.epoch_utc, scenario.gravity.central_body)
    r_e, v_e = _to_element_frame(scenario, sc_config, np.asarray(r_n, dtype=float), np.asarray(v_n, dtype=float))
    return orbitalMotion.rv2elem(mu, r_e, v_e)


def _element_frame_dcm(scenario: Scenario, sc_config):
    """``dcm_NE`` when the spacecraft's elements are on the central body's
    equator (audit 2026-12 SIM-07, decision EF-1), else None."""
    from . import body_frames

    return body_frames.element_dcm(sc_config.orbit, scenario.gravity.central_body, scenario.epoch_utc)


def _to_element_frame(scenario: Scenario, sc_config, r_n: np.ndarray, v_n: np.ndarray):
    """``(r, v)`` in the frame of the spacecraft's elements: N as given, or E."""
    dcm = _element_frame_dcm(scenario, sc_config)
    return (r_n, v_n) if dcm is None else (dcm.T @ r_n, dcm.T @ v_n)


class _ElementFrameOrbitDispersion(OrbitalElementDispersion):
    """``OrbitalElementDispersion`` whose elements are in frame E (the central
    body's equator, SIM-07): the same draws, the state turned into N before
    the Controller writes it. ``dcm_ne`` is a nested list, so it pickles."""

    def __init__(self, var_name_1: str, var_name_2: str, table: dict, dcm_ne) -> None:
        super().__init__(var_name_1, var_name_2, table)
        self.dcm_ne = [list(map(float, row)) for row in np.asarray(dcm_ne, dtype=float)]

    def generate(self, sim=None):
        super().generate(sim)
        dcm = np.asarray(self.dcm_ne, dtype=float)
        self.dispR = dcm @ np.asarray(self.dispR, dtype=float).reshape(3)
        self.dispV = dcm @ np.asarray(self.dispV, dtype=float).reshape(3)


def _orbit_dispersion(dispersion: DispersionConfig, scenario: Scenario, sc_config, accessor: str):
    """``OrbitalElementDispersion`` around the nominal elements: each one is
    drawn from N(nominal, spread) or U(nominal - spread, nominal + spread);
    elements with no spread keep their nominal value (the Basilisk class
    would otherwise set them to zero)."""
    oe = nominal_elements(scenario, sc_config)
    spread = dispersion.element_spread or {}
    table = {"mu": _central_body_mu(scenario)}
    for key, (element, factor) in _ELEMENT_KEYS.items():
        nominal = float(getattr(oe, element))
        width = float(spread.get(key, 0.0)) * factor
        if dispersion.kind == "normal":
            table[element] = ["normal", nominal, width]
        else:
            table[element] = ["uniform", nominal - width, nominal + width]
    dcm = _element_frame_dcm(scenario, sc_config)
    if dcm is not None:  # drawn around the elements the user gave, on the body's equator (SIM-07)
        return _ElementFrameOrbitDispersion(f"{accessor}().hub.r_CN_NInit", f"{accessor}().hub.v_CN_NInit",
                                            table, dcm)
    return OrbitalElementDispersion(f"{accessor}().hub.r_CN_NInit", f"{accessor}().hub.v_CN_NInit", table)


def disperses_density(scenario: Scenario) -> bool:
    """Whether the scenario's batch disperses the atmospheric density (decision MC-37)."""
    return any(d.quantity == "density_scale" for d in scenario.monte_carlo.dispersions)


def _module_accessor(tag: str) -> str:
    """The accessor name of the module ``tag``: Basilisk's paths take an
    identifier, so each other character becomes "_"."""
    return MODULE_ACCESSOR_PREFIX + re.sub(r"\W", "_", tag)


def attribute_path(target: str) -> str:
    """The Controller's path of an attribute dispersion's ``target``
    ("<tag>.<attribute>"): the module's accessor, then the attribute."""
    tag, member = target.split(".", 1)
    return f"{_module_accessor(tag)}().{member}"


def _build_dispersion(dispersion: DispersionConfig, scenario: Scenario):
    if dispersion.quantity == "density_scale":
        refusal = density_scale_refusal(scenario)
        if refusal:
            raise MonteCarloError(f"monte_carlo dispersion of the atmosphere's density_scale: {refusal}")
        if dispersion.kind == "uniform":
            return _UniformDensityScale(DENSITY_SCALE_PATH, bounds=dispersion.bounds)
        bounds = dispersion.bounds if dispersion.bounds is not None else [0.0, math.inf]
        return NormalDispersion(DENSITY_SCALE_PATH, mean=dispersion.mean, stdDeviation=dispersion.std_deviation,
                                bounds=bounds)
    if dispersion.quantity in BURN_DISPERSION_QUANTITIES:
        refusal = burn_error_refusal(scenario, dispersion)
        if refusal:
            raise MonteCarloError(f"monte_carlo dispersion on {dispersion.spacecraft}.{dispersion.quantity}: {refusal}")
        return _BurnErrorSeed(f"{_burn_accessor_name(dispersion.spacecraft)}()."
                              f"{burn_errors.SEED_ATTRIBUTES[dispersion.quantity]}")
    accessor = _accessor_name(dispersion.spacecraft)
    sc_config = next((sc for sc in scenario.spacecraft if sc.name == dispersion.spacecraft), None)
    if dispersion.quantity in _EFFECTOR_ACCESSORS:
        effector_accessor = accessor.replace("get_spacecraft_", _EFFECTOR_ACCESSORS[dispersion.quantity], 1)
        path = f"{effector_accessor}().{_QUANTITY_PATHS[dispersion.quantity]}"
        if dispersion.kind == "uniform":
            return _UniformDispersion(path, bounds=dispersion.bounds)
        return NormalDispersion(path, mean=dispersion.mean, stdDeviation=dispersion.std_deviation,
                                bounds=dispersion.bounds)
    if dispersion.quantity == "propellant_mass_kg":  # decision MC-47
        refusal = propellant_refusal(scenario, dispersion)
        if refusal:
            raise MonteCarloError(f"monte_carlo dispersion on {dispersion.spacecraft}.propellant_mass_kg: {refusal}")
        path = f"{accessor.replace('get_spacecraft_', FUEL_TANK_ACCESSOR_PREFIX, 1)}().propMassInit"
        if dispersion.kind == "uniform":
            return _UniformDispersion(path, bounds=dispersion.bounds)
        bounds = dispersion.bounds if dispersion.bounds is not None else [0.0,
                                                                          sc_config.fuel_tank.max_propellant_mass_kg]
        return NormalDispersion(path, mean=dispersion.mean, stdDeviation=dispersion.std_deviation, bounds=bounds)
    if dispersion.quantity in ("orbit_elements", "angular_rate_bn_b", "center_of_mass_b_m") and sc_config is None:
        raise MonteCarloError(
            f"dispersion.spacecraft {dispersion.spacecraft!r} is not one of this scenario's spacecraft")
    if dispersion.quantity == "orbit_elements":
        return _orbit_dispersion(dispersion, scenario, sc_config, accessor)
    path = f"{accessor}().{_QUANTITY_PATHS[dispersion.quantity]}"
    if dispersion.quantity == "inertia_kg_m2":
        bounds = dispersion.bounds if dispersion.bounds is not None else [-math.inf, math.inf]
        return InertiaTensorDispersion(path, stdDiag=dispersion.std_deviation, boundsDiag=bounds,
                                       stdAngle=math.radians(dispersion.angle_std_deg or 0.0))
    if dispersion.quantity == "center_of_mass_b_m":  # decision MC-47: an offset [m] on each axis
        nominal = sc_config.center_of_mass_b_m  # [m]
        if dispersion.kind == "normal":
            return _AddedToNominalNormalRate(path, dispersion.std_deviation, nominal)
        return _AddedToNominalUniformRate(path, list(dispersion.bounds), nominal)
    if dispersion.quantity == "angular_rate_bn_b":
        nominal = sc_config.omega_bn_b_init_rad_s  # [rad/s]
        if dispersion.kind == "normal":
            return _AddedToNominalNormalRate(path, math.radians(dispersion.std_deviation), nominal)
        return _AddedToNominalUniformRate(path, [math.radians(b) for b in dispersion.bounds], nominal)

    if dispersion.quantity == "dry_mass_kg":
        # scenario.validate() (the caller's responsibility -- see
        # run_monte_carlo()'s docstring) already requires
        # dispersion.spacecraft to name a real spacecraft in this
        # scenario, so this lookup cannot fail in practice; the
        # MonteCarloError below is defensive, matching this module's own
        # "always a specific, actionable message" discipline rather than
        # a bare StopIteration/IndexError if that contract is ever violated.
        if sc_config is None:
            raise MonteCarloError(
                f"dispersion.spacecraft {dispersion.spacecraft!r} is not one of this scenario's spacecraft"
            )
        propellant_offset_kg = _propellant_offset_kg(sc_config)
        if dispersion.kind == "uniform":
            return _DryMassPlusPropellantUniformDispersion(
                path, bounds=dispersion.bounds, propellant_offset_kg=propellant_offset_kg)
        if dispersion.kind == "normal":
            return _DryMassPlusPropellantNormalDispersion(
                path, mean=dispersion.mean, stdDeviation=dispersion.std_deviation, bounds=dispersion.bounds,
                propellant_offset_kg=propellant_offset_kg)
    if dispersion.quantity == "attitude_sigma_bn" and dispersion.kind == "uniform_euler_mrp":
        return UniformEulerAngleMRPDispersion(path, bounds=dispersion.bounds)

    # unreachable if DispersionConfig.validate() passed (schema.scenario.DISPERSION_KINDS_BY_QUANTITY
    # is the single source of truth for which (quantity, kind) pairings exist)
    raise MonteCarloError(
        f"no engine.monte_carlo builder for dispersion kind {dispersion.kind!r} on quantity "
        f"{dispersion.quantity!r} (spacecraft {dispersion.spacecraft!r})"
    )


# -- Other sampling: a Latin hypercube design (Monte Carlo plan C5, decision MC-51) ------------------------

# The sampling designs of a batch: "random" (Basilisk's own draws, as before) or "latin_hypercube".
SAMPLING_DESIGNS = MONTE_CARLO_SAMPLING
# The spawn key that separates the design's stream from the runs' streams of the same batch seed (_seed_words).
_DESIGN_STREAM = 0x4C48  # "LH"
# Where _create_sim notes the case index for the designed dispersions (only for a designed batch).
CASE_INDEX_ATTRIBUTE = "_spacemissionstudio_case_index"


@functools.lru_cache(maxsize=8)
def latin_hypercube(runs: int, dimensions: int, seed: int | None) -> np.ndarray:
    """A Latin hypercube design of ``runs`` points in ``dimensions``
    dimensions, shape (runs, dimensions), each value in [0, 1) (McKay,
    Beckman and Conover, Technometrics 21(2), 1979). On each dimension the
    runs fall one in each of the ``runs`` equal strata: run k's value on
    dimension j is (pi_j(k) + v_kj) / runs, with pi_j a random permutation
    and v_kj uniform in [0, 1). The design comes from the batch ``seed``
    (0 without one) alone, so every worker process computes the same one."""
    if runs < 1 or dimensions < 0:
        raise ValueError(f"a design needs at least one run and no negative dimension, got {runs}, {dimensions}")
    rng = np.random.default_rng(np.random.SeedSequence(entropy=int(seed or 0), spawn_key=(_DESIGN_STREAM,)))
    design = np.empty((runs, dimensions))
    for j in range(dimensions):
        design[:, j] = (rng.permutation(runs) + rng.random(runs)) / runs
    design.setflags(write=False)
    return design


def designable(dispersion) -> bool:
    """Whether a built dispersion draws one number, uniform or normal, so
    a design can give it its value (:class:`_DesignedDispersion`): the
    dry mass, the drag and SRP coefficients, the density scale and the
    propellant load. The others keep Basilisk's draws."""
    return type(dispersion) in _DESIGNABLE


# The dispersion classes a design gives values to: exactly these (a subclass draws in its own way).
_DESIGNABLE = {_UniformDispersion, _DryMassPlusPropellantUniformDispersion, _UniformDensityScale,
               NormalDispersion, _DryMassPlusPropellantNormalDispersion}


class _DesignedDispersion(SingleVariableDispersion):
    """A uniform or normal one-number dispersion whose value comes from
    the batch's design (decision MC-51): for case k, the design's value u
    on this dispersion's dimension, through the inverse of the
    distribution: low + (high - low) u for a uniform one, mean + sigma
    Phi^-1(u) clipped to the bounds for a normal one (as Basilisk clips
    its own draw). A dry mass keeps its propellant offset. The note of
    the draw's place is Basilisk's ("12.5 %", "-0.42 sigma")."""

    def __init__(self, inner, dimension: int, dimensions: int, runs: int, seed: int | None):
        super().__init__(inner.varName, getattr(inner, "bounds", None))
        self.inner, self.dimension, self.dimensions, self.runs, self.seed = inner, dimension, dimensions, runs, seed

    def generate(self, sim):
        index = getattr(sim, CASE_INDEX_ATTRIBUTE, None)
        if index is None or not 0 <= index < self.runs:
            raise MonteCarloError(f"the designed dispersion of {self.varName} has no case of its design "
                                  f"(case {index!r} of {self.runs})")
        u = float(latin_hypercube(self.runs, self.dimensions, self.seed)[index, self.dimension])
        u = min(max(u, 1e-12), 1.0 - 1e-12)  # the normal's inverse needs 0 < u < 1
        inner = self.inner
        if isinstance(inner, UniformDispersion):
            low, high = inner.bounds
            value = low + (high - low) * u
            half = (high - low) / 2.0
            self.magnitude.append("0.0 %" if half == 0 else f"{round((value - (low + half)) / half * 100, 2)} %")
        else:
            value = inner.mean + inner.stdDeviation * statistics.NormalDist().inv_cdf(u)
            value = inner.checkBounds(value) if inner.bounds is not None else value
            if inner.stdDeviation != 0:
                self.magnitude.append(f"{round((value - inner.mean) / inner.stdDeviation, 2)} sigma")
        return value + getattr(inner, "_propellant_offset_kg", 0.0)


def _designed(built: list, runs: int, seed: int | None) -> list:
    """``built`` with each designable dispersion (:func:`designable`)
    wrapped to take its value from a Latin hypercube of ``runs`` points,
    one dimension each, in the order of the list."""
    count = sum(1 for dispersion in built if designable(dispersion))
    found, dimension = [], 0
    for dispersion in built:
        if designable(dispersion):
            found.append(_DesignedDispersion(dispersion, dimension, count, runs, seed))
            dimension += 1
        else:
            found.append(dispersion)
    return found


def _built_dispersions(scenario: Scenario, mc_config: MonteCarloConfig, sampling: str) -> list:
    """Every dispersion of the batch as the Controller takes it, designed
    for a Latin hypercube batch."""
    built = [b for dispersion in mc_config.dispersions for b in _build_dispersions(dispersion, scenario)]
    if sampling == "latin_hypercube":
        return _designed(built, mc_config.num_runs, mc_config.seed)
    return built


# NumPy's legacy MT19937 state right after ``numpy.random.seed(<int>)``:
# the integer is the state's first key and every key is unused.
_MT19937_KEYS = 624


def basilisk_run_index() -> int:
    """The index of the run Basilisk's worker has just seeded the global
    generators for: it seeds NumPy's legacy generator with the index times
    10 just before it calls the creation function (Basilisk 2.12.0,
    ``SimulationExecutor.__call__``). The index is read back from that
    state, whose first key is the seed while no number has been drawn.
    Raises :class:`MonteCarloError` when the state is not freshly seeded
    so (another Basilisk order): a seeded batch must not draw from a state
    it cannot name."""
    name, keys, position = np.random.get_state()[:3]
    if name != "MT19937" or len(keys) != _MT19937_KEYS or position != _MT19937_KEYS or int(keys[0]) % 10:
        raise MonteCarloError("monte_carlo.seed: the run's generators were not seeded by Basilisk's Controller just "
                              "before the run was built, so the run index is not known; this Basilisk version "
                              "seeds its runs in another way (Monte Carlo plan risk R1)")
    return int(keys[0]) // 10


def _seed_words(seed: int, index: int) -> np.ndarray:
    """Four 32-bit words for run ``index`` of a batch with ``seed``: NumPy's
    ``SeedSequence`` with the batch seed as its entropy and the run index
    as its spawn key, so each run's stream is its own and independent of
    the others (NumPy's way to derive parallel streams)."""
    return np.random.SeedSequence(entropy=int(seed), spawn_key=(int(index),)).generate_state(4)


def _reseed(seed: int) -> int:
    """Reseed NumPy's legacy global generator and Python's ``random`` for
    the run Basilisk is building (:func:`basilisk_run_index`) from the
    batch ``seed`` and that run's index (:func:`_seed_words`), before the
    Controller draws the run's RNG seeds and dispersions (decision MC-20).
    Returns the run index."""
    index = basilisk_run_index()
    words = _seed_words(seed, index)
    np.random.seed(words)
    random.seed(int.from_bytes(words.astype("<u4").tobytes(), "little"))
    return index


def _case_index(seed: int | None, needed: bool) -> int | None:
    """The number of the case that Basilisk's Controller builds now, and
    the global generators reseeded with the batch ``seed``. None without a
    seed, unless ``needed``."""
    if seed is not None:
        return _reseed(seed)
    return basilisk_run_index() if needed else None


def _built_service(scenario: Scenario, index: int | None, flight_software, service_class) -> SimulationService:
    """The case's service, built and not initialized, with its flight if
    external flight software flies it; the arguments are :func:`_create_sim`'s."""
    flight = flight_software.case(scenario, index) if flight_software is not None else None
    make = flight.service if flight is not None else service_class or SimulationService
    service = make(scenario, density_scale=disperses_density(scenario), wheel_torque_bias=_wheel_biased(scenario))
    service.build_summary_level = logging.DEBUG  # one build summary per case would fill Run > Log (TR-R2-12)
    service.build(initialize=False)
    if flight is not None:
        flight.built(service)
        sim: Any = service.scSim
        sim._spacemissionstudio_flight = flight
    return service


def _create_sim(scenario: Scenario, folders: dict[str, str] | None = None, seed: int | None = None,
                designed: bool = False, flight_software=None, service_class=None):
    """Monte Carlo creation function (see module docstring for why
    ``initialize=False``). Module-level + ``functools.partial``-bound
    (never a closure) so it stays picklable for ``thread_count > 1``.
    ``folders`` (:func:`data_folders` of the process that starts the batch)
    are set first, so a worker process reads the same reference data.
    With the batch ``seed`` (``monte_carlo.seed``), the global generators
    are reseeded first (:func:`_reseed`); a case run again passes none.

    ``flight_software`` (a ``sil.batch.BatchFlightSoftware``, slice SW-24)
    flies the case with external flight software: it gives the case its
    own service, and :func:`_execute_sim` flies it. ``service_class`` is
    what makes the service instead of ``SimulationService``.
    """
    index = _case_index(seed, designed or flight_software is not None)
    apply_data_folders(folders)
    service = _built_service(scenario, index, flight_software, service_class)
    sim = service.scSim
    if service.density_scale is not None:  # the density dispersion's target (decision MC-37)
        setattr(sim, DENSITY_SCALE_ACCESSOR, (lambda module=service.density_scale: module))
    elif disperses_density(scenario):
        raise MonteCarloError("monte_carlo dispersion of the atmosphere's density_scale: this run has no atmosphere "
                              "that drag reads, so the scale would change nothing")

    for name, handle in service.spacecraft_handles.items():
        sc_object = handle.sc_object
        accessor = _accessor_name(name)
        setattr(sim, accessor, (lambda sc_object=sc_object: sc_object))
        # The coefficient dispersions write to the drag/SRP effector itself.
        for quantity, prefix in _EFFECTOR_ACCESSORS.items():
            effector = handle.drag_effector if quantity == "drag_coeff" else handle.srp_effector
            if effector is not None:
                setattr(sim, accessor.replace("get_spacecraft_", prefix, 1), (lambda effector=effector: effector))

    _attribute_accessors(sim, scenario)
    # The burn errors the Mission Sequence draws (decision MC-42); the Controller sets their seeds.
    service.burn_errors = burn_errors.from_scenario(scenario)
    for name, errors in service.burn_errors.items():
        if name not in service.spacecraft_handles:
            raise MonteCarloError(f"monte_carlo dispersion of the burns of {name!r}: no such spacecraft in the run")
        setattr(sim, _burn_accessor_name(name), (lambda errors=errors: errors))
    # The thruster dispersions' target (decision MC-45).
    for dispersion in scenario.monte_carlo.dispersions:
        if dispersion.quantity in THRUSTER_DISPERSION_QUANTITIES:
            handle = service.spacecraft_handles.get(dispersion.spacecraft)
            if handle is None or handle.thruster_effector is None:
                raise MonteCarloError(f"monte_carlo dispersion on {dispersion.spacecraft}.{dispersion.quantity}: "
                                      "this run builds no thrusters for it")
            setattr(sim, _thrusters_accessor_name(dispersion.spacecraft),
                    (lambda effector=handle.thruster_effector: effector))
        if dispersion.quantity == "propellant_mass_kg":  # decision MC-47
            handle = service.spacecraft_handles.get(dispersion.spacecraft)
            if handle is None or not handle.fuel_tank_models:
                raise MonteCarloError(f"monte_carlo dispersion on {dispersion.spacecraft}.propellant_mass_kg: this run "
                                      "builds no fuel tank for it")
            setattr(sim, _accessor_name(dispersion.spacecraft).replace("get_spacecraft_", FUEL_TANK_ACCESSOR_PREFIX, 1),
                    (lambda model=handle.fuel_tank_models[0]: model))
        if dispersion.quantity in WHEEL_DISPERSION_QUANTITIES:  # decision MC-46
            handle = service.spacecraft_handles.get(dispersion.spacecraft)
            friction = dispersion.quantity == "wheel_coulomb_friction"
            target = None if handle is None else (handle.rw_state_effector if friction else handle.wheel_torque_bias)
            if target is None:
                raise MonteCarloError(f"monte_carlo dispersion on {dispersion.spacecraft}.{dispersion.quantity}: "
                                      "this run builds no reaction wheels for it")
            prefix = WHEELS_ACCESSOR_PREFIX if friction else WHEEL_BIAS_ACCESSOR_PREFIX
            setattr(sim, _accessor_name(dispersion.spacecraft).replace("get_spacecraft_", prefix, 1),
                    (lambda target=target: target))

    sim.msgRecList = {f"{name}.scState": handle.recorder for name, handle in service.spacecraft_handles.items()}
    sim._spacemissionstudio_service = service  # stashed for _execute_sim to finish init/configure/execute
    if designed:  # the designed dispersions read their case of the design (decision MC-51)
        setattr(sim, CASE_INDEX_ATTRIBUTE, index)
    return sim


def _attribute_accessors(sim, scenario: Scenario) -> None:
    """The accessor of each module an attribute dispersion draws (decision
    MCA-3). The attribute must hold one number that is not a whole
    number: the draw writes a float, and Basilisk refuses one for an
    integer. Raises :class:`MonteCarloError` naming what is wrong."""
    from .overrides import modules_by_tag, resolve

    modules = None
    accessors: dict[str, str] = {}
    for dispersion in scenario.monte_carlo.dispersions:
        if dispersion.quantity not in ATTRIBUTE_DISPERSION_QUANTITIES:
            continue
        if modules is None:
            modules = modules_by_tag(sim)
        tag, member = dispersion.target.split(".", 1)
        where = f"monte_carlo dispersion of {dispersion.target}"
        if accessors.setdefault(_module_accessor(tag), tag) != tag:
            raise MonteCarloError(f"{where}: the modules {accessors[_module_accessor(tag)]!r} and {tag!r} differ only "
                                  "in characters that are not letters, digits or \"_\"; disperse one of them")
        if tag not in modules:
            raise MonteCarloError(f"{where}: the build makes no module {tag!r}; Run › Pipeline names its modules")
        module = modules[tag][0]
        try:
            owner, name, item = resolve(module, member)
            value = owner[item] if name is None else getattr(owner, name)
        except (AttributeError, IndexError) as error:
            raise MonteCarloError(f"{where}: {type(module).__name__} has no attribute {member!r} ({error})") from None
        if not isinstance(value, float):
            raise MonteCarloError(f"{where}: the attribute holds {value!r}; only an attribute that holds one number "
                                  "with a fraction can be dispersed")
        setattr(sim, _module_accessor(tag), (lambda module=module: module))


def _execute_sim(sim, allow_scripts: bool = False) -> None:
    """Monte Carlo execution function: finishes what ``_create_sim`` left
    undone, AFTER the Controller has applied every dispersion to ``sim``
    (see module docstring) -- the same start-up as a plain run
    (``SimulationService.initialize``: momentum dumping's primed reset),
    then the Mission Sequence when the scenario has one, as ``run`` does,
    else the set duration. Module-level (with ``allow_scripts`` bound by
    ``functools.partial``) so it pickles for ``thread_count > 1``.
    """
    service = sim._spacemissionstudio_service
    # As built, before the flight: what prepare_case compares when the case runs again (MC-19).
    sim._spacemissionstudio_data_files = data_file_hashes(getattr(service, "_data_files", {}))
    flight = getattr(sim, "_spacemissionstudio_flight", None)
    if flight is not None:  # external flight software (slice SW-24): it starts the programs, then the simulation
        result, extra, extra_units = flight.fly(service)
    else:
        service.initialize()
        result, _summary = _fly(service, allow_scripts)
        extra, extra_units = {}, {}
    values, units = _outcomes_or_none(result, service.scenario.monte_carlo.outcomes)
    sim._spacemissionstudio_outcomes = {**values, **extra}, {**units, **extra_units}
    names = pointing_budget.pointing_spacecraft(service.scenario)
    if names:  # only a batch with a pointing budget keeps the errors (PEB-D, decision PE-38)
        sim._spacemissionstudio_pointing = _pointing_or_none(result, names)


def _pointing_or_none(result, names) -> dict:
    """:func:`pointing_budget.retained_errors` of ``result``; none (logged)
    when it cannot be read: the run itself succeeded."""
    if result is None:
        return {}
    try:
        return pointing_budget.retained_errors(result, names)
    except Exception:  # noqa: BLE001 -- a series that cannot be read must not fail a run that succeeded
        _logger.exception("Monte Carlo run finished, but its attitude error series could not be read")
        return {}


def _fly(service, allow_scripts: bool = False) -> tuple:
    """(the ``ResultSet``, the Mission Sequence's ``CommandSummary`` or None)
    of an initialized service: the scenario's Mission Sequence when it has
    one, as ``run`` does, else the set duration."""
    from .mission_engine import MissionEngine

    if runs_sequence(service.scenario.mission_sequence):
        returned = MissionEngine(service.scenario, service=service, allow_scripts=allow_scripts).run()
        return returned if isinstance(returned, tuple) else (returned, None)
    return service.run(), None


# The keys of the outcomes a run retains in its custom data (RetentionPolicy).
OUTCOMES_KEY = "spacemissionstudio_outcomes"
OUTCOME_UNITS_KEY = "spacemissionstudio_outcome_units"
# ... and of its reference data files (decision MC-19).
DATA_FILES_KEY = "spacemissionstudio_data_files"
# ... and of the burn errors the Mission Sequence drew, by label (decision MC-42).
BURN_ERRORS_KEY = "spacemissionstudio_burn_errors"
# ... and of the attitude error angle of each spacecraft with a pointing budget (PEB-D, decision PE-38).
POINTING_ERRORS_KEY = "spacemissionstudio_pointing_errors"


def _burn_errors_drawn(sim) -> dict[str, float]:
    """The burn errors each spacecraft's executed burns drew in the run, by
    label (``engine.burn_errors.BurnErrors.drawn``); empty without them."""
    service = getattr(sim, "_spacemissionstudio_service", None)
    drawn: dict[str, float] = {}
    for errors in (getattr(service, "burn_errors", None) or {}).values():
        drawn.update(errors.drawn())
    return drawn


def data_file_hashes(data_files: dict) -> dict[str, dict[str, str]]:
    """The path and SHA-256 of each reference data file of a run
    (``SimulationService._data_files``, ``dependencies.file_record``), by
    kind; a file that was missing or could not be read has no SHA-256."""
    hashes: dict[str, dict[str, str]] = {}
    for kind, record in data_files.items():
        if not isinstance(record, dict):
            continue
        entry = {"path": str(record.get("path", ""))}
        if isinstance(record.get("sha256"), str):
            entry["sha256"] = record["sha256"]
        hashes[str(kind)] = entry
    return hashes


def run_outcomes(result, outcomes=()) -> tuple[dict[str, float], dict[str, str]]:
    """A run's outcomes and their units (decision MC-2): the figures of
    ``engine.run_summary.overview_figures`` by key, ``"<spacecraft>.<outcome>"``
    (``schema.scenario.MONTE_CARLO_OUTCOMES``) or ``"run_length"``. A run
    whose altitude does not vary has one figure, the altitude; it is kept
    as both the lowest and the highest altitude, so every run has the same
    keys. With ``outcomes`` (``monte_carlo.outcomes``, decision MC-48), each
    custom outcome the run can give is added under ``"<spacecraft>.<name>"``
    (``monte_carlo_results.custom_outcomes``); one it cannot give is logged."""
    from . import run_summary

    values: dict[str, float] = {}
    units: dict[str, str] = {}
    for figure in run_summary.overview_figures(result):
        owner, _, name = figure.key.rpartition(".")
        keys = [f"{owner}.lowest_altitude", f"{owner}.highest_altitude"] if name == "altitude" else [figure.key]
        for key in keys:
            values[key] = float(figure.value)
            units[key] = figure.unit
    custom, custom_units, problems = monte_carlo_results.custom_outcomes(result, outcomes)
    for problem in problems:
        _logger.warning("Monte Carlo run: %s", problem)
    values.update(custom)
    units.update(custom_units)
    return values, units


def _outcomes_or_none(result, outcomes=()) -> tuple[dict, dict]:
    """:func:`run_outcomes` of ``result``; none (logged) when it cannot be
    read: the run itself succeeded, and a requirement then counts it "not
    evaluated" rather than losing the run."""
    if result is None:
        return {}, {}
    try:
        return run_outcomes(result, outcomes)
    except Exception:  # noqa: BLE001 -- a figure that cannot be read must not fail a run that succeeded
        _logger.exception("Monte Carlo run finished, but its outcomes could not be read")
        return {}, {}


def _retained_outcomes(sim) -> dict:
    """The retention function (``RetentionPolicy.addRetentionFunction``):
    the outcomes :func:`_execute_sim` stored on ``sim``, the run's data
    files (:func:`data_file_hashes`, decision MC-19) and the burn errors it
    drew (:func:`_burn_errors_drawn`, decision MC-42). Module-level, so it
    pickles for ``thread_count > 1``."""
    values, units = getattr(sim, "_spacemissionstudio_outcomes", ({}, {}))
    files = getattr(sim, "_spacemissionstudio_data_files", {})
    retained = {OUTCOMES_KEY: dict(values), OUTCOME_UNITS_KEY: dict(units), DATA_FILES_KEY: dict(files)}
    if getattr(getattr(sim, "_spacemissionstudio_service", None), "burn_errors", None):
        # Only a batch with burn errors: the data writer makes a file of each key (MC-44).
        retained[BURN_ERRORS_KEY] = _burn_errors_drawn(sim)
    if hasattr(sim, "_spacemissionstudio_pointing"):  # only a batch with a pointing budget (as MC-44)
        retained[POINTING_ERRORS_KEY] = sim._spacemissionstudio_pointing
    return retained


def _default_retention_policy(scenario: Scenario) -> RetentionPolicy:
    policy = RetentionPolicy()
    for sc in scenario.spacecraft:
        policy.addMessageLog(f"{sc.name}.scState", ["r_BN_N", "v_BN_N"])
    policy.addRetentionFunction(_retained_outcomes)
    return policy


def _check_script_consent(scenario: Scenario, allow_scripts: bool) -> None:
    """Script blocks run only with the user's consent (SRS-S-03)."""
    blocks = script_blocks(scenario.mission_sequence)
    if blocks and not allow_scripts:
        raise MonteCarloError(
            f"{', '.join(path for path, _ in blocks)}: script_block runs unrestricted Python from the scenario "
            "file, so it runs only with your explicit consent -- check the code, then use --allow-scripts (CLI) "
            "or confirm when asked (GUI)")
    from ..schema import overrides as overrides_schema

    plugin_code = overrides_schema.consent_text(getattr(scenario, "overrides", None))
    if plugin_code and not allow_scripts:  # decision OV-13
        raise MonteCarloError(
            f"the module override(s) {plugin_code} run an installed plugin's Python in each run, so they run only "
            "with your explicit consent -- check the plugin, then use --allow-scripts (CLI) or confirm when asked "
            "(GUI)")


def _make_batch_folder(archive_dir: Path, overwrite: bool) -> None:
    """``archive_dir``, empty for a new batch: an earlier batch in it goes
    only with ``overwrite``, and a folder of anything else is refused."""
    if archive_dir.exists() and not archive_dir.is_dir():
        raise MonteCarloError(f"could not create Monte Carlo archive directory {archive_dir}: it is a file")
    state = monte_carlo_results.folder_state(archive_dir)
    if state == "other":
        raise MonteCarloError(f"{archive_dir} is not empty and holds no earlier Monte Carlo batch: choose an "
                              "empty folder")
    if state == "batch":
        if not overwrite:
            raise MonteCarloError(f"{archive_dir} holds an earlier Monte Carlo batch; choose another folder or "
                                  "replace it (--overwrite)")
        try:
            for path in monte_carlo_results.batch_files(archive_dir):
                path.unlink()
        except OSError as exc:
            raise MonteCarloError(f"could not remove the earlier batch in {archive_dir}: {exc}") from exc
    try:
        archive_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        # e.g. archive_dir already exists as a plain file, or is
        # unwritable -- without this, the raw OSError would escape
        # run_monte_carlo() as something other than MonteCarloError, so
        # cli.py's cmd_monte_carlo() (which only catches MonteCarloError)
        # would let it surface as an uncaught traceback instead of this
        # module's usual "ERROR: ..." + specific exit code convention.
        raise MonteCarloError(f"could not create Monte Carlo archive directory {archive_dir}: {exc}") from exc


def run_monte_carlo(scenario: Scenario, mc_config: MonteCarloConfig, archive_dir: str | Path,
                    allow_scripts: bool = False, overwrite: bool = False,
                    scenario_file: dict | None = None, sampling: str | None = None,
                    flight_software=None) -> list[int]:
    """Runs ``mc_config.num_runs`` dispersed executions of ``scenario`` via
    ``Basilisk.utilities.MonteCarlo.Controller``, archiving retained
    position/velocity data (JSON per-run parameter files plus the
    Controller's own pickled archive) to ``archive_dir``. Returns the list
    of FAILED run indices, exactly as ``Controller.executeSimulations()``
    does (empty list == every run succeeded).

    Afterwards it reads those run files back (:func:`collect_batch`) and
    writes the pickle-free summary of ``engine.monte_carlo_results``
    (``batch_results.npz``/``.json``) next to them, which the GUI's Monte
    Carlo tab and ``spacemissionstudio monte-carlo`` show. A failure there
    is logged and does not fail the batch. Last, it writes the batch's
    provenance, ``archive.provenance.json`` (:func:`archive_record`), with
    ``scenario_file``: the record of the file the scenario was loaded from
    (``output_provenance.scenario_file_record``), when it is that file
    unchanged.

    ``sampling`` (one of :data:`SAMPLING_DESIGNS`; by default the batch's
    own, ``mc_config.sampling``, else ``"random"``) chooses how the
    one-number uniform and normal dispersions get their values: Basilisk's
    random draws, or a Latin hypercube design of the batch's runs
    (:func:`latin_hypercube`, decision MC-51).

    ``flight_software`` (a ``sil.batch.BatchFlightSoftware``) flies every
    run with external programs in the loop (slice SW-24): the draws are
    those of the same batch without it, and each run's outcomes gain the
    loop's. A run whose program fails is a failed run.

    ``scenario`` must already be valid (``scenario.validate()`` -- this
    function does not re-validate it, since :func:`SimulationService.build`
    inside each run's creation function does, and a validation failure
    there surfaces as a per-run failure rather than an upfront one).

    Each run resolves its reference data from the folders of this process
    (:func:`data_folders`, also in a worker process; decision MC-19) and
    keeps the SHA-256 of its data files in the summary (``data_files``).

    Each run executes the scenario's Mission Sequence when it has one, as
    ``spacemissionstudio run`` does; its script blocks need
    ``allow_scripts`` (the user's consent, SRS-S-03). ``archive_dir`` must
    be empty or hold an earlier batch, which ``overwrite`` replaces: a
    reused folder must never show the previous batch as this one.
    """
    if not mc_config.enabled:
        raise MonteCarloError("monte_carlo.enabled is False -- set it True before calling run_monte_carlo()")
    if scenario.sim_settings.duration_days > SimSettings._MAX_SINGLE_RUN_DAYS:
        raise MonteCarloError(f"Monte Carlo runs at most {SimSettings._MAX_SINGLE_RUN_DAYS:g} days per run "
                              "(sim_settings.duration_days) -- shorten the run")

    if flight_software is not None and runs_sequence(scenario.mission_sequence):
        raise MonteCarloError("software-in-the-loop runs do not fly the Mission Sequence, so a batch of them cannot "
                              "either: run the batch without the flight software, or a scenario without a sequence")
    _check_script_consent(scenario, allow_scripts)
    sampling = sampling or getattr(mc_config, "sampling", "random")
    if sampling not in SAMPLING_DESIGNS:
        raise MonteCarloError(f"the sampling design must be one of {SAMPLING_DESIGNS}, got {sampling!r}")

    archive_dir = Path(archive_dir)
    _make_batch_folder(archive_dir, overwrite)
    failures = _execute_batch(scenario, mc_config, archive_dir, mc_config.num_runs, allow_scripts,
                              sampling=sampling, flight_software=flight_software)
    try:
        batch = collect_batch(scenario, archive_dir, mc_config.num_runs, failures, mc_config.seed)
        if batch.runs:
            monte_carlo_results.save(batch, archive_dir)
    except Exception:  # noqa: BLE001 -- the batch itself ran; a summary problem must not lose that
        _logger.exception("Monte Carlo batch finished, but its summary could not be written")
    record = archive_record(scenario, scenario_file, mc_config.seed, mc_config)
    record["monte_carlo_settings"]["sampling"] = sampling  # decision MC-51
    if flight_software is not None:  # only a batch with it: every other record is as before
        record["monte_carlo_settings"][monte_carlo_case.FLIGHT_SOFTWARE_KEY] = flight_software.record()
    try:
        output_provenance.write_sidecar(archive_dir / "archive", record)
    except OSError as exc:
        raise MonteCarloError(f"could not write the batch's provenance in {archive_dir}: {exc}") from exc
    return failures


class _CaseOffsetController(Controller):
    """Basilisk's Controller, numbering its cases from ``first_case``
    instead of 0 (Monte Carlo plan C3, decision MC-49). Basilisk 2.12.0
    gives each case its index in ``generateSims``; the worker seeds the
    case's generators from that index alone (``SimulationExecutor``:
    ``np.random.seed(index * 10)``, and :func:`_reseed` with a batch seed),
    and names its files ``run<index>``. So cases N to N + M - 1 run here
    draw exactly what a batch of N + M cases draws for them."""

    first_case = 0

    def generateSims(self, simNumList):  # noqa: N802 -- Basilisk's name
        return super().generateSims([int(i) + self.first_case for i in simNumList])


def _execute_batch(scenario: Scenario, mc_config: MonteCarloConfig, archive_dir: Path, count: int,
                   allow_scripts: bool, first_case: int = 0, sampling: str = "random",
                   flight_software=None) -> list[int]:
    """Run cases ``first_case`` to ``first_case + count - 1`` of the batch
    with Basilisk's Controller into ``archive_dir`` (which the Controller
    empties first). Returns the failed cases by their case number."""
    controller = _CaseOffsetController()
    controller.first_case = first_case
    controller.setSimulationFunction(functools.partial(_create_sim, scenario, data_folders(), mc_config.seed,
                                                       designed=sampling == "latin_hypercube",
                                                       flight_software=flight_software))
    controller.setExecutionFunction(functools.partial(_execute_sim, allow_scripts=allow_scripts))
    controller.setExecutionCount(count)
    controller.setShouldDisperseSeeds(True)
    threads = usable_thread_count(mc_config.thread_count)
    if threads < mc_config.thread_count:
        _logger.warning("Monte Carlo: %d processes asked for, %d used (one per CPU)", mc_config.thread_count, threads)
    controller.setThreadCount(threads)
    controller.setVerbose(mc_config.verbose)
    controller.setArchiveDir(str(archive_dir))

    for built in _built_dispersions(scenario, mc_config, sampling):
        controller.addDispersion(built)

    controller.addRetentionPolicy(_default_retention_policy(scenario))

    # The Controller forks its data writer and worker processes from this
    # one. A Basilisk simulation left uncollected here (an earlier run's,
    # in a reference cycle) would be destroyed by the garbage collector in
    # a child, where SimModel's destructor waits forever on thread state
    # copied from this process: the batch hangs. Collect it here first.
    gc.collect()
    try:
        failures = controller.executeSimulations()
    except Exception as exc:  # noqa: BLE001 -- report ANY batch-level failure with a specific message
        raise MonteCarloError(f"Monte Carlo batch execution failed: {exc}") from exc
    if not first_case:
        return list(failures)
    # Basilisk 2.12.0 reports a failed case by its loop position when it runs
    # the cases one by one, and by the case's index from a pool of processes
    # (except when the pool itself fails: then by position). Both as case numbers:
    if controller.numProcess == 1:
        return sorted({int(f) + first_case for f in failures})
    return sorted({int(f) if int(f) >= first_case else int(f) + first_case for f in failures})


# The folder, inside the batch folder, that the added cases run in: the
# Controller empties its archive folder first, so it cannot run in the
# batch folder itself. Hidden, so an interrupted addition leaves the folder
# a batch (monte_carlo_results.folder_state ignores hidden entries).
ADDING_FOLDER = ".adding-cases"
# The provenance key that lists each addition (decision MC-49).
ADDED_CASES_KEY = "added_cases"


# The name an added case's message file takes beside the batch's: Basilisk's
# data writer writes one file per message (and per key of the runs' custom
# data) for the cases of one call. The batch's own file is never read (it is
# a pickle from the folder, security analysis S-04), so the added cases keep
# their own file: <stem>.added-<first case>.data (audit 2026-12 BLD-01).
ADDED_FILE_SUFFIX = ".added-{first}.data"


def _added_name(name: str, first: int) -> str:
    """The name of the message file ``name`` of the cases from ``first`` on."""
    return name.removesuffix(".data") + ADDED_FILE_SUFFIX.format(first=first)


def _received_summary(archive_dir: Path, first: int) -> monte_carlo_results.MonteCarloBatch:
    """The batch's pickle-free summary (:func:`monte_carlo_results.load`), the
    only source of its cases when cases are added (audit 2026-12 BLD-01).
    Refused when there is none, when it is not an orbit batch, or when its
    cases are not cases 0 to ``first`` - 1 of the provenance."""
    try:
        batch = monte_carlo_results.load(archive_dir)
    except monte_carlo_results.MonteCarloResultsError as exc:
        raise AddCasesRefused(f"cases can be added only to a batch with its summary ({exc}); run the batch again "
                              "with this version") from exc
    if batch.kind != "orbit":
        raise AddCasesRefused(f"the batch in {archive_dir} is a {batch.kind} batch: cases can be added only to an "
                              "orbit batch")
    if sorted([*batch.runs, *batch.failed]) != list(range(first)):
        raise AddCasesRefused(f"the summary in {archive_dir} does not hold cases 0 to {first - 1}, which its "
                              "provenance records: run the batch again")
    return batch


def _padded(rows: list, count: int, other: list) -> list:
    """``rows``, or ``count`` empty rows when it is empty and ``other`` is not:
    an optional per-run list of the summary is all or nothing."""
    return rows or ([{} for _ in range(count)] if other else [])


def _joined(old: monte_carlo_results.MonteCarloBatch,
            new: monte_carlo_results.MonteCarloBatch) -> monte_carlo_results.MonteCarloBatch:
    """The batch of ``old``'s cases (its summary) and ``new``'s (the added
    cases, collected on ``old``'s time grid). Their common samples are kept:
    all of them, unless one side's runs ended early. The batch-wide settings
    (statistics, requirements, seed) are ``new``'s, from the scenario, as a
    batch of all the cases would have them."""
    if not old.runs:
        return dataclasses.replace(new, failed=sorted({*old.failed, *new.failed}),
                                   failed_drawn={**old.failed_drawn, **new.failed_drawn})
    if not new.runs:
        return dataclasses.replace(old, failed=sorted({*old.failed, *new.failed}),
                                   failed_drawn={**old.failed_drawn, **new.failed_drawn},
                                   requirements=new.requirements, probability_bound=new.probability_bound,
                                   seed=new.seed, spread_statistic=new.spread_statistic,
                                   sensitivity_measure=new.sensitivity_measure,
                                   percentile_method=new.percentile_method, percentiles=new.percentiles)
    keep_old = np.isin(old.time_s, new.time_s)
    keep_new = np.isin(new.time_s, old.time_s)
    old_count, new_count = len(old.runs), len(new.runs)
    return dataclasses.replace(
        new, time_s=old.time_s[keep_old], runs=[*old.runs, *new.runs], failed=sorted({*old.failed, *new.failed}),
        positions={name: np.concatenate([old.positions[name][:, keep_old], new.positions[name][:, keep_new]])
                   for name in new.positions},
        velocities={name: np.concatenate([old.velocities[name][:, keep_old], new.velocities[name][:, keep_new]])
                    for name in new.velocities},
        drawn=[*old.drawn, *new.drawn],
        outcomes=[*_padded(old.outcomes, old_count, new.outcomes), *_padded(new.outcomes, new_count, old.outcomes)],
        outcome_units={**old.outcome_units, **new.outcome_units},
        failed_drawn={**old.failed_drawn, **new.failed_drawn},
        data_files=[*_padded(old.data_files, old_count, new.data_files),
                    *_padded(new.data_files, new_count, old.data_files)],
        **_joined_pointing(old, new))


def _joined_pointing(old: monte_carlo_results.MonteCarloBatch, new: monte_carlo_results.MonteCarloBatch) -> dict:
    """The pointing errors of ``old``'s runs, then ``new``'s, on their common
    times (``new`` was collected on ``old``'s, :func:`collect_batch`); a
    side without a spacecraft's errors has rows of NaN (PE-38)."""
    times, errors, series = {}, {}, {}
    for name in dict.fromkeys([*old.pointing_errors_rad, *new.pointing_errors_rad]):
        if name in old.pointing_errors_rad and name in new.pointing_errors_rad:
            axis = old.pointing_time_s[name][_on_grid(old.pointing_time_s[name], new.pointing_time_s[name])]
            parts = [side.pointing_errors_rad[name][:, _on_grid(side.pointing_time_s[name], axis)]
                     for side in (old, new)]
        else:
            side = old if name in old.pointing_errors_rad else new
            axis = side.pointing_time_s[name]
            blank = np.full((len((new if side is old else old).runs), axis.size), np.nan)
            parts = [side.pointing_errors_rad[name], blank] if side is old else [blank, side.pointing_errors_rad[name]]
        times[name], errors[name] = axis, np.concatenate(parts)
        series[name] = new.pointing_series.get(name) or old.pointing_series.get(name, "")
    return {"pointing_time_s": times, "pointing_errors_rad": errors, "pointing_series": series}


def batch_case_count(archive_dir: str | Path) -> int:
    """How many cases the batch in ``archive_dir`` has: the number of runs
    its provenance records (``monte_carlo_settings``). Raises
    :class:`MonteCarloError` when the folder holds no batch with one."""
    archive_dir = Path(archive_dir)
    sidecar = archive_dir / "archive.provenance.json"
    if monte_carlo_results.folder_state(archive_dir) != "batch" or not sidecar.is_file():
        raise MonteCarloError(f"{archive_dir} holds no Monte Carlo batch of this version to add cases to")
    try:
        record = json.loads(sidecar.read_text(encoding="utf-8"))
        return int(record["monte_carlo_settings"]["num_runs"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise MonteCarloError(f"could not read the number of cases from {sidecar}: {exc}") from exc


def _check_addable(record: dict, scenario: Scenario, archive_dir: Path) -> None:
    """Refuses a batch whose own ``record`` says that its cases could not
    be those of one bigger batch."""
    if (record.get("monte_carlo_settings") or {}).get("sampling", "random") != "random":
        raise MonteCarloError(f"the batch in {archive_dir} has a Latin hypercube design of its own number of runs: "
                              "a case added would fall outside its strata; run a new batch with more runs")
    if record.get("scenario_sha256") != output_provenance.scenario_sha256(scenario):
        raise AddCasesRefused(f"the batch in {archive_dir} was run from another scenario, or from this one before "
                              "a change: cases can be added only to a batch of the scenario as it is")
    if monte_carlo_case.batch_flight_software(archive_dir):
        raise AddCasesRefused(monte_carlo_case.NO_ADDED_FLIGHTS)


def add_cases(scenario: Scenario, archive_dir: str | Path, count: int, allow_scripts: bool = False,
              scenario_file: dict | None = None, thread_count: int | None = None) -> list[int]:
    """Add ``count`` cases to the batch of ``scenario`` in ``archive_dir``
    (Monte Carlo plan C3, decision MC-49): cases N to N + ``count`` - 1,
    where N is the batch's number of cases. Each draws what a batch of
    N + ``count`` cases draws for it (:class:`_CaseOffsetController`), so
    the bigger batch is the same as one run in one go, its seed (or
    Basilisk's own seeding) included.

    The batch must be of this scenario, unchanged: its provenance's
    ``scenario_sha256`` is the scenario's. The cases run in
    :data:`ADDING_FOLDER`; their run files move into the batch folder, and
    each of their message files goes beside the batch's under its own name
    (:data:`ADDED_FILE_SUFFIX`). The summary and provenance are written
    again for N + ``count`` cases. The provenance lists each addition
    (:data:`ADDED_CASES_KEY`) with its message files. Returns the failed
    cases of the whole batch. When the added cases cannot be read for the
    summary, or cannot be moved into the batch, :class:`MonteCarloError`
    says so and the batch stays as it was: its summary and provenance
    always count the same cases (audit 2026-12 BLD-01 review).
    :class:`AddCasesRefused` is raised, before anything runs, for a batch
    that cannot take cases.

    A batch folder is often someone else's, handed over with its scenario,
    so its hash matches. Its files are pickles that could run code, so none
    of them is loaded (security analysis S-04, audit 2026-12 BLD-01): the
    batch's cases come from its pickle-free summary only, which must hold
    cases 0 to N - 1 (:func:`_received_summary`), and only the files this
    call's Controller wrote are unpickled (:func:`collect_batch` on
    :data:`ADDING_FOLDER`).
    """
    if not (isinstance(count, int) and count >= 1):
        raise MonteCarloError(f"the number of cases to add must be at least 1, got {count!r}")
    archive_dir = Path(archive_dir)
    first = batch_case_count(archive_dir)
    if first + count > MAX_MONTE_CARLO_RUNS:
        raise AddCasesRefused(f"the batch would have {first + count} cases; at most {MAX_MONTE_CARLO_RUNS} are "
                              "allowed")
    record = json.loads((archive_dir / "archive.provenance.json").read_text(encoding="utf-8"))
    _check_addable(record, scenario, archive_dir)
    _check_script_consent(scenario, allow_scripts)
    mc_config = dataclasses.replace(scenario.monte_carlo, num_runs=first + count,
                                    thread_count=thread_count or scenario.monte_carlo.thread_count)
    received = _received_summary(archive_dir, first)
    adding = archive_dir / ADDING_FOLDER
    try:
        if adding.is_symlink() or adding.is_file():
            adding.unlink()
        elif adding.exists():
            shutil.rmtree(adding)
        new_failed = _execute_batch(scenario, mc_config, adding, count, allow_scripts, first_case=first)
    except OSError as exc:
        shutil.rmtree(adding, ignore_errors=True)
        raise MonteCarloError(f"could not add the cases to {archive_dir}: {exc}") from exc
    # The summary is the only source of the batch's cases for a later addition (S-04), so it and the
    # provenance must count the same cases: when the added cases cannot be read and joined to it, the
    # batch stays as it was (audit 2026-12 BLD-01 review).
    try:  # read now, while the files are only this call's (S-04)
        added = collect_batch(scenario, adding, first + count, new_failed, mc_config.seed, first_case=first,
                              grid_s=received.time_s if received.runs else None,
                              pointing_grid=received.pointing_time_s or None)
        batch = _joined(received, added)
    except Exception as exc:  # noqa: BLE001 -- any reading problem leaves the batch as it was
        _logger.exception("Monte Carlo cases ran, but they could not be read for the summary")
        shutil.rmtree(adding, ignore_errors=True)
        raise MonteCarloError(f"the {count} added case(s) ran but could not be read for the batch's summary "
                              f"({exc}); the batch in {archive_dir} is unchanged") from exc
    moved = []
    try:
        message_files = []
        for path in sorted(adding.iterdir()):
            if path.name == "MonteCarlo.data" or not path.is_file():
                continue  # the batch keeps its own archived Controller
            if re.fullmatch(r"run\d+\.(data|json)", path.name):
                target = archive_dir / path.name
            elif path.suffix == ".data":
                message_files.append(_added_name(path.name, first))
                target = archive_dir / message_files[-1]
            else:
                continue
            path.replace(target)
            moved.append(target)
        shutil.rmtree(adding, ignore_errors=True)
        if batch.runs:
            monte_carlo_results.save(batch, archive_dir)
    except OSError as exc:
        for target in moved:
            target.unlink(missing_ok=True)
        shutil.rmtree(adding, ignore_errors=True)
        with contextlib.suppress(OSError):
            monte_carlo_results.save(received, archive_dir)  # the batch's own summary, as it was
        raise MonteCarloError(f"could not add the cases to {archive_dir}: {exc}") from exc
    failures = sorted(set(received.failed) | set(new_failed))
    new_record = archive_record(scenario, scenario_file, mc_config.seed, mc_config)
    new_record["monte_carlo_settings"]["sampling"] = "random"
    new_record[ADDED_CASES_KEY] = [*record.get(ADDED_CASES_KEY, []),
                                   {"first_case": first, "count": count, "added_utc": new_record["created_utc"],
                                    "message_files": message_files}]
    new_record["created_utc"] = record.get("created_utc", new_record["created_utc"])
    try:
        output_provenance.write_sidecar(archive_dir / "archive", new_record)
    except OSError as exc:
        raise MonteCarloError(f"could not write the batch's provenance in {archive_dir}: {exc}") from exc
    return failures


ARCHIVE_SEEDS_NOTE = ("each run's own: Basilisk's Monte Carlo Controller draws them (setShouldDisperseSeeds) and "
                      "writes them to that run's run<N>.json")
# ... and with a batch seed (decision MC-20).
ARCHIVE_SEEDED_NOTE = ("each run's own: Basilisk's Monte Carlo Controller draws them (setShouldDisperseSeeds) and "
                       "writes them to that run's run<N>.json, after the batch seed (monte_carlo_seed) and the run "
                       "index reseeded the run's generators")


# Keys of the nominal run's record left out of a batch's: the versions and
# hash already at its top, and what only a run that was flown has (its
# start time, its seeds; a batch's are each run's own).
_NOT_NOMINAL = {"spacemissionstudio_version", "basilisk_version", "qualified_basilisk_version",
                "basilisk_qualified", "dependency_versions", "scenario_sha256", "scenario_file",
                "scenario_file_sha256", "scenario_file_migrations", "run_started_utc", "rng_seed", "rng_seed_note",
                "rng_seeds"}


# The settings a batch can take from somewhere other than its scenario (the command line's --runs and
# --processes, Monte Carlo plan B7): each is recorded with both values when it differs.
OVERRIDABLE_SETTINGS = ("num_runs", "thread_count")


def batch_settings(scenario: Scenario, mc_config: MonteCarloConfig) -> dict:
    """What a batch ran with (``archive.provenance.json``
    ``monte_carlo_settings``, decision MC-33): the runs and processes asked
    for, the processes used (one per CPU at most), the batch seed, the
    dispersions as the scenario file writes them, and ``overrides``: each
    of :data:`OVERRIDABLE_SETTINGS` whose value is not the scenario's, as
    ``{"scenario": ..., "batch": ...}`` (empty when none is)."""
    return {"num_runs": mc_config.num_runs, "thread_count": mc_config.thread_count,
            "processes_used": usable_thread_count(mc_config.thread_count), "seed": mc_config.seed,
            "dispersions": [dataclasses.asdict(dispersion) for dispersion in mc_config.dispersions],
            "overrides": {key: {"scenario": getattr(scenario.monte_carlo, key), "batch": getattr(mc_config, key)}
                          for key in OVERRIDABLE_SETTINGS
                          if getattr(scenario.monte_carlo, key) != getattr(mc_config, key)}}


def archive_record(scenario: Scenario, scenario_file: dict | None = None, seed: int | None = None,
                   mc_config: MonteCarloConfig | None = None) -> dict:
    """The provenance of a batch of ``scenario`` (transparency audit,
    Phase 2g): the tool and Basilisk versions, the scenario's hash (its
    dispersions included), the file it came from (``scenario_file``: its
    name, the SHA-256 of its bytes and what loading it changed, else empty)
    and the time; and as
    ``nominal_run`` what every run shares, from the record a run of it
    would carry (:meth:`.SimulationService.nominal_provenance`: integrator,
    tolerances, task rates, central body, frames, time system, data files).
    The seeds are each run's own: see :data:`ARCHIVE_SEEDS_NOTE`; the batch
    seed is ``monte_carlo_seed`` (None: Basilisk's own seeding, decision
    MC-20). As ``monte_carlo_settings``, what the batch ran with
    (:func:`batch_settings` of ``mc_config``, by default the scenario's own
    settings). As
    ``models``, the models in effect for the batch's results
    (``config.models``: the spread's statistic).

    Built after the batch, never before it: the Controller forks its
    workers from this process, where a Basilisk simulation left over can
    hang them (see :func:`run_monte_carlo`). A nominal build that fails is
    recorded as its error."""
    record = dict(output_provenance.scenario_record(scenario), scenario_file="", scenario_file_sha256="",
                  scenario_file_migrations=[])
    record.update(scenario_file or {})
    try:
        nominal = SimulationService(scenario).nominal_provenance().to_dict()
    except Exception as exc:  # noqa: BLE001 -- the batch ran; its record says what could not be built
        _logger.exception("Monte Carlo batch finished, but its nominal run could not be built for the provenance")
        nominal = {"error": f"{type(exc).__name__}: {exc}"}
    record["nominal_run"] = {key: value for key, value in nominal.items() if key not in _NOT_NOMINAL}
    record["rng_seeds"] = ARCHIVE_SEEDS_NOTE if seed is None else ARCHIVE_SEEDED_NOTE
    record["monte_carlo_seed"] = seed
    record["monte_carlo_settings"] = batch_settings(scenario, scenario.monte_carlo if mc_config is None else mc_config)
    record["models"] = models.records(scenario, "monte_carlo")
    return record


# Readable labels for the drawn values of each dispersed quantity, by the
# last part of the Controller's parameter name (see _QUANTITY_PATHS).
_ELEMENT_LABELS = {
    "semi_major_axis_km": "semi-major axis [km]",
    "eccentricity": "eccentricity [-]",
    "inclination_deg": "inclination [deg]",
    "raan_deg": "RAAN [deg]",
    "arg_periapsis_deg": "argument of periapsis [deg]",
    "true_anomaly_deg": "true anomaly [deg]",
}


def _elements_deg(oe) -> dict[str, float]:
    """Basilisk ``ClassicElements`` in the element_spread keys' units."""
    return {"semi_major_axis_km": oe.a / 1e3, "eccentricity": oe.e,
            "inclination_deg": math.degrees(oe.i), "raan_deg": math.degrees(oe.Omega),
            "arg_periapsis_deg": math.degrees(oe.omega), "true_anomaly_deg": math.degrees(oe.f)}


def _drawn_values(params: dict[str, str], scenario: Scenario, mu: float) -> dict[str, float]:
    """One run's drawn values (``runN.json``: Controller parameter name ->
    value as text), keyed by readable labels."""
    by_accessor = {_accessor_name(sc.name): sc for sc in scenario.spacecraft}
    spread_keys = {d.spacecraft: list(d.element_spread or {}) for d in scenario.monte_carlo.dispersions
                   if d.quantity == "orbit_elements"}
    # The draws of no spacecraft: the atmosphere's density scale (decision MC-37) and each module
    # attribute, named by its target in Basilisk's unit (decision MCA-3).
    named = {DENSITY_SCALE_PATH: DENSITY_SCALE_LABEL,
             **{attribute_path(d.target): d.target for d in scenario.monte_carlo.dispersions
                if d.quantity in ATTRIBUTE_DISPERSION_QUANTITIES}}
    drawn: dict[str, float] = {}
    for key, text in params.items():
        if key in named:
            drawn[named[key]] = float(json.loads(text))
            continue
        accessor, _, path = key.partition("().")
        wheel_prefix = next((p for p in (WHEEL_BIAS_ACCESSOR_PREFIX, WHEELS_ACCESSOR_PREFIX)
                             if accessor.startswith(p)), None)
        if wheel_prefix is not None:
            sc = by_accessor.get(accessor.replace(wheel_prefix, "get_spacecraft_", 1))
            match = re.match(r"(?:ReactionWheelData|wheels)\[(\d+)\]\.", path)
            wheels = _wheels_of(sc) if sc is not None else []
            if match is not None and int(match.group(1)) < len(wheels):
                what = "torque bias" if wheel_prefix == WHEEL_BIAS_ACCESSOR_PREFIX else "Coulomb friction"
                drawn[f"{sc.name} wheel {wheels[int(match.group(1))].name} {what} [N*m]"] = float(json.loads(text))
            continue
        if accessor.startswith(FUEL_TANK_ACCESSOR_PREFIX):
            sc = by_accessor.get(accessor.replace(FUEL_TANK_ACCESSOR_PREFIX, "get_spacecraft_", 1))
            if sc is not None:
                drawn[f"{sc.name} propellant mass [kg]"] = float(json.loads(text))
            continue
        if accessor.startswith(THRUSTERS_ACCESSOR_PREFIX):
            sc = by_accessor.get(accessor.replace(THRUSTERS_ACCESSOR_PREFIX, "get_spacecraft_", 1))
            if sc is not None:
                drawn.update(_thruster_drawn(sc, path, np.asarray(json.loads(text), dtype=float)))
            continue
        for prefix in _EFFECTOR_ACCESSORS.values():
            if accessor.startswith(prefix):
                accessor = accessor.replace(prefix, "get_spacecraft_", 1)
        sc = by_accessor.get(accessor)
        if sc is None:
            continue  # e.g. the RNG seeds
        value = np.asarray(json.loads(text), dtype=float)
        if path == "hub.mHub":
            drawn[f"{sc.name} dry mass [kg]"] = float(value) - _propellant_offset_kg(sc)
        elif path == "coreParams.dragCoeff":
            drawn[f"{sc.name} drag coefficient [-]"] = float(value)
        elif path == "coefficientReflection":
            drawn[f"{sc.name} SRP coefficient [-]"] = float(value)
        elif path == "hub.IHubPntBc_B":
            for axis, inertia in zip(("xx", "yy", "zz"), np.diag(value.reshape(3, 3))):
                drawn[f"{sc.name} I{axis} [kg m^2]"] = float(inertia)
        elif path == "hub.omega_BN_BInit":
            for axis, rate in zip("xyz", value.ravel()):
                drawn[f"{sc.name} rate {axis} [deg/s]"] = math.degrees(float(rate))
        elif path == "hub.r_BcB_B":
            for axis, offset in zip("xyz", value.ravel()):
                drawn[f"{sc.name} centre of mass {axis} [m]"] = float(offset)
        elif path == "hub.sigma_BNInit":
            for index, component in enumerate(value.ravel(), start=1):
                drawn[f"{sc.name} attitude MRP {index} [-]"] = float(component)
        elif path == "hub.r_CN_NInit":
            velocity = params.get(key.replace("r_CN_NInit", "v_CN_NInit"))
            if velocity is None:
                continue
            elements = _elements_deg(orbitalMotion.rv2elem(mu, *_to_element_frame(
                scenario, sc, value.ravel(), np.asarray(json.loads(velocity), dtype=float).ravel())))
            nominal = _elements_deg(nominal_elements(scenario, sc))
            for element in spread_keys.get(sc.name) or list(elements):
                drawn_value = elements[element]
                if element.endswith("_deg"):  # within 180 deg of the nominal, so 0 +/- 0.1 is not 359.9
                    drawn_value = nominal[element] + (drawn_value - nominal[element] + 180.0) % 360.0 - 180.0
                drawn[f"{sc.name} {_ELEMENT_LABELS[element]}"] = float(drawn_value)
    return drawn


_THRUSTER_PATH = re.compile(r"thrusterData\[(\d+)\]\.(MaxThrust|thrDir_B)$")


def _thruster_drawn(sc, path: str, value: np.ndarray) -> dict[str, float]:
    """The drawn value of one thruster (decision MC-45): its force error [%]
    from the drawn ``MaxThrust``, or its misalignment [deg], the angle
    between the drawn and the nominal direction."""
    match = _THRUSTER_PATH.match(path)
    thrusters = _thrusters_of(sc)
    if match is None or int(match.group(1)) >= len(thrusters):
        return {}
    thruster = thrusters[int(match.group(1))]
    if match.group(2) == "MaxThrust":
        nominal = float(thruster.params["MaxThrust"])  # [N]
        return {f"{sc.name} thruster {thruster.name} force error [%]": (float(value) / nominal - 1.0) * 100.0}
    nominal_b = np.asarray(thruster.params["tHat_B"], dtype=float)
    cosine = float(np.dot(value.ravel(), nominal_b) / np.linalg.norm(value) / np.linalg.norm(nominal_b))
    return {f"{sc.name} thruster {thruster.name} misalignment [deg]": math.degrees(math.acos(min(1.0, cosine)))}


def _run_params(archive_dir: Path, run: int) -> dict:
    """A run's ``run<N>.json`` (JSON, written by the Controller before the
    run starts: its draws and seeds), or {} when it has none or cannot be read."""
    path = archive_dir / f"run{run}.json"
    try:
        params = json.loads(path.read_text()) if path.is_file() else {}
    except (OSError, ValueError):
        return {}
    return params if isinstance(params, dict) else {}


def unpickle_allowed(path: Path) -> bool:
    """Whether :func:`collect_batch` may unpickle the run file ``path``
    (audit 2026-12 BLD-01, decision AR-7): a regular file, not a link, owned
    by this account and not writable by every account. Basilisk's data
    writer, run by this account, writes exactly such files; a file another
    account put or swapped into a shared batch folder while the batch ran is
    owned by that account and is refused. Windows has no POSIX owner, so
    there only the link check applies (security analysis S-04 residual)."""
    try:
        info = path.lstat()
    except OSError:
        return False
    if not stat.S_ISREG(info.st_mode):
        return False
    if os.name != "posix":
        return True
    return info.st_uid == os.getuid() and not info.st_mode & stat.S_IWOTH


def collect_batch(scenario: Scenario, archive_dir: str | Path, num_runs: int,
                  failures: list[int], seed: int | None = None, first_case: int = 0,
                  grid_s: np.ndarray | None = None,
                  pointing_grid: dict | None = None) -> monte_carlo_results.MonteCarloBatch:
    """Every successful run's retained position and velocity, on a shared,
    strided time grid, the values it drew and its outcomes (:func:`run_outcomes`)
    -- read back from the files the calling :func:`run_monte_carlo` or
    :func:`add_cases` has just had the Controller write into ``archive_dir``.
    Only ever called on that call's own output: the run files are pickles
    (security analysis S-04), and one that :func:`unpickle_allowed` refuses
    counts as not finished. Each such run also keeps its data files
    (:func:`data_file_hashes`, decision MC-19).

    It reads cases ``first_case`` to ``num_runs`` - 1. With ``grid_s`` (the
    time grid of a batch's summary, in s), it keeps the samples at those
    times instead of its own stride, so that the runs join that summary's
    (:func:`add_cases`, audit 2026-12 BLD-01); ``pointing_grid`` does the
    same for the pointing errors (PEB-D, decision PE-38).

    A run that did not finish is failed; what it drew is kept from its
    ``run<N>.json`` (JSON, never a pickle) as ``failed_drawn`` (Monte Carlo
    plan A4). The batch keeps the scenario's requirements (A2), the models
    of its statistics and its ``seed`` (B1)."""
    archive_dir = Path(archive_dir)
    mu = _central_body_mu(scenario)
    names = [sc.name for sc in scenario.spacecraft]
    runs, raw, drawn, outcomes, units, data_files, pointing = [], [], [], [], {}, [], []
    for run in range(first_case, num_runs):
        data_path = archive_dir / f"run{run}.data"
        if run in failures or not data_path.is_file():
            continue
        if not unpickle_allowed(data_path):
            _logger.warning("Monte Carlo case %d: %s was not written by this account or others may change it, "
                            "so it is not read and the case counts as not finished", run, data_path.name)
            continue
        try:
            with gzip.open(data_path) as handle:
                retained = pickle.load(handle)  # noqa: S301 -- written by this call (see docstring)
            messages = retained["messages"]
        except (OSError, EOFError, pickle.UnpicklingError, KeyError):
            continue  # cut short by a cancelled batch (audit G3): counted as not finished
        raw.append({name: (np.asarray(messages[f"{name}.scState.r_BN_N"], dtype=float),
                           np.asarray(messages[f"{name}.scState.v_BN_N"], dtype=float)) for name in names})
        custom = retained.get("custom") or {}
        drawn.append({**_drawn_values(_run_params(archive_dir, run), scenario, mu),
                      **{str(key): float(value) for key, value in (custom.get(BURN_ERRORS_KEY) or {}).items()}})
        outcomes.append({str(key): float(value) for key, value in (custom.get(OUTCOMES_KEY) or {}).items()})
        units.update({str(key): str(unit) for key, unit in (custom.get(OUTCOME_UNITS_KEY) or {}).items()})
        data_files.append(data_file_hashes(custom.get(DATA_FILES_KEY) or {}))
        pointing.append(custom.get(POINTING_ERRORS_KEY) or {})
        runs.append(run)
    failed = sorted(set(failures) | {run for run in range(first_case, num_runs) if run not in runs})
    failed_drawn = {run: _drawn_values(_run_params(archive_dir, run), scenario, mu) for run in failed}
    statistic = registry.value(monte_carlo_results.SPREAD_CHOICE, scenario)
    extra = {"outcomes": outcomes if any(outcomes) else [], "outcome_units": units, "failed_drawn": failed_drawn,
             "data_files": data_files if any(data_files) else [],
             "requirements": [dataclasses.asdict(r) for r in scenario.monte_carlo.requirements],
             "probability_bound": registry.value(monte_carlo_results.BOUND_CHOICE, scenario), "seed": seed,
             **monte_carlo_statistics.choices(scenario)}
    if not runs:
        return monte_carlo_results.MonteCarloBatch(scenario.name, scenario.gravity.central_body, np.zeros(0),
                                                   [], failed, {}, {}, [], scenario.epoch_utc, statistic, **extra)
    samples = min(rv[0].shape[0] for run_data in raw for rv in run_data.values())
    if grid_s is None:
        rows = slice(0, samples, monte_carlo_results.stride_for(samples))
    else:  # the samples at the summary's times (Basilisk records whole nanoseconds, so they compare exactly)
        rows = np.flatnonzero(np.isin(raw[0][names[0]][0][:samples, 0] / 1e9, grid_s))
    time_s = raw[0][names[0]][0][rows, 0] / 1e9  # [s] Basilisk records nanoseconds
    positions = {name: np.stack([run_data[name][0][rows, 1:4] for run_data in raw]) for name in names}
    velocities = {name: np.stack([run_data[name][1][rows, 1:4] for run_data in raw]) for name in names}
    extra.update(_pointing_errors(pointing, pointing_grid))
    return monte_carlo_results.MonteCarloBatch(scenario.name, scenario.gravity.central_body, time_s, runs,
                                               failed, positions, velocities, drawn, scenario.epoch_utc, statistic,
                                               **extra)


def _on_grid(times: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """The indices of ``times`` [s] that are on ``grid`` [s], to the microsecond."""
    return np.flatnonzero(np.isin(np.round(np.asarray(times, dtype=float) * 1e6), np.round(grid * 1e6)))


def _pointing_errors(retained: list, grid: dict | None = None) -> dict:
    """The batch's pointing error fields (PEB-D, decision PE-38) from each
    run's retained errors (``pointing_budget.retained_errors``): per
    spacecraft, the first run's times cut to the shortest run (or, with
    ``grid``, a summary's own times, so added cases join it), each run's
    angle on them, NaN for a run without the series."""
    names = list(dict.fromkeys(name for row in retained for name in row))
    times, errors, series = {}, {}, {}
    for name in names:
        rows = [row.get(name) for row in retained]
        found = [row for row in rows if row and len(row.get("time_s", ()))]
        if not found:
            continue
        if grid is not None and name in grid:
            axis = np.asarray(grid[name], dtype=float)
        else:
            length = min(len(row["time_s"]) for row in found)
            axis = np.asarray(found[0]["time_s"][:length], dtype=float)
        table = np.full((len(rows), axis.size), np.nan)
        for k, row in enumerate(rows):
            if not row:
                continue
            at = _on_grid(axis, np.asarray(row["time_s"], dtype=float))
            values = np.asarray(row["error_rad"], dtype=float)[_on_grid(row["time_s"], axis)]
            if values.size == at.size:
                table[k, at] = values
        times[name], errors[name], series[name] = axis, table, str(found[0].get("series", ""))
    return {"pointing_time_s": times, "pointing_errors_rad": errors, "pointing_series": series} if times else {}


# -- One case again (Monte Carlo plan A3) -------------------------------------


class MonteCarloCaseRefused(MonteCarloError):
    """A case is not run again: the scenario changed since the batch, the
    folder has no record of the batch's scenario, the batch has no such
    case, or a reference data file is not the one the case used in the
    batch. The message says why and what to do."""


# The record of the batch a case run comes from (RunProvenance.rng_seed_note).
CASE_SEEDS_NOTE = ("a Monte Carlo case run again: every model's RNGSeed is the case's own, from the batch's "
                   "run<N>.json (monte_carlo_case.rng_seeds)")


def case_parameters(scenario: Scenario, archive_dir: str | Path, case: int) -> tuple[dict, dict]:
    """(the entries of ``run<case>.json`` in the file's order, the record of the
    case for the run's provenance, ``monte_carlo_case``): the batch folder,
    the case number, the batch's scenario hash, the case's RNG seeds and,
    when the batch had one, its seed (``batch_seed``).

    Refused (:class:`MonteCarloCaseRefused`) when the scenario's SHA-256
    differs from the one the batch recorded (decision MC-17, the owner's
    answer to Q3), naming both hashes and what to do; when the batch has
    no such case; or when its file is missing or cannot be read."""
    archive_dir = Path(archive_dir)
    found = monte_carlo_case.read_case(scenario, archive_dir, case)  # the window's check too
    if isinstance(found, str):
        raise MonteCarloCaseRefused(found)
    params, batch_digest = found
    seeds = {}
    for name, value in params.items():
        if name.endswith(".RNGSeed"):
            try:
                seeds[name] = int(value)
            except (TypeError, ValueError):
                seeds[name] = str(value)
    record = {"archive_dir": str(archive_dir.resolve()), "case": case, "scenario_sha256": batch_digest,
              "rng_seeds": seeds}
    seed = monte_carlo_case.batch_seed(archive_dir)
    if seed is not None:  # written only when the batch had one (decision MC-20)
        record["batch_seed"] = seed
    return params, record


# What a changed data file of each kind is called in a refusal, and the
# usual cause (decision MC-19). A kind "<prefix>:<file>" names its file.
_DATA_FILE_KINDS = {
    "space_weather": ("the space weather", "a newer download, or another file"),
    "space_weather_forecast": ("the space-weather forecast (MSFC)", "another prediction table"),
    "earth_orientation": ("the Earth orientation file", "Earth orientation files installed, updated or removed"),
    "spice": ("the SPICE kernel", "another support-data download"),
    "gravity_field": ("the gravity field", "another support-data download"),
    "magnetic_field": ("the magnetic field model", "another support-data download"),
    "atmosphere_table": ("the atmosphere table", "another support-data download"),
    "albedo_map": ("the albedo map", "another support-data download"),
    "shape_model": ("the shape model", "another file"),
    "itu_p676_part1": ("ITU-R P.676-13 Part 1", "another file installed"),
}


def _data_file_label(kind: str) -> tuple[str, str]:
    """(what the file of ``kind`` is called, its usual cause of change)."""
    prefix, _, name = kind.partition(":")
    label, cause = _DATA_FILE_KINDS.get(prefix, (f"the data file {prefix!r}", "another file"))
    return (f"{label} {name}" if name else label), cause


def data_file_refusal(batch_files: dict, files_now: dict, archive_dir, case: int) -> str:
    """Why ``case`` cannot run again with the data files ``files_now`` (by
    kind, :func:`data_file_hashes`) when the batch's case used
    ``batch_files``, or "" when each file has the SHA-256 it had in the
    batch. A file used now and not then, or then and not now, or missing
    now, is refused as well: the case would fly with other data."""
    changes = []
    for kind in sorted(set(batch_files) | set(files_now)):
        then, now = batch_files.get(kind), files_now.get(kind)
        then_hash = (then or {}).get("sha256")
        now_hash = (now or {}).get("sha256")
        if then is not None and now is not None and then_hash == now_hash:
            continue
        label, cause = _data_file_label(kind)
        if then is None:
            changes.append(f"{label} is used now (SHA-256 {now_hash}) and was not used in the batch ({cause})")
        elif now is None:
            changes.append(f"{label} is not used now and was used in the batch (SHA-256 {then_hash}; {cause})")
        elif now_hash is None:
            changes.append(f"{label} is missing now ({now.get('path', '')}; SHA-256 {then_hash} at the batch)")
        else:
            changes.append(f"{label} changed since the batch ({cause}): SHA-256 {now_hash} now, {then_hash} at "
                           "the batch")
    if not changes:
        return ""
    return (f"Case {case} was not run again: {'; '.join(changes)}. With other reference data the case would not "
            f"be the case of the batch in {archive_dir}. To run it again, use the batch's data files (put them back, "
            "or roll back the download in Reference data), or run the batch again.")


def prepare_case(scenario: Scenario, archive_dir: str | Path, case: int, debug=None, service_class=None):
    """(an initialized ``SimulationService`` of ``case``, the record of the
    case): the run the batch's creation function builds (:func:`_create_sim`),
    each entry of ``run<case>.json`` applied in the file's order with the
    Controller's own setter (``SimulationExecutor.applyModification``,
    Basilisk 2.12.0), then the same start-up as the batch's run
    (``SimulationService.initialize``). The caller flies it
    (:func:`replay_case`, or the GUI's run worker) and marks the result
    with :func:`mark_case`. Refused as :func:`case_parameters` says, and
    when the service, once built, does not use the data files the case used
    in the batch (:func:`data_file_refusal`, decision MC-19). A summary
    without that record (a batch made before it was kept) is not checked.
    ``debug``, an ``engine.run_control.DebugSession``: the case runs as a
    debug run, step and inspect (slice TR-R5-20), its parts added at the
    start-up as in any run (``SimulationService.debug``).

    A case of a batch with external flight software needs its programs
    again: ``sil.runner.run_sil`` gives its ``service_class``, and starts
    the service (built, the draws set, not initialized) itself."""
    params, record = case_parameters(scenario, archive_dir, case)
    if service_class is None and monte_carlo_case.batch_flight_software(archive_dir):
        raise MonteCarloCaseRefused(monte_carlo_case.needs_flight_software(archive_dir, case))
    sim = _create_sim(scenario, service_class=service_class)
    batch_files = monte_carlo_results.case_data_files(archive_dir, case)
    if batch_files is not None:
        refusal = data_file_refusal(batch_files, data_file_hashes(sim._spacemissionstudio_service._data_files),
                                    archive_dir, case)
        if refusal:
            raise MonteCarloCaseRefused(refusal)
    for name, value in params.items():
        SimulationExecutor.applyModification(sim, name, value)
    service = sim._spacemissionstudio_service
    service.debug = debug
    if service_class is None:
        service.initialize()
    return service, record


def mark_case(result, record: dict):
    """``result`` with the case's record in its provenance
    (``monte_carlo_case``) and the note that its seeds are the case's."""
    if result is not None and getattr(result, "provenance", None) is not None:
        result.provenance = dataclasses.replace(result.provenance, monte_carlo_case=dict(record),
                                                rng_seed_note=CASE_SEEDS_NOTE)
    return result


def replay_case(scenario: Scenario, archive_dir: str | Path, case: int, allow_scripts: bool = False) -> tuple:
    """Run case ``case`` of the batch in ``archive_dir`` again as a plain run
    (Monte Carlo plan A3): (the ``ResultSet``, the Mission Sequence's
    ``CommandSummary`` or None). The run is the batch's case: the same
    draws, seeds, start-up and flight (:func:`prepare_case`, :func:`_fly`),
    so its outcomes are the batch's. Its provenance names the batch
    (``monte_carlo_case``).

    A case that crashed in the batch raises its own error here, as it did
    there. Refused (:class:`MonteCarloCaseRefused`) when the scenario changed
    since the batch, when the batch has no such case, and when a reference
    data file is not the one the case used in the batch."""
    _check_script_consent(scenario, allow_scripts)
    service, record = prepare_case(scenario, archive_dir, case)
    result, summary = _fly(service, allow_scripts)
    return mark_case(result, record), summary
