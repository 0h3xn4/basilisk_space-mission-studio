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
"""The standard bench cases of the data handling interface, DHS-01 to
DHS-04, and the fault cases DHS-05 and DHS-06 (slice FIL-35, design
section 15.1 P2i).

The limits are defaults; the user changes each one. They suit template
26's data store: 3 Gbit, a camera of 80 kbit/s first (the most
important partition), housekeeping of 4 kbit/s second, and a 5 Mbit/s
downlink. A case fills the partitions at the start and opens the link
with ``access``.
"""

from __future__ import annotations

from ...schema.firmware import BenchFault, CaseConfig, CriterionConfig, SegmentConfig


def _c(metric, signal, comparator, limit, unit="", **values) -> CriterionConfig:
    return CriterionConfig(metric, signal, comparator, limit, unit, **values)


def _hold(signal: str, value: float, start=0.0, end=None) -> SegmentConfig:
    return SegmentConfig(signal, "hold", start_s=start, end_s=end, value=float(value))


def _flag(bit: int, event_s: float, latency_s: float) -> CriterionConfig:
    return _c("flag_latency", "status_flags", "<=", latency_s, "[s]", options={"bit": bit, "event_s": event_s})


def _pass(start: float, end: float) -> SegmentConfig:
    return _hold("access", 1.0, start, end)


def _first_partition_first(start: float, end: float) -> CriterionConfig:
    """Nothing of partition 1 goes down while partition 0 still holds data."""
    return _c("max", "sent_Mbit[1]", "<=", 0.0, "[Mbit]", window=[start, end])


def standard_cases() -> list[CaseConfig]:
    """DHS-01 to DHS-04, and the fault cases DHS-05 and DHS-06, with their
    default limits."""
    return [
        CaseConfig("DHS-01", "bench", 600.0, title="Keep every packet",
                   criteria=[_c("max", "lost_total_Mbit", "<=", 0.0, "[Mbit]"),
                             _c("max", "dropped_total_Mbit", "<=", 0.0, "[Mbit]"),
                             _c("change", "stored_total_Mbit", ">=", 50.0, "[Mbit]"),
                             _c("max", "status_flags", "<=", 0.0, "[-]"), _c("unwritten_steps", "", "<=", 0.0, "[-]"),
                             _c("step_time_p99", "", "<=", 50.0, "[us]")]),
        CaseConfig("DHS-02", "bench", 420.0, title="Send it all down in a pass",
                   profile=[_hold("initial_fill[0]", 0.3), _hold("initial_fill[1]", 0.05), _pass(60.0, 360.0)],
                   criteria=[_c("change", "sent_total_Mbit", ">=", 1050.0, "[Mbit]"),
                             _c("max", "stored_total_Mbit", "<=", 1.0, "[Mbit]", window=[320.0, 360.0]),
                             _first_partition_first(60.0, 230.0), _flag(2, 60.0, 1.0)]),
        CaseConfig("DHS-03", "bench", 300.0, title="Make room in a full store",
                   profile=[_hold("initial_fill[1]", 0.9995)],
                   criteria=[_c("max", "lost_Mbit[0]", "<=", 0.0, "[Mbit]"), _flag(0, 0.0, 1.0),
                             _flag(3, 0.0, 30.0)]),
        CaseConfig("DHS-04", "bench", 600.0, title="The link drops in a pass",
                   profile=[_hold("initial_fill[0]", 0.5), _pass(60.0, 200.0), _pass(260.0, 600.0)],
                   criteria=[_c("change", "sent_total_Mbit", ">=", 1500.0, "[Mbit]"), _flag(2, 260.0, 1.0),
                             _c("max", "sent_total_Mbit", "<=", 701.0, "[Mbit]", window=[200.0, 260.0])]),
        *fault_cases(),
    ]


def fault_cases() -> list[CaseConfig]:
    """DHS-05 and DHS-06: partition 0's reading drops to nothing, and a bit
    flip makes it huge, in a pass."""
    profile = [_hold("initial_fill[0]", 0.3), _hold("initial_fill[1]", 0.05), _pass(60.0, 360.0)]
    return [
        CaseConfig("DHS-05", "bench", 420.0, title="A partition's reading drops out", profile=profile,
                   criteria=[_flag(6, 100.0, 1.0), _first_partition_first(60.0, 230.0),
                             _c("change", "sent_total_Mbit", ">=", 1050.0, "[Mbit]")],
                   faults=[BenchFault("sensor_off", start_s=100.0, unit=0)]),
        CaseConfig("DHS-06", "bench", 420.0, title="Bit flip in a partition's reading", profile=profile,
                   criteria=[_flag(6, 100.0, 1.0), _first_partition_first(60.0, 230.0),
                             _c("change", "sent_total_Mbit", ">=", 1050.0, "[Mbit]")],
                   faults=[BenchFault("bit_flip", start_s=100.0, signal="stored_Mbit[0]", bit=30)]),
    ]
