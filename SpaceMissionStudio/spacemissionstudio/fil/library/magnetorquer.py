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
"""The standard bench cases of the magnetorquer interface, MTB-01 to
MTB-09, and the fault cases MTB-10 to MTB-12 (slice FIL-30, design
section 15.1 P2a).

The limits are defaults; the user changes each one. A value scaled by
``dipole_max`` is a fraction of the rod's own largest dipole (the rod the
signal's index names), so the case follows the rods when they change.
The field is the bench's default, 30 uT along the hub's y axis, unless a
case sets it: a positive dipole on a rod along x then turns the hub about
+z (``MtbEffector``'s torque m x B).
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

#: MTB-06's bus voltages [V]: within the default coil's reach, then below the reference firmware's 4 V.
LOW_BUS_V, BROWN_OUT_V = 4.5, 3.5
#: MTB-07's rod temperature [degC]: the coil's resistance is 19.6 % above its 20 degC value.
HOT_DEGC = 70.0
#: MTB-11's bias on rod 0's measured current [A]: a tenth of the default limit.
CURRENT_BIAS_A = 0.012


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _hold(signal, value, start=0.0, end=None, scale="") -> SegmentConfig:
    return SegmentConfig(signal, "hold", start_s=start, end_s=end, value=value, scale=scale)


def _sines(duration_s: float) -> list[SegmentConfig]:
    """80 % of each rod's dipole at 0.2 Hz, 120 degrees apart."""
    return [SegmentConfig(f"dipole_cmd_Am2[{i}]", "sine", start_s=0.0, end_s=duration_s, amplitude=0.8,
                          frequency_hz=0.2, phase_deg=120.0 * i, scale="dipole_max") for i in range(3)]


def standard_cases() -> list[CaseConfig]:
    """MTB-01 to MTB-09, and the fault cases MTB-10 to MTB-12, with their
    default limits."""
    step_window = [0.9, 3.0]  # [s] from just before the step, so y_0 is the value before it
    half = [_hold("dipole_cmd_Am2[0]", 0.5, scale="dipole_max")]
    return [
        CaseConfig("MTB-01", "bench", 2.0, title="Power on and idle", criteria=[
            _c("unwritten_steps", "", "<=", 0.0, "[-]"),
            *[_c("max_abs", f"coil_current_A[{i}]", "<=", 0.001, "[A]") for i in range(3)],
            _c("max", "status_flags", "<=", 0.0, "[-]")]),
        CaseConfig("MTB-02", "bench", 3.0, title="Dipole step",
                   profile=[_hold("dipole_cmd_Am2[0]", 0.5, start=1.0, scale="dipole_max")],
                   criteria=[_c("rise_time", "dipole_Am2[0]", "<=", 0.1, "[s]", window=step_window),
                             _c("overshoot", "dipole_Am2[0]", "<=", 5.0, "[%]", window=step_window),
                             _c("steady_state_error", "dipole_Am2[0]", "<=", 2.0, "[%]", window=step_window,
                                options={"percent": 1})]),
        CaseConfig("MTB-03", "bench", 2.0, title="Polarity and torque sign",
                   profile=[_hold("dipole_cmd_Am2[0]", 0.3, end=1.0, scale="dipole_max"),
                            _hold("dipole_cmd_Am2[0]", -0.3, start=1.0, scale="dipole_max")],
                   criteria=[_c("mean", "dipole_Am2[0]", ">", 0.0, "[A*m^2]", window=[0.1, 1.0]),
                             _c("mean", "torque_Nm[2]", ">", 0.0, "[N*m]", window=[0.1, 1.0]),
                             _c("mean", "torque_Nm[2]", "<", 0.0, "[N*m]", window=[1.1, 2.0])]),
        CaseConfig("MTB-04", "bench", 10.0, title="Three rods follow a sine", profile=_sines(10.0), criteria=[
            _c("rms_error", f"dipole_Am2[{i}]", "<=", 0.05, "[A*m^2]", scale="dipole_max") for i in range(3)]),
        CaseConfig("MTB-05", "bench", 2.0, title="Dipole saturation",
                   profile=[_hold("dipole_cmd_Am2[0]", 1.5, start=0.5, scale="dipole_max")],
                   criteria=[_c("max_abs", "dipole_Am2[0]", "<=", 1.0, "[A*m^2]", scale="dipole_max"),
                             _c("max", "current_limited", "<=", 0.0, "[-]"),
                             _c("flag_latency", "status_flags", "<=", 0.1, "[s]", options={"bit": 0, "event_s": 0.5})]),
        CaseConfig("MTB-06", "bench", 8.0, title="Bus voltage drop",
                   profile=[*half, _hold("bus_voltage_V", LOW_BUS_V, start=2.0, end=4.0),
                            _hold("bus_voltage_V", BROWN_OUT_V, start=4.0, end=6.0)],
                   criteria=[_c("min", "dipole_Am2[0]", ">=", 0.485, "[A*m^2]", scale="dipole_max", window=[0.5, 8.0]),
                             _c("max", "dipole_Am2[0]", "<=", 0.515, "[A*m^2]", scale="dipole_max", window=[0.5, 8.0]),
                             _c("max", "status_flags", "<=", 0.0, "[-]", window=[0.0, 3.9]),
                             _c("flag_latency", "status_flags", "<=", 0.1, "[s]", options={"bit": 2, "event_s": 4.0}),
                             _c("max", "status_flags", "<=", 0.0, "[-]", window=[6.5, 8.0])]),
        CaseConfig("MTB-07", "bench", 3.0, title="Hot rods",
                   profile=[_hold("temperature_degC", HOT_DEGC),
                            _hold("dipole_cmd_Am2[0]", 0.5, start=1.0, scale="dipole_max")],
                   criteria=[_c("steady_state_error", "dipole_Am2[0]", "<=", 2.0, "[%]", window=step_window,
                                options={"percent": 1}),
                             _c("max", "status_flags", "<=", 0.0, "[-]")]),
        CaseConfig("MTB-08", "bench", 4.0, title="Command timeout", profile=[*half, _hold("cmd_seq", 0.0, start=2.0)],
                   criteria=[_c("max_abs", "dipole_Am2[0]", "<=", 0.01, "[A*m^2]", scale="dipole_max",
                                window=[2.5, 4.0]),
                             _c("flag_latency", "status_flags", "<=", 0.5, "[s]", options={"bit": 4, "event_s": 2.0})]),
        CaseConfig("MTB-09", "bench", 10.0, title="Step time budget", profile=_sines(10.0), criteria=[
            _c("step_time_p99", "", "<=", 50.0, "[us]"),
            _c("dropped_steps", "", "<=", 0.0, "[-]"),
            _c("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": 1.0})]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """MTB-10 to MTB-12: an open coil, a biased current sensor and a bit
    flip in a dipole command while the rods hold a dipole."""
    rods = [_hold(f"dipole_cmd_Am2[{i}]", 0.5, scale="dipole_max") for i in range(3)]
    return [
        CaseConfig("MTB-10", "bench", 3.0, title="Open coil", profile=rods,
                   criteria=[_c("flag_latency", "status_flags", "<=", 0.2, "[s]", options={"bit": 5, "event_s": 1.0}),
                             _c("max_abs", "coil_current_A[1]", "<=", 0.001, "[A]", window=[1.5, 3.0]),
                             _c("steady_state_error", "dipole_Am2[0]", "<=", 2.0, "[%]", options={"percent": 1})],
                   faults=[BenchFault("coil_open", start_s=1.0, end_s=1.5, unit=1)]),
        CaseConfig("MTB-11", "bench", 3.0, title="Current sensor bias", profile=rods,
                   criteria=[_c("steady_state_error", "dipole_Am2[0]", "<=", 2.0, "[%]", options={"percent": 1}),
                             _c("max", "status_flags", "<=", 0.0, "[-]")],
                   faults=[BenchFault("current_bias", start_s=0.0, value=CURRENT_BIAS_A, unit=0)]),
        CaseConfig("MTB-12", "bench", 3.0, title="Bit flip in a dipole command", profile=rods,
                   criteria=[_c("max_abs", "dipole_Am2[0]", "<=", 1.0, "[A*m^2]", scale="dipole_max"),
                             _c("max", "current_limited", "<=", 0.0, "[-]")],
                   faults=[BenchFault("bit_flip", start_s=1.5, signal="dipole_cmd_Am2[0]", bit=30)]),
    ]
