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

"""Results › Libration Orbit (gui.libration_view_widget, follow-up FU-LP, decision LP-18): the headline
figures, the four views, the time cursor and the tab shown only for runs with a libration-point orbit."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _scenario():
    from spacemissionstudio.schema import load_scenario

    return load_scenario(_TEMPLATES / "50_sun_earth_l2_halo_orbit.json")


def _result(name: str, radius_m: float = 3e8):
    """A run whose spacecraft circles the point at ``radius_m`` in the rotating x-y plane for 100 days."""
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    t = np.linspace(0.0, 100 * 86400.0, 401)  # [s]
    angle = 2 * np.pi * t / (180 * 86400.0)  # [rad]
    position = np.column_stack([radius_m * np.cos(angle), radius_m * np.sin(angle), 0.1 * radius_m * np.sin(angle)])
    result = ResultSet("libration")
    result.add(TimeSeries(f"{name}.libration.position_R", t, ("x", "y", "z"), position, "m"))
    return result


def _widget(qtbot):
    from spacemissionstudio.gui.libration_view_widget import LibrationViewWidget

    widget = LibrationViewWidget()
    qtbot.addWidget(widget)
    widget.resize(1280, 720)
    widget.show()
    return widget


def test_the_page_gives_the_orbit_and_the_runs_distances(qtbot):
    """The page names the orbit, its period and size, and the run's farthest and closest distances from the
    point."""
    scenario = _scenario()
    name = scenario.spacecraft[0].name
    widget = _widget(qtbot)
    widget.set_run(scenario, _result(name))
    assert widget.spacecraft_combo.currentText() == name
    rows = {row[0]: row[1:] for row in widget.track.rows()}
    assert rows["Orbit"][0] == "Sun-Earth L2 northern halo orbit"
    assert float(rows["Period"][0]) == pytest.approx(178, abs=10)  # [d] a 300,000 km SE L2 halo
    assert float(rows["Size along z"][0].replace(",", "")) == pytest.approx(300_000, rel=1e-3)  # [km]
    assert rows["Farthest from the point"] == ("301,496", "km")
    assert rows["When closest"] == ("T+0.00", "d")
    assert widget.empty_state.isHidden()
    widget.wait()


def test_the_four_views_draw_the_path_the_reference_orbit_the_point_and_the_cursor(qtbot):
    """Each of the four views draws the reference orbit, the path, the point, the Earth, the start and the
    cursor where the run is at that time; only the 3D view is a scene."""
    from spacemissionstudio.gui.libration_view_widget import VIEWS, view_figure

    scenario = _scenario()
    name = scenario.spacecraft[0].name
    widget = _widget(qtbot)
    widget.set_run(scenario, _result(name))
    track = widget.track
    for key, _label in VIEWS:
        figure = view_figure(track, key, cursor_s=50 * 86400.0)
        names = [trace["name"] for trace in figure["data"]]
        assert names == ["Three-body orbit", f"{name}'s path", "L2", "Earth", "Start", "Spacecraft at the cursor"]
        cursor = figure["data"][-1]
        index = track.index_at(50 * 86400.0)
        assert cursor["x"] == [pytest.approx(track.position_m[index, {"3d": 0, "xy": 0, "xz": 0, "yz": 1}[key]] / 1e6)]
        assert ("scene" in figure["layout"]) == (key == "3d")
    # The Earth is 1.5 million km on the Sun's side of L2 (-x), in the plane.
    earth = view_figure(track, "xy")["data"][3]
    assert earth["x"][0] == pytest.approx(-1511, rel=0.01) and earth["y"][0] == pytest.approx(0.0, abs=1e-9)
    widget.set_view("xz")
    assert widget.current_view() == "xz"
    widget.wait()


def test_without_a_libration_orbit_the_page_is_empty_and_the_tab_goes(qtbot, monkeypatch):
    """Without a libration-point orbit the page shows its empty state; the main window shows the tab after the
    3D view only while a run has one."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.libration_view_widget import LibrationViewWidget
    from spacemissionstudio.gui.main_window import MainWindow

    scenario = _scenario()
    name = scenario.spacecraft[0].name
    assert not LibrationViewWidget.has_orbit(scenario, _result("someone else"))
    widget = _widget(qtbot)
    widget.set_run(scenario, _result("someone else"))
    assert widget.track is None and not widget.empty_state.isHidden()

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.open_path(_TEMPLATES / "50_sun_earth_l2_halo_orbit.json")
    tabs, page = window.results_views, window.libration_view_widget
    assert tabs.indexOf(page) < 0
    window._set_libration_view_tab(scenario, _result(name))
    assert tabs.tabText(tabs.indexOf(page)) == "Libration Orbit"
    assert tabs.indexOf(page) == tabs.indexOf(window.mission_view_widget) + 1
    window._clear_run_views()
    assert tabs.indexOf(page) < 0
    window._set_libration_view_tab(scenario, _result(name))
    tabs.setCurrentWidget(page)
    window._clear_run_views()
    assert tabs.indexOf(page) >= 0 and page.track is None
    window._set_libration_view_tab(SimpleNamespace(spacecraft=[]), None)
    assert tabs.indexOf(page) < 0
    page.wait()
    widget.wait()
