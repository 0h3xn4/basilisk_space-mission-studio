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
"""The report of a firmware test and its evidence folder (slice FIL-18,
decisions FR-1 to FR-7): the reference firmware's cases give a report
with one verdict row per criterion and its trace, the evidence files of
design section 9.5, CSV series at the device step, and an HTML page that
fetches nothing and runs nothing."""

import csv
import json
import re
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio.fil import report as fil_report
from spacemissionstudio.fil.cases import ERROR, PASSED, run_case, wheel_limits
from spacemissionstudio.fil.interfaces import get
from spacemissionstudio.fil.library.reaction_wheel import standard_cases
from spacemissionstudio.fil.plants.wheel_drive import DriveParameters
from spacemissionstudio.schema import firmware
from spacemissionstudio.schema.scenario import ActuatorConfig

RW = get("reaction_wheel", 1)
_WINDOWS = sys.platform == "win32"
_DATA = Path(__file__).resolve().parent / "data" / "fil"
_RATE_NS = 10_000_000  # [ns] 100 Hz
_WHEEL = ActuatorConfig(kind="reaction_wheel", name="rw1", params={
    "gsHat_B": [1.0, 0.0, 0.0], "rw_type": "custom", "maxMomentum": 6.0, "Omega_max": 6000.0, "u_max": 0.05})


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    from spacemissionstudio.fil.build import build
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.device_build import device_spec
    from spacemissionstudio.fil.flags import FlagOptions

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")
    root = Path(tempfile.mkdtemp(prefix="smsp")) if _WINDOWS else tmp_path_factory.mktemp("report")
    source = root / "src"
    source.mkdir()
    (source / "rw_firmware.c").write_text((_DATA / "rw_reference" / "rw_firmware.c").read_text(encoding="utf-8"))
    options = FlagOptions(libraries=() if _WINDOWS else ("m",))
    result = build(device_spec(source, RW, ("rw_firmware.c",), options=options, device="rw1", rate_ns=_RATE_NS),
                   finding.selected, root / "builds")
    assert result.succeeded, result.error
    return result


@pytest.fixture(scope="module")
def results(built, tmp_path_factory):
    cases = {c.id: c for c in standard_cases(wheel_limits(_WHEEL))}
    run_dir = tmp_path_factory.mktemp("runs")
    program = built.programs["fil_host"]
    ran = [run_case(cases[k], program, RW, _WHEEL, "rw1", _RATE_NS, DriveParameters(), seed=1, run_dir=run_dir / k)
           for k in ("RW-01", "RW-05")]
    ran.append(run_case(cases["RW-02"], run_dir / "no_such_program", RW, _WHEEL, "rw1", _RATE_NS, DriveParameters(),
                        run_dir=run_dir / "missing"))
    return ran


def _project(plant=None):
    return firmware.FirmwareProject(id="wheel-fw", name="Wheel firmware", interface=firmware.InterfaceRef("reaction_wheel"),
                                    spacecraft="sat", source=firmware.SourceConfig(folder="src"), plant=plant or {})


def _report(built, results, plant=None):
    from spacemissionstudio.hashing import file_sha256

    context = fil_report.ReportContext(_project(plant), "rw1", RW, file_sha256(built.programs["fil_host"]),
                                       built.record, "Template 07")
    return fil_report.build(context, results)


def test_the_report_has_a_verdict_row_and_a_trace_per_criterion(built, results):
    """The report has the summary, one verdict row per criterion with its trace, and strict JSON."""
    report = _report(built, results)
    assert (report["format"], report["version"]) == ("fil_report", 1)
    summary = report["summary"]
    assert summary["counts"] == {"passed": 2, "failed": 0, "error": 1}
    assert summary["build_key"] == built.key and len(summary["program_sha256"]) == 64
    assert summary["compiler"]["name"] and summary["rate_hz"] == 100.0
    assert len(report["verdicts"]) == sum(len(r.criteria) for r in results)
    for row in report["verdicts"]:
        assert row["verdict"] == PASSED and row["margin"] >= 0.0
        assert row["trace"]["equation_id"] == f"fil.{row['metric']}"
    json.dumps(report, allow_nan=False)  # strict JSON: a value that is not finite is null


def test_a_case_that_cannot_start_is_an_error_with_no_series(built, results):
    """A case whose program is missing is an error with no series file."""
    case = _report(built, results)["cases"][2]
    assert case["verdict"] == ERROR and "no such program" in case["error"]
    assert case["series_file"] is None and case["steps"] == 0


def test_the_findings_name_the_plant_values_the_project_sets(built, results):
    """A plant value the project sets is a configuration finding."""
    findings = _report(built, results, plant={"bus_voltage_V": 24.0})["findings"]
    assert {"kind": "configuration", "case": "", "text": "plant.bus_voltage_V = 24 (not the default)"} in findings


def test_the_evidence_folder_holds_the_files_of_section_9_5(built, results, tmp_path):
    """The evidence folder holds the files of design section 9.5, and the report reads back."""
    report = _report(built, results)
    written = fil_report.write_evidence(tmp_path, report, results, RW, build_record=built.record,
                                        scenario_as_run='{"schema_version": 17}\n', drive_current_max_A=2.5)
    names = {p.relative_to(tmp_path).as_posix() for p in written}
    assert names == {"build.json", "cases/RW-01.csv", "cases/RW-05.csv", "fil_report.html", "fil_report.json",
                     f"interface/{RW.header_name}", f"interface/{RW.icd_name}", "provenance.json",
                     "scenario_as_run.json"}
    assert fil_report.read(tmp_path / "fil_report.json") == report
    provenance = json.loads((tmp_path / "provenance.json").read_text(encoding="utf-8"))
    block = provenance["cases"]["RW-01"]["firmware"]
    assert block["build_key"] == built.key and block["device_period_s"] == pytest.approx(0.01)


def test_each_csv_has_a_row_per_device_step(built, results, tmp_path):
    """Each case's CSV file has its series as columns and one row per device step."""
    fil_report.write_evidence(tmp_path, _report(built, results), results, RW)
    for result in results[:2]:
        with (tmp_path / "cases" / f"{result.case.id}.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.reader(stream))
        assert rows[0] == list(result.bench.series)
        assert len(rows) - 1 == len(result.bench.series["time_s"]) == result.bench.steps
        assert float(rows[2][0]) == pytest.approx(0.01)


def test_the_html_page_fetches_nothing_and_runs_nothing(built, results, tmp_path):
    """The HTML page has no script and no network reference, and has each case and its plots."""
    fil_report.write_evidence(tmp_path, _report(built, results), results, RW, drive_current_max_A=2.5)
    page = (tmp_path / "fil_report.html").read_text(encoding="utf-8")
    assert "<script" not in page.lower()
    assert not re.search(r"""(src|href|xmlns)\s*=\s*["']?(https?:)?//""", page, re.I)
    assert "@import" not in page and "url(" not in page and "http" not in page.lower()
    for case_id in ("RW-01", "RW-02", "RW-05"):
        assert f"Case {case_id}" in page
    assert page.count("<svg") == 12  # six plots for each case that ran
    assert "no such program" in page


def test_a_file_that_is_not_a_report_or_is_newer_is_refused(tmp_path):
    """A file of another format, of a newer version or missing is refused."""
    path = tmp_path / "x.json"
    path.write_text('{"format": "sil_report", "version": 1}', encoding="utf-8")
    with pytest.raises(fil_report.ReportError, match="not a firmware test report"):
        fil_report.read(path)
    path.write_text('{"format": "fil_report", "version": 2}', encoding="utf-8")
    with pytest.raises(fil_report.ReportError, match="reads up to 1"):
        fil_report.read(path)
    with pytest.raises(fil_report.ReportError, match="cannot read"):
        fil_report.read(tmp_path / "missing.json")


def test_the_plots_keep_a_one_step_spike():
    """The page draws at most 640 points per line, and keeps each bucket's
    extremes (design section 9.4: the step time's worst step shows)."""
    import numpy as np

    t = np.arange(100_000) * 0.01
    y = np.zeros_like(t)
    y[54_321] = 7.0
    ts, ys = fil_report._envelope(t, y)
    assert len(ts) <= 640 and ys.max() == 7.0


def test_a_stretch_without_numbers_is_left_out_of_a_long_plot():
    """A busy computer drops steps, so a long run can have a stretch with no
    number in it: the plot has a line for the rest, and a line with no
    number at all is drawn empty."""
    import numpy as np

    t = np.arange(10_000) * 0.01  # [s]
    y = np.sin(t)
    y[2_000:4_000] = np.nan
    ts, ys = fil_report._envelope(t, y)
    assert np.isfinite(ys).all() and not ((ts > 20.0) & (ts < 39.9)).any()
    svg = fil_report._svg("Speed", "rad/s", t, [("speed", y), ("none", np.full_like(t, np.nan))], [])
    assert "nan" not in svg and svg.count("<polyline") == 2


def test_the_line_names_clear_the_time_label_without_dx():
    """Each line's name has its x in full and no dx, which Qt's SVG renderer
    ignores (slice FIL-25: the name sat on the "0 s" label in the app)."""
    import numpy as np

    t = np.linspace(0.0, 2.0, 50)
    svg = fil_report._svg("Torque", "N*m", t, [("cmd_torque_Nm", t), ("motor_torque_Nm", -t)], [])
    assert " dx=" not in svg
    names = [float(x) for x in re.findall(r'<text x="([0-9.]+)"[^>]*fill="[^"]+">\w+_Nm<', svg)]
    first_label = float(re.search(r'<text x="([0-9.]+)"[^>]*>0 s<', svg).group(1))
    assert len(names) == 2 and names[0] >= first_label + 40 and names[1] > names[0]
