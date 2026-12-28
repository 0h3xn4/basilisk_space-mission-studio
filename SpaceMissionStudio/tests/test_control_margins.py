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
"""Control margins (``analyses.control_margins``, 42 review I42-03): the
predicted delay margin against its definition, the judging of a run, the
search against a stub, and the full test on a fast loop, whose measured
delay margin must be within one flight software step of the prediction."""

import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.analyses import control_margins as cm
from spacemissionstudio.schema import load_scenario

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


def _fast_loop(step_s: float = 0.1):
    """Template 06 made an inertial-pointing rigid body, I 1 kg*m^2, K 1,
    P 0.7: crossover 0.77 rad/s, phase margin 65 deg, delay margin 1.47 s."""
    scenario = load_scenario(_TEMPLATES / "06_attitude_pointing_basic.json")
    sc = scenario.spacecraft[0]
    # the template's wings turn and swing: not the rigid body of the hand calculation
    sc.solar_arrays, sc.model.joints = [], []
    sc.fsw_mode, sc.fsw_params = "inertial3D", {"sigma_R0N": [0.0, 0.0, 0.0]}
    sc.inertia_kg_m2 = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]  # [kg*m^2]
    sc.control_params = {"K": 1.0, "P": 0.7}
    sc.sigma_bn_init = [0.01, 0.0, 0.0]
    scenario.sim_settings.dynamics_task_rate_s = step_s  # [s]
    return scenario


def test_the_predicted_delay_margin_is_the_phase_margin_over_the_crossover():
    """At w_c the open loop (P s + K/4) / (I s^2) has magnitude 1 and the
    phase -180 deg + PM; the delay margin is PM / w_c."""
    k, p, inertia = 1.0, 0.7, 1.0  # [N*m], [N*m*s], [kg*m^2]
    prediction = cm.predicted_delay_margin("x", k, p, inertia)
    s = 1j * prediction.crossover_rad_s
    loop = (p * s + k / 4.0) / (inertia * s * s)
    assert abs(loop) == pytest.approx(1.0)
    assert math.degrees(np.angle(loop)) + 180.0 == pytest.approx(prediction.phase_margin_deg)
    assert prediction.delay_margin_s == pytest.approx(math.radians(prediction.phase_margin_deg)
                                                      / prediction.crossover_rad_s)
    assert prediction.delay_margin_s == pytest.approx(1.4742, abs=1e-4)
    assert cm.predicted_delay_margin("x", 0.0, p, inertia) is None


def test_a_run_is_stable_when_its_error_dies_away_or_stays_at_the_floor():
    """Decaying: stable; growing or steady oscillation: unstable; NaN:
    unstable; below the floor: stable."""
    t = np.linspace(0.0, 100.0, 1001)
    wave = np.abs(np.sin(2.0 * t))
    assert cm.judge(t, np.exp(-0.05 * t) * wave, 0.0, 1e-6)[0]
    assert not cm.judge(t, np.exp(0.01 * t) * wave, 0.0, 1e-6)[0]
    assert not cm.judge(t, wave, 0.0, 1e-6)[0]
    assert cm.judge(t, 1e-3 * wave, 0.0, 2e-3)[3] == "settled to the noise floor"
    bad = wave.copy()
    bad[500] = np.nan
    assert cm.judge(t, bad, 0.0, 1e-6)[:1] == (False,)
    assert cm.judge([], [], 0.0, 1e-6)[0] is False


def test_only_a_spacecraft_with_an_attitude_controller_is_tested():
    """Template 01 (orbit only, no pointing mode) has none; template 07 has
    sat-1, whose read-out comes without a run."""
    assert cm.controlled_spacecraft(load_scenario(_TEMPLATES / "01_two_body_circular_orbit.json")) == []
    scenario = load_scenario(_TEMPLATES / "07_attitude_pointing_with_adcs_hardware.json")
    assert cm.controlled_spacecraft(scenario) == ["sat-1"]
    with pytest.raises(cm.ControlMarginsError):
        cm.prepare(scenario, "nobody")
    prepared = cm.prepare(scenario, "sat-1")
    assert prepared.step_s == 1.0 and len(prepared.responses) == 3 and len(prepared.predictions) == 3
    assert prepared.predicted_delay_margin_s == pytest.approx(18.98, abs=0.01)
    with pytest.raises(cm.ControlMarginsError):
        cm.control_margins(scenario, "sat-1", max_gain=0.5)


def test_the_search_brackets_the_margins_it_is_given(monkeypatch):
    """A stub loop unstable above gain 3 and at 9 steps of delay or more:
    the gain search ends within 0.5 dB of 3 and the delay search on 8
    stable, 9 unstable; the progress names each run and Cancel stops."""
    scenario = _fast_loop()

    def stub(_scenario, _name, gain, delay_steps, duration_s, _responses, _run=None):
        t = np.linspace(0.0, duration_s, 2001)
        rate = 0.05 if gain > 3.0 or delay_steps >= 9 else -0.05  # [1/s]
        return list(t), list(np.exp(rate * (t - t[0])) * np.abs(np.sin(t)) * 0.01), ""

    monkeypatch.setattr(cm, "run_trial", stub)
    seen = []
    result = cm.control_margins(scenario, "sat-1", progress=lambda text, done: seen.append((done, text)))
    assert 20.0 * math.log10(result.gain_margin) <= 20.0 * math.log10(3.0) < 20.0 * math.log10(result.gain_unstable)
    assert 20.0 * math.log10(result.gain_unstable / result.gain_margin) <= cm.GAIN_RESOLUTION_DB
    assert result.low_gain_unstable is None and result.low_gain_margin == pytest.approx(0.25)
    assert (result.delay_margin_steps, result.delay_unstable_steps) == (8, 9)
    assert result.delay_margin_s == pytest.approx(0.8)
    assert [done for done, _text in seen] == list(range(1, len(result.trials) + 1))
    rows = dict((label, value) for label, value, _unit in result.summary_rows())
    assert rows["Delay margin"] == "0.8" and rows["Gain margin (lower)"] == "< -12"
    record = result.to_record()
    assert record["delay_margin_s"] == pytest.approx(0.8) and len(record["trials"]) == len(result.trials)
    with pytest.raises(cm.Cancelled):
        cm.control_margins(scenario, "sat-1", cancelled=lambda: True)


def test_the_measured_delay_margin_is_within_one_step_of_the_prediction():
    """The fast loop at a 0.1 s step: the largest stable delay found is
    within one step of the predicted 1.47 s, and one step more is unstable;
    no instability up to gain 2."""
    pytest.importorskip("Basilisk")
    result = cm.control_margins(_fast_loop(), "sat-1", max_gain=2.0, min_gain=0.5)
    predicted = result.predicted_delay_margin_s
    assert abs(result.delay_margin_s - predicted) <= result.step_s
    assert result.delay_unstable_steps == result.delay_margin_steps + 1
    assert result.gain_unstable is None and result.gain_margin == pytest.approx(2.0)
    assert result.trials[0].kind == "baseline" and result.trials[0].stable
    assert any("no instability up to gain 2" in note for note in result.notes)
