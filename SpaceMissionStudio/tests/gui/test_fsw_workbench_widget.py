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
"""The Flight Software page (SRS-F-18): each spacecraft's export state,
and an export recorded back into the scenario."""

import copy
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture
def short_home(tmp_path, monkeypatch):
    """The app's home folder: ``tmp_path``, but a short folder on Windows.
    MSVC's ``cl.exe`` cannot open a path over 260 characters (decision
    FB-11), and pytest's folders there are about 110 characters long."""
    if sys.platform != "win32":
        yield tmp_path
        return
    folder = Path(tempfile.mkdtemp(prefix="sms"))
    monkeypatch.setattr(Path, "home", lambda: folder)
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


def _scenario():
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(next(_TEMPLATES.glob("06_*.json")))
    probe = copy.deepcopy(scenario.spacecraft[0])
    probe.name, probe.fsw_mode, probe.actuators = "probe", None, []
    scenario.spacecraft.append(probe)
    return scenario


def _record(tmp_path, scenario):
    from spacemissionstudio.fsw_export import digest
    from spacemissionstudio.schema.scenario import FswExportRecord

    folder = tmp_path / "fsw"
    folder.mkdir()
    (folder / "ICD.md").write_bytes(b"# ICD\n")  # the bytes hashed below, on Windows too
    record = FswExportRecord(spacecraft="sat-1", path=str(folder),
                             config_digest=digest.fsw_config_digest(scenario, "sat-1"), exported_utc="earlier",
                             parts=digest.fsw_config_parts(scenario, "sat-1"))
    (folder / "manifest.json").write_text(json.dumps({"config_digest": record.config_digest,
                                                      "files": {"ICD.md": hashlib.sha256(b"# ICD\n").hexdigest()}}))
    return folder, record


def test_each_spacecraft_shows_its_export_state(qtbot, tmp_path):
    """Up to date, then stale naming what changed, then folder missing;
    a spacecraft without attitude flight software cannot be exported."""
    from spacemissionstudio.gui.fsw_workbench_widget import FlightSoftwareWidget

    scenario = _scenario()
    folder, record = _record(tmp_path, scenario)
    scenario.fsw_exports = [record]
    widget = FlightSoftwareWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    widget._refresh()
    card = widget.card("sat-1")
    assert card.badge.text() == "Up to date" and card.export_button.isEnabled() and card.open_button.isEnabled()
    probe = widget.card("probe")
    assert probe.badge.text() == "Not exportable" and not probe.export_button.isEnabled()
    assert "pointing mode not set" in probe.detail.text()
    scenario.spacecraft[0].control_params["K"] = 1.0
    widget._refresh()
    assert card.badge.text() == "Stale" and "control_params" in card.detail.text()
    (folder / "manifest.json").unlink()
    widget._refresh()
    assert card.badge.text() == "Folder missing"
    widget.set_scenario(None)
    widget._refresh()
    assert widget._placeholder.isVisibleTo(widget) and widget.card("sat-1") is None


def test_the_scenario_editor_keeps_the_export_records(qtbot, tmp_path):
    """No widget edits them, so they must survive opening and every edit."""
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    scenario = _scenario()
    _, record = _record(tmp_path, scenario)
    scenario.fsw_exports = [record]
    editor = ScenarioEditorWidget()
    qtbot.addWidget(editor)
    editor.from_scenario(scenario)
    assert editor.draft_scenario().fsw_exports == [record]
    with qtbot.waitSignal(editor.changed):
        editor.set_fsw_exports([])
    assert editor.draft_scenario().fsw_exports == []


@pytest.mark.requires_basilisk
def test_export_from_the_tab_records_it(qtbot, tmp_path):
    """Export... records a short run in a worker, writes the project and
    hands the new record to the scenario; the card then shows Up to date."""
    from spacemissionstudio.gui.fsw_workbench_widget import FlightSoftwareWidget

    scenario = _scenario()
    widget = FlightSoftwareWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    widget._refresh()
    assert widget.card("sat-1").badge.text() == "Not exported"
    widget.choose_folder = lambda name: tmp_path / "export"
    with qtbot.waitSignal(widget.exports_changed, timeout=120000) as signal:
        widget.card("sat-1").export_button.click()
    widget.wait_for_worker()
    (records,) = signal.args
    assert [r.spacecraft for r in records] == ["sat-1"] and (tmp_path / "export" / "CMakeLists.txt").is_file()
    assert widget.card("sat-1").badge.text() == "Up to date"


def test_an_export_ending_while_the_scenario_is_mid_edit_keeps_its_record(qtbot, tmp_path, monkeypatch):
    """The editor hands the tab no scenario while a half-typed edit does not
    validate. An export that finishes then still hands its record on (it
    went into a dropped slot exception before)."""
    from types import SimpleNamespace

    from spacemissionstudio.gui.fsw_workbench_widget import FlightSoftwareWidget

    scenario = _scenario()
    _, record = _record(tmp_path, scenario)
    widget = FlightSoftwareWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    from spacemissionstudio.gui import fsw_workbench_widget

    monkeypatch.setattr(fsw_workbench_widget, "start_detached", lambda worker: None)  # the export is not run
    widget._refresh()  # the cards, as when the tab is shown
    widget.choose_folder = lambda name: tmp_path / "export"
    widget.card("sat-1").export_button.click()  # Export starts, as a user does (audit CQ-10)
    widget.set_scenario(None)
    result = SimpleNamespace(manifest={"modules": [1, 2, 3], "recorded_steps": 5})
    with qtbot.waitSignal(widget.exports_changed) as signal:
        widget._worker.finished_ok.emit(result, record)  # as the export's thread ends
    assert [r.spacecraft for r in signal.args[0]] == ["sat-1"] and widget._busy is None


def test_the_card_keeps_saying_the_export_is_not_saved_until_the_next_save(qtbot, tmp_path, monkeypatch):
    """Review FSW-UX-05 (slice SW-02): after an export, the card says that
    the record is not saved yet, also after the page's own refresh (it
    went 300 ms later), until the scenario is saved."""
    from types import SimpleNamespace

    from PySide6.QtCore import QObject, Signal

    from spacemissionstudio.gui import fsw_workbench_widget
    from spacemissionstudio.gui.fsw_workbench_widget import FlightSoftwareWidget

    scenario = _scenario()
    _, record = _record(tmp_path, scenario)

    class _Worker(QObject):  # the export worker, without the short run it records
        finished_ok = Signal(object, object)
        failed = Signal(str)

        def __init__(self, _scenario, _name, folder, _overwrite):
            super().__init__()
            self._folder = folder

    result = SimpleNamespace(manifest={"modules": [1, 2], "recorded_steps": 5})
    monkeypatch.setattr(fsw_workbench_widget, "_ExportWorker", _Worker)
    monkeypatch.setattr(fsw_workbench_widget, "start_detached", lambda worker: worker.finished_ok.emit(result, record))
    widget = FlightSoftwareWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    widget._refresh()
    widget.choose_folder = lambda name: tmp_path / "new_export"
    widget.card("sat-1").export_button.click()
    card = widget.card("sat-1")
    widget.set_scenario(scenario)  # the editor hands the scenario back, with the record
    widget._refresh()
    assert card.badge.text() == "Up to date"
    assert card.unsaved.isVisibleTo(card) and card.unsaved.text().startswith("Not saved: Save the scenario")
    widget.mark_saved()
    assert not card.unsaved.isVisibleTo(card)


def test_the_sil_panel_names_where_its_program_came_from(qtbot, tmp_path):
    """Review FSW-UX-17 (slice SW-02): the SIL run panel says whether its
    program was built from this spacecraft's export (with the export's
    time and state) or not, so the card's badge is not read as the run's."""
    from test_sil_widgets import _report

    from spacemissionstudio.gui.fsw_workbench_widget import FlightSoftwareWidget

    scenario = _scenario()
    folder, record = _record(tmp_path, scenario)
    scenario.fsw_exports = [record]
    widget = FlightSoftwareWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    widget._refresh()
    report = _report()
    report.binary = str(folder / "build" / "fsw_host")
    widget.show_sil_report(report)
    origin = widget.comparison.origin_label.text()
    assert "export" in origin and "fsw" in origin and "earlier" in origin and "up to date" in origin
    report.binary = str(tmp_path / "elsewhere" / "fsw_host")
    widget.show_sil_report(report)
    assert widget.comparison.origin_label.text().startswith("Not built from")


@pytest.mark.requires_basilisk
@pytest.mark.requires_c_toolchain
def test_build_on_the_card_builds_the_export_and_shows_its_findings(qtbot, tmp_path, short_home):
    """Review FSW-UX-02 (slice SW-06): Build on an exported card builds
    fsw_host and fsw_adapter_host in a worker with the FIL pipeline; the
    card says "Building..." meanwhile, then what was built, with which
    compiler and how many warnings. A second Build reuses the build. A
    card without an export has Build off with the reason; Ctrl+B builds
    the only exported card."""
    from spacemissionstudio.fil.export_build import latest_programs
    from spacemissionstudio.fsw_export.records import export_flight_software
    from spacemissionstudio.gui.fsw_workbench_widget import FlightSoftwareWidget

    scenario = _scenario()
    _, record = export_flight_software(scenario, "sat-1", tmp_path / "export", steps=10)
    scenario.fsw_exports = [record]
    widget = FlightSoftwareWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    widget._refresh()
    card = widget.card("sat-1")
    assert card.build_button.isEnabled() and not widget.card("probe").build_button.isEnabled()
    assert "no export yet" in widget.card("probe").build_button.toolTip()
    card.build_button.click()
    assert card.badge.text() == "Building..." and card.build_button.text() == "Cancel Build"
    qtbot.waitUntil(lambda: widget.build_result("sat-1") is not None, timeout=180000)
    widget.wait_for_build()
    result = widget.build_result("sat-1")
    assert result.succeeded, result.error
    assert card.build_line.text().startswith("Built fsw_adapter_host and fsw_host with ")
    assert card.badge.text() == "Up to date" and card.build_button.text() == "Build"
    assert set(latest_programs(tmp_path / "export")) == {"fsw_host", "fsw_adapter_host"}
    widget.show()
    qtbot.waitExposed(widget)
    widget.build_action.trigger()  # Ctrl+B: the only exported card
    qtbot.waitUntil(lambda: widget.build_result("sat-1") is not result, timeout=180000)
    widget.wait_for_build()
    assert widget.build_result("sat-1").reused and card.build_line.text().startswith("Up to date:")
