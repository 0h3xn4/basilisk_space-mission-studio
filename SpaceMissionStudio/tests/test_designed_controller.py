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
"""A user's own controller, designed in a table (``schema.designed_controller``,
``engine.designed_controller``, decisions CTL-7 and CTL-8): what the scenario
file keeps, what the checks refuse, and the calculated loop against theory.
The runs of the module itself are in cpp/tests/test_native_designed_controller.py."""

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import control_gains, controller_extension
from spacemissionstudio.engine import designed_controller as engine
from spacemissionstudio.schema import CURRENT_SCHEMA_VERSION, ScenarioValidationError, load_scenario
from spacemissionstudio.schema import flight_software as fs
from spacemissionstudio.schema.designed_controller import (DesignedControllerConfig, StateSpaceConfig,
                                                           TorqueFilterConfig, matrix_of_text, text_of_matrix)

_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "07_attitude_pointing_with_adcs_hardware.json")
_SPHERE = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]  # [kg*m^2]
_BODY = [1.0, 0.05, 0.0, 0.05, 1.2, 0.0, 0.0, 0.0, 0.8]  # [kg*m^2]


def _pd(w: float = 0.5, damping: float = 0.7, inertia=None) -> DesignedControllerConfig:
    """Gains per axis for the natural frequency ``w`` [rad/s]."""
    return DesignedControllerConfig(**engine.gains_for(inertia or _SPHERE, w / (2.0 * math.pi), damping))


def _scenario(design: DesignedControllerConfig):
    scenario = load_scenario(_TEMPLATE)
    scenario.spacecraft[0].flight_software = fs.FlightSoftwareConfig([fs.FswModuleConfig(fs.DESIGNED, design=design)])
    return scenario


# -- the scenario file ---------------------------------------------------------------------------------------------

_DESIGNS = {
    "axes": DesignedControllerConfig(kp=[0.1, 0.2, 0.3], kd=[1.0, 2.0, 3.0], ki=[0.01, 0.0, 0.0],
                                     filters=[TorqueFilterConfig("low_pass", 0.1),
                                              TorqueFilterConfig("lead_lag", 0.05, "xz", pole_hz=0.2)],
                                     deadband_deg=[0.1] * 3, deadband_rate_deg_s=[0.01] * 3, gyroscopic=False),
    "matrix": DesignedControllerConfig("matrix", matrix=[[0.1, 0, 0, 1, 0, 0], [0, 0.1, 0, 0, 1, 0], [0, 0, 0.1, 0, 0, 1]]),
    "states": DesignedControllerConfig("states", states=StateSpaceConfig(
        a=[[-1.0]], b=[[1, 0, 0, 0, 0, 0]], c=[[0.1], [0], [0]], d=[[0.1, 0, 0, 1, 0, 0]] * 3)),
}


@pytest.mark.parametrize("name", _DESIGNS)
def test_a_design_is_the_same_after_saving_and_opening(tmp_path, name):
    """Each law comes back as it was, and the file has only what differs
    from the defaults."""
    path = tmp_path / "s.json"
    _scenario(_DESIGNS[name]).save(path)
    assert load_scenario(path).spacecraft[0].flight_software.chain[0].design == _DESIGNS[name]
    saved = json.loads(path.read_text(encoding="utf-8"))["spacecraft"][0]["flight_software"]["chain"][0]["design"]
    assert saved["law"] == name
    assert "known_torque_n_m" not in saved
    assert "reference_acceleration" not in saved


def test_an_older_file_opens_with_nothing_added(tmp_path):
    """The new part is optional: a file of the version before opens, and is
    the same scenario as the file of today."""
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    data["schema_version"] = CURRENT_SCHEMA_VERSION - 1
    path = tmp_path / "old.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    old = load_scenario(path)
    assert old.schema_version == CURRENT_SCHEMA_VERSION
    assert old == load_scenario(_TEMPLATE)


_REFUSED = [
    ({"law": "pid"}, "law"),
    ({"kp": [0.0] * 3}, "kp needs a gain"),
    ({"kp": [1.0, 1.0]}, "kp must be three numbers"),
    ({"kd": [1.0, -1.0, 1.0]}, "kd must be three numbers"),
    ({"kd": [1.0, float("nan"), 1.0]}, "kd must be three numbers"),
    ({"deadband_deg": [1.0, 0.0, 0.0]}, "deadband about x needs both"),
    ({"gyroscopic": 1}, "gyroscopic must be true or false"),
    ({"law": "matrix"}, "matrix must have 3 rows of 6 or 9"),
    ({"law": "matrix", "matrix": [[1.0] * 6, [1.0] * 6, [1.0] * 5]}, "matrix must have 3 rows"),
    ({"law": "states"}, "needs the matrices"),
    ({"law": "states", "states": StateSpaceConfig()}, "one for each state"),
    ({"law": "states", "states": StateSpaceConfig([[0.0]], [[0.0] * 5], [[0.0]] * 3)}, r"states: b must have 1 rows of 6"),
    ({"filters": [TorqueFilterConfig("band", 1.0)]}, r"filters\[0\]: kind"),
    ({"filters": [TorqueFilterConfig("low_pass", 0.0)]}, "frequency_hz must be more than 0 Hz"),
    ({"filters": [TorqueFilterConfig("notch", 1.0, depth=1.0)]}, "depth"),
    ({"filters": [TorqueFilterConfig("notch", 1.0, "xx")]}, "axes"),
    ({"filters": [TorqueFilterConfig("lead_lag", 1.0)]}, "pole_hz must be more than 0"),
    ({"filters": [TorqueFilterConfig("low_pass", 0.1)] * 9}, "more than 8"),
]


@pytest.mark.parametrize("values, reason", _REFUSED, ids=[reason[:28] for _values, reason in _REFUSED])
def test_what_no_controller_can_be_is_refused(values, reason):
    """The refusal names the field."""
    design = _pd()
    for name, value in values.items():
        setattr(design, name, value)
    with pytest.raises(ScenarioValidationError, match=reason):
        _scenario(design).validate()


def test_a_chain_has_one_own_controller_at_most_and_it_needs_its_table():
    """Two would fight over the torque, and one without a table has no law."""
    scenario = _scenario(_pd())
    section = scenario.spacecraft[0].flight_software
    section.chain[0].design = None
    with pytest.raises(ScenarioValidationError, match="design"):
        scenario.validate()
    section.chain = [fs.FswModuleConfig(fs.DESIGNED, design=_pd()) for _ in range(2)]
    with pytest.raises(ScenarioValidationError, match=fs.DESIGNED):
        scenario.validate()


@pytest.mark.parametrize("text", ["1 2; 3 4", "[1, 2; 3, 4]", "[[1, 2], [3, 4]]", "1\t2\n3\t4\n", "[1 ...\n 2\n 3 4]",
                                  "[[1. 2.]\n [3. 4.]]"])
def test_a_matrix_is_read_in_the_forms_people_paste(text):
    """MATLAB's, Python's, NumPy's and a spreadsheet's."""
    assert matrix_of_text(text) == [[1.0, 2.0], [3.0, 4.0]]


def test_the_text_of_a_matrix_keeps_every_figure_and_names_what_is_no_number():
    """Text and matrix are the same to the last bit."""
    rows = [[0.1, 1.0 / 3.0], [1e-17, -2.5e300]]
    assert matrix_of_text(text_of_matrix(rows)) == rows
    with pytest.raises(ValueError, match="'k1' is not a number"):
        matrix_of_text("1 k1")


# -- the filters and the table of the law ----------------------------------------------------------------------------


def _answer(values, frequency_hz: float, step_s: float) -> complex:
    b0, b1, b2, a1, a2 = values
    back = np.exp(-2j * math.pi * frequency_hz * step_s)
    return (b0 + b1 * back + b2 * back**2) / (1.0 + a1 * back + a2 * back**2)


def test_each_filter_is_what_its_name_says_at_its_own_frequency():
    """A corner of -3 dB and -45 or -90 degrees, a notch of its depth, a lead
    of its two frequencies; none changes a steady torque."""
    step, f = 0.1, 0.8  # [s], [Hz]
    first, second, notch, lead = (engine.filter_coefficients(c, step) for c in (
        TorqueFilterConfig("low_pass", f), TorqueFilterConfig("low_pass_2", f, damping=math.sqrt(0.5)),
        TorqueFilterConfig("notch", f, damping=0.2, depth=0.05), TorqueFilterConfig("lead_lag", f, pole_hz=4.0 * f)))
    assert _answer(first, f, step) == pytest.approx((1.0 - 1.0j) / 2.0)
    assert _answer(second, f, step) == pytest.approx(-1.0j * math.sqrt(0.5))
    assert _answer(notch, f, step) == pytest.approx(0.05)
    middle = _answer(lead, 2.0 * f, step)  # where a lead of 4 has its largest phase, and a gain of 2
    assert abs(middle) == pytest.approx(2.0)
    assert math.degrees(np.angle(middle)) == pytest.approx(math.degrees(math.asin(0.6)))
    for values in (first, second, notch, lead):
        assert abs(_answer(values, 0.0, step)) == pytest.approx(1.0)


def test_a_filter_or_a_matrix_that_does_not_fit_the_step_is_refused():
    """A corner above half the flight software's rate, and matrices made for
    another step."""
    design = _pd()
    design.filters = [TorqueFilterConfig("low_pass", 6.0)]
    with pytest.raises(ValueError, match="6 Hz needs a step shorter than"):
        engine.table(design, 0.1)
    design = copy.deepcopy(_DESIGNS["states"])
    design.states.sample_time_s = 0.2
    with pytest.raises(ValueError, match="for a step of 0.2 s"):
        engine.table(design, 0.1)


def test_a_state_space_is_the_same_law_as_the_filter_it_describes():
    """A low-pass filter on PD gains, given as continuous matrices, has the
    loop of the gains with the filter of the table."""
    design = _pd()
    design.filters = [TorqueFilterConfig("low_pass", 0.5)]
    w, kp, kd = math.pi, design.kp[0], design.kd[0]
    states = DesignedControllerConfig("states", states=StateSpaceConfig(
        a=(-w * np.eye(3)).tolist(), b=np.hstack([w * kp * np.eye(3), w * kd * np.eye(3)]).tolist(),
        c=np.eye(3).tolist()))
    ours, theirs = (engine.linear(d, _SPHERE, 0.01) for d in (design, states))
    for a, b in zip(ours.axes, theirs.axes):
        # The two transforms differ by the frequency each is exact at: small at 100 Hz.
        assert b.phase_margin_deg == pytest.approx(a.phase_margin_deg, abs=0.05)
        assert b.delay_margin_s == pytest.approx(a.delay_margin_s, rel=1e-2)
    assert control_gains.static_gains(states)[0] == pytest.approx(design.kp)
    assert control_gains.static_gains(states)[1] == pytest.approx(design.kd)


# -- the calculated loop -----------------------------------------------------------------------------------------------


def test_a_fast_loop_has_the_margins_of_the_textbook():
    """PD control of a rigid body with natural frequency w and damping d, at
    a short step: the crossover, the phase margin and the overshoot of the
    second-order loop (release at rest from an angle)."""
    w, d = 0.5, 0.7
    loop = engine.linear(_pd(w, d), _SPHERE, 0.01)
    assert loop.stable
    cross = w * math.sqrt(2.0 * d * d + math.sqrt(4.0 * d**4 + 1.0))  # [rad/s] |L| = 1 of (2 d w s + w^2) / s^2
    phase = math.degrees(math.atan2(2.0 * d * cross, w))
    for axis in loop.axes:
        assert axis.crossover_hz * 2.0 * math.pi == pytest.approx(cross, rel=1e-3)
        assert axis.phase_margin_deg == pytest.approx(phase, abs=0.4)  # half a step of delay costs 0.2 deg
        assert axis.delay_margin_s == pytest.approx(math.radians(phase) / cross, rel=1e-2)
        assert axis.overshoot == pytest.approx(math.exp(-math.pi * d / math.sqrt(1.0 - d * d)), abs=1e-3)
        assert axis.low_gain_margin_db is None


def test_the_delay_and_gain_margins_are_where_the_loop_goes_unstable():
    """The poles of the loop agree with the margins read from its frequency
    response: with an integral term, filters and coupled axes."""
    design = _pd(inertia=_BODY)
    design.ki = [0.02] * 3
    design.filters = [TorqueFilterConfig("low_pass_2", 1.0), TorqueFilterConfig("notch", 2.0, "x")]
    step = 0.05  # [s]
    loop = engine.linear(design, _BODY, step)
    whole = min(axis.delay_margin_s for axis in loop.axes) / step
    alone = copy.deepcopy(design)
    for index, axis in enumerate(loop.axes):
        for part, stable in ((0.98, True), (1.02, False)):
            changed = copy.deepcopy(alone)
            gain = 10.0 ** (axis.gain_margin_db / 20.0) * part
            for name in ("kp", "kd", "ki"):
                getattr(changed, name)[index] *= gain
            assert engine.linear(changed, _BODY, step).stable is stable, axis.axis
            low = 10.0 ** (axis.low_gain_margin_db / 20.0) / part
            for name in ("kp", "kd", "ki"):
                getattr(changed, name)[index] *= low / gain
            assert engine.linear(changed, _BODY, step).stable is stable, axis.axis
    assert engine.linear(design, _BODY, step, math.floor(0.95 * whole)).stable
    assert not engine.linear(design, _BODY, step, math.ceil(1.1 * whole)).stable


def test_an_axis_without_gains_is_said_and_a_slow_step_is_warned_about():
    """The form's sentences: which axis nothing holds, a small phase margin,
    a loop too fast for the step."""
    design = _pd()
    design.kp[2] = design.kd[2] = 0.0
    assert "about z do not hold" in engine.loop_warnings(engine.linear(design, _SPHERE, 0.1), 0.1)[0]
    weak = engine.loop_warnings(engine.linear(_pd(0.5, 0.1), _SPHERE, 0.1), 0.1)
    assert any("phase margin about x, y, z is below 30°" in note for note in weak)
    fast = engine.loop_warnings(engine.linear(_pd(0.5, 0.7), _SPHERE, 1.0), 1.0)
    assert any("above a tenth of the flight software's rate" in note for note in fast)
    assert engine.loop_warnings(engine.linear(_pd(), _SPHERE, 0.1), 0.1) == []


def test_the_checks_before_a_run_name_a_design_that_cannot_work():
    """An unstable loop and a filter too fast for the step are warned about;
    a stable design is not, and neither is one that leaves an axis alone, as
    in Sun pointing."""
    from spacemissionstudio.engine import scenario_checks

    def found(design) -> list[str]:
        return [str(f) for f in scenario_checks.plausibility_warnings(_scenario(design))
                if getattr(f, "rule_id", "") == "attitude.own_design"]

    sc = load_scenario(_TEMPLATE).spacecraft[0]
    good = engine.like(sc, sc.inertia_kg_m2)
    assert found(good) == []
    alone = copy.deepcopy(good)
    alone.kp[2] = 0.0
    assert found(alone) == []
    unstable, fast = copy.deepcopy(good), copy.deepcopy(good)
    unstable.ki = [1.0] * 3
    fast.filters = [TorqueFilterConfig("low_pass", 10.0)]
    assert "a small attitude error grows" in found(unstable)[0]
    assert "needs a step shorter than" in found(fast)[0]


def test_the_spread_is_that_of_loops_with_other_inertias():
    """The same draw each time, no better than the design's own margins by
    much, and unstable loops are counted."""
    design = _pd()
    found = engine.spread(design, _SPHERE, 0.1, 0.3, samples=20)
    assert found == engine.spread(design, _SPHERE, 0.1, 0.3, samples=20)
    own = engine.linear(design, _SPHERE, 0.1).axes[0]
    assert found.unstable == 0
    assert found.phase_margin_deg < own.phase_margin_deg
    # The phase margin of a PD loop is smallest for the largest inertia that was drawn.
    assert found.phase_margin_deg > engine.linear(design, [1.3 * v for v in _SPHERE], 0.1).axes[0].phase_margin_deg - 1e-6
    design.ki = [kp * kd / 1.1 for kp, kd in zip(design.kp, design.kd)]  # stable for less than 1.1 kg*m^2 (Routh)
    assert 0 < engine.spread(design, _SPHERE, 0.01, 0.3, samples=20).unstable < 20


def test_the_first_table_flies_as_the_controller_before_it():
    """Choosing your own design starts from the gains of the controller there
    was: K / 4 on the angle, P on the rate."""
    sc = load_scenario(_TEMPLATE).spacecraft[0]
    gains = control_gains.applied_gains(sc.control_params, sc.inertia_kg_m2)
    design = engine.like(sc, sc.inertia_kg_m2)
    assert design.kp == pytest.approx([gains["K"] / 4.0] * 3, rel=1e-3)
    assert design.kd == pytest.approx([gains["P"]] * 3, rel=1e-3)


def test_an_installation_without_the_module_says_so_before_the_run(monkeypatch, tmp_path):
    """There is no slow version in Python (decision NP-1)."""
    monkeypatch.setenv("SMS_CONTROLLER_LIBRARY", str(tmp_path))
    monkeypatch.setattr(controller_extension, "extension", controller_extension.extension.__wrapped__)
    assert not controller_extension.installed()
    with pytest.raises(RuntimeError, match="The installers bring it"):
        engine.module(_pd(), 0.1)
