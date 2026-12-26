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
"""The project file in the app (backlog PROJ-04; decisions PROJ-14 to
PROJ-17): File › Export project... and File › Import project... are in the
File menu and the command palette, run in a worker, write what
``project export`` and ``project import`` write, and show the import's
report as a NoteList."""

import json
import shutil
import zipfile
from pathlib import Path

import pytest

import spacemissionstudio
from spacemissionstudio import project_file
from controls import press_ok  # OK through its button (audit CQ-10)

pytestmark = pytest.mark.requires_gui

TEMPLATES = Path(spacemissionstudio.__file__).resolve().parent / "scenarios" / "templates"
REFERENCE = {"sha256": "0" * 64, "files": 0}  # the installed data is not read in these tests
_FIRST = "01_two_body_circular_orbit.json"
_SECOND = "02_elliptical_orbit_with_perturbations.json"


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    """The main window in a home of its own, with a fixed reference-data digest."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    monkeypatch.setattr(project_file, "reference_data_digest", lambda: dict(REFERENCE))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.resize(1280, 720)  # [px]
    w.show()
    yield w
    if w._project_job is not None:
        w._project_job.wait()
    w.close_own_windows()


def _folder(tmp_path: Path) -> Path:
    """Two templates in a folder; the second names a space-weather file that is not there."""
    folder = tmp_path / "mission"
    folder.mkdir()
    for name in (_FIRST, _SECOND):
        shutil.copy2(TEMPLATES / name, folder / name)
    second = folder / _SECOND
    data = json.loads(second.read_text(encoding="utf-8"))
    data["space_weather"]["msfc_file_path"] = "space-weather/not-there.txt"
    second.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return folder


def _wait(qtbot, window):
    qtbot.waitUntil(lambda: window._project_job is None, timeout=30_000)


def test_the_project_commands_are_in_the_file_menu_and_the_palette(window):
    """Reachability: both commands are in the File menu and in the command
    palette, under File, each with its tooltip."""
    labels = {entry.label for entry in window.palette_entries()}
    file_menu = next(menu for title, menu in window.menus.items() if title.replace("&", "") == "File")
    in_menu = [action.objectName() for action in file_menu.actions()]
    for command_id, label in (("file.export_project", "Export project..."),
                              ("file.import_project", "Import project...")):
        command = window.commands[command_id]
        assert f"File > {label}" in labels, command_id
        assert command_id in in_menu, command_id
        assert command.action.toolTip(), command_id


def test_the_export_dialog_offers_the_folder_its_file_and_results_off(qtbot, tmp_path):
    """The dialog starts at a folder with ``<folder>/<name>.smsproj`` and
    the results off (the owner's default); a file chosen by hand stays
    when the folder changes; a wrong name or folder keeps it open."""
    from PySide6.QtWidgets import QLabel

    from spacemissionstudio.gui import feedback
    from spacemissionstudio.gui.project_file_dialogs import ProjectExportDialog

    folder = _folder(tmp_path)
    dialog = ProjectExportDialog(folder)
    qtbot.addWidget(dialog)
    assert dialog.choices() == (folder, folder / "mission.smsproj", False)
    assert not dialog.results_check.isChecked() and dialog.results_check.toolTip()
    dialog.out_edit.setText(str(tmp_path / "out.zip"))
    dialog.out_edit.textEdited.emit("")  # as typing in the field does
    press_ok(dialog)
    assert dialog.result() == 0
    assert "ends in .smsproj" in dialog.findChild(QLabel, feedback._DIALOG_ERROR_NAME).text()
    dialog.set_folder(tmp_path)
    assert dialog.choices()[1] == tmp_path / "out.zip"  # chosen by hand: kept
    dialog.out_edit.setText(str(tmp_path / "out.smsproj"))
    dialog.results_check.setChecked(True)
    press_ok(dialog)
    assert dialog.result() == 1
    assert dialog.choices() == (tmp_path, tmp_path / "out.smsproj", True)


def test_export_project_writes_the_file_project_export_writes(window, qtbot, tmp_path, reported):
    """Export project... runs in a worker, writes the scenarios of the
    folder (no results unless asked) and says what it left out."""
    folder = _folder(tmp_path)
    out = tmp_path / "out" / "mission.smsproj"
    out.parent.mkdir()
    assert window.export_project(folder, out)
    assert not window.commands.action("file.export_project").isEnabled()  # one project job at a time
    _wait(qtbot, window)
    assert window.commands.action("file.export_project").isEnabled()
    manifest = project_file.read_manifest(out)
    assert [s["file"] for s in manifest["scenarios"]] == [_FIRST, _SECOND]
    assert manifest["results_included"] is False
    assert manifest["missing"] == [f"{_SECOND}: space-weather/not-there.txt (space_weather.msfc_file_path)"]
    message, kind = reported[-1]
    assert message.startswith("Wrote mission.smsproj: 2 scenarios") and "1 left out" in message
    assert kind == "warning"


def test_a_cancelled_export_writes_no_file_and_a_failed_one_says_why(window, qtbot, tmp_path, reported):
    """Cancel stops the export before its next scenario and leaves no file;
    a folder with no scenario is refused with the engine's reason."""
    from spacemissionstudio.gui.project_file_dialogs import ProjectJob

    folder = _folder(tmp_path)
    out = tmp_path / "cancelled.smsproj"
    job = ProjectJob("export", None, folder=folder, out_path=out, reference_data=REFERENCE)
    seen = []
    job.cancelled.connect(lambda: seen.append("cancelled"))
    job.request_cancel()
    job.start()
    job.wait()
    qtbot.waitUntil(lambda: seen == ["cancelled"], timeout=5_000)
    assert not out.exists() and not list(tmp_path.glob(".*.partial"))
    importing = ProjectJob("import", None, path=out, folder=tmp_path / "x")
    importing.request_cancel()
    assert not importing.cancellable and not importing._cancel  # an import is not cancelled

    empty = tmp_path / "empty"
    empty.mkdir()
    assert window.export_project(empty, tmp_path / "empty.smsproj")
    _wait(qtbot, window)
    message, kind = reported[-1]
    assert kind == "error" and "no scenario file in this folder" in message and "Nothing was written" in message


def test_import_project_reads_the_file_and_shows_its_report_as_a_note_list(window, qtbot, tmp_path, reported):
    """Import project... reads the file into the folder in a worker, then
    shows the report: what it wrote as a value sheet, what needs a look
    as a NoteList (here a reference missing at the export, and reference
    data that differs). Open Scenario... starts in that folder."""
    from spacemissionstudio.gui.value_sheet import NoteList

    folder = _folder(tmp_path)
    archive = tmp_path / "mission.smsproj"
    project_file.export_project(folder, archive, reference_data={"sha256": "1" * 64, "files": 3})
    target = tmp_path / "received"
    assert window.import_project(archive, target)
    _wait(qtbot, window)
    assert sorted(p.name for p in target.glob("*.json")) == [_FIRST, _SECOND]
    dialog = window._project_report
    assert dialog is not None and dialog.isVisible() and not dialog.isModal()
    assert isinstance(dialog.notes, NoteList)
    assert dialog.scenarios.notes == [_FIRST, _SECOND]
    notes = dialog.notes.notes
    assert any("missing at the export" in note and "not-there.txt" in note for note in notes)
    assert any("reference data differs" in note for note in notes)
    assert dict((name, value) for name, value, _unit in dialog.sheet.rows)["Scenarios"] == "2"
    assert reported[-1] == (f"Imported 2 scenarios into {target}", "warning")
    chosen = []
    window._confirm_discard_unsaved = lambda: True

    def pick(_parent, _title, start, _filter):
        chosen.append(start)
        return "", ""

    from PySide6.QtWidgets import QFileDialog

    original = QFileDialog.getOpenFileName
    QFileDialog.getOpenFileName = staticmethod(pick)
    try:
        dialog.open_button.click()
    finally:
        QFileDialog.getOpenFileName = original
    assert chosen == [str(target)]


def test_an_import_into_a_folder_with_other_files_is_refused(window, qtbot, tmp_path, reported):
    """A different file of the same name in the folder: nothing is
    imported, and the reason is said."""
    folder = _folder(tmp_path)
    archive = tmp_path / "mission.smsproj"
    project_file.export_project(folder, archive, reference_data=REFERENCE)
    target = tmp_path / "busy"
    target.mkdir()
    (target / _FIRST).write_text("{}", encoding="utf-8")
    assert window.import_project(archive, target)
    _wait(qtbot, window)
    message, kind = reported[-1]
    assert kind == "error" and "Import into an empty folder" in message
    assert window._project_report is None
    with zipfile.ZipFile(archive) as zf:
        assert project_file.MANIFEST in zf.namelist()


def test_a_long_import_folder_is_cut_in_its_middle_and_kept_whole_in_its_tooltip(app_look, qtbot, tmp_path):
    """Audit 2026-12 VC-02 (Windows CI): the import report showed its
    folder on one line, and a long folder (Windows' temporary folders are
    long) made the dialog 882 px wide, wider than a 1280 x 720 screen at
    UI scale 150 % (853 px). The folder is now cut in its middle; its
    tooltip has it whole."""
    from spacemissionstudio.gui.project_file_dialogs import ProjectImportReport

    folder = tmp_path.joinpath(*["a-long-folder-name"] * 8)
    report = project_file.ImportReport(folder, scenarios=["01_scenario.json"], files=1)
    dialog = ProjectImportReport(report, tmp_path / "mission.smsproj")
    qtbot.addWidget(dialog)
    label = dialog.sheet.value_labels[1]
    assert label.toolTip() == str(folder)
    assert "…" in label.text() and label.text().startswith(str(folder)[:3])
    assert dialog.minimumSizeHint().width() <= 700  # [px]
