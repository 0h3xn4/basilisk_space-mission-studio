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
"""The standard bench cases of the power control interface, PWR-01 to
PWR-06, and the fault cases PWR-07 and PWR-08 (slice FIL-33, design
section 15.1 P2g).

The limits are defaults; the user changes each one. They suit the
plant's defaults (seven cells, 3 A charge, 4.15 V a cell, a 120 W shunt)
on a panel of about 400 W and an idle load of about 60 W, as template 23
flies. Each case sets the battery's first state of charge.
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

CHARGE_MAX_A = 3.03  # [A] the default 3 A and 1 % for the step's rounding
CELL_MAX_V = 4.16  # [V] the default 4.15 V and 10 mV
SHUNT_MAX_W = 120.0  # [W] a section of template 23 gives about 100 W


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _hold(signal: str, value: float, start=0.0, end=None) -> SegmentConfig:
    return SegmentConfig(signal, "hold", start_s=start, end_s=end, value=float(value))


def _flag(bit: int, event_s: float, latency_s: float) -> CriterionConfig:
    return _c("flag_latency", "status_flags", "<=", latency_s, "[s]", options={"bit": bit, "event_s": event_s})


def _charge_limit(start: float, end: float) -> CriterionConfig:
    return _c("max", "battery_current_A", "<=", CHARGE_MAX_A, "[A]", window=[start, end])


def standard_cases() -> list[CaseConfig]:
    """PWR-01 to PWR-06, and the fault cases PWR-07 and PWR-08, with their
    default limits."""
    return [
        CaseConfig("PWR-01", "bench", 300.0, title="Charge in sunlight", profile=[_hold("initial_soc", 0.5)],
                   criteria=[_charge_limit(0.0, 300.0), _c("change", "soc_mean", ">=", 0.015, "[-]"),
                             _c("max", "shunt_power_W", "<=", SHUNT_MAX_W, "[W]", window=[1.0, 300.0]),
                             _c("max", "status_flags", "<=", 0.0, "[-]"), _c("unwritten_steps", "", "<=", 0.0, "[-]")]),
        CaseConfig("PWR-02", "bench", 900.0, title="Top of charge", profile=[_hold("initial_soc", 0.9)],
                   criteria=[_c("max", "cell_v_max_V", "<=", CELL_MAX_V, "[V]"), _charge_limit(0.0, 900.0),
                             _c("max", "battery_current_A", "<=", 1.0, "[A]", window=[850.0, 900.0]),
                             _c("max", "status_flags", "<=", 0.0, "[-]")]),
        CaseConfig("PWR-03", "bench", 300.0, title="Eclipse",
                   profile=[_hold("initial_soc", 0.6), _hold("illumination", 0.0, 100.0, 200.0)],
                   criteria=[_c("max", "battery_current_A", "<=", -1.0, "[A]", window=[100.5, 199.0]),
                             _c("min", "battery_current_A", ">=", 2.5, "[A]", window=[205.0, 300.0]),
                             _c("max", "shunt_power_W", "<=", SHUNT_MAX_W, "[W]", window=[205.0, 300.0]),
                             _c("max", "status_flags", "<=", 0.0, "[-]")]),
        CaseConfig("PWR-04", "bench", 30.0, title="Cold battery",
                   profile=[_hold("initial_soc", 0.5), _hold("battery_temp_degC", -5.0, 10.0)],
                   criteria=[_flag(2, 10.0, 0.1), _c("max", "battery_current_A", "<=", 0.01, "[A]",
                                                    window=[10.2, 30.0])]),
        CaseConfig("PWR-05", "bench", 10.0, title="Empty battery in the shadow",
                   profile=[_hold("initial_soc", 0.0), _hold("illumination", 0.0)],
                   criteria=[_flag(1, 0.0, 0.1)]),
        CaseConfig("PWR-06", "bench", 60.0, title="Step time budget", profile=[_hold("initial_soc", 0.5)], criteria=[
            _c("step_time_p99", "", "<=", 50.0, "[us]"),
            _c("dropped_steps", "", "<=", 0.0, "[-]"),
            _c("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": 1.0})]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """PWR-07 and PWR-08: one cell's voltage reads 0, and a bit flip makes
    one cell's voltage huge."""
    return [
        CaseConfig("PWR-07", "bench", 30.0, title="A cell's voltage reads nothing", profile=[_hold("initial_soc", 0.5)],
                   criteria=[_flag(6, 10.0, 0.1), _charge_limit(0.0, 30.0),
                             _c("min", "battery_current_A", ">=", 2.5, "[A]", window=[11.0, 30.0])],
                   faults=[BenchFault("sensor_off", start_s=10.0, unit=2)]),
        CaseConfig("PWR-08", "bench", 30.0, title="Bit flip in a cell's voltage", profile=[_hold("initial_soc", 0.5)],
                   criteria=[_flag(6, 10.0, 0.1), _charge_limit(0.0, 30.0),
                             _c("min", "battery_current_A", ">=", 2.5, "[A]", window=[11.0, 30.0])],
                   faults=[BenchFault("bit_flip", start_s=10.0, signal="cell_voltage_V[0]", bit=30)]),
    ]
