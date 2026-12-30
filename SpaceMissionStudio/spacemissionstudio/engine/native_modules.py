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

"""The modules of a run in C++ that stand for a Python module of the same name
(``cpp/step_modules``, decision STEP-11).

:func:`of` gives the class to build for a Python module's class: the C++
module under the names of the Python one, or the Python one itself where an
installation has no extension. The Python class says how the module works. A
C++ module takes its settings from a Python one made with the same arguments,
which then does nothing more in the run.
"""

from __future__ import annotations

import operator
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)

from . import step_modules
from ..cfs import mode_switch


def _module(name: str) -> Any:
    return step_modules.base(name, object)


def _numbers(values) -> list[float]:
    """An array as SWIG takes it: its numbers, row by row."""
    return np.asarray(values, dtype=float).reshape(-1).tolist()


def _log(name: str, columns: int = 1) -> property:
    """The log ``name`` of the Python module; one with ``columns`` numbers in each record as an array of rows."""
    if columns == 1:
        return property(lambda self: self.log(name))
    return property(lambda self: np.asarray(self.log(name)).reshape(-1, columns))


def _of_the_twin(cls: type, *names: str) -> None:
    """Values that only the Python module has, for the build journal, the results and the script export."""
    for name in names:
        setattr(cls, name, property(operator.attrgetter(f"_python.{name}")))


class _Twin(step_modules.Twin):
    """What every class here has: a Python module made with the same
    arguments, its settings and its logs."""

    log: Any  # of the C++ module
    logInterval: Any

    _PYTHON: Any = None  # the Python module's class, from of()

    def __init__(self, *args, **kwargs):
        super().__init__()
        self._python = self._PYTHON(*args, **kwargs)
        self.ModelTag = self._python.ModelTag
        if hasattr(self._python, "logThinner"):
            self.logInterval = float(self._python.logThinner.intervalS or 0.0)
        self._set_up(self._python)
        self._set_numbers(self._python)

    def _set_up(self, python) -> None:
        """What only the start of the C++ module needs."""

    tLog = _log("tLog")


def _set_rods(rods, axes, largest) -> None:
    """The torque rods with their least-squares split, as ``numpy.linalg.lstsq`` makes it."""
    matrix = np.asarray(axes, dtype=float).reshape(-1, 3).T
    split = np.linalg.pinv(matrix, rcond=np.finfo(float).eps * max(matrix.shape)) if len(largest) else matrix
    rods.set(_numbers(matrix.T), _numbers(split), _numbers(largest))


class SpinController(_Twin, _module("SpinStabilised")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        self.setBody(_numbers(python.inertia), _numbers(python.axis), _numbers(python.targetN))
        self.spinRateRadS, self.useSun = python.spinRateRadS, python.useSun
        settings = python.settings
        self.spinTimeS = settings["spin_rate_time_constant_s"]
        self.nutationTimeS = settings["nutation_time_constant_s"]
        self.precessionTimeS = settings["precession_time_constant_s"]
        self.maxTorque = float(settings.get("max_torque_nm") or 0.0)

    rateLog = _log("rateLog")  # [rad/s]
    axisErrorLog = _log("axisErrorLog")  # [rad]
    nutationLog = _log("nutationLog")  # [rad]


_of_the_twin(SpinController, "axis", "inertia", "settings", "targetN")


class MomentumBiasController(_Twin, _module("MomentumBias")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        self.setBody(_numbers(python.inertia), _numbers(python.wheelAxis), _numbers(python.pitchAxis),
                     _numbers(python.nadirAxis))
        self.wheelInertia, self.biasSpeed, self.damping = python.wheelInertia, python.biasSpeed, python.damping
        self.wheelSign = python.wheelSign
        settings = python.settings
        self.pitchTimeS = settings["pitch_time_constant_s"]
        self.rollYawTimeS = settings["roll_yaw_time_constant_s"]
        self.nutationTimeS = settings["nutation_time_constant_s"]
        self.wheelTimeS = settings["wheel_speed_time_constant_s"]
        _set_rods(self.rods, python.rodAxes, python.maxDipoles)

    pitchLog = _log("pitchLog")  # [rad]
    rollYawLog = _log("rollYawLog")  # [rad]


_of_the_twin(MomentumBiasController, "inertia", "maxDipoles", "nadirAxis", "pitchAxis", "rodAxes", "settings",
             "wheelAxis")


class DetumbleController(_Twin, _module("DetumbleLaw")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        self.gain, self.untilRate, self.holdS = python.state.gain, python.state.untilRate, python.state.holdS
        _set_rods(self.rods, python.rodAxes, python.maxDipoles)

    @property
    def state(self) -> SimpleNamespace:
        """The detumble now, as ``detumble.Detumble``."""
        return SimpleNamespace(gain=self.gain, untilRate=self.untilRate, holdS=self.holdS, active=self.active,
                               endedAt=None if self.active else self.endedAt)

    activeLog = _log("activeLog")
    rateLog = _log("rateLog")  # [rad/s]
    dipoleLog = _log("dipoleLog")  # [A*m^2]


_of_the_twin(DetumbleController, "maxDipoles", "rodAxes")


class _ByName(dict):
    """The readers of ``AttitudeTimelineReference`` by a name; the C++ module has them in a vector, in the order of
    ``names``."""

    def __init__(self, links, names):
        super().__init__()
        self._links, self._names = links, names

    def __setitem__(self, name, reader):
        super().__setitem__(name, reader)
        self._links[self._names.index(name)] = reader


class _Stations(dict):
    """The positions of the stations that are targets."""

    def __init__(self, module, names):
        super().__init__()
        self._module, self._names = module, names

    def __setitem__(self, name, position):
        super().__setitem__(name, position)
        self._module.setStation(self._names.index(name), _numbers(position))


class AttitudeTimelineReference(_Twin, _module("AttitudeTimeline")):  # type: ignore[misc]
    bodyInMsgs: Any = None
    spacecraftInMsgs: Any = None
    accessInMsgs: Any = None
    stations: Any = None

    def _set_up(self, python) -> None:
        targets, passes = python.named(), python.passes()
        self.setInputs(len(targets["body"]), len(targets["spacecraft"]), len(targets["ground_station"]), len(passes))
        self.bodyInMsgs = _ByName(self.bodyLinks, targets["body"])
        self.spacecraftInMsgs = _ByName(self.spacecraftLinks, targets["spacecraft"])
        self.accessInMsgs = _ByName(self.accessLinks, passes)
        self.stations = _Stations(self, targets["ground_station"])

    def _set_numbers(self, python) -> None:
        targets, passes = python.named(), python.passes()
        self.mu = python.mu
        self.rateStep, self.parallelLimit, self.eclipseBelow = python.limits
        self.clearEntries()
        for entry in python.entries:
            of_a_pass = entry.start in ("pass_start", "pass_end")
            self.addEntry(entry.start, float(entry.time_s or 0.0) if entry.start == "time" else 0.0,
                          passes.index(entry.ground_station) if of_a_pass else 0, _numbers(entry.primary_axis_b),
                          _numbers(entry.secondary_axis_b))
            for target in (entry.primary_target, entry.secondary_target):
                self.addTarget(target.kind, targets[target.kind].index(target.name) if target.kind in targets else 0,
                               _numbers(target.vector_n if target.kind == "inertial" else [0.0, 0.0, 0.0]))

    entryLog = _log("entryLog")
    primaryErrorDegLog = _log("primaryErrorDegLog")
    secondaryErrorDegLog = _log("secondaryErrorDegLog")
    degenerateLog = _log("degenerateLog")


_of_the_twin(AttitudeTimelineReference, "entries")


class _BodyForce(_Twin):
    """A force that a module gives to Basilisk's ``ExtForceTorque`` in messages."""

    addFacet: Any  # of the C++ module
    clearFacets: Any
    setTable: Any
    forceOutMsg: Any
    torqueOutMsg: Any
    _effector: Any = None

    def _set_facets(self, facets, table) -> None:
        self.clearFacets()
        for k, area in enumerate(facets.areas):
            self.addFacet(float(area), _numbers(facets.normals[k]), _numbers(facets.locations[k]),
                          [float(facets.drag[k]), float(facets.specular[k]), float(facets.diffuse[k])])
        if table is not None:
            self.setTable(_numbers(table.directions), _numbers(table.lit), self._python.nearest)

    @property
    def effector(self) -> Any:
        return self._effector

    @effector.setter
    def effector(self, effector) -> None:
        self._effector = effector
        effector.cmdForceBodyInMsg.subscribeTo(self.forceOutMsg)
        effector.cmdTorqueInMsg.subscribeTo(self.torqueOutMsg)

    forceExternal_B = property(lambda self: list(self.force()))  # [N]
    torqueExternalPntB_B = property(lambda self: list(self.torque()))  # [N*m] about point B


_of_the_twin(_BodyForce, "facets", "table")


class ShadowedFacetForce(_BodyForce, _module("ShadowedFacets")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        self.solar = python.kind == "srp"
        self.solarFlux, self.speedOfLight, self.astronomicalUnit = python.sunlight
        self._set_facets(python.facets, python.table)

    shadedLog = _log("shadedLog")


_of_the_twin(ShadowedFacetForce, "kind")


class EarthRadiationForce(_BodyForce, _module("EarthRadiationPush")):  # type: ignore[misc]
    srpEffector: Any = None  # as of the Python module

    def _set_numbers(self, python) -> None:
        self.speedOfLight, self.radiusM, self.shading = python.lightSpeed, python.radiusM, python.table is not None
        if python.facets is not None:
            self._set_facets(python.facets, python.table)

    def starting(self) -> None:
        if self.srpEffector is not None:
            self.area = float(self.srpEffector.area)
            self.coefficientReflection = float(self.srpEffector.coefficientReflection)

    fluxLog = _log("fluxLog", 2)  # [W/m^2] (albedo, infrared)
    forceLog = _log("forceLog", 3)  # [N]


class JacchiaRobertsAtmosphere(_Twin, _module("JacchiaRoberts")):  # type: ignore[misc]
    def _set_up(self, python) -> None:
        self.planetRadius, self.gravity = python.planetRadius, python.gravity
        self.setStart((python.start_utc - datetime.min) // timedelta(microseconds=1))
        for day, (ap, f107, mean) in python.weather.days.items():
            self.addDay(day.toordinal() - 1, list(ap), f107, mean)

    def addSpacecraftToModel(self, state_msg) -> None:  # noqa: N802 -- Basilisk's name
        self.addSpacecraft()
        self.scStateInMsgs[len(self.scStateInMsgs) - 1].subscribeTo(state_msg)


_of_the_twin(JacchiaRobertsAtmosphere, "start_utc", "weather")


class DensityScale(_Twin, _module("DensityFactor")):  # type: ignore[misc]
    def add(self, atmo_out_msg) -> Any:
        """As ``density_scale.DensityScale.add``."""
        self.addSpacecraft()
        last = len(self.atmoInMsgs) - 1
        self.atmoInMsgs[last].subscribeTo(atmo_out_msg)
        return self.atmoOutMsgs[last]


class LoopMargin(_Twin, _module("LoopStage")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        python.Reset(0)  # it refuses a gain or a delay that is none
        self.gain, self.delay_steps = python.gain, python.delay_steps

    time_s = _log("time_s")  # [s]
    error_rad = _log("error_rad")  # [rad]


class WheelTorqueBias(_Twin, _module("WheelBiases")):  # type: ignore[misc]
    def _set_up(self, python) -> None:
        self.wheels.resize(len(python.wheels))

    def python_settings(self) -> Any:
        python = super().python_settings()
        for theirs, ours in zip(python.wheels, self.wheels):
            theirs.torque = ours.torque
        return python

    def _set_numbers(self, python) -> None:
        for number, theirs in enumerate(python.wheels):
            self.wheels[number].torque = theirs.torque


class CombinedEclipse(_Twin, _module("EclipseProduct")):  # type: ignore[misc]
    def add(self, eclipse_out_msg) -> None:
        """As ``shadows.CombinedEclipse``'s."""
        self.eclipseInMsgs.resize(len(self.eclipseInMsgs) + 1)
        self.eclipseInMsgs[len(self.eclipseInMsgs) - 1].subscribeTo(eclipse_out_msg)


class ModeManager(mode_switch.Switch, _module("ModeSwitch")):  # type: ignore[misc]
    pass


class SloshLogger(_Twin, _module("StateRecorder")):  # type: ignore[misc]
    def _set_up(self, python) -> None:
        self.setSpacecraft(python.spacecraft)
        for names in python.states.values():
            for name in names:
                self.addState(name)

    @property
    def values(self) -> dict:
        """Each mode's states at the times ``tLog``."""
        return {mode: np.column_stack([self.log(name) for name in names]) if len(names) > 1 else self.log(names[0])
                for mode, names in self._python.states.items()}


_of_the_twin(SloshLogger, "modes")


class DisturbanceRecorderModule(_Twin, _module("DisturbanceTorques")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        self.mu = python.mu
        self.setBody(_numbers(python.inertia), _numbers(python.rC), _numbers(python.dipole))
        self.stateInMsg.subscribeTo(python.stateMsg)
        if python.planetMsg is not None:
            self.planetInMsg.subscribeTo(python.planetMsg)
        if python.fieldMsg is not None:
            self.fieldInMsg.subscribeTo(python.fieldMsg)
        for effector, connect, force, torque in (
                (python.effectors["aero"], self.setAir, self.airForceInMsg, self.airTorqueInMsg),
                (python.effectors["srp"], self.setSunlight, self.sunlightForceInMsg, self.sunlightTorqueInMsg)):
            if isinstance(effector, _BodyForce):
                force.subscribeTo(effector.forceOutMsg)
                torque.subscribeTo(effector.torqueOutMsg)
            elif effector is not None:
                connect(effector)

    torqueLog = property(lambda self: {source: np.asarray(self.log(source)).reshape(-1, 3)  # [N*m]
                                       for source in self._python.torqueLog})
    forceLog = property(lambda self: {source: np.asarray(self.log(f"{source}Force")).reshape(-1, 3)  # [N]
                                      for source in self._python.forceLog})
    fieldLog = _log("fieldLog", 3)  # [T]


_of_the_twin(DisturbanceRecorderModule, "dipole", "effectors", "fieldMsg", "inertia", "planetMsg", "rC", "stateMsg")


class BusLoadDriver(_Twin, _module("BusLoad")):  # type: ignore[misc]
    def _set_up(self, python) -> None:
        start = python.runPower.attitude_mode
        self.mode = python.names.index(start) if start in python.names else -1
        self.setSource(python.source)

    def changed(self, mode: int) -> None:
        self._python.follow(self._python.names[mode])


class PlanWriter(_Twin, _module("PlanTimeline")):  # type: ignore[misc]
    deviceOutMsgs: Any = None  # as of the Python module, all four
    inertialModule: Any = None
    loadSink: Any = None
    _devices: Any = ()

    def _set_up(self, python) -> None:
        schedule, modes = python.schedule, python.modes
        self.setModes(*(modes.index(mode) for mode in ("target", "station", "inertial", "sun")))
        self.defaultMode = self.modeNumber = modes.index(schedule.default_mode)
        for start, end, mode, site, sigma, index, _activity in schedule.segments:
            self.addSegment(start, end, modes.index(mode), index, _numbers([] if site is None else site),
                            _numbers([] if sigma is None else sigma))
        for start, end, power, _index in schedule.loads:
            self.addLoad(float(start), float(end), float(power))
        extension: Any = step_modules.extension()
        self._devices = {name: extension.PlanDevice() for name in schedule.switched}
        for name, device in self._devices.items():
            self.addDevice(device)
            for start, end, index in schedule.devices[name]:
                device.addInterval(float(start), float(end), index)
        self.deviceOutMsgs = {name: (each.commandOutMsg, each.statusOutMsg) for name, each in self._devices.items()}

    def _set_numbers(self, python) -> None:
        rules = python.contingency
        self.clearActivities()
        for activity in python.schedule.activities:
            self.addActivity(python.droppable(activity))
        if rules is not None:
            self.usesBattery, self.usesMemory = rules.safe_mode_soc is not None, rules.memory_fraction is not None
            self.safeModeSoc, self.memoryFraction = float(rules.safe_mode_soc or 0.0), float(rules.memory_fraction or 0.0)
            self.recoverSoc = float(rules.recover_soc or 0.0)

    def power(self, watts: float) -> None:
        if self.loadSink is not None:
            self.loadSink.nodePowerOut = -watts

    def attitude(self, sigma) -> None:
        if self.inertialModule is not None:
            self.inertialModule.sigma_R0N = list(sigma)

    mode = attitudeMode = property(lambda self: self._python.modes[self.modeNumber])
    attitudeModes = property(lambda self: self._python.modes)
    firings = property(lambda self: [(t, int(state)) for t, state in np.asarray(self.firingLog()).reshape(-1, 2).tolist()])
    skipped = property(lambda self: set(self.dropped()))


_of_the_twin(PlanWriter, "contingency", "priorities", "schedule")


class PlanArbitrator(_Twin, _module("PlanGuidance")):  # type: ignore[misc]
    guidInMsgs: Any = None

    def _set_up(self, python) -> None:
        modes = python.modes
        self.setPlan(python.writer, len(modes))
        self.guidInMsgs = {mode: self.guidLinks[number] for number, mode in enumerate(modes)}

    modeLog = _log("modeLog")
    activityLog = _log("activityLog")
    pointingErrorDegLog = _log("pointingErrorDegLog")  # [deg]
    contingencyLog = _log("contingencyLog")


_of_the_twin(PlanArbitrator, "writer")


class _Noisy(_Twin):
    """A module that draws the numbers that the Python one draws: thousands of standard normals at a time, for a
    normal distribution with the mean 0 is the same numbers times its sigma."""

    RNGSeed: Any  # of the C++ module
    _numbers: Any = None  # the generator

    def _generator(self) -> np.random.Generator:
        """The one that a reset of the module makes."""
        return np.random.default_rng(int(self.RNGSeed))

    def normals(self, restart: bool) -> list[float]:
        if restart:
            self._numbers = self._generator()
        return self._numbers.standard_normal(4096).tolist()


class GnssReceiverModule(_Noisy, _module("GnssReceiver")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        settings = python.settings
        self.positionNoise, self.velocityNoise = settings["position_noise_m"], settings["velocity_noise_m_s"]
        self.interval, self.earthRadius = settings["update_interval_s"], python.earthRadius
        self.maxZenithAngle = settings["max_zenith_angle_rad"]
        self.maxAltitude = -1.0 if settings["max_altitude_m"] is None else settings["max_altitude_m"]
        if settings["antenna_b"] is not None:
            self.setAntenna(_numbers(python.unit(settings["antenna_b"])))

    positionLog = _log("positionLog", 3)  # [m]
    velocityLog = _log("velocityLog", 3)  # [m/s]
    validLog = _log("validLog")


_of_the_twin(GnssReceiverModule, "settings")


class FineSunSensorModule(_Noisy, _module("FineSunSensor")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        settings = python.settings
        self.setAxes(_numbers(settings["axes"]))
        self.halfFieldOfView, self.noise = settings["half_fov_rad"], settings["noise_rad"]
        self.step, self.umbra = settings["lsb_rad"], python.umbra

    angleLog = _log("angleLog", 2)  # [rad]
    validLog = _log("validLog")


_of_the_twin(FineSunSensorModule, "settings")


class BlindedNavigationModule(_Noisy, _module("BlindedNavigation")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        self.driftRadS, self.centralRadiusM = python.driftRadS, python.centralRadiusM
        self.sunRadius, self.moonRadius, self.umbra = python.limits
        self.clearTrackers()
        for each in python.trackers:
            self.addTracker(_numbers(each.boresight_b),
                            [-1.0 if one is None else one for one in (each.sun_rad, each.earth_rad, each.moon_rad)],
                            each.atmosphere_m)

    blindedLog = _log("blindedLog")
    driftLog = _log("driftLog")  # [rad]


_of_the_twin(BlindedNavigationModule, "trackers", "transOutMsg")


class OpNavCamera(_Noisy, _module("DiskCamera")):  # type: ignore[misc]
    def _generator(self) -> np.random.Generator:
        return self._python.rng

    def _set_numbers(self, python) -> None:
        config = python.config
        self.idealPointing, self.bodyId, self.bodyRadiusM = python.idealPointing, python.bodyId, python.bodyRadiusM
        self.fovRad, self.maxPhaseRad = python.fovRad, python.maxPhaseRad
        self.width, self.height = python.resolution
        self.setMount(_numbers(python.sigmaCB))
        self.minRadius = config.min_radius_px
        self.centreNoise, self.radiusNoise = config.center_noise_px, config.radius_noise_px
        self.leastSigma, self.imageNanos = python.leastSigma, int(python.camera_payload().renderRate)

    truthPositionLog = _log("truthPositionLog", 3)  # [m]
    truthVelocityLog = _log("truthVelocityLog", 3)  # [m/s]
    measurementLog = _log("measurementLog", 3)  # [px]
    stateLog = _log("stateLog")
    phaseAngleLog = _log("phaseAngleLog")  # [rad]


_of_the_twin(OpNavCamera, "config", "resolution", "sigmaCB")


class LandmarkCameraInputs(_Twin, _module("CameraStates")):  # type: ignore[misc]
    def _set_numbers(self, python) -> None:
        self.idealPointing = python.idealPointing
        self.setMount(_numbers(python.dcmCB))

    truthPositionLog = _log("truthPositionLog", 3)  # [m]
    truthVelocityLog = _log("truthVelocityLog", 3)  # [m/s]


class LandmarkNavigationFilter(_Noisy, _module("LandmarkKalman")):  # type: ignore[misc]
    def _generator(self) -> np.random.Generator:
        return self._python.rng

    def _set_numbers(self, python) -> None:
        kalman = python.filter
        shape = kalman.shape
        starts, ends, dyads = shape._edge_data()
        self.setEdges(_numbers(shape.vertices[starts]), _numbers(shape.vertices[ends]), _numbers(dyads))
        self.setFacets(_numbers(shape.vertices[shape.facets]), _numbers(shape.facet_normals))
        self.setLandmarks(_numbers(kalman.landmarks_P))
        self.setState(_numbers(kalman.x), _numbers(kalman.P))
        self.setMount(_numbers(python.dcmCB))
        self.density, self.spin = kalman.mu / shape.volume, kalman.spin
        self.pixelNoise, self.pixelVariance = python.pixelNoise, kalman.R_px2
        self.processNoise, self.focalLength, self.longestStep = kalman.q, kalman.f_over_w, kalman.maxStepS

    def addLandmark(self, message) -> None:  # noqa: N802 -- Basilisk's style
        self.landmarkInMsgs.resize(len(self.landmarkInMsgs) + 1)
        self.landmarkInMsgs[len(self.landmarkInMsgs) - 1].subscribeTo(message)

    estimateLog = _log("estimateLog", 6)  # [m], [m/s]
    sigmaLog = _log("sigmaLog", 6)  # [m], [m/s]
    seenLog = _log("seenLog")
    residualLog = _log("residualLog")  # [px]


def of(python_class: type) -> Any:
    """The class to build for the Python module ``python_class``: the one of
    the same name here, or ``python_class`` itself where there is no
    extension. It is an argument because the Python modules import this
    one."""
    if step_modules.extension() is None:
        return python_class
    name = python_class.__name__
    return type(name, (globals()[name],), {"_PYTHON": python_class, "__doc__": python_class.__doc__})
