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
"""The modules of ``engine/native_modules.py`` (decision STEP-11): each in
C++ and in Python, with the same settings and the same random inputs in every
step, gives the same outputs and logs.

NumPy takes another routine on another processor, and its last digit with it;
the C++ code has one. So values may differ by rounding.

The workflow "SpaceMissionStudio C++" runs this with the extension built, on
Linux and on Windows, and names it in SMS_STEP_MODULES_LIBRARY."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, Callable

import numpy as np
import pytest

if not os.environ.get("SMS_STEP_MODULES_LIBRARY"):
    pytest.skip("SMS_STEP_MODULES_LIBRARY names no build of cpp/step_modules", allow_module_level=True)

from Basilisk.architecture import messaging, sysModel  # noqa: E402
from Basilisk.utilities import SimulationBaseClass  # noqa: E402

from spacemissionstudio.engine import (  # noqa: E402
    attitude_modes,
    attitude_timeline,
    detumble,
    earth_radiation_pressure,
    facet_shadowing,
    jacchia_roberts,
    native_modules,
    step_modules,
)

_STEP_NS = 500_000_000  # [ns]


@pytest.fixture(scope="module", autouse=True)
def _loaded():
    """A build that cannot be loaded fails here, not as a skip."""
    assert step_modules.extension() is not None


def _payload(kind: str, **fields) -> Any:
    payload = getattr(messaging, f"{kind}MsgPayload")()
    for name, value in fields.items():
        setattr(payload, name, value.tolist() if isinstance(value, np.ndarray) else value)
    return payload


def _attitude(rng, step: int):
    sun = rng.normal(size=3) * (step % 9 > 0)  # [-] none in some steps
    return _payload("NavAtt", sigma_BN=rng.uniform(-0.6, 0.6, 3), omega_BN_B=rng.normal(size=3) * 0.05,
                    vehSunPntBdy=sun, timeTag=0.5 * step)


def _calmer(rng, step: int):
    return _payload("NavAtt", omega_BN_B=rng.normal(size=3) * 0.05 * 0.97 ** step)


def _orbit(rng, step: int):
    r = rng.normal(size=3)
    return _payload("NavTrans", r_BN_N=7e6 * r / np.linalg.norm(r), v_BN_N=rng.normal(size=3) * 5e3)


def _vector(kind: str, name: str, scale: float, size: int = 3) -> Callable:
    return lambda rng, step: _payload(kind, **{name: rng.normal(size=size) * scale})


@dataclass
class Case:
    """A module, its arguments and what makes its inputs."""

    module: Callable  # gives the Python class
    arguments: tuple
    inputs: dict[str, Callable]  # reader -> the payload of a step
    outputs: dict[str, tuple[str, ...]]  # message -> its fields
    logs: tuple[str, ...]
    tolerance: float = 1e-13  # of the largest number of an output or a log
    steps: int = 200
    settings: dict[str, Any] = field(default_factory=dict)
    then: Callable = lambda module: None  # what else a builder does to the module


_INERTIA = [[12.0, 0.3, -0.1], [0.3, 9.0, 0.2], [-0.1, 0.2, 15.0]]  # [kg*m^2]
_RODS = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [0.6, 0.0, 0.8]]
_GUIDANCE = {"attGuidOutMsg": ("sigma_BR", "omega_BR_B", "omega_RN_B", "domega_RN_B"),
             "cmdTorqueOutMsg": ("torqueRequestBody",)}


def _spin(**params) -> Case:
    return Case(lambda: attitude_modes._make_spin_controller(), ("spin", _INERTIA, params, 0.0),
                {"navAttInMsg": _attitude}, _GUIDANCE, ("tLog", "rateLog", "axisErrorLog", "nutationLog"))


def _bias(rods: int) -> Case:
    inputs = {"navAttInMsg": _attitude, "navTransInMsg": _orbit}
    if rods:
        inputs |= {"magInMsg": _vector("MagneticField", "magField_N", 3e-5),
                   "rwSpeedsInMsg": _vector("RWSpeed", "wheelSpeeds", 300.0, 1)}
    return Case(lambda: attitude_modes._make_bias_controller(),
                ("bias", _INERTIA, {"nadir_axis_b": [0.1, 0.0, 1.0]}, [0.0, 1.0, 0.05], 0.02, -250.0, _RODS[:rods],
                 [30.0, 20.0, 1000.0, 40.0][:rods], 0.0),
                inputs, _GUIDANCE | {"rwMotorTorqueOutMsg": ("motorTorque",), "mtbCmdOutMsg": ("mtbDipoleCmds",)},
                ("tLog", "pitchLog", "rollYawLog"))


def _detumble(rods: int) -> Case:
    return Case(lambda: detumble._make_controller(), ("detumble", 2.0, 0.01, 3.0, _RODS[:rods], [5.0] * rods, 1.0),
                {"navAttInMsg": _calmer, "tamInMsg": _vector("TAMSensorBody", "tam_B", 3e-5),
                 "mtbPassInMsg": _vector("MTBCmd", "mtbDipoleCmds", 1.0, 4),
                 "rwMotorTorqueInMsg": _vector("ArrayMotorTorque", "motorTorque", 1.0, 4)},
                {"mtbCmdOutMsg": ("mtbDipoleCmds",), "rwMotorTorqueOutMsg": ("motorTorque",)},
                ("tLog", "activeLog", "rateLog", "dipoleLog"))


def _target(kind: str, name: str = "", vector=None) -> SimpleNamespace:
    return SimpleNamespace(kind=kind, name=name, vector_n=vector)


def _entry(start: str, primary, secondary, time_s=0.0, station: str = "") -> SimpleNamespace:
    return SimpleNamespace(start=start, time_s=time_s, ground_station=station, primary_target=primary,
                           secondary_target=secondary, primary_axis_b=[0.0, 0.1, 1.0], secondary_axis_b=[1.0, 0.0, 0.3])


def _planet(rng, step: int):
    dcm, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    return _payload("SpicePlanetState", PositionVector=rng.normal(size=3) * 1e8, VelocityVector=rng.normal(size=3) * 1e3,
                    J20002Pfix=dcm, J20002Pfix_dot=rng.normal(size=(3, 3)) * 1e-5)


def _spacecraft(rng, step: int):
    r = rng.normal(size=3)
    return _payload("SCStates", r_BN_N=7e6 * r / np.linalg.norm(r), v_BN_N=rng.normal(size=3) * 5e3,
                    sigma_BN=rng.uniform(-0.6, 0.6, 3))


def _light(rng, step: int):
    return _payload("Eclipse", illuminationFactor=float(rng.choice([0.0, 0.3, 1.0])))


def _access(rng, step: int):
    return _payload("Access", hasAccess=int(rng.integers(2)))


_TARGETS = [_target("sun"), _target("body", "moon"), _target("spacecraft", "other"), _target("ground_station", "a"),
            _target("ground_station", "b"), _target("nadir"), _target("velocity"), _target("orbit_normal"),
            _target("inertial", vector=[0.1, 0.2, -0.9]), _target("nadir")]


def _timeline() -> Case:
    """Every kind of target and of start, and two targets that are parallel."""
    starts = [("time", 0.0, ""), ("eclipse_entry", 0.0, ""), ("eclipse_exit", 0.0, ""), ("periapsis", 0.0, ""),
              ("apoapsis", 0.0, ""), ("pass_start", 0.0, "a"), ("pass_end", 0.0, "b"), ("time", 40.0, ""),
              ("time", 60.0, "")]
    entries = [_entry(start, _TARGETS[k], _TARGETS[k + 1], time_s, station)
               for k, (start, time_s, station) in enumerate(starts)]
    entries.append(_entry("time", _target("nadir"), _target("nadir"), 80.0))
    inputs = {"transInMsg": _orbit, "attInMsg": _attitude, "centralInMsg": _planet, "sunInMsg": _planet,
              "eclipseInMsg": _light, "bodyInMsgs/moon": _planet, "spacecraftInMsgs/other": _spacecraft,
              "accessInMsgs/a": _access, "accessInMsgs/b": _access}
    return Case(lambda: attitude_timeline.AttitudeTimelineReference, ("timeline", entries, 3.986e14), inputs,
                {"attRefOutMsg": ("sigma_RN", "omega_RN_N")},
                ("tLog", "entryLog", "primaryErrorDegLog", "secondaryErrorDegLog", "degenerateLog"), tolerance=1e-11,
                then=lambda module: module.stations.__setitem__("b", np.array([1e6, 6e6, 2e6])) or
                module.stations.__setitem__("a", np.array([5e6, -3e6, 1e6])))


def _facets(count: int = 11):
    rng = np.random.default_rng(3)
    normals = rng.normal(size=(count, 3))
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    facets = facet_shadowing.FacetArrays(rng.uniform(0.1, 2.0, count), normals, rng.normal(size=(count, 3)),
                                         np.full(count, 2.2), rng.uniform(0.0, 0.5, count), rng.uniform(0.0, 0.5, count))
    directions = facet_shadowing.fibonacci_directions(100)
    return facets, facet_shadowing.LitTable(directions, rng.uniform(size=(count, 100)), [])


_FORCE = {"torqueExternalPntB_B": (), "forceExternal_B": ()}


def _shaded(kind: str) -> Case:
    inputs = {"scStateInMsg": _spacecraft}
    if kind == "srp":
        inputs |= {"sunInMsg": lambda rng, step: _payload("SpicePlanetState", PositionVector=rng.normal(size=3) * 1e11),
                   "sunEclipseInMsg": _light}
    else:
        inputs |= {"atmoDensInMsg": lambda rng, step: _payload("AtmoProps", neutralDensity=rng.uniform() * 1e-11),
                   "windVelInMsg": _vector("Wind", "v_air_N", 400.0)}
    return Case(lambda: facet_shadowing._make_module(), (kind, kind, *_facets(), 0.0), inputs, _FORCE,
                ("tLog", "shadedLog"), tolerance=1e-11)


def _earth(facets, table) -> Case:
    def light(rng, step):
        directions = rng.normal(size=(2, 3))
        directions /= np.linalg.norm(directions, axis=1)[:, None]
        return _payload("EarthRadiation", albedoFlux=rng.uniform(0.0, 400.0) * (step % 5 > 0),
                        irFlux=rng.uniform(100.0, 250.0), albedoDir_N=directions[0], irDir_N=directions[1])

    return Case(lambda: earth_radiation_pressure._make_module(), ("earth", facets, table, 0.0),
                {"scStateInMsg": _spacecraft, "earthRadiationInMsg": light,
                 "planetInMsg": _vector("SpicePlanetState", "PositionVector", 1e4)}, _FORCE,
                ("tLog", "fluxLog", "forceLog"), tolerance=1e-11,
                settings={"srpEffector": SimpleNamespace(area=4.0, coefficientReflection=1.4)})


_CASES = {
    "spin": _spin(),
    "spin at the Sun with a limit": _spin(point_spin_axis_at_sun=True, max_torque_nm=0.02, spin_axis_b=[1.0, 0.0, 0.2]),
    "momentum bias": _bias(0),
    "momentum bias with rods": _bias(3),
    "momentum bias with four rods": _bias(4),
    "detumble": _detumble(3),
    "detumble with two rods": _detumble(2),
    "timeline": _timeline(),
    "shaded facets in the sunlight": _shaded("srp"),
    "shaded facets in the air": _shaded("drag"),
    "Earth radiation": _earth(None, None),
    "Earth radiation on facets": _earth(_facets()[0], None),
    "Earth radiation on shaded facets": _earth(*_facets()),
}


def _link(module, reader: str, message) -> None:
    """Subscribe ``reader`` of ``module``; ``name/key`` is a new one in the dict ``name``."""
    name, _, key = reader.partition("/")
    if key:
        link = getattr(messaging, f"{type(message).__name__}Reader")()
        link.subscribeTo(message)
        getattr(module, name)[key] = link
    else:
        getattr(module, name).subscribeTo(message)


_WEATHER = {date(2026, 3, 1) + timedelta(days=k): ((2 * k, 7.0, 45.0, 0.0, 400.0, 132.0, 12.5, 21.0), 90.0 + 9 * k, 120.0 + k)
            for k in range(6)}


@pytest.mark.parametrize("sun", [True, False])
def test_the_jacchia_roberts_atmosphere_is_that_of_the_python_version(sun, monkeypatch):
    """Every branch of the height from the ground to above 2500 km, at random places and times, with the Sun's
    ephemeris and without it."""
    rng, found = np.random.default_rng(5), []
    arguments = (datetime(2026, 3, 3, 4, 5, 6, 789), jacchia_roberts.SpaceWeather(_WEATHER), 6378137.0)
    ours = jacchia_roberts.make_module(*arguments)
    with monkeypatch.context() as patch:
        patch.setattr(native_modules, "of", lambda python: python)
        theirs = jacchia_roberts.make_module(*arguments)
    assert type(ours).__mro__[1].__module__ == native_modules.__name__
    states, earth, sun_msg = [messaging.SCStatesMsg() for _ in range(2)], *(messaging.SpicePlanetStateMsg() for _ in "ab")
    for module in (ours, theirs):
        for state in states:
            module.addSpacecraftToModel(state)
        module.planetPosInMsg.subscribeTo(earth)
        if sun:
            module.sunPosInMsg.subscribeTo(sun_msg)
    for height_km in (50.0, 90.0, 93.0, 100.0, 110.0, 125.0, 160.0, 250.0, 500.0, 800.0, 2400.0, 2600.0, *rng.uniform(90, 1000, 60)):
        nanos = int(rng.integers(3 * 86400 * 10 ** 9))
        planet = _planet(rng, 0)
        earth.write(planet, nanos)
        sun_msg.write(_payload("SpicePlanetState", PositionVector=rng.normal(size=3) * 1e11), nanos)
        for state in states:
            r = rng.normal(size=3)
            r *= (6378137.0 + 1e3 * height_km) / np.linalg.norm(r)
            state.write(_payload("SCStates", r_BN_N=np.array(planet.PositionVector) + r), nanos)
        for module in (ours, theirs):
            module.UpdateState(nanos)
        found.append([[(one.neutralDensity, one.localTemp) for one in (out.read() for out in module.envOutMsgs)]
                      for module in (ours, theirs)])
    ours, theirs = np.moveaxis(np.array(found), 1, 0)
    assert np.count_nonzero(theirs[..., 0]) == 142
    np.testing.assert_allclose(ours, theirs, rtol=1e-9)


def _same(ours, theirs, tolerance: float, name: str) -> None:
    ours, theirs = np.asarray(ours, dtype=float), np.asarray(theirs, dtype=float)
    assert ours.shape == theirs.shape, name
    largest = float(np.max(np.abs(theirs[np.isfinite(theirs)]), initial=0.0))
    np.testing.assert_allclose(ours, theirs, rtol=0.0, atol=tolerance * largest, err_msg=name)


@pytest.mark.parametrize("name", _CASES)
def test_a_module_gives_the_numbers_of_the_python_version(name):
    """Every output of every step, and the logs."""
    case, rng = _CASES[name], np.random.default_rng(7)
    python = case.module()
    both = native_modules.of(python)(*case.arguments), python(*case.arguments)
    assert type(both[0]).__name__ == python.__name__ and not isinstance(both[0], python)
    messages = {reader: getattr(messaging, f"{make(rng, 0).__class__.__name__.removesuffix('Payload')}")()
                for reader, make in case.inputs.items()}
    for module in both:
        for key, value in case.settings.items():
            setattr(module, key, value)
        case.then(module)
        for reader, message in messages.items():
            _link(module, reader, message)
    for reader, make in case.inputs.items():
        messages[reader].write(make(rng, 0), 0)
    for module in both:
        module.Reset(0)
    found: dict[str, tuple[list, list]] = {}
    for step in range(case.steps):
        for reader, make in case.inputs.items():
            messages[reader].write(make(rng, step), step * _STEP_NS)
        for side, module in enumerate(both):
            module.UpdateState(step * _STEP_NS)
            for message, fields in case.outputs.items():
                if not fields:  # a value of the module itself
                    found.setdefault(message, ([], []))[side].append(getattr(module, message))
                    continue
                written = getattr(module, message).read()
                for one in fields:
                    found.setdefault(f"{message}.{one}", ([], []))[side].append(getattr(written, one))
    for one, (ours, theirs) in found.items():
        assert np.any(np.asarray(theirs)) or one.endswith(("domega_RN_B", "omega_RN_B")) or "rods" not in name, one
        _same(ours, theirs, case.tolerance, one)
    for log in case.logs:
        assert len(getattr(both[0], log)), log
        _same(getattr(both[0], log), getattr(both[1], log), case.tolerance, log)


@pytest.mark.parametrize("name", _CASES)
def test_no_step_runs_python(name, monkeypatch):
    """Basilisk's steps call the C++ module itself: the class has no step of its own in Python."""
    module = native_modules.of(_CASES[name].module())
    assert "UpdateState" not in {key for cls in module.__mro__ if cls.__module__ == native_modules.__name__
                                 for key in vars(cls)}


def test_a_module_has_a_seed_where_the_python_version_has_one():
    """Basilisk's Monte Carlo draws a seed for each module that has ``RNGSeed``; one less would change the others."""
    for case in _CASES.values():
        python = case.module()
        assert hasattr(native_modules.of(python)(*case.arguments), "RNGSeed") == hasattr(python(*case.arguments),
                                                                                         "RNGSeed")
