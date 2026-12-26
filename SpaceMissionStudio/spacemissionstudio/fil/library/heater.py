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
"""The standard bench cases of the heater control interface, HTR-01 to
HTR-04, and the fault cases HTR-05 to HTR-08 (slice FIL-34, design
section 15.1 P2h).

The limits are defaults; the user changes each one. They suit template
23's thermal model: two 8 W battery heaters on one node, heater 0 on
below 12 degC and off above 15 degC, heater 1 (the backup) on below
10 degC and off above 12 degC. Most cases are cold: the units dissipate
nothing and the Sun is hidden, so the battery needs its heaters. The
battery changes about a kelvin an hour, so these cases are hours long.
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

HOURS = 3600.0  # [s]
BAND_LOW_DEGC = 11.5  # [degC] heater 0 turns on at 12 degC; the thermistor's noise and a step's lag
BAND_HIGH_DEGC = 15.5  # [degC] heater 0 turns off at 15 degC


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _hold(signal: str, value: float, start=0.0, end=None) -> SegmentConfig:
    return SegmentConfig(signal, "hold", start_s=start, end_s=end, value=float(value))


def _flag(bit: int, event_s: float, latency_s: float) -> CriterionConfig:
    return _c("flag_latency", "status_flags", "<=", latency_s, "[s]", options={"bit": bit, "event_s": event_s})


def _cold(start_degC: float) -> list[SegmentConfig]:
    """No dissipation and no Sun, from ``start_degC``."""
    return [_hold("start_degC", start_degC), _hold("dissipation_scale", 0.0), _hold("illumination", 0.0)]


def _hot(start_degC: float) -> list[SegmentConfig]:
    """The units' full dissipation and the Sun on the +z faces, from ``start_degC``."""
    return [_hold("start_degC", start_degC), _hold("sun_N[0]", 0.0), _hold("sun_N[2]", 1.0)]


def _band(start: float, end: float, low: float = BAND_LOW_DEGC) -> list[CriterionConfig]:
    return [_c("min", "true_temp_degC[0]", ">=", low, "[degC]", window=[start, end]),
            _c("max", "true_temp_degC[0]", "<=", BAND_HIGH_DEGC, "[degC]", window=[start, end])]


def standard_cases() -> list[CaseConfig]:
    """HTR-01 to HTR-04, and the fault cases HTR-05 to HTR-08, with their
    default limits."""
    return [
        CaseConfig("HTR-01", "bench", 4 * HOURS, title="Hold the battery in the cold", profile=_cold(13.0),
                   criteria=[*_band(0.0, 4 * HOURS), _c("max", "status_flags", "<=", 0.0, "[-]"),
                             _c("unwritten_steps", "", "<=", 0.0, "[-]"),
                             _c("step_time_p99", "", "<=", 50.0, "[us]")]),
        CaseConfig("HTR-02", "bench", 2 * HOURS, title="Heaters stay off when warm", profile=_hot(20.0),
                   criteria=[_c("max", "total_heater_power_W", "<=", 0.0, "[W]"),
                             _c("max", "status_flags", "<=", 0.0, "[-]")]),
        CaseConfig("HTR-03", "bench", 1 * HOURS, title="Less power than the heaters want",
                   profile=[*_cold(8.0), _hold("power_available_W", 10.0)],
                   criteria=[_c("max", "power_over_W", "<=", 0.01, "[W]"), _flag(3, 0.0, 1.0),
                             _c("min", "total_heater_power_W", ">=", 9.9, "[W]", window=[1.0, 1200.0])]),
        CaseConfig("HTR-04", "bench", 60.0, title="Battery over its operating range", profile=_hot(32.0),
                   criteria=[_flag(1, 0.0, 1.0), _c("max", "total_heater_power_W", "<=", 0.0, "[W]")]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """HTR-05 to HTR-08: heater 0's thermistor reads nothing, a bit flip
    hits it, it sticks; heater 0 breaks open."""
    return [
        CaseConfig("HTR-05", "bench", 4 * HOURS, title="A thermistor reads nothing", profile=_cold(13.0),
                   criteria=[_flag(2, 600.0, 1.0), *_band(0.0, 4 * HOURS)],
                   faults=[BenchFault("sensor_off", start_s=600.0, unit=0)]),
        CaseConfig("HTR-06", "bench", 4 * HOURS, title="Bit flip in a thermistor", profile=_cold(13.0),
                   criteria=[_flag(2, 600.0, 1.0), *_band(0.0, 4 * HOURS)],
                   faults=[BenchFault("bit_flip", start_s=600.0, signal="temperature_degC[0]", bit=30)]),
        CaseConfig("HTR-07", "bench", 4 * HOURS, title="A thermistor sticks", profile=_cold(11.5),
                   criteria=[_flag(2, 600.0, 65.0), *_band(0.0, 4 * HOURS, 11.0)],
                   faults=[BenchFault("sensor_stuck", start_s=600.0, unit=0)]),
        CaseConfig("HTR-08", "bench", 4 * HOURS, title="A heater breaks open",
                   profile=[*_cold(11.0), _hold("heater_open", 1.0, 600.0)],
                   criteria=[_flag(4, 600.0, 3.0), *_band(600.0, 4 * HOURS, 10.8)]),
    ]
