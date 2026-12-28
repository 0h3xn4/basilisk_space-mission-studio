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
"""The pointing jitter of the reaction wheels' imbalance (engine.wheel_jitter,
engine.wheel_jitter_run; review idea I42-06, decisions WJ-1 to WJ-8): the
imbalance and speed each wheel takes, the rigid-hub swing against hand
results and against a Basilisk ``JitterSimple`` run, the pointing budget's
contributors, the engine's wheels and the ``wheel-jitter`` command."""

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio import cli
from spacemissionstudio.engine import pointing_budget, wheel_jitter
from spacemissionstudio.schema import ScenarioValidationError, load_scenario
from spacemissionstudio.schema.budgets import BudgetsConfig, PointingConfig, PointingRequirementConfig, SourcedValue
from spacemissionstudio.schema.scenario import Scenario

TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
TEMPLATE_12 = TEMPLATES / "12_reaction_wheel_momentum_dumping.json"  # four HR12 wheels, three of them turning
TEMPLATE_22 = TEMPLATES / "22_starter_first_leo_satellite.json"


def _spacecraft(path: Path = TEMPLATE_12, change=None):
    data = json.loads(path.read_text(encoding="utf-8"))
    if change is not None:
        change(data["spacecraft"][0])
    return Scenario.from_dict(data).spacecraft[0]


def _one_wheel(params: dict, inertia=(2.0, 0.0, 0.0, 0.0, 3.0, 0.0, 0.0, 0.0, 4.0), com=(0.0, 0.0, 0.0)):
    """Template 22's spacecraft with one custom wheel of ``params``."""
    def change(sc):
        sc["actuators"] = [{"name": "rw-a", "kind": "reaction_wheel",
                            "params": {"gsHat_B": [0.0, 0.0, 1.0], "rw_type": "custom", "Js": 0.01, "u_max": 0.01,
                                       **params}}]
        sc["inertia_kg_m2"] = list(inertia)
        sc["center_of_mass_b_m"] = list(com)
        sc.pop("magnetic_momentum_management", None)
    return _spacecraft(TEMPLATE_22, change)


# -- the imbalance and the speed ---------------------------------------------------------------------------------

def test_the_factory_table_is_what_basilisk_s_rw_factory_gives():
    """Each entry of FACTORY_IMBALANCE equals the U_s and U_d that
    simIncludeRW.rwFactory sets for that type and momentum."""
    from Basilisk.utilities import simIncludeRW

    for (rw_type, momentum), (static, dynamic) in wheel_jitter.FACTORY_IMBALANCE.items():
        factory = simIncludeRW.rwFactory()
        kwargs = {"maxMomentum": momentum} if momentum is not None else {}
        wheel = factory.create(rw_type, [0.0, 0.0, 1.0], **kwargs)
        assert (wheel.U_s, wheel.U_d) == (static, dynamic), rw_type


def test_params_win_over_the_wheel_model_and_a_custom_wheel_has_none():
    """Template 12's rw-1 with U_s in its params keeps the HR12 U_d; rw-2 has both of HR12; a custom wheel has
    no imbalance and no jitter."""
    sc = _spacecraft(change=lambda s: s["actuators"][0]["params"].update({"U_s": 2e-5}))
    first, second = wheel_jitter.wheel_imbalance(sc)[:2]
    assert (first.static_kg_m, first.dynamic_kg_m2) == (2e-5, 2.2e-7)
    assert first.source == ("scenario: sat-1.actuators[rw-1].params.U_s; Basilisk rwFactory: the Honeywell_HR12 "
                            "value")
    assert (second.static_kg_m, second.dynamic_kg_m2) == (1.5e-6, 2.2e-7)
    custom = wheel_jitter.wheel_imbalance(_one_wheel({}))[0]
    assert not custom.has_imbalance and wheel_jitter.wheel_jitter(_one_wheel({})) == []


def test_the_speed_is_the_bias_speed_else_the_start_speed_else_tbd():
    """Template 12: the start speeds, rw-4 TBD; with bias speeds set, a non-zero bias wins over the start speed."""
    sc = _spacecraft()
    assert [w.speed_rpm for w in wheel_jitter.wheel_imbalance(sc)] == [4000.0, 2000.0, 3500.0, None]

    def biased(s):
        s["magnetic_momentum_management"] = {"wheel_speed_biases_rad_s": [0.0, -100.0, 0.0, 50.0]}
    speeds = [w.speed_rpm for w in wheel_jitter.wheel_imbalance(_spacecraft(change=biased))]
    assert speeds == pytest.approx([4000.0, 100.0 * 30.0 / math.pi, 3500.0, 50.0 * 30.0 / math.pi], rel=1e-15)


# -- the rigid-hub swing --------------------------------------------------------------------------------------------

def test_a_dynamic_imbalance_swings_the_hub_by_u_d_over_the_inertia_across_the_spin_axis():
    """U_d 1e-6 kg*m^2 about z, inertia diag(2, 3, 4): 0.5e-6 rad about x,
    1e-6 / 3 about y, none about z, whatever the speed."""
    for rpm in (600.0, 6000.0):
        jitter = wheel_jitter.wheel_jitter(_one_wheel({"U_d": 1e-6, "Omega": rpm}))[0]
        assert jitter.amplitude_rad == pytest.approx((0.5e-6, 1e-6 / 3.0, 0.0), abs=1e-20)
        assert jitter.period_s == pytest.approx(60.0 / rpm, rel=1e-15)
        assert jitter.torque_nm == pytest.approx(1e-6 * (rpm * math.pi / 30.0) ** 2, rel=1e-12)


def test_a_static_imbalance_swings_the_hub_by_its_moment_about_the_centre_of_mass():
    """U_s 1e-5 kg*m on a z wheel, inertia diag(2, 3, 4). Out along x by
    0.4 m from the centre of mass: the force across z gives a torque of
    4e-6 N*m per (rad/s)^2 about z only, 1e-6 rad. Out along z by 0.4 m: the
    turning force gives that torque about x and y, 2e-6 and 4e-6 / 3 rad."""
    params = {"U_s": 1e-5, "rWB_B": [0.5, 0.0, 0.0], "Omega": 3000.0}
    jitter = wheel_jitter.wheel_jitter(_one_wheel(params, com=(0.1, 0.0, 0.0)))[0]
    assert jitter.amplitude_rad == pytest.approx((0.0, 0.0, 1e-6), abs=1e-18)
    params["rWB_B"] = [0.0, 0.0, 0.5]
    jitter = wheel_jitter.wheel_jitter(_one_wheel(params, com=(0.0, 0.0, 0.1)))[0]
    assert jitter.amplitude_rad == pytest.approx((2e-6, 4e-6 / 3.0, 0.0), abs=1e-18)


def test_a_wheel_slower_than_ten_times_the_loop_gets_a_note():
    """Template 12 (fsw_mode set): 10 rpm is well within ten times the
    loop's natural frequency; 4000 rpm is not."""
    slow = _spacecraft(change=lambda s: s["actuators"][0]["params"].update({"Omega": 0.01}))
    notes = wheel_jitter.wheel_jitter(slow)[0].notes
    assert len(notes) == 1 and "natural frequency" in notes[0] and "safe side" in notes[0]
    assert wheel_jitter.wheel_jitter(_spacecraft())[0].notes == ()
    assert "period is TBD" in wheel_jitter.wheel_jitter(_spacecraft())[3].notes[0]


def test_a_basilisk_jitter_simple_run_measures_the_estimate():
    """Template 12's wheels as JitterSimple in a short run of the hub alone
    (rw-4 at 1500 rpm): each tone's measured amplitude about each axis is
    within 2 % of the estimate (and of the wheel's own estimate when it is
    alone at its frequency)."""
    from spacemissionstudio.engine import wheel_jitter_run

    sc = _spacecraft()
    result = wheel_jitter_run.run(sc, {"rw-4": 1500.0})
    assert [t.frequency_hz for t in result.tones] == pytest.approx([25.0, 100.0 / 3.0, 350.0 / 6.0, 200.0 / 3.0])
    single = {j.wheel: j.amplitude_rad for j in wheel_jitter.wheel_jitter(sc)}
    for tone in result.tones:
        assert len(tone.wheels) == 1
        assert tone.estimated_rad == pytest.approx(single[tone.wheels[0]], rel=1e-9)
        assert tone.measured_rad == pytest.approx(tone.estimated_rad, rel=0.02)
    assert result.step_s == pytest.approx(1.0 / (200.0 / 3.0 * 64), rel=1e-5)
    assert result.duration_s == pytest.approx(60.0 / 25.0)
    rows = result.spectrum_rows()
    assert rows[0] == ("Frequency [Hz]", "x [arcsec]", "y [arcsec]", "z [arcsec]") and len(rows) > 100
    peak = int(np.argmax(np.abs(result.spectrum_hz - 25.0) < 0.3))
    assert result.spectrum_rad[peak].max() > 0.0


def test_the_fit_finds_a_known_tone_under_a_drift():
    """A 30 Hz tone on a linear drift: the fit gives its amplitude per axis, and the spectrum peaks at 30 Hz."""
    from spacemissionstudio.engine import wheel_jitter_run

    t = np.linspace(0.0, 2.0, 4001)
    signal = np.column_stack([1e-6 + 3e-7 * t + 2e-6 * np.sin(2 * np.pi * 30.0 * t + 0.3),
                              5e-7 * np.cos(2 * np.pi * 30.0 * t), np.zeros_like(t)])
    amplitudes, rest = wheel_jitter_run.fit_tones(t, signal, [30.0])
    assert amplitudes[0] == pytest.approx([2e-6, 5e-7, 0.0], abs=1e-15)
    hz, spectrum = wheel_jitter_run.spectrum(t, rest)
    assert hz[int(np.argmax(spectrum[:, 0]))] == pytest.approx(30.0, abs=0.5)


def test_the_run_needs_a_wheel_with_an_imbalance_and_a_speed():
    """A wheel with an imbalance but no speed: the run refuses with JitterRunError."""
    from spacemissionstudio.engine import wheel_jitter_run

    with pytest.raises(wheel_jitter_run.JitterRunError, match="no reaction wheel has both"):
        wheel_jitter_run.run(_one_wheel({"U_d": 1e-6}))


# -- the pointing budget --------------------------------------------------------------------------------------------

def test_each_wheel_becomes_a_periodic_sinusoidal_contributor_once():
    """Template 12: one contributor per wheel with the estimate as its spread, sourced values, a TBD period for
    rw-4; it validates, and a second call adds none."""
    sc = _spacecraft()
    pointing = PointingConfig()
    added = wheel_jitter.jitter_contributors(sc, pointing)
    assert [c.name for c in added] == [f"rw-{k} imbalance jitter" for k in (1, 2, 3, 4)]
    first = added[0]
    assert (first.kind, first.behaviour, first.distribution) == ("performance", "periodic", "sinusoidal")
    assert first.mean_arcsec == {}
    expected = wheel_jitter.wheel_jitter(sc)[0].amplitude_arcsec
    assert [first.spread_arcsec[a].value for a in "xyz"] == pytest.approx(expected, rel=1e-5)
    assert "Honeywell_HR12" in first.spread_arcsec["x"].source and "inertia_kg_m2" in first.spread_arcsec["x"].source
    assert first.period_s.value == pytest.approx(60.0 / 4000.0) and "params.Omega" in first.period_s.source
    assert added[3].period_s.placeholder
    pointing.contributors.extend(added)
    pointing.validate("sat-1.budgets", set(), set())
    assert wheel_jitter.jitter_contributors(sc, pointing) == []


def test_the_budget_takes_the_jitter_as_a_sinusoid():
    """One wheel's contributor in an absolute requirement about y at
    0.9973: the deviation is the amplitude over sqrt(2), the value k times
    it; the wheel without a speed makes a relative index TBD."""
    sc = _spacecraft()
    pointing = PointingConfig(requirements=[
        PointingRequirementConfig("APE y", index="absolute", kind="performance", axis="y",
                                  limit_arcsec=SourcedValue(1.0, "spec"), probability=SourcedValue(0.9973, "spec")),
        PointingRequirementConfig("RPE y", index="relative", kind="performance", axis="y",
                                  limit_arcsec=SourcedValue(1.0, "spec"), probability=SourcedValue(0.9973, "spec"),
                                  window_s=SourcedValue(1.0, "spec"))])
    pointing.contributors = wheel_jitter.jitter_contributors(sc, pointing)[:1]
    sc.budgets = BudgetsConfig(pointing=pointing)
    budget = pointing_budget.pointing_budget(sc)
    amplitude = pointing.contributors[0].spread_arcsec["y"].value
    result = budget.result("APE y")
    assert pointing_budget.rad_to_arcsec(result.std_rad) == pytest.approx(amplitude / math.sqrt(2.0), rel=1e-12)
    assert result.status == "met"
    pointing.contributors = wheel_jitter.jitter_contributors(sc, PointingConfig())[3:]
    assert pointing_budget.pointing_budget(sc).result("RPE y").status == "TBD"


# -- the scenario, the engine and the command -----------------------------------------------------------------------

def test_the_scenario_refuses_a_negative_or_non_numeric_imbalance():
    """A negative, a text or a NaN U_d fails the scenario's validation."""
    for value in (-1e-6, "a lot", float("nan")):
        data = json.loads(TEMPLATE_12.read_text(encoding="utf-8"))
        data["spacecraft"][0]["actuators"][0]["params"]["U_d"] = value
        with pytest.raises(ScenarioValidationError, match=r"params\['U_d'\] must be a finite number >= 0"):
            Scenario.from_dict(data).validate()


def test_the_engine_sets_the_imbalance_on_the_wheel_and_journals_it():
    """build_reaction_wheels: U_s and U_d of params replace the type's; the
    build journal names them as scenario fields."""
    from Basilisk.utilities import SimulationBaseClass, macros

    from spacemissionstudio.engine import build_journal, fsw

    sc = _spacecraft(change=lambda s: s["actuators"][1]["params"].update({"U_s": 3e-6, "U_d": 4e-7}))
    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("p").addTask(sim.CreateNewTask("t", macros.sec2nano(1.0)))
    from Basilisk.simulation import spacecraft

    body = spacecraft.Spacecraft()
    wheels = [a for a in sc.actuators if a.kind == "reaction_wheel"]
    with build_journal.recording(build_journal.BuildJournal()) as journal:
        factory, _effector, _msg = fsw.build_reaction_wheels(sim, "t", "sat", body, wheels, indices=[0, 1, 2, 3])
    payloads = list(factory.rwList.values())
    assert (payloads[0].U_s, payloads[0].U_d) == (1.5e-6, 2.2e-7)
    assert (payloads[1].U_s, payloads[1].U_d) == (3e-6, 4e-7)
    entries = [e for e in journal.entries if e.attribute.endswith("U_s")]
    assert any(e.source == build_journal.FIELD and "params.U_s" in e.detail and e.value == 3e-6 for e in entries)


def test_the_wheel_jitter_command_prints_the_estimate_and_refuses_options_it_cannot_use(tmp_path, capsys):
    """wheel-jitter prints the table; --speed without --run, an unknown wheel and a spacecraft without wheels
    exit 1."""
    assert cli.main(["wheel-jitter", str(TEMPLATE_12)]) == 0
    out = capsys.readouterr().out
    assert "sat-1: wheel imbalance jitter, 4 of 4 wheel(s) with an imbalance" in out
    assert "x [arcsec]" in out and "rw-4" in out and "period is TBD" in out
    assert cli.main(["wheel-jitter", str(TEMPLATE_12), "--speed", "rw-4=1500"]) == 1
    assert "need --run" in capsys.readouterr().err
    assert cli.main(["wheel-jitter", str(TEMPLATE_12), "--run", "--speed", "rw-9=1500"]) == 1
    assert "must be WHEEL=RPM" in capsys.readouterr().err
    path = tmp_path / "no_wheels.json"
    data = json.loads(TEMPLATE_22.read_text(encoding="utf-8"))
    data["spacecraft"][0]["actuators"] = []
    data["spacecraft"][0].pop("magnetic_momentum_management", None)
    path.write_text(json.dumps(data), encoding="utf-8")
    assert cli.main(["wheel-jitter", str(path)]) == 1
    assert "has no reaction wheel" in capsys.readouterr().err


def test_the_wheel_jitter_command_runs_and_writes_the_spectrum(tmp_path, capsys):
    """wheel-jitter --run prints the measured tones beside the estimate and writes the spectrum CSV."""
    spectrum = tmp_path / "spectrum.csv"
    assert cli.main(["wheel-jitter", str(TEMPLATE_12), "--run", "--speed", "rw-4=1500", "--spectrum",
                     str(spectrum)]) == 0
    out = capsys.readouterr().out
    assert "measured in a Basilisk run" in out and "Estimate x/y/z [arcsec]" in out
    assert spectrum.read_text(encoding="utf-8").startswith("Frequency [Hz],x [arcsec],y [arcsec],z [arcsec]\n")


def test_the_templates_do_not_set_an_imbalance():
    """WJ-7: no template sets U_s, U_d or RWModel, so their runs stay as
    they were."""
    for path in sorted(TEMPLATES.glob("*.json")):
        scenario = load_scenario(path)
        for sc in scenario.spacecraft:
            for actuator in sc.actuators:
                assert not {"U_s", "U_d", "RWModel"} & set(actuator.params), (path.name, actuator.name)


def test_report_lines_say_where_each_value_comes_from():
    """The report names each wheel's imbalance source; a spacecraft with no imbalance gets the title line only."""
    lines = wheel_jitter.report_lines(_spacecraft())
    assert any("rw-1: imbalance from Basilisk rwFactory: the Honeywell_HR12 value" in line for line in lines)
    sc = copy.deepcopy(_one_wheel({}))
    assert wheel_jitter.report_lines(sc) == [f"{sc.name}: wheel imbalance jitter, 0 of 1 wheel(s) with an imbalance"]


# -- flexible solar arrays and harmonics (WJ-9, WJ-10) ---------------------------------------------------------------

def _flexible(rpm: float):
    """Template 27's spacecraft (two 0.2 Hz wings) with its first wheel at
    ``rpm`` and a dynamic imbalance of 1e-6 kg*m^2."""
    def change(sc):
        sc["actuators"][0]["params"].update({"Omega": rpm, "U_d": 1e-6})
    return _spacecraft(TEMPLATES / "27_flexible_solar_arrays.json", change)


def test_with_flexible_arrays_the_swing_follows_the_rigid_spacecraft_the_resonance_and_the_hinged_panels():
    """Far below the wings' mode the hub swings as the rigid spacecraft with
    its wings (the flight software's inertia), near the coupled mode
    (0.246 Hz, as template 27's wings ring) it swings more than ten times as
    much, and at the hub-fixed 0.2 Hz the wings hold it nearly still about
    the axis they couple to (x); far above, the swing is that of the spacecraft with
    each wing free on its hinge."""
    from spacemissionstudio.engine.solar_arrays import fsw_inertia_kg_m2

    slow = _flexible(0.06)  # [rpm] 0.001 Hz
    jitter = wheel_jitter.wheel_jitter(slow)[0]
    u, v = wheel_jitter.torque_vectors(jitter.imbalance, slow.center_of_mass_b_m)
    inertia = np.asarray(fsw_inertia_kg_m2(slow)).reshape(3, 3)
    rigid = np.hypot(np.linalg.solve(inertia, u), np.linalg.solve(inertia, v))
    assert jitter.flexible and jitter.amplitude_rad == pytest.approx(tuple(rigid), rel=1e-4)
    resonant = wheel_jitter.wheel_jitter(_flexible(0.246 * 60.0))[0]
    assert max(resonant.amplitude_rad) > 10.0 * max(rigid)
    assert any("flexing raises the swing" in note for note in resonant.notes)
    held = wheel_jitter.wheel_jitter(_flexible(0.2 * 60.0))[0]
    assert held.amplitude_rad[0] < 0.05 * rigid[0]  # about x, which the wings' flexing couples to
    fast = wheel_jitter.wheel_jitter(_flexible(6000.0))[0]
    assert fast.amplitude_rad == pytest.approx(wheel_jitter.wheel_jitter(_flexible(60000.0))[0].amplitude_rad,
                                               rel=1e-3)


def test_with_flexible_arrays_and_no_speed_the_swing_is_the_hub_s_with_a_note():
    """Without a speed the arrays' modes cannot be placed: the rigid hub's
    swing, and a note that says so."""
    sc = _spacecraft(TEMPLATES / "27_flexible_solar_arrays.json")
    jitter = wheel_jitter.wheel_jitter(sc)[0]
    assert not jitter.flexible
    assert jitter.amplitude_rad == pytest.approx(
        wheel_jitter.amplitude_rad(jitter.imbalance, sc.inertia_kg_m2, sc.center_of_mass_b_m))
    assert any("flexing is left out" in note for note in jitter.notes)


def test_a_harmonic_swings_the_rigid_hub_by_its_imbalance_over_its_ratio_squared():
    """A harmonic at 2x speed with U_d 1e-6 kg*m^2 swings the hub a quarter
    as much as a fundamental of that imbalance, at half its period; a wheel
    with harmonics only has a jitter too."""
    jitter = wheel_jitter.wheel_jitter(_one_wheel({"U_d": 1e-6, "Omega": 600.0,
                                                   "U_harmonics": [[2.0, 0.0, 1e-6]]}))[0]
    harmonic, = jitter.harmonics
    assert harmonic.ratio == 2.0 and harmonic.period_s == pytest.approx(jitter.period_s / 2.0)
    assert harmonic.amplitude_rad == pytest.approx(tuple(a / 4.0 for a in jitter.amplitude_rad), rel=1e-12)
    only = wheel_jitter.wheel_jitter(_one_wheel({"Omega": 600.0, "U_harmonics": [[3.0, 0.0, 9e-6]]}))
    assert len(only) == 1 and only[0].amplitude_rad == (0.0, 0.0, 0.0)
    assert only[0].harmonics[0].amplitude_rad == pytest.approx((0.5e-6, 1e-6 / 3.0, 0.0), abs=1e-18)


def test_each_harmonic_is_a_contributor_of_its_own_and_the_report_lists_it():
    """The fundamental and each harmonic are periodic contributors, the
    harmonic named "at 2x speed" with its own period; a wheel with
    harmonics only adds no empty fundamental; the report has a row per
    harmonic."""
    sc = _one_wheel({"U_d": 1e-6, "Omega": 600.0, "U_harmonics": [[2.0, 0.0, 1e-6]]})
    added = wheel_jitter.jitter_contributors(sc, PointingConfig())
    assert [c.name for c in added] == ["rw-a imbalance jitter", "rw-a imbalance jitter at 2x speed"]
    assert added[1].period_s.value == pytest.approx(60.0 / 1200.0)
    assert "U_harmonics" in added[1].spread_arcsec["x"].source
    only = _one_wheel({"Omega": 600.0, "U_harmonics": [[2.0, 0.0, 1e-6]]})
    assert [c.name for c in wheel_jitter.jitter_contributors(only, PointingConfig())] == [
        "rw-a imbalance jitter at 2x speed"]
    lines = wheel_jitter.report_lines(sc)
    assert any(line.strip().startswith("x2") for line in lines)
    assert any("params U_harmonics" in line for line in lines)


def test_bad_harmonics_are_refused_and_the_wheel_factory_never_sees_them():
    """A ratio of 1 or 0, a negative coefficient, a short entry or a text
    are refused; the engine leaves U_harmonics out of rwFactory.create()."""
    from spacemissionstudio.engine import fsw

    for value in ([[1.0, 0.0, 1e-6]], [[0.0, 0.0, 1e-6]], [[2.0, -1e-6, 0.0]], [[2.0, 1e-6]], "many"):
        data = json.loads(TEMPLATE_12.read_text(encoding="utf-8"))
        data["spacecraft"][0]["actuators"][0]["params"]["U_harmonics"] = value
        with pytest.raises(ScenarioValidationError, match=r"params\['U_harmonics'\] must be a list of"):
            Scenario.from_dict(data).validate()
    params = {"gsHat_B": [0.0, 0.0, 1.0], "rw_type": "custom", "U_harmonics": [[2.0, 0.0, 1e-6]], "Js": 0.01}
    assert "U_harmonics" not in fsw._coerce_rw_kwargs(params)


# -- rotor modes (second-pass review idea I42-38, decisions WJ-11 to WJ-14) ---------------------------------------

_ROCKING = {"rocking_mode_hz": 10.0, "rocking_damping": 0.02, "rotor_inertia_ratio": 0.5}


def test_the_radial_gain_is_one_far_below_its_mode_peaks_at_it_and_falls_above_it():
    """G_r of a 10 Hz radial mode with 2 % damping: 1 at rest, sqrt(1 + 4 z^2) / (2 z) at the mode, and the
    hand value (1 + 2iz r) / (1 - r^2 + 2iz r) at three times the mode."""
    modes = wheel_jitter.RotorModes(radial_hz=10.0, radial_damping=0.02)
    mode = 2.0 * math.pi * 10.0
    assert modes.radial_gain(0.0) == pytest.approx(1.0)
    assert abs(modes.radial_gain(mode)) == pytest.approx(math.sqrt(1.0 + 4.0 * 0.02 ** 2) / 0.04)
    assert modes.radial_gain(3.0 * mode) == pytest.approx((1.0 + 0.12j) / (1.0 - 9.0 + 0.12j))
    assert wheel_jitter.RotorModes(rocking_hz=10.0, rocking_damping=0.02).radial_gain(mode) == 1.0


def test_the_rocking_gain_has_the_gyroscopic_term_of_the_whirl():
    """The imbalance's forward whirl resonates at r = 1 / sqrt(1 - p) for a long rotor (p < 1) and not at all
    for a flat disc (p = 2); a backward whirl softens instead."""
    long_rotor = wheel_jitter.RotorModes(rocking_hz=10.0, rocking_damping=0.02, inertia_ratio=0.5)
    mode = 2.0 * math.pi * 10.0
    speed = mode / math.sqrt(0.5)
    resonance = abs(long_rotor.rocking_gain(speed, speed))
    assert resonance == pytest.approx(abs((1.0 + 0.04j * math.sqrt(2.0)) / (0.04j * math.sqrt(2.0))))
    assert resonance > 15.0
    disc = wheel_jitter.RotorModes(rocking_hz=10.0, rocking_damping=0.02, inertia_ratio=2.0)
    assert max(abs(disc.rocking_gain(s, s)) for s in np.linspace(1.0, 10.0 * mode, 400)) <= 1.0 + 1e-9
    r = 0.8
    assert long_rotor.rocking_gain(r * mode, r * mode, whirl=-1) == pytest.approx(
        (1.0 + 0.032j) / (1.0 - r * r - 0.5 * r * r + 0.032j))


def test_rotor_modes_scale_the_rigid_swing_and_the_torque_by_the_gain():
    """A wheel with only a dynamic imbalance at 600 rpm with a 10 Hz rocking mode (p 0.5): the swing and the
    torque are |G_t| times those without the mode, and a note gives the factor."""
    plain = wheel_jitter.wheel_jitter(_one_wheel({"U_d": 1e-6, "Omega": 600.0}))[0]
    raised = wheel_jitter.wheel_jitter(_one_wheel({"U_d": 1e-6, "Omega": 600.0, **_ROCKING}))[0]
    omega = 600.0 / wheel_jitter.RPM_PER_RAD_S
    gain = abs(wheel_jitter.RotorModes(None, 0.0, 10.0, 0.02, 0.5).rocking_gain(omega, omega))
    assert gain == pytest.approx(abs(1.0 / (0.5 + 0.04j) * (1.0 + 0.04j)))
    assert raised.amplitude_rad == pytest.approx(tuple(gain * a for a in plain.amplitude_rad), rel=1e-12)
    assert raised.torque_nm == pytest.approx(gain * plain.torque_nm, rel=1e-12)
    assert any("rotor modes" in note and f"{gain:.3g} times" in note for note in raised.notes)


def test_a_radial_mode_raises_the_static_imbalance_s_swing():
    """A static imbalance 0.1 m off the centre of mass at 600 rpm on a 10 Hz radial mode: the rigid swing is
    |G_r| times the one without it."""
    params = {"U_s": 1e-5, "rWB_B": [0.1, 0.0, 0.0], "Omega": 600.0}
    plain = wheel_jitter.wheel_jitter(_one_wheel(params))[0]
    raised = wheel_jitter.wheel_jitter(_one_wheel({**params, "radial_mode_hz": 10.0, "radial_damping": 0.02}))[0]
    gain = abs(wheel_jitter.RotorModes(radial_hz=10.0, radial_damping=0.02).radial_gain(2.0 * math.pi * 10.0))
    assert raised.amplitude_rad == pytest.approx(tuple(gain * a for a in plain.amplitude_rad), rel=1e-12)


def test_a_harmonic_takes_the_larger_swing_of_a_forward_and_a_backward_whirl():
    """A second harmonic of a dynamic imbalance on a rocking mode: the swing is the larger of the two whirls'
    (WJ-12), here the backward one, which softens towards the harmonic's frequency."""
    params = {"Omega": 300.0, "U_harmonics": [[2.0, 0.0, 1e-6]], **_ROCKING}
    jitter = wheel_jitter.wheel_jitter(_one_wheel(params))[0]
    plain = wheel_jitter.wheel_jitter(_one_wheel({"Omega": 300.0, "U_harmonics": [[2.0, 0.0, 1e-6]]}))[0]
    modes = wheel_jitter.RotorModes(None, 0.0, 10.0, 0.02, 0.5)
    omega = 300.0 / wheel_jitter.RPM_PER_RAD_S
    forward, backward = (abs(modes.rocking_gain(2.0 * omega, omega, whirl)) for whirl in (1, -1))
    assert backward > forward
    assert jitter.harmonics[0].amplitude_rad == pytest.approx(
        tuple(backward * a for a in plain.harmonics[0].amplitude_rad), rel=1e-12)


def test_without_a_speed_the_rotor_modes_are_left_out_with_a_note():
    """No speed: the swing is the one without the modes, and a note says the modes are left out."""
    plain = wheel_jitter.wheel_jitter(_one_wheel({"U_d": 1e-6}))[0]
    jitter = wheel_jitter.wheel_jitter(_one_wheel({"U_d": 1e-6, **_ROCKING}))[0]
    assert jitter.amplitude_rad == plain.amplitude_rad and jitter.torque_nm is None
    assert any("rotor modes are left out" in note for note in jitter.notes)


def test_rotor_modes_reach_the_contributor_s_source_and_the_report():
    """The contributor's source and the report name the rotor modes when the swing includes them."""
    sc = _one_wheel({"U_d": 1e-6, "Omega": 600.0, **_ROCKING})
    added = wheel_jitter.jitter_contributors(sc, PointingConfig())
    assert "with the rotor modes of rw-a (rocking mode 10 Hz at rest" in added[0].spread_arcsec["x"].source
    assert any("rotor modes of the wheels that have them" in line for line in wheel_jitter.report_lines(sc))


def test_bad_rotor_modes_are_refused_and_the_wheel_factory_never_sees_them():
    """A mode without its damping, a damping out of (0, 1), an inertia ratio above 2, a damping without its
    mode and a zero frequency are refused; the engine leaves the keys out of rwFactory.create()."""
    from spacemissionstudio.engine import fsw

    cases = (({"radial_mode_hz": 50.0}, "params\\['radial_damping'\\] is needed"),
             ({"radial_mode_hz": 50.0, "radial_damping": 1.5}, "must be a damping ratio"),
             ({**_ROCKING, "rotor_inertia_ratio": 2.5}, "at most 2"),
             ({"rocking_damping": 0.02}, "params\\['rocking_damping'\\] needs params\\['rocking_mode_hz'\\]"),
             ({"rocking_mode_hz": 0.0, "rocking_damping": 0.02, "rotor_inertia_ratio": 1.0}, "frequency > 0"))
    for change, message in cases:
        data = json.loads(TEMPLATE_12.read_text(encoding="utf-8"))
        data["spacecraft"][0]["actuators"][0]["params"].update(change)
        with pytest.raises(ScenarioValidationError, match=message):
            Scenario.from_dict(data).validate()
    data = json.loads(TEMPLATE_12.read_text(encoding="utf-8"))
    data["spacecraft"][0]["actuators"][0]["params"].update({"radial_mode_hz": 50.0, "radial_damping": 0.03,
                                                            **_ROCKING})
    Scenario.from_dict(data).validate()
    assert set(wheel_jitter.ROTOR_MODE_KEYS) <= set(fsw._RW_ESTIMATE_ONLY)
    params = {"gsHat_B": [0.0, 0.0, 1.0], "rw_type": "custom", "Js": 0.01, "radial_mode_hz": 50.0,
              "radial_damping": 0.03, **_ROCKING}
    assert not set(wheel_jitter.ROTOR_MODE_KEYS) & set(fsw._coerce_rw_kwargs(params))


def test_the_basilisk_run_leaves_the_rotor_modes_out_and_says_so():
    """JitterSimple has no rotor modes: the run of a wheel with them measures the swing without them, matching
    the estimate it prints beside it, and its report names the wheel."""
    from spacemissionstudio.engine import wheel_jitter_run

    result = wheel_jitter_run.run(_one_wheel({"U_d": 1e-6, "Omega": 600.0, **_ROCKING}), periods=20)
    assert result.with_modes == ("rw-a",)
    tone = result.tones[0]
    assert tone.measured_rad == pytest.approx(tone.estimated_rad, rel=0.02, abs=1e-10)
    assert any("rotor modes left out here" in line and "rw-a" in line
               for line in wheel_jitter_run.report_lines(result))
