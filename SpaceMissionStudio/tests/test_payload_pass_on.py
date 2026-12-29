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
"""Passing the values of a payload on to the run (``payloads.pass_on``,
decisions PAY-7 to PAY-9): the instrument, the heat source and the planner's
detector get them, a run counts with them, and a check finds old ones."""

import json

import pytest

from spacemissionstudio import api
from spacemissionstudio.payloads import design, pass_on
from spacemissionstudio.schema import load_scenario, payloads

pytest.importorskip("Basilisk")


def _with_camera(template: str):
    scenario = load_scenario(api.template(template))
    camera = payloads.PayloadConfig("imager", power_w=60.0, standby_power_w=8.0, duty_cycle=0.05,
                                    optical=payloads.OpticalConfig(compression=4.0))
    scenario.payloads = payloads.PayloadsConfig(items=[camera])
    return scenario


@pytest.fixture
def scenario():
    """A satellite with a battery, a memory and a thermal model."""
    return _with_camera("26_earth_observation_data_downlink")


def test_the_instrument_has_the_mean_of_an_orbit_and_the_heat_follows_it(scenario):
    """An instrument works all the time in a run, so it gets the rate times the duty cycle and the mean power:
    0.05 x 60 W + 0.95 x 8 W. The scenario that was given stays as it was."""
    case = design.design_case(scenario, "imager")
    before = json.dumps(scenario.to_dict())
    changed = pass_on.pass_on(scenario, "imager", "eo-sat", ["heat", "instrument"], "camera")
    changed.validate()
    assert json.dumps(scenario.to_dict()) == before
    item = changed.spacecraft[0].data_handling.instruments[-1]
    assert (item.name, item.power_w) == ("imager", pytest.approx(10.6))
    assert item.data_rate_bps == pytest.approx(0.05 * case.rate_bps, rel=1e-5)
    heat = changed.spacecraft[0].thermal.dissipations[-1]
    assert (heat.name, heat.node, heat.source, heat.power_w) == ("imager", "camera", "instrument:imager", None)
    assert all(state.same for state in pass_on.states(changed, "imager", "eo-sat") if not state.problem)
    assert pass_on.differences(changed) == []


def test_a_payload_that_changed_is_found_until_it_is_passed_on_again(scenario):
    """The check names the instrument once: its heat source follows it."""
    from spacemissionstudio.engine.scenario_checks import scenario_warnings

    changed = pass_on.pass_on(scenario, "imager", "eo-sat", ["instrument", "heat"], "camera")
    changed.spacecraft[0].data_handling.instruments[-1].initial_data_gbit = 0.5
    changed.payloads.items[0].duty_cycle = 0.1
    found = [note for note in scenario_warnings(changed) if "imager" in note]
    assert len(found) == 1 and "'imager' has 4.354 Mbit/s, 10.6 W" in found[0] and "8.708 Mbit/s, 13.2 W" in found[0]
    assert found[0].rule.rule_id == "payloads.other_values"
    again = pass_on.pass_on(changed, "imager", "eo-sat", ["instrument"])
    assert pass_on.differences(again) == []
    assert again.spacecraft[0].data_handling.instruments[-1].initial_data_gbit == 0.5  # its own value stays


def test_the_heat_has_its_own_power_without_the_instrument(scenario):
    """The mean power as a number, in the node that is given, and in the same node when it is passed on again."""
    changed = pass_on.pass_on(scenario, "imager", "eo-sat", ["heat"], "structure")
    heat = changed.spacecraft[0].thermal.dissipations[-1]
    assert (heat.node, heat.source, heat.power_w) == ("structure", "", pytest.approx(10.6))
    changed.payloads.items[0].power_w = 80.0
    assert len(pass_on.differences(changed)) == 1
    again = pass_on.pass_on(changed, "imager", "eo-sat", ["heat"]).spacecraft[0].thermal.dissipations[-1]
    assert (again.node, again.power_w) == ("structure", pytest.approx(11.6))


def test_what_cannot_be_passed_on_says_why(scenario):
    """Without a memory, a thermal model, a node, a plan or a carrier, the message says what is missing."""
    with pytest.raises(design.PayloadError, match="give the node that takes the heat, one of structure"):
        pass_on.pass_on(scenario, "imager", "eo-sat", ["heat"])
    with pytest.raises(design.PayloadError, match="operations plan does not have eo-sat"):
        pass_on.pass_on(scenario, "imager", "eo-sat", ["detector"])
    with pytest.raises(design.PayloadError, match="does not carry"):
        pass_on.pass_on(scenario, "imager", "nobody", ["instrument"])
    scenario.spacecraft[0].data_handling = scenario.spacecraft[0].thermal = None
    problems = {state.part: state.problem for state in pass_on.states(scenario, "imager", "eo-sat")}
    assert "has no memory" in problems["instrument"] and "has no thermal model" in problems["heat"]


def test_a_planned_instrument_has_the_values_at_work_and_the_planner_its_detector():
    """An activity of the plan switches the instrument, so it gets the rate and the power at work, not the mean."""
    scenario = _with_camera("35_eo_operations_week")
    imaging = next(kind for kind in scenario.operations.activity_types if kind.instruments)
    imaging.instruments = ["imager"]
    case = design.design_case(scenario, "imager")
    changed = pass_on.pass_on(scenario, "imager", "eo-micro", ["instrument", "detector"])
    item = changed.spacecraft[0].data_handling.instruments[-1]
    assert item.data_rate_bps == pytest.approx(case.rate_bps, rel=1e-5) and item.power_w == 60.0
    detector = changed.operations.planned("eo-micro").detector
    assert (detector.pixel_pitch_um, detector.focal_length_mm) == (7.0, 500.0)
    assert detector.field_of_view_deg == pytest.approx(case.value("Field of view"), rel=1e-5)


def test_a_run_counts_with_the_values_that_were_passed_on(scenario):
    """In a run of a quarter of an hour the instruments make as much more data as the mean rate of the camera gives."""
    from spacemissionstudio.engine.service import SimulationService

    changed = pass_on.pass_on(scenario, "imager", "eo-sat", ["instrument"])
    generated = []
    for item in (scenario, changed):
        item.sim_settings.duration_days = 0.01
        result = SimulationService(item).run()
        generated.append(result.series["eo-sat.data_handling.data_generated"].data[-1, 0])
    rate = changed.spacecraft[0].data_handling.instruments[-1].data_rate_bps
    assert generated[1] - generated[0] == pytest.approx(rate * 864.0, rel=0.02)


def test_the_command_writes_the_scenario_with_the_values(tmp_path, capsys):
    """``payloads FILE --pass-on instrument heat --node NODE --out NEW``; without ``--out`` it ends with status 1."""
    from spacemissionstudio.cli import main
    from spacemissionstudio.commands.payloads import PARTS

    assert PARTS == pass_on.PARTS
    path, out = tmp_path / "in.json", tmp_path / "out.json"
    _with_camera("26_earth_observation_data_downlink").save(path)
    assert main(["payloads", str(path), "--pass-on", "instrument"]) == 1
    assert "--pass-on needs --out" in capsys.readouterr().err
    assert main(["payloads", str(path), "--pass-on", "instrument", "heat", "--node", "camera", "--out", str(out)]) == 0
    assert "eo-sat: heat imager: 10.6 W, in camera" in capsys.readouterr().out
    assert pass_on.differences(load_scenario(out)) == []
