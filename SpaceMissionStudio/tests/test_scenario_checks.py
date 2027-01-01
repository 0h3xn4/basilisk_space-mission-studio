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

"""Tests for engine.scenario_checks -- pre-run pass prediction and
warnings. No Basilisk needed."""

import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine.scenario_checks import pass_summary, predict_passes, scenario_warnings
from timing import best_of
from spacemissionstudio.schema import load_scenario

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix):
    return load_scenario(next(_TEMPLATES_DIR.glob(f"{prefix}_*.json")))


@pytest.mark.requirement("E-ST-10-09C 5.4.6a")
def test_template_19_passes_match_an_independent_propagation():
    """Reference: the full Basilisk run of template 19 with the WGS-84 site
    (ECSS-E-ST-10-09C 5.4.6a; scratch check 2026-10-08) gives geodetic
    elevation above 10 deg at 10.4-18.2 min (peak 61.6 deg) and
    106.8-111.8 min (peak 16.1 deg). The prediction samples every 30 s, so
    its peak of a high pass is up to ~1.5 deg low."""
    passes = predict_passes(_template("19"))
    assert [(p.station, p.spacecraft) for p in passes] == [("berlin-gs", "leo-comms-1")] * 2
    for got, (start_min, end_min, peak_deg) in zip(passes, [(10.4, 18.2, 61.6), (106.8, 111.8, 16.1)]):
        assert got.start_s / 60 == pytest.approx(start_min, abs=1.0)  # [min]
        assert got.end_s / 60 == pytest.approx(end_min, abs=1.0)  # [min]
        assert got.peak_elevation_deg == pytest.approx(peak_deg, abs=2.0)  # [deg]
    assert pass_summary(_template("19")) == ["berlin-gs: 2 passes, first at 10 min 30 s for 7 min 30 s (peak 60 deg)"]


def test_a_cartesian_orbit_predicts_the_same_passes():
    """The same orbit given as Cartesian predicts the same passes within a
    minute."""
    from spacemissionstudio.schema.scenario import OrbitIC

    scenario = _template("19")
    o = scenario.spacecraft[0].orbit
    a = o.semi_major_axis_km  # [km]
    v = math.sqrt(398600.4415 / a)  # [km/s] circular
    i, raan, u = math.radians(o.inclination_deg), math.radians(o.raan_deg), math.radians(o.true_anomaly_deg)
    rot = np.array([[math.cos(raan), -math.sin(raan) * math.cos(i)], [math.sin(raan), math.cos(raan) * math.cos(i)],
                    [0.0, math.sin(i)]])
    r_km = rot @ np.array([a * math.cos(u), a * math.sin(u)])
    v_km_s = rot @ np.array([-v * math.sin(u), v * math.cos(u)])
    expected = [(p.start_s, p.end_s) for p in predict_passes(scenario)]
    scenario.spacecraft[0].orbit = OrbitIC(type="cartesian", position_km=list(r_km), velocity_km_s=list(v_km_s))
    got = [(p.start_s, p.end_s) for p in predict_passes(scenario)]
    assert len(got) == len(expected)
    for (s1, e1), (s2, e2) in zip(got, expected):
        assert s1 == pytest.approx(s2, abs=60.0) and e1 == pytest.approx(e2, abs=60.0)  # [s]


def test_unsupported_cases_predict_nothing_rather_than_guess():
    """Around Mars, or without ground stations, no passes are predicted."""
    scenario = _template("19")
    scenario.gravity.central_body = "mars"
    assert predict_passes(scenario) is None and pass_summary(scenario) == []
    assert predict_passes(_template("01")) is None  # no ground stations


def test_a_late_first_pass_and_no_pass_at_all_are_both_flagged():
    """A first pass late in the run and a run without a pass are flagged,
    saying when the first pass comes; a station that never sees the spacecraft
    is flagged too."""
    scenario = _template("19")
    scenario.epoch_utc = "2030-01-01T00:00:00"  # the old epoch: first pass ~8.2 h in
    scenario.sim_settings.duration_days = 0.5
    assert scenario_warnings(scenario) == ["berlin-gs: the first pass only comes at 8 h 11 min of a 12 h run"]
    scenario.sim_settings.duration_days = 0.25
    assert scenario_warnings(scenario) == [
        "berlin-gs: no pass in this run -- the first comes at 8 h 11 min; change the epoch or lengthen the run"]
    scenario.ground_stations[0].min_elevation_deg = 89.9  # practically never
    assert scenario_warnings(scenario)[0].startswith("berlin-gs: no pass in this run or the 2 d after it")
    assert scenario_warnings(_template("19")) == []


def test_mission_sequence_runs_skip_the_pass_check():
    """Their length comes from the commands, not sim_settings.duration_days."""
    from spacemissionstudio.schema.command import Command

    scenario = _template("19")
    scenario.epoch_utc = "2030-01-01T00:00:00"
    scenario.mission_sequence = [Command(kind="propagate", params={"stop_condition": "duration",
                                                                    "duration_days": 0.5})]
    assert scenario_warnings(scenario) == []


def test_a_sun_pointing_spacecraft_whose_sun_sensor_faces_away_is_flagged():
    """Templates 07 and 20 shipped their only sun sensor on +X while Sun
    pointing turned +Z to the Sun."""
    scenario = _template("07")
    assert scenario_warnings(scenario) == []
    css = next(s for s in scenario.spacecraft[0].sensors if s.kind == "coarse_sun_sensor")
    css.params["nHat_B"] = [1.0, 0.0, 0.0]
    assert scenario_warnings(scenario) == [
        "sat-1: no sun sensor faces the Sun-pointing axis, so none sees the Sun once pointed"]


def test_station_keeping_without_drag_is_flagged():
    """An altitude-hold deadband with nothing to decay the orbit never trips
    (the lesson template 03 used to teach, before it got real GEO control)."""
    from spacemissionstudio.schema.scenario import StationKeepingConfig

    scenario = _template("18")
    sc = scenario.spacecraft[0]
    assert scenario_warnings(scenario) == []  # drag on
    sc.enable_drag = False
    assert scenario_warnings(scenario) == [
        f"{sc.name}: with drag off its average altitude barely drifts, so the "
        f"{sc.station_keeping.deadband_km:g} km deadband may never trip"]
    assert isinstance(sc.station_keeping, StationKeepingConfig)


@pytest.mark.timing
def test_every_template_is_checked_quickly_and_none_is_flagged(eros_files_if_installed):
    """No template is flagged, except for the one warning that template 53
    shows on purpose: a caught satellite makes an arm slow, and the guide
    text of the template explains it (decision MB-40). Template 31 (433 Eros) is checked with the
    real Eros files when they are installed; without them, the only
    warnings allowed are the ones naming the missing files. Each check
    takes under 0.5 s, the best of three (``timing.best_of``, decision
    TEST-1)."""
    from spacemissionstudio.engine import small_bodies

    eros_installed = eros_files_if_installed
    small_bodies.shape_path(small_bodies.EROS)  # imports Basilisk's data fetcher once, not per edit
    for path in sorted(_TEMPLATES_DIR.glob("*.json")):
        scenario = load_scenario(path)
        found = []

        def check(scenario=scenario, found=found):
            found[:] = scenario_warnings(scenario)
            pass_summary(scenario)

        took = best_of(check)  # [s] the same scenario each time
        assert took < 0.5, (path.name, took)  # [s] runs on every edit in the Explain tab
        warnings = found
        if small_bodies.body(scenario.gravity.central_body) is not None and not eros_installed:
            warnings = [w for w in warnings if "433 Eros is not installed" not in w]
        if path.name.startswith("53_"):
            assert len(warnings) == 1 and "their motors are weak for this load" in warnings[0], warnings
            assert "warning on the weak motors" in scenario.description
            continue
        assert not warnings, (path.name, warnings)


def test_a_half_edited_scenario_never_raises():
    """A half-edited scenario gives a list of warnings, not an error."""
    scenario = _template("19")
    scenario.spacecraft[0].orbit.semi_major_axis_km = None
    scenario.spacecraft[0].sensors = None
    assert isinstance(scenario_warnings(scenario), list)


def test_a_long_dynamics_step_is_flagged():
    """Above 60 s the orbit loses accuracy (audit E3): 120 s is flagged with the measured errors, 60 s is not."""
    scenario = _template("01")
    scenario.sim_settings.dynamics_task_rate_s = 60.0  # [s]
    assert not [w for w in scenario_warnings(scenario) if "dynamics step" in w]
    scenario.sim_settings.dynamics_task_rate_s = 120.0  # [s]
    flagged = [w for w in scenario_warnings(scenario) if "dynamics step" in w]
    assert len(flagged) == 1
    assert "120 s" in flagged[0] and "8 m at 1800 s" in flagged[0]


def test_a_mission_sequence_sets_the_run_length_overview_reports():
    """Audit G4: with a Mission Sequence its steps, not the Duration, decide
    how long the run is; Overview said 2.4 h and 2 passes for template 23,
    whose run lasts 1.26 h with 1 pass. Fixed steps add up (08: 14.4 h and
    16: 83 min, as their runs last); event stops are counted, and passes
    are then counted in the Duration, said so."""
    from spacemissionstudio.engine.scenario_checks import SequenceSpan, sequence_length_text, sequence_span
    from spacemissionstudio.engine.scenario_explainer import explain

    assert sequence_span(_template("19")) is None  # no sequence: the Duration
    assert sequence_span(_template("08")) == SequenceSpan(14.4 * 3600.0, 0)
    assert sequence_span(_template("16")) == SequenceSpan(4980.0, 0)
    assert sequence_span(_template("23")) == SequenceSpan(0.04 * 86400.0, 2)
    assert sequence_length_text(sequence_span(_template("23"))) == "57 min 36 s + 2 event or condition stops"
    assert sequence_length_text(SequenceSpan(0.0, 1)) == "1 event or condition stop"
    tiles = {t.label: t.value for t in explain(_template("23")).stat_tiles}
    assert tiles["Duration"] == "57 min 36 s + 2 event or condition stops (sequence)"
    assert {t.label: t.value for t in explain(_template("19")).stat_tiles}["Duration"] == "2 h 15 min"
    assert pass_summary(_template("23")) == ["berlin-gs: 2 passes in the Duration, first at 10 min 30 s for 7 min 30 s (peak 60 deg)"]


def test_an_epoch_stop_and_disabled_or_nested_steps_count_as_they_run():
    """An epoch stop ends at that epoch, counted from the scenario's; an
    unticked step does not run; an if/while with a propagate in it ends
    only when it runs."""
    from spacemissionstudio.engine.scenario_checks import SequenceSpan, sequence_span
    from spacemissionstudio.schema.command import Command

    scenario = _template("19")
    scenario.mission_sequence = [
        Command(kind="propagate", params={"duration_days": 0.5}),
        Command(kind="propagate", params={"duration_days": 9.0}, enabled=False),
        Command(kind="propagate", params={"stop_condition": "epoch",
                                          "stop_epoch_utc": (datetime_of(scenario.epoch_utc, days=1.0))}),
        Command(kind="while", params={"condition": "False"},
                children=[Command(kind="propagate", params={"duration_days": 0.1})]),
    ]
    assert sequence_span(scenario) == SequenceSpan(86400.0, 1)


def datetime_of(epoch_utc: str, days: float) -> str:
    from datetime import timedelta

    from spacemissionstudio.schema.epochs import parse_epoch_utc

    return (parse_epoch_utc(epoch_utc) + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")


def test_a_check_that_fails_says_so_instead_of_passing_silently(monkeypatch):
    """Audit 3.11: a check that raised was dropped, so it looked passed. It
    now gives one line naming the check and the error; the other checks
    still run, and nothing raises."""
    from spacemissionstudio.engine import scenario_checks

    def broken(_scenario):
        raise ValueError("half-edited")

    monkeypatch.setattr(scenario_checks, "_step_warnings", broken)
    monkeypatch.setattr(scenario_checks, "_orbit_warnings", broken)
    scenario = _template("22")
    assert "check not run: step (ValueError: half-edited)" in scenario_warnings(scenario)
    assert "check not run: orbits (ValueError: half-edited)" in scenario_checks.plausibility_warnings(scenario)


def test_drag_around_a_body_without_an_atmosphere_is_flagged_and_still_opens(tmp_path):
    """GMAT review GMF-1: drag around Mars passed every check, and then the
    run stopped. Each spacecraft with drag is named now. The file still
    loads, so a saved scenario can be opened and corrected."""
    from spacemissionstudio.engine.scenario_checks import plausibility_warnings

    def flagged(scenario):
        return [w for w in plausibility_warnings(scenario) if getattr(w, "rule_id", "") == "drag.no_atmosphere"]

    scenario = _template("30")  # Mars
    assert scenario.gravity.central_body == "mars barycenter" and flagged(scenario) == []
    sc = scenario.spacecraft[0]
    sc.enable_drag = True
    path = tmp_path / "mars.json"
    scenario.save(path)
    (warning,) = flagged(load_scenario(path))
    assert warning.startswith(f"{sc.name}: drag is on") and "mars barycenter" in warning
    assert warning.actual == "mars barycenter" and warning.limit == "earth"
    earth = _template("18")
    assert earth.spacecraft[0].enable_drag and flagged(earth) == []


@pytest.mark.requires_basilisk
def test_the_run_refuses_the_drag_the_check_flags():
    """The check says "the run cannot start", and the run does refuse it."""
    from spacemissionstudio.engine.service import SimulationService, SimulationServiceError

    scenario = _template("30")
    scenario.spacecraft[0].enable_drag = True
    with pytest.raises(SimulationServiceError, match="only wired up for 'earth'"):
        SimulationService(scenario).run()


def _rules(scenario) -> list[str]:
    from spacemissionstudio.engine.scenario_checks import plausibility_warnings

    return [getattr(w, "rule_id", "") for w in plausibility_warnings(scenario) + scenario_warnings(scenario)]


def _without_the_sun(scenario):
    """``scenario`` with nothing but what its attitude needs, and no third bodies."""
    sc = scenario.spacecraft[0]
    sc.power = sc.comms_pointing = sc.thermal = sc.station_keeping = None
    sc.enable_srp = False
    scenario.gravity.albedo = False
    scenario.gravity.third_body_perturbers = []
    return scenario


def test_sun_pointing_without_the_sun_is_flagged():
    """E2E-10: Sun pointing in a scenario that does not track the Sun passed
    every check, and the spacecraft then never turned."""
    scenario = _template("07")
    assert scenario.spacecraft[0].fsw_mode == "sunSafePoint" and "attitude.sun_missing" not in _rules(scenario)
    scenario.spacecraft[0].sensors = []
    _without_the_sun(scenario).validate()  # a saved file still opens
    assert "attitude.sun_missing" in _rules(scenario) and "sensors.sun_missing" not in _rules(scenario)
    scenario.gravity.third_body_perturbers = ["sun"]
    assert "attitude.sun_missing" not in _rules(scenario)


@pytest.mark.requires_basilisk
def test_the_run_refuses_what_the_checks_flag():
    """E2E-11: a coarse sun sensor without the Sun, and actuators without an
    attitude mode, passed every check, and then the run stopped."""
    from spacemissionstudio.engine.service import SimulationService, SimulationServiceError

    scenario = _without_the_sun(_template("14"))
    assert "sensors.sun_missing" in _rules(scenario)
    with pytest.raises(SimulationServiceError, match="needs 'sun'"):
        SimulationService(scenario).run()

    scenario = _template("27")
    assert "attitude.no_mode" not in _rules(scenario)
    scenario.spacecraft[0].fsw_mode = None
    assert "attitude.no_mode" in _rules(scenario)
    with pytest.raises(SimulationServiceError, match="fsw_mode is None"):
        SimulationService(scenario).run()


@pytest.mark.requires_basilisk
def test_attitude_gains_too_strong_for_the_step_are_flagged():
    """E2E-12: gains made for a 1 s step, in a run at 30 s, end in a state
    that is not finite. The check says so first, and the run's message names
    the gains and the step. The gains of every template are fine."""
    from spacemissionstudio.engine.service import SimulationService, SimulationServiceError

    for path in sorted((Path(load_scenario.__code__.co_filename).parents[1] / "scenarios" / "templates").glob("*.json")):
        assert "attitude.gains_too_strong" not in _rules(load_scenario(path)), path.name
    scenario = _template("06")
    sc = scenario.spacecraft[0]
    moment = sc.inertia_kg_m2[0]  # [kg*m^2]
    step_s = 30.0
    scenario.sim_settings.dynamics_task_rate_s = step_s
    scenario.sim_settings.record_interval_s = step_s
    scenario.sim_settings.duration_days = 0.2
    sc.omega_bn_b_init_rad_s = [0.01, 0.0, 0.0]
    sc.control_params = {"K": 0.002 * moment, "P": 1.0 * moment / step_s}  # the rate loop alone is stable below P T / I = 2
    assert "attitude.gains_too_strong" not in _rules(scenario)
    sc.control_params = {"K": 0.002 * moment, "P": 4.0 * moment / step_s}
    assert "attitude.gains_too_strong" in _rules(scenario)
    with pytest.raises(SimulationServiceError, match="gains K and P"):
        SimulationService(scenario).run()
