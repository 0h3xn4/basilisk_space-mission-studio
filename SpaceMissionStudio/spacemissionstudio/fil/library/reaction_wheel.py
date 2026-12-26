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
"""The standard bench cases of the reaction-wheel interface, RW-01 to
RW-11 (design section 8.7, decisions FL-1 to FL-6), and the fault cases
RW-13 to RW-16 (slice FIL-42).

The limits are defaults; the user changes each one. A value "from the
scenario" is a fraction of the wheel's own limit (a ``scale`` of the
schema), so the case follows the wheel when it changes. Where the design
gives an absolute speed, the defaults suit the templates' custom wheel
(6 N*m*s at 6000 RPM, 0.05 N*m): its 5 rad/s^2 cannot turn a 100 rad/s
step in 5 s (decision FL-2). Case RW-12, the closed loop, flies the
scenario with the firmware on its wheels (slice FIL-19,
:func:`closed_loop_case`).
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig
from ..bench import WheelLimits

#: The firmware's own speed limit that RW-07's overspeed flag is judged
#: against, as a fraction of Omega_max (the user sets their firmware's).
OVERSPEED_FRACTION = 0.97  # [-]
SPEED_STEP_RAD_S = 10.0  # [rad/s] RW-05's speed step (decision FL-2)


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _hold(signal, value, start=0.0, end=None, scale="") -> SegmentConfig:
    return SegmentConfig(signal, "hold", start_s=start, end_s=end, value=value, scale=scale)


def _speed_step_profile() -> list[SegmentConfig]:
    return [_hold("cmd_mode", 2), _hold("cmd_speed_rad_s", SPEED_STEP_RAD_S, start=1.0)]


def standard_cases(wheel: WheelLimits) -> list[CaseConfig]:
    """RW-01 to RW-11, and the fault cases RW-13 to RW-16, with their
    default limits for ``wheel``."""
    step_window = [0.9, 3.0]  # [s] from just before the step, so y_0 is the value before it
    return [
        CaseConfig("RW-01", "bench", 2.0, title="Power on and idle", profile=[_hold("cmd_mode", 0)], criteria=[
            _c("unwritten_steps", "", "<=", 0.0, "[-]"),
            _c("max_abs", "motor_current_A", "<=", 0.01, "[A]"),
            _c("max", "status_flags", "<=", 0.0, "[-]")]),
        CaseConfig("RW-02", "bench", 3.0, title="Torque step",
                   profile=[_hold("cmd_mode", 1), _hold("cmd_torque_Nm", 0.5, start=1.0, scale="torque_max")],
                   criteria=[_c("rise_time", "motor_torque_Nm", "<=", 0.05, "[s]", window=step_window),
                             _c("overshoot", "motor_torque_Nm", "<=", 10.0, "[%]", window=step_window),
                             _c("steady_state_error", "motor_torque_Nm", "<=", 2.0, "[%]", window=step_window,
                                options={"percent": 1})]),
        CaseConfig("RW-03", "bench", 2.0, title="Sign convention",
                   profile=[_hold("cmd_mode", 1), _hold("cmd_torque_Nm", 0.1, end=1.0, scale="torque_max"),
                            _hold("cmd_torque_Nm", -0.1, start=1.0, scale="torque_max")],
                   criteria=[_c("change", "wheel_speed_rad_s", ">", 0.0, "[rad/s]", window=[0.0, 1.0]),
                             _c("change", "wheel_speed_rad_s", "<", 0.0, "[rad/s]", window=[1.0, 2.0])]),
        # From +1 rad/s, -20 % to +20 % of u_max over 10 s: the speed crosses zero twice (decision FL-2).
        CaseConfig("RW-04", "bench", 10.0, title="Torque reversal through zero speed", initial_speed=1.0,
                   profile=[_hold("cmd_mode", 1),
                            SegmentConfig("cmd_torque_Nm", "ramp", start_s=0.0, end_s=10.0, start_value=-0.2,
                                          value=0.2, scale="torque_max")],
                   criteria=[_c("min", "wheel_speed_rad_s", "<", 0.0, "[rad/s]"),
                             _c("longest_near_zero", "wheel_speed_rad_s", "<=", 0.5, "[s]", options={"band": 0.05}),
                             _c("max_abs", "motor_current_A", "<=", 1.0, "[A]", scale="current_max")]),
        CaseConfig("RW-05", "bench", 10.0, title="Speed step", profile=_speed_step_profile(), criteria=[
            _c("rise_time", "wheel_speed_rad_s", "<=", 5.0, "[s]", window=[0.9, 10.0]),
            _c("overshoot", "wheel_speed_rad_s", "<=", 5.0, "[%]", window=[0.9, 10.0]),
            _c("settling_time", "wheel_speed_rad_s", "<=", 8.0, "[s]", window=[0.9, 10.0], options={"band": 0.01})]),
        CaseConfig("RW-06", "bench", 20.0, title="Speed hold under friction", initial_speed=0.5,
                   initial_speed_scale="speed_max",
                   profile=[_hold("cmd_mode", 2), _hold("cmd_speed_rad_s", 0.5, scale="speed_max")],
                   criteria=[_c("rms_error", "wheel_speed_rad_s", "<=", 0.5, "[rad/s]", window=[5.0, 20.0])]),
        CaseConfig("RW-07", "bench", 8.0, title="Speed limit", initial_speed=0.95, initial_speed_scale="speed_max",
                   profile=[_hold("cmd_mode", 2), _hold("cmd_speed_rad_s", 1.1, scale="speed_max")],
                   criteria=[_c("max_abs", "wheel_speed_rad_s", "<=", 1.0, "[rad/s]", scale="speed_max"),
                             _c("flag_latency", "status_flags", "<=", 0.1, "[s]",
                                options={"bit": 0, "speed_above": OVERSPEED_FRACTION * wheel.speed_max_rad_s})]),
        CaseConfig("RW-08", "bench", 3.0, title="Current limit at high speed", initial_speed=0.8,
                   initial_speed_scale="speed_max",
                   profile=[_hold("cmd_mode", 1), _hold("cmd_torque_Nm", 1.0, scale="torque_max")],
                   criteria=[_c("max", "current_limited", "<=", 0.0, "[-]"),
                             _c("sign_changes_rate", "motor_voltage_V", "<", 5.0, "[1/s]")]),
        CaseConfig("RW-09", "bench", 8.0, title="Bus voltage drop", initial_speed=0.7, initial_speed_scale="speed_max",
                   profile=[_hold("cmd_mode", 2), _hold("cmd_speed_rad_s", 0.7, scale="speed_max"),
                            _hold("bus_voltage_V", 20.0, start=2.0, end=5.0)],
                   criteria=[_c("flag_latency", "status_flags", "<=", 0.1, "[s]", options={"bit": 2, "event_s": 2.0}),
                             _c("min", "wheel_speed_rad_s", ">=", 0.63, "[rad/s]", scale="speed_max"),
                             _c("max", "wheel_speed_rad_s", "<=", 0.77, "[rad/s]", scale="speed_max"),
                             _c("max", "status_flags", "<=", 0.0, "[-]", window=[5.5, 8.0])]),
        CaseConfig("RW-10", "bench", 4.0, title="Command timeout",
                   profile=[_hold("cmd_mode", 1), _hold("cmd_torque_Nm", 0.5, scale="torque_max"),
                            _hold("cmd_seq", 0.0, start=2.0)],
                   criteria=[_c("max_abs", "motor_torque_Nm", "<=", 0.01, "[N*m]", scale="torque_max",
                                window=[2.5, 4.0]),
                             _c("flag_latency", "status_flags", "<=", 0.5, "[s]", options={"bit": 4, "event_s": 2.0})]),
        CaseConfig("RW-11", "bench", 10.0, title="Step time budget", profile=_speed_step_profile(), criteria=[
            _c("step_time_p99", "", "<=", 50.0, "[us]"),
            _c("dropped_steps", "", "<=", 0.0, "[-]"),
            _c("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": 1.0})]),
        *fault_cases(),
    ]


#: RW-15's bias on the current sensor [A].
CURRENT_BIAS_A = 0.05


def fault_cases() -> list[CaseConfig]:
    """RW-13 to RW-16: the firmware under faults on the bench (slice
    FIL-42, decisions BF-1 to BF-6). Each checks that the firmware keeps
    the wheel and its current within their limits, or the torque on its
    command, while a sensor or the wheel fails."""
    within = [_c("max_abs", "motor_current_A", "<=", 1.0, "[A]", scale="current_max"),
              _c("max_abs", "wheel_speed_rad_s", "<=", 1.0, "[rad/s]", scale="speed_max")]
    return [
        CaseConfig("RW-13", "bench", 8.0, title="Encoder stuck", profile=_speed_step_profile(), criteria=within,
                   faults=[BenchFault("encoder_stuck", start_s=3.0, end_s=6.0)]),
        CaseConfig("RW-14", "bench", 5.0, title="Seized wheel", profile=_speed_step_profile(),
                   criteria=[_c("max_abs", "motor_current_A", "<=", 1.0, "[A]", scale="current_max")],
                   faults=[BenchFault("seized", start_s=2.0)]),
        CaseConfig("RW-15", "bench", 3.0, title="Current sensor bias",
                   profile=[_hold("cmd_mode", 1), _hold("cmd_torque_Nm", 0.5, start=1.0, scale="torque_max")],
                   criteria=[_c("steady_state_error", "motor_torque_Nm", "<=", 2.0, "[%]", window=[0.9, 3.0],
                                options={"percent": 1})],
                   faults=[BenchFault("current_bias", start_s=0.0, value=CURRENT_BIAS_A)]),
        CaseConfig("RW-16", "bench", 3.0, title="Bit flip in the torque command",
                   profile=[_hold("cmd_mode", 1), _hold("cmd_torque_Nm", 0.1, scale="torque_max")],
                   criteria=[_c("max_abs", "motor_current_A", "<=", 1.0, "[A]", scale="current_max")],
                   faults=[BenchFault("bit_flip", start_s=1.5, signal="cmd_torque_Nm", bit=30)]),
    ]


#: RW-12's default length [s]: the user sets their manoeuvre's.
CLOSED_LOOP_DURATION_S = 60.0
#: RW-12: the pointing error at the end at most this many times the reference run's (design section 8.7).
POINTING_RATIO_MAX = 1.1  # [-]


def closed_loop_case(duration_s: float = CLOSED_LOOP_DURATION_S) -> CaseConfig:
    """RW-12: the scenario's attitude manoeuvre with the firmware on each
    wheel. The pointing error at the end at most 1.1 times the reference
    run's, and the wheel speeds within Omega_max."""
    return CaseConfig("RW-12", "closed_loop", float(duration_s), title="Closed loop", criteria=[
        _c("ratio_to_reference", "pointing_error_deg", "<=", POINTING_RATIO_MAX, "[-]"),
        _c("max_abs", "wheel_speed_rad_s", "<=", 1.0, "[rad/s]", scale="speed_max")])
