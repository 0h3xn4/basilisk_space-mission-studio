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
"""How was this computed? (gui.trace_affordance; slices TR-R1a-11 to
TR-R1a-16, decisions TR-21 to TR-23): the Calculation panel shows a version
2 trace with its catalogue entry, model, code and the series' lineage; a
source opens what it names; Ctrl+Shift+I explains the focused number; the
readout's "Why this value?" gives the point's trace."""

import json

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui


def _v2_trace():
    from spacemissionstudio.engine.trace import ModelChoice, Quantity, Trace

    return Trace("Solar panel efficiency", "eta", 0.27, "[-]", "eta = eta_BOL F_UV F_thermal (1 - D)^t", "NASA",
                 inputs=(Quantity("yearly loss", "D", 0.0275, "[-]", "parameter: power.degradation_per_year"),
                         Quantity("battery", "E", 5.0, "[W*h]", "last run: sat.battery_charge, its last sample"),
                         Quantity("dry mass", "m", 10.0, "[kg]", "scenario: dry_mass_kg"),
                         Quantity("found", "x", 1.0, "[-]", "computed: x")),
                 equation_id="power.degradation_yearly_rate", model=ModelChoice("power.degradation", "yearly_rate"))


@pytest.fixture
def panel(qtbot):
    from spacemissionstudio.gui.calculation_panel import CalculationPanel

    widget = CalculationPanel()
    qtbot.addWidget(widget)
    return widget


def test_the_panel_shows_the_catalogue_entry_the_model_and_the_code(panel):
    """The equation's catalogue title and model page, the model in effect
    and the function that computed it are under the reference."""
    from spacemissionstudio.gui.calculation_panel import Explanation

    panel.explain(Explanation("Power", [_v2_trace()]))
    assert "Solar panel efficiency, yearly rate (power.degradation_yearly_rate)" in panel.equation_title_label.text()
    assert "link-data-and-power in Help, at its section solar-array-degradation-degradation" in \
        panel.model_page_button.toolTip()
    assert panel.header_sheet.value("Model") == "power.degradation = yearly_rate"
    assert panel.header_sheet.value("Computed by").startswith("test_trace_affordance._v2_trace")
    assert not panel.lineage_sheet.isVisibleTo(panel)


def test_a_source_that_names_a_parameter_a_series_or_a_field_has_go_to(panel, qtbot):
    """Each input whose source names something the window can open has Go
    to, which sends the ref; a computed input has none."""
    from spacemissionstudio.engine.trace import Ref
    from spacemissionstudio.gui.calculation_panel import Explanation

    panel.explain(Explanation("Power", [_v2_trace()]))
    assert [b.accessibleName() for b in panel.go_buttons] == [
        "Go to power.degradation_per_year", "Go to sat.battery_charge", "Go to dry_mass_kg"]
    with qtbot.waitSignal(panel.source_requested) as sent:
        panel.go_buttons[0].click()
    assert sent.args[0] == Ref("parameter", "power.degradation_per_year")


def test_a_series_point_shows_its_lineage_and_copies_as_json(panel):
    """With the series' lineage, the panel shows how the series was made,
    and Copy JSON gives the trace record with the lineage."""
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.engine import lineage
    from spacemissionstudio.gui.calculation_panel import Explanation

    made = lineage.lineage_of("sat.battery_charge", units="W*hr")
    panel.explain(Explanation("Readout", [_v2_trace()], made))
    assert panel.lineage_sheet.isVisibleTo(panel)
    assert panel.lineage_sheet.value("Module") == "simpleBattery.SimpleBattery"
    assert panel.lineage_sheet.value("Message") == "batPowerOutMsg.storageLevel"
    panel.copy_json_button.click()
    record = json.loads(QApplication.clipboard().text())
    assert record["trace_version"] == 2 and record["lineage"]["model_tag"] == "satBattery"


def test_install_gives_a_widget_the_action_and_finds_it_from_a_child(qtbot):
    """``install`` adds the context-menu action; a child of the widget
    finds its explanation; ``request`` shows it."""
    from PySide6.QtWidgets import QLabel, QWidget

    from spacemissionstudio.gui import trace_affordance

    parent, shown = QWidget(), []
    qtbot.addWidget(parent)
    child = QLabel("12.3", parent)
    action = trace_affordance.install(parent, lambda: "the explanation", shown.append)
    assert action.text() == "How was this computed?" and action in parent.actions()
    assert trace_affordance.has_action(parent) and not trace_affordance.has_action(child)
    assert "Ctrl+Shift+I" in parent.toolTip()
    assert trace_affordance.explanation_for(child) == "the explanation"
    assert trace_affordance.request(child) and shown == ["the explanation"]
    assert not trace_affordance.request(QLabel("no number"))


def test_a_card_has_the_menu_item_the_key_and_the_icon_on_hover_or_focus(app_look, qtbot):
    """TR-R1a-14: an Overview card has the context-menu item, the tooltip
    "Click: how this was computed", and a 16 px calculator icon that shows
    on hover or focus only; a click on the icon shows the card's trace."""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QEnterEvent
    from PySide6.QtWidgets import QApplication, QWidget
    from test_results_overview import _result

    from spacemissionstudio.gui import trace_affordance
    from spacemissionstudio.gui.results_overview import ResultsOverview

    overview = ResultsOverview()
    qtbot.addWidget(overview)
    with qtbot.waitSignal(overview.summarized, timeout=10000):
        overview.set_run(_result(), "Run 1")
    overview.resize(1000, 600)
    overview.show()
    qtbot.waitExposed(overview)
    card = next(c for c in overview.cards if c.figure.key == "sat-1.lowest_link_margin")
    assert card.toolTip() == "Click: how this was computed"
    assert card.contextMenuPolicy() == Qt.ContextMenuPolicy.ActionsContextMenu
    assert [a.text() for a in card.actions()] == ["How was this computed?"]
    icon = trace_affordance.icon_of(card)
    assert icon is not None and icon.iconSize().width() == 16 and icon.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert icon.isHidden()  # calm by default
    QApplication.sendEvent(card, QEnterEvent(QPointF(5, 5), QPointF(5, 5), QPointF(5, 5)))
    assert not icon.isHidden() and icon.geometry().right() < card.width()
    QApplication.sendEvent(card, QEvent(QEvent.Type.Leave))
    assert icon.isHidden()
    card.setFocus()
    qtbot.waitUntil(card.hasFocus)
    assert not icon.isHidden()
    with qtbot.waitSignal(overview.calculation_requested) as sent:
        icon.click()
    assert sent.args[0].traces == [card.figure.trace]
    QWidget(overview).setFocus()  # the focus leaves the card
    other = next(c for c in overview.cards if c is not card and c.figure.trace is not None)
    other.setFocus()
    qtbot.waitUntil(other.hasFocus)
    assert icon.isHidden() and not trace_affordance.icon_of(other).isHidden()
    assert trace_affordance.icon_of(overview) is None
    overview.wait_for_worker()


def _readout_result():
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    result = ResultSet("demo")
    t = np.linspace(0.0, 600.0, 11)  # [s]
    result.add(TimeSeries("sat.battery_charge", t, ("charge",), np.linspace(20.0, 10.0, 11), units="W*hr"))
    return result


def test_why_this_value_traces_the_readout_row_at_the_cursor(qtbot):
    """A readout row at a time between two samples gives the readout's
    interpolation with both samples' traces and the series' lineage; at a
    sample's time, the sample itself."""
    from spacemissionstudio.gui.results_widget import ResultsWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    widget = ResultsWidget()
    qtbot.addWidget(widget)
    cursor = TimeCursor(widget)
    widget.set_time_cursor(cursor)
    widget.set_result(_readout_result())
    widget.show_series("sat.battery_charge")
    cursor.set_time(90.0)
    rows = widget.readout.rows()
    row = next(i for i, cells in enumerate(rows) if cells[1] not in ("", "-") and i > 0)
    widget.readout.table.setCurrentCell(row, 1)
    explanation = widget.readout_explanation()
    trace = explanation.traces[0]
    assert trace.equation_id == "point.interpolated"
    assert trace.value == pytest.approx(np.interp(90.0, np.linspace(0.0, 600.0, 11), np.linspace(20.0, 10.0, 11)))
    assert [t.equation_id for t in explanation.traces[1:]] == ["point.recorded_sample"] * 2
    assert explanation.find(trace.inputs[2].link.name) is explanation.traces[1]
    assert explanation.lineage.model_tag == "satBattery"
    cursor.set_time(120.0)
    assert widget.readout_explanation().traces[0].equation_id == "point.recorded_sample"
    with qtbot.waitSignal(widget.calculation_requested):
        next(a for a in widget.readout.table.actions() if a.text() == "Why this value?").trigger()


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


def _give_focus(qtbot, window, widget) -> None:
    """Give ``widget`` the keyboard focus. Only a widget of the active
    window gets it, so the window is made active first, not taken to be
    active because it was shown (develop run 50335094449 found it not
    active once). A failure names the window and widget that were."""
    from PySide6.QtWidgets import QApplication

    with qtbot.waitActive(window):
        window.activateWindow()
    widget.setFocus()

    def focused() -> bool:
        assert widget.hasFocus(), (
            f"active window {QApplication.activeWindow()!r}, focus {QApplication.focusWidget()!r}, "
            f"popup {QApplication.activePopupWidget()!r}, modal {QApplication.activeModalWidget()!r}")
        return True

    qtbot.waitUntil(focused)


def test_ctrl_shift_i_explains_the_focused_card_and_go_to_opens_a_parameter(window, qtbot):
    """View › How was this computed? (Ctrl+Shift+I) on a focused Overview
    card shows its trace in the Calculation panel; without a focused number
    it shows the panel and says what to do. Go to on a parameter opens its
    row on Scenario › Assumptions."""
    from test_results_overview import _result

    from spacemissionstudio.engine.trace import Ref

    window.show()
    qtbot.waitExposed(window)
    action = window.commands.action("view.how_computed")
    assert action.shortcut().toString() == "Ctrl+Shift+I"
    overview = window.results_overview
    with qtbot.waitSignal(overview.summarized, timeout=10000):
        overview.set_run(_result(), "Run 1")
    card = next(c for c in overview.cards if c.figure.key == "sat-1.lowest_link_margin")
    window.show_view(overview)
    _give_focus(qtbot, window, card)
    action.trigger()
    assert window.calculation_dock.isVisible() and window.calculation_panel.trace is card.figure.trace
    window.calculation_dock.hide()
    window.scenario_explainer_widget.setFocus()
    action.trigger()
    assert window.calculation_dock.isVisible() and "Ctrl+Shift+I" in window.statusBar().currentMessage()
    window.open_source(Ref("parameter", "link.required_margin_db"))
    assert window.scenario_editor.assumptions_page._selected == "link.required_margin_db"
    overview.wait_for_worker()


def test_the_first_use_shows_the_inspector_on_a_narrow_window(window, qtbot):
    """TR-R1a-14: a window narrower than 1440 px starts without the
    Inspector (UI-06); the first "How was this computed?" shows it, with
    the Calculation panel raised beside it. Later uses leave the
    Inspector as the user set it."""
    from spacemissionstudio.engine.trace import Trace
    from spacemissionstudio.gui.calculation_panel import Explanation

    window.resize(1280, 720)  # [px]
    window.show()
    qtbot.waitExposed(window)
    window.reset_layout()
    assert window.side_dock.isHidden() and window.calculation_dock.isHidden()
    trace = Trace("Figure", "x", 1.0, "[-]", "x = 1", "SpaceMissionStudio's own")
    window.show_calculation(Explanation("Run 1: Figure", [trace]))
    assert window.side_dock.isVisible() and window.calculation_dock.isVisible()
    assert window.tabifiedDockWidgets(window.calculation_dock) == [window.side_dock]
    window.side_dock.hide()
    window.show_calculation(Explanation("Run 1: Figure", [trace]))
    assert window.side_dock.isHidden() and window.calculation_dock.isVisible()


# -- the action on the budget, End of Life, the Dashboard and the Timeline (TR-R1a-15) ----------

def _asks(qtbot, widget, signal_owner):
    """``widget``'s action: its explanation, sent by the page's signal."""
    from spacemissionstudio.gui import trace_affordance

    assert trace_affordance.has_action(widget)
    assert [a.text() for a in widget.actions()][-1] == "How was this computed?"
    with qtbot.waitSignal(signal_owner.calculation_requested) as sent:
        assert trace_affordance.request(widget)
    return sent.args[0]


def test_the_budgets_numbers_open_their_traces(qtbot):
    """A row of the propellant budget opens its delta-V's trace; the
    propellant total and the dry mass under the table open theirs."""
    from test_calculation_panel import _budget_scenario, _no_reentry

    from spacemissionstudio.engine import propellant_budget as pb
    from spacemissionstudio.gui.budget_widget import BudgetWidget

    scenario = _budget_scenario()
    budget = pb.compute_budget(scenario, scenario.spacecraft[0].name, reentry_solver=_no_reentry)
    widget = BudgetWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    widget._show(budget)
    at = next(i for i, row in enumerate(budget.rows) if row.delta_v_trace is not None)
    widget.table.view.selectRow(widget.table.proxy.mapFromSource(widget.table.model.index(at, 0)).row())
    assert _asks(qtbot, widget.table.view, widget).traces[0] is budget.rows[at].delta_v_trace
    total = _asks(qtbot, widget.totals_sheet.value_label("Propellant"), widget)
    assert total.traces[0] is budget.traces["total_propellant"] and total.title.startswith("Budget: ")
    assert _asks(qtbot, widget.inputs_sheet.value_label("Dry mass"), widget).traces[0] is budget.traces["dry_mass"]
    assert widget.calculation_button.isEnabled()  # Show calculation stays as a second way


@pytest.mark.requires_basilisk
def test_end_of_lifes_tiles_and_rules_open_their_traces(qtbot):
    """The Lifetime tile opens the lifetime's trace, the Mass tile the
    mass's, a rule's badge the rule's verdict; the tiles take the focus."""
    from PySide6.QtCore import Qt
    from test_calculation_panel import _TEMPLATE_18

    from spacemissionstudio.engine import lifetime
    from spacemissionstudio.gui.lifetime_widget import LifetimeWidget
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_TEMPLATE_18)
    scenario.space_weather.atmosphere_model = "exponential"
    end = lifetime.end_of_life(scenario, scenario.spacecraft[0].name, max_years=5.0)
    widget = LifetimeWidget()
    qtbot.addWidget(widget)
    widget.set_scenario(scenario)
    widget._computed_for = scenario
    widget._show(end)
    tiles = [widget.tiles_row.itemAt(i).widget() for i in range(widget.tiles_row.count())]
    tiles = [tile for tile in tiles if tile is not None]
    lifetime_tile = next(t for t in tiles if "Lifetime" in [c.text() for c in t.findChildren(type(widget.status_label))])
    assert lifetime_tile.focusPolicy() == Qt.FocusPolicy.StrongFocus
    assert _asks(qtbot, lifetime_tile, widget).traces[0] is end.traces["lifetime"]
    mass_tile = next(t for t in tiles if "Mass" in [c.text() for c in t.findChildren(type(widget.status_label))])
    assert _asks(qtbot, mass_tile, widget).traces[0] is end.traces["mass"]
    badge = widget.badges_row.itemAt(0).widget()
    rule = _asks(qtbot, badge, widget).traces[0]
    assert rule.equation_id == "lifetime.disposal_rule" and rule.value in badge.text()


def test_the_dashboards_numbers_open_their_traces(qtbot):
    """The link margin and the EIRP open their link-budget traces, the
    state of charge its power trace, and the pointing error the trace of
    its recorded sample, with the series' lineage."""
    from test_mission_dashboard_widget import _result_set, _scenario

    from spacemissionstudio.gui.mission_dashboard_widget import MissionDashboardWidget

    widget = MissionDashboardWidget()
    qtbot.addWidget(widget)
    widget.set_result(_result_set(active_mode=[1], pointing_error_deg=[5.0], has_access=[1], slant_range_m=[1.5e6],
                                  battery_charge_wh=[33.0], net_power_w=[-10.0]), _scenario())
    assert _asks(qtbot, widget.margin_label, widget).traces[0].quantity == "Link margin"
    assert _asks(qtbot, widget.eirp_label, widget).traces[0].quantity == "EIRP"
    assert _asks(qtbot, widget.battery_soc_label, widget).traces[0].quantity == "State of charge"
    pointing = _asks(qtbot, widget.pointing_error_label, widget)
    assert pointing.traces[0].value == 5.0 and pointing.lineage is not None
    assert _asks(qtbot, widget.slant_range_label, widget).traces[0].value == 1.5e6
    assert widget.calculation_button.isEnabled() and widget.power_calculation_button.isEnabled()


def test_a_timeline_row_opens_how_its_event_was_found(qtbot):
    """The Timeline's table: How was this computed? on the selected event
    gives how it was found."""
    import numpy as np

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
    widget.table.view.setCurrentIndex(widget.table.view.model().index(0, 0))
    (burn,) = events.extract_events(result)
    assert _asks(qtbot, widget.table.view, widget).traces == events.trace_of(result, burn)


# -- plots: "Why this value?" and the series' lineage (TR-R1a-16) -------------------------------

@pytest.mark.web_plots
def test_a_click_on_a_point_then_why_this_value_traces_that_sample(qtbot):
    """A click on a plot sets the time cursor; "Why this value?" in the
    plot's context menu then gives the trace of the selected plot's series
    at that time, with the series' lineage."""
    from spacemissionstudio.gui import plot_page
    from spacemissionstudio.gui.results_widget import ResultsWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    widget = ResultsWidget()
    qtbot.addWidget(widget)
    cursor = TimeCursor(widget)
    widget.set_time_cursor(cursor)
    result = _readout_result()
    widget.set_result(result)
    widget.show_series("sat.battery_charge")
    cursor.set_time(120.0)  # [s] a sample's time
    x = widget.cursor_x_literal(0).strip('"')  # the plot's x of that time, as a click reports it
    cursor.clear()
    widget.web_view.titleChanged.emit(f"{plot_page.CLICK_MESSAGE}0@{x}|1")
    assert cursor.time_s == pytest.approx(120.0)
    action = next(a for a in widget.web_view.actions() if a.text() == "Why this value?")
    with qtbot.waitSignal(widget.calculation_requested) as sent:
        action.trigger()
    explanation = sent.args[0]
    trace = explanation.traces[0]
    assert trace.equation_id == "point.recorded_sample"
    assert trace.value == pytest.approx(float(np.ravel(result.series["sat.battery_charge"].data)[2]))
    assert "t = 0.0333 h" in explanation.title and explanation.lineage.model_tag == "satBattery"
    cursor.clear()
    assert widget.plot_explanation() is None  # no cursor, no point


@pytest.mark.web_plots
def test_the_plots_mode_bar_icon_opens_the_series_lineage(qtbot):
    """Each plot's mode bar (shown on hover, at the title's right) has the
    calculator button "How was this series made?"; its message opens a
    trace of the whole series with its lineage."""
    from spacemissionstudio.gui import plot_page
    from spacemissionstudio.gui.results_widget import ResultsWidget

    page = plot_page.shell_page("plotly.js", "")
    assert plot_page.LINEAGE_TITLE in page and "modeBarButtonsToAdd" in page and "lucide-calculator" in page
    assert plot_page.parse_message(f"{plot_page.LINEAGE_MESSAGE}2|7") == ("lineage", 2, None)
    widget = ResultsWidget()
    qtbot.addWidget(widget)
    widget.set_result(_readout_result())
    widget.show_series("sat.battery_charge")
    with qtbot.waitSignal(widget.calculation_requested) as sent:
        widget.web_view.titleChanged.emit(f"{plot_page.LINEAGE_MESSAGE}0|3")
    explanation = sent.args[0]
    trace = explanation.traces[0]
    assert trace.kind == "series" and trace.value == "11 samples"
    assert [q.link.index for q in trace.inputs] == [0, 10]
    assert explanation.lineage.model_tag == "satBattery" and "batPowerOutMsg" in trace.equation


@pytest.mark.web_plots
def test_the_mode_bar_button_is_on_the_drawn_plot_and_sends_the_lineage(qtbot):
    """On the real page, the plot's mode bar holds the button, drawn as
    the calculator icon; a click on it opens the series' lineage."""
    from spacemissionstudio.gui import plot_page
    from spacemissionstudio.gui.results_widget import ResultsWidget

    widget = ResultsWidget()
    qtbot.addWidget(widget)
    with qtbot.waitExposed(widget):
        widget.show()
    widget.set_result(_readout_result())
    widget.show_series("sat.battery_charge")
    found = {}

    def drawn() -> bool:
        widget.web_view.page().runJavaScript(
            f"(function(){{var b=document.querySelector('.modebar-btn[data-title=\"{plot_page.LINEAGE_TITLE}\"]');"
            "return b ? b.innerHTML.indexOf('<svg') >= 0 : null;})()", 0, lambda value: found.update(button=value))
        return found.get("button") is True

    qtbot.waitUntil(drawn, timeout=60000)
    with qtbot.waitSignal(widget.calculation_requested, timeout=10000) as sent:
        widget.web_view.page().runJavaScript(
            f"document.querySelector('.modebar-btn[data-title=\"{plot_page.LINEAGE_TITLE}\"]').click();")
    assert sent.args[0].traces[0].kind == "series"


# -- coverage: every number of R1a's pages has the action, or a reason (TR-R1a-17) -------------

def _overview_page(qtbot):
    from test_results_overview import _result

    from spacemissionstudio.gui.results_overview import ResultsOverview

    page = ResultsOverview()
    qtbot.addWidget(page)
    with qtbot.waitSignal(page.summarized, timeout=10000):
        page.set_run(_result(), "Run 1")
    page.wait_for_worker()
    return page


def _budget_page(qtbot):
    from test_calculation_panel import _budget_scenario, _no_reentry

    from spacemissionstudio.engine import propellant_budget as pb
    from spacemissionstudio.gui.budget_widget import BudgetWidget

    scenario = _budget_scenario()
    page = BudgetWidget()
    qtbot.addWidget(page)
    page.set_scenario(scenario)
    page._show(pb.compute_budget(scenario, scenario.spacecraft[0].name, reentry_solver=_no_reentry))
    return page


def _end_of_life_page(qtbot):
    from test_calculation_panel import _TEMPLATE_18

    from spacemissionstudio.engine import lifetime
    from spacemissionstudio.gui.lifetime_widget import LifetimeWidget
    from spacemissionstudio.schema import load_scenario

    scenario = load_scenario(_TEMPLATE_18)
    scenario.space_weather.atmosphere_model = "exponential"
    page = LifetimeWidget()
    qtbot.addWidget(page)
    page.set_scenario(scenario)
    page._computed_for = scenario
    page._show(lifetime.end_of_life(scenario, scenario.spacecraft[0].name, max_years=5.0))
    return page


def _dashboard_page(qtbot):
    from test_mission_dashboard_widget import _result_set, _scenario

    from spacemissionstudio.gui.mission_dashboard_widget import MissionDashboardWidget

    page = MissionDashboardWidget()
    qtbot.addWidget(page)
    page.set_result(_result_set(active_mode=[1], pointing_error_deg=[5.0], has_access=[1], slant_range_m=[1.5e6],
                                battery_charge_wh=[33.0], net_power_w=[-10.0]), _scenario())
    return page


def _timeline_page(qtbot):
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.gui.event_timeline_widget import EventTimelineWidget

    t = np.arange(8, dtype=float) * 60.0  # [s]
    result = ResultSet("burn")
    result.add(TimeSeries("sat.station_keeping.burn_on", t, ("burn_on",),
                          np.array([0, 0, 1, 1, 0, 0, 0, 0], dtype=float)[:, None]))
    result.add(TimeSeries("sat.station_keeping.delta_v", t, ("cumulative_delta_v",),
                          np.array([0, 0, 0, 0.3, 0.7, 0.7, 0.7, 0.7])[:, None], "m/s"))
    page = EventTimelineWidget()
    qtbot.addWidget(page)
    page.set_result(result)
    return page


def _plots_page(qtbot):
    from spacemissionstudio.gui.results_widget import ResultsWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    page = ResultsWidget()
    qtbot.addWidget(page)
    cursor = TimeCursor(page)
    page.set_time_cursor(cursor)
    page.set_result(_readout_result())
    page.show_series("sat.battery_charge")
    cursor.set_time(120.0)  # [s]
    return page


def _power_page(qtbot):
    import budgets_fixtures as fx

    from spacemissionstudio.gui.budgets_area import PowerPage

    scenario = fx.scenario()
    page = PowerPage()
    qtbot.addWidget(page)
    page.set_spacecraft(scenario.spacecraft[0], scenario)
    return page


def _mass_page(qtbot):
    import budgets_fixtures as fx

    from spacemissionstudio.gui.budgets_area import MassPage
    from spacemissionstudio.schema.scenario import MassBudgetConfig

    scenario = fx.scenario(template=fx.MODEL_TEMPLATE)
    scenario.spacecraft[0].model.mass_budget = MassBudgetConfig(system_margin_percent=20.0, mass_limit_kg=80.0,
                                                                limit_source="a test limit")  # [%], [kg]
    page = MassPage()
    qtbot.addWidget(page)
    page.set_spacecraft(scenario.spacecraft[0], scenario)
    return page


def _pointing_page(qtbot):
    import json

    import budgets_fixtures as fx
    from test_pointing_budget import _POINTING, _section_with_pointing

    from spacemissionstudio.gui.budgets_area import PointingPage

    scenario = _section_with_pointing(json.loads(json.dumps(_POINTING)))
    page = PointingPage()
    qtbot.addWidget(page)
    page.set_spacecraft(scenario.spacecraft[0], scenario)
    qtbot.waitUntil(lambda: page.budget is not None and not page._compute_timer.isActive(), timeout=5000)
    assert fx  # the fixtures' module, imported for the section
    return page


_THERMAL = {}  # the solved thermal analysis, made once (a run and three solves)


def _thermal_solved():
    """Template 33 (four cases, heaters and a radiator) run for 0.07 days
    and solved without heater sizing, as test_thermal_page_audit.py."""
    if not _THERMAL:
        from spacemissionstudio import api

        path = api.template("33_microsat_thermal")
        scenario = api.load(path)
        scenario.sim_settings.duration_days = 0.07  # [day]
        result = api.run(scenario)
        _THERMAL["solved"] = (scenario, result, path.parent,
                              api.thermal(scenario, result, base_dir=path.parent, size_heaters=False))
    return _THERMAL["solved"]


def _thermal_page(qtbot):
    from spacemissionstudio.gui.thermal_widget import ThermalWidget

    scenario, result, base_dir, analysis = _thermal_solved()
    page = ThermalWidget()
    qtbot.addWidget(page)
    page.set_run(scenario, result, base_dir)
    page.show_analysis(analysis)
    return page


#: Each page of R1a's scope that shows computed numbers (design section 6, R1a's result): how to show it
#: with numbers, and the widgets that must have the action besides its labels (the tables, the plots).
CLAIMS = {
    "Results › Overview": (_overview_page, ()),
    "Propellant budget": (_budget_page, ("table.view",)),
    "End of Life": (_end_of_life_page, ()),
    "Dashboard": (_dashboard_page, ()),
    "Timeline": (_timeline_page, ("table.view",)),
    "Plots": (_plots_page, ("readout.table", "plot_view")),
    # R1b (TR-R1b-04): the Budgets area's pages that compute; Equipment shows inputs only.
    "Budgets › Power": (_power_page, ("totals_table.view", "items_table.view", "subsystems_table.view",
                                      "buses_table.view")),
    "Budgets › Mass": (_mass_page, ("table.view",)),
    "Budgets › Pointing": (_pointing_page, ("results_table.view", "terms_table.view")),
    # R1b (TR-R1b-06): the thermal page's tables; its plots and the Notes tab's solver checks are not claimed
    # (decision TR-55).
    "Thermal": (_thermal_page, ("summary_table.view", "flows_table.view", "heaters_table.view",
                                "radiators_table.view")),
}

#: A number shown without the action, by page and name, with the reason.
NOT_TRACED = {
    ("Propellant budget", "Totals: Delta-V"): "the sum of the rows' delta-V, each row with its trace; the budget "
                                               "makes no trace of the sum (its set of traces is fixed, "
                                               "tests/test_trace.py)",
    ("Propellant budget", "Computed with: Specific impulse"): "an input of the scenario, not computed: the exhaust "
                                                              "speed's trace names it with its source",
    ("Dashboard", "sim_time_label"): "the time of the samples shown, not a computed number",
    ("Timeline", "summary_label"): "a count of the events in the table, each row with its trace, and why a kind "
                                   "has none",
    # R1b (TR-R1b-04): the inputs the budgets show beside their figures; each figure's trace names them.
    **{("Budgets › Power", f"Computed with: {name}"): "an input of the budgets section, not computed: the traces "
                                                      "that use it name it with its field"
       for name in ("power margin, maturity existing", "power margin, maturity estimated", "system power margin",
                    "distribution loss", "converter efficiency, bus main")},
    ("Budgets › Mass", "Totals: Launch mass limit"): "an input (model.mass_budget.mass_limit_kg), not computed: the "
                                                     "headroom's trace names it",
    ("Budgets › Mass", "3 equipment list item(s) are not in the 3D model (mass_in_model false): the run's dry mass, "
                       "from the model, leaves them out"): "a note, not a number: it starts with a count of lines",
    ("Budgets › Mass", "1 line(s) of unknown mass (a placeholder): the totals leave them out and are incomplete: "
                       "harness"): "a note, not a number: it starts with a count of lines",
    ("Thermal", "2 findings"): "a count of the findings of the analysis, each listed in the Problems panel",
}

#: Labels that hold digits but no number of a result: a heading, an instruction or an empty state.
_NOT_A_NUMBER = ("Run 1",)


def _looks_like_a_number(text: str) -> bool:
    import re

    return bool(re.match(r"^\s*[-+−>]?\s*(\d|\.\d)", text)) and text.strip() not in _NOT_A_NUMBER


def _name_of(page, label) -> str:
    """The name of a number on ``page``: its attribute, or its value sheet and row, or its text."""
    from spacemissionstudio.gui.value_sheet import ValueSheet

    for attribute, value in vars(page).items():
        if value is label:
            return attribute
    for sheet in page.findChildren(ValueSheet):
        for (row, _value, _unit), shown in zip(sheet.rows, getattr(sheet, "value_labels", [])):
            if shown is label:
                return f"{sheet.title_label.text()}: {row}"
    return label.text()


@pytest.mark.parametrize("name", [pytest.param(name, marks=pytest.mark.requires_basilisk)
                                  if name in ("End of Life", "Thermal") else name for name in CLAIMS])
def test_every_number_of_r1as_pages_has_the_action_or_a_reason(qtbot, name):
    """TR-R1a-17: on each page of R1a's scope, each label that shows a
    number, and each table and plot that :data:`CLAIMS` names, has "How
    was this computed?" (itself or the widget that holds it) and gives an
    explanation, or is in :data:`NOT_TRACED` with its reason. Each entry
    of NOT_TRACED is still on its page and still without the action."""
    from PySide6.QtWidgets import QLabel

    from spacemissionstudio.gui import trace_affordance

    build, widgets = CLAIMS[name]
    page = build(qtbot)
    for path in widgets:
        widget = page
        for part in path.split("."):
            widget = getattr(widget, part)
        assert trace_affordance.has_action(widget), f"{name}: {path}"
    found, missing = set(), []
    for label in page.findChildren(QLabel):
        if not label.isVisibleTo(page) or not _looks_like_a_number(label.text()):
            continue
        number = _name_of(page, label)
        found.add(number)
        owner = trace_affordance._owner(label)
        if owner is None:
            if (name, number) not in NOT_TRACED:
                missing.append(f"{number} ({label.text()})")
            continue
        assert (name, number) not in NOT_TRACED, f"{name}: {number} has the action; drop it from NOT_TRACED"
        assert trace_affordance.explanation_for(label) is not None, f"{name}: {number} gives no explanation"
    assert found or widgets, f"{name}: no number found"
    assert not missing, f"{name}: numbers without the action or a reason: {missing}"
    stale = [number for page_name, number in NOT_TRACED if page_name == name and number not in found]
    assert not stale, f"{name}: NOT_TRACED names numbers the page does not show: {stale}"


# -- the Budgets area (TR-R1b-04) -------------------------------------------------------------------------------------

def _at(table, row: int, column: int):
    """Make the table's cell (``row``, ``column`` of its model) the current one."""
    table.view.setCurrentIndex(table.proxy.mapFromSource(table.model.index(row, column)))


def test_a_budget_cell_opens_the_trace_of_its_figure(qtbot):
    """On the Power, Mass and Pointing pages the current cell picks the
    figure: a column of a flow its flow, a line's percent or kilograms, a
    requirement's margin, a term's share; a column of an input gives the
    row's main figure. Each explanation holds the budget's other traces,
    so the inputs open."""
    from spacemissionstudio.gui import trace_affordance

    power = _power_page(qtbot)
    mode = power.budget.modes[0].mode
    _at(power.totals_table, 0, 4)  # Mode, Duty, Load, With unit margins, With system margin
    explained = trace_affordance.explanation_for(power.totals_table.view)
    assert explained.traces[0].id == f"power/{power.budget.spacecraft}/{mode}/average/system_margined"
    assert len(explained.traces) == len(power.budget.traces)
    _at(power.totals_table, 0, 8)
    assert trace_affordance.explanation_for(power.totals_table.view).traces[0].id.endswith(f"{mode}/peak/source_margined")
    item = power._mode().rows[0].item
    _at(power.items_table, 0, 9)
    assert trace_affordance.explanation_for(power.items_table.view).traces[0].id.endswith(f"/item/{item}/margined")
    _at(power.items_table, 0, 5)  # the average: an input, so the effective power
    assert trace_affordance.explanation_for(power.items_table.view).traces[0].id.endswith(f"/item/{item}/effective")
    _at(power.buses_table, 0, 6)
    assert trace_affordance.explanation_for(power.buses_table.view).traces[0].id.endswith("/average/source_margined")

    mass = _mass_page(qtbot)
    _at(mass.table, 0, 5)
    assert trace_affordance.explanation_for(mass.table.view).traces[0].id.endswith("/line/0/growth_percent")
    _at(mass.table, 0, 6)
    assert trace_affordance.explanation_for(mass.table.view).traces[0].id.endswith("/line/0/growth_kg")
    headroom = mass.totals_sheet.value_label("Headroom")
    assert trace_affordance.explanation_for(headroom).traces[0].id.endswith("/headroom")

    pointing = _pointing_page(qtbot)
    _at(pointing.results_table, 0, 9)
    first = trace_affordance.explanation_for(pointing.results_table.view).traces[0]
    assert first.id.endswith("/APE x/margin") and first.unit == "[arcsec]"
    pointing.results_table.view.selectRow(0)
    _at(pointing.terms_table, 0, 4)
    assert trace_affordance.explanation_for(pointing.terms_table.view).traces[0].id.endswith(
        f"/APE x/term/{pointing.budget.results[0].terms[0].contributor}/share")


def test_the_budget_pages_send_their_explanations(qtbot):
    """The Power area passes its Power budget page's explanation on (the
    window connects it to the Calculation panel, as the other pages'; it
    was the Budgets area's page until slice X-1). The Mass page moved to
    the Spacecraft model area (slice M-1), which passes it on the same
    way."""
    from spacemissionstudio.gui import trace_affordance
    from spacemissionstudio.gui.model_workspace import ModelWorkspace
    from spacemissionstudio.gui.power_workspace import PowerWorkspace

    import budgets_fixtures as fx

    power = PowerWorkspace()
    qtbot.addWidget(power)
    scenario = fx.scenario()
    power.budget_page.set_spacecraft(scenario.spacecraft[0], scenario)
    _at(power.budget_page.totals_table, 0, 2)
    with qtbot.waitSignal(power.calculation_requested, timeout=2000) as sent:
        assert trace_affordance.request(power.budget_page.totals_table.view)
    assert sent.args[0].traces
    workspace = ModelWorkspace()
    qtbot.addWidget(workspace)
    workspace.mass_page.set_spacecraft(scenario.spacecraft[0], scenario)
    with qtbot.waitSignal(workspace.calculation_requested, timeout=2000) as sent:
        assert trace_affordance.request(workspace.mass_page.totals_sheet.value_label("= Launch mass"))
    assert sent.args[0].traces[0].id.endswith("/launch_mass")
    assert sent.args[0].title == f"Mass budget: {scenario.spacecraft[0].name}"


# -- the Thermal page (TR-R1b-06) ----------------------------------------------------------------------------------

@pytest.mark.requires_basilisk
def test_a_thermal_cell_opens_the_trace_of_its_value(qtbot):
    """The summary's cell gives its node's value in that column (the
    operating range, an input, gives the status); the heat-flow, heater
    and radiator tables give the value of the case shown; the window
    gets the explanation through calculation_requested."""
    from spacemissionstudio.gui import trace_affordance

    page = _thermal_page(qtbot)
    analysis = page.analysis
    first_case = analysis.cases[0]
    node = first_case.summary[0].name
    prefix = f"thermal/{analysis.spacecraft}/{first_case.name}/"
    _at(page.summary_table, 0, 3)
    assert trace_affordance.explanation_for(page.summary_table.view).traces[0].id == f"{prefix}node/{node}/max_c"
    _at(page.summary_table, 0, 5)
    assert trace_affordance.explanation_for(page.summary_table.view).traces[0].id == f"{prefix}node/{node}/status"
    case = page._case()
    prefix = f"thermal/{analysis.spacecraft}/{case.name}/"
    columns = page._columns["flows"]
    _at(page.flows_table, 0, columns.index("emitted_w"))
    flow_node = list(case.orbit_average)[0]
    assert trace_affordance.explanation_for(page.flows_table.view).traces[0].id == f"{prefix}flow/{flow_node}/emitted"
    assert case.heaters and case.radiators  # template 33 has both
    columns = page._columns["heaters"]
    _at(page.heaters_table, 0, columns.index("energy_wh"))
    explained = trace_affordance.explanation_for(page.heaters_table.view)
    assert explained.traces[0].id == f"{prefix}heater/{case.heaters[0].name}/energy_wh"
    assert explained.title == f"Thermal: {analysis.spacecraft}, {case.name}"
    columns = page._columns["radiators"]
    _at(page.radiators_table, 0, columns.index("rejected_w"))
    with qtbot.waitSignal(page.calculation_requested, timeout=2000) as sent:
        assert trace_affordance.request(page.radiators_table.view)
    assert sent.args[0].traces[0].id == f"{prefix}radiator/{case.radiators[0].node}/rejected_w"
