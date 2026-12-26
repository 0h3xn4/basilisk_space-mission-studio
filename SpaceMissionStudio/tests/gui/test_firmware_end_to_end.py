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
"""Firmware in the loop end to end (slice FIL-25, phase 1 acceptance): in
the main window, New Firmware Test... adds a wheel project for the
reference firmware, Run Firmware Tests builds it and runs every standard
bench case, and Export Evidence... writes the folder, whose report reads
back with every case passed."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

pytestmark = [pytest.mark.requires_gui, pytest.mark.requires_basilisk]

_DATA = Path(__file__).resolve().parents[1] / "data" / "fil"
_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
#: Judged on the host's timing, not on the firmware: RW-11's dropped steps (a 10 ms deadline on a busy CI
#: runner), as in tests/test_fil_rw_cases.py. Its step time is still checked.
_HOST_TIMED = {("RW-11", "dropped_steps")}


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The app's firmware folder in the test's folder (short on Windows: FB-11)."""
    root = Path(tempfile.mkdtemp(prefix="smse")) if sys.platform == "win32" else tmp_path / "fil"
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: root)
    monkeypatch.setattr("spacemissionstudio.fil.compilers.data_dir", lambda: root)
    return root


@pytest.fixture
def compiler_found():
    from spacemissionstudio.fil.compilers import find_compilers

    finding = find_compilers(chosen="")
    if finding.selected is None:
        pytest.skip(f"no usable C compiler: {finding.summary}")


def test_from_new_firmware_test_to_the_exported_evidence(qtbot, monkeypatch, home, tmp_path, compiler_found):
    """The whole phase 1 workflow through the window's commands: the wizard
    names the folder of the reference firmware, the page builds it and runs
    the interface's standard cases, each passes (RW-11's dropped steps are
    the host's timing), and the exported evidence holds the report, its
    page, a CSV file per case and the build record."""
    pytest.importorskip("Basilisk")
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    from spacemissionstudio.fil import report as fil_report
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    path = tmp_path / "wheel.json"
    path.write_text(next(_TEMPLATES.glob("07_*.json")).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "fw").mkdir()
    shutil.copy(_DATA / "rw_reference" / "rw_firmware.c", tmp_path / "fw" / "rw_firmware.c")
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(path)

    def run(wizard):
        wheel = next(i for i, choice in enumerate(wizard.choices) if not choice.is_attitude)
        wizard.choice_list.setCurrentRow(wheel)
        wizard.go(1)
        wizard.folder_edit.setText("fw")
        wizard.go(3)
        return wizard.create()

    monkeypatch.setattr(window, "exec_firmware_wizard", run)
    window.commands["software.new_firmware_test"].action.trigger()
    page = window.software_workspace.firmware_page
    assert window.current_view() is page and page.projects.row_count() == 1
    qtbot.waitUntil(lambda: page.run_button.isEnabled(), timeout=10_000)
    window.commands["software.run_firmware_tests"].action.trigger()
    qtbot.waitUntil(lambda: page._job is None and page.shown_report is not None, timeout=900_000)
    report = page.shown_report
    counts = report["summary"]["counts"]
    failing = [(v["case"], v["metric"], v["value"], v["limit"], v["note"]) for v in report["verdicts"]
               if v["verdict"] != "passed" and (v["case"], v["metric"]) not in _HOST_TIMED]
    errors = [(case["id"], case["error"]) for case in report["cases"] if case["verdict"] == "error"]
    assert failing == [] and errors == [], (failing, errors)
    assert counts["passed"] + counts["failed"] == len(report["cases"])
    assert {"RW-01", "RW-11", "RW-16"} <= {case["id"] for case in report["cases"]}  # bench cases, with faults
    assert page.status(page.project().id) == ("Passed" if counts["failed"] == 0 else "Failed")
    out = tmp_path / "evidence"
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda *a, **k: str(out)))
    page.export_button.click()
    assert f"to {out}" in page.report_note.text()
    for name in ("fil_report.json", "fil_report.html", "build.json", "provenance.json", "scenario_as_run.json"):
        assert (out / name).is_file(), name
    assert len(list((out / "cases").glob("*.csv"))) == len(report["cases"])
    again = fil_report.read(out / "fil_report.json")
    assert again["summary"]["counts"] == counts and again["summary"]["build_key"]
    assert json.loads((out / "scenario_as_run.json").read_text(encoding="utf-8"))["firmware"]["projects"]
