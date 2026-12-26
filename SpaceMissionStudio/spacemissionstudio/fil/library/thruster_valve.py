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
"""The standard bench cases of the thruster valve interface, THR-01 to
THR-08, and the fault cases THR-09 to THR-11 (slice FIL-31, design
section 15.1 P2b).

The limits are defaults; the user changes each one. An on-time scaled by
``period`` is a fraction of the device period, so a case follows the
rate; an impulse is judged against the impulse the commands asked (each
on-time at full thrust), so it needs no scale. The default valve opens
5 ms after its driver and shuts 2 ms after, with ramps of 2 ms and 3 ms:
a driver that opens for just the on-time gives about 5 % too little
impulse on a 50 ms pulse.
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

#: THR-02's on-time [s]: under the default valve's open delay and minimum on-time.
SHORT_ON_TIME_S = 0.004
#: THR-07's bus [V]: below the default valve's pull-in voltage.
LOW_BUS_V = 18.0


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _on(thruster: int, value: float, start=0.0, end=None, scale="period") -> SegmentConfig:
    return SegmentConfig(f"on_time_cmd_s[{thruster}]", "hold", start_s=start, end_s=end, value=value, scale=scale)


def _impulse(thruster: int, percent: float = 2.0, window=None) -> CriterionConfig:
    """The thruster's impulse in all within ``percent`` of what the commands asked."""
    return _c("steady_state_error", f"impulse_total_Ns[{thruster}]", "<=", percent, "[%]",
              options={"percent": 1}, **({"window": window} if window else {}))


def _flag(bit: int, event_s: float, latency_s: float) -> CriterionConfig:
    return _c("flag_latency", "status_flags", "<=", latency_s, "[s]", options={"bit": bit, "event_s": event_s})


def _cycles(thruster: int, most: float, window) -> CriterionConfig:
    return _c("change", f"valve_cycles[{thruster}]", "<=", most, "[-]", window=window)


def standard_cases() -> list[CaseConfig]:
    """THR-01 to THR-08, and the fault cases THR-09 to THR-11, with their
    default limits."""
    return [
        CaseConfig("THR-01", "bench", 3.0, title="Pulse train", profile=[_on(0, 0.5, 1.0, 2.0)],
                   criteria=[_impulse(0), _c("max", "status_flags", "<=", 0.0, "[-]"),
                             _c("unwritten_steps", "", "<=", 0.0, "[-]")]),
        CaseConfig("THR-02", "bench", 3.0, title="Below the minimum on-time",
                   profile=[_on(0, SHORT_ON_TIME_S, 1.0, 2.0, scale="")],
                   criteria=[_cycles(0, 0.0, [0.0, 3.0]), _flag(1, 1.0, 0.2)]),
        CaseConfig("THR-03", "bench", 3.0, title="On-time longer than the period", profile=[_on(0, 1.5, 1.0, 2.0)],
                   criteria=[_flag(0, 1.0, 0.2), _cycles(0, 1.0, [0.5, 3.0])]),
        CaseConfig("THR-04", "bench", 4.0, title="Steady firing", profile=[_on(0, 1.0, 1.0, 3.0)],
                   criteria=[_impulse(0), _cycles(0, 1.0, [0.5, 4.0])]),
        CaseConfig("THR-05", "bench", 3.0, title="Two thrusters at once",
                   profile=[_on(0, 0.3, 1.0, 2.0), _on(1, 0.3, 1.0, 2.0)], criteria=[_impulse(0), _impulse(1)]),
        CaseConfig("THR-06", "bench", 4.0, title="Command timeout",
                   profile=[_on(0, 0.5), SegmentConfig("cmd_seq", "hold", start_s=2.0, value=0.0)],
                   criteria=[_c("change", "impulse_total_Ns[0]", "<=", 1e-4, "[N*s]", window=[2.7, 4.0]),
                             _flag(2, 2.0, 0.6)]),
        CaseConfig("THR-07", "bench", 4.0, title="Bus voltage drop",
                   profile=[_on(0, 0.5), SegmentConfig("bus_voltage_V", "hold", start_s=2.0, end_s=3.0,
                                                       value=LOW_BUS_V)],
                   criteria=[_flag(4, 2.0, 0.2), _cycles(0, 0.0, [2.0, 2.95]),
                             _c("max", "status_flags", "<=", 0.0, "[-]", window=[3.3, 4.0])]),
        CaseConfig("THR-08", "bench", 10.0, title="Step time budget", profile=[_on(0, 0.5), _on(1, 0.25)], criteria=[
            _c("step_time_p99", "", "<=", 50.0, "[us]"),
            _c("dropped_steps", "", "<=", 0.0, "[-]"),
            _c("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": 1.0})]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """THR-09 to THR-11: a valve stuck shut while it fires, a valve stuck
    open while it should be shut, and a bit flip that makes an on-time
    huge."""
    return [
        CaseConfig("THR-09", "bench", 3.0, title="Valve stuck shut", profile=[_on(0, 0.5), _on(1, 1.0)],
                   criteria=[_flag(3, 1.0, 0.3), _impulse(0)],
                   faults=[BenchFault("valve_stuck_closed", start_s=1.0, unit=1)]),
        CaseConfig("THR-10", "bench", 3.0, title="Valve stuck open", profile=[_on(0, 0.5)],
                   criteria=[_flag(3, 1.0, 0.3), _impulse(0)],
                   faults=[BenchFault("valve_stuck_open", start_s=1.0, end_s=1.5, unit=1)]),
        CaseConfig("THR-11", "bench", 3.0, title="Bit flip in an on-time", profile=[_on(0, 0.3)],
                   criteria=[_flag(0, 1.5, 0.1), _c("unwritten_steps", "", "<=", 0.0, "[-]"),
                             _impulse(0, window=[0.0, 1.4])],
                   faults=[BenchFault("bit_flip", start_s=1.5, signal="on_time_cmd_s[0]", bit=30)]),
    ]
