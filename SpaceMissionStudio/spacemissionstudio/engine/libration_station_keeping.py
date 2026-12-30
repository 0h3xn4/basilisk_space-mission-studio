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

"""Station keeping on a libration-point orbit
(:class:`schema.scenario.LibrationStationKeepingConfig`, follow-up FU-LP,
decisions LP-19 to LP-22). Needs Basilisk.

The orbits around L1, L2 and L3 are unstable: a small error grows by a
factor of e in the unstable mode's e-folding time (about 25 days for a
Sun-Earth L2 halo, about 2 days for an Earth-Moon one). The controller is
the x-axis crossing control of Howell and Pernicka ("Stationkeeping method
for libration point trajectories", Journal of Guidance, Control, and
Dynamics 16, 1993): a bounded orbit crosses the x-z plane of the rotating
frame nearly at right angles, so every ``maneuver_interval_days`` it plans
the smallest velocity change after which the first crossing at least one
e-folding time ahead has no x velocity. The prediction uses the real
Earth, Moon and Sun (point masses, their states from the ephemeris), not
the three-body model the orbit was built in: the controller then does not
fight the real gravity's difference from the three-body model, it only
removes the growing error (decision LP-19). The prediction leaves out
solar radiation pressure and the Earth's oblateness; the next burn
corrects what they add.

A burn is flown as a finite burn at the configured thrust along a fixed
inertial direction until the planned delta-V is delivered, through the
controller's own ``extForceTorque``; a burn smaller than
``min_delta_v_m_s`` is skipped. Propellant comes from one tank, tracked
with the rocket equation and fed back into the simulated mass every tick,
as the other station-keeping controllers do.
"""

from __future__ import annotations

import math

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel
from Basilisk.simulation import extForceTorque
from Basilisk.utilities import macros

from .. import constants
from ..config import registry
from ..schema.scenario import LibrationStationKeepingConfig
from . import build_journal, libration, native_orbit_control
from .orbit_maintenance import G0_NOTE, LogThinner
from .propellant_bookkeeping import apply_propellant_burn

_NEWTON_ITERATIONS = 6
_NEWTON_STEP_M_S = 1e-4  # [m/s] a smaller Newton step ends the iteration
_GRADIENT_STEP_M_S = 1e-3  # [m/s] finite-difference step of the gradient


def rule(name: str, scenario=None):
    """Libration station keeping's rule ``libration_station_keeping.<name>`` in effect for ``scenario``
    (``config.parameters``; ``docs/models/orbit-control.md``)."""
    return registry.value(f"libration_station_keeping.{name}", scenario)


def growth_rate(orbit) -> float:
    """The unstable mode's growth rate [1/normalised time] of a periodic orbit (from its monodromy matrix's
    stability index) or, for a Lissajous orbit, of its libration point's linear equations."""
    if getattr(orbit, "family", "") != "lissajous":
        index = max(float(orbit.stability_index), 1.0)
        return math.log(index + math.sqrt(index * index - 1.0)) / float(orbit.period)
    x, y = libration.point_position(orbit.mu, orbit.point)
    full = np.concatenate([[x, y, 0.0, 0.0, 0.0, 0.0], np.eye(6).ravel()])
    matrix = libration._rhs(full, orbit.mu, True)[6:].reshape(6, 6)
    return float(np.max(np.linalg.eigvals(matrix).real))


class EphemerisPredictor:
    """Point-mass prediction of spacecraft states (EME2000, relative to the Earth) under the Earth, the Moon
    and the Sun, their states read from the ephemeris on a grid of ``step_s`` and interpolated (cubic
    Hermite); RK4 at half the grid step (LP-19)."""

    def __init__(self, system: str, mu: float, epoch_utc: str, step_s: float):
        self.system, self.mu, self.epoch_utc, self.step_s = system, mu, epoch_utc, step_s

    def crossing_vx(self, t0: float, states, t_min: float, span: float) -> np.ndarray:
        """The normalised rotating x velocity at the first crossing of the x-z plane at least ``t_min`` [s]
        after ``t0`` [s, the simulation's time] of each of ``states`` (k x 6) [m, m/s]; raises
        :class:`libration.LibrationError` when one does not cross within ``span`` [s]."""
        n = int(math.ceil(span / self.step_s)) + 2
        times = t0 + np.arange(n) * self.step_s
        table = libration.spice_states(self.epoch_utc, times)
        sun, moon = table["sun"], table["moon"]
        x = np.array(states, dtype=float)
        h = self.step_s / 2.0
        t = t0
        rho = self._rotating(times, sun, moon, t, x)
        out = np.full(len(x), np.nan)
        while t < t0 + span:
            k1 = self._rhs(times, sun, moon, t, x)
            k2 = self._rhs(times, sun, moon, t + h / 2, x + h / 2 * k1)
            k3 = self._rhs(times, sun, moon, t + h / 2, x + h / 2 * k2)
            k4 = self._rhs(times, sun, moon, t + h, x + h * k3)
            x = x + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
            t += h
            new = self._rotating(times, sun, moon, t, x)
            if t - t0 >= t_min:
                crossed = np.isnan(out) & (rho[:, 1] * new[:, 1] < 0.0)
                f = rho[crossed, 1] / (rho[crossed, 1] - new[crossed, 1])
                out[crossed] = rho[crossed, 3] + f * (new[crossed, 3] - rho[crossed, 3])
            rho = new
            if not np.isnan(out).any():
                return out
        raise libration.LibrationError("no crossing of the x-z plane within the prediction")

    @staticmethod
    def _hermite(times, table, t) -> np.ndarray:
        h = times[1] - times[0]
        i = min(max(int((t - times[0]) // h), 0), len(times) - 2)
        u = (t - times[i]) / h
        p0, p1, m0, m1 = table[i, :3], table[i + 1, :3], table[i, 3:] * h, table[i + 1, 3:] * h
        position = (2 * u**3 - 3 * u**2 + 1) * p0 + (u**3 - 2 * u**2 + u) * m0 + (-2 * u**3 + 3 * u**2) * p1 \
            + (u**3 - u**2) * m1
        velocity = ((6 * u**2 - 6 * u) * p0 + (3 * u**2 - 4 * u + 1) * m0 + (-6 * u**2 + 6 * u) * p1
                    + (3 * u**2 - 2 * u) * m1) / h
        return np.concatenate([position, velocity])

    def _rhs(self, times, sun, moon, t, x) -> np.ndarray:
        r = x[:, :3]
        acc = -libration.GM_EARTH * r / np.linalg.norm(r, axis=1)[:, None] ** 3
        for table, gm in ((sun, libration.GM_SUN), (moon, libration.GM_MOON)):
            body = self._hermite(times, table, t)[:3]
            d = body - r
            acc += gm * (d / np.linalg.norm(d, axis=1)[:, None] ** 3 - body / np.linalg.norm(body) ** 3)
        return np.concatenate([x[:, 3:], acc], axis=1)

    def _rotating(self, times, sun, moon, t, x) -> np.ndarray:
        larger, smaller = libration.system_primaries(self.system, self._hermite(times, sun, t),
                                                     self._hermite(times, moon, t))
        return np.array([libration.to_rotating(row[:3], row[3:], self.mu, larger, smaller) for row in x])


def plan_delta_v(predictor: EphemerisPredictor, t0: float, r_m, v_mps, t_min: float, span: float) -> np.ndarray:
    """The smallest velocity change [m/s] (EME2000) after which the first x-z plane crossing at least
    ``t_min`` [s] after ``t0`` has no x velocity in the prediction (LP-19): Newton iteration, its gradient
    by finite differences (the nominal state and three nudged ones propagate together)."""
    base = np.concatenate([np.asarray(r_m, dtype=float), np.asarray(v_mps, dtype=float)])
    dv = np.zeros(3)
    for _ in range(_NEWTON_ITERATIONS):
        trials = np.tile(base, (4, 1))
        trials[:, 3:] += dv
        trials[1:, 3:] += _GRADIENT_STEP_M_S * np.eye(3)
        vx = predictor.crossing_vx(t0, trials, t_min, span)
        gradient = (vx[1:] - vx[0]) / _GRADIENT_STEP_M_S
        norm2 = float(gradient @ gradient)
        if norm2 == 0.0 or not math.isfinite(norm2):
            raise libration.LibrationError("the crossing does not depend on the burn")
        step = -vx[0] * gradient / norm2
        dv = dv + step
        if np.linalg.norm(step) < _NEWTON_STEP_M_S:
            break
    if not np.all(np.isfinite(dv)):
        raise libration.LibrationError("the burn could not be planned")
    return dv


class LibrationStationKeepingController(sysModel.SysModel):
    """See this module's docstring. Construct via :func:`build_libration_station_keeping`."""

    def __init__(self, name: str, system: str, orbit, config: LibrationStationKeepingConfig, dry_mass_kg: float,
                 epoch_utc: str, scenario=None, g0_mps2: float = constants.STANDARD_GRAVITY_M_S2):
        super().__init__()
        self.ModelTag = name
        self.scStateInMsg = messaging.SCStatesMsgReader()
        self.extForceEffector = None
        self.scObject = None
        time_unit_s = orbit.time_unit_s()  # [s]
        period_s = float(orbit.period) * time_unit_s  # [s] (in-plane period of a Lissajous orbit)
        self.eFoldingS = time_unit_s / growth_rate(orbit)  # [s] the unstable mode grows by e in this time
        self.intervalFraction = float(rule("interval_fraction", scenario))  # [-]
        self.horizonEfolds = float(rule("horizon_efolds", scenario))  # [-]
        self.predictionSteps = int(rule("prediction_steps_per_period", scenario))  # [-]
        self.intervalFromField = config.maneuver_interval_days is not None
        self.intervalS = config.maneuver_interval_days * 86400.0 if config.maneuver_interval_days is not None \
            else min(self.intervalFraction * self.eFoldingS, 0.25 * period_s)  # [s]
        # [s] the targeted crossing comes after this
        self.horizonS = min(self.horizonEfolds * self.eFoldingS, 0.5 * period_s)
        self.spanS = self.horizonS + 0.75 * period_s  # [s] the prediction's length: a crossing comes in it
        self.predictor = EphemerisPredictor(system, orbit.mu, epoch_utc, period_s / self.predictionSteps)
        self.thrustN = config.thrust_n  # [N]
        self.ispS = config.isp_s  # [s]
        self.minDeltaV = config.min_delta_v_m_s  # [m/s]
        self.g0 = g0_mps2  # [m/s^2]
        self.dryMass = dry_mass_kg  # [kg]
        self.propellant = config.propellant_kg  # [kg]
        self.depletedAtS: float | None = None  # [s] first burn wanted with the tank empty
        self.planningFailures: list = []  # (t [s], reason) of planned times with no burn
        self.maneuvers: list = []  # (t [s], planned delta-V [m/s])
        self.skipped = 0  # planned burns below min_delta_v_m_s
        self._lastT: float | None = None  # [s]
        self._nextPlanT = 0.0  # [s]
        self._remaining = 0.0  # [m/s] still to deliver
        self._direction = np.zeros(3)  # [-] inertial unit vector of the burn
        self._cumulativeDv = 0.0  # [m/s]
        self._burnSinceLog = False
        self.logThinner = LogThinner()
        self.tLog: list = []
        self.burnLog: list = []
        self.propellantLog: list = []
        self.deltaVLog: list = []

    def Reset(self, CurrentSimNanos):
        self._lastT = CurrentSimNanos * macros.NANO2SEC
        self._nextPlanT = self._lastT + self.intervalS  # the start is on the orbit
        self._remaining = 0.0
        if self.extForceEffector is not None:
            self.extForceEffector.extForce_N = [0.0, 0.0, 0.0]

    def UpdateState(self, CurrentSimNanos):
        t = CurrentSimNanos * macros.NANO2SEC  # [s]
        dt = t - self._lastT if self._lastT is not None else 0.0  # [s]
        self._lastT = t
        state = self.scStateInMsg()
        r_n, v_n = np.array(state.r_BN_N), np.array(state.v_BN_N)  # [m], [m/s] Earth-centred
        force = np.zeros(3)  # [N]
        thrust = 0.0  # [N]
        if t >= self._nextPlanT - 1e-6 and self._remaining == 0.0 \
                and np.all(np.isfinite(r_n)) and np.all(np.isfinite(v_n)):
            self._nextPlanT += self.intervalS
            self._plan(t, r_n, v_n)
        if self._remaining > 0.0:
            if self.propellant <= 1e-9:
                if self.depletedAtS is None:
                    self.depletedAtS = t
                    self.bskLogger.warning(f"{self.ModelTag}: propellant depleted, station keeping inhibited "
                                           "from now on")
                self._remaining = 0.0
            elif dt > 0.0:
                mass = self.scObject.scMassOutMsg.read().massSC if self.scObject is not None \
                    else self.dryMass + self.propellant  # [kg]
                thrust = min(self.thrustN, self._remaining * mass / dt)
                force = thrust * self._direction
                step_dv = thrust / mass * dt  # [m/s]
                self._cumulativeDv += step_dv
                self._remaining = 0.0 if step_dv >= self._remaining - 1e-12 else self._remaining - step_dv
        hub_mass = self.scObject.hub.mHub if self.scObject is not None else self.dryMass + self.propellant
        new_mass, self.propellant, _burned, _m_dot = apply_propellant_burn(hub_mass, self.propellant, thrust,
                                                                           self.ispS, dt, self.g0)
        if self.scObject is not None:
            self.scObject.hub.mHub = new_mass
        if self.extForceEffector is not None:
            self.extForceEffector.extForce_N = force.tolist()
        self._log(t, thrust)

    def _plan(self, t, r_n, v_n) -> None:
        """One burn (LP-19), in EME2000."""
        try:
            dv = plan_delta_v(self.predictor, t, r_n, v_n, self.horizonS, self.spanS)
        except (libration.LibrationError, np.linalg.LinAlgError) as exc:
            self.planningFailures.append((t, str(exc)))
            return
        size = float(np.linalg.norm(dv))  # [m/s]
        if size < self.minDeltaV or size == 0.0:
            self.skipped += 1
            return
        self.maneuvers.append((t, size))
        self._remaining = size
        self._direction = dv / size

    def _log(self, t, thrust) -> None:
        self._burnSinceLog = self._burnSinceLog or thrust > 0.0
        if not self.logThinner.due(t):
            return
        self.tLog.append(t)
        self.burnLog.append(1.0 if self._burnSinceLog else 0.0)
        self._burnSinceLog = False
        self.propellantLog.append(self.propellant)
        self.deltaVLog.append(self._cumulativeDv)


def build_libration_station_keeping(scSim, task_name: str, tag: str, sc_object, orbit_ic, dry_mass_kg: float,
                                    config: LibrationStationKeepingConfig, epoch_utc: str, scenario=None,
                                    sc_index: int = 0) -> LibrationStationKeepingController:
    """One spacecraft's controller, its own ``extForceTorque`` effector, and their wiring. ``orbit_ic`` is the
    libration-point orbit to hold; ``epoch_utc`` the run's (or segment's) start, for the ephemeris. The caller
    has already added ``config.propellant_kg`` to the hub mass. ``sc_index`` is for the build journal only."""
    controller = native_orbit_control.orbit_controller(LibrationStationKeepingController)(
        f"{tag}LibrationStationKeeping", str(orbit_ic.libration_system), libration.orbit_of(orbit_ic), config,
        dry_mass_kg, epoch_utc, scenario)
    effector = extForceTorque.ExtForceTorque()
    effector.ModelTag = f"{tag}LibrationStationKeepingThrust"
    sc_object.addDynamicEffector(effector)
    controller.scStateInMsg.subscribeTo(sc_object.scStateOutMsg)
    controller.extForceEffector = effector
    controller.scObject = sc_object
    if build_journal.enabled():
        _journal(controller, sc_object, sc_index)
    scSim.AddModelToTask(task_name, effector, native_orbit_control.ORBIT_FORCE_PRIORITY)
    scSim.AddModelToTask(task_name, controller)
    return controller


def _journal(controller, sc_object, sc_index: int) -> None:
    """Record what :func:`build_libration_station_keeping` set on ``controller`` (build journal)."""
    record, field_kind = build_journal.record, build_journal.FIELD
    at = f"spacecraft[{sc_index}]"
    block = f"{at}.libration_station_keeping"
    record(controller, "eFoldingS", controller.eFoldingS, build_journal.ENGINE_DEFAULT,
           f"{at}.orbit (engine.libration_station_keeping: the unstable mode's e-folding time)", "s")
    record(controller, "intervalS", controller.intervalS, field_kind if controller.intervalFromField
           else build_journal.ENGINE_DEFAULT, f"{block}.maneuver_interval_days" if controller.intervalFromField
           else "engine.libration_station_keeping: intervalFraction x eFoldingS, at most a quarter period", "s")
    for attribute, name in (("intervalFraction", "interval_fraction"), ("horizonEfolds", "horizon_efolds"),
                            ("predictionSteps", "prediction_steps_per_period")):
        record(controller, attribute, getattr(controller, attribute), build_journal.PARAMETER,
               f"libration_station_keeping.{name}", "")
    record(controller, "horizonS", controller.horizonS, build_journal.ENGINE_DEFAULT,
           "engine.libration_station_keeping: horizonEfolds x eFoldingS, at most half a period (the targeted "
           "crossing comes after it)", "s")
    record(controller, "predictor", f"step {controller.predictor.step_s:g} s, epoch {controller.predictor.epoch_utc}",
           build_journal.ENGINE_DEFAULT, "engine.libration_station_keeping.EphemerisPredictor: point masses of the "
           "Earth, Moon and Sun from the ephemeris, RK4 at half the step (period / predictionSteps)")
    record(controller, "thrustN", controller.thrustN, field_kind, f"{block}.thrust_n", "N")
    record(controller, "ispS", controller.ispS, field_kind, f"{block}.isp_s", "s")
    record(controller, "minDeltaV", controller.minDeltaV, field_kind, f"{block}.min_delta_v_m_s", "m/s")
    record(controller, "g0", controller.g0, build_journal.ENGINE_DEFAULT, G0_NOTE, "m/s^2")
    record(controller, "dryMass", controller.dryMass, field_kind, f"{at}.dry_mass_kg", "kg")
    record(controller, "propellant", controller.propellant, field_kind, f"{block}.propellant_kg", "kg")
    record(controller, "extForceEffector", controller.extForceEffector.ModelTag, build_journal.ENGINE_DEFAULT,
           "engine.libration_station_keeping: its own extForceTorque, an inertial force")
    record(controller, "scStateInMsg", f"{sc_object.ModelTag}.scStateOutMsg", build_journal.ENGINE_DEFAULT,
           "engine.libration_station_keeping: the spacecraft's true state")
