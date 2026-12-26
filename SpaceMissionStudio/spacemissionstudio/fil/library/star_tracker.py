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
"""The standard bench cases of the star tracker interface, ST-01 to
ST-05, and the fault cases ST-06 and ST-07 (slice FIL-32, design section
15.1 P2f).

The limits are defaults; the user changes each one. They suit the
templates' noise of 5 to 8 arcseconds per axis. The tumble also judges
the firmware's error less that of Basilisk's ``stComm`` on the same
frames (``excess_error_arcsec``). A good firmware keeps the scalar of
``q_BN`` at 0 or more, also when the tracker sends the other sign.
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig

TURN_RAD_S = 0.05  # [rad/s]
TUMBLE_RAD_S = (0.02, -0.03, 0.04)  # [rad/s]
ERROR_ARCSEC = 60.0  # [arcsec]


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _vector(name: str, vector, start=0.0, end=None) -> list[SegmentConfig]:
    return [SegmentConfig(f"{name}[{i}]", "hold", start_s=start, end_s=end, value=float(v))
            for i, v in enumerate(vector)]


def _flag(bit: int, event_s: float, latency_s: float) -> CriterionConfig:
    return _c("flag_latency", "status_flags", "<=", latency_s, "[s]", options={"bit": bit, "event_s": event_s})


def _error(window=None) -> CriterionConfig:
    return _c("max", "attitude_error_arcsec", "<=", ERROR_ARCSEC, "[arcsec]", **({"window": window} if window else {}))


def _scalar() -> CriterionConfig:
    return _c("min", "q_BN[0]", ">=", 0.0, "[-]")


def _turns() -> list[SegmentConfig]:
    """A turn about x, then y, then z, two seconds each."""
    out = []
    for k, axis in enumerate(((1, 0, 0), (0, 1, 0), (0, 0, 1))):
        out += _vector("rate_rad_s", [TURN_RAD_S * a for a in axis], 2.0 * k, 2.0 * (k + 1) if k < 2 else None)
    return out


def standard_cases() -> list[CaseConfig]:
    """ST-01 to ST-05, and the fault cases ST-06 and ST-07, with their
    default limits."""
    tumble = _vector("rate_rad_s", TUMBLE_RAD_S)
    return [
        CaseConfig("ST-01", "bench", 6.0, title="A turn about each axis", profile=_turns(),
                   criteria=[_error(), _scalar(), _c("min", "valid", ">=", 1.0, "[-]"),
                             _c("unwritten_steps", "", "<=", 0.0, "[-]")]),
        CaseConfig("ST-02", "bench", 120.0, title="Tumble", profile=tumble,
                   criteria=[_c("max", "excess_error_arcsec", "<=", 1.0, "[arcsec]"), _error(), _scalar(),
                             _c("min", "valid", ">=", 1.0, "[-]")]),
        CaseConfig("ST-03", "bench", 6.0, title="The quaternion's sign flips",
                   profile=tumble + [SegmentConfig("q_sign", "hold", start_s=2.0, end_s=4.0, value=-1.0)],
                   criteria=[_error(), _scalar(), _c("max", "status_flags", "<=", 0.0, "[-]")]),
        CaseConfig("ST-04", "bench", 4.0, title="The frames stop", profile=tumble,
                   criteria=[_flag(0, 2.0, 0.8), _c("max", "valid", "<=", 0.0, "[-]", window=[2.8, 4.0])],
                   faults=[BenchFault("sensor_stuck", start_s=2.0)]),
        CaseConfig("ST-05", "bench", 20.0, title="Step time budget", profile=tumble, criteria=[
            _c("step_time_p99", "", "<=", 50.0, "[us]"),
            _c("dropped_steps", "", "<=", 0.0, "[-]"),
            _c("budget_overruns", "", "<=", 0.0, "[-]", options={"scale": 1.0})]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """ST-06 and ST-07: a bit flip breaks one frame's quaternion, and one
    sets the tracker's own not-tracking bit."""
    tumble = _vector("rate_rad_s", TUMBLE_RAD_S)
    return [
        CaseConfig("ST-06", "bench", 4.0, title="Bit flip in a quaternion", profile=tumble,
                   criteria=[_flag(2, 2.0, 0.2), _error(window=[2.2, 4.0])],
                   faults=[BenchFault("bit_flip", start_s=2.0, signal="q_case[1]", bit=30)]),
        CaseConfig("ST-07", "bench", 4.0, title="The tracker stops tracking", profile=tumble,
                   criteria=[_flag(1, 2.0, 0.2), _c("max", "valid", "<=", 0.0, "[-]", window=[2.0, 2.1])],
                   faults=[BenchFault("bit_flip", start_s=2.0, signal="st_status", bit=0)]),
    ]
