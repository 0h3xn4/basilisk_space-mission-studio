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
"""The modules of each step in C++ (cpp/step_modules, decision STEP-1) give
the numbers of the Python ones that they replace, and no step runs Python.

NumPy takes another routine on another processor, and its last digit with it;
the C++ code has one. So values may differ by a few units of the last place,
and by none on a processor with AVX-512.

The workflow "SpaceMissionStudio C++" runs this with the extension built, on
Linux and on Windows, and names it in SMS_STEP_MODULES_LIBRARY."""

from __future__ import annotations

import os
import pickle
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

if not os.environ.get("SMS_STEP_MODULES_LIBRARY"):
    pytest.skip("SMS_STEP_MODULES_LIBRARY names no build of cpp/step_modules", allow_module_level=True)

from Basilisk.architecture import messaging, sysModel  # noqa: E402
from Basilisk.utilities import SimulationBaseClass  # noqa: E402

from spacemissionstudio import api  # noqa: E402
from spacemissionstudio.engine import (  # noqa: E402
    approach,
    arms,
    array_drive,
    data_handling,
    docking,
    fsw,
    geodetic_access,
    geodetic_atmosphere,
    joint_loads,
    mid_step,
    planet_rotation,
    step_modules,
)

_TOLERANCE = 2e-14  # of the largest number of the same vector
_MODULES = {
    "MidStepPlanetOrientation": planet_rotation._PythonPlanetOrientation,
    "RenamedPlanetState": planet_rotation._PythonRenamedPlanet,
    "MidStepState": mid_step._PythonMidStep,
    "GeodeticProxy": geodetic_atmosphere._PythonProxy,
    "GeodeticAccess": geodetic_access._PythonAccess,
}
_PUBLIC = (planet_rotation.MidStepPlanetOrientation, planet_rotation.RenamedPlanetState, mid_step.MidStepState,
           geodetic_atmosphere.GeodeticProxy, geodetic_access.GeodeticAccess, joint_loads._module_class(),
           *approach._classes(), array_drive._classes()[1])
# These call Python for an event that changes another module (decision STEP-7), and for no step.
_WITH_EVENTS = {"CommsPointing": fsw._CommsPointingArbitrator, "DataLedger": data_handling._DataLedger,
                "LinkGate": data_handling._DownlinkGate, "DockingControl": docking._control_class(), "HingedMovePlan": arms._plan_class(True),
                "SlidingMovePlan": arms._plan_class(False)}


@pytest.fixture(scope="module", autouse=True)
def _loaded():
    """A build that cannot be loaded fails here, not as a skip."""
    assert step_modules.extension() is not None


def _pair(name: str, settings: dict, inputs: dict):
    """The module in C++ and in Python with the same settings and messages. What a message returns lives as long as
    its module, so keep them."""
    both = getattr(step_modules.extension(), name)(), _MODULES[name]()
    for made in both:
        for key, value in settings.items():
            if key.startswith("set"):
                getattr(made, key)(*value)
            else:
                setattr(made, key, value)
        for key, message in inputs.items():
            getattr(made, key).subscribeTo(message)
    return both


def _same(ours, theirs) -> None:
    """Every field of two payloads."""
    names = [name for name in dir(theirs) if not name.startswith("_") and name not in ("this", "thisown")
             and not callable(getattr(theirs, name))]
    assert names
    for name in names:
        a, b = getattr(ours, name), getattr(theirs, name)
        if isinstance(b, str):
            assert a == b, name
        else:
            largest = float(np.max(np.abs(b), initial=0.0))
            np.testing.assert_allclose(a, b, rtol=0.0, atol=_TOLERANCE * largest, err_msg=name)


def _turned(rng) -> np.ndarray:
    matrix, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    return matrix * np.sign(np.linalg.det(matrix))


def _planet(rng, case: int):
    """A planet that turns, stands still (every 7th case) or has no orientation (every 25th)."""
    dcm, rate = _turned(rng), rng.normal(size=3) * 1e-4 * (case % 7 > 0)  # [-], [rad/s]
    skew = np.array([[0, -rate[2], rate[1]], [rate[2], 0, -rate[0]], [-rate[1], rate[0], 0]])
    payload = messaging.SpicePlanetStateMsgPayload()
    payload.J20002Pfix, payload.J20002Pfix_dot = dcm.tolist(), (-skew @ dcm).tolist()
    if case % 25 == 0:
        payload.J20002Pfix = payload.J20002Pfix_dot = np.zeros((3, 3)).tolist()
    payload.PositionVector = (rng.normal(size=3) * 1e8 * (case % 2)).tolist()  # [m]
    payload.VelocityVector = rng.normal(size=3).tolist()  # [m/s]
    payload.PlanetName, payload.computeOrient, payload.J2000Current = "earth", 1, 1.5 * case
    return messaging.SpicePlanetStateMsg().write(payload)


def _spacecraft(rng, case: int):
    """A state on any orbit, with every other field set too."""
    payload = messaging.SCStatesMsgPayload()
    r = rng.normal(size=3)
    payload.r_BN_N = (r * rng.uniform(6.5e6, 5e7) / np.linalg.norm(r)).tolist()  # [m]
    payload.v_BN_N = (rng.normal(size=3) * rng.uniform(100, 9000)).tolist()  # [m/s]
    for name in ("r_CN_N", "v_CN_N", "sigma_BN", "omega_BN_B", "omegaDot_BN_B", "TotalAccumDVBdy",
                 "TotalAccumDV_BN_B", "TotalAccumDV_CN_N", "nonConservativeAccelpntB_B"):
        setattr(payload, name, rng.normal(size=3).tolist())
    payload.MRPSwitchCount = case % 5
    return messaging.SCStatesMsg().write(payload)


@pytest.mark.parametrize("case", range(100))
def test_each_module_gives_the_numbers_of_its_python_version(case):
    """Random states, at the start of a run and later, with each setting in use."""
    rng = np.random.default_rng(case)
    now = 0 if case % 10 == 0 else 5  # [ns]
    step_s = float(rng.choice([1.0, 10.0, 60.0, 1800.0]))
    planet, spacecraft = _planet(rng, case), _spacecraft(rng, case)
    orientation = {"shift_s": -0.5 * step_s, "exact": bool(case % 2)}
    if case % 3 == 0:
        orientation["setFrameTurn"] = (_turned(rng).tolist(),)
    for name, settings, inputs, output in (
            ("MidStepPlanetOrientation", orientation, {"planetInMsg": planet}, "planetOutMsg"),
            ("RenamedPlanetState", {"planetName": "custom"}, {"planetInMsg": planet}, "planetOutMsg"),
            ("MidStepState", {"shift_s": 0.5 * step_s, "mu_m3_s2": 3.986004418e14, "shift_at_start": bool(case % 2)},
             {"scStateInMsg": spacecraft}, "scStateOutMsg"),
            ("GeodeticProxy", {"sphere_radius_m": 6378136.6}, {"scStateInMsg": spacecraft, "planetInMsg": planet},
             "scStateOutMsg")):
        both = _pair(name, settings, inputs)
        for module in both:
            module.UpdateState(now)
        _same(*(getattr(module, output).read() for module in both))


@pytest.mark.parametrize("case", range(30))
def test_the_access_of_each_spacecraft_is_that_of_the_python_version(case):
    """Three spacecraft, with one of them at the station itself in every 9th case."""
    rng = np.random.default_rng(case)
    messages = []
    for number in range(3):
        payload = messaging.AccessMsgPayload()
        payload.r_BL_L = (rng.normal(size=3) * 1e6 * (case % 9 > 0 or number > 0)).tolist()  # [m]
        payload.slantRange, payload.elevation, payload.hasAccess = float(case % 11), 0.3, 1  # [m], [rad], [-]
        messages.append(messaging.AccessMsg().write(payload))
    both = _pair("GeodeticAccess", {"minimumElevation": 0.1, "setLatitudes": (0.7, 0.703), "setCount": (3,)}, {})
    for module in both:
        for number, message in enumerate(messages):
            module.accessInMsgs[number].subscribeTo(message)
        module.UpdateState(case)
    for number in range(3):
        _same(*(module.accessOutMsgs[number].read() for module in both))


class _PythonGate(data_handling._GateSettings, data_handling._PythonGate):
    """The app's link gate without the extension."""


class _PythonLedger(data_handling._LedgerSettings, data_handling._PythonLedger):
    """The app's data ledger without the extension."""


class _Sink:
    nodePowerOut = 0.0  # [W]


class _Decisions(list):
    def record(self, *decision):
        self.append(decision)


def _close(ours, theirs, what: str) -> None:
    """Two logs: the last digits of NumPy's logarithm and arc cosine depend on the processor too."""
    ours, theirs = np.array(ours, dtype=float), np.array(theirs, dtype=float)
    largest = float(np.nanmax(np.abs(theirs), initial=0.0))
    np.testing.assert_allclose(ours, theirs, rtol=0.0, atol=1e-13 * largest, err_msg=what)


def _link(pattern: str):
    link = api.load(api.template("26_earth_observation_data_downlink")).spacecraft[0].rf_link
    link.antenna_pattern, link.antenna_beamwidth_deg = pattern.removesuffix("-beam"), None
    if pattern == "fixed-beam":
        link.antenna_beamwidth_deg = 20.0
    elif pattern == "table":
        link.antenna_gain_table = [[0.0, 9.0], [30.0, 6.0], [90.0, -3.0], [180.0, -10.0]]
    return link


@pytest.mark.parametrize("latitudes", [None, (0.7, 0.703)], ids=["geocentric", "geodetic"])
@pytest.mark.parametrize("loss", ["none", "table", "plugin"])
@pytest.mark.parametrize("pattern", ["fixed", "fixed-beam", "cosine", "table"])
def test_the_link_gate_is_that_of_the_python_version(pattern, loss, latitudes, monkeypatch):
    """Two stations that come and go, each pattern and each loss, with the decisions of a debug run."""
    link, scenario = _link(pattern), None
    if loss == "table":
        link = data_handling.link_budget.EffectiveLink(
            **{key: getattr(link, key) for key in type(link).__dataclass_fields__},
            path_table=SimpleNamespace(name="rain", rows=[(5.0, 4.0), (20.0, 2.0), (90.0, 0.5)]))
    elif loss == "plugin":
        scenario = api.load(api.template("26_earth_observation_data_downlink"))
        monkeypatch.setattr(data_handling.link_budget, "atmospheric_model",
                            lambda scenario=None: "a plugin" if scenario else "none")
        monkeypatch.setattr(data_handling.link_budget, "atmospheric_loss_function",
                            lambda link, scenario=None: (lambda deg: 1.0 + 0.01 * deg) if scenario else None)
    stations = api.load(api.template("26_earth_observation_data_downlink")).ground_stations[:1] * 2
    both, messages = [], []
    for kind in (data_handling._DownlinkGate, _PythonGate):
        both.append(kind(link, stations, np.array([0.0, 0.6, 0.8]), 0.0, scenario, latitudes and [latitudes, None]))
        both[-1].decisionLog = _Decisions()
    assert isinstance(both[0], step_modules.extension().LinkGate)
    state = messaging.SCStatesMsg()
    access, ground = ([kind() for _ in stations] for kind in (messaging.AccessMsg, messaging.GroundStateMsg))
    for gate in both:
        gate.scStateInMsg.subscribeTo(state)
        for index in range(2):
            gate.accessInMsgs[index].subscribeTo(access[index])
            gate.groundStateInMsgs[index].subscribeTo(ground[index])
    rng = np.random.default_rng(1)
    for step in range(200):
        messages.append(_spacecraft(rng, step))
        craft = messages[-1].read()
        craft.sigma_BN = (rng.normal(size=3) * 0.3).tolist()
        state.write(craft)
        for index in range(2):
            seen = messaging.AccessMsgPayload()
            seen.hasAccess, seen.slantRange = int(rng.random() < 0.7), float(10.0 ** rng.uniform(1, 9))  # [-], [m]
            seen.elevation, seen.azimuth = float(rng.uniform(0.0, 1.5)), 0.3  # [rad]
            seen.r_BL_L = rng.normal(size=3).tolist()  # [m]
            access[index].write(seen)
            place = messaging.GroundStateMsgPayload()
            place.r_LN_N = (rng.normal(size=3) * 4e6).tolist()  # [m]
            ground[index].write(place)
        for gate in both:
            gate.UpdateState(step * 10**9)
        for index in range(2):
            _same(*(gate.accessOutMsgs[index].read() for gate in both))
    ours, theirs = both
    _close(ours.tLog, theirs.tLog, "tLog")
    for index in range(2):
        assert 0 < sum(theirs.linkClosedLog[index]) < 200, "the test needs a link that closes and one that does not"
        for log in ("marginDbLog", "offBoresightDegLog", "linkClosedLog"):
            _close(getattr(ours, log)[index], getattr(theirs, log)[index], log)
    assert len(theirs.decisionLog) > 10
    assert [(d[0], d[1], d[2]) for d in ours.decisionLog] == [(d[0], d[1], d[2]) for d in theirs.decisionLog]


def test_the_data_ledger_is_that_of_the_python_version():
    """A memory that fills and empties, with an instrument that a plan switches."""
    config = api.load(api.template("26_earth_observation_data_downlink")).spacecraft[0].data_handling
    config.instruments = (config.instruments * 2)[:2]
    both, sinks = [], (_Sink(), _Sink())
    capacity = 10 * int(config.instruments[0].data_rate_bps)  # [bit]
    for kind, sink in zip((data_handling._DataLedger, _PythonLedger), sinks):
        both.append(kind(config, capacity, 5, sink, 12.0, 3.0))
        both[-1].decisionLog = _Decisions()
    assert isinstance(both[0], step_modules.extension().DataLedger)
    storage, sender, switched = messaging.DataStorageStatusMsg(), messaging.DataNodeUsageMsg(), messaging.DataNodeUsageMsg()
    for ledger in both:
        ledger.storageInMsg.subscribeTo(storage)
        ledger.transmitterInMsg.subscribeTo(sender)
        ledger.switchedInMsgs[1].subscribeTo(switched)
        ledger.Reset(0)
    rng = np.random.default_rng(2)
    for step in range(300):
        level, node, sent = (messaging.DataStorageStatusMsgPayload(), messaging.DataNodeUsageMsgPayload(),
                             messaging.DataNodeUsageMsgPayload())
        level.storageLevel = float(round(rng.uniform(0.0, capacity)))  # [bit]
        node.baudRate = float(rng.integers(0, 2)) * 1e6 / 3.0  # [bit/s]
        sent.baudRate = -float(step // 20 % 2)  # [bit/s]
        storage.write(level), switched.write(node), sender.write(sent)
        for ledger in both:
            ledger.UpdateState(step * 10**9)
        assert sinks[0].nodePowerOut == sinks[1].nodePowerOut == -12.0 * (step // 20 % 2)
    ours, theirs = both
    assert theirs.lostLog[-1] > 0.0 and theirs.downlinkedLog[-1] > 0.0
    for log in ("tLog", "downlinkRateLog", "downlinkedLog", "lostLog", "generatedLog"):
        assert list(getattr(ours, log)) == list(getattr(theirs, log)), log
    assert len(theirs.decisionLog) > 20 and list(ours.decisionLog) == list(theirs.decisionLog)


def test_the_contact_pointing_is_that_of_the_python_version():
    """The guidance in use, its error and the transmitter's power."""
    both = [fsw._CommsPointingArbitrator("comms", 9.0),
            fsw._PythonCommsPointing()]
    sink, both[0].commsPowerSink = _Sink(), _Sink()
    in_python = both[1]
    in_python.transmit, in_python.drivesPower = lambda on: setattr(sink, "nodePowerOut", -9.0 if on else 0.0), True
    access, sun, station = messaging.AccessMsg(), messaging.AttGuidMsg(), messaging.AttGuidMsg()
    for module in both:
        module.accessInMsg.subscribeTo(access)
        module.sunGuidInMsg.subscribeTo(sun)
        module.commsGuidInMsg.subscribeTo(station)
    rng = np.random.default_rng(3)
    for step in range(100):
        seen = messaging.AccessMsgPayload()
        seen.hasAccess = step // 7 % 2
        access.write(seen)
        for message in (sun, station):
            guidance = messaging.AttGuidMsgPayload()
            guidance.sigma_BR, guidance.omega_BR_B = rng.normal(size=3).tolist(), rng.normal(size=3).tolist()
            message.write(guidance)
        for module in both:
            module.UpdateState(step * 10**9)
        _same(*(module.attGuidOutMsg.read() for module in both))
        assert both[0].commsPowerSink.nodePowerOut == sink.nodePowerOut == -9.0 * (step // 7 % 2)
        assert both[0].activeComms is both[1].activeComms
    assert list(both[0].modeLog) == in_python.modes()
    _close(both[0].pointingErrorDegLog, in_python.errors(), "error")


@pytest.mark.parametrize("kind", ["one axis", "end stops", "two axes", "two axes and end stops"])
def test_the_drive_of_an_array_is_that_of_the_python_version(kind):
    """Steps of several lengths with the spacecraft in any attitude, the Sun along the axis once, and a panel that
    flexes."""
    rng = np.random.default_rng(len(kind))
    axes = _turned(rng)
    python = array_drive._classes()[0]
    both = step_modules.extension().SolarArrayDrive(), python()
    spacecraft, sun, angle, panel = (messaging.SCStatesMsg(), messaging.SpicePlanetStateMsg(),
                                     messaging.HingedRigidBodyMsg(), messaging.SCStatesMsg())
    for made in both:
        made.setAxes(axes[0].tolist(), axes[1].tolist())
        made.maxRateRadS, made.elevationLimitRad, made.elevationInitRad = 0.02, 0.6, 0.1
        made.setRules(array_drive.ANGLE_GAIN_PER_S, array_drive.ALONG_AXIS_RAD)
        made.twoAxis, made.logInterval = "two" in kind, 0.0
        if "stops" in kind:
            made.setStops(-1.0, 1.5)
        for name, message in (("scStateInMsg", spacecraft), ("sunInMsg", sun), ("angleInMsg", angle),
                              ("panelStateInMsg", panel)):
            getattr(made, name).subscribeTo(message)
        made.Reset(0)
    now, theta = 0, 0.3  # [ns], [rad]
    for step in range(300):
        state, other = messaging.SCStatesMsgPayload(), messaging.SCStatesMsgPayload()
        state.r_BN_N = (rng.normal(size=3) * 7e6).tolist()  # [m]
        state.sigma_BN = [0.0, 0.0, 0.0] if step == 50 else rng.normal(size=3).tolist()
        other.sigma_BN = rng.normal(size=3).tolist()
        toward = axes[0] if step == 50 else rng.normal(size=3)
        far = messaging.SpicePlanetStateMsgPayload()
        far.PositionVector = (toward * 1.5e11).tolist()  # [m]
        turned = messaging.HingedRigidBodyMsgPayload()
        turned.theta = theta = theta + float(rng.normal()) * 2.0
        for message, payload in ((spacecraft, state), (panel, other), (sun, far), (angle, turned)):
            message.write(payload)
        for made in both:
            made.UpdateState(now)
        for name in ("refOutMsg", "elevationRefOutMsg"):
            ours, theirs = (getattr(made, name).read() for made in both)
            assert ours.theta == pytest.approx(theirs.theta, abs=1e-14)  # [rad]
            assert ours.thetaDot == pytest.approx(theirs.thetaDot, abs=1e-14)  # [rad/s]
        now += int(rng.choice([1e8, 1e9, 1e10]))
    assert np.flatnonzero(np.isnan(both[0].targets())).tolist() == [50]
    for name in ("recordTimes", "targets", "commands", "sunAngles"):
        _close(getattr(both[0], name)(), getattr(both[1], name)(), name)


@pytest.mark.parametrize("module", _PUBLIC, ids=lambda module: module.__name__)
def test_no_step_runs_python(module):
    """The app's class takes ``UpdateState`` and ``Reset`` from the extension: SWIG calls the C++ code, and Basilisk's
    own process calls it without Python."""
    native = getattr(step_modules.extension(), module.__name__.removesuffix("Module"))
    for name in ("UpdateState", "Reset"):
        assert getattr(module, name) is getattr(native, name)
    assert not hasattr(native, "__disown__"), "a class that Python can overrule in a step (a SWIG director)"


_INPUTS = {"CommsPointing": (("accessInMsg", "AccessMsg", "AccessMsgPayload"),
                             ("sunGuidInMsg", "AttGuidMsg", "AttGuidMsgPayload"),
                             ("commsGuidInMsg", "AttGuidMsg", "AttGuidMsgPayload")),
           "DataLedger": (("storageInMsg", "DataStorageStatusMsg", "DataStorageStatusMsgPayload"),)}


@pytest.mark.parametrize("name", _WITH_EVENTS)
def test_a_module_with_events_runs_no_python_in_a_step(name):
    """Basilisk's process takes the step from the C++ code, even where a Python class has one of the same name."""
    calls = []

    class Overruled(getattr(step_modules.extension(), name)):
        def UpdateState(self, CurrentSimNanos):
            calls.append(CurrentSimNanos)

        def Reset(self, CurrentSimNanos):
            calls.append(CurrentSimNanos)

    module = Overruled()
    if name == "DockingControl":
        module.startsDocked = True  # so it reads no spacecraft
    kept = []
    for reader, message, payload in _INPUTS.get(name, ()):
        kept.append(getattr(messaging, message)().write(getattr(messaging, payload)()))
        getattr(module, reader).subscribeTo(kept[-1])
    simulation = SimulationBaseClass.SimBaseClass()
    simulation.CreateNewProcess("process").addTask(simulation.CreateNewTask("task", 10))
    simulation.AddModelToTask("task", module)
    simulation.InitializeSimulation()
    simulation.ConfigureStopTime(100)
    simulation.ExecuteSimulation()
    assert calls == []
    assert "UpdateState" not in vars(_WITH_EVENTS[name])


def test_every_module_of_a_run_has_a_number_of_its_own():
    """An extension counts its modules from 1 again. The app takes the numbers from Basilisk's own count, because a
    message names its author by the number."""
    first = sysModel.SysModel().moduleID
    ours = [planet_rotation.RenamedPlanetState("a", "custom").moduleID, mid_step.MidStepState("b", 10.0, 4e14).moduleID]
    assert ours == [first + 1, first + 2]
    assert sysModel.SysModel().moduleID == first + 3


def test_a_monte_carlo_draws_no_seed_for_the_state_in_the_middle_of_a_step():
    """Basilisk's Monte Carlo draws a seed for each module that has ``RNGSeed``; one more would change the others."""
    assert not hasattr(mid_step.MidStepState("state", 10.0, 4e14), "RNGSeed")


_RUN = """
import pickle, sys
from spacemissionstudio import api
from spacemissionstudio.engine import step_modules
scenario = api.load(api.template(sys.argv[1]))
scenario.sim_settings.duration_days = float(sys.argv[3])
result = api.run(scenario)
series = {name: (one.time_s, one.data) for name, one in result.series.items()}
with open(sys.argv[2], "wb") as file:
    pickle.dump((step_modules.extension() is not None, series), file)
"""


@pytest.mark.parametrize("template, days, part", [
    ("05_formation_flying_phasing", 0.02, 1e-9), ("19_sun_pointing_comms_link", 0.02, 1e-9),
    # Its arm, the approach, the capture and the release: the springs of the joints make a rounding error grow.
    ("26_earth_observation_data_downlink", 0.02, 1e-3),  # its magnetic rods too
    ("53_robotic_arm_catches_a_satellite", 0.025, 1e-5),
    ("54_separation_and_solar_array_deployment", 0.02, 1e-9)])
def test_a_run_gives_the_same_results(template, days, part, tmp_path):
    """A whole run with the modules and one without them, each in a process of its own: equal but for rounding, here
    as a part of the largest value of an output."""
    found = []
    for name, library in (("cpp", os.environ["SMS_STEP_MODULES_LIBRARY"]), ("python", "none")):
        out = tmp_path / f"{name}.pickle"
        subprocess.run([sys.executable, "-c", _RUN, template, str(out), str(days)], check=True, timeout=600,
                       env={**os.environ, "SMS_STEP_MODULES_LIBRARY": library})
        found.append(pickle.loads(Path(out).read_bytes()))
    (with_cpp, ours), (with_python, theirs) = found
    assert with_cpp and not with_python
    assert sorted(ours) == sorted(theirs)
    for name, (time_s, data) in theirs.items():
        np.testing.assert_array_equal(ours[name][0], time_s, err_msg=name)
        if np.asarray(data).dtype.kind == "f":
            largest = float(np.nanmax(np.abs(data), initial=0.0))
            np.testing.assert_allclose(ours[name][1], data, rtol=0.0, atol=part * largest, err_msg=name)
        else:
            np.testing.assert_array_equal(ours[name][1], data, err_msg=name)
