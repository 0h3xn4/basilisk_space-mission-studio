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
"""The Power area (workspaces review 2026-12, slice P-1): its place on the
rail and its key, the Overview across spacecraft with the last run's
figures, the Power modes page, and the Budgets area's Power page shown
here and back (decisions PWR-1 to PWR-4)."""

import copy
import warnings
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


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


def _scenario(number: str):
    from spacemissionstudio.schema import load_scenario

    return load_scenario(next(_TEMPLATES.glob(f"{number}_*.json")))


def _result(name: str, time_s, charge=None, sunlight=None):
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    result = ResultSet(scenario_name="test")
    time_s = np.asarray(time_s, dtype=float)  # [s]
    if charge is not None:
        result.series[f"{name}.battery_charge"] = TimeSeries(f"{name}.battery_charge", time_s, ("charge",),
                                                             np.asarray(charge, dtype=float)[:, None], "W*hr")
    if sunlight is not None:
        series = f"{name}.eclipse.illumination_factor"
        result.series[series] = TimeSeries(series, time_s, ("illumination_factor",),
                                           np.asarray(sunlight, dtype=float)[:, None], "-")
    return result


def _shown(window, qtbot):
    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)


def _activate(window) -> None:
    """Qt's own active window, which the shortcut map checks: activateWindow
    is only a request to the window system, which other test workers'
    windows can refuse on Windows (as in test_keyboard_cursor.py)."""
    from PySide6.QtWidgets import QApplication

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        QApplication.setActiveWindow(window)
    assert QApplication.activeWindow() is window


# -- the figures --------------------------------------------------------------------------------------------------

def test_the_last_run_gives_the_lowest_charge_and_the_time_in_eclipse():
    """The lowest charge is of the capacity of the spacecraft as run; each
    sample in shade counts from midway after the one before to midway
    before the next, as the eclipses do; nothing recorded gives nothing."""
    from spacemissionstudio.gui.power_workspace import eclipse_percent, lowest_charge_percent

    result = _result("sat", [0.0, 10.0, 20.0, 30.0, 40.0], charge=[80.0, 60.0, np.nan, 50.0, 70.0],
                     sunlight=[1.0, 1.0, 0.0, 0.0, 1.0])
    assert lowest_charge_percent(result, "sat", 100.0) == pytest.approx(50.0)  # [%]
    assert eclipse_percent(result, "sat") == pytest.approx(20.0 / 40.0 * 100.0)  # [%] 15 s to 35 s of 40 s
    assert lowest_charge_percent(result, "other", 100.0) is None
    assert lowest_charge_percent(result, "sat", None) is None  # the spacecraft as run had no battery
    assert eclipse_percent(result, "other") is None
    assert eclipse_percent(None, "sat") is None


def test_the_overview_says_what_describes_each_spacecrafts_power():
    """Simulated (its numbers), Budget only, No power model, and Needs Full
    attitude in Orbit only; the budget's duty-cycle average is Power
    budget's bold row; the flexible arrays name their drive."""
    from spacemissionstudio.gui.power_workspace import (BUDGET_ONLY, NEEDS_ATTITUDE, NO_POWER, OVERVIEW_HEADERS,
                                                        SIMULATED, overview_rows)

    eo = _scenario("26")
    row = overview_rows(eo)[0]
    assert len(row.cells) == len(OVERVIEW_HEADERS)
    assert row.cells[:3] == ["eo-sat", SIMULATED, "1.00"]
    assert row.cells[4:7] == ["300.0", "60.00", "67.82"]  # [W*h], [W], [W] (the review's 61.14 W was the load)
    assert row.cells[7:] == ["", ""]  # no run yet
    budget_only = copy.deepcopy(eo)
    budget_only.spacecraft[0].power = None
    assert overview_rows(budget_only)[0].cells[1] == BUDGET_ONLY
    bare = _scenario("01")  # orbit only
    assert overview_rows(bare)[0].cells[1] == NEEDS_ATTITUDE
    bare.simulation_mode = "full_attitude"
    assert overview_rows(bare)[0].cells[1] == NO_POWER
    flexible = _scenario("27")
    arrays = [array for array in flexible.spacecraft[0].solar_arrays if array.generates_power]
    if arrays:
        assert overview_rows(flexible)[0].cells[3].startswith(f"{len(arrays)}, ")


def test_the_overview_reads_the_last_run_of_each_spacecraft_as_run():
    """The last two columns come from the run, with its label in their
    tooltips; a spacecraft the run did not have shows none."""
    from spacemissionstudio.gui.power_workspace import overview_rows

    eo = _scenario("26")
    capacity = eo.spacecraft[0].power.battery_capacity_wh  # [W*h]
    result = _result("eo-sat", [0.0, 60.0, 120.0], charge=[capacity, capacity / 2, capacity * 0.75],
                     sunlight=[1.0, 0.0, 1.0])
    row = overview_rows(eo, (eo, result, "Run 4"))[0]
    assert row.cells[7:] == ["50.0", "50.0"]  # [%], [%]
    assert row.tooltips[7].startswith("Run 4:") and row.tooltips[8].startswith("Run 4:")
    renamed = copy.deepcopy(eo)
    renamed.spacecraft[0].name = "other"
    assert overview_rows(renamed, (eo, result, "Run 4"))[0].cells[7:] == ["", ""]


def test_the_power_modes_rows_list_each_powered_item_and_its_system_modes():
    """A row per power mode of each powered item, the system modes that put
    the item in it, the average as the peak when none is given."""
    from spacemissionstudio.gui.power_workspace import modes_rows

    eo = _scenario("26")
    rows = modes_rows(eo.spacecraft[0])
    wheels = [row.cells for row in rows if row.cells[0] == "reaction wheels (4)"]
    assert [cells[3] for cells in wheels] == ["idle", "slewing"]
    assert wheels[0][7] == "safe, imaging" and wheels[1][7] == "downlink"
    imu = next(row for row in rows if row.cells[0] == "IMU")
    assert imu.cells[4] == imu.cells[5] and 5 in imu.tooltips  # no peak given: the average
    assert modes_rows(_scenario("01").spacecraft[0]) == []


# -- the area -----------------------------------------------------------------------------------------------------

def test_the_power_area_is_on_the_rail_with_its_key_and_its_pages(window, qtbot):
    """Power sits after Attitude and before Comms (the review's rail order),
    Ctrl+Shift+4 shows it, its list is Overview,
    Power modes, Power budget, and the breadcrumbs name the page."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.power_workspace import PAGES

    from spacemissionstudio.gui.shell import RAIL_AREAS

    slots = [slot.id for slot in RAIL_AREAS]
    assert slots.index("attitude") < slots.index("power") < slots.index("comms")
    order = [area.id for area in window.shell.page_areas()]
    assert order.index("attitude") < order.index("power") < order.index("comms")
    assert window.shell.page("power").content is window.power_workspace
    assert window.shell.page("power").showing_empty  # nothing open: the work areas say so
    workspace = window.power_workspace
    assert [workspace.tree.topLevelItem(i).text(0) for i in range(workspace.tree.topLevelItemCount())] == list(PAGES)
    _shown(window, qtbot)
    _activate(window)  # its shortcuts take key presses
    assert window.open_path(_TEMPLATES / "26_earth_observation_data_downlink.json")
    qtbot.keyClick(window, Qt.Key.Key_4, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert window.shell.current_area() == "power"
    assert window.top_bar.breadcrumb_label.text() == "Power › Overview"
    qtbot.waitUntil(lambda: workspace.overview_page.table.row_count() == 1)
    assert workspace.overview_page.table.cell(0, 0) == "eo-sat"
    assert workspace.overview_page.table.cell(0, 1) == "Simulated"
    workspace.show_modes()
    assert window.top_bar.breadcrumb_label.text() == "Power › Power modes"
    assert workspace.modes_page.title_label.text() == "Power modes of eo-sat"
    assert workspace.modes_page.table.row_count() > 0


def test_the_overview_fills_only_while_the_area_shows_and_takes_the_run(window, qtbot):
    """An edit elsewhere costs the area nothing until it shows (B-23); the
    last run fills the last two columns, a cleared run empties them."""
    _shown(window, qtbot)
    assert window.open_path(_TEMPLATES / "26_earth_observation_data_downlink.json")
    workspace = window.power_workspace
    assert workspace._stale and workspace.overview_page.table.row_count() == 0
    window.shell.show_area("power")
    qtbot.waitUntil(lambda: workspace.overview_page.table.row_count() == 1)
    scenario = _scenario("26")
    capacity = scenario.spacecraft[0].power.battery_capacity_wh  # [W*h]
    workspace.set_run(scenario, _result("eo-sat", [0.0, 60.0], charge=[capacity, capacity * 0.4],
                                        sunlight=[1.0, 1.0]), "Run 1")
    assert workspace.overview_page.table.cell(0, 7) == "40.0"
    assert workspace.overview_page.table.cell(0, 8) == "0.0"
    window._clear_run_views()
    assert workspace.overview_page.table.cell(0, 7) == ""


def test_power_budget_shows_the_budgets_power_page_here_and_back(window, qtbot):
    """One page in two places (PWR-1): picked here it moves in and shows the
    spacecraft picked here, with this area's Copy as CSV; Go to > Budgets >
    Power takes it back, with the Budgets area's Copy."""
    from PySide6.QtGui import QGuiApplication

    _shown(window, qtbot)
    assert window.open_path(_TEMPLATES / "26_earth_observation_data_downlink.json")
    workspace, views = window.power_workspace, window.budgets_views
    page = views.power_page
    window.shell.show_area("power")
    qtbot.waitUntil(lambda: workspace.overview_page.open_button.isEnabled())  # filled once shown
    workspace.overview_page.open_button.click()  # Open power budget
    qtbot.waitUntil(workspace.holds_budget)
    assert window.top_bar.breadcrumb_label.text() == "Power › Power budget"
    assert page.title_label.text() == "Power budget of eo-sat"
    assert workspace._copy_button.isVisibleTo(page) and not page.copy_button.isVisibleTo(page)
    text = workspace.copy_csv()
    assert text.startswith("mode,duty_cycle,") and QGuiApplication.clipboard().text() == text
    labels = {entry.label: entry for entry in window.palette_entries()}
    labels["Go to > Budgets > Power"].run()
    qtbot.waitUntil(lambda: views.indexOf(page) >= 0)
    assert window.shell.current_area() == "budgets" and window.current_view() is page
    assert not workspace.holds_budget()
    assert page.copy_button.isVisibleTo(page) and not workspace._copy_button.isVisibleTo(page)
    assert page.title_label.text() == "Power budget of eo-sat"


def test_the_buttons_lead_to_the_power_system_and_the_equipment_list(window, qtbot):
    """Edit power system opens the spacecraft's Power system page in the
    area (it opened the Scenario area until slice P-2); Edit equipment list
    opens Spacecraft model › Equipment list of that spacecraft (it was
    Budgets › Equipment until slice M-1)."""
    _shown(window, qtbot)
    assert window.open_path(_TEMPLATES / "26_earth_observation_data_downlink.json")
    workspace = window.power_workspace
    window.shell.show_area("power")
    qtbot.waitUntil(lambda: workspace.overview_page.edit_button.isEnabled())
    workspace.overview_page.edit_button.click()
    assert window.shell.current_area() == "power"
    assert workspace.current_page() is workspace.system_page
    qtbot.waitUntil(lambda: workspace.system_page.form() is not None)
    assert window.top_bar.breadcrumb_label.text().endswith("Power › Power system")
    workspace.show_modes()
    workspace.modes_page.edit_button.click()
    assert window.shell.current_area() == "model"
    assert window.current_view() is window.model_workspace.equipment_list_page
    assert window.model_workspace.equipment_list_page.picker.picked() == "eo-sat"


def test_power_modes_says_when_there_is_no_equipment_list(window, qtbot):
    """A spacecraft without a budgets section: the page says so and its
    button leads to Spacecraft model › Equipment list, where one is added."""
    _shown(window, qtbot)
    assert window.open_path(_TEMPLATES / "01_two_body_circular_orbit.json")
    workspace = window.power_workspace
    window.shell.show_area("power")
    workspace.show_modes()
    qtbot.waitUntil(lambda: workspace.modes_page.empty_state.title_label.text() == "No equipment list")
    assert workspace.modes_page.stack.currentWidget() is workspace.modes_page.empty_state
    workspace.modes_page.empty_state.button.click()
    assert window.current_view() is window.model_workspace.equipment_list_page  # was Budgets › Equipment (M-1)


# -- wave 3: Power system, Energy balance, Results (P-2 to P-4) ---------------------------------------------------

def test_power_system_is_the_scenario_forms_own_power_section(window, qtbot):
    """Power system shows the spacecraft form's own Power section, for the
    header's spacecraft: an edit there is an edit of the scenario, and the
    section goes back to the form when another area shows."""
    _shown(window, qtbot)
    assert window.open_path(_TEMPLATES / "26_earth_observation_data_downlink.json")
    workspace = window.power_workspace
    window.shell.show_area("power")
    workspace.show_system("eo-sat")
    page = workspace.system_page
    qtbot.waitUntil(lambda: page.form() is not None)
    form = page.form()
    assert form is window.scenario_editor.section_form("eo-sat", "Power")
    assert page.holder.indexOf(page.share().widget) >= 0
    assert page.picker is workspace.picker  # the header's picker, not one of its own
    window.shell.show_area("scenario")
    assert form.tabs.indexOf(page.share().widget) >= 0


def test_power_system_without_a_spacecraft_offers_to_add_one(window, qtbot):
    """No spacecraft: Power system's empty state, whose button opens
    Scenario › Spacecraft."""
    _shown(window, qtbot)
    workspace = window.power_workspace
    workspace.set_scenario(None, None)
    window.shell.show_area("power")
    workspace.show_system()
    page = workspace.system_page
    qtbot.waitUntil(lambda: page.stack.currentWidget() is page.empty_state)
    page.empty_state.button.click()
    assert window.shell.current_area() == "scenario"
    assert window.scenario_editor.page_tree.current_page() is window.scenario_editor.spacecraft_page


def test_energy_balance_sets_the_run_against_the_budget(window, qtbot):
    """Energy balance, after a run of template 26: the orbits of the run,
    the budget's three system modes, and the finding that the simulated
    load (60 W) is not the budget's (50.70 W); before a run, the budget
    alone."""
    _shown(window, qtbot)
    assert window.open_path(_TEMPLATES / "26_earth_observation_data_downlink.json")
    workspace = window.power_workspace
    window.shell.show_area("power")
    workspace.show_page(workspace.balance_page)
    page = workspace.balance_page
    qtbot.waitUntil(lambda: page.balance is not None)
    assert page.orbit_table.row_count() == 0 and page.mode_table.row_count() == 3
    assert page.summary_label.text().startswith("No run yet")
    scenario = _scenario("26")
    time_s = np.linspace(0.0, 3 * 5740.0, 400)  # [s] three orbits of eo-sat (5738.8 s each) and a little
    result = _result("eo-sat", time_s, charge=np.linspace(280.0, 250.0, time_s.size))
    from spacemissionstudio.engine.results import TimeSeries

    result.add(TimeSeries("eo-sat.battery_net_power", time_s, ("net_power",), np.full((time_s.size, 1), 12.0), "W"))
    workspace.set_run(scenario, result, "Run 1")
    qtbot.waitUntil(lambda: page.orbit_table.row_count() == 4)  # three orbits and their mean
    assert page.orbit_table.cell(3, 0) == "Mean" and page.orbit_table.cell(0, 2) == "72.00"
    assert page.summary_label.text().startswith("Run 1: 72.00 W generated")
    assert any("by +18 %" in text for text in page.balance.findings)


def test_the_power_results_show_its_plots_eclipses_and_array_shading(window, qtbot):
    """Power › Results: the Plots view on the Power group, a Timeline of
    eclipses, and the model analyses' array shading table, fed with the run
    as Results › Model Analyses is."""
    from spacemissionstudio.engine import events as event_model

    _shown(window, qtbot)
    assert window.open_path(_TEMPLATES / "26_earth_observation_data_downlink.json")
    workspace = window.power_workspace
    page = workspace.results_page
    assert page.keys() == ["Plots", "Events", "Array shading"]
    results = workspace.results_item
    assert [results.child(i).text(0) for i in range(results.childCount())] == page.keys()
    assert set(workspace.shading_view.groups) == {"array_shading"}
    assert workspace.shading_view in window.model_analyses_views
    window.shell.show_area("power")
    workspace.tree.setCurrentItem(workspace.node_of(page, "Plots"))
    qtbot.waitUntil(lambda: page.plots_page.holds(window.results_widget))
    assert window.results_widget.catalog.groups() == ("Power",)
    workspace.tree.setCurrentItem(workspace.node_of(page, "Events"))
    qtbot.waitUntil(lambda: page.events_page.timeline is not None)
    assert set(page.events_page.timeline.kinds) == {event_model.ECLIPSE}


def test_the_palette_goes_to_each_page_of_the_power_area(window, qtbot):
    """Go to > Power > <page> for each page and Results tab of the area."""
    _shown(window, qtbot)
    assert window.open_path(_TEMPLATES / "26_earth_observation_data_downlink.json")
    workspace = window.power_workspace
    labels = {entry.label: entry for entry in window.palette_entries()}
    for title in ("Overview", "Power system", "Energy balance", "Results > Array shading"):
        assert f"Go to > Power > {title}" in labels
    labels["Go to > Power > Energy balance"].run()
    assert window.shell.current_area() == "power" and workspace.current_page() is workspace.balance_page
