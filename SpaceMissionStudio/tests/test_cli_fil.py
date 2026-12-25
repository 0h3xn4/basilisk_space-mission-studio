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
"""The command ``fil`` (slice FIL-21, decisions FC-1 to FC-8): ``fil
build`` builds a scenario's firmware project, ``fil test`` runs its cases
and writes the evidence, ``fil report`` reads a report; exit status 5
when a case fails or the sources differ from ``--expect-sources``."""

import json
import sys
import tempfile
from pathlib import Path

import pytest

from spacemissionstudio import cli

_DATA = Path(__file__).resolve().parent / "data" / "fil"
_TEMPLATE = (Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
             / "07_attitude_pointing_with_adcs_hardware.json")


@pytest.fixture(scope="module")
def compiler_found():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")


@pytest.fixture
def home(tmp_path, monkeypatch, compiler_found):
    """The firmware's own folder in the test's folder (short on Windows: FB-11)."""
    root = Path(tempfile.mkdtemp(prefix="smsc")) if sys.platform == "win32" else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    return root


def _scenario(tmp_path: Path, firmware: str = "rw_reference", cases=None, devices=("rw-1",),
              step_s: float | None = None) -> Path:
    data = json.loads(_TEMPLATE.read_text(encoding="utf-8"))
    if step_s is not None:
        data["sim_settings"]["dynamics_task_rate_s"] = step_s
    project = {"id": "wheel-fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
               "spacecraft": "sat-1", "devices": list(devices), "source": {"folder": "fw"}}
    if cases is not None:
        project["cases"] = cases
    data["firmware"] = {"version": 1, "projects": [project]}
    (tmp_path / "fw").mkdir(exist_ok=True)
    (tmp_path / "fw" / "rw_firmware.c").write_text((_DATA / firmware / "rw_firmware.c").read_text(encoding="utf-8"),
                                                    encoding="utf-8")
    path = tmp_path / "wheel.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    return path


def test_fil_build_prints_the_key_the_program_and_its_hash_and_reuses_it(home, tmp_path, capsys):
    """fil build prints the build key, the program and its SHA-256; a second build reuses it."""
    scenario = _scenario(tmp_path)
    assert cli.main(["fil", "build", str(scenario)]) == 0
    out = capsys.readouterr().out
    assert "built wheel-fw for rw-1: build key " in out and "SHA-256 " in out
    assert cli.main(["fil", "build", str(scenario), "--device", "rw-1"]) == 0
    assert "reused wheel-fw for rw-1" in capsys.readouterr().out
    assert len(list(home.glob("projects/wheel-fw-*/builds/*/build.json"))) == 1


def test_fil_test_runs_the_cases_and_writes_the_evidence(home, tmp_path, capsys):
    """fil test runs two cases, prints their verdicts and writes the evidence folder."""
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(_scenario(tmp_path)), "--case", "RW-01", "--case", "RW-05",
                       "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "RW-01    PASSED" in out and "Cases:     2 passed, 0 failed, 0 with errors" in out
    for name in ("fil_report.json", "fil_report.html", "cases/RW-01.csv", "cases/RW-05.csv", "build.json",
                 "provenance.json", "scenario_as_run.json"):
        assert (out_dir / name).is_file(), name
    assert json.loads((out_dir / "scenario_as_run.json").read_text(encoding="utf-8"))["firmware"]


def test_fil_test_flies_the_closed_loop_case_with_a_build_for_each_wheel(home, tmp_path, capsys):
    """A closed-loop case (RW-12, slice FIL-19) builds the firmware for each wheel of the project, flies the
    scenario with them and writes its series like a bench case's."""
    pytest.importorskip("Basilisk")
    rw12 = {"id": "RW-12", "kind": "closed_loop", "duration_s": 5.0, "title": "Closed loop", "criteria": [
        {"metric": "ratio_to_reference", "signal": "pointing_error_deg", "comparator": "<=", "limit": 1.1},
        {"metric": "max_abs", "signal": "wheel_speed_rad_s", "comparator": "<=", "limit": 1.0,
         "scale": "speed_max"}]}
    scenario = _scenario(tmp_path, cases=[rw12], devices=("rw-1", "rw-2"), step_s=0.1)
    out_dir = tmp_path / "evidence"
    status = cli.main(["fil", "test", str(scenario), "--out", str(out_dir)])
    out = capsys.readouterr().out
    assert status == 0, out
    assert "built wheel-fw for rw-2: build key " in out and "RW-12    PASSED" in out
    assert (out_dir / "cases" / "RW-12.csv").is_file()


def test_sil_flies_the_attitude_program_with_the_wheel_firmware(home, tmp_path, capsys, monkeypatch):
    """sil --wheel-firmware (slice FIL-19, owner answer Q4) builds the project for its wheel and flies the exported
    flight software and the firmware in one run."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.fil.compilers import find_compilers
    from spacemissionstudio.fil.export_build import build_export
    from spacemissionstudio.fsw_export.records import export_flight_software
    from spacemissionstudio.schema import load_scenario

    path = _scenario(tmp_path, step_s=0.1)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["sim_settings"]["duration_days"] = 2.0 / 86400.0
    path.write_text(json.dumps(data, indent=1), encoding="utf-8")
    export = (home if sys.platform == "win32" else tmp_path) / "export"
    monkeypatch.setattr("spacemissionstudio.fil.export_build.data_dir", lambda: home / "x")  # short on Windows (FB-11)
    export_flight_software(load_scenario(path), "sat-1", export, steps=10)
    built = build_export(export, find_compilers(chosen="").selected)
    assert built.succeeded, built.error
    status = cli.main(["sil", str(path), "--spacecraft", "sat-1", "--binary", str(built.programs["fsw_host"]),
                       "--transport", "pipe", "--wheel-firmware", "wheel-fw"])
    out = capsys.readouterr()
    assert status == 0, out.err
    assert "built wheel-fw for rw-1: build key " in out.out


def test_a_failing_case_gives_exit_status_5(home, tmp_path, capsys):
    """The broken firmware fails RW-03, and fil test exits with status 5.
    ``--junit`` and ``--summary-md`` give the case as a failure (slice
    SW-13: the writer ``sil`` uses)."""
    import xml.etree.ElementTree as ET

    status = cli.main(["fil", "test", str(_scenario(tmp_path, "rw_broken")), "--case", "RW-03", "--junit",
                       str(tmp_path / "j.xml"), "--summary-md", str(tmp_path / "s.md")])
    assert status == 5
    assert "RW-03    FAILED" in capsys.readouterr().out
    case = ET.parse(tmp_path / "j.xml").getroot().find("testsuite/testcase")
    assert case.get("name").startswith("RW-03") and case.find("failure") is not None
    assert "| failed | RW-03" in (tmp_path / "s.md").read_text()


def test_expect_sources_refuses_changed_code_before_it_compiles(home, tmp_path, capsys):
    """--expect-sources accepts the same code and refuses changed code with status 5, building nothing."""
    scenario = _scenario(tmp_path)
    assert cli.main(["fil", "build", str(scenario)]) == 0
    record = next(home.glob("projects/wheel-fw-*/builds/*/build.json"))
    assert cli.main(["fil", "build", str(scenario), "--expect-sources", str(record)]) == 0
    capsys.readouterr()
    source = tmp_path / "fw" / "rw_firmware.c"
    source.write_text(source.read_text(encoding="utf-8") + "\n/* changed */\n", encoding="utf-8")
    assert cli.main(["fil", "build", str(scenario), "--expect-sources", str(record)]) == 5
    assert "differ from the expected build record" in capsys.readouterr().err
    assert len(list(home.glob("projects/wheel-fw-*/builds/*/build.json"))) == 1  # nothing new was built


@pytest.mark.parametrize("extra, message", [
    (["--project", "other"], "no firmware project 'other'"),
    (["--device", "rw-2"], "does not run on 'rw-2'"),
    (["--case", "RW-99"], "no case RW-99"),
])
def test_a_project_device_or_case_that_is_not_there_is_refused(home, tmp_path, capsys, extra, message):
    """An unknown project, device or case is refused with status 1 and named."""
    assert cli.main(["fil", "test", str(_scenario(tmp_path)), *extra]) == 1
    assert message in capsys.readouterr().err


def test_a_scenario_without_a_firmware_project_is_refused(tmp_path, capsys):
    """A scenario with no firmware section is refused with status 1."""
    path = tmp_path / "plain.json"
    path.write_text(_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    assert cli.main(["fil", "build", str(path)]) == 1
    assert "no firmware project" in capsys.readouterr().err


def test_no_compiler_gives_exit_status_2(tmp_path, monkeypatch, capsys):
    """Without a usable C compiler, fil build exits with status 2."""
    monkeypatch.setattr("spacemissionstudio.commands.firmware._compiler", lambda choice: None)
    assert cli.main(["fil", "build", str(_scenario(tmp_path))]) == 2


def test_fil_report_prints_a_report_and_writes_its_page(home, tmp_path, capsys):
    """fil report prints a saved report, writes its HTML page and refuses a file that is not one."""
    out_dir = tmp_path / "evidence"
    assert cli.main(["fil", "test", str(_scenario(tmp_path)), "--case", "RW-01", "--out", str(out_dir)]) == 0
    capsys.readouterr()
    page = tmp_path / "again.html"
    assert cli.main(["fil", "report", str(out_dir / "fil_report.json"), "--html", str(page)]) == 0
    out = capsys.readouterr().out
    assert "Cases:     1 passed" in out and "unwritten_steps" in out
    assert page.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    (tmp_path / "bad.json").write_text("{}", encoding="utf-8")
    assert cli.main(["fil", "report", str(tmp_path / "bad.json")]) == 1
