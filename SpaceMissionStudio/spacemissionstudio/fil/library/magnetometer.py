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
"""The standard bench cases of the magnetometer interface, TAM-01 to
TAM-05, and the fault cases TAM-06 and TAM-07 (slice FIL-32, design
section 15.1 P2d).

The limits are defaults; the user changes each one. They suit the
plant's default converter (5 nT per count) and the templates' noise of
about 1 nT per axis: the error from the truth is then a few nT. The
tumble also judges the firmware's error less that of the counts
calibrated exactly (``excess_error_nT``).
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

FIELD_T = 3.0e-5  # [T] a field's magnitude in low Earth orbit
SLANTED_N_T = (2.0e-5, -3.0e-5, 1.0e-5)  # [T]
TUMBLE_RAD_S = (0.05, -0.04, 0.03)  # [rad/s]


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _vector(name: str, vector, start=0.0, end=None) -> list[SegmentConfig]:
    return [SegmentConfig(f"{name}[{i}]", "hold", start_s=start, end_s=end, value=float(v))
            for i, v in enumerate(vector)]


def _flag(bit: int, event_s: float, latency_s: float) -> CriterionConfig:
    return _c("flag_latency", "status_flags", "<=", latency_s, "[s]", options={"bit": bit, "event_s": event_s})


def _axes() -> list[SegmentConfig]:
    """The field along +x, -x, +y, -y, +z and -z, one second each."""
    out = []
    for k, axis in enumerate(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))):
        out += _vector("field_N_T", [FIELD_T * a for a in axis], float(k), float(k + 1) if k < 5 else None)
    return out


def standard_cases() -> list[CaseConfig]:
    """TAM-01 to TAM-05, and the fault cases TAM-06 and TAM-07, with
    their default limits."""
    return [
        CaseConfig("TAM-01", "bench", 6.0, title="The field along each axis", profile=_axes(),
                   criteria=[_c("max", "field_error_nT", "<=", 25.0, "[nT]"), _c("min", "valid", ">=", 1.0, "[-]"),
                             _c("unwritten_steps", "", "<=", 0.0, "[-]")]),
        CaseConfig("TAM-02", "bench", 60.0, title="Tumble",
                   profile=_vector("field_N_T", SLANTED_N_T) + _vector("rate_rad_s", TUMBLE_RAD_S),
                   criteria=[_c("max", "excess_error_nT", "<=", 1.0, "[nT]"),
                             _c("max", "field_error_nT", "<=", 25.0, "[nT]"), _c("min", "valid", ">=", 1.0, "[-]")]),
        CaseConfig("TAM-03", "bench", 5.0, title="Saturation",
                   profile=_vector("field_N_T", SLANTED_N_T) + _vector("field_N_T", (1.0e-3, 0.0, 0.0), 2.0, 3.0),
                   criteria=[_flag(0, 2.0, 0.1), _c("max", "valid", "<=", 0.0, "[-]", window=[2.0, 2.95]),
                             _c("max", "field_error_nT", "<=", 25.0, "[nT]", window=[3.0, 5.0])]),
        CaseConfig("TAM-04", "bench", 3.0, title="A field too weak to be real",
                   profile=_vector("field_N_T", (0.0, 5.0e-6, 0.0)),
                   criteria=[_flag(1, 0.0, 0.1), _c("max", "valid", "<=", 0.0, "[-]")]),
        CaseConfig("TAM-05", "bench", 20.0, title="Step time budget",
                   profile=_vector("field_N_T", SLANTED_N_T) + _vector("rate_rad_s", TUMBLE_RAD_S), criteria=[
                       _c("step_time_p99", "", "<=", 50.0, "[us]"),
                       _c("dropped_steps", "", "<=", 0.0, "[-]"),
                       _c("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": 1.0})]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """TAM-06 and TAM-07: the readings stop, and a bit flip makes one
    count huge."""
    return [
        CaseConfig("TAM-06", "bench", 4.0, title="The readings stop", profile=_vector("field_N_T", SLANTED_N_T),
                   criteria=[_flag(2, 2.0, 0.2), _c("max", "valid", "<=", 0.0, "[-]", window=[2.2, 4.0])],
                   faults=[BenchFault("sensor_stuck", start_s=2.0)]),
        CaseConfig("TAM-07", "bench", 4.0, title="Bit flip in a count", profile=_vector("field_N_T", SLANTED_N_T),
                   criteria=[_flag(0, 2.0, 0.1), _c("max", "field_error_nT", "<=", 25.0, "[nT]", window=[2.1, 4.0])],
                   faults=[BenchFault("bit_flip", start_s=2.0, signal="field_counts[1]", bit=30)]),
    ]
