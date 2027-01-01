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

import copy
import dataclasses
import os
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, Callable

import numpy as np
import pytest

if not os.environ.get("SMS_STEP_MODULES_LIBRARY"):
    pytest.skip("SMS_STEP_MODULES_LIBRARY names no build of cpp/step_modules", allow_module_level=True)

from Basilisk.architecture import messaging  # noqa: E402
from Basilisk.utilities import RigidBodyKinematics as rbk  # noqa: E402
from Basilisk.utilities import SimulationBaseClass, macros  # noqa: E402

from spacemissionstudio.engine import (  # noqa: E402
    attitude_modes,
    attitude_timeline,
    blinded_navigation,
    density_scale,
    detumble,
    disturbance_recorder,
    earth_radiation_pressure,
    facet_shadowing,
    geodesy,
    jacchia_roberts,
    loop_margin,
    mode_manager,
    landmark_navigation,
    landmarks,
    native_modules,
    optical_navigation,
    overrides,
    polyhedron,
    power_modes,
    sensor_models,
    shadows,
    slosh,
    step_modules,
    wheel_torque_bias,
)
from spacemissionstudio.operations import execution  # noqa: E402
from spacemissionstudio.schema.flight_software import ANY_MODE  # noqa: E402
from spacemissionstudio.schema.overrides import OverrideConfig  # noqa: E402
from spacemissionstudio.schema.scenario import LandmarkNavigationConfig, OpticalNavigationConfig, SloshConfig  # noqa: E402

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
    return _payload("Eclipse", shadowFactor=float(rng.choice([0.0, 0.3, 1.0])))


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


def _guidance(rng, step: int):
    return _payload("AttGuid", sigma_BR=rng.normal(size=3) * 0.1, omega_BR_B=rng.normal(size=3) * 0.01)


def _modes() -> Case:
    """Transitions on every signal, from any mode and from one, with a time that each has to hold."""
    rules = [(ANY_MODE, "b", "pointing_error_deg", "above", 60.0, 0.5), ("b", "c", "body_rate_deg_s", "below", 4.0, 0.0),
             ("c", "a", "wheel_speed_fraction", "above", 1.5, 0.0), ("a", "c", "battery_fraction", "below", 0.2, 0.0),
             ("c", "b", "sunlight_fraction", "below", 0.5, 1.0), ("b", "a", "time_in_mode_s", "above", 6.0, 0.0),
             ("a", "b", "time_s", "above", 80.0, 0.0)]
    transitions = [SimpleNamespace(from_mode=start, to_mode=end, signal=signal, test=test, value=value, hold_s=hold)
                   for start, end, signal, test, value, hold in rules]
    return Case(lambda: mode_manager.ModeManager, ("modes", list("abc"), transitions, 0.0),
                {"guidInMsgs/0": _guidance, "guidInMsgs/1": _guidance, "guidInMsgs/2": _guidance,
                 "navInMsg": _attitude, "eclipseInMsg": _light, "rwSpeedsInMsg": _vector("RWSpeed", "wheelSpeeds", 300.0, 3),
                 "batteryInMsg": lambda rng, step: _payload("PowerStorageStatus", storageLevel=rng.uniform(0.0, 5e5))},
                {"attGuidOutMsg": ("sigma_BR", "omega_BR_B"), "active": ()},
                ("tLog", "modeLog", "pointingErrorDegLog", "switches"), steps=400,
                settings={"battery_capacity_ws": 5e5, "wheel_limits_rad_s": [400.0, 300.0, 500.0]})


class _Schedule(execution.Schedule):
    """A plan with every pointing, an overlap of loads, and devices."""

    def __init__(self):  # not the base's, which needs a scenario
        rng = np.random.default_rng(11)
        self.default_mode = "nadir"
        self.activities = [SimpleNamespace(kind=kind, priority=priority) for kind, priority in
                           [("acquisition", 1), ("contact", None), ("acquisition", 7), ("other", 2), ("acquisition", None)]]
        self.segments, self.devices, self.loads = [], {"camera": [], "transmitter": []}, []
        for k in range(20):
            mode = execution.MODES[k % 5]
            start, index = 7.0 * k, k % 5
            self.segments.append((start, start + 5.5, mode, rng.normal(size=3) * 6e6 if mode in ("target", "station") else None,
                                  rng.normal(size=3).tolist() if mode == "inertial" else None, index, None))
            self.devices["camera" if k % 2 else "transmitter"].append((start + 1.0, start + 4.0, index))
            self.loads.append((start, start + 9.0, 10.1 + k / 3.0, index))
        self.starts = [s[0] for s in self.segments]
        self.switched = sorted(self.devices)


_RULES = SimpleNamespace(safe_mode_soc=0.15, recover_soc=0.6, memory_fraction=0.7, drop_priority=5)


def _writer(rules) -> Case:
    return Case(lambda: execution.PlanWriter, ("writer", _Schedule(), rules, {}),
                {"planetInMsg": _planet,
                 "batteryInMsg": lambda rng, step: _payload("PowerStorageStatus", storageLevel=rng.uniform(0.0, 5e5)),
                 "storageInMsg": lambda rng, step: _payload("DataStorageStatus", storageLevel=rng.uniform(0.0, 1e9))},
                {"targetStateOutMsg": ("r_LN_N", "r_LP_N", "rHat_LP_N"), "stationStateOutMsg": ("r_LN_N", "r_LP_N"),
                 "deviceOutMsgs/camera/0": ("deviceCmd",), "deviceOutMsgs/camera/1": ("deviceStatus",),
                 "deviceOutMsgs/transmitter/0": ("deviceCmd",), "activity": (), "state": (),
                 "loadSink/nodePowerOut": (), "inertialModule/sigma_R0N": ()},
                ("firings", "skipped") if rules else (), steps=320,
                settings={"batteryCapacityWs": 5e5, "storageCapacityBits": 1e9},
                then=lambda module: (setattr(module, "loadSink", SimpleNamespace(nodePowerOut=1.0)),
                                     setattr(module, "inertialModule", SimpleNamespace(sigma_R0N=[0.0, 0.0, 0.0]))))


def _bodies(count: int) -> dict:
    return {f"add/{k}": _light for k in range(count)}


def _near(rng, step: int):
    """A spacecraft that is near a small planet, and often looks away from it."""
    r = rng.normal(size=3)
    return _payload("SCStates", r_BN_N=rng.uniform(5e6, 6e7) * r / np.linalg.norm(r), v_BN_N=rng.normal(size=3) * 5e3,
                    sigma_BN=rng.uniform(-0.6, 0.6, 3))


def _sun(rng, step: int):
    return _payload("SpicePlanetState", PositionVector=rng.normal(size=3) * 1e11)


def _receiver(**params) -> Case:
    return Case(lambda: sensor_models._make_modules()[0], ("gnss", params, 1.0), {"scStateInMsg": _near}, {},
                ("tLog", "positionLog", "velocityLog", "validLog"), settings={"RNGSeed": 41})


def _camera(ideal: bool, **settings) -> Case:
    config = OpticalNavigationConfig(field_of_view_deg=50.0, resolution_px=[640, 480], camera_mrp_cb=[0.1, -0.2, 0.05],
                                     seed=9, max_phase_angle_deg=100.0, **settings)
    return Case(lambda: optical_navigation.OpNavCamera, ("camera", config, "mars barycenter", ideal),
                {"scStateInMsg": _near, "sunStateInMsg": _sun},
                {"circlesOutMsg": ("valid", "planetIds", "circlesCenters", "circlesRadii", "uncertainty", "timeTag"),
                 "cameraConfigOutMsg": ("cameraID", "fieldOfView", "resolution", "sigma_CB", "renderRate"),
                 "attOutMsg": ("sigma_BN", "timeTag")},
                ("tLog", "truthPositionLog", "truthVelocityLog", "measurementLog", "stateLog", "phaseAngleLog"),
                tolerance=1e-12, steps=400)


_TRACKERS = [blinded_navigation.Tracker("a", (1.0, 0.0, 0.0), 1.2, 1.4, 0.6, 1e5),
             blinded_navigation.Tracker("b", (0.6, 0.0, 0.8), 1.4, 1.5, None)]


_CASES = {
    "GNSS receiver": _receiver(position_noise_m=5.0, velocity_noise_m_s=0.1),
    "GNSS receiver with an antenna": _receiver(position_noise_m=5.0, velocity_noise_m_s=0.1, update_interval_s=1.6,
                                               max_altitude_km=20000.0, nHat_B=[0.1, 0.0, 1.0], max_zenith_angle_deg=95.0),
    "fine Sun sensor": Case(lambda: sensor_models._make_modules()[1],
                            ("fss", {"nHat_B": [0.0, 0.3, 1.0], "noise_arcsec": 90.0, "lsb_arcsec": 30.0, "fov_deg": 150.0}, 0.0),
                            {"scStateInMsg": _near, "sunInMsg": _sun, "sunEclipseInMsg": _light}, {},
                            ("tLog", "angleLog", "validLog"), settings={"RNGSeed": 5}, tolerance=1e-12),
    "blinded star trackers": Case(blinded_navigation._make_module, (
        "nav", SimpleNamespace(transOutMsg=None), _TRACKERS, 5e4, 3.4e6, 1.0),
        {"navAttInMsg": _attitude, "scStateInMsg": _near, "sunInMsg": _sun, "sunEclipseInMsg": _light, "moonInMsg":
         _vector("SpicePlanetState", "PositionVector", 3e8)},
        {"attOutMsg": ("timeTag", "sigma_BN", "omega_BN_B", "vehSunPntBdy")}, ("tLog", "blindedLog", "driftLog"),
        settings={"RNGSeed": 77}, steps=400),
    "optical camera": _camera(False),
    "optical camera to the centre": _camera(True),
    "optical camera without noise": _camera(True, center_noise_px=0.0, radius_noise_px=0.0),
    "density scale": Case(lambda: density_scale.DensityScale, (), {
        f"add/{k}": lambda rng, step: _payload("AtmoProps", neutralDensity=rng.uniform() * 1e-11, localTemp=900.0 + step)
        for k in range(3)}, {f"atmoOutMsgs/{k}": ("neutralDensity", "localTemp") for k in range(3)}, (),
        settings={"scale": 1.37}),
    "loop margin": Case(lambda: loop_margin.LoopMargin, ("loop", 1.7, 3), {
        "cmdInMsg": _vector("CmdTorqueBody", "torqueRequestBody", 0.1), "guidInMsg": _guidance},
        {"cmdTorqueOutMsg": ("torqueRequestBody",)}, ("time_s", "error_rad")),
    "wheel torque bias": Case(lambda: wheel_torque_bias.WheelTorqueBias, (4,), {
        "cmdInMsg": _vector("ArrayMotorTorque", "motorTorque", 0.1, 4)}, {"cmdOutMsg": ("motorTorque",)}, (),
        then=lambda module: [setattr(module.wheels[k], "torque", 0.01 * (k - 1)) for k in range(4)]),
    "shadows of three bodies": Case(shadows._make_combined, ("eclipses",), _bodies(3),
                                    {"eclipseOutMsg": ("shadowFactor",)}, ()),
    "pointing modes": _modes(),
    "operations plan": _writer(None),
    "operations plan with contingencies": _writer(_RULES),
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


#: Outputs that stay 0 in a case.
_QUIET = {"spin": ("attGuidOutMsg.omega_RN_B", "attGuidOutMsg.domega_RN_B"),
          "spin at the Sun with a limit": ("attGuidOutMsg.omega_RN_B", "attGuidOutMsg.domega_RN_B"),
          "momentum bias": ("attGuidOutMsg.domega_RN_B", "mtbCmdOutMsg.mtbDipoleCmds"),
          "momentum bias with rods": ("attGuidOutMsg.domega_RN_B",),
          "momentum bias with four rods": ("attGuidOutMsg.domega_RN_B",),
          "Earth radiation": ("torqueExternalPntB_B",),
          "operations plan": ("state",)}


def _part(module, path: str) -> Any:
    """``name`` of ``module``, or ``name/key/...`` in what it is."""
    for key in path.split("/"):
        if isinstance(module, dict):
            module = module[key]
        else:
            module = module[int(key)] if key.isdigit() else getattr(module, key)
    return module


def _link(module, reader: str, message) -> None:
    """Subscribe ``reader`` of ``module``; ``name/key`` is a new one in the dict ``name``, or the next one that the
    method ``add`` makes."""
    name, _, key = reader.partition("/")
    if name == "add":
        module.add(message)
    elif key.isdigit():
        getattr(module, name)[int(key)].subscribeTo(message)
    elif key:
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
    arguments = (datetime(2026, 3, 3, 4, 5, 6, 789), jacchia_roberts.SpaceWeather(_WEATHER))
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
    heights_km = (50.0, 90.1, 93.0, 100.0, 110.0, 125.0, 160.0, 250.0, 500.0, 800.0, 2400.0, 2600.0, *rng.uniform(90, 1000, 60))
    for height_km in heights_km:
        nanos = int(rng.integers(3 * 86400 * 10 ** 9))
        planet = _planet(rng, 0)
        earth.write(planet, nanos)
        sun_msg.write(_payload("SpicePlanetState", PositionVector=rng.normal(size=3) * 1e11), nanos)
        for state in states:
            r = geodesy.geodetic_to_pcpf(np.arcsin(rng.uniform(-1, 1)), rng.uniform(-np.pi, np.pi), 1e3 * height_km)  # [m]
            position = np.array(planet.PositionVector) + np.array(planet.J20002Pfix).T @ r
            state.write(_payload("SCStates", r_BN_N=position), nanos)
        for module in (ours, theirs):
            module.UpdateState(nanos)
        found.append([[(one.neutralDensity, one.localTemp) for one in (out.read() for out in module.envOutMsgs)]
                      for module in (ours, theirs)])
    ours, theirs = np.moveaxis(np.array(found), 1, 0)
    # Near 2500 km the temperature can round to its limit, where the model gives exactly 0.
    assert np.all(theirs[np.array(heights_km) < 2000.0, :, 0] > 0.0)
    np.testing.assert_allclose(ours, theirs, rtol=1e-9)


def _same(ours, theirs, tolerance: float, name: str) -> None:
    ours, theirs = (sorted(one) if isinstance(one, set) else one for one in (ours, theirs))
    ours, theirs = np.asarray(ours, dtype=float), np.asarray(theirs, dtype=float)
    assert ours.shape == theirs.shape, name
    largest = float(np.max(np.abs(theirs[np.isfinite(theirs)]), initial=0.0))
    np.testing.assert_allclose(ours, theirs, rtol=0.0, atol=tolerance * largest, err_msg=name)


def _both(case: Case) -> tuple[Any, Any]:
    """The module in C++ and in Python; each has its own arguments, for an override changes them."""
    python = case.module()
    return tuple(cls(*copy.deepcopy(case.arguments)) for cls in (native_modules.of(python), python))


def _run(case: Case, both, steps: int) -> dict[str, tuple[list, list]]:
    """The outputs of each step in C++ and in Python."""
    rng = np.random.default_rng(7)
    messages = {reader: getattr(messaging, f"{make(rng, 0).__class__.__name__.removesuffix('Payload')}")()
                for reader, make in case.inputs.items()}
    for module in both:
        for reader, message in messages.items():
            _link(module, reader, message)
    for reader, make in case.inputs.items():
        messages[reader].write(make(rng, 0), 0)
    for module in both:
        module.Reset(0)
    found: dict[str, tuple[list, list]] = {}
    for step in range(steps):
        for reader, make in case.inputs.items():
            messages[reader].write(make(rng, step), step * _STEP_NS)
        for side, module in enumerate(both):
            module.UpdateState(step * _STEP_NS)
            for message, fields in case.outputs.items():
                if not fields:  # a value of the module itself
                    found.setdefault(message, ([], []))[side].append(_part(module, message))
                    continue
                written = _part(module, message).read()
                for one in fields:
                    found.setdefault(f"{message}.{one}", ([], []))[side].append(getattr(written, one))
    return found


def _prepare(case: Case, both) -> None:
    for module in both:
        for key, value in case.settings.items():
            setattr(module, key, value)
        case.then(module)


@pytest.mark.parametrize("name", _CASES)
def test_a_module_gives_the_numbers_of_the_python_version(name):
    """Every output of every step, and the logs."""
    case = _CASES[name]
    both = _both(case)
    assert type(both[0]).__name__ == type(both[1]).__name__ and not isinstance(both[0], type(both[1]))
    _prepare(case, both)
    for one, (ours, theirs) in _run(case, both, case.steps).items():
        if name not in _QUIET or one not in _QUIET[name]:
            assert np.any(np.asarray(theirs)), f"{one} is 0 in every step"
        _same(ours, theirs, case.tolerance, one)
    for log in case.logs:
        assert len(getattr(both[0], log)), log
        _same(getattr(both[0], log), getattr(both[1], log), case.tolerance, log)


def _numbers_of(thing, prefix: str = "") -> list[str]:
    """The attribute paths of the numbers of a module in Python, and of the objects that it holds."""
    paths = []
    for name, value in vars(thing).items():
        if name.startswith("_") or name in ("this", "thisown", "moduleID", "RNGSeed", "CallCounts", "ModelTag", "logThinner"):
            continue
        first = value[0] if isinstance(value, (list, tuple, np.ndarray)) and len(value) else None
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            paths.append(prefix + name)
        elif isinstance(first, float) and isinstance(value, (list, np.ndarray)):
            paths.append(f"{prefix}{name}[0]")
        elif not prefix and type(value).__module__.startswith(("types", "spacemissionstudio")) and hasattr(value, "__dict__"):
            paths += _numbers_of(value, f"{name}.")
        elif not prefix and isinstance(first, SimpleNamespace):
            paths += _numbers_of(first, f"{name}[0].")
    return paths


@pytest.mark.parametrize("name", _CASES)
def test_an_override_of_a_number_acts_as_on_the_python_version(name):
    """Every number that an override of the scenario can set (``overrides.apply_value``): refused by both, or with the
    same outputs and logs afterwards."""
    case = _CASES[name]
    for path in _numbers_of(_both(case)[1]):
        both, refused = _both(case), []
        _prepare(case, both)
        before = overrides._member(both[1], path)
        for module in both:
            value = before + 1 if isinstance(before, int) else 1.25 * before + 0.01
            override = OverrideConfig("value", f"module.{path}", "a test", value)
            try:
                overrides.apply_value({"module": (module, None)}, 0, override)
            except (overrides.OverrideError, dataclasses.FrozenInstanceError) as error:
                refused.append(type(error))
        assert len(refused) in (0, 2), f"{path}: {refused}"
        if refused:
            continue
        for one, (ours, theirs) in _run(case, both, 100).items():
            _same(ours, theirs, 10 * case.tolerance, f"{one} with another {path}")
        for log in case.logs:
            _same(getattr(both[0], log), getattr(both[1], log), 10 * case.tolerance, f"{log} with another {path}")


@pytest.mark.parametrize("name", _CASES)
def test_no_step_runs_python(name):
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


def test_the_bus_load_and_the_guidance_follow_the_plan(monkeypatch):
    """The guidance of the mode in force, or of the default mode where a mode has none, and the hold power at each
    change of the mode."""
    schedule, applied = _Schedule(), []
    messages, found = {mode: messaging.AttGuidMsg() for mode in execution.MODES if mode != "station"}, []
    nothing = messaging.SpicePlanetStateMsg().write(messaging.SpicePlanetStateMsgPayload())
    for of in (native_modules.of, lambda python: python):
        monkeypatch.setattr(native_modules, "of", of)
        power = SimpleNamespace(attitude_mode="sun", apply=lambda: applied.append(power.attitude_mode))
        writer = of(execution.PlanWriter)("writer", schedule)
        writer.planetInMsg.subscribeTo(nothing)
        arbitrator = of(execution.PlanArbitrator)("arbitrator", writer, 1.0)
        for mode, message in messages.items():
            arbitrator.guidInMsgs[mode].subscribeTo(message)
        found.append((writer, power_modes.make_driver("load", power, writer), arbitrator, power, []))
    rng = np.random.default_rng(2)
    for step in range(320):
        for message in messages.values():
            message.write(_guidance(rng, step), step * _STEP_NS)
        for writer, driver, arbitrator, power, out in found:
            for module in (writer, driver, arbitrator):
                if step == 0:
                    module.Reset(0)
                module.UpdateState(step * _STEP_NS)
            out.append((*arbitrator.attGuidOutMsg.read().sigma_BR, execution.MODES.index(power.attitude_mode)))
    ours, theirs = found
    assert applied[::2] == applied[1::2] and set(applied) == set(execution.MODES)
    _same(ours[-1], theirs[-1], 0.0, "guidance")
    for log in ("tLog", "modeLog", "activityLog", "pointingErrorDegLog", "contingencyLog"):
        _same(getattr(ours[2], log), getattr(theirs[2], log), 1e-13, log)


def test_the_records_of_a_run_are_those_of_the_python_version(monkeypatch):
    """The sloshing propellant and the disturbance torques, both read by the C++ module and by the Python one in the
    same run."""
    from Basilisk.simulation import dragDynamicEffector, spacecraft

    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("process")
    process.addTask(sim.CreateNewTask("task", _STEP_NS // 5))
    body = spacecraft.Spacecraft()
    body.ModelTag = "body"
    body.hub.mHub, body.hub.IHubPntBc_B, body.hub.r_BcB_B = 90.0, _INERTIA, [[0.1], [0.0], [-0.05]]
    body.hub.r_CN_NInit, body.hub.v_CN_NInit = [[7e6], [1e5], [0.0]], [[0.0], [7.5e3], [100.0]]
    body.hub.sigma_BNInit, body.hub.omega_BN_BInit = [[0.1], [0.2], [-0.3]], [[0.02], [-0.03], [0.05]]
    sim.AddModelToTask("task", body, 10)
    air = messaging.AtmoPropsMsg().write(_payload("AtmoProps", neutralDensity=1e-11, localTemp=900.0))
    drag = dragDynamicEffector.DragDynamicEffector()
    drag.coreParams.projectedArea, drag.coreParams.dragCoeff, drag.coreParams.comOffset = 2.0, 2.2, [0.3, 0.0, 0.1]
    drag.atmoDensInMsg.subscribeTo(air)
    sim.AddModelToTask("task", drag, 20)
    body.addDynamicEffector(drag)
    planet = messaging.SpicePlanetStateMsg().write(_payload("SpicePlanetState", PositionVector=[1e4, 2e4, -3e4]))
    field_msg = messaging.MagneticFieldMsg().write(_payload("MagneticField", magField_N=[2e-5, 1e-5, -3e-5]))
    recorders = [make("records", body, 3.986e14, planet, drag, None, field_msg, [0.1, 0.0, 0.2], 0.5)
                 for python in [disturbance_recorder._make_module()] for make in (native_modules.of(python), python)]
    modes = [SloshConfig(name="spring", model="spring_mass", mass_kg=3.0, position_b_m=[0.0, 0.0, 0.2], axis_b=[1.0, 0.0, 0.0],
                         frequency_hz=0.2, damping_ratio=0.01, initial_displacement_m=0.02),
             SloshConfig(name="pendulum", model="pendulum", mass_kg=2.0, position_b_m=[0.0, 0.1, 0.2],
                         axis_b=[0.0, 0.0, -1.0], length_m=0.15, damping_n_s_m=0.05)]
    classes: list = []
    real = native_modules.of
    monkeypatch.setattr(native_modules, "of", lambda python: classes.append(python) or real(python))
    _effectors, logger = slosh.build(sim, "task", "body", SimpleNamespace(slosh=modes), body)
    loggers = [logger, classes[0]()]
    for module in (loggers[1], *recorders):
        sim.AddModelToTask("task", module, disturbance_recorder.PRIORITY)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(20.0))
    sim.ExecuteSimulation()
    for source in ("aero", "srp", "gravity_gradient", "magnetic"):
        _same(*(one.torqueLog[source] for one in recorders), 1e-13, source)
    assert np.any(recorders[0].torqueLog["aero"]) and np.any(recorders[0].forceLog["aero"])
    _same(*(one.forceLog["aero"] for one in recorders), 0.0, "force")
    _same(*(one.fieldLog for one in recorders), 1e-13, "field")
    for mode in modes:
        ours, theirs = (one.values[mode.name] for one in loggers)
        assert np.any(ours)
        _same(ours, theirs, 0.0, mode.name)
    _same(*(one.tLog for one in loggers), 0.0, "tLog")


def _boulder() -> polyhedron.Polyhedron:
    """An irregular body with 8 corners and 12 triangles."""
    rng = np.random.default_rng(1)
    corners = np.array([[x, y, z] for x in (-1.0, 1.0) for y in (-1.0, 1.0) for z in (-1.0, 1.0)])
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    triangles = [t for a, b, c, d in faces for t in ((a, b, c), (a, c, d))]
    return polyhedron.Polyhedron(corners * [9e3, 5e3, 4e3] * rng.uniform(0.8, 1.2, (8, 3)), np.array(triangles))


@pytest.mark.parametrize("ideal", [True, False])
@pytest.mark.parametrize("noise", [0.0, 1.0])
def test_the_landmark_filter_finds_the_state_of_the_python_version(ideal, noise):
    """The camera's inputs, and the filter's estimates, sigmas and residuals over 60 images on a path past a body, with
    images that have no landmark."""
    shape = _boulder()
    config = LandmarkNavigationConfig(landmark_count=9, camera_mrp_cb=[0.1, 0.0, -0.2], pixel_noise_px=noise, seed=4)
    points, _normals = landmarks.place_landmarks(shape, config.landmark_count, config.seed)
    body = SimpleNamespace(gm_m3_s2=4.46e5, spin_rad_s=3.3e-4)  # [m^3/s^2], [rad/s]
    start = np.array([3.0e4, 4e3, -2e3]), np.array([0.4, 3.0, 1.0])  # [m], [m/s]
    states, sun, planet = messaging.SCStatesMsg(), messaging.SpicePlanetStateMsg(), messaging.SpicePlanetStateMsg()
    seen = [messaging.LandmarkMsg() for _ in points]
    both = []
    for of in (native_modules.of, lambda python: python):
        inputs = of(landmark_navigation.LandmarkCameraInputs)("inputs", config, ideal)
        inputs.scStateInMsg.subscribeTo(states)
        inputs.sunStateInMsg.subscribeTo(sun)
        inputs.bodyStateInMsg.subscribeTo(planet)
        module = of(landmark_navigation.LandmarkNavigationFilter)("filter", config, body, shape, points, *start)
        module.attitudeInMsg.subscribeTo(inputs.scStateOutMsg)
        module.bodyStateInMsg.subscribeTo(planet)
        for message in seen:
            module.addLandmark(message)
        inputs.Reset(0)
        module.Reset(0)
        both.append((inputs, module))
    rng = np.random.default_rng(6)
    sun.write(_payload("SpicePlanetState", PositionVector=[2e11, 1e10, 3e10]), 0)
    interval = 95_000_000_000  # [ns] more than one step of the propagation
    for image in range(60):
        nanos = image * interval
        t = nanos * 1e-9
        r, v = start[0] + start[1] * t, start[1]
        turn = landmarks.rotation_z(body.spin_rad_s * t)
        planet.write(_payload("SpicePlanetState", J20002Pfix=turn), nanos)
        states.write(_payload("SCStates", r_BN_N=r, v_BN_N=v, sigma_BN=rng.uniform(-0.3, 0.3, 3)), nanos)
        for inputs, _module in both:
            inputs.UpdateState(nanos)
        camera = rbk.MRP2C(np.array(config.camera_mrp_cb)) @ rbk.MRP2C(np.array(both[1][0].scStateOutMsg.read().sigma_BN))
        pixels, _d = landmarks.project(points, r, turn, camera, 900.0)
        for index, message in enumerate(seen):
            visible = image % 7 != 3 and bool(rng.integers(2))
            message.write(_payload("Landmark", isVisible=int(visible), pL=[int(p) for p in np.clip(pixels[index], -1e6, 1e6)]),
                          nanos)
        for _inputs, module in both:
            module.UpdateState(nanos)
    (inputs, module), (their_inputs, theirs) = both
    for name in ("tLog", "truthPositionLog", "truthVelocityLog"):
        _same(getattr(inputs, name), getattr(their_inputs, name), 0.0, name)
    for message, fields in (("ephemerisOutMsg", ("r_BdyZero_N", "sigma_BN", "timeTag")),
                            ("scStateOutMsg", ("r_BN_N", "v_BN_N", "sigma_BN"))):
        for one in fields:
            _same(getattr(getattr(inputs, message).read(), one), getattr(getattr(their_inputs, message).read(), one),
                  1e-13, one)
    for name in ("tLog", "seenLog"):
        _same(getattr(module, name), getattr(theirs, name), 0.0, name)
    for name in ("estimateLog", "sigmaLog", "residualLog"):
        ours, reference = np.asarray(getattr(module, name)), np.asarray(getattr(theirs, name))
        for column in range(ours.reshape(len(ours), -1).shape[1]):
            _same(ours.reshape(len(ours), -1)[:, column], reference.reshape(len(ours), -1)[:, column], 1e-8, name)
    assert np.isnan(theirs.residualLog).sum() >= 8
