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

"""The SIL comparison (SRS-F-19), without Basilisk: residual statistics
per signal, never-written outputs, NaN, the sampled series, timing
summaries and the report's JSON, CSV and plottable forms."""

import csv
import json
import math
import struct

import numpy as np
import pytest

from spacemissionstudio.fsw_export.model import layout_hash
from spacemissionstudio.sil.contract import PortSpec
from spacemissionstudio.sil.report import Comparator, SilReport, timing_summary

# A payload of a double[3] and an int32, 4 bytes of padding: what leaves() reads, padding skipped.
LAYOUT = {"itemsize": 32, "fields": [{"name": "torque", "offset": 0, "shape": [3], "kind": "<f8"},
                                     {"name": "count", "offset": 24, "shape": [], "kind": "<i4"}]}
OUT = PortSpec("rw_torqueOutMsg", "Demo", 32, layout_hash("Demo", LAYOUT))
TLM = PortSpec("guid_out", "Demo", 32, layout_hash("Demo", LAYOUT))


def _payload(x, y, z, n):
    return struct.pack("<3di", x, y, z, n) + b"\xff" * 4  # padding differs on purpose: never compared


def _report(**changes):
    fields = dict(spacecraft="sat-1", binary="/x/fsw_host", binary_sha256="0" * 64, fsw_name="fake",
                  fsw_config_digest="0" * 64, scenario_config_digest="1" * 64, contract_version=1, rate_ns=1_000_000_000,
                  address_kind="unix")
    fields.update(changes)
    return SilReport(**fields)


def test_residuals_are_external_minus_reference_per_scalar_with_their_time():
    """Each scalar of each port: largest |residual| and when, RMS, largest
    |reference|; an output not written at a step is counted there, and a
    NaN on one side only is an infinite error."""
    comparator = Comparator([OUT], [TLM], {"Demo": LAYOUT}, expected_steps=4)
    ref = _payload(1.0, 2.0, 0.0, 5)
    comparator.add(0.0, [_payload(1.0, 2.5, 0.0, 5), ref], [ref, ref])
    comparator.add(1.0, [_payload(0.0, 2.0, 0.0, 6), None], [ref, ref])
    comparator.add(2.0, [_payload(float("nan"), 2.0, 0.0, 5), ref], [ref, ref])
    report = _report()
    comparator.finish(report)
    stats = {s.name: s for s in report.signals}
    assert set(stats) == {f"{p}.{f}" for p in ("rw_torqueOutMsg", "guid_out")
                          for f in ("torque[0]", "torque[1]", "torque[2]", "count")}
    assert stats["rw_torqueOutMsg.torque[1]"].max_abs_error == pytest.approx(0.5)
    assert stats["rw_torqueOutMsg.torque[1]"].time_of_max_s == 0.0
    assert stats["rw_torqueOutMsg.torque[1]"].rms_error == pytest.approx(math.sqrt(0.25 / 3))
    assert math.isinf(stats["rw_torqueOutMsg.torque[0]"].max_abs_error)
    assert stats["rw_torqueOutMsg.count"].max_abs_error == 1.0 and stats["rw_torqueOutMsg.count"].time_of_max_s == 1.0
    assert stats["guid_out.torque[0]"].steps_missing == 1 and stats["guid_out.torque[0]"].max_abs_error == 0.0
    assert stats["rw_torqueOutMsg.torque[1]"].max_abs_reference == 2.0
    assert "rw_torqueOutMsg.torque[2]" not in report.residuals  # zero on both sides throughout: no series
    assert report.sample_times_s == [0.0, 1.0, 2.0]
    assert np.isnan(report.residuals["guid_out.torque[0]"][1])


def test_a_flight_software_that_never_writes_is_reported_as_such():
    """Outputs the flight software never wrote are counted and reported as
    never written."""
    comparator = Comparator([OUT], [], {"Demo": LAYOUT}, expected_steps=2)
    for t in (0.0, 1.0):
        comparator.add(t, [None], [_payload(1.0, 0.0, 0.0, 0)])
    report = _report()
    comparator.finish(report)
    report.steps = comparator.steps
    assert report.signals_missing == 4 and report.max_abs_error == 0.0
    assert "4 never written" in report.summary_lines()[4]


def test_the_report_round_trips_and_exports(tmp_path):
    """JSON back to the same report; the CSV has a time column and one per
    sampled signal; to_result_set() gives one plottable series per port."""
    comparator = Comparator([OUT], [TLM], {"Demo": LAYOUT}, expected_steps=3)
    for t in (0.0, 1.0, 2.0):
        comparator.add(t, [_payload(t, 0.0, 0.0, 0), _payload(0.0, 0.0, 0.0, 0)], [_payload(0.0, 1.0, 0.0, 0)] * 2)
    report = _report(round_trip=timing_summary([1_000_000, 2_000_000, 3_000_000]))
    comparator.finish(report)
    report.steps = 3
    again = SilReport.from_json(report.to_json())
    assert again == report
    assert report.round_trip["max_s"] == pytest.approx(3e-3) and report.round_trip["mean_s"] == pytest.approx(2e-3)
    path = tmp_path / "residuals.csv"
    report.write_residuals_csv(path)
    rows = list(csv.reader(path.open()))
    assert rows[0][0] == "time_s" and len(rows) == 4 and "rw_torqueOutMsg.torque[0]" in rows[0]
    result = report.to_result_set()
    series = result.series["sat-1.sil_residual.rw_torqueOutMsg"]
    assert list(series.columns) == ["torque[0]", "torque[1]"] and series.data.shape == (3, 2)
    assert series.data[2, 0] == 2.0 and series.data[0, 1] == -1.0


def test_long_runs_keep_a_bounded_sample_of_the_residuals():
    """A long run keeps MAX_SAMPLES residual samples, evenly strided."""
    from spacemissionstudio.sil import report as module

    comparator = Comparator([OUT], [], {"Demo": LAYOUT}, expected_steps=module.MAX_SAMPLES * 3)
    for step in range(module.MAX_SAMPLES * 3):
        comparator.add(float(step), [_payload(1.0, 0.0, 0.0, 0)], [_payload(0.0, 0.0, 0.0, 0)])
    report = _report()
    comparator.finish(report)
    assert len(report.sample_times_s) == module.MAX_SAMPLES and report.sample_times_s[1] == 3.0


def test_the_report_is_strict_json_even_with_nan_and_infinite_residuals():
    """A NaN on one side (an infinite error) and a port not written (NaN
    samples): the JSON has no NaN or Infinity tokens, so strict parsers and
    CI tools read it, and it comes back as the same values. Equal
    infinities on both sides are no error."""
    comparator = Comparator([OUT], [TLM], {"Demo": LAYOUT}, expected_steps=2)
    ref = _payload(1.0, float("inf"), 0.0, 5)
    comparator.add(0.0, [_payload(float("nan"), float("inf"), 0.0, 5), None], [ref, ref])
    comparator.add(1.0, [ref, ref], [ref, ref])
    report = _report()
    comparator.finish(report)
    report.steps = 2
    stats = {s.name: s for s in report.signals}
    assert math.isinf(stats["rw_torqueOutMsg.torque[0]"].max_abs_error)
    assert stats["rw_torqueOutMsg.torque[1]"].max_abs_error == 0.0  # inf against inf
    text = report.to_json()
    json.loads(text, parse_constant=lambda token: pytest.fail(f"non-standard JSON token {token}"))
    again = SilReport.from_json(text)
    assert math.isinf(again.signals[0].max_abs_error) and again.signals[1].max_abs_reference == math.inf
    assert np.isnan(again.residuals["guid_out.torque[0]"][0])
    assert again.residuals["rw_torqueOutMsg.count"] == report.residuals["rw_torqueOutMsg.count"]


def test_a_report_keeps_its_provenance_and_an_earlier_one_still_reads():
    """Transparency audit, Phase 2g: a SIL report recorded the program's
    digests but not the tool's version, the scenario or the time. Its
    provenance goes through JSON and back; a report written before has
    none, and still reads."""
    provenance = {"spacemissionstudio_version": "1.3.1", "scenario_sha256": "ab" * 32,
                  "created_utc": "2026-10-29T00:00:00+00:00", "run": {"integrator": "rkf78"}}
    report = _report(provenance=provenance)
    assert SilReport.from_json(report.to_json()).provenance == provenance
    earlier = json.loads(_report().to_json())
    del earlier["provenance"]
    assert SilReport.from_json(json.dumps(earlier)).provenance == {}


def test_each_signal_has_its_payload_headers_unit():
    """Each scalar has its field's unit, as Basilisk's payload header writes
    it (Phase 8a): the statistics, the summary and an old report without
    units (read as none). By default the units are the vendored headers'."""
    from spacemissionstudio.fsw_export.documents import payload_units

    assert payload_units("CmdTorqueBody") == {"torqueRequestBody": "Nm"}
    assert payload_units("NoSuchPayload") == {}
    comparator = Comparator([OUT], [], {"Demo": LAYOUT}, expected_steps=1, units={"Demo": {"torque": "Nm"}})
    comparator.add(0.0, [_payload(1.5, 2.0, 0.0, 5)], [_payload(1.0, 2.0, 0.0, 5)])
    report = _report(steps=1)
    comparator.finish(report)
    assert {s.name: s.unit for s in report.signals} == {
        "rw_torqueOutMsg.torque[0]": "Nm", "rw_torqueOutMsg.torque[1]": "Nm", "rw_torqueOutMsg.torque[2]": "Nm",
        "rw_torqueOutMsg.count": ""}
    assert report.worst_signal.name == "rw_torqueOutMsg.torque[0]"
    lines = report.summary_lines()
    assert "largest |residual| 0.5 [Nm] over 4 signals" in lines[4]
    assert any(line.strip().startswith("rw_torqueOutMsg.torque[0]") and "max 0.5 [Nm] at t = 0 s" in line
               for line in lines)
    data = json.loads(report.to_json())
    assert [s.get("unit") for s in data["signals"]] == ["Nm", "Nm", "Nm", None]  # written only when it has one
    for stats in data["signals"]:
        stats.pop("unit", None)  # a report written before the units
    assert {s.unit for s in SilReport.from_json(json.dumps(data)).signals} == {""}
    plain = Comparator([OUT], [], {"Demo": LAYOUT}, expected_steps=1)  # "Demo" has no header: no units
    assert {s.unit for row in plain.stats for s in row} == {""}


def test_a_run_where_nothing_was_written_or_answered_says_so_not_residual_zero():
    """FSW-UX-13: with every signal unwritten the summary said "largest
    |residual| 0", which a CI log read as a perfect match. It now leads
    with "no output written"; every step dropped, and a run that did not
    complete, are named too (FSW-UX-08)."""
    comparator = Comparator([OUT], [], {"Demo": LAYOUT}, expected_steps=2)
    for t in (0.0, 1.0):
        comparator.add(t, [None], [_payload(1.0, 0.0, 0.0, 0)])
    report = _report(completed=True)
    comparator.finish(report)
    report.steps = comparator.steps
    lines = report.summary_lines()
    assert report.nothing_written
    assert "no output written by the flight software" in lines[4] and "largest |residual|" not in "\n".join(lines)
    assert "did not complete" not in lines[0]

    dropped = _report(steps=5, dropped_steps=5, completed=True)
    Comparator([OUT], [], {"Demo": LAYOUT}, expected_steps=5).finish(dropped)
    assert not dropped.nothing_written
    assert "every step was dropped" in dropped.summary_lines()[4]

    failed = _report(fsw_name="")
    Comparator([OUT], [], {"Demo": LAYOUT}, expected_steps=5).finish(failed)
    lines = failed.summary_lines()
    assert lines[0].startswith("SIL run of sat-1 against the program (") and "did not complete" in lines[0]
    assert "nothing compared: no step was run" in lines[4]


def test_the_inputs_of_a_failed_step_are_named_values_with_long_runs_folded():
    """The inputs sent at the step a run failed at, as the residuals are
    named, with units; a port not written is one row; three or more equal
    neighbours of one array are one row (FSW-UX-08)."""
    from spacemissionstudio.sil.report import fold_repeats, payload_values

    layout = {"itemsize": 48, "fields": [{"name": "speeds", "offset": 0, "shape": [5], "kind": "<f8"},
                                         {"name": "count", "offset": 40, "shape": [], "kind": "<i4"}]}
    port = PortSpec("rw_speedOutMsg", "Speeds", 48, layout_hash("Speeds", layout))
    other = PortSpec("nav_attOutMsg", "Speeds", 48, layout_hash("Speeds", layout))
    rows = payload_values([port, other], {"Speeds": layout},
                          [struct.pack("<5di", 2.5, 0.0, 0.0, 0.0, 1.0, 7) + bytes(4), None],
                          {"Speeds": {"speeds": "rad/s"}})
    assert rows == [("rw_speedOutMsg.speeds[0]", 2.5, "rad/s"), ("rw_speedOutMsg.speeds[1]", 0.0, "rad/s"),
                    ("rw_speedOutMsg.speeds[2]", 0.0, "rad/s"), ("rw_speedOutMsg.speeds[3]", 0.0, "rad/s"),
                    ("rw_speedOutMsg.speeds[4]", 1.0, "rad/s"), ("rw_speedOutMsg.count", 7.0, ""),
                    ("nav_attOutMsg", None, "")]
    assert fold_repeats(rows) == [("rw_speedOutMsg.speeds[0]", 2.5, "rad/s"),
                                  ("rw_speedOutMsg.speeds[1..3]", 0.0, "rad/s"),
                                  ("rw_speedOutMsg.speeds[4]", 1.0, "rad/s"), ("rw_speedOutMsg.count", 7.0, ""),
                                  ("nav_attOutMsg", None, "")]
    two = [("a[0]", 0.0, ""), ("a[1]", 0.0, ""), ("b[0]", 0.0, "")]
    assert fold_repeats(two) == two  # two equal values stay two rows


def test_the_timing_histogram_spans_the_stalls_and_stays_out_of_the_json():
    """Review FSW-UX-10 (slice SW-04): the Timing tab's histogram has
    log-spaced bins from the shortest to the longest time, so a few host
    stalls decades above the median still show; every time is counted.
    It is kept in memory only: the report's JSON is as before."""
    from spacemissionstudio.sil.report import timing_histogram

    times = [100_000] * 990 + [120_000] * 9 + [2_800_000]  # [ns]
    histogram = timing_histogram(times)
    assert sum(histogram["counts"]) == 1000 and len(histogram["counts"]) == len(histogram["edges_s"]) - 1
    assert histogram["edges_s"][0] == pytest.approx(1e-4) and histogram["edges_s"][-1] == pytest.approx(2.8e-3)
    ratios = np.diff(np.log(histogram["edges_s"]))
    assert np.allclose(ratios, ratios[0])  # even in log(time)
    assert histogram["counts"][-1] == 1  # the one stall, alone in the last bin
    assert timing_histogram([]) == {"edges_s": [], "counts": []}
    assert sum(timing_histogram([5_000, 5_000])["counts"]) == 2  # all equal: one narrow range, nothing lost
    report = SilReport(spacecraft="sat-1", binary="b", binary_sha256="0" * 64, fsw_name="", fsw_config_digest="",
                       scenario_config_digest="", contract_version=1, rate_ns=1, address_kind="unix",
                       round_trip=timing_summary(times), histograms={"round_trip": histogram})
    data = json.loads(report.to_json())
    assert "histograms" not in data and data["round_trip"]["jitter_s"] == pytest.approx(np.std(np.asarray(times) * 1e-9))
    assert SilReport.from_json(report.to_json()).histograms == {}


def test_the_comparator_gives_the_worst_residual_and_the_live_series_so_far():
    """Review FSW-UX-15 (slice SW-15): after each step the comparator
    knows that step's largest |residual| and the largest so far, with its
    signal, time and unit; its live result has the sampled residuals and
    the program's commands of the output ports, with only the signals used
    so far."""
    comparator = Comparator([OUT], [TLM], {"Demo": LAYOUT}, expected_steps=3,
                            units={"Demo": {"torque": "Nm"}})
    zero = _payload(0.0, 0.0, 0.0, 0)
    comparator.add(0.0, [_payload(1.0, 0.0, 0.0, 0), zero], [_payload(1.0, 0.0, 0.0, 0), zero])
    assert comparator.step_worst == (0.0, "") and comparator.worst[0] == 0.0
    comparator.add(1.0, [_payload(1.5, 0.0, 0.0, 0), zero], [_payload(1.0, 0.0, 0.0, 0), zero])
    assert comparator.step_worst == (0.5, "rw_torqueOutMsg.torque[0]")
    assert comparator.worst == (0.5, "rw_torqueOutMsg.torque[0]", 1.0, "Nm")
    comparator.add(2.0, [None, zero], [_payload(1.0, 0.0, 0.0, 0), zero])
    assert comparator.worst[0] == 0.5 and comparator.last_time_s == 2.0
    live = comparator.live_result("sat-1")
    assert set(live.series) == {"sat-1.sil_residual.rw_torqueOutMsg", "sat-1.sil_command.rw_torqueOutMsg"}
    commands = live.series["sat-1.sil_command.rw_torqueOutMsg"]
    assert commands.columns == ["torque[0]"] and list(commands.data[:2, 0]) == [1.0, 1.5]
    assert np.isnan(commands.data[2, 0])  # not written at that step
    assert Comparator([OUT], [], {"Demo": LAYOUT}, expected_steps=3).live_result("sat-1").series == {}
