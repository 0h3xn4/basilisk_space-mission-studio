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
"""The controller test (``analyses.controller_test``, decision CTL-3): what
is read from an error over time, the start attitude, the controllers tried,
and the full test on a fast loop against the second-order response."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio import cli
from spacemissionstudio.analyses import controller_test as ct
from spacemissionstudio.engine.attitude import mrp_to_dcm_one
from spacemissionstudio.schema import attitude_controllers as controllers
from spacemissionstudio.schema import load_scenario

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
_BASIC = _TEMPLATES / "06_attitude_pointing_basic.json"
_K, _P, _INERTIA = 1.0, 0.7, 1.0  # [N*m], [N*m*s], [kg*m^2]: 0.5 rad/s, damping ratio 0.7


def _fast_data() -> dict:
    """Template 06 as a rigid body with a fast inertial-pointing loop, 0.1 s step."""
    data = json.loads(_BASIC.read_text(encoding="utf-8"))
    sc = data["spacecraft"][0]
    sc["solar_arrays"], sc["model"]["joints"] = [], []  # the template's wings turn and swing
    sc.update(fsw_mode="inertial3D", fsw_params={"sigma_R0N": [0.0, 0.0, 0.0]}, control_params={"K": _K, "P": _P},
              inertia_kg_m2=[_INERTIA, 0.0, 0.0, 0.0, _INERTIA, 0.0, 0.0, 0.0, _INERTIA])
    data["sim_settings"]["dynamics_task_rate_s"] = 0.1
    return data


@pytest.fixture
def fast(tmp_path):
    path = tmp_path / "fast.json"
    path.write_text(json.dumps(_fast_data()), encoding="utf-8")
    return path


def _mrp(angle_deg):
    """MRPs of turns about x."""
    return np.column_stack([np.tan(np.radians(angle_deg) / 4.0), 0.0 * angle_deg, 0.0 * angle_deg])


def _measured(angle_deg, time_s, band_deg=1.0) -> ct.ControllerRun:
    run = ct.ControllerRun("a", "mrpFeedback", True)
    ct.measure(run, _mrp(angle_deg), time_s, band_deg)
    return run


def test_the_settling_time_the_overshoot_and_the_final_error_are_read_from_the_error():
    """20 deg, minus 4 deg at 30 s, zero from 60 s on: settled at 60 s with
    20 % overshoot. An error that comes back at the end has not settled."""
    time_s = np.arange(0.0, 101.0, 10.0)
    angle = np.array([20.0, 10.0, 0.0, -4.0, -2.0, -1.5, 0.5, 0.0, 0.0, 0.0, 0.0])
    run = _measured(angle, time_s)
    assert run.outcome == "Settled" and run.settling_s == pytest.approx(60.0)
    assert run.start_deg == pytest.approx(20.0) and run.overshoot == pytest.approx(0.2)
    assert run.final_deg == pytest.approx(0.0, abs=1e-9)
    angle[-1] = 3.0
    run = _measured(angle, time_s)
    assert run.outcome == "Not settled" and run.final_deg == pytest.approx(3.0)


def test_an_error_that_is_not_a_number_is_a_failed_run():
    """A loop that blows up fails with the reason; no figure is given."""
    run = _measured(np.array([20.0, np.nan, 1.0]), np.arange(3.0))
    assert run.outcome == "Failed" and "not a number" in run.failure and run.settling_s is None
    assert run.row()[1:4] == ["Failed", "", ""]


def test_an_error_past_half_a_turn_is_read_the_shorter_way_round():
    """An MRP above length 1 is a turn of more than 180 deg: 190 deg reads 170."""
    vectors = ct.error_vectors_deg(_mrp(np.array([190.0, 90.0, 0.0])))
    assert np.linalg.norm(vectors, axis=1) == pytest.approx([170.0, 90.0, 0.0])


def test_the_start_attitude_is_turned_from_the_reference_about_the_body_axis():
    """40 deg about body y from the reference: the turn between the two is
    40 deg about y, and the inertial rate vector stays the reference's."""
    sigma_bn, sigma_br, omega = [0.1, -0.2, 0.3], [0.05, 0.02, -0.1], np.array([0.0, 0.001, 0.002])  # [rad/s]
    start, rate = ct.start_state(sigma_bn, sigma_br, omega, 40.0, "y")
    was, now = mrp_to_dcm_one(np.array(sigma_bn)), mrp_to_dcm_one(np.array(start))
    turn = now @ (mrp_to_dcm_one(np.array(sigma_br)).T @ was).T  # from the reference to the start
    assert turn == pytest.approx(mrp_to_dcm_one(np.array([0.0, math.tan(math.radians(10.0)), 0.0])), abs=1e-12)
    assert now.T @ np.array(rate) == pytest.approx(was.T @ omega, abs=1e-15)


def test_the_spacecrafts_own_controller_comes_first_and_the_others_have_their_default_values():
    """Four of the list for template 07; mrpPD with the spacecraft's K and P. The
    scenario itself does not change."""
    scenario = load_scenario(next(_TEMPLATES.glob("07_*.json")))
    found = ct.candidates(scenario, "sat-1")
    assert [c.code for c in found] == [c.code for c in controllers.CONTROLLERS]
    assert [c.current for c in found] == [True, False, False, False] and "yours" in found[0].label
    sc = scenario.spacecraft[0]
    assert found[1].section.chain[0].params == {k: v for k, v in sc.control_params.items() if k in ("K", "P")}
    assert sc.flight_software is None
    assert [c.code for c in ct.candidates(scenario, "sat-1", ["mrpSteering"])] == ["mrpFeedback", "mrpSteering"]


def test_a_mode_with_a_law_of_its_own_is_not_tested():
    """Template 06 as a spin-stabilised spacecraft has no controller to choose."""
    scenario = load_scenario(_BASIC)
    name = scenario.spacecraft[0].name
    assert ct.testable_spacecraft(scenario) == [name]
    scenario.spacecraft[0].fsw_mode = "spinStabilised"
    assert ct.testable_spacecraft(scenario) == []
    with pytest.raises(ct.ControllerTestError, match="no attitude controller"):
        ct.controller_test(scenario, name)


@pytest.mark.parametrize("options, reason", [
    ({"turn_deg": 180.0}, "between"), ({"axis": "w"}, "one of all"), ({"band_deg": 30.0}, "less than the turn"),
    ({"duration_s": 0.0}, "more than 0 s"), ({"codes": ["pid"]}, "no controller 'pid'")])
def test_a_value_out_of_range_is_refused_before_any_run(options, reason):
    """Each with a sentence that names the limit."""
    scenario = load_scenario(_BASIC)
    with pytest.raises(ct.ControllerTestError, match=reason):
        ct.controller_test(scenario, scenario.spacecraft[0].name, run=lambda _service: pytest.fail("it ran"), **options)


@pytest.mark.requires_basilisk
def test_a_fast_loop_answers_as_the_second_order_response_says(fast):
    """0.5 rad/s, damping 0.7: 4.6 % overshoot, and the time to stay below
    1 deg of 10 from the response itself. Steering does not overshoot. The
    progress counts the runs."""
    scenario = load_scenario(fast)
    name, seen = scenario.spacecraft[0].name, []
    result = ct.controller_test(scenario, name, turn_deg=10.0, axis="x", duration_s=40.0, codes=["mrpSteering"],
                                progress=lambda text, done, runs: seen.append((done, runs)))
    assert seen == [(0, 3), (1, 3), (2, 3)]
    own, steering = result.runs
    wn = math.sqrt(_K / (4.0 * _INERTIA))  # [rad/s]
    zeta = _P / (2.0 * _INERTIA * wn)  # [-]
    wd = wn * math.sqrt(1.0 - zeta**2)  # [rad/s]
    t = np.arange(0.0, 40.0, 0.01)
    response = 10.0 * np.exp(-zeta * wn * t) * (np.cos(wd * t) + zeta * wn / wd * np.sin(wd * t))  # [deg]
    assert own.overshoot == pytest.approx(-response.min() / 10.0, abs=0.01)
    assert own.settling_s == pytest.approx(t[np.flatnonzero(np.abs(response) > 1.0)[-1]], abs=0.3)
    assert own.start_deg == pytest.approx(10.0, abs=0.1)
    assert own.predicted_delay_margin_s == pytest.approx(1.47, abs=0.01)
    assert own.peak_torque_n_m == pytest.approx(_K * math.tan(math.radians(2.5)), rel=0.1)
    assert steering.start_deg == pytest.approx(own.start_deg) and steering.overshoot < 0.01
    assert scenario.spacecraft[0].sigma_bn_init == load_scenario(fast).spacecraft[0].sigma_bn_init


@pytest.mark.requires_basilisk
def test_the_record_of_the_error_changes_no_result(fast):
    """A run with the test's recorder gives the same numbers as one
    without, bit for bit."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(fast)
    scenario.sim_settings.duration_days = 60.0 / 86400.0
    plain = SimulationService(scenario).run()
    recorded = SimulationService(scenario, record_guidance=(scenario.spacecraft[0].name,)).run()
    assert plain.series.keys() == recorded.series.keys()
    for key, series in plain.series.items():
        assert np.array_equal(series.data, recorded.series[key].data, equal_nan=True), key


def test_cancel_stops_before_the_next_run():
    """Nothing runs once it is cancelled."""
    scenario = load_scenario(_BASIC)
    with pytest.raises(ct.Cancelled):
        ct.controller_test(scenario, scenario.spacecraft[0].name, cancelled=lambda: True)


@pytest.mark.requires_basilisk
def test_the_command_prints_each_controller_and_writes_the_record(fast, tmp_path, capsys):
    """``controller-test``: a block per controller, then the record (40 s is
    too short for the steering law's default gains)."""
    record = tmp_path / "test.json"
    assert cli.main(["controller-test", str(fast), "--turn", "10", "--axis", "x", "--duration", "40", "--controllers",
                     "mrpSteering", "--out", str(record)]) == 0
    out = capsys.readouterr().out
    assert "  MRP feedback (yours): Settled" in out and "  Steering law: Not settled" in out
    assert "    Settling [s]: " in out and "NOTE: The controllers beside your own have their default values" in out
    written = json.loads(record.read_text(encoding="utf-8"))
    assert written["kind"] == "controller_test"
    assert [run["controller"] for run in written["results"]["runs"]] == ["mrpFeedback", "mrpSteering"]
    assert len(written["results"]["runs"][0]["error_deg"]) == len(written["results"]["runs"][0]["time_s"]) > 100


def test_the_command_says_why_it_cannot_test(capsys):
    """No pointing mode, and a controller that does not exist: exit 1 with the reason."""
    assert cli.main(["controller-test", str(_TEMPLATES / "01_two_body_circular_orbit.json")]) == 1
    assert "no spacecraft has an attitude controller" in capsys.readouterr().err
    assert cli.main(["controller-test", str(_BASIC), "--controllers", "pid"]) == 1
    assert "no controller 'pid'" in capsys.readouterr().err
