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


class _Twin:
    """What every class here has: a Python module made with the same
    arguments, its settings and its logs."""

    log: Any  # of the C++ module
    logInterval: Any

    _PYTHON: Any = None  # the Python module's class, from of()
    _python: Any = None  # the one made with the same arguments

    def __init__(self, *args, **kwargs):
        super().__init__()
        self._python = self._PYTHON(*args, **kwargs)
        self.ModelTag = self._python.ModelTag
        if hasattr(self._python, "logThinner"):
            self.logInterval = float(self._python.logThinner.intervalS or 0.0)
        self._set_up(self._python)

    def _set_up(self, python) -> None:
        """Give the C++ module the settings of ``python``."""

    @property
    def logThinner(self) -> step_modules.LogInterval:  # noqa: N802
        """See sim_settings.record_interval_s."""
        return step_modules.LogInterval(self)

    tLog = _log("tLog")


def _set_rods(rods, axes, largest) -> None:
    """The torque rods with their least-squares split, as ``numpy.linalg.lstsq`` makes it."""
    matrix = np.asarray(axes, dtype=float).reshape(-1, 3).T
    split = np.linalg.pinv(matrix, rcond=np.finfo(float).eps * max(matrix.shape)) if len(largest) else matrix
    rods.set(_numbers(matrix.T), _numbers(split), _numbers(largest))


class SpinController(_Twin, _module("SpinStabilised")):  # type: ignore[misc]
    def _set_up(self, python) -> None:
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
    def _set_up(self, python) -> None:
        self.setBody(_numbers(python.inertia), _numbers(python.wheelAxis), _numbers(python.nadirAxis))
        self.wheelInertia, self.biasSpeed, self.damping = python.wheelInertia, python.biasSpeed, python.damping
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
    def _set_up(self, python) -> None:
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
        self.mu = python.mu
        self.rateStep, self.parallelLimit, self.eclipseBelow = python.limits
        self.setInputs(len(targets["body"]), len(targets["spacecraft"]), len(targets["ground_station"]), len(passes))
        self.bodyInMsgs = _ByName(self.bodyLinks, targets["body"])
        self.spacecraftInMsgs = _ByName(self.spacecraftLinks, targets["spacecraft"])
        self.accessInMsgs = _ByName(self.accessLinks, passes)
        self.stations = _Stations(self, targets["ground_station"])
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
    setTable: Any
    forceOutMsg: Any
    torqueOutMsg: Any
    _effector: Any = None

    def _set_facets(self, facets, table) -> None:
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
    def _set_up(self, python) -> None:
        self.solar = python.kind == "srp"
        self.solarFlux, self.speedOfLight, self.astronomicalUnit = python.sunlight
        self._set_facets(python.facets, python.table)

    shadedLog = _log("shadedLog")


_of_the_twin(ShadowedFacetForce, "kind")


class EarthRadiationForce(_BodyForce, _module("EarthRadiationPush")):  # type: ignore[misc]
    srpEffector: Any = None  # as of the Python module

    def _set_up(self, python) -> None:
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


def of(python_class: type) -> Any:
    """The class to build for the Python module ``python_class``: the one of
    the same name here, or ``python_class`` itself where there is no
    extension. It is an argument because the Python modules import this
    one."""
    if step_modules.extension() is None:
        return python_class
    name = python_class.__name__
    return type(name, (globals()[name],), {"_PYTHON": python_class, "__doc__": python_class.__doc__})
