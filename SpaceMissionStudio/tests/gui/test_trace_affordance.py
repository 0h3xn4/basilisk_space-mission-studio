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
    assert "docs/models/link-data-and-power.md#solar-array-degradation-degradation" in \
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


def test_a_card_has_the_menu_item_the_key_and_the_icon_on_hover_or_focus(qtbot):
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


def test_ctrl_shift_i_explains_the_focused_card_and_go_to_opens_a_parameter(window, qtbot):
    """View › How Was This Computed? (Ctrl+Shift+I) on a focused Overview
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
    card.setFocus()
    qtbot.waitUntil(card.hasFocus)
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
