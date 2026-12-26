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
"""The metric library and the case model of firmware in the loop (slice
FIL-16, decisions FM-1 to FM-8), on series with known answers."""

import math

import numpy as np
import pytest

from spacemissionstudio.engine.equations import EQUATIONS
from spacemissionstudio.fil import metrics
from spacemissionstudio.fil.bench import FREEZE_SEQ, WheelLimits
from spacemissionstudio.fil.cases import ERROR, FAILED, NO_VALUE, PASSED, CaseResult, judge, profile
from spacemissionstudio.fil.metrics import MetricError, compute
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema import firmware
from spacemissionstudio.schema.firmware import CaseConfig, CriterionConfig, SegmentConfig

_T = np.round(np.arange(0.0, 2.0 + 1e-9, 0.01), 10)  # [s] 100 Hz for 2 s
_WHEEL = WheelLimits(0.01, 600.0, 0.05)  # [kg*m^2], [rad/s], [N*m]


def _first_order(tau: float = 0.1, start: float = 0.5, size: float = 2.0) -> np.ndarray:
    """A first-order step response: no overshoot, t_r = tau ln 9."""
    return np.where(_T >= start, size * (1.0 - np.exp(-(_T - start) / tau)), 0.0)


def _second_order(zeta: float = 0.3, wn: float = 20.0, start: float = 0.5) -> np.ndarray:
    tt = np.clip(_T - start, 0.0, None)
    wd = wn * math.sqrt(1.0 - zeta ** 2)
    y = 1.0 - np.exp(-zeta * wn * tt) * (np.cos(wd * tt) + zeta / math.sqrt(1.0 - zeta ** 2) * np.sin(wd * tt))
    return np.where(_T >= start, y, 0.0)


def _series(**values) -> dict:
    return {"time_s": _T, **values}


def test_every_metric_of_the_schema_has_a_function_and_a_catalogue_entry():
    """Each metric the schema allows has a function and an equation entry fil.<metric>."""
    assert set(metrics.METRICS) == set(firmware.METRICS) == set(metrics.EQUATIONS)
    for metric, equation_id in metrics.EQUATIONS.items():
        assert equation_id == f"fil.{metric}" and equation_id in EQUATIONS


def test_rise_time_of_a_first_order_step_is_tau_ln_9():
    """The 10-90 % rise time of a first-order step is tau ln 9."""
    tau = 0.1  # [s]
    value = compute("rise_time", _series(y=_first_order(tau)), "y", [0.5, 2.0])
    # the final value over the last 10 % is 2 (1 - ~1e-6); linear crossings between 10 ms samples
    assert value.value == pytest.approx(tau * math.log(9.0), abs=2e-3)
    assert value.trace.equation_id == "fil.rise_time" and value.trace.code.function == "rise_time"


def test_overshoot_of_a_second_order_step_is_the_textbook_value():
    """The overshoot of a second-order step is exp(-pi zeta / sqrt(1 - zeta^2))."""
    zeta = 0.3  # [-]
    expected = 100.0 * math.exp(-zeta * math.pi / math.sqrt(1.0 - zeta ** 2))  # [%]
    value = compute("overshoot", _series(y=_second_order(zeta)), "y", [0.5, 2.0])
    assert value.value == pytest.approx(expected, rel=0.03)
    assert compute("overshoot", _series(y=_first_order()), "y", [0.5, 2.0]).value == pytest.approx(0.0, abs=1e-3)


def test_settling_time_of_a_first_order_step_in_a_2_percent_band():
    """The settling time of a first-order step in a 2 % band is tau ln 50."""
    tau = 0.1  # [s]
    value = compute("settling_time", _series(y=_first_order(tau)), "y", [0.5, 2.0])
    assert value.value == pytest.approx(tau * math.log(50.0), abs=0.011)  # within one sample
    wide = compute("settling_time", _series(y=_first_order(tau)), "y", [0.5, 2.0], {"band": 0.1})
    assert wide.value == pytest.approx(tau * math.log(10.0), abs=0.011)


def test_a_step_metric_without_a_step_says_so():
    """A step metric on a signal with no step has no value and a note that says why."""
    with pytest.raises(MetricError, match="makes no step"):
        compute("rise_time", _series(y=np.ones_like(_T)), "y")


def test_the_error_metrics_read_the_command_of_the_signal():
    """The error metrics compare a signal with its own command, and a signal without one is refused."""
    command = np.full_like(_T, 0.02)
    torque = command - 0.001
    s = _series(cmd_torque_Nm=command, motor_torque_Nm=torque)
    assert compute("rms_error", s, "motor_torque_Nm").value == pytest.approx(0.001)
    assert compute("steady_state_error", s, "motor_torque_Nm").value == pytest.approx(0.001)
    assert compute("steady_state_error", s, "motor_torque_Nm", options={"percent": 1}).value == pytest.approx(5.0)
    with pytest.raises(MetricError, match="follows no command"):
        compute("rms_error", _series(status_flags=np.zeros_like(_T)), "status_flags")


def test_extremes_mean_and_change_over_a_window():
    """max, min, max_abs, mean and change read only the samples of the window."""
    y = np.sin(2.0 * math.pi * _T)
    s = _series(y=y)
    assert compute("max", s, "y").value == pytest.approx(1.0)
    assert compute("min", s, "y").value == pytest.approx(-1.0)
    assert compute("max_abs", s, "y", [0.6, 0.9]).value == pytest.approx(1.0)
    assert compute("max_abs", s, "y", [0.6, 0.9]).time_s == pytest.approx(0.75)
    assert compute("mean", s, "y", [0.0, 1.0]).value == pytest.approx(0.0, abs=0.011)
    assert compute("change", s, "y", [0.0, 0.25]).value == pytest.approx(1.0)
    with pytest.raises(MetricError, match="no sample"):
        compute("max", s, "y", [5.0, 6.0])


def test_flag_latency_from_a_time_and_from_a_speed_threshold():
    """flag_latency counts from a given time or from a speed threshold to the flag."""
    flags = np.where(_T >= 1.05, 4, 0)
    assert compute("flag_latency", _series(status_flags=flags), "status_flags",
                   options={"bit": 2, "event_s": 1.0}).value == pytest.approx(0.05)
    speed = 100.0 * _T  # [rad/s]
    over = np.where(speed >= 120.0, 1, 0)
    value = compute("flag_latency", _series(status_flags=over, wheel_speed_rad_s=speed), "status_flags",
                    options={"bit": 0, "speed_above": 110.0})
    assert value.value == pytest.approx(0.1)
    never = compute("flag_latency", _series(status_flags=np.zeros_like(_T)), "status_flags",
                    options={"bit": 2, "event_s": 1.0})
    assert never.value is None and "not set" in never.trace.notes[0]


def test_sign_changes_counts_and_counts_steps():
    """sign_changes_rate counts sign changes per second; the step counters and step_time_p99 read the steps."""
    square = np.sign(np.sin(2.0 * math.pi * 5.0 * _T + 0.1))  # 5 Hz: 10 changes per second
    assert compute("sign_changes_rate", _series(y=square), "y").value == pytest.approx(10.0, rel=0.06)
    s = _series(dropped=np.r_[np.zeros(100), np.ones(3), np.zeros(98)],
                unwritten=np.zeros_like(_T), step_time_us=np.r_[np.full(200, 10.0), [500.0]])
    assert compute("dropped_steps", s, "").value == 3.0
    assert compute("unwritten_steps", s, "").value == 0.0
    assert compute("step_time_p99", s, "").value == pytest.approx(10.0)


def test_the_reference_metrics_interpolate_the_reference_run():
    """max_residual and ratio_to_reference read the reference run at the samples' times."""
    reference = {"time_s": _T[::2], "y": 2.0 * _T[::2]}
    s = _series(y=2.0 * _T + 0.01)
    assert compute("max_residual", s, "y", reference=reference).value == pytest.approx(0.01)
    assert compute("ratio_to_reference", s, "y", reference=reference).value == pytest.approx(4.01 / 4.0)
    with pytest.raises(MetricError, match="no reference run"):
        compute("max_residual", s, "y")


def test_longest_near_zero_finds_the_longest_stop():
    """longest_near_zero gives the longest time inside the band about zero."""
    y = np.where((_T >= 0.5) & (_T <= 0.8), 0.0, 5.0)
    y[(_T >= 1.2) & (_T <= 1.3)] = 0.05
    value = compute("longest_near_zero", _series(y=y), "y", options={"band": 0.1})
    assert value.value == pytest.approx(0.3) and value.time_s == pytest.approx(0.5)


def _case(*segments, criteria=None, duration=2.0) -> CaseConfig:
    criteria = criteria or [CriterionConfig("max", "motor_torque_Nm", "<=", 1.0)]
    return CaseConfig(id="c", kind="bench", duration_s=duration, criteria=list(criteria), profile=list(segments))


def test_a_profile_gives_each_input_its_segment():
    """Hold, step, ramp and sine; a later segment wins; a scale turns a
    fraction into the wheel's limit; a segment on cmd_seq freezes it."""
    case = _case(SegmentConfig("cmd_mode", "hold", value=1),
                 SegmentConfig("cmd_torque_Nm", "step", start_s=1.0, value=0.5, scale="torque_max"),
                 SegmentConfig("cmd_speed_rad_s", "ramp", start_s=0.0, end_s=1.0, start_value=-10.0, value=10.0),
                 SegmentConfig("bus_voltage_V", "sine", value=28.0, amplitude=2.0, frequency_hz=1.0),
                 SegmentConfig("cmd_mode", "hold", start_s=1.5, value=2),
                 SegmentConfig("cmd_seq", "hold", start_s=1.8))
    commands = profile(case, _WHEEL, DriveParameters())
    assert commands(0.0) == {"cmd_mode": 1, "cmd_speed_rad_s": -10.0, "bus_voltage_V": 28.0}
    early = commands(0.25)
    assert early["cmd_speed_rad_s"] == pytest.approx(-5.0) and early["bus_voltage_V"] == pytest.approx(30.0)
    late = commands(1.6)
    assert late["cmd_torque_Nm"] == pytest.approx(0.025) and late["cmd_mode"] == 2 and "cmd_speed_rad_s" not in late
    assert FREEZE_SEQ not in late and commands(1.9)[FREEZE_SEQ] is True and commands(2.0)[FREEZE_SEQ] is True


def test_a_criterion_is_judged_with_its_scale_and_margin():
    """A criterion scales its limit by the wheel's limit and gives the verdict and the margin."""
    s = _series(motor_torque_Nm=np.full_like(_T, 0.0004), cmd_torque_Nm=np.zeros_like(_T))
    tight = judge(CriterionConfig("max_abs", "motor_torque_Nm", "<=", 0.01, scale="torque_max"), s, _WHEEL,
                  DriveParameters())
    assert tight.limit == pytest.approx(0.0005) and tight.verdict == PASSED
    assert tight.margin == pytest.approx(0.0001)
    low = judge(CriterionConfig("max_abs", "motor_torque_Nm", ">=", 0.001), s, _WHEEL, DriveParameters())
    assert low.verdict == FAILED and low.margin == pytest.approx(-0.0006)
    missing = judge(CriterionConfig("rise_time", "wheel_speed_rad_s", "<=", 1.0), s, _WHEEL, DriveParameters())
    assert missing.verdict == NO_VALUE and "no series" in missing.note


def test_a_case_passes_only_when_each_criterion_passes_and_an_error_has_no_verdict():
    """A case passes only when each criterion passes; an error gives the verdict error."""
    case = _case()
    passed = judge(CriterionConfig("max", "y", "<=", 2.0), _series(y=_T), _WHEEL, DriveParameters())
    failed = judge(CriterionConfig("max", "y", "<=", 1.0), _series(y=_T), _WHEEL, DriveParameters())
    assert CaseResult(case, None, [passed]).verdict == PASSED
    assert CaseResult(case, None, [passed, failed]).verdict == FAILED
    assert CaseResult(case, None, [], error="crashed").verdict == ERROR
