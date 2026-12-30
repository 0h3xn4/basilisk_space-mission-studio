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
"""The orbit controllers in C++ (cpp/step_modules, decision STEP-8) fly what
the Python ones fly: station keeping, phasing, formations, the slot of a
geostationary satellite, a libration orbit, constant thrust and finite burns.

Each case is a whole run in a process of its own, once with the extension and
once with "none". Results and the decisions of a debug run are compared. The
cases take the ways that the examples do not: the shortest pulse, an empty
tank, a new target and each control law.

The workflow "SpaceMissionStudio C++" runs this with the extension built, on
Linux and on Windows, and names it in SMS_STEP_MODULES_LIBRARY."""

from __future__ import annotations

import json
import os
import pickle
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

if not os.environ.get("SMS_STEP_MODULES_LIBRARY"):
    pytest.skip("SMS_STEP_MODULES_LIBRARY names no build of cpp/step_modules", allow_module_level=True)

from spacemissionstudio import api  # noqa: E402
from spacemissionstudio.engine import finite_burn_controller, native_orbit_control  # noqa: E402

_KEEPING = "18_leo_station_keeping"
_PHASING = "05_formation_flying_phasing"
_LAW = "24_formation_mean_element_control"
_ROE = "29_roe_formation_helix"
_SLOT = "03_geo_station_keeping"
_THRUST = "40_continuous_low_thrust"
_LIBRATION = "50_sun_earth_l2_halo_orbit"
_TARGETS = {"target_separation_km": [55.0, 40.0], "reconfiguration_interval_days": 2.0,
            "correction_window_days": 0.5, "max_drift_days": 1.0}
_BURN = {"spacecraft": "ep-sat", "delta_v_m_s": [20.0, 5.0, 0.0], "frame": "vnb", "burn": "finite", "thrust_n": 20.0,
         "isp_s": 300.0}
_COAST = {"kind": "propagate", "label": "coast", "params": {"stop_condition": "duration", "duration_days": 0.02}}

# name: (template, days, {number of the spacecraft: {section: changes}}, Mission Sequence, the part of an output's
# largest value that may differ)
_CASES = {
    "keeping-pulses": (_KEEPING, 1.0, {0: {"station_keeping": {"deadband_km": 0.05, "min_on_time_s": 60.0}}}, None,
                       1e-9),
    "keeping-eccentricity-neutral": (_KEEPING, 1.0, {0: {"station_keeping": {
        "deadband_km": 0.05, "min_on_time_s": 60.0, "eccentricity_neutral_burns": True}}}, None, 1e-9),
    "keeping-empty-tank": (_KEEPING, 1.0, {0: {"station_keeping": {"deadband_km": 0.02, "propellant_kg": 0.002}}},
                           None, 1e-9),
    "phasing-targets": (_PHASING, 4.0, {1: {"phasing_keeping": _TARGETS}}, None, 1e-9),
    "phasing-pulses": (_PHASING, 4.0, {1: {"phasing_keeping": _TARGETS, "station_keeping": {
        "min_on_time_s": 30.0, "eccentricity_neutral_burns": True}}}, None, 1e-9),
    "phasing-empty-tank": (_PHASING, 4.0, {1: {"phasing_keeping": _TARGETS, "station_keeping": {
        "propellant_kg": 0.002}}}, None, 1e-9),
    "mean-elements": (_LAW, 1.0, {1: {"station_keeping": {"min_on_time_s": 20.0}, "phasing_keeping": {
        "target_separation_km": [50.0, 51.0], "reconfiguration_interval_days": 0.5}}}, None, 1e-9),
    "hill": (_LAW, 1.0, {1: {"phasing_keeping": {
        "control_law": "hill_pd", "target_separation_km": [50.0, 51.0], "reconfiguration_interval_days": 0.5}}},
        None, 1e-9),
    "roe-impulses": (_ROE, 2.0, {1: {"station_keeping": {"min_on_time_s": 10.0}}}, None, 1e-5),
    # Basilisk's law answers a rounding error with a jump of millimetres: the Python controller differs as much
    # between two processors. So this case has a wide limit and only the first firings.
    "roe-continuous": (_ROE, 0.016, {1: {"roe_formation": {"control_law": "continuous"}}}, None, 0.2),
    "slot": (_SLOT, 6.0, {0: {"geo_station_keeping": {"longitude_deadband_deg": 0.005, "inclination_max_deg": 0.005,
                                                     "propellant_kg": 0.02}}}, None, 1e-6),
    "libration": (_LIBRATION, 30.0, {0: {"libration_station_keeping": {
        "thrust_n": 0.5, "isp_s": 220.0, "propellant_kg": 5.0, "maneuver_interval_days": 5.0}}}, None, 1e-6),
    "thrust-in-the-orbit-frame": (_THRUST, 0.5, {0: {"constant_thrust": {
        "frame": "RTN", "direction": [0.0, 0.6, 0.8], "propellant_kg": 0.001}}}, None, 1e-9),
    "finite-burns": (_THRUST, 0.1, {0: {"constant_thrust": None}}, [
        _COAST, {"kind": "maneuver", "label": "one", "params": _BURN}, _COAST,
        {"kind": "maneuver", "label": "two", "params": {**_BURN, "steering": "frame"}}, _COAST], 1e-9),
    "overridden-law": (_LAW, 0.05, {}, None, 1e-9),
    "overridden-roe": (_ROE, 0.05, {}, None, 1e-5),
}
# Value overrides of numbers that the C++ controllers keep under another name or in another module.
_OVERRIDES = {
    "overridden-law": {"follower-1FormationControl.thruster.pulseLeftS": 60.0,
                       "follower-1FormationControl.separationSchedule.targetsRad": [0.0073],
                       "follower-1FormationControl.altitudeControllerB.thrustN": 0.08},
    "overridden-roe": {"follower-1RoeFormation.config.target_refresh_s": 300.0, "follower-1RoeFormation.dryMass": 120.0,
                       "follower-1RoeFormation.config.tolerance_m": [1.0, 5.0, 2.0, 2.0]},
}

_RUN = """
import pickle, sys
from spacemissionstudio import api
from spacemissionstudio.engine import step_modules
from spacemissionstudio.engine.mission_engine import MissionEngine
from spacemissionstudio.engine.run_control import DebugSession
from spacemissionstudio.engine.service import SimulationService
scenario = api.load(sys.argv[1])
service = SimulationService(scenario)
service.debug = DebugSession(stop_at_start=False)
result = MissionEngine(scenario, service=service).run()[0] if scenario.mission_sequence else service.run()
series = {name: (one.time_s, one.data) for name, one in result.series.items()}
decisions = [(one.t_s, one.controller, one.rule, one.outcome, one.values)
             for log in service.debug.decision_logs for one in log.decisions]
with open(sys.argv[2], "wb") as file:
    pickle.dump((step_modules.extension() is not None, series, decisions), file)
"""


def _scenario(folder: Path, name: str) -> Path:
    template, days, changes, sequence, _part = _CASES[name]
    data = json.loads(Path(api.template(template)).read_text(encoding="utf-8"))
    data["sim_settings"]["duration_days"] = days
    for number, sections in changes.items():
        for section, values in sections.items():
            before = data["spacecraft"][number].get(section) or {}
            data["spacecraft"][number][section] = None if values is None else {**before, **values}
    if sequence is not None:
        data["mission_sequence"] = sequence
    data["overrides"] = [{"kind": "value", "target": target, "reason": "a test", "value": value}
                         for target, value in _OVERRIDES.get(name, {}).items()]
    path = folder / "scenario.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _same_decisions(ours: list, theirs: list) -> None:
    assert [one[:4] for one in ours] == [one[:4] for one in theirs]
    for (*_, our_values), (*_, their_values) in zip(ours, theirs, strict=True):
        assert [one[::2] for one in our_values] == [one[::2] for one in their_values]  # name and unit
        np.testing.assert_allclose([one[1] for one in our_values], [one[1] for one in their_values], rtol=1e-6,
                                   atol=1e-9)


@pytest.mark.parametrize("name", _CASES)
def test_a_controller_flies_what_its_python_version_flies(name, tmp_path):
    """Every output of the controllers, the position and the decisions are those of the Python controller."""
    path, part = _scenario(tmp_path, name), _CASES[name][-1]
    found = []
    for language, library in (("cpp", os.environ["SMS_STEP_MODULES_LIBRARY"]), ("python", "none")):
        out = tmp_path / f"{language}.pickle"
        subprocess.run([sys.executable, "-c", _RUN, str(path), str(out)], check=True, timeout=600,
                       env={**os.environ, "SMS_STEP_MODULES_LIBRARY": library})
        found.append(pickle.loads(out.read_bytes()))
    (with_cpp, ours, our_decisions), (with_python, theirs, their_decisions) = found
    assert with_cpp and not with_python
    assert sorted(ours) == sorted(theirs)
    compared = 0
    for output, (time_s, data) in theirs.items():
        if ".orbit_elements" in output:  # of the position, with angles that jump by a turn
            continue
        np.testing.assert_array_equal(ours[output][0], time_s, err_msg=output)
        if np.asarray(data).dtype.kind == "f":
            largest = float(np.nanmax(np.abs(data), initial=0.0))
            np.testing.assert_allclose(ours[output][1], data, rtol=0.0, atol=part * largest, err_msg=output)
        else:
            np.testing.assert_array_equal(ours[output][1], data, err_msg=output)
        compared += 1
    assert compared > 3
    _same_decisions(our_decisions, their_decisions)


@pytest.mark.parametrize("name, days, classes", [
    ("phasing-targets", 0.01, ("StationKeepingController", "PhasingKeepingController")),
    ("mean-elements", 0.01, ("FormationControlBridge",)), ("roe-impulses", 0.01, ("RoeFormationController",)),
    ("slot", 0.01, ("GeoStationKeepingController",)), ("libration", 0.05, ("LibrationStationKeepingController",)),
    ("thrust-in-the-orbit-frame", 0.01, ("ConstantFrameThrustController",)),
    ("finite-burns", 0.1, ("FiniteBurnController",))])
def test_no_step_of_a_controller_runs_python(name, days, classes, tmp_path, monkeypatch):
    """Basilisk's process takes each step of a run from the C++ code, even where a class has a Python method of the
    same name."""
    calls, made = [], []

    def overruled(of):
        class Overruled(of):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                made.append(of.__name__)

            def UpdateState(self, CurrentSimNanos):
                calls.append(CurrentSimNanos)

            def Reset(self, CurrentSimNanos):
                calls.append(CurrentSimNanos)

        return Overruled

    for one in classes:
        monkeypatch.setattr(native_orbit_control, one, overruled(getattr(native_orbit_control, one)))
    scenario = api.load(_scenario(tmp_path, name))
    scenario.sim_settings.duration_days = days
    api.run(scenario)
    assert set(made) == set(classes)
    assert calls == []


def test_the_app_builds_the_controllers_in_cpp():
    """The class to build is the C++ one with the name of the Python one."""
    built = native_orbit_control.orbit_controller(finite_burn_controller.FiniteBurnController)
    assert issubclass(built, native_orbit_control.FiniteBurnController)
