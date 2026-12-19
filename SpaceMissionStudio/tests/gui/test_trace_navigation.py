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
"""The Trace panel's sources open what they name (slice TR-R1a-12,
decision TR-26): a field focuses its widget in the Scenario area, a
parameter opens its row on the Assumptions page, a constant the table of
the constants page, a series its plot with the cursor on the sample, a
trace opens in the panel (Back returns), and a data file its row in the
Reference data window."""

from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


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
    w.show()
    qtbot.waitExposed(w)
    assert w.open_path(next(_TEMPLATES.glob("05_*.json")))  # chief-1 and follower-1
    return w


def _explain(window, title, *quantities, trace_files=()):
    from spacemissionstudio.engine.trace import Trace
    from spacemissionstudio.gui.calculation_panel import Explanation

    trace = Trace("Figure", "x", 1.0, "[-]", "x = f(...)", "SpaceMissionStudio's own", inputs=tuple(quantities),
                  data_files=tuple(trace_files))
    window.show_calculation(Explanation(title, [trace]))
    return window.calculation_panel


def _go(panel, name):
    next(b for b in panel.go_buttons if b.accessibleName() == f"Go to {name}").click()


def test_a_field_of_the_spacecraft_the_trace_is_about_gets_the_focus(window, qtbot):
    """A field named from a spacecraft ("drag_area_m2") opens the page of the
    spacecraft that the explanation names, with the field's widget focused.
    (Not the dry mass: follower-1's 3D model gives it, so its box is off.)"""
    from spacemissionstudio.engine.trace import Quantity

    panel = _explain(window, "Budget: follower-1", Quantity("drag area", "A", 1.0, "[m^2]", "scenario: drag_area_m2"))
    _go(panel, "drag_area_m2")
    editor = window.scenario_editor
    node = next(n for n in editor._spacecraft_nodes if n.config.name == "follower-1")
    widget = node.form.field_widget("drag_area_m2")
    assert widget.isEnabled()
    assert window.current_view() is editor
    item = editor.page_tree.tree.currentItem()
    assert item is node.item or item.parent() is node.item  # the spacecraft's page, or the tab of the field
    qtbot.waitUntil(widget.hasFocus)


def test_a_field_of_the_scenario_or_of_the_environment_gets_the_focus(window, qtbot):
    """A field of the scenario itself, and one of the propagation setup,
    focus their widgets."""
    from spacemissionstudio.engine.trace import Quantity

    panel = _explain(window, "Run 1: Duration", Quantity("epoch", "t0", "2030-01-01", "[-]", "scenario: epoch_utc"),
                     Quantity("duration", "T", 1.0, "[d]", "scenario: sim_settings.duration_days"))
    editor = window.scenario_editor
    _go(panel, "epoch_utc")
    qtbot.waitUntil(editor.field_widget("epoch_utc").hasFocus)
    _go(panel, "sim_settings.duration_days")
    qtbot.waitUntil(editor._environment_form.field_widget("sim_settings.duration_days").hasFocus)


def test_a_parameter_opens_its_row_on_the_assumptions_page(window):
    from spacemissionstudio.engine.trace import Quantity

    panel = _explain(window, "Link", Quantity("margin", "M", 3.0, "[dB]", "parameter: link.required_margin_db"))
    _go(panel, "link.required_margin_db")
    page = window.scenario_editor.assumptions_page
    assert page.isVisible() and page._selected == "link.required_margin_db"


def test_a_series_opens_its_plot_with_the_cursor_on_the_sample(window):
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.engine.trace import Quantity, Ref

    result = ResultSet("nav")
    t = np.linspace(0.0, 600.0, 11)  # [s]
    result.add(TimeSeries("chief-1.battery_charge", t, ("charge",), np.linspace(20.0, 10.0, 11), units="W*hr"))
    window.results_widget.set_result(result)
    panel = _explain(window, "Power: chief-1", Quantity("charge", "E", 14.0, "[W*h]", "last run: chief-1.battery_charge",
                                                        ref=Ref("series", "chief-1.battery_charge", 0, 6)))
    _go(panel, "chief-1.battery_charge")
    assert window.current_view() is window.results_widget
    assert window.time_cursor.time_s == pytest.approx(360.0)


def test_a_trace_opens_in_the_panel_and_back_returns(window):
    from spacemissionstudio.engine.trace import Quantity, Trace
    from spacemissionstudio.gui.calculation_panel import Explanation

    speed = Trace("Exhaust speed", "Ve", 2940.0, "[m/s]", "Ve = Isp * g0", "ESA AD10")
    mass = Trace("Propellant", "m_p", 3.5, "[kg]", "m_p = ...", "ESA AD10",
                 inputs=(Quantity("exhaust speed", "Ve", 2940.0, "[m/s]", "trace: Exhaust speed"),))
    window.show_calculation(Explanation("Budget: chief-1", [mass, speed]))
    panel = window.calculation_panel
    panel.open_buttons["Exhaust speed"].click()
    assert panel.trace is speed
    panel.back_button.click()
    assert panel.trace is mass


def test_a_constant_opens_the_table_of_the_constants_page(window):
    """A constant opens the models reference's page of constants in Help,
    at its table, and the status bar names the constant."""
    from spacemissionstudio.engine.trace import Quantity
    from spacemissionstudio.gui.help_dialog import heading_slug

    panel = _explain(window, "Budget: chief-1", Quantity("standard gravity", "g0", 9.80665, "[m/s^2]",
                                                         "constant: STANDARD_GRAVITY_M_S2"))
    _go(panel, "STANDARD_GRAVITY_M_S2")
    dialog = window._model_dialog
    assert dialog.isVisible() and dialog.windowTitle() == "Model page: constants"
    assert heading_slug(dialog.browser.textCursor().block().text()) == "the-set"
    assert "STANDARD_GRAVITY_M_S2" in window.statusBar().currentMessage()
    dialog.close()


def test_a_data_file_opens_its_row_in_the_reference_data_window(window, monkeypatch):
    """A data file of the trace has Go to; it opens the Reference data
    window with the file's row selected, by its name or else its kind."""
    from spacemissionstudio.engine.reference_data import ReferenceFile

    data = window.data_panel_widget
    monkeypatch.setattr(data, "refresh_in_background", lambda *args, **kwargs: None)  # no read of the real files
    data.show_files([ReferenceFile("SPICE kernel", "de430.bsp", "ok"), ReferenceFile("gravity field", "GGM03S.txt", "ok"),
                     ReferenceFile("space weather", "SW-All.txt", "ok")])
    panel = _explain(window, "Run 1: Lifetime", trace_files=("space_weather", "spice:de430.bsp"))
    assert panel.data_files_sheet.rows == [("space_weather", "space weather", ""), ("spice:de430.bsp", "SPICE kernel", "")]
    _go(panel, "space_weather")
    assert window.data_dialog.isVisible() and data.table.chosen_row() == 2
    _go(panel, "spice:de430.bsp")
    assert data.table.chosen_row() == 0
    window.data_dialog.close()


def test_locate_field_reads_each_kind_of_path():
    """``problem_location.locate_field``: the area, the object and the path
    of each form of a trace's field path."""
    from spacemissionstudio.gui.problem_location import (GROUND_STATION, PROPAGATION, SCENARIO, SPACECRAFT,
                                                         ProblemLocation, locate_field)

    names, stations = ["a", "b"], ["gs"]
    assert locate_field("dry_mass_kg", names, stations, "b") == ProblemLocation(SPACECRAFT, "b", "dry_mass_kg")
    assert locate_field("spacecraft.rf_link.frequency_hz", names, stations) == ProblemLocation(
        SPACECRAFT, "a", "rf_link.frequency_hz")
    assert locate_field("spacecraft[1].dry_mass_kg", names, stations) == ProblemLocation(SPACECRAFT, "b", "dry_mass_kg")
    assert locate_field("ground_stations[gs].min_elevation_deg", names, stations) == ProblemLocation(
        GROUND_STATION, "gs", "min_elevation_deg")
    assert locate_field("sim_settings.duration_days", names, stations) == ProblemLocation(
        PROPAGATION, "", "sim_settings.duration_days")
    assert locate_field("epoch_utc", names, stations) == ProblemLocation(SCENARIO, "", "epoch_utc")
