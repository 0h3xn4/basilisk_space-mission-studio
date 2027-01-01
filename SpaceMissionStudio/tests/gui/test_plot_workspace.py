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

"""The Results plot workspace (docs/ux-audit.md U-24 to U-30): the
catalog, the grid with linked x axes, the readout, the orbit-number
axis, event bands, the epoch subtitle, Export all and the layout kept
per scenario."""

import json
import math

import numpy as np
import pytest
from PySide6.QtCore import Qt

pytestmark = pytest.mark.requires_gui

_PAGE_LOAD_TIMEOUT_MS = 30000  # [ms] as tests/gui/test_results_widget.py (SRelD K-10)
_EPOCH = "2030-01-01T08:30:00"
_RADIUS = 6928.137e3  # [m] a 550 km circular orbit
_MU = 398600.436e9  # [m^3/s^2]
_PERIOD = 2.0 * math.pi * math.sqrt(_RADIUS ** 3 / _MU)  # [s]


def _result():
    """Two orbits of one spacecraft: position, velocity, an eclipse each
    orbit and a mode series (0 or 1, a step)."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    t = np.linspace(0.0, 2.0 * _PERIOD, 241)  # [s]
    u = 2.0 * math.pi * t / _PERIOD  # [rad] argument of latitude, from the node at t = 0
    i = math.radians(97.6)  # [rad]
    node, ahead = np.array([1.0, 0.0, 0.0]), np.array([0.0, math.cos(i), math.sin(i)])
    r = _RADIUS * (np.cos(u)[:, None] * node + np.sin(u)[:, None] * ahead)
    v = (_RADIUS * 2.0 * math.pi / _PERIOD) * (-np.sin(u)[:, None] * node + np.cos(u)[:, None] * ahead)
    sunlight = np.where(np.mod(u, 2.0 * math.pi) > 4.0, 0.0, 1.0)  # [-] in shadow for the last part of each orbit
    mode = (t > _PERIOD).astype(float)  # [-]
    result = ResultSet("demo")
    result.add(TimeSeries("sat-1.position_N", t, ("x", "y", "z"), r, units="m"))
    result.add(TimeSeries("sat-1.velocity_N", t, ("x", "y", "z"), v, units="m/s"))
    result.add(TimeSeries("sat-1.eclipse.illumination_factor", t, ("illumination_factor",), sunlight[:, None]))
    result.add(TimeSeries("sat-1.comms_pointing.active_mode", t, ("active_mode",), mode[:, None]))
    return result


@pytest.fixture
def widget(qtbot):
    from spacemissionstudio.gui.results_widget import ResultsWidget

    w = ResultsWidget()
    qtbot.addWidget(w)
    w.resize(1100, 700)  # [px]
    with qtbot.waitExposed(w):
        w.show()
    return w


def _tick(widget, name, on=True):
    widget.catalog._items[name].setCheckState(0, Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)


# -- the page and its layouts (no Qt) -------------------------------------

def test_layouts_fit_the_count_and_the_pane():
    """Tall before wide without a size; with one, the cells closest to
    twice as wide as tall, never more than one cell to spare."""
    from spacemissionstudio.gui import plot_page

    assert plot_page.smallest_layout(1) == "1x1"
    assert plot_page.smallest_layout(2) == "2x1"
    assert plot_page.smallest_layout(3) == "3x1"
    assert plot_page.smallest_layout(4) == "2x2"
    assert plot_page.best_layout(3, 620, 330) == "2x2"  # [px] a wide, short pane
    assert plot_page.best_layout(2, 600, 800) == "2x1"  # [px] a tall pane stacks them
    assert plot_page.best_layout(6, 1500, 900) == "3x2"
    assert plot_page.capacity(plot_page.best_layout(plot_page.MAX_PLOTS + 3, 800, 600)) == plot_page.MAX_PLOTS


def test_page_messages_carry_the_plot_and_the_x_value():
    """Clicks, hovers and focus changes come back through the page title."""
    from spacemissionstudio.gui import plot_page

    assert plot_page.parse_message(plot_page.CLICK_MESSAGE + "2@1.25|7") == ("click", 2, "1.25")
    assert plot_page.parse_message(plot_page.HOVER_MESSAGE + "0@2030-01-01 09:00:00|8") == \
        ("hover", 0, "2030-01-01 09:00:00")
    assert plot_page.parse_message(plot_page.HOVER_MESSAGE + "1@|9") == ("hover", 1, None)
    assert plot_page.parse_message(plot_page.FOCUS_MESSAGE + "3|10") == ("focus", 3, None)
    assert plot_page.parse_message("SpaceMissionStudio") is None


# -- the readout values (no Qt) -------------------------------------------

def test_the_readout_interpolates_smooth_series_and_holds_steps():
    """Between two samples: linear for a smooth series; the last sample
    for whole-number (step) and wrapping series; nothing outside the run."""
    from spacemissionstudio.engine.results import TimeSeries
    from spacemissionstudio.gui.readout_panel import format_value, value_at

    t = np.array([0.0, 10.0, 20.0])  # [s]
    smooth = TimeSeries("a", t, ("v",), np.array([[0.0], [1.0], [4.0]]))
    t_step = np.arange(6) * 10.0  # [s]
    step = TimeSeries("b", t_step, ("v",), np.array([[0.0], [0.0], [1.0], [1.0], [1.0], [0.0]]))
    assert value_at(smooth, 0, 15.0) == pytest.approx(2.5)
    assert value_at(smooth, 0, 15.0, factor=1000.0) == pytest.approx(2500.0)
    assert value_at(step, 0, 25.0) == 1.0 and value_at(step, 0, 15.0) == 0.0
    assert value_at(smooth, 0, 15.0, wraps=True) == 1.0
    assert value_at(smooth, 0, 25.0) is None
    assert format_value(None) == "-" and format_value(531402.0) == "531,402"
    assert format_value(1.23456789e9) == "1.23457e+09"


# -- the catalog and the grid ---------------------------------------------

def test_the_catalog_groups_every_plot(widget):
    """Groups from plot_categories, with their counts."""
    widget.set_result(_result())
    groups = {widget.catalog.tree.topLevelItem(i).text(0) for i in range(widget.catalog.tree.topLevelItemCount())}
    assert groups == {"Orbit (3)", "Attitude (1)"}


def test_ticking_plots_fills_the_grid_and_grows_the_layout(widget):
    """A tick adds the plot and selects it; past the layout's cells the
    layout grows; clearing a tick takes the plot out."""
    widget.set_result(_result())
    _tick(widget, "sat-1.velocity_N")
    _tick(widget, "sat-1.eclipse.illumination_factor")
    assert widget.shown_plots() == ["sat-1.position_N", "sat-1.velocity_N", "sat-1.eclipse.illumination_factor"]
    assert len(widget.figures) == 3 and widget.current_series_name() == "sat-1.eclipse.illumination_factor"
    from spacemissionstudio.gui import plot_page

    assert plot_page.capacity(widget.layout_combo.currentData()) >= 3
    _tick(widget, "sat-1.velocity_N", on=False)
    assert widget.shown_plots() == ["sat-1.position_N", "sat-1.eclipse.illumination_factor"]


def test_clearing_plots_shrinks_the_grid_so_the_plots_fill_it(widget):
    """The owner (2026-11-12): after clearing plots, no empty cell is left;
    the layout fits the plots that remain."""
    from spacemissionstudio.gui import plot_page

    widget.set_result(_result())
    _tick(widget, "sat-1.velocity_N")
    _tick(widget, "sat-1.eclipse.illumination_factor")
    _tick(widget, "sat-1.eclipse.illumination_factor", on=False)
    assert plot_page.capacity(widget.layout_combo.currentData()) == 2
    _tick(widget, "sat-1.velocity_N", on=False)
    assert widget.layout_combo.currentData() == "1x1"


def test_the_page_grid_has_no_empty_cell():
    """Fewer plots than columns use fewer columns, fewer than rows fewer
    rows, and the last plot spans a spare cell."""
    from spacemissionstudio.gui import plot_page
    from spacemissionstudio.gui.theme import TOKENS
    from spacemissionstudio.gui.theme.plotly_template import grid_css

    assert plot_page.filled_grid("1x2", 1) == (1, 1, 1)
    assert plot_page.filled_grid("2x3", 1) == (1, 1, 1)
    assert plot_page.filled_grid("2x2", 3) == (2, 2, 2)
    assert plot_page.filled_grid("3x2", 5) == (3, 2, 2)
    assert plot_page.filled_grid("2x3", 6) == (2, 3, 1)
    assert "grid-column: span 2" in grid_css(TOKENS, 2, 2, True, 2)
    assert "span" not in grid_css(TOKENS, 2, 2, True, 1)


def test_the_toolbar_is_one_row_when_the_pane_is_wide(app_look, widget, qtbot):
    widget.set_result(_result())
    widget.resize(1900, 700)
    qtbot.waitUntil(lambda: widget.toolbar.height() <= widget.layout_combo.sizeHint().height() + 8)
    widget.resize(480, 700)  # narrower since the exports are one Export... menu (UXP-5)
    qtbot.waitUntil(lambda: widget.toolbar.height() > widget.layout_combo.sizeHint().height() + 8)


def test_a_smaller_layout_keeps_the_first_plots(widget):
    """Choosing 1 x 1 keeps the first plot and clears the others' ticks."""
    widget.set_result(_result())
    _tick(widget, "sat-1.velocity_N")
    widget.layout_combo.setCurrentIndex(widget.layout_combo.findData("1x1"))
    assert widget.shown_plots() == ["sat-1.position_N"]
    assert widget.catalog._items["sat-1.velocity_N"].checkState(0) == Qt.CheckState.Unchecked


def test_a_full_grid_refuses_another_plot(widget, monkeypatch):
    """Six plots at most: a seventh tick is cleared again, with a note."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.gui import feedback

    notes = []
    monkeypatch.setattr(feedback, "show_toast", lambda parent, message, **k: notes.append(message))
    result = ResultSet("many")
    for index in range(7):
        result.add(TimeSeries(f"sat-{index}.battery_charge", [0.0, 1.0], ("charge",), [[0.0], [1.0]]))
    widget.set_result(result)
    for index in range(1, 7):
        _tick(widget, f"sat-{index}.battery_charge")
    assert len(widget.shown_plots()) == 6 and "at most 6" in notes[-1]
    assert widget.catalog._items["sat-6.battery_charge"].checkState(0) == Qt.CheckState.Unchecked


@pytest.mark.web_plots
def test_a_click_selects_the_plot_that_saves(widget, monkeypatch):
    """A focus message from the page selects that plot: Save PNG offers
    its name."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui import plot_page

    widget.set_result(_result())
    _tick(widget, "sat-1.velocity_N")
    widget.web_view.titleChanged.emit(plot_page.FOCUS_MESSAGE + "0|1")
    assert widget.current_series_name() == "sat-1.position_N"
    offered = {}
    monkeypatch.setattr(QFileDialog, "getSaveFileName",
                        staticmethod(lambda *a, **k: offered.setdefault("name", a[2]) and ("", "")))
    widget.save_png_button.trigger()
    assert offered["name"] == "sat-1.position_N.png"


@pytest.mark.web_plots
def test_the_grid_links_its_x_axes_in_the_page(widget, qtbot):
    """Zooming one plot zooms the other (in the real web view)."""
    widget.set_result(_result())
    with qtbot.waitSignal(widget.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        _tick(widget, "sat-1.velocity_N")
    answer = {}

    def read_range():
        widget.web_view.page().runJavaScript(
            "(function(){var a=document.getElementById('spacemissionstudio-plot-1');"
            "return a && a.layout ? JSON.stringify(a.layout.xaxis.range) : '';})()",
            0, lambda value: answer.__setitem__("range", value))

    widget.web_view.page().runJavaScript(
        "Plotly.relayout(document.getElementById('spacemissionstudio-plot'), {'xaxis.range': [0.25, 0.75]});")

    def linked():
        read_range()
        return answer.get("range") == "[0.25,0.75]"

    qtbot.waitUntil(linked, timeout=10000)


# -- the time axes, the subtitle and the readout ---------------------------

def test_the_orbit_number_axis_counts_revolutions(widget):
    """Two orbits from the node read 0 to 2; the cursor round-trips."""
    from spacemissionstudio.gui.time_cursor import TimeCursor

    widget.set_result(_result(), _EPOCH)
    widget.x_axis_combo.setCurrentIndex(widget.x_axis_combo.findData("orbit"))
    figure = widget.figure
    assert figure.layout.xaxis.title.text == "Orbit number (sat-1)"
    assert figure.data[0].x[0] == pytest.approx(0.0, abs=1e-9)
    assert figure.data[0].x[-1] == pytest.approx(2.0, abs=1e-6)
    cursor = TimeCursor()
    widget.set_time_cursor(cursor)
    cursor.set_time(0.5 * _PERIOD)  # [s]
    assert float(widget.cursor_x_literal()) == pytest.approx(0.5, abs=1e-6)
    assert widget.plot_x_to_elapsed_s("1.5") == pytest.approx(1.5 * _PERIOD, rel=1e-6)


def test_elapsed_time_plots_name_their_epoch(widget):
    """ "t0 = ... UTC" under the title on an elapsed-time axis (U-30); the
    UTC axis shows dates itself."""
    widget.set_result(_result(), _EPOCH)
    assert "t0 = 2030-01-01 08:30:00 UTC" in widget.figure.layout.title.text
    widget.x_axis_combo.setCurrentIndex(widget.x_axis_combo.findData("epoch"))
    assert "t0 =" not in widget.figure.layout.title.text


@pytest.mark.web_plots
def test_the_readout_follows_the_cursor_and_the_pointer(widget):
    """Every shown series' values with units at the cursor; while the
    pointer is over a plot, at the pointer."""
    from spacemissionstudio.gui import plot_page
    from spacemissionstudio.gui.time_cursor import TimeCursor

    widget.set_result(_result(), _EPOCH)
    _tick(widget, "sat-1.comms_pointing.active_mode")
    cursor = TimeCursor()
    widget.set_time_cursor(cursor)
    cursor.set_time(0.25 * _PERIOD)  # [s] a quarter orbit: y = r cos(i)
    rows = widget.readout.rows()
    assert widget.readout.time_label.text().endswith("(cursor)") and "orbit 0.250 of sat-1" in \
        widget.readout.time_label.text()
    y = next(row for row in rows if row[0] == "Y")
    assert float(y[1].replace(",", "")) == pytest.approx(_RADIUS * math.cos(math.radians(97.6)), rel=1e-3)
    assert y[2] == "m"
    assert ("Mode", "0", "-") in rows
    widget.web_view.titleChanged.emit(plot_page.HOVER_MESSAGE + f"1@{1.5 * _PERIOD / 3600.0}|1")  # [h]
    assert widget.readout.time_label.text().endswith("(pointer)") and ("Mode", "1", "-") in widget.readout.rows()
    widget.web_view.titleChanged.emit(plot_page.HOVER_MESSAGE + "1@|2")  # the pointer left
    assert widget.readout.time_label.text().endswith("(cursor)")


# -- event bands ----------------------------------------------------------

def _bands(figure, kind):
    return [shape for shape in figure.layout.shapes if shape.name == f"event-{kind}"]


def test_eclipses_and_mode_changes_are_drawn_and_switch_off(widget):
    """One band per eclipse behind the lines, a dashed line per mode
    span; the Eclipses button takes them off every plot."""
    widget.set_result(_result(), _EPOCH)
    assert len(_bands(widget.figure, "eclipse")) == 2 and _bands(widget.figure, "eclipse")[0].layer == "below"
    assert all(shape.type == "line" for shape in _bands(widget.figure, "mode"))
    assert widget._event_buttons["eclipse"].isVisibleTo(widget) and not widget._event_buttons["burn"].isVisibleTo(widget)
    widget._event_buttons["eclipse"].setChecked(False)
    assert _bands(widget.figure, "eclipse") == []


def test_too_many_bands_are_left_out_and_said(widget, monkeypatch):
    """Above the cap a kind is not drawn, and the note says so."""
    from spacemissionstudio.gui import results_widget

    monkeypatch.setattr(results_widget, "_MAX_BANDS_PER_KIND", 1)
    widget.set_result(_result(), _EPOCH)
    assert _bands(widget.figure, "eclipse") == []
    assert "Eclipses of sat-1: 2, too many to draw" in widget.events_note.text()


# -- kept per scenario, and Export all -------------------------------------

def test_the_layout_and_plots_are_kept_per_scenario(qtbot):
    """A second window on the same scenario opens on the same grid."""
    from spacemissionstudio.gui.results_widget import ResultsWidget

    first = ResultsWidget()
    qtbot.addWidget(first)
    first.set_layout_key("demo")
    first.set_result(_result())
    _tick(first, "sat-1.velocity_N")
    second = ResultsWidget()
    qtbot.addWidget(second)
    second.set_layout_key("demo")
    second.set_result(_result())
    assert second.shown_plots() == ["sat-1.position_N", "sat-1.velocity_N"]
    third = ResultsWidget()
    qtbot.addWidget(third)
    third.set_layout_key("another")
    third.set_result(_result())
    assert third.shown_plots() == ["sat-1.position_N"]


def test_export_all_writes_every_plot_its_data_and_the_provenance(widget, qtbot, tmp_path, monkeypatch):
    """Every shown plot as an image (numbered in grid order), its series
    as CSV, and provenance.json (U-29)."""
    from spacemissionstudio.engine.results import RunProvenance
    from spacemissionstudio.gui import feedback

    monkeypatch.setattr(feedback, "show_toast", lambda *a, **k: None)
    result = _result()
    result.provenance = RunProvenance("test", "2.12.0", "2030-01-01T00:00:00+00:00", "rk4", 1.0)
    widget.set_result(result, _EPOCH)
    with qtbot.waitSignal(widget.plot_drawn, timeout=_PAGE_LOAD_TIMEOUT_MS):
        _tick(widget, "sat-1.velocity_N")
    widget.raise_()
    widget.activateWindow()
    widget.export_all(tmp_path, "svg")
    # provenance.json is the export's last file; the export has ended once its worker is gone (the file can exist
    # before it is written).
    qtbot.waitUntil(lambda: (tmp_path / "provenance.json").exists() and widget._export_worker is None, timeout=30000)
    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == ["01_sat-1.position_N.svg", "02_sat-1.velocity_N.svg", "provenance.json",
                     "sat-1.position_N.csv", "sat-1.velocity_N.csv", "trace.json"]  # trace.json: TR-R1a-24
    assert "<svg" in (tmp_path / "01_sat-1.position_N.svg").read_text(encoding="utf-8")
    assert json.loads((tmp_path / "provenance.json").read_text())["basilisk_version"] == "2.12.0"


def test_export_all_csvs_say_their_time_scale_epoch_and_frame(widget, qtbot, tmp_path, monkeypatch):
    """Audit 2026-12 HF-15 (the part F9 left): the CSVs that Export all
    writes beside the images had no header, unlike Export CSV's. Each now
    starts with the same ``#`` lines (time scale, t0 in UTC, frame), and
    the app's own reader still reads its rows."""
    from spacemissionstudio import reproduction
    from spacemissionstudio.engine.results import RunProvenance
    from spacemissionstudio.gui import feedback

    monkeypatch.setattr(feedback, "show_toast", lambda *a, **k: None)
    result = _result()
    result.provenance = RunProvenance("test", "2.12.0", "2030-01-01T00:00:00+00:00", "rk4", 1.0,
                                      time_system={"epoch_utc": "2030-01-01T00:00:00Z"},
                                      series_frames={"sat-1.position_N": "N"})
    widget.set_result(result, _EPOCH)
    qtbot.waitUntil(lambda: bool(widget.shown_plots()), timeout=_PAGE_LOAD_TIMEOUT_MS)
    widget.raise_()
    widget.activateWindow()
    widget.export_all(tmp_path, "svg")
    qtbot.waitUntil(lambda: (tmp_path / "provenance.json").exists() and widget._export_worker is None, timeout=30000)
    text = (tmp_path / "sat-1.position_N.csv").read_text(encoding="utf-8")
    expected = "".join(f"# {line}\n" for line in result.csv_comments("sat-1.position_N"))
    assert text.startswith(expected) and "TDB seconds since t0; t0 = 2030-01-01T00:00:00Z UTC" in text
    assert "# frame: " in text
    with (tmp_path / "sat-1.position_N.csv").open(newline="", encoding="utf-8") as stream:
        rows = reproduction.series_rows(stream)
    assert rows[0][0] == "time_s" and len(rows) - 1 == len(result.series["sat-1.position_N"].time_s)


def test_a_live_run_reads_its_events_only_for_drawn_chunks(widget, monkeypatch):
    """Chunks that are not drawn (throttled) reuse the events read
    shortly before; a drawn chunk, and the final result, read them fresh."""
    from spacemissionstudio.gui import results_widget

    reads = []
    real = results_widget.event_model.extract_events
    monkeypatch.setattr(results_widget.event_model, "extract_events", lambda result: reads.append(1) or real(result))
    widget.set_live_result(_result(), _EPOCH)
    first = len(reads)

    class _FrozenClock:  # no time passes: every later chunk is throttled
        def elapsed(self):
            return 0

        def restart(self):
            return 0

    monkeypatch.setattr(widget, "_live_redraw_elapsed", _FrozenClock())
    for _ in range(3):
        widget.set_live_result(_result(), _EPOCH)
    assert len(reads) == first
    widget.set_result(_result(), _EPOCH)  # drawn: fresh
    assert len(reads) > first


def test_the_catalog_nests_topic_spacecraft_group_plot():
    """The owner (2026-11-12): "restructure in more dropdown levels". A
    plot sits under its topic, its spacecraft when the run has several, and
    its group of related plots; its line says only what is left."""
    from spacemissionstudio.plot_categories import catalog_path

    assert catalog_path("sat-1.orbit_elements_mean.raan", "sat-1: Mean (first-order J2) RAAN", "Orbit") == (
        "Orbit", "sat-1", "Mean elements (first-order J2)", "RAAN")
    assert catalog_path("sat-1.orbit_elements.inclination", "Osculating Inclination", "Orbit") == (
        "Orbit", "sat-1", "Osculating elements", "Inclination")
    assert catalog_path("sat-1.disturbance.srp_torque", "sat-1.disturbance.srp_torque", "Other") == (
        "Attitude", "sat-1", "Disturbances", "Solar pressure torque")
    assert catalog_path("sat-1.shading.cells +y", "sat-1.shading.cells +y", "Other") == (
        "Power", "sat-1", "Array shading", "Cells shaded, +y array")
    assert catalog_path("sat-1.shading.outer cells +y", "sat-1.shading.outer cells +y", "Other") == (
        "Power", "sat-1", "Array shading", "Cells shaded, +y outer array")
    assert catalog_path("ephemeris.moon.position_N", "ephemeris.moon.position_N", "Orbit") == (
        "Orbit", None, "Sun, Moon and planets", "Moon position (EME2000)")
    # The chart of all stations is no spacecraft's (E2E-03: the tree had a node "@access_timeline").
    assert catalog_path("@access_timeline", "Ground Station Access Timeline", "Link") == (
        "Link", None, None, "Ground station access timeline")
    assert catalog_path("sat-1.position_N", "Inertial Position (EME2000)", "Orbit") == (
        "Orbit", "sat-1", None, "Inertial Position (EME2000)")


def test_the_catalog_tree_has_its_levels(qtbot):
    from spacemissionstudio.gui.plot_catalog import PlotCatalog

    catalog = PlotCatalog()
    qtbot.addWidget(catalog)
    entries = [("a.orbit_elements.raan", "a: Osculating RAAN", "Orbit"),
               ("a.orbit_elements.inclination", "a: Osculating Inclination", "Orbit"),
               ("b.orbit_elements.raan", "b: Osculating RAAN", "Orbit"),
               ("a.sensor.st-1", "a: Star Tracker Attitude: st-1", "Sensors"),
               ("a.sensor.css-1", "a: Coarse Sun Sensor: css-1", "Sensors")]
    catalog.set_entries(entries, ["b.orbit_elements.raan"])
    orbit = catalog.tree.topLevelItem(0)
    assert orbit.text(0) == "Orbit (3)" and [orbit.child(i).text(0) for i in range(2)] == ["a (2)", "b (1)"]
    a_group = orbit.child(0).child(0)
    assert a_group.text(0) == "Osculating elements (2)" and not a_group.isExpanded()  # nothing of it shown
    assert [a_group.child(i).text(0) for i in range(2)] == ["RAAN", "Inclination"]
    b_raan = orbit.child(1).child(0)
    assert b_raan.text(0) == "RAAN"  # a group of one is no group
    sensors = catalog.tree.topLevelItem(1).child(0)
    assert sensors.text(0) == "a (2)" and sensors.child(0).text(0) == "Star Tracker Attitude: st-1"  # no Sensors > Sensors
    assert catalog.label("a.orbit_elements.raan") == "a: Osculating RAAN"
    catalog.search.setText("inclination")
    assert catalog.visible_names() == ["a.orbit_elements.inclination"] and a_group.isExpanded()


def test_unwrapped_angles_and_their_range_note():
    """A slowly drifting angle unwraps from its first sample; a step of a
    quarter turn or more makes the direction uncertain, so it does not;
    the range note names the period, 2 pi in recorded radians (HF-09)."""
    from spacemissionstudio.plot_categories import range_note, unwrapped

    np.testing.assert_allclose(unwrapped([358.0, 359.5, 1.0, 2.5], 360.0), [358.0, 359.5, 361.0, 362.5])
    np.testing.assert_allclose(unwrapped([1.0, 359.0], 360.0), [1.0, -1.0])
    assert unwrapped([0.0, 100.0, 200.0], 360.0) is None
    assert unwrapped([5.0], 360.0) is None
    line = unwrapped([6.2, np.nan, 0.1], 2 * np.pi)
    assert np.isnan(line[1]) and line[2] == pytest.approx(0.1 + 2 * np.pi)
    assert range_note(360.0, False) == "(0 to 360)"
    assert range_note(2 * np.pi, True) == "(unwrapped, read modulo 2π)"
