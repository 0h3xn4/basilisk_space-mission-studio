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
"""The standard bench cases of the IMU interface, IMU-01 to IMU-05, and
the fault cases IMU-06 and IMU-07 (slice FIL-32, design section 15.1
P2e).

The limits are defaults; the user changes each one. They suit the
plant's default converters (2 urad/s and 0.01 mm/s^2 per count) and the
templates' gyro noise of about 1.5 urad/s. The IMU's first sample after
the reset reads 0, so the criteria start at the second step at the
default rate. The tumble also judges the firmware's errors less those of
the counts calibrated exactly.
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

RATE_RAD_S = 0.1  # [rad/s]
ACCEL_M_S2 = 0.05  # [m/s^2]
TUMBLE_RAD_S = (0.05, -0.08, 0.03)  # [rad/s]
THRUST_M_S2 = (0.01, 0.0, -0.02)  # [m/s^2]
FIRST_S = 0.02  # [s] from the second step at 100 Hz on


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _vector(name: str, vector, start=0.0, end=None) -> list[SegmentConfig]:
    return [SegmentConfig(f"{name}[{i}]", "hold", start_s=start, end_s=end, value=float(v))
            for i, v in enumerate(vector)]


def _flag(bit: int, event_s: float, latency_s: float) -> CriterionConfig:
    return _c("flag_latency", "status_flags", "<=", latency_s, "[s]", options={"bit": bit, "event_s": event_s})


def _axes() -> list[SegmentConfig]:
    """The rate and the acceleration along +x, -x, +y, -y, +z and -z, one
    second each."""
    out = []
    for k, axis in enumerate(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))):
        end = float(k + 1) if k < 5 else None
        out += _vector("rate_rad_s", [RATE_RAD_S * a for a in axis], float(k), end)
        out += _vector("accel_m_s2", [ACCEL_M_S2 * a for a in axis], float(k), end)
    return out


def _tumble() -> list[SegmentConfig]:
    return _vector("rate_rad_s", TUMBLE_RAD_S) + _vector("accel_m_s2", THRUST_M_S2)


def _errors(duration_s: float) -> list[CriterionConfig]:
    window = [FIRST_S, duration_s]
    return [_c("max", "rate_error_urad_s", "<=", 20.0, "[urad/s]", window=window),
            _c("max", "accel_error_mm_s2", "<=", 0.1, "[mm/s^2]", window=window)]


def standard_cases() -> list[CaseConfig]:
    """IMU-01 to IMU-05, and the fault cases IMU-06 and IMU-07, with their
    default limits."""
    return [
        CaseConfig("IMU-01", "bench", 6.0, title="Rate and acceleration along each axis", profile=_axes(),
                   criteria=[*_errors(6.0), _c("min", "valid", ">=", 1.0, "[-]", window=[FIRST_S, 6.0]),
                             _c("unwritten_steps", "", "<=", 0.0, "[-]")]),
        CaseConfig("IMU-02", "bench", 30.0, title="Tumble under thrust", profile=_tumble(),
                   criteria=[_c("max", "excess_rate_error_urad_s", "<=", 1.0, "[urad/s]", window=[FIRST_S, 30.0]),
                             _c("max", "excess_accel_error_mm_s2", "<=", 0.01, "[mm/s^2]", window=[FIRST_S, 30.0]),
                             *_errors(30.0)]),
        CaseConfig("IMU-03", "bench", 3.0, title="Gyro saturation",
                   profile=_tumble() + [SegmentConfig("rate_rad_s[0]", "hold", start_s=1.0, end_s=2.0, value=10.0)],
                   criteria=[_flag(0, 1.0, 0.02), _c("max", "valid", "<=", 0.0, "[-]", window=[1.0, 1.99]),
                             _c("max", "rate_error_urad_s", "<=", 20.0, "[urad/s]", window=[2.0, 3.0])]),
        CaseConfig("IMU-04", "bench", 3.0, title="The samples stop", profile=_tumble(),
                   criteria=[_flag(1, 1.0, 0.05), _c("max", "valid", "<=", 0.0, "[-]", window=[1.05, 3.0])],
                   faults=[BenchFault("sensor_stuck", start_s=1.0)]),
        CaseConfig("IMU-05", "bench", 10.0, title="Step time budget", profile=_tumble(), criteria=[
            _c("step_time_p99", "", "<=", 50.0, "[us]"),
            _c("dropped_steps", "", "<=", 0.0, "[-]"),
            _c("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": 1.0})]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """IMU-06 and IMU-07: a bit flip makes one gyro count huge, and one
    sets the IMU's own gyro fault bit."""
    return [
        CaseConfig("IMU-06", "bench", 2.0, title="Bit flip in a gyro count", profile=_tumble(),
                   criteria=[_flag(0, 1.0, 0.01), _c("max", "rate_error_urad_s", "<=", 20.0, "[urad/s]",
                                                     window=[1.01, 2.0])],
                   faults=[BenchFault("bit_flip", start_s=1.0, signal="rate_counts[2]", bit=30)]),
        CaseConfig("IMU-07", "bench", 2.0, title="The IMU reports a gyro fault", profile=_tumble(),
                   criteria=[_flag(2, 1.0, 0.01), _c("max", "valid", "<=", 0.0, "[-]", window=[1.0, 1.005])],
                   faults=[BenchFault("bit_flip", start_s=1.0, signal="imu_status", bit=0)]),
    ]
