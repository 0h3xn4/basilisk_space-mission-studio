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
"""Attitude gains from a bandwidth and a damping ratio (42 review I42-02
step 2, schema 15, decision GD-1): ``engine.control_gains`` works K and P
out as the inverse of the read-out, the scenario keeps the design in
``control_design`` (written only when set, K and P still applied), the
step from schema 14 only sets the version, and the plausibility checks and
the Control margins analysis say when the gains no longer match it."""

import json
import math
from pathlib import Path

import pytest

from spacemissionstudio.engine import control_gains
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import ControlDesignConfig, Scenario, ScenarioValidationError, scenario_text

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
_TEMPLATE_07 = _TEMPLATES / "07_attitude_pointing_with_adcs_hardware.json"  # inertia diag 19.73, 19.73, 15.4


def _designed(design: ControlDesignConfig):
    """Template 07 with ``design`` and the gains it gives."""
    scenario = load_scenario(_TEMPLATE_07)
    sc = scenario.spacecraft[0]
    sc.control_design = design
    sc.control_params = dict(sc.control_params, **control_gains.design_gains(design, sc.inertia_kg_m2))
    return scenario


def test_the_gains_are_the_inverse_of_the_read_out():
    """I 2 kg*m^2, 0.1 Hz, damping 0.7: K = 4 I w^2 = 3.1583 N*m and
    P = 2 zeta I w = 1.7593 N*m*s, and the read-out of those gains gives
    0.1 Hz and 0.7 back (to the six figures the gains keep)."""
    w = 2.0 * math.pi * 0.1  # [rad/s]
    gains = control_gains.gains_for(0.1, 0.7, 2.0)
    assert gains == {"K": pytest.approx(4.0 * 2.0 * w * w, rel=1e-5), "P": pytest.approx(2.0 * 0.7 * 2.0 * w, rel=1e-5)}
    assert gains["K"] == float(f"{gains['K']:.6g}")
    response = control_gains.axis_response("x", gains["K"], gains["P"], 2.0)
    assert response.natural_frequency_hz == pytest.approx(0.1, rel=1e-5)
    assert response.damping == pytest.approx(0.7, rel=1e-5)
    with pytest.raises(ValueError):
        control_gains.gains_for(0.0, 0.7, 2.0)


def test_the_design_axis_picks_the_moment_and_the_largest_gives_every_axis_at_least_the_design():
    """Largest, mean (trace / 3) and smallest of the diagonal; designed on
    the largest moment, every axis has at least the bandwidth and the
    damping asked for, and the largest-moment axes have exactly them."""
    inertia = [19.73125, 0, 0, 0, 19.73125, 0, 0, 0, 15.4]
    assert control_gains.design_inertia(inertia, "largest") == 19.73125
    assert control_gains.design_inertia(inertia, "smallest") == 15.4
    assert control_gains.design_inertia(inertia, "mean") == pytest.approx((2 * 19.73125 + 15.4) / 3)
    assert control_gains.design_inertia([1, 0, 0, 0, 0, 0, 0, 0, 1], "largest") is None
    with pytest.raises(ValueError):
        control_gains.design_inertia(inertia, "x")
    design = ControlDesignConfig(natural_frequency_hz=0.02, damping_ratio=0.8, inertia_axis="largest")
    responses = control_gains.gain_response(control_gains.design_gains(design, inertia), inertia)
    assert [round(r.natural_frequency_hz, 6) for r in responses[:2]] == [0.02, 0.02]
    assert all(r.natural_frequency_hz >= 0.02 * (1 - 1e-5) and r.damping >= 0.8 * (1 - 1e-5) for r in responses)
    assert responses[2].natural_frequency_hz > 0.02 and responses[2].damping > 0.8


def test_a_design_saves_loads_and_leaves_a_scenario_without_one_as_before():
    """The design round-trips through the file; a template without one
    saves no ``control_design`` key (its text is as before apart from the
    version)."""
    scenario = _designed(ControlDesignConfig(0.02, 0.8, "mean"))
    data = json.loads(scenario_text(scenario))
    assert data["spacecraft"][0]["control_design"] == {"natural_frequency_hz": 0.02, "damping_ratio": 0.8,
                                                       "inertia_axis": "mean"}
    again = Scenario.from_dict(data)
    assert again.spacecraft[0].control_design == ControlDesignConfig(0.02, 0.8, "mean")
    assert again.spacecraft[0].control_params == scenario.spacecraft[0].control_params
    plain = json.loads(scenario_text(load_scenario(_TEMPLATE_07)))
    assert "control_design" not in plain["spacecraft"][0]


@pytest.mark.parametrize(("change", "message"), [
    (lambda sc: sc.control_params.pop("P"), "control_design needs control_params K and P"),
    (lambda sc: setattr(sc.control_design, "natural_frequency_hz", 0.0), "natural_frequency_hz must be a number above 0"),
    (lambda sc: setattr(sc.control_design, "natural_frequency_hz", 5000.0), "at most 1000 [Hz]"),
    (lambda sc: setattr(sc.control_design, "damping_ratio", -0.1), "damping_ratio must be a number above 0"),
    (lambda sc: setattr(sc.control_design, "damping_ratio", True), "damping_ratio must be a number"),
    (lambda sc: setattr(sc.control_design, "inertia_axis", "x"), "inertia_axis 'x' must be one of"),
])
def test_a_design_that_cannot_be_applied_is_refused(change, message):
    """K and P must be in the file with a design (the run applies them);
    the frequency and damping must be positive numbers in range; the axis
    one of the three."""
    scenario = _designed(ControlDesignConfig(0.02, 0.8))
    change(scenario.spacecraft[0])
    with pytest.raises(ScenarioValidationError, match=message.replace("[", r"\[").replace("(", r"\(")):
        scenario.validate()


def test_the_step_from_14_to_15_only_sets_the_version():
    """A version 14 file opens as it was (decision GD-1): the migration
    changes nothing but the version, and a version 15 file is refused by a
    build that knows only 14."""
    from spacemissionstudio.schema import migrations
    from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION

    data = json.loads(scenario_text(load_scenario(_TEMPLATE_07)))
    data["schema_version"] = 14
    assert migrations.MIGRATIONS[14](json.loads(json.dumps(data))) == {**data, "schema_version": 15}
    changes: list = []
    migrated = migrations.migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION
    assert CURRENT_SCHEMA_VERSION >= 15


def test_the_checks_say_when_the_gains_no_longer_match_the_design():
    """Gains from the design: no warning. The inertia changed afterwards
    (or a gain typed over): rule attitude.design_stale names the stored
    and the designed gains, and says the run applies the stored ones."""
    from spacemissionstudio.engine import scenario_checks

    scenario = _designed(ControlDesignConfig(0.02, 0.8))
    assert not [w for w in scenario_checks.plausibility_warnings(scenario) if w.rule_id == "attitude.design_stale"]
    scenario.spacecraft[0].inertia_kg_m2[0] = 30.0
    stale = [w for w in scenario_checks.plausibility_warnings(scenario) if w.rule_id == "attitude.design_stale"]
    assert len(stale) == 1
    assert stale[0].startswith("sat-1: the attitude gains (K 1.246, P 3.967) no longer match the bandwidth 0.02 Hz")
    assert "the run applies the stored gains" in stale[0]


def test_the_control_margins_analysis_shows_the_design_and_a_stale_one():
    """The analysis carries the design's rows and writes it in its
    record; gains that no longer match it add a note."""
    from spacemissionstudio.analyses import control_margins

    scenario = _designed(ControlDesignConfig(0.02, 0.8))
    result = control_margins.prepare(scenario, "sat-1")
    assert [row[0] for row in result.design_rows] == ["Bandwidth (natural frequency)", "Damping ratio", "Designed on",
                                                      "Moment of inertia", "Attitude gain K", "Rate gain P"]
    assert result.to_record()["design"] == {"natural_frequency_hz": 0.02, "damping_ratio": 0.8,
                                            "inertia_axis": "largest"}
    assert not any("no longer match" in note for note in result.notes)
    scenario.spacecraft[0].control_params["K"] = 2.0
    assert any("no longer match" in note for note in control_margins.prepare(scenario, "sat-1").notes)
    assert "design" not in control_margins.prepare(load_scenario(_TEMPLATE_07), "sat-1").to_record()
