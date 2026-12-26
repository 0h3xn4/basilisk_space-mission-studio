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
"""The standard bench cases of the Sun sensor interface, CSS-01 to
CSS-05, and the fault cases CSS-06 and CSS-07 (slice FIL-32, design
section 15.1 P2c).

The limits are defaults; the user changes each one. They suit six cells
on the faces of a cube with a field of view of 110 degrees, as the
templates fly. Such a set sees the Sun with a single cell near each
face's normal, so the error there is the geometry's, not the
firmware's: the cases that turn the body judge the firmware's error
less that of Basilisk's ``cssWlsEst`` on the same cells
(``excess_error_deg``).
"""

from __future__ import annotations

import math

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

#: The Sun on the cube's diagonal: three cells lit.
DIAGONAL = (1.0 / math.sqrt(3.0),) * 3
#: CSS-04's Sun, 20 degrees from +z towards +x: only the +z cell sees it.
NEAR_Z = (math.sin(math.radians(20.0)), 0.0, math.cos(math.radians(20.0)))
TUMBLE_RAD_S = (0.02, 0.03, 0.05)  # [rad/s]


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _vector(name: str, vector, start=0.0, end=None) -> list[SegmentConfig]:
    return [SegmentConfig(f"{name}[{i}]", "hold", start_s=start, end_s=end, value=float(v))
            for i, v in enumerate(vector)]


def _flag(bit: int, event_s: float, latency_s: float) -> CriterionConfig:
    return _c("flag_latency", "status_flags", "<=", latency_s, "[s]", options={"bit": bit, "event_s": event_s})


def _axes() -> list[SegmentConfig]:
    """The Sun along +x, -x, +y, -y, +z and -z, one second each."""
    out = []
    for k, axis in enumerate(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))):
        out += _vector("sun_N", axis, float(k), float(k + 1) if k < 5 else None)
    return out


def standard_cases() -> list[CaseConfig]:
    """CSS-01 to CSS-05, and the fault cases CSS-06 and CSS-07, with
    their default limits."""
    return [
        CaseConfig("CSS-01", "bench", 6.0, title="The Sun along each axis", profile=_axes(),
                   criteria=[_c("max", "sun_error_deg", "<=", 2.0, "[deg]"), _c("min", "valid", ">=", 1.0, "[-]"),
                             _c("unwritten_steps", "", "<=", 0.0, "[-]")]),
        CaseConfig("CSS-02", "bench", 120.0, title="Slow tumble",
                   profile=_vector("sun_N", DIAGONAL) + _vector("rate_rad_s", TUMBLE_RAD_S),
                   criteria=[_c("max", "excess_error_deg", "<=", 2.0, "[deg]"), _c("min", "valid", ">=", 1.0, "[-]")]),
        CaseConfig("CSS-03", "bench", 6.0, title="Eclipse",
                   profile=_vector("sun_N", DIAGONAL) + [SegmentConfig("illumination", "hold", start_s=2.0, end_s=4.0,
                                                                       value=0.0)],
                   criteria=[_flag(0, 2.0, 0.2), _c("max", "valid", "<=", 0.0, "[-]", window=[2.0, 3.9]),
                             _c("max", "sun_error_deg", "<=", 2.0, "[deg]", window=[4.0, 6.0])]),
        CaseConfig("CSS-04", "bench", 3.0, title="One cell sees the Sun", profile=_vector("sun_N", NEAR_Z),
                   criteria=[_flag(1, 0.0, 0.2), _c("max", "excess_error_deg", "<=", 2.0, "[deg]")]),
        CaseConfig("CSS-05", "bench", 20.0, title="Step time budget",
                   profile=_vector("sun_N", DIAGONAL) + _vector("rate_rad_s", TUMBLE_RAD_S), criteria=[
                       _c("step_time_p99", "", "<=", 50.0, "[us]"),
                       _c("dropped_steps", "", "<=", 0.0, "[-]"),
                       _c("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": 1.0})]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """CSS-06 and CSS-07: one cell reads nothing, and a bit flip makes one
    cell's current huge."""
    return [
        CaseConfig("CSS-06", "bench", 4.0, title="A cell reads nothing", profile=_vector("sun_N", DIAGONAL),
                   criteria=[_flag(1, 1.0, 0.2), _c("max", "sun_error_deg", "<=", 40.0, "[deg]")],
                   faults=[BenchFault("sensor_off", start_s=1.0, unit=0)]),
        CaseConfig("CSS-07", "bench", 4.0, title="Bit flip in a cell's current", profile=_vector("sun_N", DIAGONAL),
                   criteria=[_flag(2, 2.0, 0.2), _c("max", "sun_error_deg", "<=", 40.0, "[deg]")],
                   faults=[BenchFault("bit_flip", start_s=2.0, signal="cell_current_A[0]", bit=30)]),
    ]
