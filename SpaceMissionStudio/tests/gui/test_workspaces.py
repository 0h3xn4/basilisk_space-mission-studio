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
"""The Thermal and Software areas (thermal review R2, FSW review SW-10):
two areas of the rail with one design, a side list of pages. Software
holds the flight software's projects and this session's SIL runs (it was
Exports › Flight Software); Thermal holds each spacecraft's thermal model
and the thermal analysis, whose tabs are the list's sections."""

import struct
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_LAYOUT = {"itemsize": 16, "fields": [{"name": "torque", "offset": 0, "shape": [2], "kind": "<f8"}]}


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


def _window(qtbot, monkeypatch, template: str | None = "33_microsat_thermal.json"):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    if template is not None:
        assert window.open_path(_TEMPLATES / template)
    return window


def _report(spacecraft="microsat-1", completed=True):
    from spacemissionstudio.sil.contract import PortSpec
    from spacemissionstudio.sil.report import Comparator, SilReport, timing_summary

    port = PortSpec("rw_torqueOutMsg", "Demo", 16, "0" * 16)
    comparator = Comparator([port], [], {"Demo": _LAYOUT}, expected_steps=3)
    for t in (0.0, 1.0, 2.0):  # [s]
        comparator.add(t, [struct.pack("<2d", 1.0 + t, 0.5)], [struct.pack("<2d", 1.0, 0.5)])
    report = SilReport(spacecraft=spacecraft, binary="/opt/fsw/fsw_host", binary_sha256="a" * 64,
                       fsw_name=spacecraft, fsw_config_digest="1" * 64, scenario_config_digest="1" * 64,
                       contract_version=1, rate_ns=1_000_000_000, address_kind="unix",
                       round_trip=timing_summary([200_000, 400_000]), execution=timing_summary([5_000, 6_000]),
                       completed=completed)
    comparator.finish(report)
    report.steps = 3
    return report


def _titles(workspace) -> list[str]:
    tree = workspace.tree
    return [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]


def test_the_rail_has_thermal_and_software_before_timeline_and_exports(qtbot, monkeypatch):
    """The two areas are on the rail with the subject workspaces, before
    Timeline and Exports (workspaces review 2026-12, D-2), and keep Ctrl+8
    and Ctrl+9, so Ctrl+1 to Ctrl+7 keep their areas; each shows its empty
    state while no scenario is open, like the other work areas."""
    window = _window(qtbot, monkeypatch, None)
    assert [area.id for area in window.shell.page_areas()][-5:] == [
        "thermal", "software", "timeline", "reports", "settings"]
    assert window.commands["go.thermal"].action.shortcut().toString() == "Ctrl+8"
    assert window.commands["go.software"].action.shortcut().toString() == "Ctrl+9"
    assert window.commands["go.reports"].action.shortcut().toString() == "Ctrl+7"
    for area_id in ("thermal", "software"):
        assert window.shell.page(area_id).showing_empty
    assert window.open_path(_TEMPLATES / "33_microsat_thermal.json")
    for area_id in ("thermal", "software"):
        assert not window.shell.page(area_id).showing_empty


def test_software_holds_the_projects_and_exports_no_longer_does(qtbot, monkeypatch):
    """Software › Projects is the flight software page; Exports has only
    All exports, whose flight software rows lead to Software (SW-10,
    decision FIL-6). Tools › Flight Software and the palette go there.
    Software › Firmware sits between Projects and SIL runs (FIL-09), and
    SIL criteria comes after SIL runs (FE-5), Modules and modes last (SW-22)."""
    from spacemissionstudio.gui.command_palette import matches
    from spacemissionstudio.gui.exports_page import EXPORTS

    window = _window(qtbot, monkeypatch)
    workspace = window.software_workspace
    assert _titles(workspace) == ["Projects", "Firmware", "SIL runs", "SIL criteria", "Modules and modes"]
    assert [window.reports_views.tabText(i) for i in range(window.reports_views.count())] == ["All exports"]
    assert window.reports_views.indexOf(window.flight_software_widget) < 0
    where = {export.key: export.made_in for export in EXPORTS}
    assert where["fsw_project"].startswith("Software › Projects")
    assert where["sil_report"].startswith("Software › SIL runs")
    window.commands["tools.flight_software"].action.trigger()
    assert window.shell.current_area() == "software" and window.current_view() is window.flight_software_widget
    assert window.top_bar.breadcrumb_label.text() == "Software › Projects"
    labels = [entry.label for entry in matches("SIL", window.palette_entries())]
    assert "Go to > Software" in labels


def test_the_palette_goes_to_software_firmware_and_its_jobs_start_there(qtbot, monkeypatch):
    """Tools › Firmware shows Software › Firmware; Build firmware and Run
    firmware tests show it too and press its buttons, which a scenario
    without a project leaves off (FIL-09, decision FT-5)."""
    window = _window(qtbot, monkeypatch)
    page = window.software_workspace.firmware_page
    window.commands["tools.firmware"].action.trigger()
    assert window.current_view() is page and window.top_bar.breadcrumb_label.text() == "Software › Firmware"
    window.show_view(window.flight_software_widget)
    window.commands["software.build_firmware"].action.trigger()
    assert window.current_view() is page and page._job is None
    window.commands["software.run_firmware_tests"].action.trigger()
    assert window.current_view() is page and page._job is None


def test_software_firmware_lists_the_projects_of_the_scenario_opened(qtbot, monkeypatch, tmp_path):
    """A scenario with a firmware project, opened in the window: Software ›
    Firmware lists it (the editor keeps the section, FIL-09)."""
    import json

    data = json.loads((_TEMPLATES / "07_attitude_pointing_with_adcs_hardware.json").read_text(encoding="utf-8"))
    data["firmware"] = {"version": 1, "projects": [
        {"id": "fw", "name": "Wheel firmware", "interface": {"kind": "reaction_wheel", "version": 1},
         "spacecraft": "sat-1", "source": {"folder": "fw"}}]}
    path = tmp_path / "with_firmware.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    window = _window(qtbot, monkeypatch, template=None)
    assert window.open_path(path)
    page = window.software_workspace.firmware_page
    page.refresh()
    page.wait()
    assert page.projects.row_count() == 1 and page.projects.cell(0, 0) == "Wheel firmware"
    assert page.source_sheet.value("Folder") == str((tmp_path / "fw").resolve())


def test_a_sil_run_lands_in_software_sil_runs_with_the_earlier_ones(qtbot, monkeypatch):
    """Each SIL run that ends, or does not start, is a row of Software ›
    SIL runs, newest first, and its comparison shows; picking an earlier
    row shows that run's comparison again."""
    window = _window(qtbot, monkeypatch)
    fsw, page = window.flight_software_widget, window.software_workspace.sil_runs_page
    assert page.comparison is fsw.comparison and page.isAncestorOf(fsw.comparison)
    assert not fsw.isAncestorOf(fsw.comparison)
    fsw.show_sil_report(_report())
    fsw.show_sil_refusal("microsat-1", "no program chosen: press Browse... beside Program")
    fsw.show_sil_report(_report(completed=False), "the program stopped at step 2")
    assert [run.outcome for run in page.runs] == ["Stopped", "Not started", "Completed"]
    assert page.table.row_count() == 3 and page.table.cell(0, 2) == "Stopped"
    assert page.table.cell(0, 0).endswith("Z")  # ISO 8601 UTC
    assert "Stopped: the program stopped at step 2" in fsw.comparison.status_label.text()
    page.table.view.selectRow(1)
    assert fsw.comparison.title_label.text() == "microsat-1: SIL run not started"
    page.table.view.selectRow(2)
    assert fsw.comparison.status_label.text().startswith("Completed")
    assert page.shown_run() is page.runs[2]


def test_prepare_a_sil_run_opens_run_in_sil_mode(qtbot, monkeypatch):
    """SIL runs' Prepare a SIL run chooses SIL beside Run and opens Run ›
    Run, where its program is picked (one Run, ux-audit U-18)."""
    window = _window(qtbot, monkeypatch)
    window.show_view(window.software_workspace.sil_runs_page)
    assert window.top_bar.breadcrumb_label.text() == "Software › SIL runs"
    window.software_workspace.sil_runs_page.setup_button.click()
    assert window.sil_run_action.isChecked()
    assert window.current_view() is window.run_page


def test_thermal_lists_each_spacecrafts_model_and_edits_it_in_the_scenario(qtbot, monkeypatch):
    """Thermal › Overview: a row per spacecraft with its model's size;
    Edit thermal model opens the model under Thermal › Model (thermal
    coherence TC-07: it opened Scenario › Spacecraft › <name> › Thermal
    model, which still shows the same editor)."""
    from spacemissionstudio.gui.thermal_workspace import PAGES

    window = _window(qtbot, monkeypatch)
    workspace = window.thermal_workspace
    assert _titles(workspace) == list(PAGES)
    page = workspace.models_page
    thermal = window.scenario_editor.to_scenario().spacecraft[0].thermal
    assert page.table.row_count() == 1
    assert page.table.cell(0, 0) == "microsat-1" and page.table.cell(0, 1) == "Modelled"
    assert page.table.cell(0, 2) == str(len(thermal.nodes))
    assert page.picked() == "microsat-1" and page.edit_button.isEnabled()
    page.edit_button.click()
    assert window.shell.current_area() == "thermal"
    assert workspace.current_page() is workspace.model_page
    assert workspace.editor_form() is window.scenario_editor._spacecraft_nodes[0].form


def test_thermal_says_why_an_orbit_only_spacecraft_has_no_model(qtbot, monkeypatch):
    """Orbit only (template 22): the row says the model needs Full attitude."""
    from spacemissionstudio.gui.thermal_workspace import NEEDS_ATTITUDE

    window = _window(qtbot, monkeypatch, "22_starter_first_leo_satellite.json")
    page = window.thermal_workspace.models_page
    assert page.table.cell(0, 1) == NEEDS_ATTITUDE
    assert "Orbit only simulates no attitude" in (page.table.cell_tooltip(0, 1) or "")


def test_thermal_analysis_is_the_shared_page_with_its_tabs_in_the_list(qtbot, monkeypatch):
    """Thermal › Results brings the one thermal page; its tabs are the
    list's sections (Studies a node of its own, thermal coherence TC-11)
    and its own tab bar is hidden there; a section shows its tab, and a tab
    the page picks itself moves the list. Run › Thermal takes the page
    back, with its tab bar."""
    from spacemissionstudio.gui.thermal_widget import TABS

    window = _window(qtbot, monkeypatch)
    window.show()
    workspace, page = window.thermal_workspace, window.thermal_widget
    analysis = workspace.analysis_item
    assert [analysis.child(i).text(0) for i in range(analysis.childCount())] == [t for t in TABS if t != "Studies"]
    window.shell.show_area("thermal")
    workspace.tree.setCurrentItem(workspace.studies_item)
    assert workspace.analysis_holder.isAncestorOf(page)
    assert page.tabs.tabText(page.tabs.currentIndex()) == "Studies"
    assert page.tabs.tabBar().isHidden()
    assert window.current_view() is page
    assert window.top_bar.breadcrumb_label.text() == "Thermal › Studies"
    page.tabs.setCurrentIndex(list(TABS).index("Notes"))
    assert workspace.tree.currentItem().text(0) == "Notes"
    window.show_view(window.run_views)
    run = window.run_views
    run.setCurrentIndex([run.tabText(i) for i in range(run.count())].index("Thermal"))
    qtbot.waitUntil(lambda: run.indexOf(page) >= 0, timeout=5000)
    assert not page.tabs.tabBar().isHidden()
    window.commands["go.thermal"].action.trigger()  # the area opens on Analysis: the page comes back
    qtbot.waitUntil(lambda: workspace.analysis_holder.isAncestorOf(page), timeout=5000)
    assert page.tabs.tabBar().isHidden()


def test_thermal_analysis_keeps_the_tab_bar_while_in_its_own_window(qtbot, monkeypatch):
    """The thermal page in its own window keeps its tab bar, whichever
    place holds its placeholder."""
    window = _window(qtbot, monkeypatch)
    workspace, page = window.thermal_workspace, window.thermal_widget
    window.thermal_tab.move_to(workspace.analysis_holder)
    assert page.tabs.tabBar().isHidden()
    window.breakouts.detach("thermal")
    assert not page.tabs.tabBar().isHidden()
    window.breakouts.attach("thermal")
    assert workspace.analysis_holder.isAncestorOf(page) and page.tabs.tabBar().isHidden()
