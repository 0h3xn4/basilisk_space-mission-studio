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

import numpy as np
import pytest

if not os.environ.get("SMS_STEP_MODULES_LIBRARY"):
    pytest.skip("SMS_STEP_MODULES_LIBRARY names no build of cpp/step_modules", allow_module_level=True)

from Basilisk.architecture import messaging, sysModel  # noqa: E402
from Basilisk.utilities import SimulationBaseClass  # noqa: E402

from spacemissionstudio.engine import (  # noqa: E402
    approach,
    arms,
    docking,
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
           *approach._classes())
# These call Python for an event that changes another module (decision STEP-7), and for no step.
_WITH_EVENTS = {"DockingControl": docking._control_class(), "HingedMovePlan": arms._plan_class(True),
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


@pytest.mark.parametrize("module", _PUBLIC, ids=lambda module: module.__name__)
def test_no_step_runs_python(module):
    """The app's class takes ``UpdateState`` and ``Reset`` from the extension: SWIG calls the C++ code, and Basilisk's
    own process calls it without Python."""
    native = getattr(step_modules.extension(), module.__name__.removesuffix("Module"))
    for name in ("UpdateState", "Reset"):
        assert getattr(module, name) is getattr(native, name)
    assert not hasattr(native, "__disown__"), "a class that Python can overrule in a step (a SWIG director)"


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
