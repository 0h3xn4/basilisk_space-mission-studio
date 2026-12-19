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
"""The Comms area (workspaces review 2026-12, slice C-1, WK-04): on the
rail with Ctrl+Shift+5; its Overview (each spacecraft's radio, the
network); the Scenario tree's Ground stations and Links pages shown here
and given back; Edit radio and data; and Comms › Link budget, which Tools ›
Link budget at a geometry... and the Dashboard's What if... open."""

import copy
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
_T19 = _TEMPLATES / "19_sun_pointing_comms_link.json"
_T26 = _TEMPLATES / "26_earth_observation_data_downlink.json"
_T49 = _TEMPLATES / "49_relay_crosslinks_and_doppler.json"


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
    w.resize(1440, 900)  # [px]
    w.show()
    qtbot.waitExposed(w)
    return w


def _go_comms(window, qtbot):
    window.commands.action("go.comms").trigger()
    qtbot.waitUntil(lambda: window.shell.current_area() == "comms", timeout=2000)


def _cells(table) -> list[list[str]]:
    return [[table.cell(row, column) for column in range(table.column_count())] for row in range(table.row_count())]


# -- the rows, without a window ----------------------------------------------------------------------------------

def test_the_radio_column_says_what_each_spacecraft_can_send():
    """Downlink and data, Downlink, Data with no downlink (marked caution:
    the memory only fills), Links only, No radio; the figures in the
    headers' units; the network sheet counts the links by kind."""
    from spacemissionstudio.gui import comms_workspace as cw
    from spacemissionstudio.schema.scenario import load_scenario

    eo = load_scenario(_T26)
    rows = cw.radio_rows(eo)
    assert rows[0].cells == ["eo-sat", cw.DOWNLINK_AND_DATA, "2.200", "5.000", "2.0", "84.0", "3.00", "0"]
    assert cw.HEADERS[2:7] == ("Downlink [GHz]", "Downlink rate [Mbit/s]", "Transmit power [W]",
                               "Data made [kbit/s]", "Storage [Gbit]")

    data_only = copy.deepcopy(eo)
    data_only.spacecraft[0].rf_link = None
    row = cw.radio_rows(data_only)[0]
    assert row.cells[1] == cw.DATA_ONLY and row.cells[2:5] == ["", "", ""]
    assert row.marks[1][1] == "status.caution" and "only fills" in row.tooltips[1]

    downlink = copy.deepcopy(eo)
    downlink.spacecraft[0].data_handling = None
    assert cw.radio_rows(downlink)[0].cells[1:3] == [cw.DOWNLINK, "2.200"]

    relay = load_scenario(_T49)
    assert [(r.cells[0], r.cells[1], r.cells[7]) for r in cw.radio_rows(relay)] == [
        ("eo-sat", cw.LINKS_ONLY, "3"), ("eo-sat-b", cw.LINKS_ONLY, "1"), ("relay-geo", cw.LINKS_ONLY, "2")]
    assert cw.network_rows(relay) == [("Ground stations", "1", ""), ("Links", "4", ""), ("Crosslinks", "2", ""),
                                      ("Downlinks", "1", ""), ("Uplinks", "1", "")]
    relay.links = []
    rows = cw.radio_rows(relay)
    assert {r.cells[1] for r in rows} == {cw.NO_RADIO} and all(1 in r.muted for r in rows)
    assert cw.radio_rows(None) == [] and cw.network_rows(None) == []


# -- the area ------------------------------------------------------------------------------------------------------

def test_the_comms_area_is_on_the_rail_with_its_four_pages(window, qtbot):
    """Comms sits between Budgets and Thermal (the five workspaces' place),
    with its Go command (Ctrl+Shift+5) in the Go menu and the palette, the
    header "Communications", the list in the order of the work, and the
    empty state while no scenario is open."""
    from spacemissionstudio.gui.comms_workspace import PAGES

    order = [area.id for area in window.shell.page_areas()]
    assert order.index("comms") == order.index("thermal") - 1 and order.index("comms") > order.index("budgets")
    action = window.commands.action("go.comms")
    assert action.text() == "Go to Communications" and action.shortcut().toString() == "Ctrl+Shift+5"
    assert action in window.menus["Go"].actions()
    assert window.shell.rail.buttons["comms"].text() == "Comms"
    assert "Go to > Communications" in {entry.label for entry in window.palette_entries()}
    page = window.shell.page("comms")
    assert page.content is window.comms_workspace and page.title_label.text() == "Communications"
    workspace = window.comms_workspace
    tree = workspace.tree
    assert [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())] == list(PAGES)
    _go_comms(window, qtbot)
    assert page.showing_empty  # nothing open
    assert not workspace.stations_page.holds() or not page.content.isVisible()

    assert window.open_path(_T49)
    assert not page.showing_empty
    _go_comms(window, qtbot)  # opening a file shows the Scenario area
    assert window.top_bar.breadcrumb_label.text().startswith("Communications")
    tree.setCurrentItem(workspace.links_item)
    assert "Links" in window.top_bar.breadcrumb_label.text()


def test_the_overview_lists_each_spacecrafts_radio_and_follows_edits(window, qtbot):
    """Template 49: three spacecraft with links only, the network of one
    station and four links. Removing a link on Comms › Links updates the
    Overview (250 ms after the edit)."""
    assert window.open_path(_T49)
    _go_comms(window, qtbot)
    workspace = window.comms_workspace
    overview = workspace.overview_page
    assert [row[:2] + row[7:] for row in _cells(overview.table)] == [
        ["eo-sat", "Links only", "3"], ["eo-sat-b", "Links only", "1"], ["relay-geo", "Links only", "2"]]
    assert overview.network.rows[1] == ("Links", "4", "")

    workspace.tree.setCurrentItem(workspace.links_item)
    links = window.scenario_editor.link_list
    assert workspace.links_page.isAncestorOf(links) and links.isVisible()
    links.list_widget.setCurrentRow(2)  # formation: eo-sat to eo-sat-b
    links.remove_button.click()
    qtbot.waitUntil(lambda: overview.network.rows[1] == ("Links", "3", ""), timeout=3000)
    assert [row[1] + row[7] for row in _cells(overview.table)] == ["Links only2", "No radio", "Links only2"]
    assert len(window.scenario_editor.to_scenario().links) == 3  # one editor: the scenario's own list
    assert window._dirty


def test_the_scenario_pages_move_in_while_comms_shows_and_go_back(window, qtbot):
    """Ground stations and Links are the Scenario tree's own pages: here
    while Comms shows, back in the Scenario area when it shows (one
    editor). A field shown from elsewhere (the Problems panel's Go to) opens
    in the area that holds it."""
    assert window.open_path(_T49)
    editor = window.scenario_editor
    workspace = window.comms_workspace
    stations, links = workspace.stations_page, workspace.links_page
    assert not stations.holds() and not links.holds()
    assert editor.ground_station_page.widget().isAncestorOf(editor.ground_station_list)
    _go_comms(window, qtbot)
    assert stations.holds() and links.holds()
    assert editor.ground_station_page.widget() is None and stations.isAncestorOf(editor.ground_station_list)
    assert links.isAncestorOf(editor.link_list)

    window.show_view(editor.link_list)  # in Comms: Comms › Links
    assert window.shell.current_area() == "comms" and workspace.current_page() is links

    window.commands.action("go.scenario").trigger()
    assert not stations.holds() and not links.holds()
    assert editor.links_page.widget().isAncestorOf(editor.link_list)
    window.show_view(editor.link_list)  # in the Scenario area: Scenario › Links
    assert window.shell.current_area() == "scenario"
    assert editor.page_tree.current_page() is editor.links_page and editor.link_list.isVisible()


def test_a_stations_edit_opens_its_form_in_the_scenario_area(window, qtbot):
    """The station's form is a node of the Scenario tree: Edit on Comms ›
    Ground stations shows the Scenario area at it."""
    assert window.open_path(_T49)
    _go_comms(window, qtbot)
    workspace = window.comms_workspace
    workspace.tree.setCurrentItem(workspace.stations_item)
    stations = window.scenario_editor.ground_station_list
    stations.list_widget.setCurrentRow(0)
    stations.edit_button.click()
    assert window.shell.current_area() == "scenario"
    assert not workspace.stations_page.holds()
    item = window.scenario_editor.page_tree.tree.currentItem()
    assert item.text(0).startswith("berlin-gs")


def test_edit_radio_and_data_opens_the_rf_link_of_the_spacecraft(window, qtbot):
    """Template 26: Edit radio and data shows Scenario › Spacecraft ›
    eo-sat at its RF link's frequency field."""
    from spacemissionstudio.gui.main_window_comms import RADIO_FIELD

    assert window.open_path(_T26)
    _go_comms(window, qtbot)
    overview = window.comms_workspace.overview_page
    assert overview.picked() == "eo-sat" and overview.edit_button.isEnabled()
    assert "eo-sat" in overview.edit_button.toolTip()
    overview.edit_button.click()
    assert window.shell.current_area() == "scenario"
    node = window.scenario_editor._spacecraft_nodes[0]
    field = node.form.field_widget(RADIO_FIELD)
    assert field is not None
    qtbot.waitUntil(field.isVisible, timeout=2000)
    assert window.scenario_editor.page_tree.current_page() is node.holder


def test_the_link_budget_is_a_page_of_comms_that_the_tools_command_opens(window, qtbot):
    """Tools › Link budget at a geometry... shows Comms › Link budget with
    the open scenario's budget; What if... fills it at the cursor's
    geometry there. A scenario that does not validate empties the
    Overview with the reason."""
    from spacemissionstudio.gui import comms_workspace as cw

    assert window.open_path(_T19)
    window.commands.action("tools.link_budget").trigger()
    workspace = window.comms_workspace
    page = workspace.link_budget_page
    assert window.shell.current_area() == "comms" and workspace.current_page() is page and page.isVisible()
    assert page is window._link_budget_window and page.budget is not None
    assert page.inputs()["spacecraft"] == "leo-comms-1" and page.inputs()["station"] == "berlin-gs"
    assert "Results › Plots" in page.intro_label.text()  # not the Dashboard, empty without Comms pointing (WK-05)
    window.commands.action("go.results").trigger()
    window.on_link_budget_what_if({"spacecraft": "leo-comms-1", "station": "berlin-gs", "range_km": 1500.04,
                                   "elevation_deg": 20.0, "pointing_deg": 1.0})
    assert window.shell.current_area() == "comms" and workspace.current_page() is page
    assert page.inputs()["range_km"] == 1500.0

    workspace.set_scenario(None, problems=True)
    assert workspace.overview_page.table.empty_label.text() == cw._NOT_VALID
    assert workspace.overview_page.network.rows == []
