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
"""The Attitude area (workspaces review 2026-12, slice A-1, WK-02): on the
rail with Ctrl+Shift+3, its Overview of each spacecraft's attitude, and the
pointing budget moved in from Budgets › Pointing, with its commands, its
fields' problems and the palette leading there."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_FULL_ATTITUDE = _TEMPLATES / "35_eo_operations_week.json"  # one spacecraft, wheels and rods, no pointing budget
_ORBIT_ONLY = _TEMPLATES / "38_budgets_equipment_power_mass_propellant.json"  # orbit only, a pointing budget


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    return w


def _titles(workspace) -> list[str]:
    tree = workspace.tree
    return [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())]


def _rows(table) -> list[list[str]]:
    return [[table.cell(r, c) for c in range(len(table.model.headers))] for r in range(table.row_count())]


def test_the_attitude_area_is_on_the_rail_with_its_pages_and_budgets_has_no_pointing_tab(window, qtbot):
    """Attitude sits after Budgets and Model in the rail order, with
    Ctrl+Shift+3, its full name in the header, the Go menu and the tooltip;
    its list is Overview, Pointing budget, Control margins; Budgets keeps Equipment, Power, Mass and
    Propellant. With nothing open it shows the empty state."""
    from PySide6.QtCore import Qt

    workspace = window.attitude_workspace
    order = [area.id for area in window.shell.page_areas()]
    assert order[order.index("budgets") + 1:order.index("budgets") + 4] == ["model", "orbit", "attitude"]
    page = window.shell.page("attitude")
    assert page.content is workspace and page.title_label.text() == "Attitude and pointing"
    assert page.showing_empty
    assert window.shell.rail.buttons["attitude"].text() == "Attitude"
    assert window.shell.rail.buttons["attitude"].toolTip() == "Attitude and pointing (Ctrl+Shift+3)"
    assert window.commands.action("go.attitude").text() == "Go to Attitude and pointing"
    assert "go.attitude" in [a.objectName() for a in window.menus["Go"].actions()]
    assert _titles(workspace) == ["Overview", "Attitude", "Sensors and actuators", "Navigation", "Pointing budget",
                                  "Control margins", "Actuator sizing", "Results"]  # wave 3: A-2 to A-4
    views = window.budgets_views
    # Equipment and Mass moved to the Spacecraft model area (slice M-1), Propellant to Orbit (O-2, ORB-6).
    assert [views.tabText(i) for i in range(views.count())] == ["Power"]
    assert all(command.area == "attitude" for command in window.commands if command.id.startswith("budgets.pointing."))

    window.resize(1400, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    # Its shortcuts take key presses in Qt's active window. activateWindow is only a request to the window system,
    # which other test workers' windows can keep from this one (Windows CI): Qt's own active window is set, as in
    # tests/gui/test_keyboard_cursor.py.
    import warnings

    from PySide6.QtWidgets import QApplication

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        QApplication.setActiveWindow(window)
    assert QApplication.activeWindow() is window
    assert window.open_path(_FULL_ATTITUDE)
    qtbot.keyClick(window, Qt.Key.Key_3, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert window.shell.current_area() == "attitude" and not page.showing_empty
    assert window.top_bar.breadcrumb_label.text() == "Attitude and pointing › Overview"


def test_the_overview_lists_each_spacecraft_s_attitude(window):
    """A full-attitude spacecraft reads Controlled, with its guidance mode,
    its actuators and sensors by kind and count, and no pointing budget."""
    assert window.open_path(_FULL_ATTITUDE)
    window.shell.show_area("attitude")
    overview = window.attitude_workspace.overview_page
    assert tuple(overview.table.model.headers) == ("Spacecraft", "State", "Guidance mode", "Actuators", "Sensors",
                                      "Pointing budget")
    assert _rows(overview.table) == [[
        "eo-micro", "Controlled", "Orbit-frame (nadir) pointing", "Reaction wheel × 4, Magnetorquer × 3",
        "Star tracker × 1, Gyro / IMU × 1, Sun sensor × 6, Magnetometer × 1", "None"]]
    assert overview.picked() == "eo-micro"
    assert overview.open_button.isEnabled() and overview.attitude_button.isEnabled()


def test_an_orbit_only_scenario_needs_full_attitude_and_still_shows_its_pointing_budget(window):
    """Orbit only simulates no attitude: the row says so and why, Edit
    attitude control is off with the reason, and the pointing budget,
    which needs no run, still shows its status."""
    assert window.open_path(_ORBIT_ONLY)
    window.shell.show_area("attitude")
    overview = window.attitude_workspace.overview_page
    row = _rows(overview.table)[0]
    assert row[:2] == ["eo-sat", "Needs Full attitude"] and row[5] == "All met"
    assert "Full attitude" in overview.table.cell_tooltip(0, 1)
    assert not overview.attitude_button.isEnabled()
    assert "Full attitude" in overview.attitude_button.toolTip()
    assert overview.open_button.isEnabled()


def test_open_pointing_budget_and_edit_attitude_control_go_where_they_say(window):
    """Open pointing budget shows the picked spacecraft's budget in the
    area; Edit attitude control shows its Attitude section under Attitude ›
    Attitude (A-2)."""
    assert window.open_path(_ORBIT_ONLY)
    window.shell.show_area("attitude")
    workspace = window.attitude_workspace
    workspace.overview_page.open_button.click()
    assert window.current_view() is workspace.pointing_budget_page
    assert workspace.pointing_page.spacecraft_name == "eo-sat"
    assert window.top_bar.breadcrumb_label.text() == "Attitude and pointing › Pointing budget"

    assert window.open_path(_FULL_ATTITUDE)
    window.shell.show_area("attitude")
    workspace.tree.setCurrentItem(workspace.overview_item)
    workspace.overview_page.attitude_button.click()
    assert window.shell.current_area() == "attitude" and workspace.current_page() is workspace.attitude_page
    assert workspace.attitude_page.picked() == "eo-micro"
    assert window.top_bar.breadcrumb_label.text() == "Attitude and pointing › Attitude"


def test_a_pointing_budget_field_leads_to_attitude_and_other_budgets_fields_to_budgets(window):
    """A field of a spacecraft's pointing budget (a problem, a trace's Go to)
    opens Attitude › Pointing budget of that spacecraft; another field of
    its budgets section opens Spacecraft model › Equipment list (slice M-1)."""
    assert window.open_path(_ORBIT_ONLY)
    window._open_field("spacecraft[eo-sat].budgets.pointing.requirements[0].limit")
    assert window.current_view() is window.attitude_workspace.pointing_budget_page
    window._open_field("spacecraft[eo-sat].budgets.equipment[0].mass")
    assert window.current_view() is window.model_workspace.equipment_list_page  # was Budgets › Equipment (M-1)


def test_the_palette_goes_to_each_page_of_the_area(window):
    """Ctrl+K offers "Go to > Attitude > <page>" for each page of the list
    and no longer Budgets › Pointing; the entry shows the page."""
    assert window.open_path(_ORBIT_ONLY)
    entries = {entry.label: entry for entry in window.palette_entries()}
    assert {"Go to > Attitude > Overview", "Go to > Attitude > Pointing budget"} <= set(entries)
    assert not any(label.startswith("Go to > Budgets > Pointing") for label in entries)
    entries["Go to > Attitude > Pointing budget"].run()
    assert window.current_view() is window.attitude_workspace.pointing_budget_page


def test_the_overview_fills_only_while_shown_and_says_when_the_scenario_has_problems(window):
    """An edit while another area shows costs the Overview nothing; shown,
    it fills. A scenario that does not validate empties it with the reason."""
    assert window.open_path(_FULL_ATTITUDE)
    window.shell.show_area("scenario")
    workspace = window.attitude_workspace
    assert workspace.overview_page.table.row_count() == 0  # never shown yet
    window.shell.show_area("attitude")
    assert workspace.overview_page.table.row_count() == 1
    workspace.set_scenario(None, None, problems=True)
    assert workspace.overview_page.table.row_count() == 0
    assert "Problems panel" in workspace.overview_page.table.empty_label.text()


def test_devices_text_counts_each_kind_in_the_order_first_met():
    """The Overview's actuators and sensors: each kind's name and count, in
    the order first met; "None" for none."""
    from types import SimpleNamespace

    from spacemissionstudio.gui.attitude_workspace import devices_text

    devices = [SimpleNamespace(kind=kind) for kind in ("reaction_wheel", "thruster", "reaction_wheel")]
    assert devices_text(devices) == "Reaction wheel × 2, Thruster × 1"
    assert devices_text([]) == "None"


# -- wave 3: borrowed sections (A-2), actuator sizing (A-3), results (A-4) ------------------------------------------

def test_the_attitude_sections_are_the_scenario_forms_own(window, qtbot):
    """Attitude, Sensors and actuators and Navigation show the spacecraft
    form's own sections of those names; they go back to the form when
    another area shows."""
    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_FULL_ATTITUDE)
    workspace = window.attitude_workspace
    window.shell.show_area("attitude")
    for page, section in ((workspace.attitude_page, "Attitude"), (workspace.sensors_page, "Sensors and actuators"),
                          (workspace.navigation_page, "Navigation")):
        workspace.show_page(page)
        qtbot.waitUntil(lambda page=page: page.form() is not None)
        assert page.form() is window.scenario_editor.section_form("eo-micro", section)
        assert page.holder.indexOf(page.share().widget) >= 0
    form = workspace.navigation_page.form()
    window.shell.show_area("scenario")
    for page in (workspace.attitude_page, workspace.sensors_page, workspace.navigation_page):
        assert form.tabs.indexOf(page.share().widget) >= 0


def test_an_orbit_only_scenario_offers_full_attitude_on_the_attitude_sections(window, qtbot):
    """Orbit only hides the form's Attitude and Sensors and actuators: their
    pages say why and switch to Full attitude, after which the section
    shows."""
    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_ORBIT_ONLY)
    workspace = window.attitude_workspace
    window.shell.show_area("attitude")
    page = workspace.attitude_page
    workspace.show_page(page)
    qtbot.wait(50)
    assert page.stack.currentWidget() is page.full_attitude_state and page.form() is None
    assert not hasattr(workspace.navigation_page, "needs_full_attitude")  # navigation is not hidden in orbit only
    page.full_attitude_state.button.click()
    qtbot.waitUntil(lambda: window.scenario_editor.simulation_mode_combo.currentData() == "full_attitude")
    qtbot.waitUntil(lambda: page.form() is not None)
    assert page.stack.currentWidget() is page.holder


def test_actuator_sizing_and_blinding_take_the_runs_model_analyses(window, monkeypatch):
    """Actuator sizing and Results › Sensor blinding are the model analyses'
    disturbance torques and blinding parts, fed with the run as Results ›
    Model Analyses is."""
    workspace = window.attitude_workspace
    assert set(workspace.sizing_view.groups) == {"disturbance_torques"}
    assert set(workspace.blinding_view.groups) == {"blinding"}
    assert {workspace.sizing_view, workspace.blinding_view} <= set(window.model_analyses_views)
    fed = []
    for view in (workspace.sizing_view, workspace.blinding_view):
        monkeypatch.setattr(view, "set_run", lambda scenario, result, base_dir=None, view=view:
                            fed.append((view, scenario, result)))
    window._set_model_analyses_tab(None, None)
    assert [(view, scenario, result) for view, scenario, result in fed] == [
        (workspace.sizing_view, None, None), (workspace.blinding_view, None, None)]


def test_the_attitude_results_show_its_plots_events_and_blinding(window, qtbot):
    """Attitude › Results: the Plots view on the Attitude and Sensors
    groups, a Timeline of mode changes and blinding, the blinding table,
    and Open Sky View, off without a sky to show."""
    from spacemissionstudio.engine import events as event_model

    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_FULL_ATTITUDE)
    workspace = window.attitude_workspace
    page = workspace.results_page
    assert page.keys() == ["Plots", "Events", "Sensor blinding"]
    results = workspace.results_item
    assert [results.child(i).text(0) for i in range(results.childCount())] == page.keys()
    window.shell.show_area("attitude")
    workspace.tree.setCurrentItem(workspace.node_of(page, "Plots"))
    qtbot.waitUntil(lambda: page.plots_page.holds(window.results_widget))
    assert window.results_widget.catalog.groups() == ("Attitude", "Sensors")
    workspace.tree.setCurrentItem(workspace.node_of(page, "Events"))
    qtbot.waitUntil(lambda: page.events_page.timeline is not None)
    assert set(page.events_page.timeline.kinds) == {event_model.MODE, event_model.BLINDING}
    assert not workspace.sky_view_button.isEnabled()
