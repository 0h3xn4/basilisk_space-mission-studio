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
"""Results › Sky View (``gui/sky_view_widget.py``, idea I42-18): the
body-frame sky of a run built by hand, its table and the time cursor,
a click on a path, the theme, and the tab that comes and goes with the
run in the main window."""

from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.analyses import sky_view as sky
from spacemissionstudio.constants import ASTRONOMICAL_UNIT_M, EARTH_EQUATORIAL_RADIUS_M
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"
R = EARTH_EQUATORIAL_RADIUS_M  # [m]
H = 500.0e3  # [m] altitude


@pytest.fixture(autouse=True)
def _isolated_autosave(tmp_path, monkeypatch):
    """Keep the window's autosave away from the real home directory."""
    from spacemissionstudio.gui import autosave

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


def _scenario():
    scenario = load_scenario(_TEMPLATES / "32_smallsat_design_checks.json")
    tracker = next(sensor for sensor in scenario.spacecraft[0].sensors if sensor.kind == "star_tracker")
    tracker.mount.exclusion_sun_deg = 30.0  # [deg]
    tracker.mount.exclusion_earth_deg = 20.0  # [deg]
    tracker.mount.exclusion_moon_deg = None
    tracker.mount.earth_atmosphere_km = None
    return scenario


def _result(scenario):
    """Attitude identity above (R + H, 0, 0); the Sun on the star tracker's
    boresight for the first six of eleven samples, opposite it after."""
    b = next(item for item in sky.sky_items(scenario.spacecraft[0]) if item.name == "st-1").boresight_b
    t = np.linspace(0.0, 600.0, 11)  # [s]
    position = np.tile([R + H, 0.0, 0.0], (11, 1))  # [m]
    sun_b = np.array([b] * 6 + [-b] * 5)
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries("smallsat-1.position_N", t, ("x", "y", "z"), position, units="m"))
    result.add(TimeSeries("smallsat-1.attitude_sigma_BN", t, ("s1", "s2", "s3"), np.zeros((11, 3)), units="-"))
    result.add(TimeSeries("ephemeris.sun.position_N", t, ("x", "y", "z"), position + ASTRONOMICAL_UNIT_M * sun_b,
                          units="m"))
    return result


def _shown(qtbot, widget, scenario, result):
    widget.set_run(scenario, result, scenario.epoch_utc)
    widget.wait()
    qtbot.waitUntil(lambda: widget.view is not None, timeout=10000)


def _row(widget, name):
    return next(row for row in widget.table_text() if row[0] == name)


def test_the_sky_view_shows_the_run_and_follows_the_time_cursor(qtbot):
    """The table gives the star tracker's angles and shares; at the end of
    the run it is clear, at the time cursor's first sample blinded by the
    Sun (icon and words); a click on the Sun's path moves the cursor."""
    from PySide6.QtCore import QPoint, Qt

    from spacemissionstudio.gui.sky_view_widget import SkyViewWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    widget = SkyViewWidget()
    qtbot.addWidget(widget)
    cursor = TimeCursor()
    widget.set_time_cursor(cursor)
    widget.resize(1100, 800)
    widget.show()
    scenario = _scenario()
    result = _result(scenario)
    _shown(qtbot, widget, scenario, result)
    assert widget.stack.currentIndex() == 1
    assert widget.spacecraft_combo.currentText() == "smallsat-1"
    headers = [widget.table.view.model().headerData(c, Qt.Orientation.Horizontal) for c in range(12)]
    assert "Earth exclusion [deg]" in "".join(headers).replace("\n", " ").replace("°", "deg")
    row = _row(widget, "st-1")
    assert row[2:4] == ["20", "30"] and row[6] == "54.5" and row[7] == "0.0" and row[9] == "54.5"
    assert row[11] == "Clear" and widget.time_label.text().startswith("At the end of the run")
    cursor.set_time(0.0)
    assert _row(widget, "st-1")[11] == "Blinded by Sun"
    assert "T+0.000 h" in widget.time_label.text() and "UTC" in widget.time_label.text()
    canvas = widget.canvas
    _indices, x, y = canvas.paths()["sun"]
    px, py = canvas.to_pixels(x[8], y[8])
    qtbot.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=QPoint(round(float(px)), round(float(py))))
    assert cursor.time_s >= 360.0  # [s] a sample with the Sun where the click was: opposite the boresight
    assert _row(widget, "st-1")[11] == "Clear"
    widget.centre_combo.setCurrentText("-Y")
    assert canvas.centre == "-Y"
    widget.cones_combo.setCurrentIndex(widget.cones_combo.findData("sun"))
    assert canvas.cones == "sun"
    assert widget.cones_combo.itemText(widget.cones_combo.findData("central")) == "Earth"
    image = canvas.grab().toImage()
    centre = canvas.map_rect().center()
    assert image.pixelColor(round(centre.x()), round(centre.y() + canvas.map_rect().height() / 3)).value() < 60  # sky


def test_the_sky_view_says_when_there_is_nothing_to_show(qtbot):
    """No run, or a run with no attitude: the empty state with Run."""
    from spacemissionstudio.gui.sky_view_widget import SkyViewWidget

    widget = SkyViewWidget()
    qtbot.addWidget(widget)
    widget.show()
    assert widget.stack.currentWidget() is widget.empty and widget.empty.button.isVisible()
    scenario = _scenario()
    result = _result(scenario)
    del result.series["smallsat-1.attitude_sigma_BN"]
    widget.set_run(scenario, result)
    assert widget.stack.currentWidget() is widget.empty and "No sky to show" in widget.empty.text()
    with qtbot.waitSignal(widget.run_requested, timeout=1000):
        widget.empty.button.click()


def test_a_hidden_sky_view_waits_until_it_is_shown(qtbot):
    """Set on a hidden view, the sky is computed when the view is shown (a hidden view does no work)."""
    from spacemissionstudio.gui.sky_view_widget import SkyViewWidget

    widget = SkyViewWidget()
    qtbot.addWidget(widget)
    scenario = _scenario()
    widget.set_run(scenario, _result(scenario))
    assert widget.view is None and not widget.worker.busy
    widget.show()
    widget.wait()
    qtbot.waitUntil(lambda: widget.view is not None, timeout=10000)


def test_the_sky_view_redraws_in_each_theme(qtbot, restored_theme):
    """A theme switch redraws the map with the theme's margin; the sky stays black."""
    from spacemissionstudio.gui.sky_view_widget import SkyViewWidget
    from spacemissionstudio.gui.theme import apply_theme, tokens

    widget = SkyViewWidget()
    qtbot.addWidget(widget)
    widget.resize(900, 700)
    widget.show()
    scenario = _scenario()
    _shown(qtbot, widget, scenario, _result(scenario))
    for mode in ("light", "dark"):
        apply_theme(restored_theme, mode)
        image = widget.canvas.grab().toImage()
        assert image.pixelColor(2, 2).name().upper() == tokens.tokens(mode)["bg.canvas"]
        assert widget.canvas.style["mode"] == mode


def test_the_sky_view_tab_comes_and_goes_with_the_run(qtbot, monkeypatch):
    """Results › Sky View sits after the 3D View while the run shown has a
    body-frame sky, and is removed for a run without one."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.show()
    assert window.open_path(_TEMPLATES / "32_smallsat_design_checks.json")
    tabs = window.results_views
    assert tabs.indexOf(window.sky_view_widget) < 0
    scenario = _scenario()
    window._set_sky_view_tab(scenario, _result(scenario))
    index = tabs.indexOf(window.sky_view_widget)
    assert index == tabs.indexOf(window.mission_view_widget) + 1 and tabs.tabText(index) == "Sky View"
    window.show_view(window.sky_view_widget)
    assert window.sky_view_widget.isVisible()
    window.sky_view_widget.wait()
    qtbot.waitUntil(lambda: window.sky_view_widget.view is not None, timeout=10000)
    window._set_sky_view_tab(scenario, ResultSet(scenario_name=scenario.name))
    assert tabs.indexOf(window.sky_view_widget) < 0
