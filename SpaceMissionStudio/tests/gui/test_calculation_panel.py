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
"""The Calculation panel (transparency plan, Phase 4b): Show calculation on
the Budget, End of Life and the mission dashboard's link, and the panel that
shows a number's trace."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATE_18 = (Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
                / "18_leo_station_keeping.json")


def _two_traces():
    from spacemissionstudio.engine.trace import Quantity, Trace

    speed = Trace("Exhaust speed", "Ve", 2940.0, "[m/s]", "Ve = eta * Isp * g0", "ESA AD10 Sec. 6.2.1",
                  inputs=(Quantity("specific impulse", "Isp", 300.0, "[s]", "scenario: propellant_budget.isp_s"),))
    propellant = Trace("Propellant", "m_p", 3.5, "[kg]", "m_p = m * (1 - exp(-dV / Ve))", "ESA AD10 Sec. 6.2.1",
                       inputs=(Quantity("delta-V", "dV", 100.0, "[m/s]", "scenario: x"),
                               Quantity("exhaust speed", "Ve", 2940.0, "[m/s]", "trace: Exhaust speed")),
                       intermediates=(Quantity("mass before the burn", "m", 105.0, "[kg]", "computed: m_dry"),),
                       notes=("one burn",))
    return propellant, speed


@pytest.fixture
def panel(qtbot):
    from spacemissionstudio.gui.calculation_panel import CalculationPanel

    widget = CalculationPanel()
    qtbot.addWidget(widget)
    return widget


def test_the_panel_shows_a_trace_and_opens_the_numbers_it_is_built_from(panel):
    """The result, the equation, the reference, each input with its unit and
    source, and the notes; an input that is another number of the
    explanation has an Open button to that number's trace, and Back
    returns."""
    from spacemissionstudio.gui.calculation_panel import Explanation

    assert not panel.empty_label.isHidden() and panel.body.isHidden()
    propellant, speed = _two_traces()
    panel.explain(Explanation("Budget: sat-1", [propellant, speed]))
    assert panel.empty_label.isHidden() and not panel.body.isHidden()
    assert panel.context_label.text() == "Budget: sat-1"
    assert panel.result_label.text() == "Propellant: m_p = 3.5 [kg]"
    assert panel.equation_label.text() == "m_p = m * (1 - exp(-dV / Ve))"
    assert panel.reference_label.text() == "From: ESA AD10 Sec. 6.2.1"
    assert panel.inputs_sheet.rows + panel.intermediates_sheet.rows == [
        ("delta-V (dV)", "100", "m/s"), ("exhaust speed (Ve)", "2940", "m/s"), ("mass before the burn (m)", "105", "kg")]
    assert [label.text() for label in panel.source_labels] == ["scenario: x", "trace: Exhaust speed", "computed: m_dry"]
    assert list(panel.open_buttons) == ["Exhaust speed"]
    assert panel.notes_list.text() == "- one burn"
    assert not panel.back_button.isEnabled()

    panel.open_buttons["Exhaust speed"].click()
    assert panel.trace is speed and panel.result_label.text() == "Exhaust speed: Ve = 2940 [m/s]"
    assert [label.text() for label in panel.source_labels] == ["scenario: propellant_budget.isp_s"]
    assert panel.notes_list.isHidden()
    assert panel.back_button.isEnabled()
    panel.back()
    assert panel.trace is propellant and not panel.back_button.isEnabled()


def test_an_input_from_a_trace_the_explanation_lacks_is_not_a_link(panel):
    from spacemissionstudio.gui.calculation_panel import Explanation

    propellant, _speed = _two_traces()
    panel.explain(Explanation("Budget: sat-1", [propellant]))
    assert panel.source_labels[1].text() == "trace: Exhaust speed"
    assert panel.open_buttons == {}
    assert not panel.open("Exhaust speed")
    assert panel.trace is propellant


def test_copy_puts_the_trace_on_the_clipboard_as_the_command_line_prints_it(panel):
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.calculation_panel import Explanation

    propellant, speed = _two_traces()
    panel.explain(Explanation("Budget: sat-1", [propellant, speed]))
    panel.copy_button.click()
    assert QApplication.clipboard().text() == "\n".join(propellant.text())


def test_an_explanation_without_traces_shows_the_empty_panel(panel):
    from spacemissionstudio.gui.calculation_panel import Explanation

    panel.explain(Explanation("Budget: sat-1", list(_two_traces())))
    panel.explain(Explanation("Budget: sat-1", []))
    assert panel.trace is None and not panel.empty_label.isHidden() and panel.body.isHidden()


def _v2_trace():
    from spacemissionstudio.engine.trace import ModelChoice, Quantity, Trace

    return Trace("Solar panel efficiency", "eta", 0.27, "[-]", "eta = 0.3 * 0.9", "NASA",
                 inputs=(Quantity("yearly loss", "D", 0.0275, "[-]", "parameter: power.degradation_per_year"),
                         Quantity("dry mass", "m", 10.0, "[kg]", "scenario: dry_mass_kg"),
                         Quantity("found", "x", 1.0, "[-]", "")),
                 equation_id="power.degradation_yearly_rate", model=ModelChoice("power.degradation", "yearly_rate"),
                 data_files=("space_weather", "spice:de430.bsp"))


def test_the_header_names_the_value_its_kind_the_model_and_the_code(panel):
    """TR-R1a-11: the header gives the quantity, its value and unit, and a
    value sheet with the kind, the model and its choice, and the code."""
    from spacemissionstudio.gui.calculation_panel import Explanation

    panel.explain(Explanation("Power: sat-1", [_v2_trace()]))
    assert panel.result_label.text() == "Solar panel efficiency: eta = 0.27 [-]"
    assert panel.header_sheet.value("Kind") == "analysis figure"
    assert panel.header_sheet.value("Model") == "power.degradation = yearly_rate"
    assert panel.header_sheet.value("Computed by").startswith("test_calculation_panel._v2_trace (version ")


def test_the_equation_shows_the_catalogue_entry_and_opens_its_model_page(panel, qtbot):
    """TR-R1a-11: the catalogue's title and id over the equation, the
    general form when it differs, the reference, and Open model page,
    which sends the entry's page and anchor."""
    from spacemissionstudio.engine import equations
    from spacemissionstudio.gui.calculation_panel import Explanation

    panel.explain(Explanation("Power: sat-1", [_v2_trace()]))
    entry = equations.equation("power.degradation_yearly_rate")
    assert panel.equation_title_label.text() == f"Equation: {entry.title} ({entry.id})"
    assert panel.equation_label.text() == "eta = 0.3 * 0.9"
    assert panel.general_label.text() == f"General form: {entry.text}"
    assert panel.reference_label.text() == "From: NASA"
    assert not panel.model_page_button.isHidden()
    assert panel.model_page_button.toolTip() == ("Open the model page link-data-and-power in Help, at its section "
                                                 "solar-array-degradation-degradation")
    with qtbot.waitSignal(panel.model_page_requested) as sent:
        panel.model_page_button.click()
    assert sent.args == [entry.docs]
    propellant, _speed = _two_traces()  # no catalogue entry: no model page to open
    panel.explain(Explanation("Budget: sat-1", [propellant]))
    assert panel.model_page_button.isHidden() and panel.equation_title_label.text() == "Equation"


def test_the_inputs_are_a_value_sheet_with_a_source_column(panel):
    """TR-R1a-11: each input is a row (name and symbol, value, unit) with
    its source under it; a source that the window can open has Go to at
    the end of its row; the data files are a sheet of their own."""
    from spacemissionstudio.gui.calculation_panel import Explanation

    panel.explain(Explanation("Power: sat-1", [_v2_trace()]))
    sheet = panel.inputs_sheet
    assert sheet.rows == [("yearly loss (D)", "0.0275", ""), ("dry mass (m)", "10", "kg"), ("found (x)", "1", "")]
    assert sheet.sources == ["parameter: power.degradation_per_year", "scenario: dry_mass_kg",
                             "(source not recorded)"]
    assert sheet.source("dry mass (m)") == "scenario: dry_mass_kg"
    assert "dry mass (m): 10 kg (scenario: dry_mass_kg)" in sheet.text()
    assert [b.accessibleName() for b in panel.go_buttons] == ["Go to power.degradation_per_year", "Go to dry_mass_kg",
                                                              "Go to space_weather", "Go to spice:de430.bsp"]
    assert all(sheet.grid.indexOf(button) >= 0 for button in panel.go_buttons[:2])  # in the sheet, at the row's end
    assert panel.intermediates_sheet.isHidden()
    assert panel.data_files_sheet.rows == [("space_weather", "space weather", ""),
                                           ("spice:de430.bsp", "SPICE kernel", "")]


def test_the_panel_fits_the_inspectors_width(app_look, panel, qtbot):
    """The panel at the dock's 320 px needs no sideways scroll: each
    source wraps on its own line under its row, and the header and the
    lineage wrap their text values. Measured in the app's own look
    (``app_look``), not in whatever look earlier tests in the worker left."""
    from spacemissionstudio.engine import lineage
    from spacemissionstudio.gui.calculation_panel import Explanation
    from spacemissionstudio.gui.theme import INSPECTOR_WIDTH

    made = lineage.lineage_of("sat.battery_charge", units="W*hr")
    panel.explain(Explanation("Power: sat-1", [_v2_trace()], made))
    panel.resize(INSPECTOR_WIDTH, 700)
    panel.show()
    qtbot.waitExposed(panel)
    qtbot.waitUntil(lambda: panel.scroll.widget().width() > 0)
    assert panel.scroll.widget().width() <= panel.scroll.viewport().width()
    assert not panel.scroll.horizontalScrollBar().isVisible()


def test_a_series_value_shows_the_lineage_rows(panel):
    """TR-R1a-13: for a value of a series, the lineage section: how it was
    made, the module class and tag, the message and field, the task, the
    recording interval, what configures it and its model page."""
    from spacemissionstudio.engine import lineage
    from spacemissionstudio.gui.calculation_panel import Explanation

    made = lineage.lineage_of("sat.battery_charge", units="W*hr")
    panel.explain(Explanation("Readout", [_v2_trace()], made))
    sheet = panel.lineage_sheet
    assert not sheet.isHidden()
    assert sheet.value("Made by") == "a Basilisk message, recorded"
    assert sheet.value("Module") == made.module_class and sheet.value("Tag") == made.model_tag
    assert sheet.value("Message") == f"{made.message}.{made.field}"
    assert sheet.value("Configured by") == ", ".join(ref.name for ref in made.configured_by)
    assert sheet.value("Model page") == made.docs
    panel.explain(Explanation("Budget: sat-1", [_v2_trace()]))
    assert sheet.isHidden()


def test_copy_json_gives_the_record_and_export_writes_it(panel, qtbot, tmp_path, monkeypatch):
    """TR-R1a-13: Copy JSON puts ``to_dict`` on the clipboard, with the
    series' lineage; Export... writes the same record to a .json file in a
    worker, and a toast says so."""
    import json

    from PySide6.QtWidgets import QApplication, QFileDialog

    from spacemissionstudio.engine import lineage
    from spacemissionstudio.gui.calculation_panel import Explanation

    trace = _v2_trace()
    panel.explain(Explanation("Budget: sat-1", [trace]))
    panel.copy_json_button.click()
    assert json.loads(QApplication.clipboard().text()) == json.loads(json.dumps(trace.to_dict(), default=str))
    made = lineage.lineage_of("sat.battery_charge", units="W*hr")
    panel.explain(Explanation("Readout", [trace], made))
    panel.copy_json_button.click()
    copied = json.loads(QApplication.clipboard().text())
    assert copied["lineage"] == json.loads(json.dumps(made.to_dict(), default=str))

    target = tmp_path / "trace.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *args, **kwargs: (str(target), "")))
    panel.export_button.click()
    assert not panel.export_button.isEnabled()  # while the worker writes
    panel.wait_for_export()
    qtbot.waitUntil(panel.export_button.isEnabled)
    assert json.loads(target.read_text(encoding="utf-8")) == copied
    panel.clear()
    assert not panel.export_json(tmp_path / "none.json")


# -- the pages' Show calculation ----------------------------------------------------------------

def _budget_scenario():
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.schema.scenario import PropellantBudgetConfig

    scenario = load_scenario(_TEMPLATE_18)
    scenario.spacecraft[0].propellant_budget = PropellantBudgetConfig(
        in_plane_control_delta_v_m_s=100.0, collision_avoidance_count=3.0)  # [m/s], [-]
    return scenario


def _no_reentry(*_args):
    return 0.0, 400.0, 0.5, []


def test_the_budget_shows_the_picked_rows_calculation_or_the_total(qtbot):
    """With a row picked, Show calculation sends that row's delta-V trace
    first; with none, the propellant total's. Every trace of the budget is
    in the explanation."""
    from spacemissionstudio.engine import propellant_budget as pb
    from spacemissionstudio.gui.budget_widget import BudgetWidget

    scenario = _budget_scenario()
    name = scenario.spacecraft[0].name
    budget = pb.compute_budget(scenario, name, reentry_solver=_no_reentry)
    widget = BudgetWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    assert not widget.calculation_button.isEnabled()
    widget._show(budget)
    assert widget.calculation_button.isEnabled()

    with qtbot.waitSignal(widget.calculation_requested) as sent:
        widget.calculation_button.click()
    explanation = sent.args[0]
    assert explanation.title == f"Budget: {name}"
    assert explanation.traces[0] is budget.traces["total_propellant"]
    expected = [t for row in budget.rows for t in (row.delta_v_trace, row.propellant_trace) if t is not None]
    expected += list(budget.traces.values())
    assert sorted(map(id, explanation.traces)) == sorted(map(id, expected))

    at = next(i for i, row in enumerate(budget.rows) if row.contributor.startswith("Collision avoidance"))
    widget.table.view.selectRow(widget.table.proxy.mapFromSource(widget.table.model.index(at, 0)).row())
    with qtbot.waitSignal(widget.calculation_requested) as sent:
        widget.calculation_button.click()
    assert sent.args[0].traces[0] is budget.rows[at].delta_v_trace


@pytest.mark.requires_basilisk
def test_end_of_life_shows_the_lifetimes_calculation(qtbot):
    """After an estimate, Show calculation sends the lifetime's trace first,
    then the orbit, mass, ballistic coefficient and rule traces."""
    from spacemissionstudio.engine import lifetime
    from spacemissionstudio.gui.lifetime_widget import LifetimeWidget
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_TEMPLATE_18)
    scenario.space_weather.atmosphere_model = "exponential"
    name = scenario.spacecraft[0].name
    end = lifetime.end_of_life(scenario, name, max_years=5.0)
    widget = LifetimeWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    assert not widget.calculation_button.isEnabled()
    widget._computed_for = scenario
    widget._show(end)
    assert widget.calculation_button.isEnabled()
    with qtbot.waitSignal(widget.calculation_requested) as sent:
        widget.calculation_button.click()
    explanation = sent.args[0]
    assert explanation.title == f"End of Life: {name}"
    assert explanation.traces[0] is end.traces["lifetime"]
    assert sorted(map(id, explanation.traces)) == sorted(map(id, end.traces.values()))
    widget._show_error("no")
    assert not widget.calculation_button.isEnabled()


def test_the_dashboard_shows_the_link_margins_calculation_from_the_run(qtbot):
    """At a time with a link, Show calculation sends the margin's trace,
    its range and pointing error taken from the run's series; without a
    link the button is off."""
    from test_mission_dashboard_widget import _result_set, _scenario

    from spacemissionstudio.engine import link_budget
    from spacemissionstudio.gui.mission_dashboard_widget import MissionDashboardWidget

    widget = MissionDashboardWidget()
    qtbot.addWidget(widget)
    scenario = _scenario()
    widget.set_result(_result_set(active_mode=[1], pointing_error_deg=[5.0], has_access=[1], slant_range_m=[1.5e6],
                                  battery_charge_wh=[33.0], net_power_w=[-10.0]), scenario)
    assert widget.calculation_button.isEnabled()
    with qtbot.waitSignal(widget.calculation_requested) as sent:
        widget.calculation_button.click()
    explanation = sent.args[0]
    margin = explanation.traces[0]
    assert explanation.title == "Link: sat-1 to gs-1"
    assert margin.quantity == "Link margin"
    expected = link_budget.link_budget_breakdown(1.5e6, scenario.spacecraft[0].rf_link, scenario.ground_stations[0],
                                                 5.0, scenario)
    assert margin.value == pytest.approx(expected.margin_db, abs=1e-12)
    sources = {q.source for t in explanation.traces for q in t.inputs}
    assert "last run: gs-1.access_to_sat-1.slant_range, at the end of the run" in sources
    assert "last run: sat-1.comms_pointing.pointing_error_deg, at the end of the run" in sources

    widget.set_result(_result_set(active_mode=[1], pointing_error_deg=[5.0], has_access=[0], slant_range_m=[1.5e6],
                                  battery_charge_wh=[33.0], net_power_w=[-10.0]), scenario)
    assert not widget.calculation_button.isEnabled()


def test_a_results_overview_card_shows_how_its_figure_was_computed(qtbot):
    """A card of Results > Overview, clicked or given Enter, sends its
    figure's trace; the main window shows it in the Calculation panel."""
    from PySide6.QtCore import Qt
    from test_results_overview import _result

    from spacemissionstudio.gui.results_overview import ResultsOverview

    overview = ResultsOverview()
    qtbot.addWidget(overview)
    with qtbot.waitSignal(overview.summarized, timeout=10000):
        overview.set_run(_result(), "Run 1")
    cards = {card.figure.key: card for card in overview.cards}
    card = cards["sat-1.lowest_link_margin"]
    assert card.focusPolicy() == Qt.FocusPolicy.StrongFocus and card.toolTip() == "Click: how this was computed"
    with qtbot.waitSignal(overview.calculation_requested) as sent:
        qtbot.mouseClick(card, Qt.MouseButton.LeftButton)
    assert sent.args[0].title == "Run 1: Lowest link margin"
    assert sent.args[0].traces == [card.figure.trace]
    battery = cards["sat-1.lowest_battery_charge"]
    with qtbot.waitSignal(overview.calculation_requested) as sent:
        qtbot.keyClick(battery, Qt.Key.Key_Return)
    assert sent.args[0].traces[0].quantity == "Lowest battery charge"
    overview.wait_for_worker()


def test_the_timeline_shows_how_the_selected_event_was_found(qtbot):
    """With an event selected in the Timeline's table, Show calculation
    sends its trace (its span first, then its delta-V); with none selected,
    or without a run, the button is off."""
    import numpy as np
    from PySide6.QtCore import Qt

    from spacemissionstudio.engine import events
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.gui.event_timeline_widget import EventTimelineWidget

    t = np.arange(8, dtype=float) * 60.0  # [s]
    result = ResultSet("burn")
    result.add(TimeSeries("sat.station_keeping.burn_on", t, ("burn_on",),
                          np.array([0, 0, 1, 1, 0, 0, 0, 0], dtype=float)[:, None]))
    result.add(TimeSeries("sat.station_keeping.delta_v", t, ("cumulative_delta_v",),
                          np.array([0, 0, 0, 0.3, 0.7, 0.7, 0.7, 0.7])[:, None], "m/s"))
    widget = EventTimelineWidget()
    qtbot.addWidget(widget)
    widget.set_result(result)
    assert not widget.calculation_button.isEnabled()
    widget.table.view.setCurrentIndex(widget.table.view.model().index(0, 0))
    assert widget.calculation_button.isEnabled()
    with qtbot.waitSignal(widget.calculation_requested) as sent:
        qtbot.mouseClick(widget.calculation_button, Qt.MouseButton.LeftButton)
    explanation = sent.args[0]
    (burn,) = events.extract_events(result)
    assert explanation.title == "Event: station-keeping burn (sat)"
    assert explanation.traces == events.trace_of(result, burn)
    assert [trace.quantity for trace in explanation.traces] == ["station-keeping burn (sat)", "Delta-V"]
    from spacemissionstudio.gui.calculation_panel import CalculationPanel

    panel = CalculationPanel()
    qtbot.addWidget(panel)
    panel.explain(explanation)
    panel.open_buttons["Delta-V"].click()  # the delta-V is opened from the burn
    assert panel.trace is explanation.traces[1]
    widget.set_result(None)
    assert not widget.calculation_button.isEnabled() and widget.explanation() is None


def test_the_dashboards_power_card_shows_how_its_figures_were_read(qtbot):
    """The Power card's Show calculation sends the state of charge first
    (the figure shown), then the net power and the charge, read at the
    run's end; without a run the button is off."""
    from test_mission_dashboard_widget import _result_set, _scenario

    from spacemissionstudio.gui.mission_dashboard_widget import MissionDashboardWidget

    widget = MissionDashboardWidget()
    qtbot.addWidget(widget)
    scenario = _scenario()  # a 40 W*h battery
    widget.set_result(_result_set(active_mode=[1, 1], pointing_error_deg=[5.0, 5.0], has_access=[1, 1],
                                  slant_range_m=[1.5e6, 1.5e6], battery_charge_wh=[33.0, 30.0],
                                  net_power_w=[-10.0, -12.0]), scenario)
    assert widget.power_calculation_button.isEnabled()
    with qtbot.waitSignal(widget.calculation_requested) as sent:
        widget.power_calculation_button.click()
    explanation = sent.args[0]
    assert explanation.title == "Power: sat-1"
    assert [t.quantity for t in explanation.traces] == ["State of charge", "Net power", "Battery charge"]
    soc, net, charge = explanation.traces
    assert soc.value == 75.0 and widget.battery_soc_label.text() == "75%"  # [%] 30 of 40 W*h
    assert net.value == -12.0 and widget.net_power_label.text() == "-12.00 W"
    assert charge.inputs[0].source.startswith("last run: sat-1.battery_charge, sample 1 (t = 1 s)")
    widget.set_result(None, scenario)
    assert widget.power_explanation() is None


def test_the_semi_major_axis_card_opens_how_the_mean_elements_were_made(qtbot):
    """The Overview's semi-major axis change sends its trace and the mean
    elements' trace; the panel opens the second from the first."""
    import numpy as np

    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.gui.calculation_panel import CalculationPanel
    from spacemissionstudio.gui.results_overview import ResultsOverview

    t = np.arange(0.0, 3.0 * 5740.0, 60.0)  # [s] three orbits
    result = ResultSet("sma")
    result.add(TimeSeries("sat.position_N", t, ("x", "y", "z"), np.zeros((t.size, 3)), "m"))
    result.add(TimeSeries("sat.orbit_elements.inclination", t, ("i",), np.full((t.size, 1), np.radians(97.4)), "rad"))
    result.add(TimeSeries("sat.orbit_elements_mean.semi_major_axis", t, ("a",),
                          (6928e3 - 0.5e3 * t / t[-1])[:, None], "m"))
    overview = ResultsOverview()
    qtbot.addWidget(overview)
    with qtbot.waitSignal(overview.summarized, timeout=10000):
        overview.set_run(result, "Run 1")
    card = next(c for c in overview.cards if c.figure.key == "sat.mean_sma_change")
    with qtbot.waitSignal(overview.calculation_requested) as sent:
        overview.show_calculation(card.figure)
    explanation = sent.args[0]
    assert [t.quantity for t in explanation.traces] == ["Mean semi-major axis change", "Mean orbital elements (sat)"]
    panel = CalculationPanel()
    qtbot.addWidget(panel)
    panel.explain(explanation)
    panel.open_buttons["Mean orbital elements (sat)"].click()
    assert panel.trace is explanation.traces[1]
    overview.wait_for_worker()


# -- the main window ----------------------------------------------------------------------------

@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    return w


def test_the_calculation_panel_is_hidden_until_a_page_asks_for_it(window, qtbot):
    """A new window has no Calculation panel; a page's Show calculation
    opens it with that number's trace; View › Calculation toggles it, and
    Reset layout hides it again."""
    from spacemissionstudio.gui.calculation_panel import Explanation

    window.show()
    qtbot.waitExposed(window)
    assert window.calculation_dock.isHidden()
    propellant, speed = _two_traces()
    window.budget_widget.calculation_requested.emit(Explanation("Budget: sat-1", [propellant, speed]))
    assert window.calculation_dock.isVisible()
    assert window.calculation_panel.trace is propellant
    window.reset_layout()
    assert window.calculation_dock.isHidden()
    window.calculation_dock.toggleViewAction().trigger()
    assert window.calculation_dock.isVisible()
    window.calculation_dock.hide()
    window.results_overview.calculation_requested.emit(Explanation("Run 1: Delta-V", [speed]))
    assert window.calculation_dock.isVisible() and window.calculation_panel.trace is speed


def test_open_model_page_shows_the_page_in_help_at_its_anchor(window, qtbot):
    """TR-R1a-11: Open model page opens the bundled model page of the
    equation in a Help window, at the equation's heading."""
    from spacemissionstudio.engine import equations
    from spacemissionstudio.gui.calculation_panel import Explanation
    from spacemissionstudio.gui.help_dialog import heading_slug

    window.show_calculation(Explanation("Power: sat-1", [_v2_trace()]))
    window.calculation_panel.model_page_button.click()
    dialog = window._model_dialog
    assert dialog is not None and dialog.isVisible()
    assert dialog.windowTitle() == "Model page: link-data-and-power"
    anchor = equations.equation("power.degradation_yearly_rate").docs.partition("#")[2]
    assert heading_slug(dialog.browser.textCursor().block().text()) == anchor
    assert not window.open_model_page("docs/models/no-such-page.md#x")
    dialog.close()


def test_a_series_of_a_module_lists_its_defaults_with_override(panel, qtbot):
    """TR-R6-16 (decision OV-21): with the run shown, a series' trace lists
    the values of the module that made it that the scenario does not give
    (the journal's last engine default, Basilisk default or override of
    each attribute), each with where it came from; Override... is on the
    rows of numbers and asks for the override of that journal entry. A
    trace without that run shows none."""
    from types import SimpleNamespace

    from spacemissionstudio.engine import lineage
    from spacemissionstudio.gui.calculation_panel import Explanation, default_entries

    made = lineage.lineage_of("sat.battery_charge", units="W*hr")
    tag = made.model_tag
    journal = [
        {"module": tag, "attribute": "storageCapacity", "value": 3600.0, "source": "field", "detail": "x", "unit": "J"},
        {"module": tag, "attribute": "storedCharge_Init", "value": 0.0, "source": "engine_default",
         "detail": "engine: full at the start", "unit": "J"},
        {"module": tag, "attribute": "storedCharge_Init", "value": 100.0, "source": "engine_default",
         "detail": "engine: the scenario's charge", "unit": "J"},
        {"module": tag, "attribute": "nodePowerOutMsgs", "value": None, "source": "basilisk_default", "detail": "",
         "unit": ""},
        {"module": tag, "attribute": "faultCapacityRatio", "value": 0.5, "source": "override",
         "detail": "overrides[0]: aged cells", "unit": ""},
        {"module": "other", "attribute": "x", "value": 1.0, "source": "engine_default", "detail": "", "unit": ""}]
    assert [e["attribute"] for e in default_entries(made, {"journal": journal})] == [
        "storedCharge_Init", "nodePowerOutMsgs", "faultCapacityRatio"]
    assert default_entries(made, {"journal": None}) == [] and default_entries(None, {"journal": journal}) == []
    panel.explain(Explanation("Readout", [_v2_trace()], made))
    assert panel.defaults_sheet.isHidden()  # no run shown
    panel.set_run(SimpleNamespace(), SimpleNamespace(pipeline={"journal": journal}))
    sheet = panel.defaults_sheet
    assert not sheet.isHidden()
    assert sheet.rows == [("storedCharge_Init", "100", "J"), ("nodePowerOutMsgs", "-", ""),
                          ("faultCapacityRatio", "0.5", "")]
    assert sheet.sources == ["Engine default: engine: the scenario's charge", "Basilisk default",
                             "Override: overrides[0]: aged cells"]
    assert sorted(panel.override_buttons) == ["faultCapacityRatio", "storedCharge_Init"]
    with qtbot.waitSignal(panel.override_requested, timeout=1000) as asked:
        panel.override_buttons["storedCharge_Init"].click()
    assert asked.args[0]["value"] == 100.0 and asked.args[0]["module"] == tag
    panel.set_run(None, None)
    assert panel.defaults_sheet.isHidden()


def test_override_from_the_trace_panel_opens_the_pipelines_dialog(window, monkeypatch):
    """The panel's Override... (TR-R6-16) opens the same dialog as Run ›
    Pipeline's and Save puts the value override in the scenario."""
    from spacemissionstudio.gui.override_dialog import OverrideValueDialog

    assert window.open_path(_TEMPLATE_18)

    def answer(dialog):
        dialog.value_edit.setText("50")
        dialog.reason_edit.setText("half charged at the start")
        return 1

    monkeypatch.setattr(OverrideValueDialog, "exec", answer)
    window.calculation_panel.override_requested.emit(
        {"module": "sat_battery", "attribute": "storedCharge_Init", "value": 100.0, "source": "engine_default",
         "detail": "", "unit": "J"})
    assert [(o.target, o.value, o.reason) for o in window.scenario_editor.overrides()] == [
        ("sat_battery.storedCharge_Init", 50.0, "half charged at the start")]


def test_a_series_whose_module_is_overridden_says_by_what(panel):
    """TR-R6-18 (decision OV-26): the lineage of a series of the run shown
    has an "Overridden by" row for each override of its module, of the
    message it is recorded from and of the module's values; an override of
    another message of the module, or of another module, is left out."""
    from types import SimpleNamespace

    from spacemissionstudio.engine import lineage
    from spacemissionstudio.gui.calculation_panel import Explanation, overridden_rows

    made = lineage.lineage_of("sat.battery_charge", units="W*hr")
    tag = made.model_tag
    record = {"journal": [], "overrides": [
        {"kind": "value", "target": f"{tag}.storageCapacity", "by": "7200", "reason": "a bigger battery"},
        {"kind": "message", "target": f"{tag}.{made.message}", "by": "charge.csv", "reason": "measured charge"},
        {"kind": "message", "target": f"{tag}.otherOutMsg", "by": "x.csv", "reason": "not this series"},
        {"kind": "module", "target": "elsewhere", "by": "acme:x", "reason": "another module"}]}
    assert overridden_rows(made, record) == [
        ("Overridden by", f"{tag}.storageCapacity: value 7200 (a bigger battery)", ""),
        ("Overridden by", f"{tag}.{made.message}: file charge.csv (measured charge)", "")]
    assert overridden_rows(made, {"journal": []}) == [] and overridden_rows(None, record) == []
    panel.explain(Explanation("Readout", [_v2_trace()], made))
    assert ("Overridden by", f"{tag}.storageCapacity: value 7200 (a bigger battery)", "") not in \
        panel.lineage_sheet.rows  # no run shown
    panel.set_run(SimpleNamespace(), SimpleNamespace(pipeline=record))
    assert panel.lineage_sheet.rows[-2:] == overridden_rows(made, record)
