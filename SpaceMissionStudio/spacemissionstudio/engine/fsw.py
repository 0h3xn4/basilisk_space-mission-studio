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
Phase 2: builds the attitude navigation/guidance/control/actuation module
chain for one spacecraft -- kept separate from ``engine/service.py`` so
that file stays orchestration-only (build gravity, build spacecraft, call
into here once per spacecraft that wants attitude control).

Every call sequence below (module class names, attribute names,
``subscribeTo`` message wiring) is copied from an ACTUALLY RUNNING example
script in this checkout, not written from memory or guessed, per this
project's "never fabricate a Basilisk API" rule:

* ``simpleNav``, ``inertial3D`` + ``attTrackingError`` + ``mrpFeedback`` +
  ``rwMotorTorque`` + ``reactionWheelStateEffector`` + ``VehicleConfigMsg``:
  ``examples/scenarioAttitudeFeedbackRW.py``.
* ``hillPoint``, ``extForceTorque`` (idealized actuation) +
  ``scObject.addDynamicEffector``: ``examples/scenarioAttitudeGuidance.py``.
* ``velocityPoint``: ``examples/scenarioHohmann.py``.
* ``locationPointing`` + ``groundLocation.GroundLocation``:
  ``examples/scenarioAttLocPoint.py``.
* ``sunSafePoint`` (``sHatBdyCmd``/``minUnitMag``/``sunDirectionInMsg``/
  ``imuInMsg``): ``src/fswAlgorithms/attGuidance/sunSafePoint/_UnitTest/test_sunSafePoint.py``.
  ``sunSafePoint.imuInMsg`` is REQUIRED (``sunSafePoint.c`` raises
  ``BSK_ERROR`` via an ``isLinked()`` check if it is not connected) --
  confirmed by reading that source directly, not assumed. Both
  ``sunDirectionInMsg`` and ``imuInMsg`` are the same ``NavAttMsgPayload``
  type and ``simpleNav``'s single ``attOutMsg`` already carries both the
  ``vehSunPntBdy`` sun-heading field and ``omega_BN_B``, so both subscribe
  to the same ``simpleNav`` output -- there is no second sensor needed.
* ``magneticFieldWMM`` (``configureWMMFile``, ``addSpacecraftToModel``,
  ``envOutMsgs[i]`` indexed by call order):
  ``src/simulation/environment/magneticFieldWMM/_UnitTest/test_magneticFieldWMM.py``
  and that module's own ``.rst`` user guide.
* ``thrusterDynamicEffector`` + ``simIncludeThruster.thrusterFactory()`` +
  ``thrForceMapping`` + ``thrFiringSchmitt`` (the "thruster" actuator kind's
  control-torque path, replacing ``rwMotorTorque``/
  ``reactionWheelStateEffector``): ``examples/scenarioAttitudeFeedback2T_TH.py``.
* ``MtbEffector`` + ``tamComm`` + ``rodMomentumManagement``, the app's
  module with the law of Basilisk's ``mtbMomentumManagement``
  (:mod:`.rod_momentum`, decision ROD-1; continuous
  RW momentum management via magnetic torque rods,
  :func:`build_mtb_desaturation`), including the real, un-doctored
  ``rwMotorTorqueOutMsg``-sits-between-``rwMotorTorque``-and-the-RW
  -hardware wiring: ``examples/scenarioMtbMomentumManagement.py``, run
  directly against a real Basilisk build to confirm the exact wiring
  works (see this feature's ``HISTORY.md`` entry for the actual
  numbers). ``build_magnetic_field_wmm()`` subscribes
  ``magneticFieldWMM.epochInMsg`` to the scenario epoch, as the shipped
  example does; leaving it out ran without error but evaluated the field
  at Basilisk's default 2019 epoch (audit M1).
* ``thrMomentumManagement`` + ``thrForceMapping`` (momentum-dump mode,
  ``angErrThresh`` > pi) + ``thrMomentumDumping`` (RW desaturation via
  thrusters, :func:`build_momentum_dumping`), including the "re-``Reset()``
  after the first real tick" requirement that function's own docstring
  documents: ``examples/scenarioMomentumDumping.py``, and confirmed
  directly by running both with and without that extra ``Reset()`` call
  against a real Basilisk build (not assumed from the example's comment
  alone) -- see this feature's ``HISTORY.md`` entry for the actual
  before/after numbers.
* ``sensorThermal`` (``nHat_B``/``sunInMsg``/``stateInMsg``/
  ``sunEclipseInMsg``, the latter confirmed optional directly against
  ``sensorThermal.cpp``'s own ``readMessages()`` -- ``illuminationFactor``
  stays its constructor default of 1.0, i.e. "always fully lit", if
  ``sunEclipseInMsg`` is left unconnected) + ``tempMeasurement`` (chained
  onto ``sensorThermal``'s own ``temperatureOutMsg`` for measurement
  noise/bias/fault, exactly the way ``tempMeasList[item].tempInMsg``
  subscribes to ``rwTempList[item].temperatureOutMsg`` below): the former
  from ``examples/scenarioSensorThermal.py``, the latter's wiring pattern
  (and its real, source-confirmed ``TempFaultState_t`` enum/``senBias``
  -is-always-additive semantics) from ``examples/
  scenarioTempMeasurementAttitude.py`` and ``tempMeasurement.cpp`` itself.
* ``motorThermal`` (``rwStateInMsg.subscribeTo(rwStateEffector.rwOutMsgs[item])``
  -- confirmed this is genuinely ``rwOutMsgs``, a PER-WHEEL message array
  indexed in the exact order each wheel was ``rwFactory.create()``'d, not
  the combined ``rwSpeedOutMsg`` ``build_reaction_wheels`` already uses
  elsewhere in this file): ``examples/scenarioTempMeasurementAttitude.py``.
  ``currentTemperature``/``ambientThermalResistance``/``motorHeatCapacity``
  have no safe Basilisk-side default (confirmed directly against
  ``motorThermal.cpp``'s own ``Reset()``: each hard-exits the whole
  process via ``bskLogger.bskError`` if left unset) and ``efficiency``'s
  own constructor default (1.0) is ITSELF one of the values ``Reset()``
  rejects -- see :meth:`schema.scenario.SpacecraftConfig.validate`'s
  ``motor_thermal_*`` group, which requires all four together before this
  file ever reaches ``Reset()`` with a partially-configured instance.

Scoping decisions made explicit here (see ``engine/service.py``'s Phase 2
docstring for the full list):

* ``hillPoint``/``velocityPoint`` do NOT subscribe ``celBodyInMsg``: every
  orbit IC in this app is already given relative to ``gravity.central_body``
  (``central_body.isCentralBody = True``, matching every example scenario
  in this checkout), so the spacecraft's own ``r_BN_N``/``v_BN_N`` from
  ``simpleNav.transOutMsg`` is central-body-relative -- leaving
  ``celBodyInMsg`` unlinked is correct here, not a missing feature (see
  ``hillPoint.h``'s ``planetMsgIsLinked`` flag, which exists precisely to
  make this optional). This DEPENDS on ``engine/service.py`` setting
  ``spice_object.zeroBase = gravity.central_body`` (see that module's
  ``build()``): without it, the central body's own SPICE-linked position
  gets added into every spacecraft's ``r_BN_N``/``v_BN_N``
  (``GravityEffector::updateInertialPosAndVel()`` in
  ``gravityEffector.cpp`` always adds the central body's own position on
  top of the propagated central-body-relative state), which would make
  this assumption false again -- a real bug this project shipped and only
  caught once Basilisk actually ran end-to-end (see ``engine/service.py``'s
  ``zeroBase`` comment for the full explanation).
* ``locationPointing``'s ``fsw_params["target_body"]`` (point at a
  celestial body directly, vs. a ground station) is built via
  :func:`build_ephemeris_converter` (``SpicePlanetStateMsg`` ->
  ``EphemerisMsg``, confirmed against
  ``examples/scenarioAsteroidArrival.py``'s own usage) feeding
  ``locationPointing.celBodyInMsg`` -- ``engine.service`` builds one
  converter per targeted body from ``gravity.central_body``/
  ``gravity.third_body_perturbers``'s already-SPICE-tracked state
  messages, same source ``build_css_sun_estimation``'s sun direction and
  ``simpleNav``'s own truth sun heading already use.
* The attitude control loop is closed on TRUTH spacecraft state
  (``simpleNav``'s error model defaults to zero, i.e. ``PMatrix``/noise are
  left at Basilisk's own zero defaults unless a future phase adds a GUI/
  schema field for them) -- ``simpleNav`` is still the module in the loop
  (not raw ``scStateOutMsg``), so wiring in real navigation error later is
  a matter of setting its ``PMatrix``, not restructuring this chain.

Verification status: same as ``engine/service.py`` -- cannot be executed in
this development sandbox (no Basilisk build here), written directly
against the verified call sequences cited above.

**Build journal.** The builders of navigation, guidance, control,
momentum management, the sensors and the actuators record in the build
journal (``engine.build_journal``) what they set on each module: the
value, its source and its unit. A device value of a Basilisk factory
that the scenario does not give is ``BASILISK_DEFAULT``, read back from
the device. A gain that the scenario does not give is
``ENGINE_DEFAULT``, and its detail names the inputs it comes from. The
arguments ``sc_index``, ``indices`` and ``links`` of the builders are
for the journal only: the spacecraft's place in the scenario, the place
of each sensor or actuator in the spacecraft's list, and the journal's
names of the input messages.
"""

from __future__ import annotations

import math
from typing import Any
from pathlib import Path

import numpy as np

import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel
from Basilisk.fswAlgorithms import (
    attTrackingError,
    cssWlsEst,
    hillPoint,
    inertial3D,
    locationPointing,
    mrpFeedback,
    rwMotorTorque,
    sunSafePoint,
    tamComm,
    thrFiringSchmitt,
    thrForceMapping,
    thrMomentumDumping,
    thrMomentumManagement,
    velocityPoint,
)
from Basilisk.simulation import (
    albedo,
    coarseSunSensor,
    ephemerisConverter,
    extForceTorque,
    fuelTank,
    groundLocation,
    imuSensor,
    magnetometer,
    magneticFieldWMM,
    motorThermal,
    MtbEffector,
    reactionWheelStateEffector,
    sensorThermal,
    simpleNav,
    starTracker,
    tempMeasurement,
    thrusterDynamicEffector,
)
from Basilisk.utilities import macros, simIncludeRW, simIncludeThruster

from ..config import registry
from ..schema.scenario import MAGNETIC_FIELDS, SUPPORTED_FSW_MODES
from . import build_journal, control_gains, environment_models, geodesy, rod_momentum, step_modules
from . import sensor_models as sms_sensors
from .orbit_maintenance import LogThinner

# The default gains and their inertia scaling live in engine.control_gains,
# which the GUI imports without Basilisk to show the gains applied.
DEFAULT_MRP_GAINS = control_gains.DEFAULT_MRP_GAINS
_MRP_GAIN_REFERENCE_INERTIA_KG_M2 = control_gains.MRP_GAIN_REFERENCE_INERTIA_KG_M2
_default_mrp_gains_for_inertia = control_gains.default_mrp_gains_for_inertia

# RW factory create() kwargs that must be Python float (rwFactory.create()
# calls exit(1) directly -- not a raised exception -- on a type mismatch;
# see simIncludeRW.py's own isinstance(..., float) checks), so any of
# these coming from JSON-loaded params (which may deserialize as int) are
# coerced defensively before being passed through.
_RW_FLOAT_KWARGS = (
    "Omega", "Omega_max", "maxMomentum", "P_max", "betaStatic",
    "fCoulomb", "fStatic", "cViscous", "u_min", "u_max", "Js",
)

# Reaction wheel params that rwFactory.create() does not take: set on the
# wheel it returns, over the value its type gives (decision WJ-1). The
# static [kg*m] and dynamic [kg*m^2] imbalance act only with RWModel
# JitterSimple or JitterFullyCoupled; engine.wheel_jitter uses them too.
_RW_SET_AFTER_CREATE = ("U_s", "U_d")
# Reaction wheel params for engine.wheel_jitter's estimate only, which no
# Basilisk wheel takes: the harmonics (decision WJ-10) and the rotor modes
# (engine.wheel_jitter.ROTOR_MODE_KEYS, decision WJ-11).
_RW_ESTIMATE_ONLY = ("U_harmonics", "radial_mode_hz", "radial_damping", "rocking_mode_hz", "rocking_damping",
                     "rotor_inertia_ratio")

# thrusterFactory.create() kwargs that must be Python float, same
# isinstance(..., float)-then-exit(1) hazard as _RW_FLOAT_KWARGS above
# (see simIncludeThruster.py's own checks) -- coerced defensively for the
# same reason.
_THRUSTER_FLOAT_KWARGS = (
    "areaNozzle", "steadyIsp", "MaxThrust", "thrusterMagDisp", "MinOnTime",
    "cutoffFrequency", "MaxSwirlTorque",
)


class FswError(Exception):
    """Raised for an FSW configuration this module cannot (yet) build --
    always names the specific unsupported combination.
    """


# simpleNav's 18 error states: position, velocity, attitude (MRP), body rate,
# Sun heading (MRP), accumulated delta-V -- three each (simpleNav.cpp).
_NAV_STATE_INDEX = {"position": 0, "velocity": 3, "attitude": 6, "rate": 9, "sun": 12}


def navigation_error_matrices(navigation_error) -> tuple:
    """``(PMatrix, walkBounds)`` for ``simpleNav`` from a
    :class:`~spacemissionstudio.schema.scenario.NavigationErrorConfig`:
    PMatrix diagonal = the per-step standard deviation, walkBounds = the
    bound, per axis, in simpleNav's units (m, m/s, MRP, rad/s, MRP).
    Angles become MRPs, ``tan(angle/4)``."""
    p_matrix = [[0.0] * 18 for _ in range(18)]
    bounds = [0.0] * 18
    for prefix, start in _NAV_STATE_INDEX.items():
        step, bound = navigation_error.channel(prefix)
        if prefix in ("attitude", "sun"):
            step, bound = math.tan(math.radians(step) / 4.0), math.tan(math.radians(bound) / 4.0)
        elif prefix == "rate":
            step, bound = math.radians(step), math.radians(bound)
        for axis in range(3):
            p_matrix[start + axis][start + axis] = step
            bounds[start + axis] = bound
    return p_matrix, bounds


def build_simple_nav(scSim, task_name: str, tag: str, sc_object, sun_state_out_msg=None, navigation_error=None,
                     model_tag: str = "simpleNav", sc_index: int = 0, links: dict | None = None):
    """Always built for any spacecraft with ``fsw_mode`` set -- the
    truth-to-navigation-message bridge every guidance mode reads from (see
    module docstring). ``sun_state_out_msg`` is the central SPICE
    interface's per-body output message for "sun" (only when "sun" is
    SPICE-tracked in this scenario); when given, ``simpleNav`` populates
    ``NavAttMsgPayload.vehSunPntBdy`` (verified directly in
    ``simpleNav.cpp``'s ``computeTrueOutput()``), which ``sunSafePoint``
    and any ``coarse_sun_sensor`` need.

    ``navigation_error`` (a ``NavigationErrorConfig``) puts simpleNav's
    error model on: see :func:`navigation_error_matrices`. Without it the
    messages are the true state. ``model_tag`` names a second, error-free
    instance the service records the truth from when errors are on.
    ``links`` (build journal): ``"sun"``, the name of ``sun_state_out_msg``.
    """
    nav = simpleNav.SimpleNav()
    nav.ModelTag = f"{tag}_{model_tag}"
    nav.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    if navigation_error is not None and navigation_error.any_error:
        nav.PMatrix, bounds = navigation_error_matrices(navigation_error)
        nav.walkBounds = [[b] for b in bounds]
        if navigation_error.seed is not None:
            nav.RNGSeed = navigation_error.seed
    if sun_state_out_msg is not None:
        nav.sunStateInMsg.subscribeTo(sun_state_out_msg)
    if build_journal.enabled():
        _journal_nav(nav, sc_object, navigation_error, sc_index,
                     (links or {}).get("sun") if sun_state_out_msg is not None else None)
    scSim.AddModelToTask(task_name, nav)
    return nav


def guidance_link(tag: str, fsw_mode: str) -> str:
    """The build journal's name of the guidance message that
    :func:`build_guidance` returns for ``fsw_mode``."""
    if fsw_mode == "sunSafePoint":
        return f"{tag}_sunSafePoint.attGuidanceOutMsg"
    if fsw_mode == "locationPointing":
        return f"{tag}_locationPointing.attGuidOutMsg"
    return f"{tag}_attTrackingError.attGuidOutMsg"


def _wrap_with_att_tracking_error(scSim, task_name: str, tag: str, att_ref_out_msg, nav, reference=None,
                                  references=None):
    """``inertial3D``/``hillPoint``/``velocityPoint`` only produce an
    ``AttRefMsg`` (a reference, not yet an error relative to the actual
    spacecraft attitude) -- ``mrpFeedback`` needs an ``AttGuidMsg``, so
    every one of those three modes is routed through this same
    ``attTrackingError`` step. ``sunSafePoint``/``locationPointing``
    produce ``AttGuidMsg`` directly and skip this (see ``build_guidance``).
    ``reference`` (the module of ``att_ref_out_msg``) names the link in
    the build journal. ``references``, called with both, puts the user's own
    reference modules after them (engine.fsw_chain) and returns the last pair.
    """
    if references is not None:
        att_ref_out_msg, reference = references(att_ref_out_msg, reference)
    err = attTrackingError.attTrackingError()
    err.ModelTag = f"{tag}_attTrackingError"
    err.attNavInMsg.subscribeTo(nav.attOutMsg)
    err.attRefInMsg.subscribeTo(att_ref_out_msg)
    if build_journal.enabled():
        _journal_tracking_error(err, nav, f"{getattr(reference, 'ModelTag', '')}.attRefOutMsg")
    scSim.AddModelToTask(task_name, err)
    return err.attGuidOutMsg


def build_albedo(scSim, task_name: str, tag: str, sc_object, css_sensor_configs: list, sun_state_out_msg,
                 planet_state_msg, map_path: str, sc_index: int = 0, indices: list[int] | None = None,
                 links: dict | None = None) -> dict[str, object]:
    """Basilisk's ``albedo`` module for one spacecraft: the sunlight the
    planet reflects onto each coarse sun sensor, from the planet's
    measured albedo map (``map_path``, a ``DataFile.AlbedoData`` file),
    as Basilisk's ``examples/scenarioAlbedo.py`` wires it. One instrument
    per sensor, with the sensor's ``nHat_B`` and half-angle field of view;
    returns ``{sensor.name: albedo output message}``, for the sensors'
    ``albedoInMsg``. Added to ``task_name`` at the default priority: call
    it after the spacecraft is added and before the sensors, so it reads
    this step's state and they read this step's albedo.

    Build journal: ``indices`` gives each sensor's place in the
    spacecraft's ``sensors``; ``links`` the names of the Sun's and the
    planet's states (``"sun"``, ``"planet"``).
    """
    module = albedo.Albedo()
    module.ModelTag = f"{tag}_albedo"
    module.spacecraftStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    module.sunPositionInMsg.subscribeTo(sun_state_out_msg)
    path = Path(map_path)
    module.addPlanetandAlbedoDataModel(planet_state_msg, str(path.parent), path.name)
    out_msgs = {}
    for index, sensor in enumerate(css_sensor_configs):
        config = albedo.instConfig_t()
        config.fov = np.radians(float(sensor.params.get("fov_deg", 90.0)) / 2.0)  # [rad] half angle, as the CSS
        config.nHat_B = [float(v) for v in sensor.params["nHat_B"]]
        config.r_IB_B = [0.0, 0.0, 0.0]  # [m] at the spacecraft's centre, as the CSS (r_PB_B default)
        module.addInstrumentConfig(config)
        out_msgs[sensor.name] = module.albOutMsgs[index]
    if build_journal.enabled():
        links = links or {}
        _journal_albedo(module, css_sensor_configs, f"spacecraft[{sc_index}]", indices, sc_object, links,
                        links.get("planet", ""), map_path)
    scSim.AddModelToTask(task_name, module)
    return out_msgs


def has_fault(sensor) -> bool:
    """True when a sun sensor or magnetometer
    (:class:`~spacemissionstudio.schema.scenario.SensorConfig`) has a
    ``fault_mode`` other than "none"."""
    return sensor.params.get("fault_mode", "none") != "none"


def _set_css_fault(mod, params: dict, tag: str, name: str) -> None:
    """A sun sensor's fault (``fault_mode``, ``fault_noise_std``) on the
    ``CoarseSunSensor`` module ``mod``. Used for the sensor itself
    (:func:`attach_sensors`, which explains the modes) and for the flight
    software's copy of it (:func:`build_css_sun_estimation`), so both have
    the same fault."""
    fault_mode = params.get("fault_mode", "none")
    css_fault_states = {
        "none": coarseSunSensor.NOMINAL,
        "stuck_current": coarseSunSensor.CSSFAULT_STUCK_CURRENT,
        "stuck_max": coarseSunSensor.CSSFAULT_STUCK_MAX,
        "stuck_rand": coarseSunSensor.CSSFAULT_STUCK_RAND,
        "random": coarseSunSensor.CSSFAULT_RAND,
    }
    if fault_mode not in css_fault_states:
        raise FswError(
            f"{tag}: coarse_sun_sensor {name!r} has an unrecognized fault_mode {fault_mode!r} -- "
            f"must be one of {sorted(css_fault_states)}"
        )
    mod.faultState = css_fault_states[fault_mode]
    if "fault_noise_std" in params:
        mod.faultNoiseStd = float(params["fault_noise_std"])


def _set_magnetometer_fault(mod, params: dict, tag: str, name: str) -> None:
    """A magnetometer's fault (``fault_mode`` on ``fault_axis``, with
    ``stuck_value_tesla``, ``spike_probability`` and ``spike_amount``) on
    the ``Magnetometer`` module ``mod``. "none" changes nothing. Used for
    the sensor itself (:func:`attach_sensors`) and for the flight
    software's copy of it (:func:`build_mtb_desaturation`), so both have
    the same fault."""
    fault_mode = params.get("fault_mode", "none")
    fault_axis = int(params.get("fault_axis", 0))
    mag_fault_states = {
        "stuck_current": magnetometer.MAG_FAULT_STUCK_CURRENT,
        "stuck_value": magnetometer.MAG_FAULT_STUCK_VALUE,
        "spiking": magnetometer.MAG_FAULT_SPIKING,
    }
    if fault_mode != "none":
        if fault_mode not in mag_fault_states:
            raise FswError(
                f"{tag}: magnetometer {name!r} has an unrecognized fault_mode {fault_mode!r} -- "
                f"must be 'none' or one of {sorted(mag_fault_states)}"
            )
        # Real audit finding: fault_axis indexes a plain 3-element
        # Python list (stuckValue/spikeProbability/spikeAmount)
        # below, then is passed to Magnetometer.setFaultState(axis,
        # state) directly. An out-of-range axis (>=3) would raise a
        # bare, unhelpful IndexError on the list indexing below --
        # unlike every other bad-input path in this function, which
        # raises a specific FswError. A NEGATIVE axis is worse: it
        # would silently index the WRONG axis via Python's negative
        # -indexing (e.g. -1 writes axis 2, not axis -1), while
        # Magnetometer::setFaultState() itself just silently no-ops
        # for axis < 0 (confirmed directly against magnetometer.cpp:
        # `if (axis >= 0 && axis < 3) {...}`, no else/error) -- so
        # the fault would look "configured" but never actually be
        # enabled on any axis. Caught here, explicitly, before any
        # indexing happens.
        if fault_axis not in (0, 1, 2):
            raise FswError(
                f"{tag}: magnetometer {name!r} has fault_axis {fault_axis!r} -- must be 0, 1, or 2"
            )
        if "stuck_value_tesla" in params:
            stuck = mod.stuckValue
            stuck[fault_axis] = [float(params["stuck_value_tesla"])]
            mod.stuckValue = stuck
        if "spike_probability" in params:
            spike_p = mod.spikeProbability
            spike_p[fault_axis] = [float(params["spike_probability"])]
            mod.spikeProbability = spike_p
        if "spike_amount" in params:
            spike_a = mod.spikeAmount
            spike_a[fault_axis] = [float(params["spike_amount"])]
            mod.spikeAmount = spike_a
        mod.setFaultState(fault_axis, mag_fault_states[fault_mode])


def build_css_sun_estimation(scSim, task_name: str, tag: str, sc_object, css_sensor_configs: list,
                              sun_state_out_msg, sun_eclipse_in_msg=None, albedo_msgs=None,
                              sensor_models: dict | None = None, seed_links: list | None = None,
                              sc_index: int = 0, indices: list[int] | None = None, links: dict | None = None,
                              fsw_task_name: str | None = None):
    """Real sun-heading ESTIMATION (not truth) from a spacecraft's own
    ``coarse_sun_sensor`` hardware: a dedicated ``CSSConstellation`` (one
    ``CoarseSunSensor`` device per entry in ``css_sensor_configs``, same
    ``nHat_B``/``fov_deg``/``noise_std`` params as :func:`attach_sensors`
    builds for the user-visible sensor of the same name) feeds
    ``cssWlsEst``'s weighted-least-squares sun-direction estimator.

    Sensor faults reach the estimate (decision SF-1, the owner's choice
    of 2026-11-30 on TPL-B5): a sensor with a ``fault_mode`` other than
    "none" gives its copy the same fault (:func:`_set_css_fault`). When
    ``sensor_models`` (``{sensor.name: module}`` from
    :func:`attach_sensors`) and ``seed_links`` are given, the pair
    ``(copy, sensor module)`` of each sensor is appended to
    ``seed_links``, with a fault or without (decision SF-5):
    ``engine.seeds.link_seeds`` then gives the copy the sensor's own seed,
    so it draws the same noise and the same random fault values. Before,
    a copy of a sensor without a fault kept Basilisk's default seed (no
    task holds it, so ``seeds.assign_rng_seeds`` does not reach it), and
    the noisy copies drew the same noise.
    Returns ``cssWlsEst.navStateOutMsg`` (``NavAttMsg``-typed, directly
    compatible with ``sunSafePoint.sunDirectionInMsg`` -- see
    :func:`build_guidance`'s ``sun_direction_override_msg`` parameter).

    This dedicated CSS cluster is intentionally separate from
    :func:`attach_sensors`'s own per-sensor ``coarse_sun_sensor`` output
    messages, same reasoning as :func:`build_mtb_desaturation`'s dedicated
    TAM: those exist for user-visible per-sensor telemetry (one message
    per sensor); ``cssWlsEst`` needs ONE aggregate ``CSSArraySensorMsgPayload``
    across the whole cluster, which only Basilisk's ``CSSConstellation``
    container produces (confirmed directly against
    ``examples/BskSim/models/BSK_Dynamics.py``'s/``BSK_Fsw.py``'s own
    ``SetCSSConstellation()``/``SetCSSWlsEst()`` -- notably, individual
    ``CoarseSunSensor`` devices are NEVER added to the sim task directly
    in that reference; only the ``CSSConstellation`` container is, which
    drives each device's own update internally).

    Verification note: confirmed directly against a real Basilisk build
    that this chain's accuracy is governed entirely by sensor GEOMETRY
    (how many of the cluster's sensors are actually sunlit for a given
    sun direction, not a module bug) -- a sun direction illuminating only
    2 of this function's 8-sensor layout gave a 14.5-degree error (an
    under-determined 3-axis WLS fit from too few active sensors), while a
    direction illuminating 4 gave an EXACT match (0.0-degree error, zero
    sensor noise). Real spacecraft CSS clusters have exactly this
    direction-dependent coverage gap; it is not something to "fix" here.

    Returns ``(nav_state_out_msg, css_devices)`` -- the SECOND element is
    NOT optional to discard. Caught directly as a real, reproducible
    segfault: ``CSSConstellation.sensorList`` does not take ownership of
    the ``CoarseSunSensor`` Python objects assigned to it (only a
    reference) -- if ``css_devices`` is a purely-local list (e.g. this
    function's own, if it didn't return it), Python garbage-collects the
    devices once the function returns, and Basilisk segfaults inside
    ``InitializeSimulation()``/``ExecuteSimulation()`` on the now-dangling
    reference, with no error message pointing at the cause. Confirmed by
    reproducing it both ways (segfaults when discarded, works when kept
    alive) against a real Basilisk build.
    The caller must hold this list alive for as long as the simulation
    runs (e.g. as an attribute on a long-lived object).

    Build journal: ``indices`` gives each sensor's place in the
    spacecraft's ``sensors``; ``links`` the names of ``sun_state_out_msg``
    and ``sun_eclipse_in_msg`` (``"sun"``, ``"eclipse"``).
    """
    css_devices = []
    for sensor in css_sensor_configs:
        css = coarseSunSensor.CoarseSunSensor()
        css.ModelTag = f"{tag}_{sensor.name}_est"
        css.nHat_B = [float(v) for v in sensor.params["nHat_B"]]
        css.fov = np.radians(float(sensor.params.get("fov_deg", 90.0)) / 2.0)
        css.senNoiseStd = float(sensor.params.get("noise_std", 0.0))
        css.sunInMsg.subscribeTo(sun_state_out_msg)
        css.stateInMsg.subscribeTo(sc_object.scStateOutMsg)
        if sun_eclipse_in_msg is not None:  # unlinked, the sensor is lit in the planet's shadow too
            css.sunEclipseInMsg.subscribeTo(sun_eclipse_in_msg)
        if albedo_msgs:  # same geometry as the telemetry sensor of the same name: the same albedo
            css.albedoInMsg.subscribeTo(albedo_msgs[sensor.name])
        if has_fault(sensor):  # the fault reaches the estimate (decision SF-1)
            _set_css_fault(css, sensor.params, tag, sensor.name)
        if sensor_models and seed_links is not None and sensor.name in sensor_models:
            seed_links.append((css, sensor_models[sensor.name]))  # the sensor's own seed, fault or not (SF-5)
        css_devices.append(css)

    constellation = coarseSunSensor.CSSConstellation()
    constellation.ModelTag = f"{tag}_cssConstellation_est"
    constellation.sensorList = coarseSunSensor.CSSVector(css_devices)
    scSim.AddModelToTask(task_name, constellation)

    css_config_payload = messaging.CSSConfigMsgPayload(
        nCSS=len(css_devices),
        cssVals=[
            messaging.CSSUnitConfigMsgPayload(CBias=1.0, nHat_B=[float(v) for v in sensor.params["nHat_B"]])
            for sensor in css_sensor_configs
        ],
    )
    css_config_msg = messaging.CSSConfigMsg().write(css_config_payload)

    estimator = cssWlsEst.cssWlsEst()
    estimator.ModelTag = f"{tag}_cssWlsEst"
    estimator.cssDataInMsg.subscribeTo(constellation.constellationOutMsg)
    estimator.cssConfigInMsg.subscribeTo(css_config_msg)
    if build_journal.enabled():
        _journal_css_estimation(css_devices, constellation, estimator, css_config_payload, css_sensor_configs,
                                sc_object, f"spacecraft[{sc_index}]", indices, links or {}, tag,
                                sun_eclipse_in_msg is not None, bool(albedo_msgs))
    # The sensors are in ``task_name``; the estimator is flight software, in
    # ``fsw_task_name`` when the flight software has a task of its own (decision TRATE-3).
    scSim.AddModelToTask(fsw_task_name or task_name, estimator)

    return estimator.navStateOutMsg, css_devices


def build_ephemeris_converter(scSim, task_name: str, tag: str, body_name: str, planet_state_msg,
                              sc_index: int = 0, links: dict | None = None):
    """Converts a single SPICE-sourced ``SpicePlanetStateMsg`` into the
    ``EphemerisMsg`` ``locationPointing.celBodyInMsg`` needs for direct
    celestial-body pointing (``fsw_params['target_body']``) -- confirmed
    against ``examples/scenarioAsteroidArrival.py``'s own
    ``ephemerisConverter`` + ``locationPointing`` usage (that example calls
    ``addSpiceInputMsg()`` once per body on a single shared converter and
    indexes ``ephemOutMsgs`` by call order; this builds one dedicated
    converter per target body instead, trading a few extra trivial
    pass-through modules for never needing that index bookkeeping across
    spacecraft/targets).

    Returns the single ``EphemerisMsg`` this converter produces.
    ``links`` (build journal): ``"planet"``, the name of ``planet_state_msg``.
    """
    converter = ephemerisConverter.EphemerisConverter()
    converter.ModelTag = f"{tag}_ephemConverter_{body_name}"
    converter.addSpiceInputMsg(planet_state_msg)
    if build_journal.enabled():
        build_journal.record(converter, "addSpiceInputMsg", (links or {}).get("planet", ""), build_journal.FIELD,
                             f"spacecraft[{sc_index}].fsw_params.target_body (its SPICE state)")
    scSim.AddModelToTask(task_name, converter)
    return converter.ephemOutMsgs[0]


def build_guidance(scSim, task_name: str, tag: str, fsw_mode: str, fsw_params: dict, nav, mu: float,
                    ground_locations: dict[str, object], sun_direction_override_msg=None,
                    target_body_eph_msg=None, sc_index: int = 0, param_paths: dict | None = None, references=None):
    """Builds the guidance mode named by ``fsw_mode`` (one of
    :data:`schema.scenario.SUPPORTED_FSW_MODES`) and returns its
    ``AttGuidMsg``-typed output message, ready for :func:`build_mrp_feedback`.

    Args:
        ground_locations: ``{ground_station_name: groundLocation.GroundLocation}``
            for every ``GroundStationConfig`` already built for this
            scenario's central body -- only consulted for ``"locationPointing"``.
        sun_direction_override_msg: ``"sunSafePoint"`` only -- when given (a
            ``NavAttMsg``-typed message, e.g. :func:`build_css_sun_estimation`'s
            ``navStateOutMsg`` return value), ``sunDirectionInMsg`` subscribes
            to THIS instead of ``nav.attOutMsg`` (truth). ``imuInMsg`` (body
            rate) still always reads truth either way -- CSS-WLS estimates
            sun-heading only, not rate; see module docstring's "attitude
            control loop closes on truth" note for why rate stays
            unestimated.
        target_body_eph_msg: ``"locationPointing"`` only, required exactly
            when ``fsw_params['target_body']`` is set (xor'd against
            ``target_ground_station`` by ``Scenario.validate()``) -- an
            ``EphemerisMsg``-typed message (e.g.
            :func:`build_ephemeris_converter`'s return value) subscribed to
            ``celBodyInMsg`` for direct celestial-body pointing, confirmed
            against ``examples/scenarioAsteroidArrival.py``'s own
            ``locationPointing`` + ``ephemerisConverter`` usage.
        sc_index, param_paths: build journal only. ``param_paths`` maps
            each key of ``fsw_params`` to its field path (``None``: an
            engine default), for keys that do not come from
            ``spacecraft[sc_index].fsw_params``.
        references: see :func:`_wrap_with_att_tracking_error`.
    """
    if fsw_mode not in SUPPORTED_FSW_MODES:
        raise FswError(f"fsw_mode {fsw_mode!r} must be one of {SUPPORTED_FSW_MODES}")  # unreachable if validated

    if fsw_mode == "inertial3D":
        mod = inertial3D.inertial3D()
        mod.ModelTag = f"{tag}_inertial3D"
        mod.sigma_R0N = list(fsw_params.get("sigma_R0N", [0.0, 0.0, 0.0]))
        if build_journal.enabled():
            _journal_guidance(mod, fsw_mode, fsw_params, nav, tag, sc_index, param_paths, sun_direction_override_msg)
        scSim.AddModelToTask(task_name, mod)
        return _wrap_with_att_tracking_error(scSim, task_name, tag, mod.attRefOutMsg, nav, mod, references)

    if fsw_mode == "hillPoint":
        mod = hillPoint.hillPoint()
        mod.ModelTag = f"{tag}_hillPoint"
        mod.transNavInMsg.subscribeTo(nav.transOutMsg)
        if build_journal.enabled():
            _journal_guidance(mod, fsw_mode, fsw_params, nav, tag, sc_index, param_paths, sun_direction_override_msg)
        scSim.AddModelToTask(task_name, mod)
        return _wrap_with_att_tracking_error(scSim, task_name, tag, mod.attRefOutMsg, nav, mod, references)

    if fsw_mode == "velocityPoint":
        mod = velocityPoint.velocityPoint()
        mod.ModelTag = f"{tag}_velocityPoint"
        mod.mu = mu
        mod.transNavInMsg.subscribeTo(nav.transOutMsg)
        if build_journal.enabled():
            _journal_guidance(mod, fsw_mode, fsw_params, nav, tag, sc_index, param_paths, sun_direction_override_msg)
        scSim.AddModelToTask(task_name, mod)
        return _wrap_with_att_tracking_error(scSim, task_name, tag, mod.attRefOutMsg, nav, mod, references)

    if fsw_mode == "sunSafePoint":
        mod = sunSafePoint.sunSafePoint()
        mod.ModelTag = f"{tag}_sunSafePoint"
        mod.sHatBdyCmd = list(fsw_params.get("sHatBdyCmd", [0.0, 0.0, 1.0]))
        mod.minUnitMag = float(fsw_params.get("min_unit_mag", 0.1))
        mod.sunAxisSpinRate = float(fsw_params.get("sun_axis_spin_rate_rad_s", 0.0))
        mod.sunDirectionInMsg.subscribeTo(
            sun_direction_override_msg if sun_direction_override_msg is not None else nav.attOutMsg
        )
        mod.imuInMsg.subscribeTo(nav.attOutMsg)  # see module docstring: same NavAttMsgPayload, both fields needed
        if build_journal.enabled():
            _journal_guidance(mod, fsw_mode, fsw_params, nav, tag, sc_index, param_paths, sun_direction_override_msg)
        scSim.AddModelToTask(task_name, mod)
        return mod.attGuidanceOutMsg

    if fsw_mode == "locationPointing":
        mod = locationPointing.locationPointing()
        mod.ModelTag = f"{tag}_locationPointing"
        mod.pHat_B = list(fsw_params.get("pHat_B", [0.0, 0.0, 1.0]))
        mod.useBoresightRateDamping = 1
        mod.scAttInMsg.subscribeTo(nav.attOutMsg)
        mod.scTransInMsg.subscribeTo(nav.transOutMsg)
        if fsw_params.get("target_body"):
            # Scenario.validate() already guarantees target_body_eph_msg is
            # given whenever fsw_params['target_body'] is set (xor'd against
            # target_ground_station) -- see engine.service's own build()
            # wiring, which builds the ephemerisConverter this subscribes to.
            if target_body_eph_msg is None:  # unreachable if validate() passed
                raise FswError("locationPointing fsw_params['target_body'] needs target_body_eph_msg")
            mod.celBodyInMsg.subscribeTo(target_body_eph_msg)
        else:
            target_name = fsw_params.get("target_ground_station")
            ground_location = ground_locations.get(target_name)
            if ground_location is None:  # unreachable if Scenario.validate() passed
                raise FswError(f"locationPointing target_ground_station {target_name!r} has no built GroundLocation")
            mod.locationInMsg.subscribeTo(ground_location.currentGroundStateOutMsg)
        if build_journal.enabled():
            _journal_guidance(mod, fsw_mode, fsw_params, nav, tag, sc_index, param_paths, sun_direction_override_msg)
        scSim.AddModelToTask(task_name, mod)
        return mod.attGuidOutMsg

    raise FswError(f"fsw_mode {fsw_mode!r} is schema-valid but has no engine.fsw builder")  # unreachable


class _PythonCommsPointing(sysModel.SysModel):
    """``CommsPointing`` of ``cpp/step_modules``, for an install without it
    (decision STEP-1)."""

    transmit: Any  # of _CommsPointingArbitrator

    def __init__(self):
        super().__init__()
        self.accessInMsg = messaging.AccessMsgReader()
        self.sunGuidInMsg = messaging.AttGuidMsgReader()
        self.commsGuidInMsg = messaging.AttGuidMsgReader()
        self.attGuidOutMsg = messaging.AttGuidMsg()
        self.activeComms = self.drivesPower = False
        self.logInterval = 0.0  # [s]
        self._thinner: Any = None
        self._times: list = []
        self._modes: list = []
        self._errors: list = []

    def recordTimes(self):
        return self._times

    def modes(self):
        return self._modes

    def errors(self):
        return self._errors

    def Reset(self, CurrentSimNanos):
        if self.drivesPower:
            self.transmit(False)

    def UpdateState(self, CurrentSimNanos):
        t = CurrentSimNanos * macros.NANO2SEC  # [s]
        self.activeComms = bool(self.accessInMsg().hasAccess)
        guid = self.commsGuidInMsg() if self.activeComms else self.sunGuidInMsg()
        self.attGuidOutMsg.write(guid, CurrentSimNanos, self.moduleID)
        if self.drivesPower:
            self.transmit(self.activeComms)

        # theta = 4*atan(|sigma_BR|) is the exact MRP-to-principal-rotation
        # -angle relation (sigma = tan(theta/4)*e_hat) -- the ACTIVE
        # chain's own already-computed tracking error, not a geometry
        # this module recomputes by hand.
        theta_deg = float(np.degrees(4.0 * np.arctan(float(np.linalg.norm(guid.sigma_BR)))))
        self._thinner = self._thinner or LogThinner(self.logInterval)
        if self._thinner.due(t):
            self._times.append(t)
            self._modes.append(1 if self.activeComms else 0)
            self._errors.append(theta_deg)


_CommsPointing: Any = step_modules.base("CommsPointing", _PythonCommsPointing)


class _CommsPointingArbitrator(_CommsPointing):
    """``schema.scenario.CommsPointingConfig``'s mode switch: forwards
    whichever of two already-built ``AttGuidMsg`` guidance chains
    (Sun-pointing, ground-station-pointing) is currently "active" onto
    its own output ``AttGuidMsg``, based on the REAL, live
    ``AccessMsg.hasAccess`` from ``engine.fsw.build_ground_location``/
    ``add_access_analysis`` -- never a manually-specified time window.

    This switches only the attitude REFERENCE/error fed downstream to
    :func:`build_mrp_feedback` -- the spacecraft's own integrated
    attitude STATE is untouched by the switch itself (this module writes
    no torque/force directly), so the existing closed-loop MRP
    controller simply tracks a new target starting the next tick,
    exactly as it would for any other reference change. That is what
    makes the Sun-pointing <-> ground-station-pointing transition a
    genuine physically-simulated slew rather than an instantaneous
    attitude jump: nothing here resets ``sigma_BN``, there is no state
    to reset.

    Not built from a single official Basilisk example (unlike every
    other module this file wires up) because there isn't one for this
    specific orchestration -- instead follows TWO patterns already
    proven in THIS codebase/checkout: the general "custom Python
    ``SysModel``, construct-then-``.write()`` a message" mechanics
    confirmed against ``examples/scenarioAttitudePointingPy.py``'s own
    ``PythonMRPPD`` class, and the "Python-side list logs for cheap
    per-tick telemetry, converted to a ``TimeSeries`` once in
    ``engine.service._extract_results``" convention
    ``engine.orbit_maintenance``'s own controllers (e.g.
    ``StationKeepingController``) already use -- see that class for the
    identical shape (``tLog``/a state log/etc., a ``Reset()``, an
    ``UpdateState()``).

    Construct via :func:`build_comms_pointing`, not directly -- that
    function wires every input/output message this needs.
    """

    # Wired externally (see build_comms_pointing): the comms
    # transmitter's power-draw sink, driven live by this arbitrator
    # exactly like a thruster's extForce_N is driven by
    # StationKeepingController -- None is a valid, deliberate
    # choice (schema.scenario.CommsPointingConfig.comms_power_w == 0.0
    # means "model the attitude switch only, no extra power draw").
    _sink: Any = None
    commsPowerW = 0.0  # [W]

    def __init__(self, name: str, comms_power_w: float):
        super().__init__()
        self.ModelTag = name
        self.commsPowerW = comms_power_w  # [W]

    def transmit(self, on) -> None:
        """The transmitter's power, called when it changes."""
        self._sink.nodePowerOut = -self.commsPowerW if on else 0.0

    @property
    def commsPowerSink(self) -> Any:
        return self._sink

    @commsPowerSink.setter
    def commsPowerSink(self, sink) -> None:
        self._sink, self.drivesPower = sink, sink is not None

    attitudeModes = ("sun", "station")

    @property
    def attitudeMode(self) -> str:
        """The attitude mode now, for the bus load (``engine.power_modes``)."""
        return self.attitudeModes[1 if self.activeComms else 0]

    @property
    def logThinner(self) -> step_modules.LogInterval:
        """See sim_settings.record_interval_s."""
        return step_modules.LogInterval(self)

    @property
    def tLog(self):
        return self.recordTimes()

    @property
    def modeLog(self):
        """0 = Sun-pointing, 1 = ground-station-pointing."""
        return self.modes()

    @property
    def pointingErrorDegLog(self):
        """[deg] the ACTIVE chain's own achieved tracking error."""
        return self.errors()


def build_comms_pointing(scSim, task_name: str, tag: str, comms_config, sun_guid_msg, comms_guid_msg,
                          access_out_msg, comms_power_sink=None, sc_index: int = 0,
                          links: dict | None = None) -> _CommsPointingArbitrator:
    """Builds and wires one spacecraft's :class:`_CommsPointingArbitrator`.

    Args:
        comms_config: the ``schema.scenario.CommsPointingConfig``, for
            ``comms_power_w`` only (the two guidance chains themselves
            are built by the caller via ordinary :func:`build_guidance`
            calls -- ``sunSafePoint`` for Sun-pointing, ``locationPointing``
            with ``fsw_params['target_ground_station']`` for ground
            -station-pointing -- and passed in already built).
        sun_guid_msg: the Sun-pointing chain's ``AttGuidMsg`` output.
        comms_guid_msg: the ground-station-pointing chain's ``AttGuidMsg``
            output.
        access_out_msg: the real ``groundLocation.GroundLocation.accessOutMsgs[i]``
            for this spacecraft/``comms_config.target_ground_station`` pair
            (``engine.service`` builds this via ``add_access_analysis`` --
            see that function's own docstring for why it isn't available
            until every spacecraft exists, which is why this call is
            deferred to its own pass in ``engine.service.build()``, same as
            ``phasing_keeping``).
        comms_power_sink: optional ``simplePowerSink.SimplePowerSink``
            whose ``nodePowerOut`` this arbitrator drives live while
            ground-station-pointing is active -- omit (default ``None``)
            when ``comms_config.comms_power_w == 0.0``.
    Returns the arbitrator (feed its ``attGuidOutMsg`` to
    :func:`build_mrp_feedback`) -- the CALLER must keep this object alive
    for the simulation's lifetime (store it on the spacecraft's handle),
    matching this project's own documented dangling-Python-reference
    gotcha for custom SysModels (see e.g.
    ``build_css_sun_estimation``'s docstring).
    ``links`` (build journal): ``"access"``, the name of ``access_out_msg``.
    """
    arbitrator = _CommsPointingArbitrator(
        name=f"{tag}_commsPointing", comms_power_w=comms_config.comms_power_w,
    )
    arbitrator.accessInMsg.subscribeTo(access_out_msg)
    arbitrator.sunGuidInMsg.subscribeTo(sun_guid_msg)
    arbitrator.commsGuidInMsg.subscribeTo(comms_guid_msg)
    arbitrator.commsPowerSink = comms_power_sink
    # Default (lowest) priority, deliberately -- same as nav/both
    # guidance chains/mrpFeedback/idealized actuation, relying on
    # insertion order (this is always added after both guidance chains
    # exist) to run after them within the tick, so it reads THIS tick's
    # fresh guidance rather than last tick's. One consequence: since
    # engine.service's comms_power_sink is added at priority 50 (matching
    # the panel/bus_sink convention, which needs to run BEFORE battery's
    # 40 each tick) -- strictly higher than this arbitrator's own -1 -- the
    # sink's evaluatePowerModel() runs BEFORE this arbitrator updates
    # nodePowerOut each tick, so the battery's recorded comms power draw
    # lags the mode-switch telemetry by one dynamics tick (negligible at
    # this app's dynamics_task_rate_s scale -- seconds to tens of seconds
    # -- against comms passes lasting minutes). Deliberately NOT "fixed"
    # by raising this arbitrator's priority above 50: that would make it
    # run BEFORE the guidance chains it reads from instead, trading a
    # negligible one-tick power-accounting lag for reading stale guidance
    # every tick -- a strictly worse bug. See HISTORY.md for this
    # tradeoff's own writeup.
    if build_journal.enabled():
        _journal_comms_pointing(arbitrator, comms_config, tag, sc_index, (links or {}).get("access", ""))
    scSim.AddModelToTask(task_name, arbitrator)
    return arbitrator


def build_vehicle_config_msg(inertia_kg_m2: list[float]):
    """The ``VehicleConfigMsg`` ``mrpFeedback`` needs for its gyroscopic
    RW-coupling term -- built with the SAME inertia as the simulated
    spacecraft hub (``sc_object.hub.IHubPntBc_B``), matching
    ``examples/scenarioAttitudeFeedbackRW.py``'s "use the same inertia in
    the FSW algorithm as in the simulation" comment (this app has no
    separate FSW-vs-truth inertia model yet, so they are always equal).
    """
    payload = messaging.VehicleConfigMsgPayload(ISCPntB_B=list(inertia_kg_m2))
    return messaging.VehicleConfigMsg().write(payload)


def build_mrp_feedback(scSim, task_name: str, tag: str, guid_out_msg, veh_config_msg, control_params: dict,
                        rw_config_msg=None, rw_speed_out_msg=None, inertia_kg_m2: list[float] | None = None,
                        sc_index: int = 0, links: dict | None = None):
    """``mrpFeedback``'s "simple mode" control law (Ki < 0 disables the
    integral feedback term, matching every example's default). RW
    gyroscopic compensation is enabled automatically whenever
    ``rw_config_msg``/``rw_speed_out_msg`` are given (reaction-wheel
    actuation path); left ``None`` for the idealized-torque path.

    K/P default to ``DEFAULT_MRP_GAINS`` scaled by ``inertia_kg_m2`` (see
    ``_default_mrp_gains_for_inertia``) rather than the raw reference
    values whenever ``control_params`` doesn't explicitly set them --
    the unscaled reference gains are tuned for a 900 kg*m^2 spacecraft and
    reliably diverge to NaN on this app's much smaller schema-default
    inertia (confirmed in HISTORY.md). Passing ``control_params={"K":
    ..., "P": ...}`` always overrides this, same as before.

    ``links`` (build journal): ``"guid"``, the name of ``guid_out_msg``,
    and ``"inertia"``, the field paths of ``inertia_kg_m2``.
    """
    default_gains = _default_mrp_gains_for_inertia(inertia_kg_m2)
    mrp = mrpFeedback.mrpFeedback()
    mrp.ModelTag = f"{tag}_mrpFeedback"
    mrp.K = float(control_params.get("K", default_gains["K"]))
    mrp.P = float(control_params.get("P", default_gains["P"]))
    mrp.Ki = float(control_params.get("Ki", -1.0))
    mrp.integralLimit = float(control_params.get("integral_limit", 0.0))
    mrp.guidInMsg.subscribeTo(guid_out_msg)
    mrp.vehConfigInMsg.subscribeTo(veh_config_msg)
    if rw_config_msg is not None:
        mrp.rwParamsInMsg.subscribeTo(rw_config_msg)
        mrp.rwSpeedsInMsg.subscribeTo(rw_speed_out_msg)
    if build_journal.enabled():
        _journal_mrp_feedback(mrp, control_params, inertia_kg_m2, f"spacecraft[{sc_index}]", links or {}, tag,
                              rw_config_msg is not None)
    scSim.AddModelToTask(task_name, mrp)
    return mrp


def build_idealized_actuation(scSim, task_name: str, tag: str, sc_object, mrp_feedback_module):
    """Idealized direct-torque actuation: ``mrpFeedback``'s commanded
    torque is applied straight to the hub via ``extForceTorque``, with no
    actuator hardware (no saturation, no momentum buildup, no motor
    dynamics) -- the default when a spacecraft has ``fsw_mode`` set but no
    ``"reaction_wheel"`` actuators. Matches
    ``examples/scenarioAttitudeGuidance.py``.
    """
    ext = extForceTorque.ExtForceTorque()
    ext.ModelTag = f"{tag}_extForceTorque"
    ext.cmdTorqueInMsg.subscribeTo(mrp_feedback_module.cmdTorqueOutMsg)
    if build_journal.enabled():
        build_journal.record(ext, "cmdTorqueInMsg", f"{mrp_feedback_module.ModelTag}.cmdTorqueOutMsg",
                             build_journal.ENGINE_DEFAULT, "engine.fsw: no actuators, the torque goes to the hub")
    sc_object.addDynamicEffector(ext)
    scSim.AddModelToTask(task_name, ext)
    return ext


def _coerce_rw_kwargs(params: dict) -> dict:
    kwargs = {k: v for k, v in params.items()
              if k not in ("gsHat_B", "rw_type") + _RW_SET_AFTER_CREATE + _RW_ESTIMATE_ONLY}
    for key in _RW_FLOAT_KWARGS:
        if key in kwargs:
            kwargs[key] = float(kwargs[key])
    if "rWB_B" in kwargs:
        kwargs["rWB_B"] = [float(v) for v in kwargs["rWB_B"]]
    return kwargs


def build_reaction_wheels(scSim, task_name: str, tag: str, sc_object, actuator_configs: list, sc_index: int = 0,
                          indices: list[int] | None = None):
    """Builds one reaction wheel per ``ActuatorConfig(kind="reaction_wheel")``
    entry via ``simIncludeRW.rwFactory()`` (see that module for every
    accepted ``params`` key -- ``gsHat_B`` is required by schema validation,
    everything else is optional and defaults exactly as ``rwFactory.create()``
    itself defaults). Returns ``(rw_state_effector, rw_config_msg)`` for
    :func:`build_rw_motor_torque`/:func:`build_mrp_feedback`.

    RW device labels use ``"RW1"``, ``"RW2"``, ... (the module's own
    auto-labeling scheme) rather than ``actuator.name``, because
    ``rwFactory.create()`` hard-rejects any label longer than 5 characters
    -- ``actuator.name`` stays the identifier on the SpaceMissionStudio side
    (schema, results) and is never passed into Basilisk as the RW label.

    Build journal: ``indices`` gives each wheel's place in the
    spacecraft's ``actuators``.
    """
    rw_factory = simIncludeRW.rwFactory()
    for actuator in actuator_configs:
        params = actuator.params
        gsHat_B = [float(v) for v in params["gsHat_B"]]
        rw_type = params.get("rw_type", "custom")
        kwargs = _coerce_rw_kwargs(params)
        try:
            wheel = rw_factory.create(rw_type, gsHat_B, **kwargs)
        except SystemExit:  # rwFactory.create() calls exit(1) on settings it refuses (printing why)
            raise FswError(f"{tag}: Basilisk's rwFactory refused reaction wheel {actuator.name!r} "
                           f"(rw_type {rw_type!r}); its reason is printed above or in the log") from None
        for key in _RW_SET_AFTER_CREATE:  # the imbalance: rwFactory.create() takes no argument for it (WJ-1)
            if key in params:
                setattr(wheel, key, float(params[key]))

    rw_state_effector = reactionWheelStateEffector.ReactionWheelStateEffector()
    rw_state_effector.ModelTag = f"{tag}_reactionWheels"
    rw_factory.addToSpacecraft(rw_state_effector.ModelTag, rw_state_effector, sc_object)
    if build_journal.enabled():
        _journal_wheels(rw_state_effector, actuator_configs, f"spacecraft[{sc_index}]", indices)
    # Priority 20 > engine.service's spacecraft priority (10): higher
    # priority runs first in a Basilisk task, and the RW effector's
    # UpdateState() must publish a fresh rwSpeedOutMsg before anything else
    # in this same step reads it (mrpFeedback's rwSpeedsInMsg in
    # particular) -- the effectors -> dynamics -> sensors ordering rule
    # from examples/scenarioAttitudeFeedbackRW.py, re-derived here for
    # THIS app's own priority scheme rather than copying its literal
    # numbers (which used spacecraft priority 1, not 10).
    scSim.AddModelToTask(task_name, rw_state_effector, 20)
    rw_config_msg = rw_factory.getConfigMessage()
    return rw_factory, rw_state_effector, rw_config_msg


def build_reaction_wheel_motor_thermal(scSim, task_name: str, tag: str, rw_state_effector,
                                        actuator_configs: list, sc_index: int = 0,
                                        indices: list[int] | None = None) -> dict[str, object]:
    """Builds one ``motorThermal.MotorThermal()`` for each
    ``ActuatorConfig(kind="reaction_wheel")`` entry in ``actuator_configs``
    whose own params set the ``motor_thermal_*`` group (see
    :meth:`schema.scenario.SpacecraftConfig.validate` -- all-or-nothing,
    already guaranteed complete by the time this runs). Most wheels have
    none of these set, so the common case is an empty return.

    ``actuator_configs`` MUST be the exact same list, in the exact same
    order, already passed to :func:`build_reaction_wheels` for this
    spacecraft -- ``rw_state_effector.rwOutMsgs`` is indexed by wheel
    -creation order (confirmed against ``examples/
    scenarioTempMeasurementAttitude.py``'s own ``rwStateEffector.
    rwOutMsgs[item]`` usage), which is this SAME list's order (each
    ``build_reaction_wheels`` call iterates ``actuator_configs`` in order
    and calls ``rw_factory.create()`` once per entry) -- not
    ``actuator.name``, which ``rwOutMsgs`` knows nothing about.

    Returns ``{actuator.name: temperatureOutMsg}`` for
    :class:`~spacemissionstudio.engine.results.ResultSet` recording, only
    for the wheels that actually have a motor-thermal model.

    Build journal: ``indices`` as for :func:`build_reaction_wheels`.
    """
    out_msgs: dict[str, object] = {}
    for idx, actuator in enumerate(actuator_configs):
        params = actuator.params
        if "motor_thermal_initial_temp_c" not in params:
            continue  # schema guarantees the other three keys are also absent when this one is
        mod = motorThermal.MotorThermal()
        mod.ModelTag = f"{tag}_{actuator.name}_motorThermal"
        mod.currentTemperature = float(params["motor_thermal_initial_temp_c"])
        mod.efficiency = float(params["motor_thermal_efficiency"])
        mod.ambientThermalResistance = float(params["motor_thermal_ambient_resistance_w_c"])
        mod.motorHeatCapacity = float(params["motor_thermal_heat_capacity_j_c"])
        # ambientTemperature alone has a real, physically reasonable
        # Basilisk-side default (0.0 C) and so stays optional even within
        # this otherwise-all-or-nothing group -- see schema's own comment.
        if "motor_thermal_ambient_temp_c" in params:
            mod.ambientTemperature = float(params["motor_thermal_ambient_temp_c"])
        mod.rwStateInMsg.subscribeTo(rw_state_effector.rwOutMsgs[idx])
        if build_journal.enabled():
            path = f"spacecraft[{sc_index}].actuators[{indices[idx] if indices is not None else idx}]"
            _journal_motor_thermal(mod, params, path, rw_state_effector, idx)
        scSim.AddModelToTask(task_name, mod)
        out_msgs[actuator.name] = mod.temperatureOutMsg
    return out_msgs


def _coerce_thruster_kwargs(params: dict) -> dict:
    kwargs = {k: v for k, v in params.items() if k not in ("r_B", "tHat_B", "thruster_type")}
    for key in _THRUSTER_FLOAT_KWARGS:
        if key in kwargs:
            kwargs[key] = float(kwargs[key])
    return kwargs


def build_thrusters(scSim, task_name: str, tag: str, sc_object, actuator_configs: list, sc_index: int = 0,
                    indices: list[int] | None = None):
    """Builds one thruster per ``ActuatorConfig(kind="thruster")`` entry via
    ``simIncludeThruster.thrusterFactory()`` (see that module for every
    accepted ``params`` key -- ``r_B``/``tHat_B``/``MaxThrust`` are required
    by schema validation, everything else is optional and defaults exactly
    as ``thrusterFactory.create()`` itself defaults). Returns
    ``(thruster_effector, thr_config_msg)`` for
    :func:`build_thruster_force_mapping`.

    ``thruster_type`` defaults to ``"Blank_Thruster"`` -- ``thrusterFactory``
    has no bare "custom" type the way ``rwFactory`` does (confirmed by
    reading ``simIncludeThruster.py`` directly: every named type method sets
    some defaults, and an UNRECOGNIZED type name makes ``create()`` call
    ``exit(1)`` -- not raise -- which would kill the whole GUI process, not
    just fail validation); ``Blank_Thruster`` is that module's own
    "no type-specific defaults, rely on kwargs" entry, the direct equivalent.
    Matches ``examples/scenarioAttitudeFeedback2T_TH.py``'s thruster setup.

    Build journal: ``indices`` gives each thruster's place in the
    spacecraft's ``actuators``.
    """
    thr_factory = simIncludeThruster.thrusterFactory()
    for actuator in actuator_configs:
        params = actuator.params
        r_B = [float(v) for v in params["r_B"]]
        tHat_B = [float(v) for v in params["tHat_B"]]
        thruster_type = params.get("thruster_type", "Blank_Thruster")
        kwargs = _coerce_thruster_kwargs(params)
        try:
            thr_factory.create(thruster_type, r_B, tHat_B, **kwargs)
        except SystemExit:  # thrusterFactory.create() calls exit(1) on settings it refuses (printing why)
            raise FswError(f"{tag}: Basilisk's thrusterFactory refused thruster {actuator.name!r} "
                           f"(thruster_type {thruster_type!r}); its reason is printed above or in the log") from None

    thruster_effector = thrusterDynamicEffector.ThrusterDynamicEffector()
    thruster_effector.ModelTag = f"{tag}_thrusters"
    thr_factory.addToSpacecraft(thruster_effector.ModelTag, thruster_effector, sc_object)
    if build_journal.enabled():
        _journal_thrusters(thruster_effector, actuator_configs, f"spacecraft[{sc_index}]", indices)
    # Same priority reasoning as build_reaction_wheels: must run before
    # mrpFeedback/thrForceMapping read anything derived from it this tick.
    scSim.AddModelToTask(task_name, thruster_effector, 20)
    thr_config_msg = thr_factory.getConfigMessage()
    return thr_factory, thruster_effector, thr_config_msg


def build_fuel_tank(scSim, task_name: str, tag: str, sc_object, thruster_effector, fuel_tank_config,
                    models: list | None = None, sc_index: int = 0):
    """Real propellant depletion for ``thruster_effector`` -- Basilisk's
    ``fuelTank`` state effector (``FuelTankModelUniformBurn``, the
    "fuel mass depletes directly, no slosh/CoM-within-tank modeling"
    model), tied to the thruster hardware via ``fuelTank.addThrusterSet()``
    so it reads the SAME mass-flow rate the thruster hardware already
    computes for its own physics each tick (``mDot = F / (steadyIsp *
    g0)``, confirmed directly in ``thrusterDynamicEffector.cpp``) and
    depletes ``hub.mHub`` by exactly that amount -- unlike
    ``engine.orbit_maintenance``'s hand-rolled Python propellant
    bookkeeping (an explicit-Euler rocket-equation estimate fed back into
    ``hub.mHub`` manually, used for station-keeping/phasing/
    constant-thrust burns), this is Basilisk's own effector, including
    the resulting center-of-mass shift as propellant depletes. Matches
    ``examples/MultiSatBskSim/modelsMultiSat/BSK_MultiSatDynamics.py``'s
    own ``SetFuelTank()``.

    ``schema.scenario.FuelTankConfig.tank_position_b_m`` is the tank's
    OWN position in the body frame (``setR_TB_B``) -- a materially
    different vector from the thruster nozzle positions
    (``ActuatorConfig(kind="thruster").params["r_B"]``) already set in
    :func:`build_thrusters`; both matter for a fully physical model (the
    nozzle position for thrust/torque, the tank position for the
    propellant's own contribution to the hub's center of mass), so
    neither can stand in for the other.

    Returns the ``fuelTank.FuelTank()`` state effector itself (its
    ``fuelTankOutMsg`` -- a real ``FuelTankMsgPayload`` -- is what
    ``engine.service`` records for the ``{name}.fuel_mass_remaining``
    result series).

    ``sc_index`` is for the build journal only.
    """
    tank_model = fuelTank.FuelTankModelUniformBurn()
    tank_model.propMassInit = float(fuel_tank_config.propellant_mass_kg)
    tank_model.maxFuelMass = float(fuel_tank_config.max_propellant_mass_kg)
    tank_model.r_TcT_TInit = [[0.0], [0.0], [0.0]]

    tank = fuelTank.FuelTank()
    tank.ModelTag = f"{tag}_fuelTank"
    tank.setTankModel(tank_model)
    tank.setR_TB_B([[float(v)] for v in fuel_tank_config.tank_position_b_m])
    tank.addThrusterSet(thruster_effector)

    sc_object.addStateEffector(tank)
    if build_journal.enabled():
        _journal_fuel_tank(tank, tank_model, thruster_effector, sc_object, f"spacecraft[{sc_index}].fuel_tank")
    scSim.AddModelToTask(task_name, tank, 20)
    if models is not None:  # the caller keeps the tank model (a Monte Carlo propellant dispersion's target, MC-47)
        models.append(tank_model)
    return tank


def build_thruster_force_mapping(scSim, task_name: str, tag: str, mrp_feedback_module, thr_config_msg,
                                  veh_config_msg, thruster_effector, scenario=None):
    """Maps ``mrpFeedback``'s 3D torque command onto individual thruster
    on-times: ``thrForceMapping`` (torque -> per-thruster force) followed by
    ``thrFiringSchmitt`` (force -> Schmitt-trigger on-time logic), connected
    to the thruster hardware's command input. ``thrForceSign = 1`` and
    Schmitt-trigger ``thrMinFireTime``/``level_on``/``level_off`` are the
    parameters ``flight_software.thruster_min_fire_time_s``,
    ``thruster_level_on`` and ``thruster_level_off`` for ``scenario``
    (``config.parameters``); their defaults match
    ``examples/scenarioAttitudeFeedback2T_TH.py``'s single-cluster (ACS
    -only) case -- this app only ever builds one thruster cluster per
    spacecraft, never that example's separate ACS/DV split.
    """
    force_mapping = thrForceMapping.thrForceMapping()
    force_mapping.ModelTag = f"{tag}_thrForceMapping"
    force_mapping.controlAxes_B = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    force_mapping.thrForceSign = 1
    force_mapping.cmdTorqueInMsg.subscribeTo(mrp_feedback_module.cmdTorqueOutMsg)
    force_mapping.thrConfigInMsg.subscribeTo(thr_config_msg)
    force_mapping.vehConfigInMsg.subscribeTo(veh_config_msg)
    if build_journal.enabled():
        _journal_force_mapping(force_mapping, f"{mrp_feedback_module.ModelTag}.cmdTorqueOutMsg", desaturation=False)
    scSim.AddModelToTask(task_name, force_mapping)

    firing_logic = thrFiringSchmitt.thrFiringSchmitt()
    firing_logic.ModelTag = f"{tag}_thrFiringSchmitt"
    firing_logic.thrMinFireTime = registry.value("flight_software.thruster_min_fire_time_s", scenario)  # [s]
    # [-] duty-cycle fractions (of thrMinFireTime) above which a thruster turns on, below which it turns off
    firing_logic.level_on = registry.value("flight_software.thruster_level_on", scenario)
    firing_logic.level_off = registry.value("flight_software.thruster_level_off", scenario)
    firing_logic.thrConfInMsg.subscribeTo(thr_config_msg)
    firing_logic.thrForceInMsg.subscribeTo(force_mapping.thrForceCmdOutMsg)
    if build_journal.enabled():
        _journal_schmitt(firing_logic, force_mapping)
    scSim.AddModelToTask(task_name, firing_logic)

    thruster_effector.cmdsInMsg.subscribeTo(firing_logic.onTimeOutMsg)
    if build_journal.enabled():
        build_journal.record(thruster_effector, "cmdsInMsg", f"{firing_logic.ModelTag}.onTimeOutMsg",
                             build_journal.ENGINE_DEFAULT, "engine.fsw: the Schmitt trigger's on-times")
    return force_mapping, firing_logic


def build_momentum_dumping(scSim, task_name: str, tag: str, rw_config_msg, rw_speed_out_msg, thr_config_msg,
                            veh_config_msg, thruster_effector, config, sc_index: int = 0):
    """Reaction-wheel momentum desaturation via thrusters --
    ``thrMomentumManagement`` (how much momentum to dump) ->
    ``thrForceMapping`` (momentum -> per-thruster impulse, ``angErrThresh``
    set above pi to disable the torque-command scaling that module
    normally does -- see its own docs, this is the documented way to reuse
    it for an impulse rather than a torque) -> ``thrMomentumDumping``
    (impulse -> thruster on-times), connected to the SAME thruster
    hardware :func:`build_thrusters` already built. Matches
    ``examples/scenarioMomentumDumping.py`` exactly (module names,
    attribute names, message wiring).

    This is a SEPARATE signal path from :func:`build_thruster_force_mapping`
    -- the two are never built for the same spacecraft (one is for primary
    attitude control via thrusters, this one is for desaturating reaction
    wheels that remain in control via :func:`build_rw_motor_torque`; see
    ``schema.scenario.MomentumDumpingConfig``'s docstring for why mixing
    "reaction_wheel" and "thruster" actuators is otherwise rejected).

    ``thrMomentumManagement`` decides once per ``Reset()``, on its first
    update with a wheel speed message to read: nothing else is needed.
    Basilisk 2.12 read an empty message there, so the engine reset the
    module a second time after the first step. Basilisk 2.13 corrected it,
    and the second reset would request the same dump twice (decision
    B213-2).
    ``sc_index`` is for the build journal only.
    """
    desat_control = thrMomentumManagement.thrMomentumManagement()
    desat_control.ModelTag = f"{tag}_thrMomentumManagement"
    desat_control.hs_min = config.hs_max  # [N*m*s] -- Basilisk's own field name, despite the schema's hs_max
    desat_control.rwSpeedsInMsg.subscribeTo(rw_speed_out_msg)
    desat_control.rwConfigDataInMsg.subscribeTo(rw_config_msg)
    if build_journal.enabled():
        _journal_momentum_management(desat_control, tag, f"spacecraft[{sc_index}].momentum_dumping")
    scSim.AddModelToTask(task_name, desat_control)

    force_mapping = thrForceMapping.thrForceMapping()
    force_mapping.ModelTag = f"{tag}_desatThrForceMapping"
    force_mapping.controlAxes_B = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    force_mapping.thrForceSign = 1
    # > pi: disables thrForceMapping's torque-magnitude output scaling,
    # the documented way to feed it an IMPULSE (from thrMomentumManagement)
    # rather than a torque command -- see examples/scenarioMomentumDumping.py's
    # own comment on this exact field for this exact reuse.
    force_mapping.angErrThresh = 3.15
    force_mapping.cmdTorqueInMsg.subscribeTo(desat_control.deltaHOutMsg)
    force_mapping.thrConfigInMsg.subscribeTo(thr_config_msg)
    force_mapping.vehConfigInMsg.subscribeTo(veh_config_msg)
    if build_journal.enabled():
        _journal_force_mapping(force_mapping, f"{desat_control.ModelTag}.deltaHOutMsg", desaturation=True)
    scSim.AddModelToTask(task_name, force_mapping)

    dumping = thrMomentumDumping.thrMomentumDumping()
    dumping.ModelTag = f"{tag}_thrMomentumDumping"
    dumping.maxCounterValue = config.max_counter_value
    dumping.thrMinFireTime = config.thr_min_fire_time
    dumping.thrusterConfInMsg.subscribeTo(thr_config_msg)
    dumping.deltaHInMsg.subscribeTo(desat_control.deltaHOutMsg)
    dumping.thrusterImpulseInMsg.subscribeTo(force_mapping.thrForceCmdOutMsg)
    if build_journal.enabled():
        _journal_dumping(dumping, desat_control, force_mapping, f"spacecraft[{sc_index}].momentum_dumping")
    scSim.AddModelToTask(task_name, dumping)

    thruster_effector.cmdsInMsg.subscribeTo(dumping.thrusterOnTimeOutMsg)
    if build_journal.enabled():
        build_journal.record(thruster_effector, "cmdsInMsg", f"{dumping.ModelTag}.thrusterOnTimeOutMsg",
                             build_journal.ENGINE_DEFAULT, "engine.fsw: the momentum dump's on-times")
    return desat_control, force_mapping, dumping


def build_mtb_desaturation(scSim, task_name: str, tag: str, sc_object, actuator_configs: list,
                            rw_motor_torque_module, rw_config_msg, rw_state_effector, mag_field_model, config,
                            sensor_configs: list = (), sensor_models: dict | None = None,
                            seed_links: list | None = None, sc_index: int = 0,
                            indices: list[int] | None = None, fsw_task_name: str | None = None):
    """Continuous reaction-wheel momentum management via magnetic torque
    bars: a dedicated magnetometer ("TAM") + ``tamComm`` (raw sensor-frame
    -> body-frame conversion) feed ``rodMomentumManagement``
    (:mod:`.rod_momentum`: the law of Basilisk's ``mtbMomentumManagement``
    with a solver that ends in every step, decision ROD-1),
    which sits BETWEEN ``rwMotorTorque`` and the RW hardware -- it reads
    the ORIGINAL commanded RW motor torque (``rwMotorTorqueInMsg``) and
    republishes a modified one (``rwMotorTorqueOutMsg``) that also biases
    each wheel toward ``config.wheel_speed_biases_rad_s`` using whatever
    magnetic torque ``MtbEffector`` can actually produce from the current
    field -- this function re-subscribes ``rw_state_effector``'s command
    input to that modified output, OVERRIDING the direct subscription
    :func:`build_rw_motor_torque` already made (safe: Basilisk resolves
    message subscriptions at ``InitializeSimulation()``, so the last
    ``subscribeTo()`` call before that wins). Matches
    ``examples/scenarioMtbMomentumManagement.py`` exactly.

    This dedicated TAM is intentionally separate from any user-configured
    ``"magnetometer"`` SensorConfig on the same spacecraft (see
    :func:`attach_sensors`) -- one is this control loop's own near-truth
    sensor (zero noise, matching the shipped example), the other is a
    user-visible, independently-configurable (and possibly noisy)
    instrument for navigation/results. Keeping them separate means a
    user's sensor noise setting can never silently degrade (or a removed
    sensor silently break) the desaturation control loop.

    A magnetometer fault reaches the loop (decision SF-1, the owner's
    choice of 2026-11-30 on TPL-B5): the first magnetometer in
    ``sensor_configs`` with a ``fault_mode`` other than "none" gives the
    TAM the same fault (:func:`_set_magnetometer_fault`), but not its
    noise or bias. When ``sensor_models`` and ``seed_links`` are given,
    ``(TAM, that magnetometer's module)`` is appended to ``seed_links``,
    so ``engine.seeds.link_seeds`` gives the TAM the sensor's seed and its
    spikes come at the same steps. Without a faulted magnetometer the TAM
    is built as before.

    No equivalent of :func:`build_momentum_dumping`'s "prime one tick,
    then re-Reset()" dance is needed here -- confirmed by running this
    exact chain against a real Basilisk build (see this function's
    verification note in HISTORY.md): momentum management is a
    continuous proportional controller, not an event-triggered threshold
    -and-burst system, so it has no equivalent startup requirement.
    ``sc_index`` and ``indices`` (each torque rod's place in the
    spacecraft's ``actuators``) are for the build journal only.
    """
    mtb_configs = actuator_configs
    gt_hats = [[float(v) for v in a.params["gtHat_B"]] for a in mtb_configs]
    max_dipoles = [float(a.params["max_dipole_a_m2"]) for a in mtb_configs]

    mtb_config_payload = messaging.MTBArrayConfigMsgPayload()
    mtb_config_payload.numMTB = len(mtb_configs)
    # Row-major 3xN alignment matrix: all N bars' X components, then all N
    # Y components, then all N Z components -- matches
    # examples/scenarioMtbMomentumManagement.py's own GtMatrix_B layout.
    mtb_config_payload.GtMatrix_B = (
        [g[0] for g in gt_hats] + [g[1] for g in gt_hats] + [g[2] for g in gt_hats]
    )
    mtb_config_payload.maxMtbDipoles = max_dipoles
    mtb_params_msg = messaging.MTBArrayConfigMsg().write(mtb_config_payload)

    mtb_effector = MtbEffector.MtbEffector()
    mtb_effector.ModelTag = f"{tag}_mtbEffector"
    sc_object.addDynamicEffector(mtb_effector)
    scSim.AddModelToTask(task_name, mtb_effector)

    env_index = len(mag_field_model.scStateInMsgs)
    mag_field_model.addSpacecraftToModel(sc_object.scStateOutMsg)

    tam = magnetometer.Magnetometer()
    tam.ModelTag = f"{tag}_desatTAM"
    tam.senNoiseStd = [0.0, 0.0, 0.0]
    faulted = next((s for s in sensor_configs if s.kind == "magnetometer" and has_fault(s)), None)
    if faulted is not None:  # the fault reaches momentum management (decision SF-1)
        _set_magnetometer_fault(tam, faulted.params, tag, faulted.name)
        if sensor_models and seed_links is not None and faulted.name in sensor_models:
            seed_links.append((tam, sensor_models[faulted.name]))
    tam.stateInMsg.subscribeTo(sc_object.scStateOutMsg)
    tam.magInMsg.subscribeTo(mag_field_model.envOutMsgs[env_index])
    if build_journal.enabled():
        _journal_desat_tam(tam, mag_field_model, env_index, sc_object, f"spacecraft[{sc_index}]", sensor_configs,
                           faulted)
    scSim.AddModelToTask(task_name, tam)

    tam_comm_mod = tamComm.tamComm()
    tam_comm_mod.ModelTag = f"{tag}_tamComm"
    tam_comm_mod.dcm_BS = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
    tam_comm_mod.tamInMsg.subscribeTo(tam.tamDataOutMsg)
    if build_journal.enabled():
        build_journal.record(tam_comm_mod, "dcm_BS", list(tam_comm_mod.dcm_BS), build_journal.ENGINE_DEFAULT,
                             "engine.fsw: identity, the TAM's frame is the body frame")
        build_journal.record(tam_comm_mod, "tamInMsg", f"{tam.ModelTag}.tamDataOutMsg", build_journal.ENGINE_DEFAULT,
                             "engine.fsw: the TAM of momentum management")
    # The effector and the TAM are in ``task_name``; tamComm and momentum management are flight
    # software, in ``fsw_task_name`` when it has a task of its own (decision TRATE-3).
    scSim.AddModelToTask(fsw_task_name or task_name, tam_comm_mod)

    mtb_management = rod_momentum.module()
    mtb_management.ModelTag = f"{tag}_mtbMomentumManagement"  # the name of Basilisk's module (decision ROD-3)
    mtb_management.wheelSpeedBiases = [float(v) for v in config.wheel_speed_biases_rad_s]
    mtb_management.cGain = config.c_gain
    mtb_management.rwParamsInMsg.subscribeTo(rw_config_msg)
    mtb_management.mtbParamsInMsg.subscribeTo(mtb_params_msg)
    mtb_management.tamSensorBodyInMsg.subscribeTo(tam_comm_mod.tamOutMsg)
    mtb_management.rwSpeedsInMsg.subscribeTo(rw_state_effector.rwSpeedOutMsg)
    mtb_management.rwMotorTorqueInMsg.subscribeTo(rw_motor_torque_module.rwMotorTorqueOutMsg)
    if build_journal.enabled():
        _journal_mtb_management(mtb_management, config, f"spacecraft[{sc_index}].magnetic_momentum_management",
                                tam_comm_mod, rw_motor_torque_module, rw_state_effector)
    scSim.AddModelToTask(fsw_task_name or task_name, mtb_management)

    rw_state_effector.rwMotorCmdInMsg.subscribeTo(mtb_management.rwMotorTorqueOutMsg)
    if build_journal.enabled():
        build_journal.record(rw_state_effector, "rwMotorCmdInMsg", f"{mtb_management.ModelTag}.rwMotorTorqueOutMsg",
                             build_journal.FIELD, f"spacecraft[{sc_index}].magnetic_momentum_management (the "
                             "command with the torque rods' share, after rwMotorTorque)")

    mtb_effector.mtbCmdInMsg.subscribeTo(mtb_management.mtbCmdOutMsg)
    mtb_effector.mtbParamsInMsg.subscribeTo(mtb_params_msg)
    mtb_effector.magInMsg.subscribeTo(mag_field_model.envOutMsgs[env_index])
    if build_journal.enabled():
        _journal_torque_rods(mtb_effector, mtb_config_payload, mtb_configs, f"spacecraft[{sc_index}]", indices,
                             "stand-alone MTBArrayConfigMsg", mtb_management, mag_field_model, env_index)

    return mtb_effector, mtb_management


def build_rw_motor_torque(scSim, task_name: str, tag: str, mrp_feedback_module, rw_config_msg, rw_state_effector):
    """Maps ``mrpFeedback``'s 3D torque command onto individual RW motor
    torques (all three body axes controlled) and connects the result to
    the RW hardware's command input. Matches
    ``examples/scenarioAttitudeFeedbackRW.py``.
    """
    mod = rwMotorTorque.rwMotorTorque()
    mod.ModelTag = f"{tag}_rwMotorTorque"
    mod.controlAxes_B = [1, 0, 0, 0, 1, 0, 0, 0, 1]
    mod.rwParamsInMsg.subscribeTo(rw_config_msg)
    mod.vehControlInMsg.subscribeTo(mrp_feedback_module.cmdTorqueOutMsg)
    scSim.AddModelToTask(task_name, mod)
    rw_state_effector.rwMotorCmdInMsg.subscribeTo(mod.rwMotorTorqueOutMsg)
    if build_journal.enabled():
        _journal_rw_motor_torque(mod, mrp_feedback_module, rw_state_effector)
    return mod


def build_ground_location(scSim, task_name: str, gs_config, central_body_radius_m: float, planet_state_out_msg,
                           sc_state_out_msgs: list, central_body: str = "earth"):
    """One ``groundLocation.GroundLocation`` per
    :class:`schema.scenario.GroundStationConfig`. Matches
    ``examples/scenarioAttLocPoint.py``. Its ``currentGroundStateOutMsg`` is
    what ``locationPointing`` targets (:func:`build_guidance`).

    The site is placed with ``specifyLocationPCPF`` at its position on the
    reference surface of :func:`engine.geodesy.ellipsoid_for` (WGS-84 for
    Earth, ECSS-E-ST-10-09C 5.4.6a): ``specifyLocation`` would put a
    geodetic latitude on a sphere, up to about 21 km off for Earth.

    ``engine.service`` calls this BEFORE any spacecraft exist (ground
    stations don't depend on them), so ``sc_state_out_msgs`` is normally
    ``[]`` here -- access analysis (populating ``accessOutMsgs``) is added
    in a second pass once every spacecraft is built, via
    :func:`add_access_analysis`.
    """
    gl = groundLocation.GroundLocation()
    gl.ModelTag = f"groundStation_{gs_config.name}"
    gl.planetRadius = central_body_radius_m
    ellipsoid = geodesy.ellipsoid_for(central_body, central_body_radius_m)
    r_LP_P = geodesy.geodetic_to_pcpf(np.radians(gs_config.latitude_deg), np.radians(gs_config.longitude_deg),
                                      gs_config.altitude_m, ellipsoid)
    gl.specifyLocationPCPF(r_LP_P)
    gl.minimumElevation = np.radians(gs_config.min_elevation_deg)
    gl.maximumRange = -1.0  # no maximum slant range
    gl.planetInMsg.subscribeTo(planet_state_out_msg)
    for sc_state_out_msg in sc_state_out_msgs:
        gl.addSpacecraftToModel(sc_state_out_msg)
    scSim.AddModelToTask(task_name, gl)
    return gl


def add_access_analysis(ground_location, sc_objects: list) -> None:
    """Phase 3: calls ``addSpacecraftToModel`` on ``ground_location`` for
    every spacecraft in ``sc_objects``, in order -- populates
    ``ground_location.accessOutMsgs[i]`` (index == this call's position in
    ``sc_objects``, verified the same way as ``magneticFieldWMM``'s
    ``envOutMsgs`` indexing in :func:`build_magnetic_field_wmm`) for
    ``engine.service`` to record as ``hasAccess``/``slantRange``/
    ``elevation``/``azimuth`` time series. Safe to call once per ground
    station for the scenario's full spacecraft list -- each
    ``GroundLocation`` keeps its own independent ``accessOutMsgs`` index
    sequence, so calling this for several stations against the same
    ``sc_objects`` list does not cross-contaminate indices.
    """
    for sc_object in sc_objects:
        ground_location.addSpacecraftToModel(sc_object.scStateOutMsg)


def build_magnetic_field_wmm(scSim, task_name: str, planet_state_out_msg, central_body_radius_m: float,
                             epoch_in_msg=None):
    """One shared ``magneticFieldWMM`` environment model for the whole
    Earth as the central body (Mercury and Jupiter: ``engine.magnetic_dipole``); every
    spacecraft with a ``magnetometer`` sensor calls
    ``addSpacecraftToModel`` on this SAME instance and reads back its own
    indexed ``envOutMsgs[i]`` entry (index == call order, verified via
    ``magneticFieldWMM``'s own unit test).

    ``epoch_in_msg`` (the gravity factory's epoch message) sets the date
    the field is evaluated at. Without it Basilisk uses its default epoch,
    2019-01-01, whatever the scenario's date (audit M1).
    """
    from Basilisk.utilities.supportDataTools.dataFetcher import DataFile

    from . import kernels

    mod = magneticFieldWMM.MagneticFieldWMM()
    mod.ModelTag = "magneticFieldWMM"
    mod.configureWMMFile(str(kernels.cached_path(DataFile.MagneticFieldData.WMM)))  # no download (F-16)
    mod.planetRadius = central_body_radius_m
    mod.planetPosInMsg.subscribeTo(planet_state_out_msg)
    if epoch_in_msg is not None:
        mod.epochInMsg.subscribeTo(epoch_in_msg)
    scSim.AddModelToTask(task_name, mod)
    return mod


def set_sensor_thermal_flux(thermal_models: list, solar_flux_w_m2: float) -> None:
    """Scales each ``(sensorThermal module, raw inputs)`` from
    :func:`attach_sensors` so its heat balance uses ``solar_flux_w_m2``
    (see :func:`engine.environment_models.sensor_thermal_inputs`)."""
    for mod, (absorptivity, emissivity, power_draw_w, mass_kg) in thermal_models:
        corrected = environment_models.sensor_thermal_inputs(absorptivity, emissivity, power_draw_w, mass_kg,
                                                             solar_flux_w_m2)
        mod.sensorAbsorptivity = corrected.absorptivity
        mod.sensorEmissivity = corrected.emissivity
        mod.sensorPowerDraw = corrected.power_draw_w
        mod.sensorMass = corrected.mass_kg


def attach_sensors(scSim, task_name: str, tag: str, sc_object, sensor_configs: list,
                    sun_state_out_msg=None, mag_field_model=None, sun_eclipse_in_msg=None,
                    solar_flux_w_m2: float = environment_models.TOTAL_SOLAR_IRRADIANCE_W_M2,
                    thermal_models: list | None = None, albedo_msgs: dict | None = None,
                    sensor_models: dict | None = None, sc_index: int = 0,
                    links: dict | None = None, record_interval_s: float = 0.0) -> dict[str, object]:
    """Builds every :class:`schema.scenario.SensorConfig` entry for one
    spacecraft and returns ``{sensor.name: output_message}`` for
    :class:`~spacemissionstudio.engine.results.ResultSet` recording.
    ``sun_state_out_msg``/``mag_field_model`` are ``None`` unless the
    scenario actually provides them (see ``engine.service`` for the
    preconditions -- "sun" SPICE-tracked, a central body with a magnetic
    field model respectively);
    a ``coarse_sun_sensor``/``magnetometer``/``thermal`` entry without the
    matching precondition raises :class:`FswError` with a specific message
    rather than silently building a sensor that would output nothing.
    ``sun_eclipse_in_msg`` (also ``None`` unless provided) is the
    spacecraft's eclipse message, for ``"thermal"`` and
    ``coarse_sun_sensor`` entries; ``albedo_msgs`` (from :func:`build_albedo`)
    adds the planet's reflected light to each ``coarse_sun_sensor``. Each ``"thermal"`` sensor is appended to
    ``thermal_models`` (when given) as ``(module, raw inputs)``, so
    :func:`set_sensor_thermal_flux` can apply another solar flux later.
    Each ``coarse_sun_sensor`` and ``magnetometer`` module is put in
    ``sensor_models`` (when given) by the sensor's name, so the flight
    software's copies of a faulted sensor can take its seed
    (:func:`build_css_sun_estimation`, :func:`build_mtb_desaturation`).

    A ``gnss_receiver`` or ``fine_sun_sensor`` (schema 18,
    :mod:`engine.sensor_models`) is an SMS module that logs its own
    outputs every ``record_interval_s``: its entry in the returned dict is
    the module, not a message. An ``accelerometer`` is Basilisk's
    ``imuSensor`` with its gyro unused (decision SEN-3).

    Build journal: ``sc_index`` is the spacecraft's place in the
    scenario; ``links`` the names of ``sun_state_out_msg`` and
    ``sun_eclipse_in_msg`` (``"sun"``, ``"eclipse"``).
    """
    out_msgs: dict[str, object] = {}
    journal_on, links = build_journal.enabled(), links or {}
    for sensor_index, sensor in enumerate(sensor_configs):
        params = sensor.params
        at = f"spacecraft[{sc_index}].sensors[{sensor_index}]"
        if sensor.kind == "star_tracker":
            mod = starTracker.StarTracker()
            mod.ModelTag = f"{tag}_{sensor.name}"
            mod.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
            noise_rad = np.radians(float(params.get("noise_arcsec", 0.0)) / 3600.0)
            mod.PMatrix = (noise_rad * np.eye(3)).tolist()
            # Device-interface realism (real user feedback, see this
            # function's own module docstring note below): a long-run
            # random-walk BOUND on the noise above -- real star trackers'
            # attitude-estimate noise is not pure white noise, it slowly
            # drifts (thermal/alignment effects) up to a bounded limit.
            # Basilisk's own StarTracker module already integrates
            # PMatrix-driven noise into a running bias every tick; without
            # a bound (walkBounds, this module's own default of all-zero)
            # that accumulated bias has nowhere further to grow anyway, so
            # this is a purely ADDITIVE realism knob (enables a bounded
            # long-term drift), not a fix for an existing default.
            walk_bound_arcsec = params.get("bias_walk_bound_arcsec")
            if walk_bound_arcsec is not None:
                walk_bound_rad = np.radians(float(walk_bound_arcsec) / 3600.0)
                mod.walkBounds = [walk_bound_rad] * 3
            if journal_on:
                _journal_star_tracker(mod, params, at, sc_object)
            scSim.AddModelToTask(task_name, mod)
            out_msgs[sensor.name] = mod.sensorOutMsg

        elif sensor.kind == "imu":
            mod = imuSensor.ImuSensor()
            mod.ModelTag = f"{tag}_{sensor.name}"
            mod.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
            gyro_noise = float(params.get("gyro_noise_rad_s", 0.0))
            accel_noise = float(params.get("accel_noise_m_s2", 0.0))
            mod.PMatrixGyro = (gyro_noise * np.eye(3)).tolist()
            mod.PMatrixAccel = (accel_noise * np.eye(3)).tolist()
            # Device-interface realism: fixed sensor bias (senRotBias/
            # senTransBias -- Basilisk's ImuSensor applies these every
            # tick automatically, no separate enable flag needed, same as
            # every other *.applySensorErrors()-internal field below),
            # output saturation (senRotMax/senTransMax -- Basilisk's own
            # default, 1e6, is effectively unbounded unless overridden
            # smaller), and encoder quantization (setLSBs -- the real
            # finite resolution of the ADC/encoder digitizing the
            # analog sensor signal, 0.0 meaning Basilisk's own
            # "effectively continuous, no quantization" default).
            gyro_bias = params.get("gyro_bias_rad_s")
            if gyro_bias is not None:
                mod.senRotBias = [[float(v)] for v in gyro_bias]
            accel_bias = params.get("accel_bias_m_s2")
            if accel_bias is not None:
                mod.senTransBias = [[float(v)] for v in accel_bias]
            if "gyro_saturation_rad_s" in params:
                mod.senRotMax = float(params["gyro_saturation_rad_s"])
            if "accel_saturation_m_s2" in params:
                mod.senTransMax = float(params["accel_saturation_m_s2"])
            gyro_lsb = float(params.get("gyro_lsb_rad_s", 0.0))
            accel_lsb = float(params.get("accel_lsb_m_s2", 0.0))
            if gyro_lsb or accel_lsb:
                mod.setLSBs(accel_lsb, gyro_lsb)
            if journal_on:
                _journal_imu(mod, params, at, sc_object)
            scSim.AddModelToTask(task_name, mod)
            out_msgs[sensor.name] = mod.sensorOutMsg

        elif sensor.kind == "coarse_sun_sensor":
            if sun_state_out_msg is None:
                raise FswError(
                    f"{tag}: coarse_sun_sensor {sensor.name!r} needs 'sun' to be SPICE-tracked -- add 'sun' to "
                    "gravity.third_body_perturbers (or set it as gravity.central_body)"
                )
            mod = coarseSunSensor.CoarseSunSensor()
            mod.ModelTag = f"{tag}_{sensor.name}"
            mod.nHat_B = [float(v) for v in params["nHat_B"]]  # required, schema-validated
            # params["fov_deg"] is the FULL field of view (see
            # gui.sensor_actuator_editor's "full field of view [deg]" label),
            # but CoarseSunSensor.fov is the HALF angle from boresight
            # (coarseSunSensor.cpp gates on signal >= cos(fov), i.e. fov is
            # the max off-boresight angle) -- halve it here or every CSS
            # would silently accept twice the field of view the user asked for.
            mod.fov = np.radians(float(params.get("fov_deg", 90.0)) / 2.0)
            mod.senNoiseStd = float(params.get("noise_std", 0.0))
            # Device-interface realism: fixed bias (senBias), output
            # saturation (maxOutput/minOutput -- Basilisk's own defaults,
            # 1e6/0.0, already clip to a sane non-negative cosine-law
            # range), and an explicit hardware FAULT mode -- a real
            # CoarseSunSensor-native enum (CSSFaultState), not invented
            # here: "stuck_current" freezes the output at whatever it last
            # read; "stuck_max" forces it to 1.0 BEFORE this same tick's
            # own saturation_max/scaleFactor still apply on top (so a
            # saturation_max below 1.0 clips it further -- confirmed
            # directly against coarseSunSensor.cpp's own UpdateState()
            # ordering: applySensorErrors() runs the fault override,
            # THEN scaleSensorValues()/applySaturation() run after);
            # "stuck_rand" freezes it at one random value for the whole
            # run; "random" replaces every sample with fresh noise of
            # faultNoiseStd. "none" maps to the enum's real NOMINAL
            # value, NOT CSSFAULT_OFF -- a real, confirmed-the-hard-way
            # gotcha: CSSFAULT_OFF is itself a FAULT (coarseSunSensor.h's
            # own comment: "CSS measurement is set to 0 for all future
            # time"), not "no fault"; `NOMINAL` is the separate,
            # differently-named enum member that actually means normal
            # operation (and doesn't contain the substring "FAULT", easy
            # to miss when enumerating the module's own fault constants).
            mod.senBias = float(params.get("bias", 0.0))
            if "saturation_max" in params:
                mod.maxOutput = float(params["saturation_max"])
            if "saturation_min" in params:
                mod.minOutput = float(params["saturation_min"])
            _set_css_fault(mod, params, tag, sensor.name)
            mod.sunInMsg.subscribeTo(sun_state_out_msg)
            mod.stateInMsg.subscribeTo(sc_object.scStateOutMsg)
            # Optional in coarseSunSensor.cpp, but unlinked its
            # illuminationFactor stays 1.0: the sensor would read the Sun
            # through the planet in eclipse.
            if sun_eclipse_in_msg is not None:
                mod.sunEclipseInMsg.subscribeTo(sun_eclipse_in_msg)
            if albedo_msgs:  # light the planet reflects (build_albedo), added to the sensor's signal
                mod.albedoInMsg.subscribeTo(albedo_msgs[sensor.name])
            if journal_on:
                css_names = [item.name for item in sensor_configs if item.kind == "coarse_sun_sensor"]
                albedo_link = f"{tag}_albedo.albOutMsgs[{css_names.index(sensor.name)}]" if albedo_msgs else None
                _journal_css(mod, params, at, sc_object,
                             {**links, "eclipse": links.get("eclipse") if sun_eclipse_in_msg is not None else None},
                             albedo_link)
            scSim.AddModelToTask(task_name, mod)
            out_msgs[sensor.name] = mod.cssDataOutMsg
            if sensor_models is not None:
                sensor_models[sensor.name] = mod

        elif sensor.kind == "magnetometer":
            out_msgs[sensor.name] = _attach_magnetometer(scSim, task_name, tag, sc_object, sensor, params, at,
                                                         journal_on, mag_field_model, sensor_models)

        elif sensor.kind == "thermal":
            if sun_state_out_msg is None:
                raise FswError(
                    f"{tag}: thermal sensor {sensor.name!r} needs 'sun' to be SPICE-tracked -- add 'sun' to "
                    "gravity.third_body_perturbers (or set it as gravity.central_body)"
                )
            mod = sensorThermal.SensorThermal()
            mod.ModelTag = f"{tag}_{sensor.name}"
            mod.nHat_B = [float(v) for v in params["nHat_B"]]  # required, schema-validated
            mod.sensorArea = float(params["area_m2"])  # required, schema-validated
            mod.sensorAbsorptivity = float(params["absorptivity"])  # required, schema-validated
            mod.sensorEmissivity = float(params["emissivity"])  # required, schema-validated
            # mass_kg/specific_heat_j_kg_k/initial_temp_c/power_draw_w all
            # have real, physically reasonable Basilisk-side defaults (1
            # kg, 890 J/kg/K aluminum, 30 C, 0 W) -- only overridden when set.
            if "mass_kg" in params:
                mod.sensorMass = float(params["mass_kg"])
            if "specific_heat_j_kg_k" in params:
                mod.sensorSpecificHeat = float(params["specific_heat_j_kg_k"])
            if "initial_temp_c" in params:
                mod.T_0 = float(params["initial_temp_c"])
            if "power_draw_w" in params:
                mod.sensorPowerDraw = float(params["power_draw_w"])
            # sensorThermal's own solar flux (1366 W/m^2 at any distance)
            # is not settable: scale its inputs so the heat balance uses
            # the given one (ECSS-E-ST-10-04C 6.2.1a;
            # engine.environment_models).
            thermal_model = (mod, (mod.sensorAbsorptivity, mod.sensorEmissivity, mod.sensorPowerDraw,
                                   mod.sensorMass))
            set_sensor_thermal_flux([thermal_model], solar_flux_w_m2)
            if thermal_models is not None:
                thermal_models.append(thermal_model)
            mod.sunInMsg.subscribeTo(sun_state_out_msg)
            mod.stateInMsg.subscribeTo(sc_object.scStateOutMsg)
            # Optional, confirmed directly against sensorThermal.cpp's own
            # readMessages(): illuminationFactor simply stays its
            # constructor default of 1.0 ("always fully lit") if this is
            # left unconnected, rather than erroring -- unlike sunInMsg/
            # stateInMsg, which Reset() hard-exits the process over if
            # unlinked (both always subscribed above, so never an issue
            # here).
            if sun_eclipse_in_msg is not None:
                mod.sunEclipseInMsg.subscribeTo(sun_eclipse_in_msg)
            scSim.AddModelToTask(task_name, mod)
            true_temp_msg = mod.temperatureOutMsg

            # Device-interface realism, same shape as every other sensor
            # in this function: an OPTIONAL measurement noise/bias/fault
            # layer, chained onto the true-physics output above via a
            # separate Basilisk module (tempMeasurement.TempMeasurement,
            # confirmed against that module's own .cpp: senBias is always
            # additive regardless of faultState, matching every other
            # sensor's own bias field in this function; TEMP_FAULT_BIASED/
            # TEMP_FAULT_GAUSS_MARKOV are real enum members but have no
            # distinct effect in applySensorErrors() beyond the always
            # -applied noise/bias above, so they're deliberately not
            # exposed here -- only the fault modes that actually do
            # something different are, matching magnetometer's own
            # "none"/"stuck_current"/"stuck_value"/"spiking" naming).
            measurement_bias_c = params.get("measurement_bias_c")
            measurement_noise_std_c = params.get("measurement_noise_std_c")
            measurement_walk_bound_c = params.get("measurement_walk_bound_c")
            measurement_fault_mode = params.get("measurement_fault_mode", "none")
            temp_fault_states = {
                "none": tempMeasurement.TEMP_FAULT_NOMINAL,
                "stuck_current": tempMeasurement.TEMP_FAULT_STUCK_CURRENT,
                "stuck_value": tempMeasurement.TEMP_FAULT_STUCK_VALUE,
                "spiking": tempMeasurement.TEMP_FAULT_SPIKING,
            }
            needs_measurement_layer = (
                measurement_bias_c is not None or measurement_noise_std_c is not None
                or measurement_walk_bound_c is not None or measurement_fault_mode != "none"
            )
            out_msg, meas = true_temp_msg, None
            if needs_measurement_layer:
                # measurement_fault_mode is already schema-validated to be
                # one of temp_fault_states' keys (or "none") by
                # SpacecraftConfig.validate() -- no raise needed here,
                # unlike coarse_sun_sensor/magnetometer above, which have
                # no equivalent schema-level check.
                meas = tempMeasurement.TempMeasurement()
                meas.ModelTag = f"{tag}_{sensor.name}_measurement"
                meas.tempInMsg.subscribeTo(true_temp_msg)
                if measurement_bias_c is not None:
                    meas.senBias = float(measurement_bias_c)
                if measurement_noise_std_c is not None:
                    meas.senNoiseStd = float(measurement_noise_std_c)
                if measurement_walk_bound_c is not None:
                    meas.walkBounds = float(measurement_walk_bound_c)
                meas.faultState = temp_fault_states[measurement_fault_mode]
                if "measurement_stuck_value_c" in params:
                    meas.stuckValue = float(params["measurement_stuck_value_c"])
                if "measurement_spike_probability" in params:
                    meas.spikeProbability = float(params["measurement_spike_probability"])
                if "measurement_spike_amount" in params:
                    meas.spikeAmount = float(params["measurement_spike_amount"])
                scSim.AddModelToTask(task_name, meas)
                out_msg = meas.tempOutMsg
            if journal_on:
                _journal_thermal(mod, meas, params, at, sc_object,
                                 {**links, "eclipse": links.get("eclipse") if sun_eclipse_in_msg is not None else None},
                                 solar_flux_w_m2)
            out_msgs[sensor.name] = out_msg

        elif sensor.kind == "accelerometer" or sensor.kind in sms_sensors.SMS_SENSOR_KINDS:
            out_msgs[sensor.name] = (
                _attach_accelerometer(scSim, task_name, tag, sc_object, sensor, params, at, journal_on)
                if sensor.kind == "accelerometer" else
                _attach_sms_sensor(scSim, task_name, tag, sc_object, sensor, params, at, journal_on,
                                   sun_state_out_msg, sun_eclipse_in_msg, links, record_interval_s))

        else:  # unreachable if SpacecraftConfig.validate() passed
            raise FswError(f"sensor {sensor.name!r} kind {sensor.kind!r} has no engine.fsw builder")

    return out_msgs


# -- Build journal (slices TR-R2-07 and TR-R2-08) -----------------------------
#
# Each helper records what one builder above set, after the builder set it
# and before the module goes to its task. The builders call them only when
# the journal is on (build_journal.enabled()). A link is the owner's tag and
# the message; a message that no module owns (a factory's configuration, a
# vehicle configuration) is named as such.

RW_CONFIG_LINK = "rwFactory.getConfigMessage()"  # the wheels' stand-alone RWArrayConfigMsg
THRUSTER_CONFIG_LINK = "thrusterFactory.getConfigMessage()"  # the thrusters' stand-alone THRArrayConfigMsg
VEHICLE_CONFIG_LINK = "stand-alone VehicleConfigMsg (engine.fsw.build_vehicle_config_msg)"


def _setting(module, attribute: str, value, path: str | None, default_note: str, unit: str = "") -> None:
    """Record ``value`` as FIELD ``path``, or as ENGINE_DEFAULT with
    ``default_note`` when ``path`` is None (the scenario does not give it)."""
    if path is None:
        build_journal.record(module, attribute, value, build_journal.ENGINE_DEFAULT, default_note, unit)
    else:
        build_journal.record(module, attribute, value, build_journal.FIELD, path, unit)


def _param_path(params: dict, at: str, key: str) -> str | None:
    """``<at>.params.<key>`` when ``params`` has ``key``, else None."""
    return f"{at}.params.{key}" if key in params else None


def _column(matrix) -> list[float]:
    """A column vector as Basilisk gives it (``[[x], [y], [z]]``) as a flat list."""
    return [float(row[0]) for row in matrix]


def _journal_nav(nav, sc_object, navigation_error, sc_index: int, sun_link: str | None) -> None:
    """Record what :func:`build_simple_nav` set on ``nav``. The error
    matrices are FIELD with a navigation error, else Basilisk's zeros."""
    record = build_journal.record
    record(nav, "scStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    if sun_link is not None:
        record(nav, "sunStateInMsg", sun_link, build_journal.ENGINE_DEFAULT,
               "engine.service: the Sun's SPICE state, for the Sun heading")
    unit = "m, m/s, MRP, rad/s, MRP, m/s (by state, three each)"
    matrix = [[float(v) for v in row] for row in nav.PMatrix]
    bounds = _column(nav.walkBounds)
    if navigation_error is None or not navigation_error.any_error:
        note = "simpleNav: zero, no error (no navigation_error: the true state)"
        record(nav, "PMatrix", matrix, build_journal.BASILISK_DEFAULT, note, unit)
        record(nav, "walkBounds", bounds, build_journal.BASILISK_DEFAULT, note, unit)
        return
    block = f"spacecraft[{sc_index}].navigation_error"
    names = list(vars(navigation_error))
    steps = [f"{block}.{name}" for prefix in _NAV_STATE_INDEX for name in names if name.startswith(f"{prefix}_step_")]
    limits = [f"{block}.{name}" for prefix in _NAV_STATE_INDEX for name in names
              if name.startswith(f"{prefix}_bound_")]
    conversion = "deg to MRP as tan(angle/4), deg/s to rad/s; engine.fsw.navigation_error_matrices"
    record(nav, "PMatrix", matrix, build_journal.FIELD,
           f"{', '.join(steps)} (the diagonal: each channel's step on its three axes; {conversion})", unit)
    record(nav, "walkBounds", bounds, build_journal.FIELD,
           f"{', '.join(limits)} (each channel's bound on its three axes; {conversion})", unit)
    if navigation_error.seed is not None:
        record(nav, "RNGSeed", int(nav.RNGSeed), build_journal.FIELD, f"{block}.seed")


def _journal_tracking_error(err, nav, reference_link: str) -> None:
    """Record what :func:`_wrap_with_att_tracking_error` set on ``err``."""
    record = build_journal.record
    record(err, "attNavInMsg", f"{nav.ModelTag}.attOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the navigation's attitude")
    record(err, "attRefInMsg", reference_link, build_journal.ENGINE_DEFAULT, "engine.fsw: the guidance's reference")
    record(err, "sigma_R0R", list(err.sigma_R0R), build_journal.BASILISK_DEFAULT,
           "attTrackingError: no offset from the reference")


def _journal_guidance(mod, fsw_mode: str, fsw_params: dict, nav, tag: str, sc_index: int,
                      param_paths: dict | None, sun_override) -> None:
    """Record what :func:`build_guidance` set on the guidance module ``mod``
    of ``fsw_mode``. A key of ``fsw_params`` is FIELD (its path from
    ``param_paths`` or ``spacecraft[i].fsw_params``); a key that is not
    given is ENGINE_DEFAULT."""
    record = build_journal.record

    def path_of(key: str) -> str | None:
        if param_paths is not None:
            return param_paths.get(key)
        return f"spacecraft[{sc_index}].fsw_params.{key}" if key in fsw_params else None

    attitude, translation = f"{nav.ModelTag}.attOutMsg", f"{nav.ModelTag}.transOutMsg"
    if fsw_mode == "inertial3D":
        _setting(mod, "sigma_R0N", list(mod.sigma_R0N), path_of("sigma_R0N"),
                 "engine.fsw: [0, 0, 0], the inertial frame")
    elif fsw_mode in ("hillPoint", "velocityPoint"):
        if fsw_mode == "velocityPoint":
            record(mod, "mu", mod.mu, build_journal.FIELD, "gravity.central_body (the gravity body's mu)",
                   unit="m^3/s^2")
        record(mod, "transNavInMsg", translation, build_journal.ENGINE_DEFAULT,
               "engine.fsw: the navigation's position and velocity, relative to the central body (no celBodyInMsg)")
    elif fsw_mode == "sunSafePoint":
        _setting(mod, "sHatBdyCmd", list(mod.sHatBdyCmd), path_of("sHatBdyCmd"), "engine.fsw: [0, 0, 1]")
        _setting(mod, "minUnitMag", mod.minUnitMag, path_of("min_unit_mag"), "engine.fsw: 0.1")
        _setting(mod, "sunAxisSpinRate", mod.sunAxisSpinRate, path_of("sun_axis_spin_rate_rad_s"),
                 "engine.fsw: 0, no spin about the Sun heading", unit="rad/s")
        if sun_override is not None:
            record(mod, "sunDirectionInMsg", f"{tag}_cssWlsEst.navStateOutMsg", build_journal.FIELD,
                   f"spacecraft[{sc_index}].fsw_params.use_css_estimation (the estimate from the sun sensors)")
        else:
            record(mod, "sunDirectionInMsg", attitude, build_journal.ENGINE_DEFAULT,
                   "engine.fsw: the navigation's Sun heading")
        record(mod, "imuInMsg", attitude, build_journal.ENGINE_DEFAULT, "engine.fsw: the navigation's body rate")
    elif fsw_mode == "locationPointing":
        _setting(mod, "pHat_B", list(mod.pHat_B), path_of("pHat_B"), "engine.fsw: [0, 0, 1]")
        record(mod, "useBoresightRateDamping", mod.useBoresightRateDamping, build_journal.ENGINE_DEFAULT,
               "engine.fsw: 1, damp the rate about the boresight")
        record(mod, "scAttInMsg", attitude, build_journal.ENGINE_DEFAULT, "engine.fsw: the navigation's attitude")
        record(mod, "scTransInMsg", translation, build_journal.ENGINE_DEFAULT, "engine.fsw: the navigation's position")
        body = fsw_params.get("target_body")
        if body:
            record(mod, "celBodyInMsg", f"{tag}_ephemConverter_{body}.ephemOutMsgs[0]", build_journal.FIELD,
                   path_of("target_body") or "")
        else:
            station = fsw_params.get("target_ground_station")
            record(mod, "locationInMsg", f"groundStation_{station}.currentGroundStateOutMsg", build_journal.FIELD,
                   path_of("target_ground_station") or "")


def _journal_css_fault(mod, params: dict, at: str) -> None:
    """Record the fault that :func:`_set_css_fault` set on the sun sensor
    ``mod`` (``at``: the sensor's scenario path)."""
    mode = params.get("fault_mode", "none")
    _setting(mod, "faultState", int(mod.faultState), _param_path(params, at, "fault_mode"),
             "engine.fsw: NOMINAL, no fault")
    if "fault_noise_std" in params:
        build_journal.record(mod, "faultNoiseStd", mod.faultNoiseStd, build_journal.FIELD,
                             f"{at}.params.fault_noise_std (with fault_mode {mode})")


def _journal_css_estimation(devices: list, constellation, estimator, config_payload, sensors: list, sc_object,
                            at: str, indices: list[int] | None, links: dict, tag: str, with_eclipse: bool,
                            with_albedo: bool) -> None:
    """Record what :func:`build_css_sun_estimation` set on the copies of the
    sun sensors, their constellation and ``cssWlsEst``."""
    record, field_kind = build_journal.record, build_journal.FIELD
    paths = [f"{at}.sensors[{indices[k] if indices is not None else k}]" for k in range(len(sensors))]
    for k, (css, sensor, path) in enumerate(zip(devices, sensors, paths)):
        params = sensor.params
        record(css, "nHat_B", _flat(css.nHat_B), field_kind, f"{path}.params.nHat_B")
        fov_path = f"{path}.params.fov_deg (the full angle, deg to the half angle in rad)"
        _setting(css, "fov", css.fov, fov_path if "fov_deg" in params else None,
                 "engine.fsw: 90 deg full angle, 45 deg half angle", "rad")
        _setting(css, "senNoiseStd", css.senNoiseStd, _param_path(params, path, "noise_std"),
                 "engine.fsw: 0, no noise")
        record(css, "sunInMsg", links.get("sun", ""), build_journal.ENGINE_DEFAULT, "engine.service: the Sun's state")
        record(css, "stateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
               "engine.fsw: the spacecraft's true state")
        if with_eclipse:
            record(css, "sunEclipseInMsg", links.get("eclipse", ""), build_journal.ENGINE_DEFAULT,
                   "engine.service: the spacecraft's shadow")
        if with_albedo:
            record(css, "albedoInMsg", f"{tag}_albedo.albOutMsgs[{k}]", field_kind,
                   "gravity.albedo (the light the planet reflects)")
        if has_fault(sensor):
            _journal_css_fault(css, params, path)
    names = [css.ModelTag for css in devices]
    record(constellation, "sensorList", names, field_kind,
           ", ".join(paths) + f", {at}.fsw_params.use_css_estimation (a copy of each coarse sun sensor)")
    record(estimator, "cssDataInMsg", f"{constellation.ModelTag}.constellationOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the copies of the sun sensors")
    units = config_payload.cssVals[:config_payload.nCSS]  # the payload's array is longer than the sensors
    record(estimator, "cssConfigInMsg.nHat_B", [_flat(unit.nHat_B) for unit in units], field_kind,
           ", ".join(f"{path}.params.nHat_B" for path in paths) + " (a stand-alone CSSConfigMsg)")
    record(estimator, "cssConfigInMsg.CBias", [unit.CBias for unit in units],
           build_journal.ENGINE_DEFAULT, "engine.fsw: 1, each sensor as calibrated")
    record(estimator, "useWeights", estimator.useWeights, build_journal.BASILISK_DEFAULT,
           "cssWlsEst: 0, no weights by signal")
    record(estimator, "sensorUseThresh", estimator.sensorUseThresh, build_journal.BASILISK_DEFAULT,
           "cssWlsEst: the signal below which a sensor is not used")


def _journal_comms_pointing(arbitrator, comms_config, tag: str, sc_index: int, access_link: str) -> None:
    """Record what :func:`build_comms_pointing` set on the arbitrator."""
    record = build_journal.record
    block = f"spacecraft[{sc_index}].comms_pointing"
    record(arbitrator, "commsPowerW", arbitrator.commsPowerW, build_journal.FIELD, f"{block}.comms_power_w", unit="W")
    record(arbitrator, "accessInMsg", access_link, build_journal.FIELD,
           f"{block}.target_ground_station (its access to this spacecraft)")
    record(arbitrator, "sunGuidInMsg", f"{tag}_sun_sunSafePoint.attGuidanceOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.service: the Sun-pointing guidance")
    record(arbitrator, "commsGuidInMsg", f"{tag}_comms_locationPointing.attGuidOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.service: the station-pointing guidance")
    sink = arbitrator.commsPowerSink
    if sink is None:
        record(arbitrator, "commsPowerSink", None, build_journal.FIELD, f"{block}.comms_power_w (0 W: no sink)")
    else:
        record(arbitrator, "commsPowerSink", sink.ModelTag, build_journal.FIELD,
               f"{block}.comms_power_w (the sink it drives while it points at the station)")


def _journal_mrp_feedback(mrp, control_params: dict, inertia_kg_m2, at: str, links: dict, tag: str,
                          with_wheels: bool) -> None:
    """Record the gains of ``mrpFeedback`` as applied, with their sources:
    a gain of ``control_params`` is FIELD; else ENGINE_DEFAULT, and the
    detail names what the default comes from (engine.control_gains)."""
    record = build_journal.record
    block = f"{at}.control_params"
    inertia_paths = links.get("inertia", f"{at}.inertia_kg_m2")
    mean = control_gains.mean_inertia(inertia_kg_m2)  # [kg*m^2]
    reference = control_gains.MRP_GAIN_REFERENCE_INERTIA_KG_M2  # [kg*m^2]
    for name, unit in (("K", "N*m"), ("P", "N*m*s")):
        gain = control_gains.DEFAULT_MRP_GAINS[name]
        if mean is None:
            note = f"engine.control_gains: {name} = {gain:g}, unscaled (no inertia)"
        else:
            note = (f"engine.control_gains: {name} = {gain:g} x mean inertia {mean:.6g} kg*m^2 / {reference:g} kg*m^2;"
                    f" the mean inertia is trace/3 of {inertia_paths}")
        _setting(mrp, name, mrp.K if name == "K" else mrp.P, f"{block}.{name}" if name in control_params else None,
                 note, unit)
    _setting(mrp, "Ki", mrp.Ki, f"{block}.Ki" if "Ki" in control_params else None,
             "engine.fsw: -1, no integral term", "1/(kg*m^2)")
    _setting(mrp, "integralLimit", mrp.integralLimit,
             f"{block}.integral_limit" if "integral_limit" in control_params else None,
             "engine.fsw: 0, the integral of the MRP error has no limit", "s")
    record(mrp, "knownTorquePntB_B", list(mrp.knownTorquePntB_B), build_journal.BASILISK_DEFAULT,
           "mrpFeedback: no known external torque", unit="N*m")
    record(mrp, "controlLawType", mrp.controlLawType, build_journal.BASILISK_DEFAULT, "mrpFeedback: 0, the first law")
    record(mrp, "guidInMsg", links.get("guid", ""), build_journal.ENGINE_DEFAULT,
           "engine.service: the spacecraft's guidance")
    record(mrp, "vehConfigInMsg", VEHICLE_CONFIG_LINK, build_journal.ENGINE_DEFAULT,
           "engine.fsw: the inertia of the flight software")
    if inertia_kg_m2 is not None:
        record(mrp, "vehConfigInMsg.ISCPntB_B", [float(v) for v in inertia_kg_m2], build_journal.FIELD,
               f"{inertia_paths} (the hub's inertia and the undeflected arrays', "
               "engine.solar_arrays.fsw_inertia_kg_m2)", unit="kg*m^2")
    if with_wheels:
        record(mrp, "rwParamsInMsg", RW_CONFIG_LINK, build_journal.ENGINE_DEFAULT,
               "engine.fsw: the wheels, for their gyroscopic torque")
        record(mrp, "rwSpeedsInMsg", f"{tag}_reactionWheels.rwSpeedOutMsg", build_journal.ENGINE_DEFAULT,
               "engine.fsw: the wheel speeds")


def _journal_rw_motor_torque(mod, mrp, rw_effector) -> None:
    """Record what :func:`build_rw_motor_torque` set."""
    record = build_journal.record
    record(mod, "controlAxes_B", list(mod.controlAxes_B), build_journal.ENGINE_DEFAULT,
           "engine.fsw: the three body axes")
    record(mod, "rwParamsInMsg", RW_CONFIG_LINK, build_journal.ENGINE_DEFAULT, "engine.fsw: the wheels")
    record(mod, "vehControlInMsg", f"{mrp.ModelTag}.cmdTorqueOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the commanded torque")
    record(rw_effector, "rwMotorCmdInMsg", f"{mod.ModelTag}.rwMotorTorqueOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the motor torques")


def _journal_force_mapping(mapping, torque_link: str, desaturation: bool) -> None:
    """Record what the builders set on a ``thrForceMapping``: for attitude
    control (:func:`build_thruster_force_mapping`) or for a momentum dump
    (:func:`build_momentum_dumping`)."""
    record = build_journal.record
    record(mapping, "controlAxes_B", list(mapping.controlAxes_B), build_journal.ENGINE_DEFAULT,
           "engine.fsw: the three body axes")
    record(mapping, "thrForceSign", mapping.thrForceSign, build_journal.ENGINE_DEFAULT,
           "engine.fsw: 1, thrusters push only")
    if desaturation:
        record(mapping, "angErrThresh", mapping.angErrThresh, build_journal.ENGINE_DEFAULT,
               "engine.fsw: above pi, no scaling: the input is an impulse (examples/scenarioMomentumDumping.py)",
               unit="rad")
    else:
        record(mapping, "angErrThresh", mapping.angErrThresh, build_journal.BASILISK_DEFAULT,
               "thrForceMapping: 0, no scaling", unit="rad")
    record(mapping, "epsilon", mapping.epsilon, build_journal.BASILISK_DEFAULT, "thrForceMapping")
    record(mapping, "use2ndLoop", mapping.use2ndLoop, build_journal.BASILISK_DEFAULT, "thrForceMapping")
    record(mapping, "cmdTorqueInMsg", torque_link, build_journal.ENGINE_DEFAULT,
           "engine.fsw: the momentum to dump" if desaturation else "engine.fsw: the commanded torque")
    record(mapping, "thrConfigInMsg", THRUSTER_CONFIG_LINK, build_journal.ENGINE_DEFAULT, "engine.fsw: the thrusters")
    record(mapping, "vehConfigInMsg", VEHICLE_CONFIG_LINK, build_journal.ENGINE_DEFAULT,
           "engine.fsw: the inertia of the flight software, as mrpFeedback's")


def _journal_schmitt(firing, mapping) -> None:
    """Record what :func:`build_thruster_force_mapping` set on the Schmitt
    trigger: its three settings are parameters (config.parameters)."""
    record = build_journal.record
    record(firing, "thrMinFireTime", firing.thrMinFireTime, build_journal.PARAMETER,
           "flight_software.thruster_min_fire_time_s", unit="s")
    record(firing, "level_on", firing.level_on, build_journal.PARAMETER, "flight_software.thruster_level_on")
    record(firing, "level_off", firing.level_off, build_journal.PARAMETER, "flight_software.thruster_level_off")
    record(firing, "baseThrustState", firing.baseThrustState, build_journal.BASILISK_DEFAULT,
           "thrFiringSchmitt: 0, on-pulsing")
    record(firing, "thrConfInMsg", THRUSTER_CONFIG_LINK, build_journal.ENGINE_DEFAULT, "engine.fsw: the thrusters")
    record(firing, "thrForceInMsg", f"{mapping.ModelTag}.thrForceCmdOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the thruster forces")


def _journal_momentum_management(desat_control, tag: str, block: str) -> None:
    """Record what :func:`build_momentum_dumping` set on
    ``thrMomentumManagement``."""
    record = build_journal.record
    record(desat_control, "hs_min", desat_control.hs_min, build_journal.FIELD,
           f"{block}.hs_max (Basilisk's name is hs_min)", unit="N*m*s")
    record(desat_control, "rwSpeedsInMsg", f"{tag}_reactionWheels.rwSpeedOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the wheel speeds")
    record(desat_control, "rwConfigDataInMsg", RW_CONFIG_LINK, build_journal.ENGINE_DEFAULT, "engine.fsw: the wheels")


def _journal_dumping(dumping, desat_control, mapping, block: str) -> None:
    """Record what :func:`build_momentum_dumping` set on
    ``thrMomentumDumping``."""
    record = build_journal.record
    record(dumping, "maxCounterValue", dumping.maxCounterValue, build_journal.FIELD, f"{block}.max_counter_value")
    record(dumping, "thrMinFireTime", dumping.thrMinFireTime, build_journal.FIELD, f"{block}.thr_min_fire_time",
           unit="s")
    record(dumping, "thrusterConfInMsg", THRUSTER_CONFIG_LINK, build_journal.ENGINE_DEFAULT,
           "engine.fsw: the thrusters")
    record(dumping, "deltaHInMsg", f"{desat_control.ModelTag}.deltaHOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the momentum to dump")
    record(dumping, "thrusterImpulseInMsg", f"{mapping.ModelTag}.thrForceCmdOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the impulse of each thruster")


def _journal_mag_fault(mod, params: dict, at: str) -> None:
    """Record the fault that :func:`_set_magnetometer_fault` set on the
    magnetometer ``mod`` (``at``: the sensor's scenario path). A sensor
    without a fault gets no entry: the build sets nothing."""
    mode = params.get("fault_mode", "none")
    if mode == "none":
        return
    record = build_journal.record
    axis = int(params.get("fault_axis", 0))
    axis_path = f", {at}.params.fault_axis" if "fault_axis" in params else ""
    axis_note = "" if axis_path else "; axis 0 is engine.fsw's default"
    record(mod, "setFaultState", [axis, mode], build_journal.FIELD,
           f"{at}.params.fault_mode{axis_path} (the axis and the state by its name{axis_note})")
    for attribute, key, unit in (("stuckValue", "stuck_value_tesla", "T"),
                                 ("spikeProbability", "spike_probability", ""), ("spikeAmount", "spike_amount", "")):
        if key in params:
            record(mod, attribute, _column(getattr(mod, attribute)), build_journal.FIELD,
                   f"{at}.params.{key} (on axis {axis})", unit)


def _journal_desat_tam(tam, field_model, env_index: int, sc_object, at: str, sensors, faulted) -> None:
    """Record what :func:`build_mtb_desaturation` set on its own
    magnetometer (the TAM) and its input of the WMM model. ``faulted`` is
    the magnetometer of ``sensors`` whose fault it copies, or None."""
    record = build_journal.record
    record(field_model, f"scStateInMsgs[{env_index}]", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.FIELD,
           f"{at}.magnetic_momentum_management (the field at the spacecraft, for its TAM)")
    record(tam, "senNoiseStd", _flat(tam.senNoiseStd), build_journal.ENGINE_DEFAULT,
           "engine.fsw: 0, the control loop's own TAM has no noise", unit="T")
    if faulted is not None:
        index = next(k for k, sensor in enumerate(sensors) if sensor is faulted)
        _journal_mag_fault(tam, faulted.params, f"{at}.sensors[{index}]")
    record(tam, "stateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    record(tam, "magInMsg", f"{field_model.ModelTag}.envOutMsgs[{env_index}]", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the field at the spacecraft")


def _journal_mtb_management(mtb_management, config, block: str, tam_comm, rw_motor_torque, rw_effector) -> None:
    """Record what :func:`build_mtb_desaturation` set on
    ``rodMomentumManagement``."""
    record = build_journal.record
    count = len(config.wheel_speed_biases_rad_s)  # the module's array is longer than the wheels
    record(mtb_management, "wheelSpeedBiases", _flat(mtb_management.wheelSpeedBiases)[:count], build_journal.FIELD,
           f"{block}.wheel_speed_biases_rad_s", unit="rad/s")
    record(mtb_management, "cGain", mtb_management.cGain, build_journal.FIELD, f"{block}.c_gain")
    record(mtb_management, "rwParamsInMsg", RW_CONFIG_LINK, build_journal.ENGINE_DEFAULT, "engine.fsw: the wheels")
    record(mtb_management, "mtbParamsInMsg", "stand-alone MTBArrayConfigMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the torque rods")
    record(mtb_management, "tamSensorBodyInMsg", f"{tam_comm.ModelTag}.tamOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the field in the body frame")
    record(mtb_management, "rwSpeedsInMsg", f"{rw_effector.ModelTag}.rwSpeedOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the wheel speeds")
    record(mtb_management, "rwMotorTorqueInMsg", f"{rw_motor_torque.ModelTag}.rwMotorTorqueOutMsg",
           build_journal.ENGINE_DEFAULT, "engine.fsw: the motor torques of rwMotorTorque")


def _flat(values) -> list[float]:
    """A vector as a flat list of floats, from a flat or a column list."""
    return [float(v[0]) if isinstance(v, (list, tuple)) else float(v) for v in values]


# -- Build journal of the devices (slice TR-R2-08) ----------------------------
#
# The sensors, the wheels, the thrusters, the fuel tank and the torque rods.
# A device's value that the scenario gives is FIELD; a factory's value that
# the scenario does not give is BASILISK_DEFAULT, read back from the device.

# Each wheel's attributes (rwFactory.create): the params keys that set
# them, the unit and the note of a FIELD entry.
_RW_JOURNAL = (
    ("RWModel", ("RWModel",), "", ""),
    ("gsHat_B", ("gsHat_B",), "", "rwFactory: the unit vector"),
    ("rWB_B", ("rWB_B",), "m", ""),
    ("Js", ("Js",), "kg*m^2", ""),
    ("Jt", ("Js",), "kg*m^2", "rwFactory: Js / 2"),
    ("Jg", ("Js",), "kg*m^2", "rwFactory: Js / 2"),
    ("Omega", ("Omega",), "rad/s", "rpm to rad/s"),
    ("Omega_max", ("Omega_max",), "rad/s", "rpm to rad/s"),
    ("u_max", ("u_max", "useMaxTorque"), "N*m", ""),
    ("u_min", ("u_min", "useMinTorque"), "N*m", ""),
    ("P_max", ("P_max",), "W", ""),
    ("fCoulomb", ("fCoulomb", "useRWfriction"), "N*m", ""),
    ("fStatic", ("fStatic",), "N*m", ""),
    ("betaStatic", ("betaStatic",), "", ""),
    ("cViscous", ("cViscous",), "N*m*s", ""),
    ("mass", (), "kg", ""),
    ("U_s", ("U_s",), "kg*m", ""),
    ("U_d", ("U_d",), "kg*m^2", ""),
    ("w2Hat0_B", ("gsHat_B",), "", "rwFactory: a unit vector normal to gsHat_B"),
    ("w3Hat0_B", ("gsHat_B",), "", "rwFactory: gsHat_B times w2Hat0_B"),
)

# rwFactory's switches: (the switch, its default, the value it gives when off).
_RW_SWITCHES = {"u_max": ("useMaxTorque", True, "-1, no torque limit"), "u_min": ("useMinTorque", False, "0"),
                "fCoulomb": ("useRWfriction", False, "0, no friction")}

# Each thruster's attributes (thrusterFactory.create): as _RW_JOURNAL.
_THRUSTER_JOURNAL = (
    ("thrLoc_B", ("r_B",), "m", ""),
    ("thrDir_B", ("tHat_B",), "", "thrusterFactory: the unit vector"),
    ("MaxThrust", ("MaxThrust",), "N", ""),
    ("steadyIsp", ("steadyIsp",), "s", ""),
    ("MinOnTime", ("MinOnTime", "useMinPulseTime"), "s", ""),
    ("areaNozzle", ("areaNozzle",), "m^2", ""),
    ("MaxSwirlTorque", ("MaxSwirlTorque",), "N*m", ""),
    ("cutoffFrequency", ("cutoffFrequency",), "rad/s", ""),
    ("thrusterMagDisp", ("thrusterMagDisp",), "", "the dispersion of the thrust magnitude"),
)


def _device_value(value):
    """A device attribute as plain data: a column vector as a flat list."""
    if isinstance(value, (list, tuple)):
        return _flat(value)
    return value


def _journal_device(effector, name: str, value, params: dict, at: str, keys, unit: str, note: str,
                    default_note: str, switch=None) -> None:
    """One attribute ``name`` of a factory's device on ``effector``: FIELD
    with the ``keys`` of ``params`` that the scenario gives, else
    BASILISK_DEFAULT with ``default_note``. ``switch`` is ``(key, default,
    value when off)`` of a factory switch that can zero the value."""
    paths = [f"{at}.params.{key}" for key in keys if key in params]
    # dict.get: the journal only looks. RecordedParams.get notes a key that it reads and the file does not give
    # as a default the engine used (engine.effective_config), and the run's provenance must not change with it.
    if switch is not None and not dict.get(params, switch[0], switch[1]):
        note = f"{switch[0]} is off, so {switch[2]}"
    detail = ", ".join(paths) + (f" ({note})" if note else "")
    if paths:
        build_journal.record(effector, name, _device_value(value), build_journal.FIELD, detail, unit)
    else:
        build_journal.record(effector, name, _device_value(value), build_journal.BASILISK_DEFAULT,
                             f"{default_note}; {note}" if note and switch is not None else default_note, unit)


def _journal_wheels(effector, actuators: list, at: str, indices: list[int] | None) -> None:
    """Record each wheel that :func:`build_reaction_wheels` gave
    ``effector``, as ``ReactionWheelData[k].<attribute>``."""
    for k, actuator in enumerate(actuators):
        params = actuator.params
        path = f"{at}.actuators[{indices[k] if indices is not None else k}]"
        wheel = effector.ReactionWheelData[k]
        rw_type = dict.get(params, "rw_type", "custom")  # as _journal_device: the journal reads, notes nothing
        default_note = f"simIncludeRW.rwFactory, type {rw_type}"
        prefix = f"ReactionWheelData[{k}]"
        build_journal.record(effector, f"{prefix}.label", wheel.label, build_journal.ENGINE_DEFAULT,
                             f"engine.fsw: rwFactory's own label; {path}.name is not passed (5 characters at most)")
        for attribute, keys, unit, note in _RW_JOURNAL:
            if attribute in ("Js", "Jt", "Jg") and "maxMomentum" in params:
                keys, note = ("maxMomentum", "Omega_max"), "rwFactory: Js = maxMomentum / Omega_max" + (
                    "" if attribute == "Js" else ", then Js / 2")
            _journal_device(effector, f"{prefix}.{attribute}", getattr(wheel, attribute), params, path, keys, unit,
                            note, default_note, _RW_SWITCHES.get(attribute))
        if "rw_type" in params:
            build_journal.record(effector, f"{prefix}.rw_type", rw_type, build_journal.FIELD,
                                 f"{path}.params.rw_type (the rwFactory type: its defaults)")


def _journal_thrusters(effector, actuators: list, at: str, indices: list[int] | None) -> None:
    """Record each thruster that :func:`build_thrusters` gave ``effector``,
    as ``thrusterData[k].<attribute>``."""
    for k, actuator in enumerate(actuators):
        params = actuator.params
        path = f"{at}.actuators[{indices[k] if indices is not None else k}]"
        thruster = effector.thrusterData[k]
        thruster_type = dict.get(params, "thruster_type", "Blank_Thruster")  # as _journal_device: notes nothing
        default_note = f"simIncludeThruster.thrusterFactory: create()'s default, type {thruster_type}"
        prefix = f"thrusterData[{k}]"
        build_journal.record(effector, f"{prefix}.label", thruster.label, build_journal.ENGINE_DEFAULT,
                             f"engine.fsw: thrusterFactory's own label; {path}.name is not passed")
        for attribute, keys, unit, note in _THRUSTER_JOURNAL:
            switch = ("useMinPulseTime", False, "0, no minimum pulse") if attribute == "MinOnTime" else None
            _journal_device(effector, f"{prefix}.{attribute}", getattr(thruster, attribute), params, path, keys,
                            unit, note, default_note, switch)
        if "thruster_type" in params:
            build_journal.record(effector, f"{prefix}.thruster_type", thruster_type, build_journal.FIELD,
                                 f"{path}.params.thruster_type (the thrusterFactory type: its defaults)")


def _journal_motor_thermal(mod, params: dict, path: str, rw_effector, idx: int) -> None:
    """Record what :func:`build_reaction_wheel_motor_thermal` set on the
    motor model ``mod`` of the wheel at ``path``."""
    record, field_kind = build_journal.record, build_journal.FIELD
    for attribute, key, unit in (("currentTemperature", "motor_thermal_initial_temp_c", "C"),
                                 ("efficiency", "motor_thermal_efficiency", ""),
                                 ("ambientThermalResistance", "motor_thermal_ambient_resistance_w_c", "W/C"),
                                 ("motorHeatCapacity", "motor_thermal_heat_capacity_j_c", "J/C")):
        record(mod, attribute, getattr(mod, attribute), field_kind, f"{path}.params.{key}", unit)
    if "motor_thermal_ambient_temp_c" in params:
        record(mod, "ambientTemperature", mod.ambientTemperature, field_kind,
               f"{path}.params.motor_thermal_ambient_temp_c", "C")
    else:
        record(mod, "ambientTemperature", mod.ambientTemperature, build_journal.BASILISK_DEFAULT,
               "motorThermal: 0 C", "C")
    record(mod, "rwStateInMsg", f"{rw_effector.ModelTag}.rwOutMsgs[{idx}]", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the wheel's state")


def _journal_fuel_tank(tank, tank_model, thruster_effector, sc_object, block: str) -> None:
    """Record what :func:`build_fuel_tank` set on the tank and its model."""
    record, field_kind = build_journal.record, build_journal.FIELD
    record(tank, "setTankModel", type(tank_model).__name__, build_journal.ENGINE_DEFAULT,
           "engine.fsw: uniform burn, the propellant mass goes down, no slosh")
    record(tank, "tankModel.propMassInit", tank_model.propMassInit, field_kind, f"{block}.propellant_mass_kg",
           "kg")
    record(tank, "tankModel.maxFuelMass", tank_model.maxFuelMass, field_kind, f"{block}.max_propellant_mass_kg",
           "kg")
    record(tank, "tankModel.r_TcT_TInit", _column(tank_model.r_TcT_TInit), build_journal.ENGINE_DEFAULT,
           "engine.fsw: the propellant's centre of mass at the tank's origin", "m")
    for attribute, unit in (("radiusTankInit", "m"), ("lengthTank", "m")):
        record(tank, f"tankModel.{attribute}", getattr(tank_model, attribute), build_journal.BASILISK_DEFAULT,
               "FuelTankModelUniformBurn: not used for the mass of a uniform burn", unit)
    record(tank, "setR_TB_B", _column(tank.getR_TB_B()), field_kind, f"{block}.tank_position_b_m", "m")
    # A method that adds more each call: one entry per call (engine.build_journal).
    record(tank, "addThrusterSet", thruster_effector.ModelTag, build_journal.ENGINE_DEFAULT,
           "engine.fsw: the thrusters take their propellant from this tank")
    record(thruster_effector, "fuelMass", thruster_effector.fuelMass, field_kind,
           f"{block}.propellant_mass_kg (fuelTank.addThrusterSet gives the thrusters the tank's propellant)", "kg")
    record(tank, "addStateEffector", sc_object.ModelTag, build_journal.ENGINE_DEFAULT,
           "engine.fsw: the tank is part of the spacecraft")


def _journal_torque_rods(mtb_effector, payload, actuators: list, at: str, indices: list[int] | None,
                         params_link: str, management, field_model, env_index: int) -> None:
    """Record the torque rods of :func:`build_mtb_desaturation`: their
    axes and maximum dipoles (in the stand-alone MTBArrayConfigMsg) and
    the inputs of ``MtbEffector``."""
    record, field_kind = build_journal.record, build_journal.FIELD
    paths = [f"{at}.actuators[{indices[k] if indices is not None else k}]" for k in range(len(actuators))]
    count = payload.numMTB
    record(mtb_effector, "mtbParamsInMsg.numMTB", count, field_kind, ", ".join(paths) + " (one per rod)")
    record(mtb_effector, "mtbParamsInMsg.GtMatrix_B", _flat(payload.GtMatrix_B)[:3 * count], field_kind,
           ", ".join(f"{path}.params.gtHat_B" for path in paths)
           + f" (3 x {count} by rows: the x of each rod, then y, then z; {params_link})")
    record(mtb_effector, "mtbParamsInMsg.maxMtbDipoles", _flat(payload.maxMtbDipoles)[:count], field_kind,
           ", ".join(f"{path}.params.max_dipole_a_m2" for path in paths) + f" ({params_link})", "A*m^2")
    record(mtb_effector, "mtbCmdInMsg", f"{management.ModelTag}.mtbCmdOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the dipoles of momentum management")
    record(mtb_effector, "mtbParamsInMsg", params_link, build_journal.ENGINE_DEFAULT, "engine.fsw: the torque rods")
    record(mtb_effector, "magInMsg", f"{field_model.ModelTag}.envOutMsgs[{env_index}]", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the field at the spacecraft")


def _journal_albedo(module, sensors: list, at: str, indices: list[int] | None, sc_object, links: dict,
                    planet_link: str, map_path: str) -> None:
    """Record what :func:`build_albedo` set on the albedo module: one
    instrument per coarse sun sensor."""
    record, field_kind = build_journal.record, build_journal.FIELD
    record(module, "spacecraftStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    record(module, "sunPositionInMsg", links.get("sun", ""), build_journal.ENGINE_DEFAULT,
           "engine.service: the Sun's SPICE state")
    record(module, "addPlanetandAlbedoDataModel", [planet_link, Path(map_path).name], field_kind,
           "gravity.albedo, gravity.central_body (the central body's state and its albedo map)")
    for k, sensor in enumerate(sensors):
        path = f"{at}.sensors[{indices[k] if indices is not None else k}]"
        params = sensor.params
        fov = f", {path}.params.fov_deg" if "fov_deg" in params else ""
        default_fov = "" if fov else "; fov 90 deg full angle is engine.fsw's default"
        # A method that adds more each call: one entry per call (engine.build_journal).
        record(module, "addInstrumentConfig",
               {"fov": math.radians(float(params.get("fov_deg", 90.0)) / 2.0),
                "nHat_B": [float(v) for v in params["nHat_B"]], "r_IB_B": [0.0, 0.0, 0.0]}, field_kind,
               f"{path}.params.nHat_B{fov} (as the sensor: the half angle in rad; r_IB_B 0 m, at the "
               f"spacecraft's centre{default_fov})")


def _journal_star_tracker(mod, params: dict, at: str, sc_object) -> None:
    """Record what :func:`attach_sensors` set on a star tracker."""
    record = build_journal.record
    record(mod, "scStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    matrix = [[float(v) for v in row] for row in mod.PMatrix]
    _setting(mod, "PMatrix", matrix,
             f"{at}.params.noise_arcsec (arcsec to rad, on the diagonal)" if "noise_arcsec" in params else None,
             "engine.fsw: 0, no noise", "rad")
    bound = _column(mod.walkBounds)
    if "bias_walk_bound_arcsec" in params:
        record(mod, "walkBounds", bound, build_journal.FIELD,
               f"{at}.params.bias_walk_bound_arcsec (arcsec to rad, on each axis)", "rad")
    else:
        record(mod, "walkBounds", bound, build_journal.BASILISK_DEFAULT, "starTracker: 0, no bound", "rad")


def _journal_imu(mod, params: dict, at: str, sc_object) -> None:
    """Record what :func:`attach_sensors` set on an IMU."""
    record = build_journal.record
    record(mod, "scStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    for attribute, key, unit in (("PMatrixGyro", "gyro_noise_rad_s", "rad/s"),
                                 ("PMatrixAccel", "accel_noise_m_s2", "m/s^2")):
        matrix = [[float(v) for v in row] for row in getattr(mod, attribute)]
        _setting(mod, attribute, matrix, f"{at}.params.{key} (on the diagonal)" if key in params else None,
                 "engine.fsw: 0, no noise", unit)
    for attribute, key, unit in (("senRotBias", "gyro_bias_rad_s", "rad/s"),
                                 ("senTransBias", "accel_bias_m_s2", "m/s^2")):
        if key in params and params[key] is not None:
            record(mod, attribute, _column(getattr(mod, attribute)), build_journal.FIELD, f"{at}.params.{key}", unit)
        else:
            record(mod, attribute, _column(getattr(mod, attribute)), build_journal.BASILISK_DEFAULT,
                   "imuSensor: 0, no bias", unit)
    for attribute, key, unit in (("senRotMax", "gyro_saturation_rad_s", "rad/s"),
                                 ("senTransMax", "accel_saturation_m_s2", "m/s^2")):
        if key in params:
            record(mod, attribute, getattr(mod, attribute), build_journal.FIELD, f"{at}.params.{key}", unit)
        else:
            record(mod, attribute, getattr(mod, attribute), build_journal.BASILISK_DEFAULT,
                   "imuSensor: 1e6, no limit in effect", unit)
    keys = [key for key in ("accel_lsb_m_s2", "gyro_lsb_rad_s") if key in params]
    lsbs = [float(params.get("accel_lsb_m_s2", 0.0)), float(params.get("gyro_lsb_rad_s", 0.0))]
    if any(lsbs):
        record(mod, "setLSBs", lsbs, build_journal.FIELD,
               ", ".join(f"{at}.params.{key}" for key in keys) + " (accelerometer, then gyro; 0: none)",
               "m/s^2, rad/s")


def _attach_magnetometer(scSim, task_name: str, tag: str, sc_object, sensor, params: dict, at: str, journal_on: bool,
                         mag_field_model, sensor_models):
    """A ``magnetometer``: Basilisk's ``magnetometer`` reading the central
    body's field model (the Earth's WMM, or the dipole of Mercury or
    Jupiter) at the spacecraft. Returns its output message."""
    if mag_field_model is None:
        raise FswError(
            f"{tag}: magnetometer {sensor.name!r} needs a central body with a magnetic field model "
            f"(gravity.central_body one of {', '.join(MAGNETIC_FIELDS)})"
        )
    mod = magnetometer.Magnetometer()
    mod.ModelTag = f"{tag}_{sensor.name}"
    noise_tesla = params.get("noise_std_tesla", [0.0, 0.0, 0.0])
    mod.senNoiseStd = [float(v) for v in noise_tesla]
    # Device-interface realism: fixed per-axis bias (senBias),
    # symmetric output saturation (maxOutput/-maxOutput -- a real
    # magnetometer's ADC clips at the same magnitude for either
    # polarity), and an explicit per-AXIS hardware fault -- a real
    # Magnetometer-native enum (MagFaultState_t), applied via
    # setFaultState(axis, state) to exactly one axis (fault_axis,
    # default 0) since a real single-axis sensor-element failure
    # does not take out the other two axes' own elements.
    bias_tesla = params.get("bias_tesla")
    if bias_tesla is not None:
        mod.senBias = [[float(v)] for v in bias_tesla]
    if "saturation_tesla" in params:
        sat = float(params["saturation_tesla"])
        mod.maxOutput = sat
        mod.minOutput = -sat
    _set_magnetometer_fault(mod, params, tag, sensor.name)
    mod.stateInMsg.subscribeTo(sc_object.scStateOutMsg)
    env_index = len(mag_field_model.scStateInMsgs)
    mag_field_model.addSpacecraftToModel(sc_object.scStateOutMsg)
    mod.magInMsg.subscribeTo(mag_field_model.envOutMsgs[env_index])
    if journal_on:
        _journal_magnetometer(mod, params, at, sc_object, mag_field_model, env_index)
    scSim.AddModelToTask(task_name, mod)
    if sensor_models is not None:
        sensor_models[sensor.name] = mod
    return mod.tamDataOutMsg


def _attach_accelerometer(scSim, task_name: str, tag: str, sc_object, sensor, params: dict, at: str,
                          journal_on: bool):
    """An ``accelerometer`` (schema 18): Basilisk's ``imuSensor``, which
    measures the acceleration that is not gravity (drag, thrust, solar
    pressure) at the body point; only its accelerometer is read (decision
    SEN-3). Returns its output message."""
    mod = imuSensor.ImuSensor()
    mod.ModelTag = f"{tag}_{sensor.name}"
    mod.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    mod.PMatrixAccel = (float(params.get("noise_m_s2", 0.0)) * np.eye(3)).tolist()
    if params.get("bias_m_s2") is not None:
        mod.senTransBias = [[float(v)] for v in params["bias_m_s2"]]
    if "saturation_m_s2" in params:
        mod.senTransMax = float(params["saturation_m_s2"])
    if float(params.get("lsb_m_s2", 0.0)):
        mod.setLSBs(float(params["lsb_m_s2"]), 0.0)
    if journal_on:
        _journal_accelerometer(mod, params, at, sc_object)
    scSim.AddModelToTask(task_name, mod)
    return mod.sensorOutMsg


def _attach_sms_sensor(scSim, task_name: str, tag: str, sc_object, sensor, params: dict, at: str, journal_on: bool,
                       sun_state_out_msg, sun_eclipse_in_msg, links: dict, record_interval_s: float):
    """A ``gnss_receiver`` or ``fine_sun_sensor`` (schema 18,
    :mod:`engine.sensor_models`): an SMS module that logs its own outputs.
    Returns the module."""
    if sensor.kind == "fine_sun_sensor" and sun_state_out_msg is None:
        raise FswError(
            f"{tag}: fine_sun_sensor {sensor.name!r} needs 'sun' to be SPICE-tracked -- add 'sun' to "
            "gravity.third_body_perturbers (or set it as gravity.central_body)"
        )
    mod = sms_sensors.build(sensor.kind, f"{tag}_{sensor.name}", params, record_interval_s)
    mod.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    if sensor.kind == "fine_sun_sensor":
        mod.sunInMsg.subscribeTo(sun_state_out_msg)
        if sun_eclipse_in_msg is not None:
            mod.sunEclipseInMsg.subscribeTo(sun_eclipse_in_msg)
    if journal_on:
        _journal_sms_sensor(mod, sensor.kind, params, at, sc_object,
                            {**links, "eclipse": links.get("eclipse") if sun_eclipse_in_msg is not None else None})
    scSim.AddModelToTask(task_name, mod)
    return mod


def _journal_accelerometer(mod, params: dict, at: str, sc_object) -> None:
    """Record what :func:`attach_sensors` set on an accelerometer (an
    ``imuSensor`` whose gyro is not read)."""
    record = build_journal.record
    record(mod, "scStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    matrix = [[float(v) for v in row] for row in mod.PMatrixAccel]
    _setting(mod, "PMatrixAccel", matrix, f"{at}.params.noise_m_s2 (on the diagonal)" if "noise_m_s2" in params
             else None, "engine.fsw: 0, no noise", "m/s^2")
    if params.get("bias_m_s2") is not None:
        record(mod, "senTransBias", _column(mod.senTransBias), build_journal.FIELD, f"{at}.params.bias_m_s2", "m/s^2")
    else:
        record(mod, "senTransBias", _column(mod.senTransBias), build_journal.BASILISK_DEFAULT, "imuSensor: 0, no bias",
               "m/s^2")
    if "saturation_m_s2" in params:
        record(mod, "senTransMax", mod.senTransMax, build_journal.FIELD, f"{at}.params.saturation_m_s2", "m/s^2")
    else:
        record(mod, "senTransMax", mod.senTransMax, build_journal.BASILISK_DEFAULT,
               "imuSensor: 1e6, no limit in effect", "m/s^2")
    if float(params.get("lsb_m_s2", 0.0)):
        record(mod, "setLSBs", [float(params["lsb_m_s2"]), 0.0], build_journal.FIELD,
               f"{at}.params.lsb_m_s2 (accelerometer, then gyro; 0: none)", "m/s^2, rad/s")


def _journal_sms_sensor(mod, kind: str, params: dict, at: str, sc_object, links: dict) -> None:
    """Record the settings of a GNSS receiver or fine sun sensor
    (:mod:`engine.sensor_models`) and its inputs."""
    record = build_journal.record
    record(mod, "scStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.sensor_models: the spacecraft's true state")
    if kind == "gnss_receiver":
        defaults = {"position_noise_m": (0.0, "m"), "velocity_noise_m_s": (0.0, "m/s"),
                    "update_interval_s": (sms_sensors.DEFAULT_UPDATE_INTERVAL_S, "s"),
                    "max_altitude_km": (None, "km"), "nHat_B": (None, "-"),
                    "max_zenith_angle_deg": (sms_sensors.DEFAULT_MAX_ZENITH_ANGLE_DEG, "deg")}
    else:
        defaults = {"nHat_B": (None, "-"), "x_axis_B": (None, "-"),
                    "fov_deg": (sms_sensors.DEFAULT_FSS_FOV_DEG, "deg"), "noise_arcsec": (0.0, "arcsec"),
                    "lsb_arcsec": (0.0, "arcsec")}
        if links.get("sun"):
            record(mod, "sunInMsg", links["sun"], build_journal.ENGINE_DEFAULT, "engine.fsw: the Sun's position")
        if links.get("eclipse"):
            record(mod, "sunEclipseInMsg", links["eclipse"], build_journal.ENGINE_DEFAULT,
                   "engine.fsw: the spacecraft's eclipse")
    for key, (default, unit) in defaults.items():
        if params.get(key) is not None:
            value = params[key]
            record(mod, key, [float(v) for v in value] if isinstance(value, list) else float(value),
                   build_journal.FIELD, f"{at}.params.{key}", unit)
        else:
            record(mod, key, default, build_journal.ENGINE_DEFAULT,
                   "engine.sensor_models: " + ("none" if default is None else f"{default:g}"), unit)


def _journal_css(mod, params: dict, at: str, sc_object, links: dict, albedo_link: str | None) -> None:
    """Record what :func:`attach_sensors` set on a coarse sun sensor."""
    record, field_kind = build_journal.record, build_journal.FIELD
    record(mod, "nHat_B", _flat(mod.nHat_B), field_kind, f"{at}.params.nHat_B")
    _setting(mod, "fov", mod.fov,
             f"{at}.params.fov_deg (the full angle, deg to the half angle in rad)" if "fov_deg" in params else None,
             "engine.fsw: 90 deg full angle, 45 deg half angle", "rad")
    _setting(mod, "senNoiseStd", mod.senNoiseStd, _param_path(params, at, "noise_std"), "engine.fsw: 0, no noise")
    _setting(mod, "senBias", mod.senBias, _param_path(params, at, "bias"), "engine.fsw: 0, no bias")
    for attribute, key, default in (("maxOutput", "saturation_max", "1e6"), ("minOutput", "saturation_min", "0")):
        if key in params:
            record(mod, attribute, getattr(mod, attribute), field_kind, f"{at}.params.{key}")
        else:
            record(mod, attribute, getattr(mod, attribute), build_journal.BASILISK_DEFAULT,
                   f"coarseSunSensor: {default}")
    _journal_css_fault(mod, params, at)
    record(mod, "sunInMsg", links.get("sun", ""), build_journal.ENGINE_DEFAULT, "engine.service: the Sun's state")
    record(mod, "stateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    if links.get("eclipse") is not None:
        record(mod, "sunEclipseInMsg", links["eclipse"], build_journal.ENGINE_DEFAULT,
               "engine.service: the spacecraft's shadow")
    if albedo_link is not None:
        record(mod, "albedoInMsg", albedo_link, field_kind, "gravity.albedo (the light the planet reflects)")


def _journal_magnetometer(mod, params: dict, at: str, sc_object, field_model, env_index: int) -> None:
    """Record what :func:`attach_sensors` set on a magnetometer, and its
    input of the WMM model."""
    record, field_kind = build_journal.record, build_journal.FIELD
    _setting(mod, "senNoiseStd", _flat(mod.senNoiseStd), _param_path(params, at, "noise_std_tesla"),
             "engine.fsw: 0, no noise", "T")
    if params.get("bias_tesla") is not None:
        record(mod, "senBias", _column(mod.senBias), field_kind, f"{at}.params.bias_tesla", "T")
    else:
        record(mod, "senBias", _column(mod.senBias), build_journal.BASILISK_DEFAULT, "magnetometer: 0, no bias",
               "T")
    if "saturation_tesla" in params:
        record(mod, "maxOutput", mod.maxOutput, field_kind, f"{at}.params.saturation_tesla", "T")
        record(mod, "minOutput", mod.minOutput, field_kind, f"{at}.params.saturation_tesla (its negative)", "T")
    else:
        record(mod, "maxOutput", mod.maxOutput, build_journal.BASILISK_DEFAULT, "magnetometer: 1e200, no limit", "T")
        record(mod, "minOutput", mod.minOutput, build_journal.BASILISK_DEFAULT, "magnetometer: -1e200, no limit",
               "T")
    _journal_mag_fault(mod, params, at)
    record(mod, "stateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    record(field_model, f"scStateInMsgs[{env_index}]", f"{sc_object.ModelTag}.scStateOutMsg", field_kind,
           f"{at} (the field at the spacecraft, for this magnetometer)")
    record(mod, "magInMsg", f"{field_model.ModelTag}.envOutMsgs[{env_index}]", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the field at the spacecraft")


def _journal_thermal(mod, meas, params: dict, at: str, sc_object, links: dict, solar_flux_w_m2: float) -> None:
    """Record what :func:`attach_sensors` set on a thermal sensor
    (``sensorThermal``) and on its measurement layer ``meas``
    (``tempMeasurement``, or None)."""
    record, field_kind = build_journal.record, build_journal.FIELD
    record(mod, "nHat_B", _flat(mod.nHat_B), field_kind, f"{at}.params.nHat_B")
    record(mod, "sensorArea", mod.sensorArea, field_kind, f"{at}.params.area_m2", "m^2")
    scaled = (f"scaled for {solar_flux_w_m2:.1f} W/m^2 and the CODATA sigma, "
              "engine.environment_models.sensor_thermal_inputs; set again at initialization for the Sun distance")
    for attribute, key, default, unit in (("sensorAbsorptivity", "absorptivity", "", ""),
                                          ("sensorEmissivity", "emissivity", "", ""),
                                          ("sensorPowerDraw", "power_draw_w", "sensorThermal: 0 W", "W"),
                                          ("sensorMass", "mass_kg", "sensorThermal: 1 kg", "kg")):
        if key in params:
            record(mod, attribute, getattr(mod, attribute), field_kind, f"{at}.params.{key} ({scaled})", unit)
        else:
            record(mod, attribute, getattr(mod, attribute), build_journal.ENGINE_DEFAULT, f"{default}, {scaled}",
                   unit)
    for attribute, key, default, unit in (("sensorSpecificHeat", "specific_heat_j_kg_k", "890 J/kg/K", "J/kg/K"),
                                          ("T_0", "initial_temp_c", "30 C", "C")):
        if key in params:
            record(mod, attribute, getattr(mod, attribute), field_kind, f"{at}.params.{key}", unit)
        else:
            record(mod, attribute, getattr(mod, attribute), build_journal.BASILISK_DEFAULT,
                   f"sensorThermal: {default}", unit)
    record(mod, "sunInMsg", links.get("sun", ""), build_journal.ENGINE_DEFAULT, "engine.service: the Sun's state")
    record(mod, "stateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the spacecraft's true state")
    if links.get("eclipse") is not None:
        record(mod, "sunEclipseInMsg", links["eclipse"], build_journal.ENGINE_DEFAULT,
               "engine.service: the spacecraft's shadow")
    if meas is None:
        return
    record(meas, "tempInMsg", f"{mod.ModelTag}.temperatureOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.fsw: the sensor's true temperature")
    for attribute, key, default, unit in (("senBias", "measurement_bias_c", "0, no bias", "C"),
                                          ("senNoiseStd", "measurement_noise_std_c", "0, no noise", "C"),
                                          ("walkBounds", "measurement_walk_bound_c", "-1, no bound", "C")):
        if params.get(key) is not None:
            record(meas, attribute, getattr(meas, attribute), field_kind, f"{at}.params.{key}", unit)
        else:
            record(meas, attribute, getattr(meas, attribute), build_journal.BASILISK_DEFAULT,
                   f"tempMeasurement: {default}", unit)
    _setting(meas, "faultState", int(meas.faultState), _param_path(params, at, "measurement_fault_mode"),
             "engine.fsw: TEMP_FAULT_NOMINAL, no fault")
    for attribute, key, unit in (("stuckValue", "measurement_stuck_value_c", "C"),
                                 ("spikeProbability", "measurement_spike_probability", ""),
                                 ("spikeAmount", "measurement_spike_amount", "")):
        if key in params:
            record(meas, attribute, getattr(meas, attribute), field_kind, f"{at}.params.{key}", unit)
