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
"""gui.map_targets, gui.target_panel, gui.target_watch: the targets on the
3D View's map, the panel of a place clicked on it, and the Timeline's
"target in view" events (decisions FOV-6 to FOV-8)."""

import json
import math
import threading

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QHelpEvent, QImage, QPainter
from run_view import state, wait_until_ready, with_camera

from spacemissionstudio import api
from spacemissionstudio.analyses import target_views
from spacemissionstudio.engine import events
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui.event_timeline_widget import TARGETS_BOX
from spacemissionstudio.gui.mission_view_widget import MissionViewWidget
from spacemissionstudio.gui.target_watch import seen_at
from spacemissionstudio.operations.new_target import new_target, with_target
from spacemissionstudio.schema.operations import TargetConfig


@pytest.fixture(autouse=True)
def _own_settings(tmp_path, monkeypatch):
    """The user's settings are neither read nor written."""
    from pathlib import Path

    monkeypatch.setattr(Path, "home", lambda: tmp_path)


def _run(places=((0.0, 2000.0), (0.0, 4000.0)), live: bool = False):
    """Template 35's spacecraft over the equator, its camera straight down,
    with a target at each (latitude [deg], time [s] at which it is over that longitude)."""
    scenario = with_camera(api.load(api.template("35_eo_operations_week")))
    name, period = scenario.spacecraft[0].name, 5800.0  # [s]
    t = np.arange(0.0, period + 1.0, 20.0)
    angle = 2.0 * math.pi * t / period
    result = ResultSet(scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          7000e3 * np.column_stack([np.cos(angle), np.sin(angle), 0.0 * t]), "m"))
    result.add(TimeSeries(f"{name}.velocity_N", t, ("x", "y", "z"),
                          7583.0 * np.column_stack([-np.sin(angle), np.cos(angle), 0.0 * t]), "m/s"))
    result.add(TimeSeries(f"{name}.attitude_sigma_BN", t, ("s1", "s2", "s3"),
                          np.column_stack([0.0 * t, 0.0 * t, np.tan(angle / 4.0)])))
    scene = target_views.run_scene(scenario, result)
    scenario.operations.targets.clear()
    for k, (latitude, time_s) in enumerate(places):
        row = int(np.argmin(np.abs(scene.times_s - time_s)))
        x, y, _z = scene.body_dcm_FN[row] @ scene.crafts[0].position_km[row]
        scenario.operations.targets.append(TargetConfig(
            name=f"place-{k + 1}", priority=1, activity="image", max_off_nadir_deg=30.0, latitude_deg=latitude,
            longitude_deg=round(math.degrees(math.atan2(y, x)), 4)))
    return scenario, result


def _shown(qtbot, scenario, result, layout: str = "map"):
    """The view of the run, once the targets are found."""
    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.resize(1200, 700)  # [px]
    view.set_layout(layout, remember=False)
    view.show()
    qtbot.waitExposed(view)
    view.targets.set_section(scenario.operations)
    view.set_run(scenario, result)
    qtbot.waitUntil(lambda: view.scene is not None and view.targets.is_idle(), timeout=30000)
    return view


def _click(qtbot, view, latitude_deg: float, longitude_deg: float) -> None:
    gmap = view.ground_map
    qtbot.mouseClick(gmap.canvas, Qt.MouseButton.LeftButton,
                     pos=gmap._point(gmap.map_rect(), latitude_deg, longitude_deg).toPoint())


def test_the_targets_are_marked_when_the_camera_sees_them(qtbot):
    """FOV-7: not seen, in view, seen, at the time shown; the map's tooltip says it in words."""
    scenario, result = _run()
    view = _shown(qtbot, scenario, result)
    gmap = view.ground_map
    assert [target.name for target in gmap.targets] == ["place-1", "place-2"]
    assert [(v.target, round(v.start_s / 100.0)) for v in gmap.target_views] == [("place-1", 20), ("place-2", 40)]
    place = scenario.operations.targets[0]
    at = gmap._point(gmap.map_rect(), place.latitude_deg, place.longitude_deg)
    said = []
    for time_s in (1000.0, 2000.0, 3000.0):
        view._go_to_time(time_s)
        said.append(gmap.target_text(at))
    assert said == ["place-1: no camera has seen it yet", "place-1: a camera sees it now",
                    "place-1: a camera has seen it"]
    view._go_to_time(2000.0)
    link = gmap.map_style["link"].lstrip("#").lower()

    def green() -> bool:
        image, spot = gmap.canvas.grab().toImage(), at.toPoint()
        return any(image.pixelColor(spot.x() + dx, spot.y() + dy).name()[1:] == link
                   for dx in range(-12, 13) for dy in range(-12, 13))

    # The spacecraft's own marker is on the target now, the target's cross goes further out.
    assert green()
    gmap.toggle_actions["targets"].setChecked(False)
    assert not green() and gmap.target_text(at) == ""


def test_a_view_shorter_than_a_frame_still_shows():
    """FOV-7: a target seen between two frames is marked at the second one."""
    views = [target_views.View("a", "sat", "camera", 105.0, 110.0), target_views.View("b", "sat", "camera", 200.0, 300.0)]
    assert seen_at(views, 100.0, 160.0) == ({"a"}, {"a"})
    assert seen_at(views, 160.0, 220.0) == ({"b"}, {"a", "b"})
    assert seen_at(views, 0.0, 100.0) == (set(), set())


def test_a_place_clicked_on_the_map_gets_its_picture_times(qtbot, app_look):
    """FOV-8: a click opens the panel with the place, geodetic, and the
    times of the run; the next one is marked, and a row moves the time."""
    scenario, result = _run()
    view = _shown(qtbot, scenario, result)
    panel, gmap = view.targets.panel, view.ground_map
    assert not panel.isVisible() and "Click a place" in gmap.canvas.toolTip()
    before = gmap.canvas.width()
    longitude = scenario.operations.targets[0].longitude_deg
    _click(qtbot, view, 0.0, longitude + 5.0)
    qtbot.waitUntil(lambda: panel.isVisible() and view.targets.is_idle() and bool(panel.windows), timeout=10000)
    assert panel.is_new and panel.name_edit.text() == "target" and panel.button.text() == "Add target"
    assert panel.longitude.value() == pytest.approx(longitude + 5.0, abs=0.5) and abs(panel.latitude.value()) < 0.5
    assert gmap.canvas.width() < before or gmap.canvas.height() < 600  # the map makes room
    assert [target.name for target in gmap.targets] == ["place-1", "place-2", "target"] and gmap.picked == "target"
    (window,) = panel.windows
    assert 2000.0 < window.best_s < 2200.0
    assert panel.table.model.text(0, 0).startswith("2030-06-03 09:0") and "next" in panel.table.model.note(0, 0)
    panel.table.view.selectRow(0)
    assert abs(view.scene.times_s[view.slider.value()] - window.best_s) <= 20.0
    view._go_to_time(5000.0)
    assert "next" not in panel.table.model.note(0, 0)
    panel.off_nadir.setValue(0.0)  # never that well placed
    qtbot.waitUntil(lambda: view.targets.is_idle() and not panel._timer.isActive() and not panel.windows, timeout=10000)
    assert "No spacecraft can take" in panel.table.empty_label.text()
    qtbot.keyClick(panel, Qt.Key.Key_Escape)
    assert not panel.isVisible() and gmap.picked is None and len(gmap.targets) == 2


def test_a_click_at_high_latitude_gives_the_geodetic_latitude(qtbot):
    """The map is geocentric, a target geodetic: 0.19 deg apart at 45 degrees north."""
    view = _shown(qtbot, *_run())
    places = []
    view.ground_map.clicked.connect(lambda lat, lon, name: places.append((lat, lon, name)))
    gmap = view.ground_map
    gmap.click(gmap._point(gmap.map_rect(), 45.0, 30.0))
    assert places == [(pytest.approx(45.1924, abs=1e-3), pytest.approx(30.0), "")]


def test_a_target_clicked_on_the_map_shows_its_own_limits(qtbot):
    """FOV-8: a target there is is not changed here; Edit target asks for its page."""
    scenario, result = _run()
    view = _shown(qtbot, scenario, result)
    panel, asked = view.targets.panel, []
    panel.edit_requested.connect(asked.append)
    _click(qtbot, view, 0.0, scenario.operations.targets[1].longitude_deg)
    assert panel.title.text() == "place-2" and not panel.is_new and not panel.latitude.isEnabled()
    panel.button.click()
    assert asked == ["place-2"]
    scenario.operations.targets.pop()
    view.targets.set_section(scenario.operations)  # deleted on its page
    assert not panel.isVisible()


def test_the_panel_writes_the_longitude_of_the_target_without_rounding_noise(qtbot):
    """13.8 degrees east stays 13.8, and 200 degrees east is written as 160 degrees west."""
    scenario, _result = _run()
    view = MissionViewWidget()
    qtbot.addWidget(view)
    target = scenario.operations.targets[0]
    for given, shown in ((13.8, 13.8), (200.0, -160.0)):
        target.longitude_deg = given
        view.targets.panel.open_target(target)
        assert view.targets.panel.longitude.value() == shown


def test_the_names_of_two_targets_side_by_side_do_not_cover_each_other(qtbot):
    """Three names that start within a few pixels are written one below the other."""
    scenario, result = _run()
    gmap = _shown(qtbot, scenario, result).ground_map
    image = QImage(400, 200, QImage.Format.Format_ARGB32)  # [px]
    boxes, chip = [], gmap._paint_chip
    gmap._paint_chip = lambda *args, **more: boxes.append(chip(*args, **more)) or boxes[-1]
    painter = QPainter(image)
    try:
        gmap._paint_target_names(painter, [("one", QPointF(10, 12)), ("two", QPointF(14, 10)), ("three", QPointF(20, 14))])
    finally:
        painter.end()
        del gmap._paint_chip
    assert len(boxes) == 3
    assert not any(a.intersects(b) for k, a in enumerate(boxes) for b in boxes[k + 1:])


def test_before_a_run_the_panel_says_what_to_do(qtbot):
    """No run, or one that is not finished: no picture times, and why."""
    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.ground_map.target_button.click()
    panel = view.targets.panel
    assert "Run the scenario" in panel.table.empty_label.text()
    panel.set_run(None, None, live=True)
    assert "when the run has finished" in panel.table.empty_label.text()


def test_the_looking_is_done_in_a_worker_and_a_newer_edit_wins(qtbot, monkeypatch):
    """Never on the window's thread; an edit of something else looks for nothing again."""
    threads = []
    extend = target_views.TargetViews.extend

    def recording(self, *args):
        threads.append(threading.get_ident())
        return extend(self, *args)

    monkeypatch.setattr(target_views.TargetViews, "extend", recording)
    scenario, result = _run()
    view = _shown(qtbot, scenario, result)
    looked = len(threads)
    assert looked and threading.get_ident() not in threads
    scenario.operations.targets[0].priority = 1  # as it was
    view.targets.set_section(scenario.operations)
    assert view.targets.is_idle() and len(threads) == looked
    for longitude in (10.0, 20.0, 30.0):
        scenario.operations.targets[0].longitude_deg = longitude
        view.targets.set_section(scenario.operations)
    qtbot.waitUntil(view.targets.is_idle, timeout=10000)
    assert view.ground_map.targets[0].longitude_deg == pytest.approx(30.0)
    view.wait_for_worker()


def test_a_live_run_s_targets_are_marked_as_it_goes(qtbot):
    """FOV-6: the views come with the frames; the Timeline gets none before the run has finished."""
    scenario, result = _run()
    view = MissionViewWidget()
    qtbot.addWidget(view)
    targets, found = view.targets, []
    targets.watch.events_changed.connect(found.append)
    targets.set_section(scenario.operations)
    scene = target_views.run_scene(scenario, result)
    targets.start_live(scenario)
    targets.set_scene(scene, first=True)
    qtbot.waitUntil(targets.is_idle, timeout=10000)
    assert len(targets.watch.views) == 2 and not any(found)
    targets.set_run(scenario, result)
    qtbot.waitUntil(targets.is_idle, timeout=10000)
    assert [event.kind for event in found[-1]] == [events.TARGET_SEEN] * 2
    assert found[-1][0].label == "place-1 in view"


def test_the_globe_has_the_same_targets(qtbot):
    """FOV-7: the C++ view marks what the map marks, at each time. The web page has no targets."""
    scenario, result = _run()
    view = _shown(qtbot, scenario, result, "both")
    wait_until_ready(qtbot, view)
    if view.native is None:
        pytest.skip("needs the C++ view (SMS_VIEW3D_LIBRARY)")
    for time_s in (1000.0, 2000.0, 3000.0, 4000.0):
        view._go_to_time(time_s)
        qtbot.waitUntil(lambda: not state(qtbot, view)["waiting"], timeout=10000)
        in_view, covered = view.ground_map._seen()
        said = {target["name"]: target for target in state(qtbot, view)["targets"]}
        assert {name for name, target in said.items() if target["inView"]} == in_view
        assert {name for name, target in said.items() if target["covered"]} == covered
    over = view.scene.crafts[0].position_km[view.slider.value()]
    view.native.do("setCamera", json.dumps((3.0 * over).tolist()))
    qtbot.waitUntil(lambda: not state(qtbot, view)["waiting"], timeout=10000)
    said = {target["name"]: target for target in state(qtbot, view)["targets"]}
    assert said["place-2"]["glyph"] and said["place-2"]["label"]
    view.toggle_actions["targets"].setChecked(False)
    qtbot.waitUntil(lambda: not state(qtbot, view)["waiting"], timeout=10000)
    assert not any(target["glyph"] for target in state(qtbot, view)["targets"])


def test_the_tooltip_over_a_target_names_it(qtbot, monkeypatch):
    """The help event on a target shows its text, elsewhere the map's own."""
    from PySide6.QtWidgets import QToolTip

    scenario, result = _run()
    view = _shown(qtbot, scenario, result)
    shown = []
    monkeypatch.setattr(QToolTip, "showText", lambda _at, text, *_rest: shown.append(text))
    gmap = view.ground_map
    at = gmap._point(gmap.map_rect(), 0.0, scenario.operations.targets[0].longitude_deg).toPoint()
    gmap.canvas.event(QHelpEvent(QEvent.Type.ToolTip, at, QPoint(0, 0)))
    assert shown[0].startswith("place-1: ")


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.on_new()
    return window


def test_add_target_puts_it_in_the_scenario_and_undo_takes_it_out(window, qtbot):
    """FOV-8: a scenario without operations gets the section and an activity
    with its camera, in one step that Undo takes back."""
    scenario, _result = _run()
    scenario.operations = None
    window.scenario_editor.from_scenario(scenario)
    qtbot.wait(700)  # [ms] the edit settles into the undo history
    targets = window.mission_view_widget.targets
    targets.ground_map.clicked.emit(48.0, 11.0, "")
    targets.panel.name_edit.setText("munich")
    targets.panel.name_edit.textEdited.emit("munich")
    targets.panel.button.click()
    section = window.scenario_editor.operations()
    assert [(t.name, t.latitude_deg, t.longitude_deg) for t in section.targets] == [("munich", 48.0, 11.0)]
    assert section.activity_types[0].equipment == "camera"
    window.scenario_editor.to_scenario()  # valid as it is
    assert targets.panel.title.text() == "munich" and not targets.panel.is_new
    targets.panel.button.click()  # Edit target
    assert window.scenario_editor.operations_editor.list_pages["targets"].add_button.isVisibleTo(
        window.scenario_editor)
    qtbot.wait(700)  # [ms]
    window.on_undo()
    assert window.scenario_editor.operations() is None and targets.panel.target is None


def test_the_timeline_shows_when_a_target_was_in_view(window, qtbot):
    """FOV-7: the run's views are events with a box of their own, words that count them, and the search finds them."""
    scenario, result = _run()
    timeline = window.event_timeline_widget
    window.mission_view_widget.targets.set_section(scenario.operations)
    window.mission_view_widget.targets.set_run(scenario, result)
    timeline.set_result(result, scenario.epoch_utc)
    qtbot.waitUntil(lambda: any(e.kind == events.TARGET_SEEN for e in timeline.events), timeout=20000)
    seen = [event for event in timeline.events if event.kind == events.TARGET_SEEN]
    assert [event.label for event in seen] == ["place-1 in view", "place-2 in view"]
    assert not timeline.kind_boxes[TARGETS_BOX].isHidden()
    assert "2 targets in view" in timeline.summary_label.text()
    timeline.kind_boxes[TARGETS_BOX].setChecked(False)
    assert not any(event.kind == events.TARGET_SEEN for event in timeline.visible_events())


def test_a_section_with_other_requests_keeps_its_names_apart():
    """A new target's name is free among the requests too."""
    scenario, _result = _run()
    section, _added = with_target(scenario, scenario.operations, new_target(scenario.operations, 1.0, 2.0))
    assert new_target(section, 1.0, 2.0).name == "target-2"
