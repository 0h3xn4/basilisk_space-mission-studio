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
"""Reading the thermal plots (thermal review TH-10): a read-out of every
value under the pointer, which the arrow keys move and Ctrl+C copies; a
drag across the plot zooms both plots into that span, Esc or a
double-click zooms out; a legend entry hides or shows its line; a click
on a line of the all-nodes plot picks that node; eclipses are shaded and
the time axis can count orbits. The exported files do not change."""

from types import SimpleNamespace as NS

import numpy as np
import pytest
from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QGuiApplication

pytestmark = pytest.mark.requires_gui

_PERIOD_S = 5800.0  # [s] an invented orbit period


def _case():
    """Two nodes over two orbits with their sunlight and period."""
    t = np.linspace(0.0, 2 * _PERIOD_S, 800)
    names = ["bus", "radiator"]
    table = np.column_stack([10 + 5 * np.sin(2 * np.pi * t / _PERIOD_S), -20 + 30 * np.cos(2 * np.pi * t / _PERIOD_S)])
    summary = [NS(name=n, operating_c=None, survival_c=None) for n in names]
    flows = {n: {"solar": 40 * np.clip(np.sin(2 * np.pi * t / _PERIOD_S), 0, None), "emitted": -30 + 0 * t}
             for n in names}
    return NS(name="nominal", time_s=t, network=NS(names=names), summary=summary, flows=flows,
              temperature_c=lambda n: table[:, names.index(n)], period_s=_PERIOD_S,
              sunlight=(t, (np.sin(2 * np.pi * t / _PERIOD_S) > -0.3).astype(float)))


def _view(qtbot, **options):
    """A plot view showing the case's screen copy with its frame, at the
    picture's own size (so view and picture pixels are the same)."""
    from spacemissionstudio.gui.svg_plot import SvgPlotView, render_image
    from spacemissionstudio.gui.theme import current_theme
    from spacemissionstudio.gui.theme.svg_plot_style import svg_plot_style
    from spacemissionstudio.thermal import plots

    style = svg_plot_style(current_theme())
    figure = plots.temperature_figure(_case(), width=900, height=420, style=style, **options)
    view = SvgPlotView("Temperatures")
    qtbot.addWidget(view)
    view.resize(900, 420)
    view.show()
    qtbot.waitExposed(view)
    view.set_image(figure.svg, render_image(figure.svg, QSize(900, 420), 1.0, style["background"]))
    view.set_frame(figure.frame)
    return view, figure.frame


def _at(frame, x: float, y: float | None = None) -> QPoint:
    """The view pixel of time ``x`` (the axis's unit), mid-height by default."""
    px, py = frame.to_px(x, sum(frame.y_range) / 2 if y is None else y)
    return QPoint(round(px), round(py))


def test_the_read_out_gives_each_line_s_value_under_the_pointer(qtbot):
    """Moving over the plot puts the cursor there: one row per line with
    its value at the nearest sample; Ctrl+C copies the rows as TSV."""
    view, frame = _view(qtbot)
    assert view.readout() == [] and view.toolTip().startswith("Point at the plot")
    qtbot.mouseMove(view, _at(frame, 0.8))
    rows = view.readout()
    assert [r[0] for r in rows] == ["bus", "radiator"]
    for name, _colour, x, value in rows:
        series = next(s for s in frame.series if s.name == name)
        k = int(np.argmin(np.abs(series.x - 0.8)))
        assert x == pytest.approx(series.x[k], abs=0.01) and value == pytest.approx(series.y[k], abs=0.5)
    view.setFocus()
    qtbot.keyClick(view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    copied = QGuiApplication.clipboard().text().splitlines()
    assert copied[0].startswith("Time from the run's start [h]\t") and copied[1].startswith("bus [°C]\t")


def test_the_arrow_keys_move_the_cursor_sample_by_sample(qtbot):
    """With the focus, Right starts the cursor at the first sample and
    moves it on; Left moves it back (keyboard first)."""
    view, frame = _view(qtbot)
    view.setFocus()
    qtbot.keyClick(view, Qt.Key.Key_Right)
    first = view.cursor_x()
    assert first == pytest.approx(frame.series[0].x[0])
    qtbot.keyClick(view, Qt.Key.Key_Right)
    assert view.cursor_x() > first
    qtbot.keyClick(view, Qt.Key.Key_Left)
    assert view.cursor_x() == pytest.approx(first)


def test_a_drag_asks_for_its_time_span_and_esc_or_a_double_click_for_all(qtbot):
    """A drag across the plot asks to zoom into that span, in seconds; a
    click that hardly moves is no zoom; Esc and a double-click ask to
    zoom out."""
    view, frame = _view(qtbot)
    zooms, resets = [], []
    view.zoom_requested.connect(lambda low, high: zooms.append((low, high)))
    view.zoom_reset.connect(lambda: resets.append(True))
    qtbot.mousePress(view, Qt.MouseButton.LeftButton, pos=_at(frame, 1.0))
    qtbot.mouseMove(view, _at(frame, 1.5))
    qtbot.mouseMove(view, _at(frame, 2.0))
    qtbot.mouseRelease(view, Qt.MouseButton.LeftButton, pos=_at(frame, 2.0))
    assert len(zooms) == 1
    assert zooms[0] == pytest.approx((3600.0, 7200.0), abs=0.01 * 3600.0)
    qtbot.mousePress(view, Qt.MouseButton.LeftButton, pos=_at(frame, 1.0))
    qtbot.mouseRelease(view, Qt.MouseButton.LeftButton, pos=_at(frame, 1.0) + QPoint(2, 0))
    assert len(zooms) == 1
    view.setFocus()
    qtbot.keyClick(view, Qt.Key.Key_Escape)
    qtbot.mouseDClick(view, Qt.MouseButton.LeftButton, pos=_at(frame, 1.0))
    assert len(resets) == 2


def test_a_click_on_a_legend_entry_or_a_line_names_it(qtbot):
    """A click on a legend entry asks to hide or show that line; a click
    on a line picks it."""
    view, frame = _view(qtbot)
    clicked, picked = [], []
    view.legend_clicked.connect(clicked.append)
    view.series_picked.connect(picked.append)
    qtbot.mouseClick(view, Qt.MouseButton.LeftButton, pos=view.legend_rect("radiator").center().toPoint())
    assert clicked == ["radiator"]
    radiator = next(s for s in frame.series if s.name == "radiator")
    k = 100
    qtbot.mouseClick(view, Qt.MouseButton.LeftButton, pos=_at(frame, float(radiator.x[k]), float(radiator.y[k])))
    assert picked == ["radiator"]


# -- on Run › Thermal ------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def solved():
    """Template 33 run for 0.1 days (one and a half orbits, two eclipses)
    and solved without heater sizing."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api

    path = api.template("33_microsat_thermal")
    scenario = api.load(path)
    scenario.sim_settings.duration_days = 0.1
    result = api.run(scenario)
    return scenario, result, path.parent, api.thermal(scenario, result, base_dir=path.parent, size_heaters=False)


def _page(qtbot, solved):
    from spacemissionstudio.gui.thermal_widget import ThermalWidget

    scenario, result, base_dir, analysis = solved
    widget = ThermalWidget()
    qtbot.addWidget(widget)
    widget.set_run(scenario, result, base_dir)
    widget.resize(1280, 720)
    widget.show()
    qtbot.waitExposed(widget)
    widget.show_analysis(analysis)
    _drawn(qtbot, widget)
    return widget


def _drawn(qtbot, widget, flow: bool = False) -> None:
    def ready():
        plots = (widget.temperature_plot, widget.flow_plot) if flow else (widget.temperature_plot,)
        return widget._plot_worker is None and not widget._plot_pending and all(
            p.frame() is not None and not p.needs_picture() for p in plots)

    qtbot.waitUntil(ready, timeout=30000)


@pytest.mark.requires_basilisk
def test_a_solved_case_carries_its_sunlight_and_the_plots_shade_its_eclipses(qtbot, solved):
    """Each case keeps the pass's eclipse factor and orbit period; the
    temperature plot shades the eclipses and names them; Eclipses off
    (or a click on that legend entry) takes them away."""
    from spacemissionstudio.thermal import plots

    case = solved[3].cases[0]
    assert case.sunlight is not None and np.isfinite(case.period_s) and plots.eclipses(case)
    widget = _page(qtbot, solved)
    assert widget.plot_choices.isVisible() and widget.eclipse_check.isChecked()
    assert "Eclipse" in widget.temperature_plot.frame().legend
    widget.eclipse_check.setChecked(False)
    _drawn(qtbot, widget)
    assert "Eclipse" not in widget.temperature_plot.frame().legend
    widget.eclipse_check.setChecked(True)
    _drawn(qtbot, widget)
    plot = widget.temperature_plot
    qtbot.mouseClick(plot, Qt.MouseButton.LeftButton, pos=plot.legend_rect("Eclipse").center().toPoint())
    assert not widget.eclipse_check.isChecked()


@pytest.mark.requires_basilisk
def test_zoom_hide_and_pick_on_the_page_leave_the_files_as_they_were(qtbot, solved):
    """A drag zooms both plots into the same span (Zoom out shows all
    again); a legend click hides a node and a second shows it; a click on
    a line picks its node; the Orbits axis counts orbits; Save SVG still
    writes the exported picture."""
    from spacemissionstudio.thermal import plots

    widget = _page(qtbot, solved)
    plot = widget.temperature_plot
    frame = plot.frame()
    low, high = frame.x_range
    start, end = low + 0.25 * (high - low), low + 0.5 * (high - low)
    qtbot.mousePress(plot, Qt.MouseButton.LeftButton, pos=plot._to_view(frame.to_px(start, frame.y_range[0])).toPoint()
                     - QPoint(0, 4))
    qtbot.mouseMove(plot, plot._to_view(frame.to_px(end, frame.y_range[0])).toPoint() - QPoint(0, 4))
    qtbot.mouseRelease(plot, Qt.MouseButton.LeftButton,
                       pos=plot._to_view(frame.to_px(end, frame.y_range[0])).toPoint() - QPoint(0, 4))
    _drawn(qtbot, widget)
    zoomed = plot.frame().x_range
    assert zoomed == pytest.approx((start, end), rel=0.02) and widget.zoom_out_button.isVisible()
    node = plot.frame().series[0].name
    qtbot.mouseClick(plot, Qt.MouseButton.LeftButton, pos=plot.legend_rect(node).center().toPoint())
    _drawn(qtbot, widget)
    assert node in plot.frame().hidden and node not in {s.name for s in plot.frame().series}
    qtbot.mouseClick(plot, Qt.MouseButton.LeftButton, pos=plot.legend_rect(node).center().toPoint())
    _drawn(qtbot, widget)
    assert node not in plot.frame().hidden
    qtbot.mouseClick(widget.zoom_out_button, Qt.MouseButton.LeftButton)
    _drawn(qtbot, widget)
    assert plot.frame().x_range == pytest.approx((low, high)) and not widget.zoom_out_button.isVisible()
    series = next(s for s in plot.frame().series if s.name == "battery")
    k = len(series.x) // 3
    qtbot.mouseClick(plot, Qt.MouseButton.LeftButton,
                     pos=plot._to_view(plot.frame().to_px(float(series.x[k]), float(series.y[k]))).toPoint())
    assert widget.node_combo.currentText() == "battery"
    _drawn(qtbot, widget)
    widget.axis_combo.setCurrentText("Orbits")
    _drawn(qtbot, widget)
    assert plot.frame().x_title == plots.ORBIT_AXIS
    assert widget.temperature_svg == plots.temperature_svg(widget.analysis.case(widget.case_combo.currentText()),
                                                           ["battery"], "battery")
