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
"""The C++ plots in the pages of today's app (decision CPP-8): what the user
does on them reaches the page, and what the page sets is drawn. Run it with
the built library in ``SMS_PLOTS_LIBRARY``; the app's own tests of these
pages run with it too, but for those that look into the web page
(``web_plots``)."""

import json
import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent
from PySide6.QtWidgets import QApplication, QWidget

from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import native_plots, native_widgets
from spacemissionstudio.gui.results_widget import ResultsWidget
from spacemissionstudio.gui.time_cursor import TimeCursor

EPOCH = "2030-01-01T08:30:00"
HOURS = 10.0  # [h] the run's length


@pytest.fixture(autouse=True)
def _library():
    assert native_plots.library() is not None, "SMS_PLOTS_LIBRARY names no library that fits"


@pytest.fixture
def page(qtbot):
    """The Results page with two plots under each other and a time cursor."""
    t = np.linspace(0.0, 3600.0 * HOURS, 601)  # [s]
    result = ResultSet("demo")
    result.add(TimeSeries("sat.battery_charge", t, ("charge",), (50.0 + t / 3600.0)[:, None], units="W*hr"))
    result.add(TimeSeries("sat.semi_major_axis", t, ("a",), (7.0e6 - t)[:, None], units="m"))
    widget = ResultsWidget()
    qtbot.addWidget(widget)
    widget.resize(1500, 900)
    cursor = TimeCursor(widget)
    widget.set_time_cursor(cursor)
    with qtbot.waitExposed(widget):
        widget.show()
    widget.set_result(result, EPOCH)
    widget.show_series("sat.battery_charge")
    widget.catalog._items["sat.semi_major_axis"].setCheckState(0, Qt.Checked)
    assert widget.web_view is None and len(widget.figures) == 2
    return widget, cursor


def _views(plots) -> list[QWidget]:
    """The widgets of the figures, in reading order."""
    views = [w for w in plots.widget.findChildren(QWidget, options=Qt.FindDirectChildrenOnly) if w.isVisible()]
    return sorted(views, key=lambda w: (w.y(), w.x()))


def _mouse(view, kind, at, button=Qt.NoButton, held=Qt.NoButton):
    place = QPointF(*at)
    QApplication.sendEvent(view, QMouseEvent(kind, place, QPointF(view.mapToGlobal(place)), button, held,
                                             Qt.NoModifier))


def _click(view, at):
    _mouse(view, QEvent.MouseMove, at)
    _mouse(view, QEvent.MouseButtonPress, at, Qt.LeftButton, Qt.LeftButton)
    _mouse(view, QEvent.MouseButtonRelease, at, Qt.LeftButton)


def _drag(view, start, end):
    _mouse(view, QEvent.MouseButtonPress, start, Qt.LeftButton, Qt.LeftButton)
    for part in (0.3, 0.7, 1.0):
        _mouse(view, QEvent.MouseMove, [a + part * (b - a) for a, b in zip(start, end, strict=True)], Qt.NoButton,
               Qt.LeftButton)
    _mouse(view, QEvent.MouseButtonRelease, end, Qt.LeftButton)


def _pixels(widget) -> np.ndarray:
    image = widget.grab().toImage().convertToFormat(QImage.Format_RGB888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :3 * image.width()].reshape(image.height(), image.width(), 3).astype(int)


def _hovered_hours(widget, view, x) -> float:
    """The time the page is told while the pointer is at ``x`` [px]."""
    seen = []
    widget.native_plots.hovered.connect(lambda _index, at: seen.append(at))
    _mouse(view, QEvent.MouseMove, (x, 0.5 * view.height()))
    return seen[-1]


def test_a_click_sets_the_time_cursor_and_it_is_drawn_there(page):
    widget, cursor = page
    view = _views(widget.native_plots)[0]
    widget.focus_plot(0)  # its frame shows that it is selected
    before = _pixels(view)
    at = (0.6 * view.width(), 0.5 * view.height())
    _click(view, at)
    assert 0.0 < cursor.time_s < 3600.0 * HOURS
    _mouse(view, QEvent.Leave, at)
    after = _pixels(view)
    changed = np.abs(after - before).sum(axis=2) > 60
    column = int(np.argmax(changed.sum(axis=0)))
    assert abs(column - at[0]) <= 2 and changed[:, column].mean() > 0.2  # the line is where the click was
    cursor.clear()
    assert np.array_equal(_pixels(view), before)


def test_the_readout_follows_the_pointer(page):
    widget, cursor = page
    cursor.set_time(3600.0)
    view = _views(widget.native_plots)[1]
    hours = _hovered_hours(widget, view, 0.5 * view.width())
    assert widget.readout.time_label.text().endswith("(pointer)")
    charge = next(row for row in widget.readout.rows() if row[2] == "Wh" or row[2] == "W*hr")
    assert float(charge[1]) == pytest.approx(50.0 + hours, abs=0.02)
    QApplication.sendEvent(view, QEvent(QEvent.Leave))
    assert widget.readout.time_label.text().endswith("(cursor)")


def test_a_zoom_moves_both_plots_and_a_double_click_shows_all_again(page):
    widget, _cursor = page
    first, second = _views(widget.native_plots)
    x = 0.4 * second.width()
    whole = _hovered_hours(widget, second, x)
    middle = 0.5 * first.height()
    _drag(first, (x, middle), (0.7 * first.width(), middle))
    zoomed = [_hovered_hours(widget, view, 0.6 * view.width()) for view in (first, second)]
    assert zoomed[0] == pytest.approx(zoomed[1], abs=1.01 / 60.0)  # [h] the pointer goes to the nearest sample
    assert _hovered_hours(widget, second, x) > whole + 0.5  # [h]
    _mouse(first, QEvent.MouseButtonDblClick, (0.5 * first.width(), middle), Qt.LeftButton, Qt.LeftButton)
    assert _hovered_hours(widget, second, x) == pytest.approx(whole, abs=1.0e-6)


def test_a_click_selects_the_plot_and_its_button_asks_for_the_lineage(page, qtbot):
    widget, _cursor = page
    view = _views(widget.native_plots)[0]
    _click(view, (0.5 * view.width(), 0.5 * view.height()))
    assert widget.current_series_name() == "sat.battery_charge"
    button = next(b for b in view.findChildren(QWidget) if "made" in b.toolTip())
    with qtbot.waitSignal(widget.calculation_requested) as sent:
        qtbot.mouseClick(button, Qt.LeftButton)
    assert sent.args[0].traces[0].kind == "series"


def test_a_click_on_a_date_axis_gives_the_same_time(page):
    """The clock axis is in UTC: the cursor's time is the axis' moment."""
    widget, cursor = page
    widget.x_axis_combo.setCurrentIndex(widget.x_axis_combo.findData("epoch"))
    view = _views(widget.native_plots)[0]
    seen = []
    widget.native_plots.clicked.connect(lambda _index, x: seen.append(x))
    _click(view, (0.5 * view.width(), 0.5 * view.height()))
    moment = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=seen[-1])
    start = datetime.fromisoformat(EPOCH).replace(tzinfo=UTC)
    assert (moment - start).total_seconds() == pytest.approx(cursor.time_s, abs=0.01)
    assert 0.0 < cursor.time_s < 3600.0 * HOURS


def test_the_pictures_are_of_the_plot_and_hold_the_footer(page):
    widget, _cursor = page
    plots = widget.native_plots
    png = QImage.fromData(plots.picture(0, "png", ["scenario 01234567", "made by a test"]))
    assert (png.width(), png.height()) == (1400, 900 + 2 * (2 * 14 + 12))  # twice the size, with the footer
    svg = plots.picture(1, "svg", ["scenario 01234567"]).decode()
    assert svg.startswith("<svg") and "scenario 01234567" in svg and "Battery" not in svg
    colours = [png.pixelColor(x, y) for x in range(0, 1400, 7) for y in range(0, 900, 7)]
    assert len({colour.name() for colour in colours}) > 5
    assert np.mean([colour.alpha() == 0 for colour in colours]) > 0.5  # no background, as the web page's pictures


def test_the_figures_go_over_with_every_number(page):
    """Dates, names and packed arrays become numbers, gaps stay gaps."""
    figure = {"data": [{"type": "scatter", "x": [datetime(2030, 1, 1), None], "y": ["b", "a"]},
                       {"type": "scatter", "x": [datetime(2030, 1, 1, tzinfo=UTC)] * 2, "y": ["c", "a"]}],
              "layout": {"yaxis": {"categoryorder": "category descending"}}}
    text, arrays = native_plots.described(figure)
    layout = json.loads(text)["layout"]
    assert layout["xaxis"]["type"] == "date" and layout["yaxis"]["names"] == ["c", "b", "a"]
    assert arrays[0][0] == arrays[2][0] == 1893456000000.0 and math.isnan(arrays[0][1])
    assert arrays[1].tolist() == [1.0, 2.0] and arrays[3].tolist() == [0.0, 2.0]
    text, arrays = native_plots.described(widget_figure := page[0].figures[0])
    assert np.allclose(np.asarray(arrays[1], dtype=float), np.asarray(widget_figure.data[0].y, dtype=float))


def test_a_3d_plot_is_a_web_page_without_the_native_3d_view(qtbot, monkeypatch):
    """The C++ plots draw no 3D: such a figure is not given to them."""
    from spacemissionstudio.gui import native_view3d
    from spacemissionstudio.gui.monte_carlo_insight import InsightPlot

    monkeypatch.setattr(native_view3d, "library", lambda: None)
    line = np.linspace(0.0, 1.0, 5)
    plot = InsightPlot("Nothing to show")
    qtbot.addWidget(plot)
    plot.show_figure(lambda: {"data": [{"type": "scatter", "x": line, "y": line}], "layout": {}})
    assert plot.stack.currentWidget() is plot.native_plot.widget and plot.web_view is None
    plot.show_figure(lambda: {"data": [{"type": "scatter3d", "x": line, "y": line, "z": line}],
                              "layout": {"scene": {"aspectmode": "data"}}})
    qtbot.waitUntil(lambda: plot.web_view is not None and plot.stack.currentWidget() is plot.web_view, timeout=20_000)


def test_a_library_for_another_qt_is_not_used(monkeypatch, caplog):
    monkeypatch.setattr(native_widgets, "qVersion", lambda: "7.1.0")
    native_widgets._load.cache_clear()
    try:
        assert native_plots.library() is None and "not 1 for Qt 7.1.0" in caplog.text
    finally:
        native_widgets._load.cache_clear()
