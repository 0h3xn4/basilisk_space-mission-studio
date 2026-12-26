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
"""The Orbit area (workspaces review 2026-12, slice O-1, WK-07): its place
on the rail and Ctrl+Shift+2, the Overview's row per spacecraft (orbit,
a, e, i, period, the current lifetime and delta-V estimates) and its links,
and the Constellations and formations page, whose buttons open the
scenario's generators."""

import math
import warnings
from pathlib import Path
from types import SimpleNamespace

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


def _scenario(name):
    from spacemissionstudio.schema.scenario import load_scenario

    return load_scenario(_TEMPLATES / name)


def _cells(table):
    return [[table.cell(row, column) for column in range(8)] for row in range(table.row_count())]


# -- the rows -------------------------------------------------------------------------------------------------------

def test_the_rows_give_each_orbit_form_its_elements_and_period():
    """Classical elements as given; a Cartesian state and a TLE as their
    osculating elements at the epoch; the period from the central body's
    GM. No estimate yet: the two estimate columns say so, muted."""
    from spacemissionstudio.gui.orbit_workspace import HEADERS, NOT_COMPUTED, NOT_ESTIMATED, overview_rows

    rows = overview_rows(_scenario("39_orbit_inputs_tle_and_state_vector.json"))
    assert [row.cells[:2] for row in rows] == [["tle-sat", "Two-Line Element (TLE)"],
                                               ["state-sat", "Cartesian state"],
                                               ["elements-sat", "Classical elements"]]
    elements = rows[2].cells
    assert elements[2:6] == ["6,928.0", "0.0000", "97.59", "95.6 min"]
    period_s = 2 * math.pi * math.sqrt((6928.0e3) ** 3 / 398600.4418e9)  # [s]
    assert elements[5] == f"{period_s / 60:.1f} min"
    assert rows[1].cells[2:6] == ["7,378.1", "0.0678", "63.40", "105.1 min"]
    assert rows[0].cells[2:6] == ["6,801.4", "0.0015", "51.81", "93.0 min"]
    assert rows[0].tooltips[2] == "Osculating, at the scenario epoch."
    for row in rows:
        assert len(row.cells) == len(HEADERS)
        assert row.cells[6:] == [NOT_ESTIMATED, NOT_COMPUTED]
        assert {6, 7} <= row.muted and {6, 7} <= row.plain


def test_a_libration_orbit_and_a_small_body_orbit_have_their_own_cells():
    """A halo orbit names itself, has no elements and its three-body
    period; an orbit about Eros takes Eros's GM (not one of Basilisk's
    planets)."""
    from spacemissionstudio.gui.orbit_workspace import overview_rows

    halo = overview_rows(_scenario("50_sun_earth_l2_halo_orbit.json"))[0]
    assert halo.cells[1] == "Sun-Earth L2 northern halo orbit"
    assert halo.cells[2:5] == ["", "", ""] and halo.cells[5].endswith(" days")
    assert 170.0 < float(halo.cells[5].split()[0]) < 190.0  # [day] a Sun-Earth L2 halo's period is about half a year
    eros = overview_rows(_scenario("31_eros_landmark_navigation.json"))[0]
    period_s = 2 * math.pi * math.sqrt((35.0e3) ** 3 / (4.463e-4 * 1e9))  # [s] Eros GM 4.463e-4 km^3/s^2
    assert eros.cells[5] == f"{period_s / 3600:.2f} h"


def test_the_estimates_show_while_they_are_current():
    """A lifetime and a delta-V given for a spacecraft fill its row; the
    others keep "Not estimated" and "Not computed"."""
    from spacemissionstudio.gui.orbit_workspace import NOT_COMPUTED, overview_rows

    rows = overview_rows(_scenario("39_orbit_inputs_tle_and_state_vector.json"),
                         lifetime=lambda name: "4.2 years" if name == "state-sat" else None,
                         delta_v=lambda name: 1234.56 if name == "state-sat" else None)
    assert rows[1].cells[6:] == ["4.2 years", "1,234.6"] and not rows[1].muted
    assert rows[0].cells[7] == NOT_COMPUTED


def test_a_state_gives_its_osculating_elements_and_periods_read_in_their_unit():
    """The state of a circular orbit at 7000 km and 45 degrees gives back
    a, e and i; periods read in minutes, hours or days."""
    from spacemissionstudio.gui.orbit_workspace import elements_from_state, period_text

    mu = 398600.4418e9  # [m^3/s^2]
    speed = math.sqrt(mu / 7000.0e3) / 1e3  # [km/s]
    a_km, e, i_deg = elements_from_state([7000.0, 0.0, 0.0], [0.0, speed * math.cos(math.radians(45.0)),
                                                              speed * math.sin(math.radians(45.0))], mu)
    assert a_km == pytest.approx(7000.0) and e == pytest.approx(0.0, abs=1e-12) and i_deg == pytest.approx(45.0)
    assert [period_text(s) for s in (5800.0, 86164.0, 1.5e7)] == ["96.7 min", "23.93 h", "173.6 days"]


# -- the area -------------------------------------------------------------------------------------------------------

def test_the_orbit_area_sits_after_budgets_with_ctrl_shift_2_and_its_pages(window, qtbot):
    """Orbit is on the rail after Spacecraft model and before Thermal, reached with Ctrl+Shift+2 and
    Go › Go to Orbit and lifetime; empty while no scenario is open; its
    list is Overview, Orbit, Constellations and formations, Orbit control
    and propulsion, Lifetime and disposal, Delta-V and propellant and
    Results (with its Plots and Events), named in the breadcrumbs."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.orbit_workspace import PAGES

    areas = [area.id for area in window.shell.page_areas()]
    assert areas.index("orbit") == areas.index("model") + 1 and areas.index("orbit") < areas.index("thermal")
    assert window.shell.page("orbit").content is window.orbit_workspace
    assert window.shell.page("orbit").showing_empty
    action = window.commands.action("go.orbit")
    assert action.text() == "Go to Orbit and lifetime" and action.shortcut().toString() == "Ctrl+Shift+2"
    assert window.shell.rail.buttons["orbit"].text() == "Orbit"
    tree = window.orbit_workspace.tree
    assert [tree.topLevelItem(i).text(0) for i in range(tree.topLevelItemCount())] == list(PAGES)

    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    # Its shortcuts take key presses. Qt's own active window is what the shortcut map checks:
    # activateWindow is only a request to the window system, which other test workers' windows can
    # refuse on Windows (as in test_keyboard_cursor.py and test_power_workspace.py).
    from PySide6.QtWidgets import QApplication

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        QApplication.setActiveWindow(window)
    assert QApplication.activeWindow() is window
    assert window.open_path(_TEMPLATES / "04_walker_constellation.json")
    qtbot.keyClick(window, Qt.Key.Key_2, Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
    assert window.shell.current_area() == "orbit" and not window.shell.page("orbit").showing_empty
    assert window.top_bar.breadcrumb_label.text() == "Orbit and lifetime › Overview"
    table = window.orbit_workspace.overview_page.table
    qtbot.waitUntil(lambda: table.row_count() == 6)
    assert _cells(table)[0][:6] == ["leo-01-01", "Classical elements", "7,078.1", "0.0000", "53.00", "98.8 min"]
    tree.setCurrentItem(window.orbit_workspace.generators_item)
    assert window.top_bar.breadcrumb_label.text() == "Orbit and lifetime › Constellations and formations"
    results = window.orbit_workspace.results_item
    assert [results.child(i).text(0) for i in range(results.childCount())] == ["Plots", "Events"]


def test_the_overview_fills_when_shown_and_follows_the_scenario(window, qtbot):
    """While another area shows, an edit does not fill the table; showing
    Orbit does. A renamed spacecraft shows under its new name."""
    window.resize(1280, 720)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "39_orbit_inputs_tle_and_state_vector.json")
    page = window.orbit_workspace.overview_page
    assert page.table.row_count() == 0  # not shown yet: nothing computed
    assert page.names() == ["tle-sat", "state-sat", "elements-sat"]
    window.shell.show_area("orbit")
    qtbot.waitUntil(lambda: page.table.row_count() == 3)
    window.shell.show_area("scenario")
    configs = window.scenario_editor.spacecraft_list.to_list()
    configs[2].name = "renamed-sat"
    window.scenario_editor.spacecraft_list.from_list(configs)
    window.scenario_editor.changed.emit()
    window.shell.show_area("orbit")
    qtbot.waitUntil(lambda: page.table.cell(2, 0) == "renamed-sat")


def test_the_overview_buttons_open_the_orbit_the_estimates_and_monte_carlo(window, qtbot):
    """Edit orbit shows the spacecraft's orbit section under Orbit › Orbit
    (O-3); Open lifetime and Open propellant budget show those pages, here
    since O-2, for the spacecraft picked; Open Monte Carlo the scenario's
    Monte Carlo page. Without a spacecraft the per-spacecraft buttons are
    off and say why."""
    from spacemissionstudio.gui.orbit_workspace import OrbitOverviewPage

    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "39_orbit_inputs_tle_and_state_vector.json")
    window.shell.show_area("orbit")
    page = window.orbit_workspace.overview_page
    qtbot.waitUntil(lambda: page.table.row_count() == 3)
    page.pick("state-sat")
    assert page.lifetime_button.isEnabled() and "state-sat" in page.lifetime_button.toolTip()

    page.open_button.click()
    workspace = window.orbit_workspace
    assert window.shell.current_area() == "orbit" and workspace.current_page() is workspace.orbit_page
    qtbot.waitUntil(lambda: workspace.orbit_page.form() is not None)
    assert workspace.orbit_page.picked() == "state-sat"
    assert workspace.orbit_page.form() is window.scenario_editor.section_form("state-sat", "Orbit")

    window.orbit_workspace.tree.setCurrentItem(window.orbit_workspace.overview_item)
    page.lifetime_button.click()
    assert window.shell.current_area() == "orbit" and window.current_view() is window.lifetime_widget
    assert window.lifetime_widget.spacecraft_combo.currentText() == "state-sat"

    window.orbit_workspace.tree.setCurrentItem(window.orbit_workspace.overview_item)
    page.pick("elements-sat")
    page.delta_v_button.click()
    assert window.shell.current_area() == "orbit" and window.current_view() is window.budget_widget
    assert window.budget_widget.spacecraft_combo.currentText() == "elements-sat"

    window.shell.show_area("orbit")
    page.monte_carlo_button.click()
    assert window.shell.current_area() == "scenario"
    assert window.scenario_editor.page_tree.tree.currentItem() is window.scenario_editor.monte_carlo_item

    alone = OrbitOverviewPage()  # no spacecraft: nothing to open
    qtbot.addWidget(alone)
    assert not alone.lifetime_button.isEnabled() and not alone.delta_v_button.isEnabled()
    assert alone.lifetime_button.toolTip().startswith("Off: the scenario has no spacecraft.")


def test_the_pages_estimates_reach_the_overview_while_current(window, qtbot):
    """The End of Life page's estimate and the propellant budget's total
    show in their spacecraft's row while the scenario is as they were
    computed for; an edit makes them "Not estimated" and "Not computed"
    again."""
    from spacemissionstudio.gui.analysis_staleness import scenario_key
    from spacemissionstudio.gui.orbit_workspace import NOT_COMPUTED, NOT_ESTIMATED

    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "39_orbit_inputs_tle_and_state_vector.json")
    life, budget = window.lifetime_widget, window.budget_widget
    # As a finished estimate and a finished Compute budget leave the two pages.
    life._end_of_life = SimpleNamespace(lifetime=SimpleNamespace(reentered=True, lifetime_years=4.25,
                                                                 horizon_years=None), options={}, traces={})
    life._computed_name, life._computed_key, life._computed_run = "state-sat", scenario_key(life._scenario), None
    budget._started_for, budget._pending_stamp = "elements-sat", ("budget", scenario_key(budget._scenario),
                                                                  budget._scenario)
    budget._stamp(SimpleNamespace(total_delta_v_m_s=87.65))
    assert life.current_lifetime("state-sat") == "4.2 years" and life.current_lifetime("tle-sat") is None
    assert budget.current_delta_v("elements-sat") == pytest.approx(87.65)

    window.shell.show_area("orbit")
    table = window.orbit_workspace.overview_page.table
    qtbot.waitUntil(lambda: table.row_count() == 3)
    assert table.cell(1, 6) == "4.2 years" and table.cell(2, 7) == "87.7"
    assert table.cell(0, 6) == NOT_ESTIMATED and table.cell(0, 7) == NOT_COMPUTED

    window.shell.show_area("scenario")
    configs = window.scenario_editor.spacecraft_list.to_list()
    configs[2].orbit.inclination_deg = 98.0  # [deg]
    window.scenario_editor.spacecraft_list.from_list(configs)
    window.scenario_editor.changed.emit()
    qtbot.waitUntil(lambda: life.is_stale())
    window.shell.show_area("orbit")
    qtbot.waitUntil(lambda: table.cell(1, 6) == NOT_ESTIMATED)
    assert table.cell(2, 7) == NOT_COMPUTED and table.cell(2, 4) == "98.00"


def test_the_generator_buttons_open_the_scenarios_generators_and_stay_in_the_area(window, qtbot, monkeypatch):
    """Generate Walker constellation... opens the scenario's own dialog over
    the Orbit area; the spacecraft it makes join the scenario and the
    Overview. The formations are off while the scenario has no spacecraft."""
    from PySide6.QtWidgets import QDialog

    from spacemissionstudio.gui import constellation_dialog
    from spacemissionstudio.gui.orbit_workspace import GENERATORS, GeneratorsPage

    monkeypatch.setattr(constellation_dialog.WalkerConstellationDialog, "exec",
                        lambda self: QDialog.DialogCode.Accepted)  # its defaults, as if OK were pressed
    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "39_orbit_inputs_tle_and_state_vector.json")
    window.shell.show_area("orbit")
    workspace = window.orbit_workspace
    workspace.tree.setCurrentItem(workspace.generators_item)
    page = workspace.generators_page
    assert [page.buttons[key].text() for key, _text, _needs in GENERATORS] == [
        "Generate Walker constellation...", "Generate phasing formation...", "Generate ROE formation..."]
    assert all(page.descriptions[key].text() == text for key, text, _needs in GENERATORS)
    assert all(button.isEnabled() for button in page.buttons.values())
    before = len(window.scenario_editor.spacecraft_list.to_list())
    page.buttons["generate_constellation_button"].click()
    after = len(window.scenario_editor.spacecraft_list.to_list())
    assert after > before and window.shell.current_area() == "orbit"
    workspace.tree.setCurrentItem(workspace.overview_item)
    qtbot.waitUntil(lambda: workspace.overview_page.table.row_count() == after)
    window.on_undo()  # as the page says: Undo takes them out again
    assert len(window.scenario_editor.spacecraft_list.to_list()) == before

    alone = GeneratorsPage()
    qtbot.addWidget(alone)
    alone.set_spacecraft_count(0)
    assert alone.buttons["generate_constellation_button"].isEnabled()
    for key in ("generate_phasing_formation_button", "generate_roe_formation_button"):
        assert not alone.buttons[key].isEnabled()
        assert alone.buttons[key].toolTip().startswith("Off: a formation follows a spacecraft.")


def test_the_orbit_list_has_the_scenario_trees_rows_and_edge(app_look, window, qtbot):
    """As every workspace list (WK-14): the Scenario tree's row height,
    flush with the area's edge. Measured from the area's edge, in the
    app's own look: for about 100 ms after a scenario opens the rail
    shows a scroll bar and is 39 px wider, which moved the whole area
    (85 px against 46 px from the window's edge, Windows CI, PR #568)."""
    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "04_walker_constellation.json")
    window.shell.show_area("scenario")
    tree = window.scenario_editor.page_tree.tree
    qtbot.waitUntil(lambda: tree.visualItemRect(tree.topLevelItem(0)).height() > 0)
    height = tree.visualItemRect(tree.topLevelItem(0)).height()
    left = tree.mapTo(window.shell.stack, tree.rect().topLeft())
    window.shell.show_area("orbit")
    listed = window.orbit_workspace.tree
    qtbot.waitUntil(lambda: listed.visualItemRect(listed.topLevelItem(0)).height() == height)
    assert listed.mapTo(window.shell.stack, listed.rect().topLeft()) == left


# -- the moved pages (O-2) ------------------------------------------------------------------------------------------

def test_lifetime_and_propellant_moved_here_from_run_and_budgets(window, qtbot):
    """Run › End of Life and Budgets › Propellant are Orbit › Lifetime and
    disposal and Orbit › Delta-V and propellant now: the same pages, gone
    from Run and Budgets; Analyses › End of Life and Analyses › Budget and
    the palette go there."""
    workspace = window.orbit_workspace
    assert window.open_path(_TEMPLATES / "01_two_body_circular_orbit.json")
    assert workspace.page_of(workspace.lifetime_item) is window.lifetime_scroll
    assert workspace.page_of(workspace.propellant_item) is window.budget_scroll
    run_tabs = [window.run_views.tabText(i) for i in range(window.run_views.count())]
    assert "End of Life" not in run_tabs
    assert "budgets" not in window.shell.areas  # the Budgets area went (X-1)
    for command_id, page, crumb in (("analyses.end_of_life", window.lifetime_widget, "Lifetime and disposal"),
                                    ("analyses.budget", window.budget_widget, "Delta-V and propellant")):
        assert window.commands[command_id].area == "orbit"
        window.shell.show_area("home")
        window.commands.action(command_id).trigger()
        assert window.shell.current_area() == "orbit" and window.current_view() is page
        assert window.top_bar.breadcrumb_label.text() == f"Orbit and lifetime › {crumb}"
    labels = {entry.label for entry in window.palette_entries()}
    assert {"Go to > Orbit > Lifetime and disposal", "Go to > Orbit > Delta-V and propellant"} <= labels
    assert not any(label.startswith("Go to > Run > End of Life") for label in labels)


# -- the borrowed sections (O-3) ------------------------------------------------------------------------------------

def test_the_orbit_sections_are_the_scenario_forms_own_and_go_back(window, qtbot):
    """Orbit › Orbit and Orbit control and propulsion show the picked
    spacecraft's form sections of those titles, borrowed: an edit here is
    an edit of the scenario (Undo takes it back), picking another
    spacecraft on one page picks it on the other, and the sections go back
    to their form when another area shows."""
    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "04_walker_constellation.json")
    workspace = window.orbit_workspace
    window.shell.show_area("orbit")
    workspace.tree.setCurrentItem(workspace.orbit_item)
    orbit_page, control_page = workspace.orbit_page, workspace.control_page
    qtbot.waitUntil(lambda: orbit_page.form() is not None)
    form = orbit_page.form()
    assert orbit_page.picked() == "leo-01-01"
    assert form is window.scenario_editor.section_form("leo-01-01", "Orbit")
    section = orbit_page.share().widget
    assert orbit_page.holder.indexOf(section) >= 0 and form.tabs.indexOf(section) < 0

    control_page.pick("leo-01-02")
    assert orbit_page.picked() == "leo-01-02"
    workspace.tree.setCurrentItem(workspace.control_item)
    qtbot.waitUntil(lambda: control_page.form() is not None)
    assert control_page.form() is window.scenario_editor.section_form("leo-01-02", "Orbit control and propulsion")
    assert orbit_page.form() is None  # the other spacecraft's section went back to its own form

    workspace.tree.setCurrentItem(workspace.orbit_item)
    qtbot.waitUntil(lambda: orbit_page.form() is not None)
    form = orbit_page.form()
    window.shell.show_area("scenario")
    assert form.tabs.indexOf(orbit_page.share().widget) >= 0  # back in its form for the Scenario Editor


def test_an_edit_in_a_borrowed_section_is_a_scenario_edit(window, qtbot):
    """The section is the scenario form's own: a value typed here reaches
    the scenario, and Undo brings the old value back (into a new form, which
    the page shows again)."""
    from spacemissionstudio.gui.orbit_workspace import ORBIT_PAGE

    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "01_two_body_circular_orbit.json")
    workspace = window.orbit_workspace
    window.shell.show_area("orbit")
    workspace.show_orbit()
    qtbot.waitUntil(lambda: workspace.orbit_page.form() is not None)
    form = workspace.orbit_page.form()
    widget = form.field_widget("orbit.semi_major_axis_km")
    assert widget is not None and workspace.orbit_page.isAncestorOf(widget)
    before = window.scenario_editor.to_scenario().spacecraft[0].orbit.semi_major_axis_km
    widget.setValue(before + 100.0)
    widget.editingFinished.emit()
    qtbot.waitUntil(lambda: window.scenario_editor.to_scenario().spacecraft[0].orbit.semi_major_axis_km
                    == pytest.approx(before + 100.0))
    undo = window.commands["edit.undo"].action
    qtbot.waitUntil(undo.isEnabled, timeout=5000)
    qtbot.wait(800)  # [ms] the edit settled into one undo step
    undo.trigger()
    qtbot.waitUntil(lambda: window.scenario_editor.to_scenario().spacecraft[0].orbit.semi_major_axis_km
                    == pytest.approx(before))
    qtbot.waitUntil(lambda: workspace.orbit_page.form() is not None)
    assert workspace.orbit_page.section == ORBIT_PAGE
    assert workspace.orbit_page.isAncestorOf(workspace.orbit_page.form().field_widget("orbit.semi_major_axis_km"))


# -- the Results page (O-4) -----------------------------------------------------------------------------------------

def test_the_results_page_shows_the_plots_view_with_the_orbit_groups_and_the_events(window, qtbot):
    """Orbit › Results › Plots is the Results Plots view, moved in, with
    its catalog on the Orbit and Propellant groups; back in Results it has
    every group again. Events is a Timeline of the eclipses, burns and
    thruster firings of the run shown. Open 3D View goes to Results."""
    from spacemissionstudio.engine import events as event_model

    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    assert window.open_path(_TEMPLATES / "01_two_body_circular_orbit.json")
    workspace = window.orbit_workspace
    page = workspace.results_page
    view = window.results_widget
    window.shell.show_area("orbit")
    workspace.tree.setCurrentItem(workspace.node_of(page, "Plots"))
    qtbot.waitUntil(lambda: page.plots_page.holds(view))
    assert view.catalog.groups() == ("Orbit", "Propellant")
    window.shell.show_area("results")
    window.show_view(view)
    assert view.catalog.groups() is None
    assert window.shell.current_area() == "results" and window.results_views.currentWidget() is view

    window.shell.show_area("orbit")
    workspace.tree.setCurrentItem(workspace.node_of(page, "Events"))
    events = page.events_page
    qtbot.waitUntil(lambda: events.timeline is not None)
    assert set(events.timeline.kinds) == {event_model.ECLIPSE, event_model.BURN, event_model.THRUSTER}
    assert not workspace.relative_motion_button.isEnabled()  # one spacecraft, no run: no Relative Motion
    page.links.itemAt(page.links.count() - 1).widget().click()  # Open 3D View
    assert window.shell.current_area() == "results" and window.current_view() is window.mission_view_widget
