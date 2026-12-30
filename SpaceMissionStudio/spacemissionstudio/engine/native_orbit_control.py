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

"""The orbit controllers in C++ (``cpp/step_modules``, decision STEP-8).

Each class here is the C++ module under the names of the Python controller of
the same name (``engine.orbit_maintenance``, ``engine.formation_control``,
``engine.roe_formation``, ``engine.geo_station_keeping``,
``engine.libration_station_keeping``, ``engine.finite_burn_controller``). The
Python one says how the controller works and why, and runs where an
installation has no extension: :func:`orbit_controller` gives the one to build.

Python runs at rare events only: a burn to plan, a target to change, the way
into and out of a shadow, propellant that is used up, and the decisions of a
debug run. During a finite burn it also has the spacecraft take its new mass
over in each step, which no module in C++ can do.
"""

from __future__ import annotations

import logging
import math
import operator
from typing import Any

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import bskLogging
from Basilisk.utilities import macros

from .. import constants
from . import decision_log, finite_burn, roe, step_modules

_LOGGER = logging.getLogger("spacemissionstudio.engine.orbit_maintenance")

#: The effectors of the orbit controllers' forces come after every controller:
#: the C++ controllers give the force in a message, which the effector reads.
ORBIT_FORCE_PRIORITY = -10


def _module(name: str) -> Any:
    return step_modules.base(name, object)


def _log(name: str) -> property:
    return property(lambda self: self.log(name), doc=f"The log ``{name}`` of the Python controller.")


def _of_the_twin(cls: type, *names: str) -> None:
    """Values that only the Python controller has, for the build journal and the results."""
    for name in names:
        setattr(cls, name, property(operator.attrgetter(f"_python.{name}")))


class _Controller:
    """What every controller here has: its settings from a Python controller
    made with the same arguments, its thruster, its spacecraft and its logs."""

    # Of the C++ module.
    log: Any
    cumulativeDeltaV: Any
    logInterval: Any
    debugRun: Any
    forceOutMsg: Any
    massInMsg: Any
    setHub: Any

    _PYTHON: Any = None  # the Python controller's class, from orbit_controller
    _SETTINGS: tuple[str, ...] = ()  # the attributes that both have
    _python: Any = None  # the one made with the same arguments
    _effector: Any = None
    _spacecraft: Any = None
    _decisions: Any = None
    depletedAtS: float | None = None  # [s] when a burn first found no propellant

    def __init__(self, *args, **kwargs):
        super().__init__()
        self._python = self._PYTHON(*args, **kwargs)
        self.ModelTag = self._python.ModelTag
        for name in self._SETTINGS:
            setattr(self, name, getattr(self._python, name))

    @property
    def extForceEffector(self) -> Any:  # noqa: N802
        return self._effector

    @extForceEffector.setter
    def extForceEffector(self, effector) -> None:  # noqa: N802
        self._effector = effector
        effector.cmdForceInertialInMsg.subscribeTo(self.forceOutMsg)

    @property
    def scObject(self) -> Any:  # noqa: N802
        return self._spacecraft

    @scObject.setter
    def scObject(self, spacecraft) -> None:  # noqa: N802
        self._spacecraft = spacecraft
        self.setHub(spacecraft.hub)
        self.massInMsg.subscribeTo(spacecraft.scMassOutMsg)

    @property
    def decisionLog(self) -> Any:  # noqa: N802
        """A debug run's ``engine.decision_log.DecisionLog`` (TR-R5-17)."""
        return self._decisions

    @decisionLog.setter
    def decisionLog(self, log) -> None:  # noqa: N802
        self._decisions, self.debugRun = log, log is not None

    @property
    def logThinner(self) -> step_modules.LogInterval:  # noqa: N802
        """See sim_settings.record_interval_s."""
        return step_modules.LogInterval(self)

    def _warn(self, text: str) -> None:
        """A warning in Basilisk's log; an extension's module has no ``bskLogger``."""
        bskLogging.BSKLogger().warning(text)

    def lightChanged(self, t, illumination, in_sun) -> None:  # noqa: N802
        _LOGGER.debug("%s: t=%.3f s now %s (eclipse illumination %r)", self.ModelTag, t,
                      "sunlit" if in_sun else "eclipsed", illumination)

    _cumulativeDv = property(lambda self: self.cumulativeDeltaV)  # [m/s]
    tLog = _log("tLog")
    propellantLog = _log("propellantLog")
    deltaVLog = _log("deltaVLog")


_BURNING = ("thrustN", "ispS", "g0", "dryMass")


class StationKeepingController(_Controller, _module("StationKeeping")):  # type: ignore[misc]
    _SETTINGS = (*_BURNING, "propellant", "sunlitThreshold", "mu", "nominalAlt", "deadband", "rPlanet",
                 "smoothingWindowS")
    _reference: Any = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("minOnTimeS", "eccentricityNeutral", "gateFactor", "skipFraction"):
            setattr(self.thruster, name, getattr(self._python.thruster, name))

    @property
    def formationReference(self) -> Any:  # noqa: N802
        return self._reference

    @formationReference.setter
    def formationReference(self, reference) -> None:  # noqa: N802
        self._reference = reference
        self.setReference(reference)

    def decided(self, t, altitude) -> None:
        self._python.decisionLog, self._python.burnOn = self._decisions, self.burnOn
        self._python.formationFollower = self.formationFollower
        self._python._log_reboost(t, not self.burnOn, altitude)

    def held(self, t, illumination, in_sun) -> None:
        self._python.decisionLog, self._python.burnOn, self._python._lastInSun = self._decisions, True, not in_sun
        self._python._log_sunlight(t, illumination, in_sun)

    def depleted(self, t) -> None:
        self.depletedAtS = t
        self._warn(f"{self.ModelTag}: propellant depleted, reboosts inhibited from now on")
        decision_log.note(self._decisions, t, "the propellant is used up",
                                            "reboosts inhibited from now on", ("propellant", self.propellant, "kg"))

    altLog = _log("altLog")
    smoothAltLog = _log("smoothAltLog")
    burnLog = _log("burnLog")


class _Follower(_Controller):
    """A controller that uses the thruster and the propellant of its
    spacecraft's own station keeping."""

    eclipseInMsg: Any
    setStation: Any
    _station: Any = None
    _shared: Any = None

    @property
    def altitudeControllerB(self) -> Any:  # noqa: N802
        return self._station

    @altitudeControllerB.setter
    def altitudeControllerB(self, station) -> None:  # noqa: N802
        self._station = station
        self.setStation(station)

    @property
    def extForceEffectorB(self) -> Any:  # noqa: N802
        """The station keeping's: the force goes through its message."""
        return self._shared

    @extForceEffectorB.setter
    def extForceEffectorB(self, effector) -> None:  # noqa: N802
        self._shared = effector

    @property
    def scObjectB(self) -> Any:  # noqa: N802
        return self.scObject

    @scObjectB.setter
    def scObjectB(self, spacecraft) -> None:  # noqa: N802
        self.scObject = spacecraft

    @property
    def thruster(self) -> Any:
        """The station keeping's: a spacecraft has one."""
        return self._station.thruster

    @thruster.setter
    def thruster(self, thruster) -> None:
        pass

    @property
    def eclipseInMsgB(self) -> Any:  # noqa: N802
        return self.eclipseInMsg

    stateLog = _log("stateLog")


class PhasingKeepingController(_Follower, _module("PhasingKeeping")):  # type: ignore[misc]
    _SETTINGS = (*_BURNING, "sunlitThreshold", "mu", "aNom", "toleranceFraction", "restoreToleranceFraction",
                 "correctionWindowS", "maxDriftS", "maxDeltaA", "relativeSmaTrimM", "smoothingWindowS",
                 "maxNonConvergentCycles")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setSchedule(self.separationSchedule.targetsRad, self.separationSchedule.intervalS)

    @property
    def separationSchedule(self) -> Any:  # noqa: N802
        return self._python.separationSchedule

    def decided(self, t, before, suspended_before, error, relative, settled) -> None:
        twin = self._python
        twin.decisionLog, twin.state = self._decisions, self.state
        twin.suspendedDueToNonConvergence = self.suspendedDueToNonConvergence
        twin._activeTargetRad, twin._plannedDeltaA = self.activeTarget, self.plannedDeltaA
        twin._record_decision(t, before, suspended_before, error, relative, settled)

    def suspended(self, cycles, first, last) -> None:
        self._python._consecutiveNonConvergentCycles = cycles
        self._python._warn_of_suspension(cycles, first, last)

    _plannedDeltaA = property(lambda self: self.plannedDeltaA)  # [m]
    errorDegLog = _log("errorDegLog")
    relativeSmaLog = _log("relativeSmaLog")


class FormationControlBridge(_Follower, _module("FormationBridge")):  # type: ignore[misc]
    _SETTINGS = (*_BURNING, "sunlitThreshold", "mu", "aNom", "smoothingWindowS")
    lawModule: Any = None
    _navs: Any = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setSchedule(self.separationSchedule.targetsRad, self.separationSchedule.intervalS)

    @property
    def controlLaw(self) -> str:  # noqa: N802
        return self._python.controlLaw

    @property
    def separationSchedule(self) -> Any:  # noqa: N802
        return self._python.separationSchedule

    @property
    def vehicleConfigMsg(self) -> Any:  # noqa: N802
        """The follower's mass for the law, written in each step."""
        return self.vehicleOutMsg

    @vehicleConfigMsg.setter
    def vehicleConfigMsg(self, message) -> None:  # noqa: N802
        self.vehicleOutMsg.write(message.read())

    def retarget(self, angle) -> None:
        self._python.lawModule, self._python._targetRad = self.lawModule, None
        self._python._apply_target(angle)

    _apply_target = retarget  # of the builder

    errorDegLog = _log("errorDegLog")
    relativeSmaLog = _log("relativeSmaLog")
    commandedForceLog = _log("commandedForceLog")
    appliedForceLog = _log("appliedForceLog")


class RoeFormationController(_Follower, _module("RoeFormation")):  # type: ignore[misc]
    drifting: Any  # of the C++ module
    _SETTINGS = (*_BURNING, "sunlitThreshold", "mu", "req", "j2", "estimateDrag", "dragJumpM",
                 "holdingCheckFraction", "eclipseRetries")
    lawModule: Any = None
    _navs: Any = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        config, schedule = self._python.config, self._python.schedule
        self.impulsive = self.controlLaw == "impulsive"
        self.dragWindowS = config.drag_estimate_window_days * 86400.0  # [s]
        self.targetRefreshS = config.target_refresh_s
        self.setTargets(schedule.starts_s, np.concatenate(schedule.targets_m).tolist())

    config = property(lambda self: self._python.config)
    schedule = property(lambda self: self._python.schedule)
    controlLaw = property(lambda self: self._python.controlLaw)

    def plan(self, t, latitude, mean_motion, whole) -> None:
        """The next burns, by the Python controller's guidance."""
        twin = self._python
        twin._sunlit = np.asarray(self.sunlit(), dtype=bool)
        if not self.drifting:
            twin._driftDa = None
        if self.estimateDrag:
            twin.dragEstimator = twin.new_drag_estimator(self.firstSemiMajorAxis, self.firstMeanMotion)
            twin.dragEstimator._t, twin.dragEstimator._da = list(self.dragTimes()), list(self.dragValues())
            twin.dragEstimator._segment = list(self.dragSegments())
        twin._decide(t, np.asarray(self.relativeElements()), np.asarray(self.target()),
                     roe.MeanElements(*self.chiefElements()), latitude, mean_motion, whole)
        self.drifting = twin._driftDa is not None
        self.dragEstimate = math.nan if twin._dragEstimate is None else twin._dragEstimate
        self.dragRate = 0.0 if twin._dragRate is None else twin._dragRate
        self.nextDecisionS = twin._nextDecisionT
        burns = twin._pending
        self.setBurns([burn.centerS for burn in burns], [float(x) for burn in burns for x in burn.burn.dv_rtn],
                      [int(burn.burn.kind == "in-plane") for burn in burns])

    def retarget(self) -> None:
        self._python.lawModule = self.lawModule
        self._python._refresh_target(roe.MeanElements(*self.chiefElements()), np.asarray(self.target()))

    roeLog = _log("roeLog")
    errorLog = _log("errorLog")
    minSeparationLog = _log("minSeparationLog")
    targetIndexLog = _log("targetIndexLog")
    commandedForceLog = _log("commandedForceLog")
    appliedForceLog = _log("appliedForceLog")
    dragRateLog = _log("dragRateLog")


_of_the_twin(RoeFormationController, "glideOrbits", "directDlFactor", "dragMinOrbits", "dragHoldFraction",
             "dragLookaheadOrbits", "dragTriggerFraction", "dragSignificanceFraction", "slowDriftFraction",
             "stopBandFactor", "cutbackBandFactor", "stopReachedFraction", "minCheckS", "replanShiftFraction")


class ConstantFrameThrustController(_Controller, _module("ConstantThrust")):  # type: ignore[misc]
    _SETTINGS = (*_BURNING, "propellant")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.alongVelocity = self.frame == "VNB"
        self.setDirection([float(x) for x in self.direction])

    frame = property(lambda self: self._python.frame)
    direction = property(lambda self: self._python.direction)


class GeoStationKeepingController(_Controller, _module("GeoStationKeeping")):  # type: ignore[misc]
    _SETTINGS = (*_BURNING, "propellant", "mu", "rEquator", "targetLon", "deadband", "inclinationMax", "maxHalfArc",
                 "inclinationResetFraction", "fitIntervalS", "driftStopFraction", "nsCompletionFraction")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setEarth(constants.EARTH_ROTATION_RAD_S, constants.EARTH_J22, math.radians(constants.EARTH_LAMBDA22_DEG))

    def eastWestPlanned(self, t, error, rate, delta_v) -> None:  # noqa: N802
        twin = self._python
        twin.decisionLog, twin._ewRemainingDv, twin._ewHeldLogged = self._decisions, delta_v, False
        twin._log_east_west(t, error, rate)

    def eastWestEnded(self, t, delta_v) -> None:  # noqa: N802
        decision_log.note(
            self._decisions, t, "the east-west burn delivered its planned delta-V", "east-west burn ends",
            ("delta-V of this step", delta_v, "m/s"))

    def northSouth(self, t, starts, inclination) -> None:  # noqa: N802
        self._python.decisionLog, self._python._nsActive = self._decisions, starts
        self._python._log_north_south(t, not starts, inclination)

    def depleted(self, t) -> None:
        self.depletedAtS = t
        decision_log.note(self._decisions, t, "the propellant is used up",
                                              "station keeping inhibited from now on",
                                              ("propellant", self.propellant, "kg"))
        self._warn(f"{self.ModelTag}: propellant depleted, station keeping inhibited from now on")

    lonLog = _log("lonLog")
    smoothLonLog = _log("smoothLonLog")
    inclinationLog = _log("inclinationLog")
    ewBurnLog = _log("ewBurnLog")
    nsBurnLog = _log("nsBurnLog")
    ewDeltaVLog = _log("ewDeltaVLog")
    nsDeltaVLog = _log("nsDeltaVLog")


class LibrationStationKeepingController(_Controller, _module("LibrationStationKeeping")):  # type: ignore[misc]
    _SETTINGS = (*_BURNING, "propellant", "intervalS")

    def plan(self, t, position, velocity) -> None:
        """One burn, by the Python controller's prediction."""
        twin = self._python
        twin._remaining = 0.0
        twin._plan(t, np.array(position), np.array(velocity))
        if twin._remaining > 0.0:
            self.startBurn(twin._remaining, [float(x) for x in twin._direction])

    def depleted(self, t) -> None:
        self.depletedAtS = t
        self._warn(f"{self.ModelTag}: propellant depleted, station keeping inhibited from now on")

    burnLog = _log("burnLog")


_of_the_twin(LibrationStationKeepingController, "eFoldingS", "intervalFraction", "horizonEfolds", "predictionSteps",
             "intervalFromField", "horizonS", "spanS", "predictor", "minDeltaV", "planningFailures", "maneuvers",
             "skipped")


class FiniteBurnController(_Controller, _module("FiniteBurn")):  # type: ignore[misc]
    _SETTINGS = ("mu",)
    _FRAMES = {"inertial": 0, "vnb": 1, "rtn": 2}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.g0 = finite_burn.G0_M_S2

    @property
    def scObject(self) -> Any:  # noqa: N802
        return self._spacecraft

    @scObject.setter
    def scObject(self, spacecraft) -> None:  # noqa: N802
        self._spacecraft = spacecraft
        self.setSpacecraft(spacecraft, spacecraft.hub)
        self.massInMsg.subscribeTo(spacecraft.scMassOutMsg)

    def state(self) -> tuple[np.ndarray, np.ndarray]:
        """Position [m] and velocity [m/s] from the integrator, inertial."""
        return np.array(self.position()), np.array(self.velocity())

    def mass_kg(self) -> float:
        """The whole spacecraft's mass [kg], now."""
        return self.massNow()

    def start(self, t_s: float, delta_v: float, frame: str, direction, thrust_n: float, isp_s: float, step_s: float,
              loss_m_s: float | None) -> None:
        """Ignition at ``t_s`` [s], now: see the Python controller."""
        self.thrustN, self.ispS = float(thrust_n), float(isp_s)
        self.ignite(t_s, float(delta_v), self._FRAMES[frame], [float(x) for x in direction], step_s, loss_m_s or 0.0)
        self._effector.UpdateState(macros.sec2nano(t_s))  # between two steps: the next one flies this force already

    def lighter(self, t) -> None:
        self._spacecraft.updateSCMassProps(t)

    burnOnLog = _log("burnOnLog")
    thrustLog = _log("thrustLog")
    propellantUsedLog = _log("propellantUsedLog")
    gravityLossLog = _log("gravityLossLog")


def orbit_controller(python_class: type) -> Any:
    """The class to build for the Python controller ``python_class``: the one
    of the same name here, or ``python_class`` itself where there is no
    extension. It is an argument because the modules of the Python
    controllers import this one."""
    if step_modules.extension() is None:
        return python_class
    name = python_class.__name__
    return type(name, (globals()[name],), {"_PYTHON": python_class, "__doc__": python_class.__doc__})
