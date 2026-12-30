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

r"""The ROE formation controller (``schema.scenario.RoeFormationConfig``):
holds a follower at, or moves it between, targets in relative orbital
elements, with the math of ``engine.roe``.

**Measurement.** Each tick both spacecraft's osculating states become
mean elements with Basilisk's ``orbitalMotion.clMeanOscMap`` (first-order
J2, osculating to mean), the same mapping ``meanOEFeedback`` uses, and the
mean ROE are taken from those. Truth states: there is no relative
navigation filter.

**Two laws** (``control_law``):

* ``"impulsive"``, the tool's own guidance (``engine.roe``). At each
  decision point (every ``holding_check_fraction`` of an orbit, a quarter
  by default, while the formation is inside its tolerances, one orbit after the last burn of a correction), the mean
  ROE are compared with the active target:

  - an along-track error up to ``direct_dl_factor`` tolerances (five by
    default), or a relative
    semi-major axis or e vector out of tolerance, is corrected with
    along-track burns over the next two orbits that set ``da``, the e
    vector and the mean longitude together
    (:func:`.roe.in_plane_sequence`): a plain burn pair would leave the
    mean longitude tens of metres off, as ``da`` is off between its burns;
  - a larger along-track error drifts: along-track burns set a drift
    ``da`` (:func:`.roe.plan_drift`, with the J2 state transition matrix
    over ``correction_window_days``), cut back as the target nears so the
    rest takes no less than ``glide_orbits`` (three by default), never
    below the slow drift (``slow_drift_fraction``), and stopped once
    stopping now (the stop burns still take time to fire,
    :func:`.roe.sequence_dl_shift`) brings it to the target (within
    ``stop_reached_fraction`` of its tolerance); ``stop_band_factor`` and
    ``cutback_band_factor`` keep it from being planned again at each
    check, and ``min_check_s`` is the earliest look-again while it is
    held. A drift whose burns shift the mean longitude by more than
    ``replan_shift_fraction`` of its tolerance is planned again from where
    they lead;
  - an inclination vector out of tolerance gets one cross-track burn.

  Each burn is fired as an arc centred on its planned argument of
  latitude, at full thrust for as long as its delta-V needs; a burn
  longer than ``max_burn_fraction_of_orbit`` is split over consecutive
  orbits. The controller records, by argument of latitude, where the
  last orbit was in eclipse, and plans burns only at sunlit locations
  once it knows (the first orbit's burns are planned as if sunlit). A
  burn that still meets eclipse waits an orbit; after ``eclipse_retries``
  tries (three by default) the
  plan is dropped and made again. A new target in the schedule drops the
  plan at once. During a correction the ROE can leave their tolerances
  (``da`` between the burns of a sequence, the along-track offset during
  e-vector changes); they come back when it ends.

  *Differential drag* (``differential_drag``): the controller fits the
  decay of the mean relative semi-major axis over the last
  ``drag_estimate_window_days`` (:class:`.roe.DifferentialDragEstimator`;
  a new stretch after each burn and after any jump, such as the chief's
  reboosts: a change of ``a*da`` between two samples above ``drag_jump_m``,
  0.1 m by default) once ``drag_min_orbits`` of data are in (four by default). When the decay would move the
  mean longitude by more than ``drag_significance_fraction`` of its
  tolerance (half by default) over the correction window
  (:func:`.roe.drag_is_significant`), a small correction sets ``da``
  and the mean longitude for a drag cycle (:func:`.roe.drag_hold_cycle`:
  the mean longitude swings evenly about its target, both inside
  ``drag_hold_fraction`` of their tolerances, six tenths by default), plans
  its burns with the decay included, and a hold check corrects when ``da``
  or the mean longitude ``drag_lookahead_orbits`` ahead (two by default),
  decay included (:func:`.roe.propagate_roe`), would be past
  ``drag_trigger_fraction`` of its tolerance (seven tenths by default):
  about when the cycle ends. A drift
  and its stop are corrected by feedback as before.
  The rules named here are parameters, ``roe_formation.<name>``
  (``config.parameters``, ``docs/models/roe-formation.md``): a project
  configuration changes them without editing code.
* ``"continuous"``: Basilisk's ``meanOEFeedback`` (oeType 1, mean
  equinoctial elements), run unmodified. Its target difference is the ROE
  target turned into the deputy's mean elements
  (:func:`.roe.deputy_elements_from_roe`) and both sets into equinoctial
  elements (``orbitalMotion.clElem2eqElem``), refreshed every
  ``target_refresh_s`` because J2 turns the chief's node and perigee.

Both laws fire the follower's ``station_keeping`` thruster as
``engine.formation_control.FormationControlBridge`` does: the shared
:class:`~.orbit_maintenance.ThrusterOnTimeModel` (minimum on-time, one
owner at a time), no thrust in eclipse, propellant from the shared tank
fed back into the hub mass, an ideal inertial force. The follower's
station keeping is put in formation-follower mode with no reference, so
it never fires on its own: the ROE controller holds the relative
semi-major axis, the chief's reboosts included.

**Telemetry** (``engine.service`` turns it into ``{sc}.roe_formation.*``):
the mean ROE and their error from the target in metres, the state
(:data:`HOLDING` ... :data:`CONTINUOUS_FIRING`), the cumulative delta-V,
the closest radial/cross-track approach the current ROE give, the active
target's index, for the impulsive law with ``differential_drag`` the
estimated decay of ``a da`` and the part of it the guidance compensates
(m/day), and, for the continuous law, the commanded and applied force.
"""

from __future__ import annotations

import copy
import dataclasses
import math
from typing import Any

import numpy as np

import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel
from Basilisk.fswAlgorithms import meanOEFeedback
from Basilisk.simulation import simpleNav
from Basilisk.utilities import macros, orbitalMotion

from .. import constants
from ..config import registry
from ..schema.scenario import OrbitIC, RoeFormationConfig, RoeTargetConfig, ScenarioValidationError, SpacecraftConfig
from . import build_journal, native_orbit_control, roe
from .orbit_maintenance import (
    MU_DETAIL,
    RADIUS_DETAIL,
    LogThinner,
    PhasingKeepingController,
    StationKeepingController,
    _eclipse_illumination_fraction,
    _log_sunlit_transition,
    journal_follower_links,
    journal_formation_follower,
    journal_formation_navs,
    journal_mean_oe_law,
    journal_shared_thruster,
)
from .propellant_bookkeeping import apply_propellant_burn
from .results import TimeSeries

HOLDING = 0  # state: inside the tolerances, nothing planned
PLANNED = 1  # state: burns planned, waiting for their location
IN_PLANE_BURN = 2  # state: an along-track burn fired
OUT_OF_PLANE_BURN = 3  # state: a cross-track burn fired
DRIFTING = 4  # state: drifting to the target's mean longitude
CONTINUOUS_FIRING = 5  # state: the continuous law fired

_SUNLIT_BINS = 72  # eclipse record by argument of latitude, 5 deg per bin
_DAY_S = 86400.0  # [s]
_PLACEMENT_ITERATIONS = 6  # follower_orbit's mean/osculating correction (below a millimetre in two)
# The guidance's rules are named parameters, roe_formation.<name> (config.parameters,
# docs/models/roe-formation.md): read once, when the controller is built (rule()).


def rule(name: str, scenario=None):
    """The ROE guidance's rule ``roe_formation.<name>`` in effect for
    ``scenario`` (``config.parameters``; ``docs/models/roe-formation.md``)."""
    return registry.value(f"roe_formation.{name}", scenario)


def mean_elements(r_m, v_mps, mu: float, req: float, j2: float) -> roe.MeanElements | None:
    """Mean classical elements from an osculating state (``clMeanOscMap``,
    sign -1); ``None`` when the state is not a closed orbit."""
    try:
        osc = orbitalMotion.rv2elem(mu, np.asarray(r_m, dtype=float), np.asarray(v_mps, dtype=float))
        if not (0.0 <= osc.e < 1.0 and osc.a > 0.0):
            return None
        mean = orbitalMotion.ClassicElements()
        orbitalMotion.clMeanOscMap(req, j2, osc, mean, -1)
        mean_anomaly = orbitalMotion.E2M(orbitalMotion.f2E(mean.f, mean.e), mean.e)
    except (ValueError, ZeroDivisionError):
        return None
    values = (mean.a, mean.e, mean.i, mean.Omega, mean.omega, mean_anomaly)
    if not all(math.isfinite(x) for x in values):
        return None
    return roe.MeanElements(*values)


def equinoctial_target(chief: roe.MeanElements, target_roe) -> list[float]:
    """``meanOEFeedback``'s ``targetDiffOeMean`` for oeType 1 (``[da/a,
    dP1, dP2, dQ1, dQ2, dl]``, deputy minus chief) that puts the deputy
    at ``target_roe`` (dimensionless) from ``chief``."""
    deputy = roe.deputy_elements_from_roe(chief, target_roe)
    sets = []
    for elements in (chief, deputy):
        classic = orbitalMotion.ClassicElements()
        classic.a, classic.e, classic.i = elements.a, elements.e, elements.i
        classic.Omega, classic.omega = elements.raan, elements.argp
        classic.f = orbitalMotion.E2f(orbitalMotion.M2E(elements.mean_anomaly, elements.e), elements.e)
        eq = orbitalMotion.EquinoctialElements()
        orbitalMotion.clElem2eqElem(classic, eq)
        sets.append(eq)
    c, d = sets
    return [(d.a - c.a) / c.a, d.P1 - c.P1, d.P2 - c.P2, d.Q1 - c.Q1, d.Q2 - c.Q2, roe.wrap_pi(d.l - c.l)]


def follower_orbit(chief_orbit: OrbitIC, roe_m, req: float, j2: float) -> OrbitIC:
    """The follower's osculating classical elements that put it at
    ``roe_m`` [m] from a chief on ``chief_orbit`` (classical elements):
    the chief's elements to mean (``clMeanOscMap``, sign -1), the
    follower's mean elements from the ROE
    (:func:`.roe.deputy_elements_from_roe`), and those back to osculating
    (sign +1), corrected until mapping them back gives the follower's mean
    elements. Placing it with osculating differences instead would start
    the formation off by the J2 short-period terms, hundreds of metres."""
    if chief_orbit.type != "classical_elements":
        raise ValueError("the chief's orbit must be given as classical elements")
    osc = orbitalMotion.ClassicElements()
    osc.a = chief_orbit.semi_major_axis_km * 1000.0  # [m]
    osc.e = chief_orbit.eccentricity
    osc.i = math.radians(chief_orbit.inclination_deg)
    osc.Omega = math.radians(chief_orbit.raan_deg)
    osc.omega = math.radians(chief_orbit.arg_periapsis_deg)
    if chief_orbit.anomaly_type == "mean":
        mean_anomaly = math.radians(chief_orbit.mean_anomaly_deg)
        osc.f = orbitalMotion.E2f(orbitalMotion.M2E(mean_anomaly, osc.e), osc.e)
    else:
        osc.f = math.radians(chief_orbit.true_anomaly_deg)
    mean = orbitalMotion.ClassicElements()
    orbitalMotion.clMeanOscMap(req, j2, osc, mean, -1)
    chief = roe.MeanElements(mean.a, mean.e, mean.i, mean.Omega, mean.omega,
                             orbitalMotion.E2M(orbitalMotion.f2E(mean.f, mean.e), mean.e))
    deputy = roe.deputy_elements_from_roe(chief, np.asarray(roe_m, dtype=float) / chief.a)
    deputy_mean = orbitalMotion.ClassicElements()
    deputy_mean.a, deputy_mean.e, deputy_mean.i = deputy.a, deputy.e, deputy.i
    deputy_mean.Omega, deputy_mean.omega = deputy.raan, deputy.argp
    deputy_mean.f = orbitalMotion.E2f(orbitalMotion.M2E(deputy.mean_anomaly, deputy.e), deputy.e)
    deputy_osc = orbitalMotion.ClassicElements()
    orbitalMotion.clMeanOscMap(req, j2, deputy_mean, deputy_osc, 1)
    # The first-order map is not its own inverse (second order in J2: a
    # few metres of semi-major axis, which drift the formation hundreds of
    # metres a day): correct the osculating elements until their mean
    # elements are the follower's.
    # In the near-circular orbit's well-conditioned elements: the
    # eccentricity vector and the argument of latitude, not e, omega, f.
    def nonsingular(el):
        return np.array([el.a, el.e * math.cos(el.omega), el.e * math.sin(el.omega), el.i, el.Omega,
                         el.omega + el.f])

    wanted = nonsingular(deputy_mean)
    for _ in range(_PLACEMENT_ITERATIONS):
        back = orbitalMotion.ClassicElements()
        orbitalMotion.clMeanOscMap(req, j2, deputy_osc, back, -1)
        step = wanted - nonsingular(back)
        step[4:] = [roe.wrap_pi(x) for x in step[4:]]
        a_, ex, ey, inc, raan, u = nonsingular(deputy_osc) + step
        deputy_osc.a, deputy_osc.i, deputy_osc.Omega = a_, inc, raan
        deputy_osc.e, deputy_osc.omega = math.hypot(ex, ey), math.atan2(ey, ex)
        deputy_osc.f = u - deputy_osc.omega
    return OrbitIC(type="classical_elements", semi_major_axis_km=deputy_osc.a / 1000.0,
                   eccentricity=deputy_osc.e, inclination_deg=math.degrees(deputy_osc.i),
                   raan_deg=math.degrees(deputy_osc.Omega) % 360.0,
                   arg_periapsis_deg=math.degrees(deputy_osc.omega) % 360.0, anomaly_type="true",
                   true_anomaly_deg=math.degrees(deputy_osc.f) % 360.0,
                   element_frame=chief_orbit.element_frame)  # the chief's plane of reference (SIM-07)


def generate_roe_follower(chief: SpacecraftConfig, template: SpacecraftConfig, follower_name: str, roe_m,
                          control_law: str = "impulsive") -> SpacecraftConfig:
    """A follower cloned from ``template`` (mass, hardware, attitude
    control unchanged), placed at ``roe_m`` [m] from ``chief``
    (:func:`follower_orbit`, with Basilisk's Earth J2 and equatorial
    radius, as the run measures them) and holding it with an ROE
    formation. The template's station keeping provides the thruster and
    tank. Raises ScenarioValidationError when that is missing or the
    chief's orbit is not classical elements."""
    if template.station_keeping is None:
        raise ScenarioValidationError(
            f"{template.name} has no station keeping: an ROE formation fires that thruster -- add station "
            "keeping to it, or pick another template spacecraft")
    if chief.orbit.type != "classical_elements":
        raise ScenarioValidationError(f"chief {chief.name!r}'s orbit must be classical elements, not "
                                      f"{chief.orbit.type!r}")
    follower = copy.deepcopy(template)
    follower.name = follower_name
    follower.orbit = follower_orbit(chief.orbit, roe_m, orbitalMotion.REQ_EARTH * 1000.0, orbitalMotion.J2_EARTH)
    follower.phasing_keeping = None
    follower.roe_formation = RoeFormationConfig(chief_spacecraft=chief.name, control_law=control_law,
                                                targets=[RoeTargetConfig(0.0, [float(x) for x in roe_m])])
    return follower


class RoeTargetSchedule:
    """The active ROE target [m] at a time: each target from its
    ``start_day`` on."""

    def __init__(self, config: RoeFormationConfig):
        self.starts_s = [t.start_day * _DAY_S for t in config.targets]  # [s]
        self.targets_m = [np.asarray(t.roe_m, dtype=float) for t in config.targets]  # [m]

    def index_at(self, t_s: float) -> int:
        index = 0
        for k, start in enumerate(self.starts_s):
            if t_s >= start:
                index = k
        return index


class _Pending:
    """One scheduled burn (or part of one)."""

    def __init__(self, center_s: float, burn: roe.Burn):
        self.centerS = center_s  # [s] sim time of the burn's planned argument of latitude
        self.burn = burn
        self.remainingDv = burn.magnitude  # [m/s]
        self.eclipseTries = 0


class RoeFormationController(sysModel.SysModel):
    """One follower's ROE formation controller. Build with
    :func:`build_roe_formation`."""

    def __init__(self, name: str, config: RoeFormationConfig, mu: float, req: float, j2: float,
                 thrust_n: float, isp_s: float, dry_mass_kg: float, eclipse_sunlit_threshold: float,
                 g0_mps2: float = constants.STANDARD_GRAVITY_M_S2, scenario=None):
        super().__init__()
        self.ModelTag = name
        self.config = config
        self.controlLaw = config.control_law
        self.schedule = RoeTargetSchedule(config)

        self.scStateInMsgA = messaging.SCStatesMsgReader()  # chief
        self.scStateInMsgB = messaging.SCStatesMsgReader()  # follower
        self.eclipseInMsgB = messaging.EclipseMsgReader()
        self.forceInMsg = messaging.CmdForceInertialMsgReader()  # "continuous": meanOEFeedback's request

        # Wired by build_roe_formation.
        self.extForceEffectorB = None
        self.scObjectB = None
        self.altitudeControllerB: StationKeepingController | None = None
        self.thruster = None  # the follower's shared ThrusterOnTimeModel
        self.lawModule: Any = None  # "continuous": the meanOEFeedback module

        self.mu, self.req, self.j2 = mu, req, j2  # [m^3/s^2], [m], [-]
        self.thrustN = thrust_n  # [N]
        self.ispS = isp_s  # [s]
        self.g0 = g0_mps2  # [m/s^2]
        self.dryMass = dry_mass_kg  # [kg]
        self.sunlitThreshold = eclipse_sunlit_threshold  # [-]
        # The guidance's rules (roe_formation.<name>), as the scenario's project configuration sets them.
        self.holdingCheckFraction = rule("holding_check_fraction", scenario)  # [orbit]
        self.glideOrbits = rule("glide_orbits", scenario)  # [orbit]
        self.directDlFactor = rule("direct_dl_factor", scenario)  # [-]
        self.eclipseRetries = rule("eclipse_retries", scenario)  # [-]
        self.dragMinOrbits = rule("drag_min_orbits", scenario)  # [orbit]
        self.dragJumpM = rule("drag_jump_m", scenario)  # [m]
        self.dragHoldFraction = rule("drag_hold_fraction", scenario)  # [-]
        self.dragLookaheadOrbits = rule("drag_lookahead_orbits", scenario)  # [orbit]
        self.dragTriggerFraction = rule("drag_trigger_fraction", scenario)  # [-]
        self.dragSignificanceFraction = rule("drag_significance_fraction", scenario)  # [-]
        self.slowDriftFraction = rule("slow_drift_fraction", scenario)  # [-]
        self.stopBandFactor = rule("stop_band_factor", scenario)  # [-]
        self.cutbackBandFactor = rule("cutback_band_factor", scenario)  # [-]
        self.stopReachedFraction = rule("stop_reached_fraction", scenario)  # [-]
        self.minCheckS = rule("min_check_s", scenario)  # [s]
        self.replanShiftFraction = rule("replan_shift_fraction", scenario)  # [-]

        self.state = HOLDING
        self._lastT: float | None = None  # [s]
        self._targetIndex: int | None = None
        self._nextDecisionT = 0.0  # [s]
        self._driftDa: float | None = None  # [-] the da a drift in progress holds
        self._pending: list[_Pending] = []
        self._firing: _Pending | None = None
        self._sunlit = np.ones(_SUNLIT_BINS, dtype=bool)  # by argument of latitude, from the last orbit
        self._lastInSun: bool | None = None
        self._lastRefreshT: float | None = None  # [s] "continuous": when the target was last set
        self._cumulativeDv = 0.0  # [m/s]
        self._loggedState = HOLDING
        self._peakCommandSinceLog = 0.0  # [N]
        self._peakAppliedSinceLog = 0.0  # [N]
        self._direction = np.zeros(3)

        self.lastRoeM = np.full(6, np.nan)  # [m]
        self.lastErrorM = np.full(6, np.nan)  # [m]
        self.estimateDrag = self.controlLaw == "impulsive" and config.differential_drag
        self.dragEstimator: roe.DifferentialDragEstimator | None = None  # made on the first measurement
        self._dragEstimate: float | None = None  # [1/s] the latest fit of da_dot
        self._dragRate: float | None = None  # [1/s] the da_dot the guidance plans with (None: none)
        self._thrustLastTick = False
        self._chiefA = math.nan  # [m] the chief's mean semi-major axis at the last measurement

        self.logThinner = LogThinner()
        self.tLog: list = []
        self.roeLog: list = []  # [m] six mean ROE times the chief's mean semi-major axis
        self.errorLog: list = []  # [m] ROE minus the active target
        self.stateLog: list = []
        self.deltaVLog: list = []  # [m/s]
        self.propellantLog: list = []  # [kg]
        self.minSeparationLog: list = []  # [m]
        self.targetIndexLog: list = []
        self.commandedForceLog: list = []  # [N] "continuous"
        self.appliedForceLog: list = []  # [N] "continuous"
        self.dragRateLog: list = []  # [m/day] estimated and compensated decay of a*da

    # -- helpers ----------------------------------------------------------
    def Reset(self, CurrentSimNanos):
        self._lastT = CurrentSimNanos * macros.NANO2SEC
        self._targetIndex = None
        self._nextDecisionT = self._lastT
        self._driftDa = None
        self._pending = []
        self._firing = None
        self._lastRefreshT = None
        self.dragEstimator = None
        self._dragEstimate = None
        self._dragRate = None
        self._thrustLastTick = False
        if self.extForceEffectorB is not None:
            self.extForceEffectorB.extForce_N = [0.0, 0.0, 0.0]

    def _bin(self, u: float) -> int:
        return int((u % (2.0 * math.pi)) / (2.0 * math.pi) * _SUNLIT_BINS) % _SUNLIT_BINS

    def _sunlit_at(self, u: float, half_arc: float) -> bool:
        """Whether the arc of ``half_arc`` [rad] either side of ``u`` was
        sunlit on the last orbit."""
        steps = max(1, int(math.ceil(2.0 * half_arc / (2.0 * math.pi / _SUNLIT_BINS))))
        return all(self._sunlit[self._bin(u - half_arc + k * 2.0 * half_arc / steps)] for k in range(steps + 1))

    def new_drag_estimator(self, a: float, n: float) -> roe.DifferentialDragEstimator:
        """The decay estimator for a chief of mean semi-major axis ``a``
        [m] and mean motion ``n`` [rad/s]: the rules drag_min_orbits and
        drag_jump_m in its units."""
        return roe.DifferentialDragEstimator(window_s=self.config.drag_estimate_window_days * _DAY_S,
                                             min_span_s=self.dragMinOrbits * 2.0 * math.pi / n,
                                             jump_da=self.dragJumpM / a)

    def _log(self, t: float, propellant_kg: float, min_separation_m: float) -> None:
        if not self.logThinner.due(t):
            return
        self.tLog.append(t)
        self.roeLog.append(self.lastRoeM.copy())
        self.errorLog.append(self.lastErrorM.copy())
        self.stateLog.append(self._loggedState)
        self.deltaVLog.append(self._cumulativeDv)
        self.propellantLog.append(propellant_kg)
        self.minSeparationLog.append(min_separation_m)
        self.targetIndexLog.append(self._targetIndex if self._targetIndex is not None else 0)
        self.commandedForceLog.append(self._peakCommandSinceLog)
        self.appliedForceLog.append(self._peakAppliedSinceLog)
        to_m_per_day = self._chiefA * _DAY_S  # [m*s/day] da_dot [1/s] to a*da_dot [m/day]
        self.dragRateLog.append((self._dragEstimate * to_m_per_day if self._dragEstimate is not None else math.nan,
                                 self._dragRate * to_m_per_day if self._dragRate is not None else 0.0))
        self._loggedState = HOLDING
        self._peakCommandSinceLog = 0.0
        self._peakAppliedSinceLog = 0.0

    def _note_state(self, state: int) -> None:
        """The logged state is the most telling one since the last sample:
        a burn, then a drift, then a plan."""
        rank = {HOLDING: 0, PLANNED: 1, DRIFTING: 2, IN_PLANE_BURN: 3, OUT_OF_PLANE_BURN: 3, CONTINUOUS_FIRING: 3}
        self.state = state
        if rank[state] >= rank[self._loggedState]:
            self._loggedState = state

    def _fire(self, force_direction, want_n: float, remaining_dv: float | None, mass_kg: float, dt: float,
              in_sun: bool, u: float, v: float, n: float) -> float:
        """Fires the shared thruster this tick; returns the thrust [N]."""
        tracker = self.altitudeControllerB
        if tracker.burnOn or self.thruster.firing_owned_by(tracker) or tracker.propellant <= 1e-9:
            return 0.0
        thrust, _extra_dv, _too_small = self.thruster.command(
            owner=self, want_firing=want_n > 0.0, remaining_dv=remaining_dv, sign=0.0, thrust_n=want_n,
            mass_kg=mass_kg, dt_s=dt, in_sun=in_sun, u_rad=u, v_mps=v, mean_motion=n)
        if thrust > 0.0:
            self._direction = np.asarray(force_direction, dtype=float)
        return thrust

    # -- the impulsive law ------------------------------------------------
    def _decide(self, t: float, roe_now, target, chief: roe.MeanElements, u: float, n: float,
                mass_kg: float) -> None:
        a = chief.a
        tolerance = [x / a for x in self.config.tolerance_m]
        burn_half_arc = math.pi * self.config.max_burn_fraction_of_orbit
        period_s = 2.0 * math.pi / n
        longest_s = period_s * self.config.max_burn_fraction_of_orbit  # [s] the longest burn part
        max_dv = longest_s * self.thrustN / mass_kg  # [m/s]

        def plan(roe_used, stop_drift: bool, drift_da: float | None = None, tolerance=tolerance):
            correction = roe.plan_correction(
                roe_used, target, chief, tolerance, self.config.correction_window_days * _DAY_S,
                self.config.max_drift_m / a, self._driftDa if drift_da is None else drift_da, stop_drift,
                lambda location: self._sunlit_at(location, burn_half_arc), self.j2, self.req, self.mu)
            burns = [b for b in correction.burns if b.magnitude > 0.0]
            return correction, roe.schedule_burns(burns, u, n, max_dv, min_lead_s=0.5 * longest_s + 1.0,
                                                  min_separation_s=1.5 * longest_s)

        if self.dragEstimator is not None:
            self._dragEstimate = self.dragEstimator.rate()
            significant = self._dragEstimate is not None and roe.drag_is_significant(
                self._dragEstimate, tolerance[1], self.config.correction_window_days * _DAY_S, n,
                self.dragSignificanceFraction)
            self._dragRate = self._dragEstimate if significant else None

        error_dl = roe.wrap_pi(float(roe_now[1] - target[1]))
        next_check_s = period_s * self.holdingCheckFraction
        if self._driftDa is not None:
            # The stop burns take time to fire, and dl keeps drifting until
            # they do (roe.sequence_dl_shift); where it ends depends on which
            # pass over their locations they use, in steps of 1.5 n da T.
            # So the drift glides in: its da is cut back to close the rest
            # in no less than glide_orbits, down to the slow da whose stop
            # steps fit the tolerance, and it stops from there, once stopping
            # now brings dl to (or past) the target. The bands
            # (stop_band_factor, cutback_band_factor) keep a drift from being
            # planned again at each check.
            slow_da = max(self.slowDriftFraction * tolerance[0], tolerance[1] / (1.5 * n * period_s))
            glide_da = max(slow_da, abs(error_dl) / (1.5 * n * self.glideOrbits * period_s))
            stop, stop_scheduled = plan(roe_now, stop_drift=True)
            final = error_dl + roe.sequence_dl_shift(stop_scheduled, a, n)
            reached = final * error_dl <= 0.0 or abs(final) < self.stopReachedFraction * tolerance[1]
            if reached and abs(self._driftDa) <= self.stopBandFactor * slow_da:
                correction, scheduled = stop, stop_scheduled
            elif abs(self._driftDa) > self.cutbackBandFactor * glide_da:
                correction, scheduled = plan(roe_now, stop_drift=False,
                                             drift_da=math.copysign(glide_da, self._driftDa))
            else:
                correction, scheduled = plan(roe_now, stop_drift=False)
                rate = 1.5 * n * abs(self._driftDa)  # [1/s] how fast dl moves
                if rate > 0.0:  # look again before the stop is due
                    next_check_s = min(next_check_s, max(self.minCheckS, abs(final) / rate))
        elif abs(error_dl) <= self.directDlFactor * tolerance[1]:
            correction, scheduled = self._direct(roe_now, target, chief, tolerance, u, n, mass_kg, plan)
        else:
            correction, scheduled = plan(roe_now, stop_drift=False)
            # The burns set da only one by one, so dl ends up elsewhere than
            # the plan assumed: plan once more from where they lead.
            shift = roe.sequence_dl_shift(scheduled, a, n)
            if abs(shift) > self.replanShiftFraction * tolerance[1]:
                shifted = np.array(roe_now, dtype=float)
                shifted[1] += shift
                correction, scheduled = plan(shifted, stop_drift=False)
        self._driftDa = correction.drift_da
        self._pending = [_Pending(t + when, burn) for when, burn in scheduled]
        self._nextDecisionT = t + next_check_s if not self._pending else math.inf

    def _direct(self, roe_now, target, chief: roe.MeanElements, tolerance, u: float, n: float, mass_kg: float,
                plan):
        """A small correction without a drift: the cross-track burn as
        planned, and along-track burns over the next two orbits that set
        da, the e vector and dl together (:func:`.roe.in_plane_sequence`),
        so an e-vector correction does not throw dl out. Falls back to the
        drift plan when a burn would be longer than a part may be.

        With a differential-drag decay to plan with (``self._dragRate``),
        da and dl are also corrected when either, about as far ahead as a
        correction takes, would be past its share of a drag cycle, and the
        sequence sets them for the next cycle, decay included
        (:func:`.roe.drag_hold_cycle`)."""
        a = chief.a
        period_s = 2.0 * math.pi / n
        longest_s = period_s * self.config.max_burn_fraction_of_orbit  # [s]
        error = np.asarray(roe_now, dtype=float) - target
        error[1] = roe.wrap_pi(float(error[1]))
        cross_only = list(tolerance)
        cross_only[1] = math.inf  # dl is the sequence's
        correction, scheduled = plan(roe_now, stop_drift=False, tolerance=cross_only)
        scheduled = [(when, burn) for when, burn in scheduled if burn.kind == "out-of-plane"]
        needs_in_plane = (abs(error[0]) > tolerance[0] or math.hypot(error[2], error[3]) > tolerance[2]
                          or abs(error[1]) > tolerance[1])
        da_dot = self._dragRate if self._dragRate is not None else 0.0  # [1/s]
        cycle = roe.drag_hold_cycle(da_dot, tolerance[0], tolerance[1], n, self.dragHoldFraction)
        if da_dot != 0.0 and not needs_in_plane:
            ahead = roe.propagate_roe(roe_now, chief, self.dragLookaheadOrbits * period_s, self.j2, self.req,
                                      self.mu, da_dot) - target
            ahead[1] = roe.wrap_pi(float(ahead[1]))
            needs_in_plane = (abs(ahead[0]) > self.dragTriggerFraction * tolerance[0]
                              or abs(ahead[1]) > self.dragTriggerFraction * tolerance[1])
        if not needs_in_plane:
            return correction, scheduled
        u1 = math.atan2(-error[3], -error[2]) if math.hypot(error[2], error[3]) > 0.0 else u + math.pi / 2.0
        burn_half_arc = math.pi * self.config.max_burn_fraction_of_orbit
        locations = [u1, u1 + math.pi]
        if not all(self._sunlit_at(x, burn_half_arc) for x in locations):
            locations = roe.sunlit_locations(lambda x: self._sunlit_at(x, burn_half_arc), locations)
        times, places = [], []
        for location in locations:
            lead_s = ((location - u) % (2.0 * math.pi)) / n
            if lead_s < 0.5 * longest_s + 1.0:
                lead_s += period_s
            times += [lead_s, lead_s + period_s]
            places += [location, location]
        sequence = roe.in_plane_sequence(cycle.da_bias - float(error[0]), -float(error[2]), -float(error[3]),
                                         cycle.dl_offset - float(error[1]), float(roe_now[0]), times, places, a,
                                         n, da_dot)
        max_dv = longest_s * self.thrustN / mass_kg  # [m/s]
        if any(burn.magnitude > max_dv for _, burn in sequence):
            return plan(roe_now, stop_drift=False)
        for index, (when, burn) in enumerate(scheduled):  # keep the cross-track burn clear of the sequence
            while any(abs(when - other) < 1.5 * longest_s for other, _ in sequence):
                when += period_s
            scheduled[index] = (when, burn)
        return correction, sorted(sequence + scheduled, key=lambda p: p[0])

    def _impulsive(self, t: float, dt: float, roe_now, target, chief, rB, vB, u: float, n: float,
                   mass_kg: float, in_sun: bool) -> float:
        """This tick's thrust [N] of the impulsive law."""
        if self._firing is None and not self._pending and t >= self._nextDecisionT:
            self._decide(t, roe_now, target, chief, u, n, mass_kg)

        thrust = 0.0
        if self._firing is None and self._pending:
            nextBurn = self._pending[0]
            on_time = nextBurn.remainingDv * mass_kg / self.thrustN  # [s]
            if t >= nextBurn.centerS - 0.5 * on_time:
                self._firing = self._pending.pop(0)
        if self._firing is not None:
            burn = self._firing
            rHat = rB / np.linalg.norm(rB)
            hHat = np.cross(rB, vB)
            hHat = hHat / np.linalg.norm(hHat)
            tHat = np.cross(hHat, rHat)
            dv_r, dv_t, dv_n = burn.burn.dv_rtn
            direction = dv_r * rHat + dv_t * tHat + dv_n * hHat
            direction = direction / np.linalg.norm(direction)
            if not in_sun:
                # Eclipse at the burn: an orbit later, at the same place.
                period_s = 2.0 * math.pi / n
                burn.eclipseTries += 1
                self._firing = None
                if burn.eclipseTries >= self.eclipseRetries:
                    self._pending = []
                    self._nextDecisionT = t
                else:
                    burn.centerS += period_s
                    self._pending.insert(0, burn)
                    self._pending.sort(key=lambda p: p.centerS)
            else:
                thrust = self._fire(direction, self.thrustN, burn.remainingDv, mass_kg, dt, in_sun, u,
                                    float(np.linalg.norm(vB)), n)
                delivered = thrust / mass_kg * dt  # [m/s]
                burn.remainingDv -= delivered
                if burn.remainingDv <= 1e-9 or (thrust == 0.0 and not self.thruster.firing_owned_by(self)):
                    self._firing = None
                    if not self._pending:  # look again one orbit later; a quarter while drifting
                        self._nextDecisionT = t + 2.0 * math.pi / n * (
                            self.holdingCheckFraction if self._driftDa is not None else 1.0)
                if thrust > 0.0:
                    self._note_state(IN_PLANE_BURN if burn.burn.kind == "in-plane" else OUT_OF_PLANE_BURN)
        if thrust == 0.0:
            if self._driftDa is not None:
                self._note_state(DRIFTING)
            elif self._pending or self._firing is not None:
                self._note_state(PLANNED)
            else:
                self._note_state(HOLDING)
        return thrust

    # -- the continuous law -----------------------------------------------
    def _refresh_target(self, chief, target) -> None:
        self.lawModule.targetDiffOeMean = equinoctial_target(chief, target)

    def _continuous(self, t: float, dt: float, chief, target, rB, vB, u: float, n: float, mass_kg: float,
                    in_sun: bool, target_changed: bool) -> float:
        if self.lawModule is not None and (target_changed or self._lastRefreshT is None
                                           or t - self._lastRefreshT >= self.config.target_refresh_s):
            self._refresh_target(chief, target)
            self._lastRefreshT = t
        request = np.array(self.forceInMsg().forceRequestInertial) if self.forceInMsg.isLinked() else np.zeros(3)
        request_n = float(np.linalg.norm(request)) if np.all(np.isfinite(request)) else 0.0  # [N]
        self._peakCommandSinceLog = max(self._peakCommandSinceLog, request_n)
        thrust = 0.0
        if request_n > 0.0:
            want_n = min(request_n, self.thrustN)
            thrust = self._fire(request / request_n, want_n, want_n * dt / mass_kg, mass_kg, dt, in_sun, u,
                                float(np.linalg.norm(vB)), n)
        self._peakAppliedSinceLog = max(self._peakAppliedSinceLog, thrust)
        self._note_state(CONTINUOUS_FIRING if thrust > 0.0 else HOLDING)
        return thrust

    # -- each tick ----------------------------------------------------------
    def UpdateState(self, CurrentSimNanos):
        t = CurrentSimNanos * macros.NANO2SEC  # [s]
        dt = t - self._lastT if self._lastT is not None else 0.0  # [s]
        self._lastT = t
        tracker = self.altitudeControllerB

        stateA, stateB = self.scStateInMsgA(), self.scStateInMsgB()
        rA, vA = np.array(stateA.r_BN_N), np.array(stateA.v_BN_N)
        rB, vB = np.array(stateB.r_BN_N), np.array(stateB.v_BN_N)
        chief = mean_elements(rA, vA, self.mu, self.req, self.j2)
        deputy = mean_elements(rB, vB, self.mu, self.req, self.j2)
        if chief is None or deputy is None or abs(math.sin(chief.i)) < 1e-9:
            if self.extForceEffectorB is not None:
                self.extForceEffectorB.extForce_N = [0.0, 0.0, 0.0]
            self.lastRoeM = np.full(6, np.nan)
            self.lastErrorM = np.full(6, np.nan)
            self._log(t, tracker.propellant, float("nan"))
            return

        a = chief.a
        n = math.sqrt(self.mu / a ** 3)  # [rad/s]
        roe_now = roe.roe_from_mean_elements(chief, deputy)
        index = self.schedule.index_at(t)
        target = self.schedule.targets_m[index] / a
        target_changed = index != self._targetIndex
        if target_changed:
            self._targetIndex = index
            if self._firing is None:  # a firing in progress finishes; the rest is planned again
                self._pending = []
            self._driftDa = None
            self._nextDecisionT = t
        error = roe_now - target
        error[1] = roe.wrap_pi(float(error[1]))
        self.lastRoeM = roe_now * a
        self.lastErrorM = error * a
        self._chiefA = a
        if self.estimateDrag:
            if self.dragEstimator is None:
                self.dragEstimator = self.new_drag_estimator(a, n)
            self.dragEstimator.add(t, float(roe_now[0]), new_segment=self._thrustLastTick)

        u = PhasingKeepingController._argument_of_latitude(rB, vB)
        in_sun = True
        if self.eclipseInMsgB.isLinked():
            illumination = _eclipse_illumination_fraction(self.eclipseInMsgB())
            in_sun = illumination > self.sunlitThreshold
            self._lastInSun = _log_sunlit_transition(self.ModelTag, t, illumination, in_sun, self._lastInSun)
            self._sunlit[self._bin(u)] = in_sun

        mass_kg = (self.scObjectB.scMassOutMsg.read().massSC if self.scObjectB is not None
                   else self.dryMass + tracker.propellant)  # [kg]
        if self.controlLaw == "impulsive":
            thrust = self._impulsive(t, dt, roe_now, target, chief, rB, vB, u, n, mass_kg, in_sun)
        else:
            thrust = self._continuous(t, dt, chief, target, rB, vB, u, n, mass_kg, in_sun, target_changed)

        if thrust > 0.0:
            self._cumulativeDv += thrust / mass_kg * dt  # [m/s]
        hub_mass = self.scObjectB.hub.mHub if self.scObjectB is not None else self.dryMass + tracker.propellant
        new_mass, tracker.propellant, _burned_kg, _m_dot = apply_propellant_burn(
            hub_mass, tracker.propellant, thrust, self.ispS, dt, self.g0)
        if self.scObjectB is not None:
            self.scObjectB.hub.mHub = new_mass
        held_by_station_keeping = tracker.burnOn or self.thruster.firing_owned_by(tracker)
        self._thrustLastTick = thrust > 0.0 or held_by_station_keeping
        if self.extForceEffectorB is not None and not held_by_station_keeping:
            self.extForceEffectorB.extForce_N = (thrust * self._direction).tolist()

        margin_m = roe.min_radial_normal_separation(roe_now, a)
        self._log(t, tracker.propellant, margin_m)

def build_roe_formation(scSim, task_name: str, tag: str, mu: float, chief_sc_object, follower_sc_object,
                        follower_station_keeping_controller: StationKeepingController, follower_eclipse_out_msg,
                        config: RoeFormationConfig, central_radius_m: float, j2: float,
                        scenario=None, sc_index: int = 0, links: dict | None = None) -> RoeFormationController:
    """Builds one follower's :class:`RoeFormationController` on
    ``task_name``; for the continuous law, ``meanOEFeedback`` with truth
    navigation of both spacecraft (``simpleNav``, no noise) before it, so
    the controller reads this tick's request. ``sc_index`` and ``links``
    (the name of ``follower_eclipse_out_msg``, ``"eclipse"``) are for the
    build journal only."""
    station_keeping = follower_station_keeping_controller
    law, navs = None, []
    controller = native_orbit_control.orbit_controller(RoeFormationController)(
        name=f"{tag}RoeFormation", config=config, mu=mu, req=central_radius_m, j2=j2,
        thrust_n=station_keeping.thrustN, isp_s=station_keeping.ispS, dry_mass_kg=station_keeping.dryMass,
        eclipse_sunlit_threshold=station_keeping.sunlitThreshold, scenario=scenario)

    if config.control_law == "continuous":
        navs = []
        for role, sc_object in (("Chief", chief_sc_object), ("Follower", follower_sc_object)):
            nav = simpleNav.SimpleNav()
            nav.ModelTag = f"{tag}RoeNav{role}"
            nav.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
            scSim.AddModelToTask(task_name, nav)
            navs.append(nav)
        law = meanOEFeedback.meanOEFeedback()
        law.ModelTag = f"{tag}RoeMeanOEFeedback"
        law.chiefTransInMsg.subscribeTo(navs[0].transOutMsg)
        law.deputyTransInMsg.subscribeTo(navs[1].transOutMsg)
        mass_kg = station_keeping.dryMass + station_keeping.propellant  # [kg] at the start
        law.K = (np.eye(6) * config.continuous_gain * mass_kg).flatten().tolist()  # [N*m/s]
        law.oeType = 1  # equinoctial: non-singular at e = 0
        law.mu = mu  # [m^3/s^2]
        law.req = central_radius_m  # [m]
        law.J2 = j2  # [-]
        law.targetDiffOeMean = [0.0] * 6  # set from the ROE target on the first tick
        scSim.AddModelToTask(task_name, law)
        controller.lawModule = law
        controller._navs = navs  # keep the SWIG objects alive with the controller
        controller.forceInMsg.subscribeTo(law.forceOutMsg)

    controller.scStateInMsgA.subscribeTo(chief_sc_object.scStateOutMsg)
    controller.scStateInMsgB.subscribeTo(follower_sc_object.scStateOutMsg)
    if follower_eclipse_out_msg is not None:
        controller.eclipseInMsgB.subscribeTo(follower_eclipse_out_msg)
    controller.extForceEffectorB = station_keeping.extForceEffector
    controller.scObjectB = follower_sc_object
    controller.altitudeControllerB = station_keeping
    controller.thruster = station_keeping.thruster
    # The ROE controller holds the relative semi-major axis, the chief's
    # reboosts included: the follower's station keeping never fires on its
    # own (formation follower with nothing to follow).
    station_keeping.formationFollower = True
    station_keeping.formationReference = None
    if build_journal.enabled():
        _journal(controller, law, navs, station_keeping, chief_sc_object, follower_sc_object, config,
                 (links or {}).get("eclipse") if follower_eclipse_out_msg is not None else None, sc_index)
    scSim.AddModelToTask(task_name, controller)
    return controller


ROE_COLUMNS = tuple(f"a_{label}" for label in roe.ROE_LABELS)  # each ROE times the chief's semi-major axis


def result_series(name: str, controller: RoeFormationController) -> list[TimeSeries]:
    """The controller's telemetry as ``{name}.roe_formation.*`` series."""
    t_s = np.asarray(controller.tLog)
    prefix = f"{name}.roe_formation"
    series = [
        TimeSeries(f"{prefix}.roe", t_s, ROE_COLUMNS, np.asarray(controller.roeLog).reshape(-1, 6), units="m"),
        TimeSeries(f"{prefix}.roe_error", t_s, ROE_COLUMNS, np.asarray(controller.errorLog).reshape(-1, 6),
                   units="m"),
        TimeSeries(f"{prefix}.state", t_s, ("state",), np.asarray(controller.stateLog, dtype=float), units="-"),
        # this controller's own delta-V; the tank is the station keeping's
        # ({name}.station_keeping.propellant_remaining), as for phasing keeping
        TimeSeries(f"{prefix}.delta_v", t_s, ("cumulative_delta_v",), np.asarray(controller.deltaVLog),
                   units="m/s"),
        TimeSeries(f"{prefix}.min_rn_separation", t_s, ("min_rn_separation",),
                   np.asarray(controller.minSeparationLog), units="m"),
        TimeSeries(f"{prefix}.target_index", t_s, ("target_index",),
                   np.asarray(controller.targetIndexLog, dtype=float), units="-"),
    ]
    if controller.estimateDrag:
        series.append(TimeSeries(f"{prefix}.drag_da_rate", t_s, ("estimated", "compensated"),
                                 np.asarray(controller.dragRateLog, dtype=float).reshape(-1, 2), units="m/day"))
    if controller.controlLaw == "continuous":
        series.append(TimeSeries(f"{prefix}.force", t_s, ("commanded", "applied"),
                                 np.column_stack([controller.commandedForceLog, controller.appliedForceLog])
                                 .reshape(-1, 2), units="N"))
    return series


# The guidance's rules on the controller: (attribute, rule, unit).
_RULES = (
    ("holdingCheckFraction", "holding_check_fraction", "orbit"),
    ("glideOrbits", "glide_orbits", "orbit"),
    ("directDlFactor", "direct_dl_factor", ""),
    ("eclipseRetries", "eclipse_retries", ""),
    ("dragMinOrbits", "drag_min_orbits", "orbit"),
    ("dragJumpM", "drag_jump_m", "m"),
    ("dragHoldFraction", "drag_hold_fraction", ""),
    ("dragLookaheadOrbits", "drag_lookahead_orbits", "orbit"),
    ("dragTriggerFraction", "drag_trigger_fraction", ""),
    ("dragSignificanceFraction", "drag_significance_fraction", ""),
    ("slowDriftFraction", "slow_drift_fraction", ""),
    ("stopBandFactor", "stop_band_factor", ""),
    ("cutbackBandFactor", "cutback_band_factor", ""),
    ("stopReachedFraction", "stop_reached_fraction", ""),
    ("minCheckS", "min_check_s", "s"),
    ("replanShiftFraction", "replan_shift_fraction", ""),
)

# The settings of each law that the controller reads from its config: (field, unit).
_LAW_FIELDS = {
    "impulsive": (("tolerance_m", "m"), ("correction_window_days", "day"), ("max_drift_m", "m"),
                  ("max_burn_fraction_of_orbit", ""), ("differential_drag", ""), ("drag_estimate_window_days", "day")),
    "continuous": (("continuous_gain", "m^2/s^3"), ("target_refresh_s", "s")),
}


def _journal(controller, law, navs: list, station_keeping, chief_sc_object, follower_sc_object, config,
             eclipse_link: str | None, sc_index: int) -> None:
    """Record what :func:`build_roe_formation` set on the controller, the
    continuous law and its truth navigation, and the follower's station
    keeping (build journal, slice TR-R2-08)."""
    record, field_kind = build_journal.record, build_journal.FIELD
    at = f"spacecraft[{sc_index}]"
    block = f"{at}.roe_formation"
    record(controller, "controlLaw", controller.controlLaw, field_kind, f"{block}.control_law")
    schedule = controller.schedule
    record(controller, "schedule.starts_s", list(schedule.starts_s), field_kind,
           f"{block}.targets (each target's start_day, day to s)", "s")
    record(controller, "schedule.targets_m", [[float(v) for v in target] for target in schedule.targets_m],
           field_kind, f"{block}.targets (each target's roe_m: a times da, dlambda, dex, dey, dix, diy)", "m")
    record(controller, "config", dataclasses.asdict(config), field_kind,
           f"{block} (the controller keeps the block and reads it at each step)")
    for name, unit in _LAW_FIELDS[config.control_law]:
        record(controller, f"config.{name}", getattr(config, name), field_kind, f"{block}.{name}", unit)
    record(controller, "estimateDrag", controller.estimateDrag, field_kind,
           f"{block}.control_law, {block}.differential_drag (impulsive with differential drag)")
    record(controller, "mu", controller.mu, field_kind, MU_DETAIL, "m^3/s^2")
    record(controller, "req", controller.req, field_kind, RADIUS_DETAIL, "m")
    record(controller, "j2", controller.j2, build_journal.ENGINE_DEFAULT,
           "engine.service: orbitalMotion.J2_EARTH, the J2 of the mean elements (Earth only)")
    for attribute, name, unit in _RULES:
        record(controller, attribute, getattr(controller, attribute), build_journal.PARAMETER,
               f"roe_formation.{name}", unit)
    journal_shared_thruster(controller, station_keeping, at)
    journal_follower_links(controller, chief_sc_object, follower_sc_object, eclipse_link)
    journal_formation_follower(station_keeping, block, None,
                               "the ROE controller holds the relative semi-major axis; it does not hold its own "
                               "altitude")
    if law is None:
        return
    record(controller, "forceInMsg", f"{law.ModelTag}.forceOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.roe_formation: the law's force request")
    journal_formation_navs(navs, [chief_sc_object, follower_sc_object])
    journal_mean_oe_law(law, navs, f"{block}.continuous_gain", at)
    record(law, "targetDiffOeMean", [float(v) for v in law.targetDiffOeMean], build_journal.ENGINE_DEFAULT,
           f"engine.roe_formation: 0 at the build; the controller sets it from {block}.targets on the first step")
