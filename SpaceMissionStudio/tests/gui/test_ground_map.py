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
"""Results › 3D View's ground tracks, ground stations and live 2D map:
the map's geometry, its worker, Globe | Map | Both, the globe's track and
stations, a live run and the map's own window (2.12.0,
``docs/developer/windows-views-design.md`` section 3, decision "Ground
tracks, stations and the live map"). In detail:

* the map's geometry (projection, date line, visibility circle,
  terminator) against independent formulas;
* the map painted by its worker, in step with the playback, quick to
  draw on the GUI thread;
* Globe, Map or Both, remembered, with keys and View menu commands;
* the globe's ground track on by default (solid flown, dashed to come),
  each station's glyph and visibility ring, kept over a WebGL context
  loss;
* a live run drained once (``gui.live_scene.LiveScene``), extended off
  the GUI thread, drawn by the globe and the map;
* the map in its own window (``gui.breakout``, view "map")."""

import json
import math
import sys
import threading
import warnings
from pathlib import Path

import numpy as np
import pytest
from run_view import (ask_page as _js, set_camera, state as _state, wait_until_drawn,  # noqa: E402
                      wait_until_ready, with_camera)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from timing import best_of  # noqa: E402

pytestmark = pytest.mark.requires_gui

_RADIUS_M = 7000e3  # [m]
_EARTH_KM = 6378.137  # [km] for the geometry tests only
_GUI_THREAD_MS = 50.0  # [ms] CLAUDE.md "Never freeze"


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    """A home of its own (the views' settings) and no real autosave."""
    from spacemissionstudio.gui import autosave

    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")


def _run(stations: bool = True, inclination_deg: float = 0.0):
    """Template 01, one invented orbit (as tests/gui/test_mission_view.py),
    and with ``stations`` one ground station at 0 deg, 0 deg."""
    from spacemissionstudio import api
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.schema.scenario import GroundStationConfig

    scenario = api.load(api.template("01_two_body_circular_orbit"))
    if stations:
        scenario.ground_stations = [GroundStationConfig(name="equator-gs", latitude_deg=0.0, longitude_deg=0.0)]
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 5800.0, 300)
    angle = 2.0 * math.pi * t / 5800.0
    inclination = math.radians(inclination_deg)
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          np.column_stack([_RADIUS_M * np.cos(angle), _RADIUS_M * np.sin(angle) * math.cos(inclination),
                                           _RADIUS_M * np.sin(angle) * math.sin(inclination)]), units="m"))
    return scenario, result


def _view(qtbot, layout: str = "both"):
    from spacemissionstudio.gui.mission_view_widget import MissionViewWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.set_time_cursor(TimeCursor())
    view.resize(1400, 600)  # [px]
    view.set_layout(layout)
    view.show()
    qtbot.waitExposed(view)
    return view


def _drawn(qtbot, view) -> None:
    wait_until_ready(qtbot, view)
    wait_until_drawn(qtbot, view)


def _mapped(qtbot, view) -> None:
    qtbot.waitUntil(lambda: view.ground_map.image() is not None and view.ground_map.is_up_to_date(), timeout=20000)


# -- the geometry ------------------------------------------------------------------------------------------

def test_the_projection_is_equirectangular_two_to_one():
    """Longitude -180 deg at the left edge, latitude 90 deg at the top, 2 : 1; and back."""
    from spacemissionstudio.gui.ground_map_widget import from_pixels, to_pixels

    x, y = to_pixels([90.0, -90.0, 0.0, 45.0], [-180.0, 180.0, 0.0, 90.0], 2000.0, 1000.0)
    np.testing.assert_allclose(x, [0.0, 2000.0, 1000.0, 1500.0])
    np.testing.assert_allclose(y, [0.0, 1000.0, 500.0, 250.0])
    lat, lon = from_pixels(x, y, 2000.0, 1000.0)
    np.testing.assert_allclose(lat, [90.0, -90.0, 0.0, 45.0])
    np.testing.assert_allclose(lon, [-180.0, 180.0, 0.0, 90.0])


def test_a_track_is_cut_at_the_date_line_at_the_latitude_it_crosses():
    """Eastward and westward crossings end on one edge and go on from the other, at the crossing's latitude."""
    from spacemissionstudio.gui.ground_map_widget import wrap_segments

    east = wrap_segments([0.0, 1.0, 2.0, 3.0], [170.0, 179.0, -179.0, -170.0])
    assert len(east) == 2
    np.testing.assert_allclose(east[0][-1], [1.5, 180.0])  # half way between 179 and 181
    np.testing.assert_allclose(east[1][0], [1.5, -180.0])
    np.testing.assert_allclose(east[1][-1], [3.0, -170.0])
    west = wrap_segments([10.0, 12.0], [-178.0, 178.0])
    assert len(west) == 2
    np.testing.assert_allclose(west[0][-1], [11.0, -180.0])
    np.testing.assert_allclose(west[1][0], [11.0, 180.0])
    (whole,) = wrap_segments([0.0, 10.0, 20.0], [-10.0, 0.0, 10.0])
    assert whole.shape == (3, 2)
    assert wrap_segments([], []) == []


@pytest.mark.parametrize("altitude_km, elevation_deg", [(400.0, 0.0), (622.0, 10.0), (800.0, 5.0),
                                                         (20200.0, 10.0), (35786.0, 5.0)])
def test_the_visibility_angle_is_wertz_and_larson_s(altitude_km, elevation_deg):
    """lambda = acos(R/(R+h) cos eps) - eps against SMAD's other form
    (section 5.2): sin rho = R/(R+h), sin eta = sin rho cos eps,
    lambda = 90 deg - eps - eta."""
    from spacemissionstudio.gui.ground_map_widget import visibility_angle_deg

    rho = math.asin(_EARTH_KM / (_EARTH_KM + altitude_km))
    eta = math.asin(math.sin(rho) * math.cos(math.radians(elevation_deg)))
    expected = 90.0 - elevation_deg - math.degrees(eta)  # [deg]
    assert visibility_angle_deg(altitude_km, elevation_deg, _EARTH_KM) == pytest.approx(expected, abs=1e-9)


def test_no_visibility_circle_without_an_altitude():
    """No altitude, or none above the surface: no circle."""
    from spacemissionstudio.gui.ground_map_widget import visibility_angle_deg

    assert visibility_angle_deg(None, 10.0, _EARTH_KM) == 0.0
    assert visibility_angle_deg(0.0, 10.0, _EARTH_KM) == 0.0
    assert visibility_angle_deg(-5.0, 0.0, _EARTH_KM) == 0.0


def _central_angle_deg(lat1, lon1, lat2, lon2):
    """Haversine central angle [deg] (independent of small_circle's formula)."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(np.asarray(lon2) - lon1)
    h = np.sin((p2 - p1) / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return np.degrees(2.0 * np.arcsin(np.sqrt(h)))


@pytest.mark.parametrize("lat, lon, angle", [(0.0, 0.0, 20.0), (67.9, 21.1, 25.0), (-35.4, 149.0, 12.0),
                                             (10.0, 175.0, 30.0)])
def test_every_point_of_a_visibility_circle_is_the_angle_away(lat, lon, angle):
    """Each point's haversine distance from the station is the circle's angle, also over the date line."""
    from spacemissionstudio.gui.ground_map_widget import small_circle

    lats, lons = small_circle(lat, lon, angle)
    np.testing.assert_allclose(_central_angle_deg(lat, lon, lats, lons), angle, atol=1e-6)
    assert np.all(lons >= -180.0) and np.all(lons < 180.0)


@pytest.mark.parametrize("sun_lat, sun_lon", [(23.4, 0.0), (-23.4, 120.0), (5.0, -75.0), (0.0, 30.0)])
def test_the_night_side_is_bounded_by_the_terminator(sun_lat, sun_lon):
    """Each terminator point is 90 deg from the subsolar point; the closing
    pole is on the night side."""
    from spacemissionstudio.gui.ground_map_widget import night_polygon

    polygon = night_polygon(sun_lat, sun_lon)
    edge, poles = polygon[:-2], polygon[-2:]
    np.testing.assert_allclose(_central_angle_deg(sun_lat, sun_lon, edge[:, 0], edge[:, 1]), 90.0, atol=0.01)
    assert edge[0, 1] == -180.0 and edge[-1, 1] == 180.0
    assert np.all(_central_angle_deg(sun_lat, sun_lon, poles[:, 0], poles[:, 1]) >= 90.0 - 1e-6)


def test_the_track_is_split_at_the_time_shown():
    """Track points flown at a time: all of them while following a live run or without times."""
    from types import SimpleNamespace

    from spacemissionstudio.gui.ground_map_widget import _track_split

    craft = SimpleNamespace(path_times_s=np.array([0.0, 10.0, 20.0, 30.0]))
    assert _track_split(craft, 4, None) == 4  # following a live run: all flown
    assert _track_split(craft, 4, 0.0) == 1
    assert _track_split(craft, 4, 15.0) == 2
    assert _track_split(craft, 4, 30.0) == 4
    assert _track_split(SimpleNamespace(path_times_s=None), 4, 15.0) == 4


def test_the_map_style_comes_from_the_theme():
    """Spacecraft colours from the categorical palette's dark steps (drawn on
    the Earth's image), panels and text from the tokens, depicted colours
    from the palettes."""
    from spacemissionstudio.gui.theme.ground_map_style import ground_map_style
    from spacemissionstudio.gui.theme.palettes import (LINE_OF_SIGHT_COLOUR, STATION_COLOUR, STATION_OUTLINE_COLOUR,
                                                       depicted)
    from spacemissionstudio.gui.theme.tokens import tokens

    for mode in ("light", "dark"):
        style = ground_map_style(mode)
        assert style["crafts"] == depicted() and style["panel"] == tokens(mode)["bg.raised"]
        assert style["text"] == tokens(mode)["text.primary"]
        assert (style["station"], style["station_outline"], style["link"]) == (
            STATION_COLOUR, STATION_OUTLINE_COLOUR, LINE_OF_SIGHT_COLOUR)
        assert style["glyph_px"] == 14


def test_a_failed_read_of_the_earth_picture_is_logged_and_tried_again(qapp, monkeypatch, caplog, tmp_path):
    """One failed read of the Earth picture does not leave the map without
    it until a restart: the read is logged with Qt's reason, and the next
    paint reads the picture again (decision MAP-1)."""
    import logging

    from spacemissionstudio.gui import ground_map_widget
    from spacemissionstudio.gui.theme.ground_map_style import ground_map_style

    request = ground_map_widget.MapRequest(width=360, height=180, ratio=1.0, style=ground_map_style("dark"),
                                           scene=None, token=0, frame=0, split_s=None, show=frozenset({"grid"}))
    cache: dict = {}
    picture, missing = ground_map_widget.TEXTURE_2K, tmp_path / "earth_day_2k.jpg"
    monkeypatch.setattr(ground_map_widget, "TEXTURE_2K", missing)
    with caplog.at_level(logging.WARNING, logger=ground_map_widget.__name__):
        without = ground_map_widget.render_map(request, cache)
    assert str(missing) in caplog.text, caplog.text
    assert missing not in cache["textures"]
    monkeypatch.setattr(ground_map_widget, "TEXTURE_2K", picture)
    painted = ground_map_widget.render_map(request, cache)
    assert picture in cache["textures"] and not cache["textures"][picture].isNull()
    assert painted != without, "the second paint still has no Earth picture"


# -- the map in the 3D View ----------------------------------------------------------------------------------

def test_without_a_run_the_map_shows_an_empty_state(qtbot):
    """An EmptyState says what to do; the map alone makes no web view."""
    from spacemissionstudio.gui.budgets_area import EmptyState

    view = _view(qtbot, "map")
    assert isinstance(view.ground_map.stack.currentWidget(), EmptyState)
    assert view.ground_map.empty.title_label.text() == "No ground track yet"
    assert "Run a scenario" in view.ground_map.empty.text_label.text()
    assert view.globe is None  # the map alone makes no 3D view


def test_globe_map_or_both_by_the_control_and_the_keys_and_remembered(qtbot):
    """The segmented control and G, M, B switch the layout; the globe's own controls hide with it; the choice is kept."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.mission_view_widget import LAYOUTS, MissionViewWidget

    view = _view(qtbot, "globe")
    assert [b.text() for b in view.layout_buttons.values()] == [text for _key, text, _keys in LAYOUTS]
    for key, _text, keys in LAYOUTS:
        assert f"({keys})" in view.layout_buttons[key].toolTip() and view.layout_buttons[key].accessibleName()
    assert view.stack.isVisible() and not view.map_slot.isVisible()
    view.layout_buttons["map"].click()
    assert view.layout_mode() == "map" and view.map_slot.isVisible() and not view.stack.isVisible()
    assert not view.view_combo.isVisible() and not view.show_button.isVisible()  # the globe's own controls
    view.slider.setFocus()
    with warnings.catch_warnings():  # Qt's own active window, which the shortcut map checks (as test_breakout.py)
        warnings.simplefilter("ignore", DeprecationWarning)
        QApplication.setActiveWindow(view)
    qtbot.keyClick(view.slider, Qt.Key.Key_B)
    assert view.layout_mode() == "both" and view.map_slot.isVisible() and view.stack.isVisible()
    assert view.layout_buttons["both"].isChecked()
    qtbot.keyClick(view.slider, Qt.Key.Key_G)
    assert view.layout_mode() == "globe" and not view.map_slot.isVisible()
    view.set_layout("both")
    again = MissionViewWidget()
    qtbot.addWidget(again)
    assert again.layout_mode() == "both"


def test_the_map_is_painted_in_a_worker_and_follows_the_playback(qtbot, monkeypatch):
    """The worker paints the image (not the GUI thread), at the map's
    size in device pixels, 2 : 1; the frame shown is the globe's."""
    from spacemissionstudio.gui import ground_map_widget

    threads = []
    paint = ground_map_widget.render_map

    def recording(request, cache):
        threads.append(threading.get_ident())
        return paint(request, cache)

    monkeypatch.setattr(ground_map_widget, "render_map", recording)
    view = _view(qtbot)
    view.set_run(*_run())
    _drawn(qtbot, view)
    _mapped(qtbot, view)
    gmap = view.ground_map
    assert gmap.scene is view.scene and gmap.stack.currentWidget() is gmap.canvas
    assert threads and threading.get_ident() not in threads
    image, rect = gmap.image(), gmap.map_rect()
    ratio = gmap.canvas.devicePixelRatioF()
    assert image.width() == round(rect.width() * ratio) and image.height() == image.width() // 2
    view.slider.setValue(150)  # as the user drags it: playback goes on from there
    assert gmap.frame == 150
    qtbot.waitUntil(gmap.is_up_to_date, timeout=10000)
    view.toggle_play()
    qtbot.waitUntil(lambda: gmap.frame > 150, timeout=10000)
    view.pause()
    assert gmap.frame == view.slider.value()


@pytest.mark.timing
def _painted_in(image, colour: str) -> int:
    """How many pixels of ``image`` have exactly ``colour`` (``#RRGGBB``)."""
    from PySide6.QtGui import QImage

    rgb = image.convertToFormat(QImage.Format.Format_RGB888)
    rows = np.frombuffer(rgb.constBits(), np.uint8).reshape(rgb.height(), rgb.bytesPerLine())
    pixels = rows[:, :3 * rgb.width()].reshape(rgb.height(), rgb.width(), 3)
    return int((pixels == [int(colour[k:k + 2], 16) for k in (1, 3, 5)]).all(axis=2).sum())


def test_the_map_draws_the_track_in_its_own_colour_and_the_legend_shows_both(qtbot):
    """GT-1: the map's image has the ground track's colour and none of the
    orbit's; the legend shows the orbit's colour on the track's, on the
    map's dark ground, also in the light theme."""
    from spacemissionstudio.gui.theme.ground_map_style import ground_map_style

    view = _view(qtbot, "map")
    view.set_run(*_run(stations=False, inclination_deg=50.0))
    _mapped(qtbot, view)
    view.show_frame(250)  # most of the track is flown: solid
    qtbot.waitUntil(lambda: view.ground_map.frame == 250, timeout=10000)
    _mapped(qtbot, view)
    style = ground_map_style("light")
    track, orbit = style["tracks"][0], style["crafts"][0]
    image = view.ground_map.image()
    assert _painted_in(image, track) > 100 and _painted_in(image, orbit) == 0
    canvas = view.ground_map.canvas
    rect = view.ground_map.map_rect()
    legend = canvas.grab().toImage().copy(int(rect.right()) - 100, int(rect.top()), 100, 30)
    assert _painted_in(legend, orbit) > 10 and _painted_in(legend, track) > 10
    assert _painted_in(legend, style["night"]) > 100


def _run_with_camera(**camera):
    """:func:`_run` with an attitude whose -x axis looks straight down and a camera along it."""
    from spacemissionstudio.engine.results import TimeSeries

    scenario, result = _run(stations=False)
    t = np.linspace(0.0, 5800.0, 300)  # [s]
    result.add(TimeSeries(f"{scenario.spacecraft[0].name}.attitude_sigma_BN", t, ("s1", "s2", "s3"),
                          np.column_stack([0.0 * t, 0.0 * t, np.tan(math.pi * t / 5800.0 / 2.0)])))
    return with_camera(scenario, **camera), result


def _strip_only(scene, frames, width: int = 720):
    """What the worker paints of the strip alone, asked for ``frames`` in turn: (height, width) covered or not."""
    from PySide6.QtGui import QImage

    from spacemissionstudio.gui.ground_map_widget import MapRequest, render_map
    from spacemissionstudio.gui.theme.ground_map_style import ground_map_style

    def pixels(cache, show, frame):
        image = render_map(MapRequest(width=width, height=width // 2, ratio=1.0, style=ground_map_style("dark"),
                                      scene=scene, token=1, frame=frame, split_s=float(scene.times_s[frame]),
                                      show=frozenset(show)), cache).convertToFormat(QImage.Format.Format_RGB888)
        rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
        return rows[:, :3 * width].reshape(image.height(), width, 3).astype(int)

    cache: dict = {}
    for frame in frames:
        painted = pixels(cache, {"strips"}, frame)
    return np.abs(painted - pixels({}, (), frames[-1])).max(axis=2) > 8


def test_the_strip_is_the_ground_that_the_camera_covered(qtbot):
    """FOV-4: on an equatorial orbit a camera that looks straight down
    covers the band of its outline's half width on both sides of the
    equator, as far as the spacecraft has come; painted step by step it is
    the same as at once, and going back takes it away again."""
    from spacemissionstudio.engine import scene3d

    scene = scene3d.build_scene(*_run_with_camera(fov_deg=60.0))
    covered = _strip_only(scene, [100])
    half = math.degrees(math.asin(_RADIUS_M / 6378137.0 * math.sin(math.radians(30.0)))) - 30.0  # [deg]
    lon = scene.crafts[0].ground_track_deg[:101, 1]
    column = covered[:, int((lon[50] + 180.0) / 360.0 * covered.shape[1])]
    assert column.sum() / 2.0 == pytest.approx(2.0 * half, abs=1.0)  # 2 px a degree
    way = abs(np.degrees(np.unwrap(np.radians(lon))[-1]) - lon[0])
    assert covered[covered.shape[0] // 2].sum() / 2.0 == pytest.approx(way + 2.0 * half, abs=1.5)
    for frames in (range(0, 101, 7), (0, 299, 100), (99, 100)):
        steps = _strip_only(scene, [*frames, 100])
        assert (steps != covered).sum() <= 0.02 * covered.sum()


def test_a_narrow_camera_s_strip_is_a_line_on_the_map(qtbot):
    """A strip narrower than a pixel is still seen, without a gap."""
    from spacemissionstudio.engine import scene3d

    scene = scene3d.build_scene(*_run_with_camera(fov_deg=0.5))
    covered = _strip_only(scene, [299])
    way = math.degrees(abs(np.unwrap(np.radians(scene.crafts[0].ground_track_deg[:, 1]))[-1]
                           - math.radians(scene.crafts[0].ground_track_deg[0, 1])))
    columns = covered.any(axis=0)
    assert columns.sum() / 2.0 == pytest.approx(way, abs=1.5)  # 2 px a degree: all of the way, in one piece ...
    assert np.count_nonzero(np.diff(np.concatenate([columns[-1:], columns]).astype(int))) == 2  # ... round the map
    assert covered.sum(axis=0).max() <= 3


def test_the_outline_of_what_the_camera_sees_goes_with_the_spacecraft(qtbot):
    """FOV-3: around the spacecraft's marker in the ground track's colour,
    there while its switch is on and only where the run says where the
    camera looks."""
    from spacemissionstudio.gui.theme.ground_map_style import ground_map_style

    view = _view(qtbot, "map")
    view.set_run(*_run_with_camera(fov_deg=100.0))
    _mapped(qtbot, view)
    gmap = view.ground_map
    for key in ("tracks", "strips", "grid", "labels"):
        gmap.toggle_actions[key].setChecked(False)
    ink = ground_map_style("light")["tracks"][0]

    def edge(frame):
        view.show_frame(frame)
        qtbot.waitUntil(lambda: gmap.frame == frame, timeout=10000)
        _mapped(qtbot, view)
        rect, lon = gmap.map_rect(), view.scene.crafts[0].ground_track_deg[frame, 1]
        x = rect.left() + (lon + 180.0) / 360.0 * rect.width()
        return _painted_in(gmap.canvas.grab().toImage().copy(int(x) - 50, int(rect.center().y()) - 50, 100, 100), ink)

    frames = [f for f in (40, 90, 140, 190) if abs(view.scene.crafts[0].ground_track_deg[f, 1]) < 150.0]
    assert len(frames) > 1 and all(edge(frame) > 20 for frame in frames)
    gmap.toggle_actions["footprints"].setChecked(False)
    assert edge(frames[0]) == 0


def test_the_map_s_own_paint_is_quick(qtbot):
    """What the GUI thread draws (the worker's image, markers, circles,
    labels, legend) takes a few ms. Each frame is drawn three times and its
    best time counts (``timing.best_of``, decision TEST-1)."""
    from PySide6.QtGui import QImage, QPainter

    view = _view(qtbot, "map")
    view.set_run(*_run())
    qtbot.waitUntil(lambda: view.scene is not None, timeout=30000)
    _mapped(qtbot, view)
    gmap = view.ground_map
    target = QImage(gmap.canvas.size(), QImage.Format.Format_ARGB32_Premultiplied)
    took = []
    for frame in range(0, 300, 15):
        gmap.frame = frame
        painter = QPainter(target)
        took.append(1000.0 * best_of(lambda: gmap.paint_map(painter)))  # [ms] the same frame each time
        painter.end()
    assert float(np.median(took)) < 10.0 and max(took) < _GUI_THREAD_MS, took


def test_the_map_s_show_menu_is_remembered_and_repaints(qtbot):
    """Each Show item repaints the map in the worker and is kept for the next map."""
    from spacemissionstudio.gui.ground_map_widget import TOGGLES, GroundMapWidget

    view = _view(qtbot, "map")
    view.set_run(*_run())
    qtbot.waitUntil(lambda: view.scene is not None, timeout=30000)
    _mapped(qtbot, view)
    gmap = view.ground_map
    assert [a.text() for a in gmap.toggle_actions.values()] == [text for _key, text in TOGGLES]
    assert gmap.shows() == {key for key, _text in TOGGLES}  # everything on at first
    before = gmap.image()
    gmap.toggle_actions["tracks"].setChecked(False)
    qtbot.waitUntil(lambda: gmap.is_up_to_date() and gmap.image() is not before, timeout=10000)
    assert gmap.image() != before
    again = GroundMapWidget()
    qtbot.addWidget(again)
    assert not again.toggle_actions["tracks"].isChecked() and again.toggle_actions["stations"].isChecked()


def test_the_map_says_its_latitude_is_geocentric_and_credits_the_image(qtbot):
    """The geocentric-latitude note with the 0.19 deg bound, and NASA's credit in the tooltip."""
    view = _view(qtbot, "map")
    gmap = view.ground_map
    assert "geocentric latitude" in gmap.note_label.text()
    assert "0.19" in gmap.note_label.toolTip()
    assert "NASA" in gmap.canvas.toolTip() and gmap.canvas.accessibleName() == "Ground track map"


def test_the_map_s_subpoints_are_in_the_runs_earth_fixed_frame():
    """The spacecraft's and the Sun's subpoints on the map use the scene's
    Earth-fixed DCMs (the frame the run flies in), not a turn about J2000's
    z (audit 2026-12 SIM-12), so they are the 3D view's ground track."""
    from spacemissionstudio.engine import scene3d
    from spacemissionstudio.gui import ground_map_widget

    scenario, result = _run(stations=False, inclination_deg=50.0)
    scene = scene3d.build_scene(scenario, result, max_frames=50)
    assert scene.body_dcm_FN.shape == (50, 3, 3)
    for frame in (0, 20, 49):
        orientation = ground_map_widget._orientation_at(scene, frame)
        np.testing.assert_array_equal(orientation, scene.body_dcm_FN[frame])
        lat, lon = ground_map_widget.subpoint_deg(scene.crafts[0].position_km[frame], orientation)
        expected = scene3d.ground_track_deg(scene.crafts[0].position_km[frame:frame + 1],
                                            scene.body_dcm_FN[frame:frame + 1])[0]
        assert (lat, lon) == pytest.approx(tuple(expected), abs=1e-9)
    # a body-fixed point (a station) is its own subpoint
    assert ground_map_widget.subpoint_deg(np.array([0.0, 6378.0, 0.0]), 0.0) == pytest.approx((0.0, 90.0))


# -- the globe: the ground track and the stations -------------------------------------------------------------

def test_the_ground_track_is_on_by_default_flown_solid_and_to_come_dashed(qtbot):
    """On by default (Q1): solid up to the frame shown, dashed after it; the split moves with the frame.
    Its colour is not the orbit's (GT-1)."""
    from spacemissionstudio.gui.theme.mission_view_style import mission_view_style

    view = _view(qtbot, "globe")
    assert view.toggle_actions["groundTrack"].isChecked()
    view.set_run(*_run(inclination_deg=50.0))
    _drawn(qtbot, view)
    view.show_frame(100)
    wait_until_drawn(qtbot, view, 100)
    craft = _state(qtbot, view)["crafts"][0]
    style = mission_view_style("light")
    assert (craft["trackColour"].upper(), craft["colour"].upper()) == (style["tracks"][0], style["crafts"][0])
    assert craft["trackColour"] != craft["colour"]
    assert craft["track"] is True and craft["trackFuture"] is True and craft.get("trackDashed", True)
    flown, to_come = craft["trackSplit"]
    assert flown > 0 and to_come > 0
    view.show_frame(250)
    qtbot.waitUntil(lambda: _state(qtbot, view)["crafts"][0]["trackSplit"][0] > flown, timeout=10000)
    view.toggle_actions["groundTrack"].setChecked(False)
    qtbot.waitUntil(lambda: _state(qtbot, view)["crafts"][0]["track"] is False, timeout=10000)
    assert _state(qtbot, view)["crafts"][0]["trackFuture"] is False


def test_a_station_has_a_glyph_and_a_visibility_ring_stronger_in_contact(qtbot):
    """The station's glyph is 14 px at any zoom, outlined; its ring's
    radius is the visibility angle at the spacecraft's altitude; in
    contact, glyph and ring take the line-of-sight colour."""
    from spacemissionstudio.gui.ground_map_widget import visibility_angle_deg
    from spacemissionstudio.gui.theme.mission_view_style import mission_view_style
    from spacemissionstudio.gui.theme.palettes import LINE_OF_SIGHT_COLOUR, STATION_COLOUR

    view = _view(qtbot, "globe")
    view.set_run(*_run())
    _drawn(qtbot, view)
    scene = view.scene
    visible = scene.station_visible[0, 0]
    style = mission_view_style("light")
    for frame in (int(np.argmax(visible)), int(np.argmin(visible))):
        view.show_frame(frame)
        wait_until_drawn(qtbot, view, frame)
        turned = _state(qtbot, view)["rotation"]  # [rad] the station is at 0 deg, 0 deg: on the near side
        set_camera(qtbot, view, (20000.0 * math.cos(turned), 20000.0 * math.sin(turned), 0.0))
        wait_until_drawn(qtbot, view)
        state = _state(qtbot, view)
        (station,) = state["stations"]
        assert station["name"] == "equator-gs" and station["glyph"] is True
        assert station.get("size", [14, 14]) == [14, 14] and style["station_px"] == 14
        (ring,) = state["rings"]
        expected = visibility_angle_deg(float(scene.crafts[0].altitude_km[frame]),
                                        scene.station_min_elevation_deg[0], scene.body_radius_km)
        assert ring["visible"] is True and ring["lambda"] == pytest.approx(expected, abs=0.02)
        contact = bool(visible[frame])
        assert station["contact"] is contact
        assert ring["colour"].upper() == (LINE_OF_SIGHT_COLOUR if contact else STATION_COLOUR)
        assert ring["opacity"] == (style["ring_contact_opacity"] if contact else style["ring_opacity"])
    view.toggle_actions["stations"].setChecked(False)
    qtbot.waitUntil(lambda: _state(qtbot, view)["rings"][0]["visible"] is False, timeout=10000)
    assert _state(qtbot, view)["stations"][0]["glyph"] is False


@pytest.mark.parametrize("latitude_deg", [0.0, 35.0, -60.0])
def test_a_station_is_seen_from_close_above_and_not_from_behind_the_earth(qtbot, latitude_deg):
    """LBL-1: away from the equator the ground is up to 21 km below a sphere of the equator's radius. A camera
    600 km above the station sees it all the same; one beyond its horizon does not."""
    view = _view(qtbot, "globe")
    scenario, result = _run()
    scenario.ground_stations[0].latitude_deg = latitude_deg
    view.set_run(scenario, result)
    _drawn(qtbot, view)
    turned, latitude = _state(qtbot, view)["rotation"], math.radians(latitude_deg)  # [rad]
    away = math.acos(_EARTH_KM / 7000.0) + math.radians(3.0)  # [rad] a little beyond the horizon at 7000 km

    def glyph(east: float) -> bool:  # [rad] the camera so far east of the station, on its great circle
        up = np.array([math.cos(latitude) * math.cos(turned), math.cos(latitude) * math.sin(turned), math.sin(latitude)])
        side = np.array([-math.sin(turned), math.cos(turned), 0.0])
        set_camera(qtbot, view, 7000.0 * (math.cos(east) * up + math.sin(east) * side))
        wait_until_drawn(qtbot, view)
        return _state(qtbot, view)["stations"][0]["glyph"]

    assert glyph(0.0) is True and glyph(math.radians(3.0)) is True
    assert glyph(away) is False and glyph(math.pi) is False


def _try_js(qtbot, view, code: str) -> str:
    """Run a test's own JavaScript: "ok", or its error's text."""
    return _js(qtbot, view, "(function () { try { " + code + " return 'ok'; } "
                            "catch (e) { return String(e && e.stack || e); } })()")


@pytest.mark.web_3d
def test_tracks_and_rings_survive_a_lost_webgl_context(qtbot):
    """MV.recover makes a new renderer for the same scene: the track lines
    and the station rings are the same objects, still drawn."""
    view = _view(qtbot, "globe")
    view.set_run(*_run())
    _drawn(qtbot, view)
    # A live context first, and recoveries counted from here: Windows CI's GPU process loses and restores
    # contexts by itself (test_breakout.py's _lose_context).
    qtbot.waitUntil(lambda: _js(qtbot, view, "Boolean(MV.renderer) && !MV.contextLost && "
                                             "!MV.renderer.getContext().isContextLost()") is True, timeout=10000)
    before = _js(qtbot, view, "MV.recoveries")
    # The test's own steps return "ok" or their error, never an error of the page (test_breakout.py's _try_js).
    assert _try_js(qtbot, view, "window.KEEP = [MV.crafts[0].track, MV.crafts[0].trackFuture, MV.rings[0].line]; "
                                "window.LOSE = MV.renderer.getContext().getExtension('WEBGL_lose_context'); "
                                "LOSE.loseContext();") == "ok"
    qtbot.waitUntil(lambda: _js(qtbot, view, "MV.contextLost") is True, timeout=10000)
    assert _try_js(qtbot, view, "LOSE.restoreContext();") == "ok"
    qtbot.waitUntil(lambda: _js(qtbot, view, "MV.recoveries") == before + 1, timeout=10000)
    assert _js(qtbot, view, "MV.crafts[0].track === KEEP[0] && MV.crafts[0].trackFuture === KEEP[1] "
                            "&& MV.rings[0].line === KEEP[2] && MV.earthGroup.children.includes(KEEP[2])") is True
    view.show_frame(10)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frame"] == 10, timeout=10000)
    state = _state(qtbot, view)
    assert state["crafts"][0]["track"] is True and state["rings"][0]["visible"] is True


# -- a live run ------------------------------------------------------------------------------------------------

def _feed_samples(feed, start: int, stop: int, period_s: float = 5800.0, step_s: float = 20.0) -> None:
    for n in range(start, stop):
        t = n * step_s  # [s]
        angle = 2.0 * math.pi * t / period_s  # [rad]
        speed = 2.0 * math.pi * _RADIUS_M / period_s  # [m/s]
        feed.push(t, [(_RADIUS_M * math.cos(angle), _RADIUS_M * math.sin(angle), 0.0)],
                  [(-speed * math.sin(angle), speed * math.cos(angle), 0.0)], [(0.0, 0.0, math.tan(angle / 4.0))])


def _live(qtbot, layout: str = "both"):
    from spacemissionstudio import api
    from spacemissionstudio.engine.live_view import LiveFeed
    from spacemissionstudio.schema.scenario import GroundStationConfig

    scenario = api.load(api.template("01_two_body_circular_orbit"))
    scenario.ground_stations = [GroundStationConfig(name="equator-gs", latitude_deg=0.0, longitude_deg=0.0)]
    feed = LiveFeed(duration_s=5800.0)
    feed.start([scenario.spacecraft[0].name], [True], _RADIUS_M)
    feed.interval_used_s = 20.0  # [s]
    view = _view(qtbot, layout)
    view.start_live(scenario, feed)
    assert view.ground_map.empty.title_label.text() == "Waiting for the run's first state..."
    return view, feed


def test_a_live_run_is_drained_once_extended_off_the_gui_thread_and_drawn_twice(qtbot, monkeypatch):
    """LiveScene is the feed's one consumer; extend_scene runs in its
    worker; the globe's page and the map get the same frames."""
    from spacemissionstudio.engine import scene3d

    threads = []
    extend = scene3d.extend_scene

    def recording(*args, **kwargs):
        threads.append(threading.get_ident())
        return extend(*args, **kwargs)

    monkeypatch.setattr(scene3d, "extend_scene", recording)
    view, feed = _live(qtbot)
    _feed_samples(feed, 0, 30)
    _drawn(qtbot, view)
    _feed_samples(feed, 30, 150)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 150, timeout=20000)
    assert not feed.pending()  # all of it drained, by the one consumer
    assert threads and threading.get_ident() not in threads
    gmap = view.ground_map
    assert gmap.scene is view.scene and view.live_scene.scene is view.scene
    assert len(view.scene.crafts[0].ground_track_deg) == 150 and len(view.scene.crafts[0].path_times_s) == 150
    assert gmap.frame == 149 and gmap.live and gmap.following and gmap.live_label.isVisibleTo(gmap)
    _mapped(qtbot, view)
    assert _state(qtbot, view)["trackPoints"] == [150]
    if view.web_view is not None:
        np.testing.assert_allclose(json.loads(_js(qtbot, view, "JSON.stringify(MV.data.crafts[0].tt)")),
                                   np.arange(150) * 20.0)
    view.slider.setValue(20)  # scrubbed back: the map follows, without LIVE
    assert gmap.frame == 20 and not gmap.following and not gmap.live_label.isVisibleTo(gmap)
    view.go_live()
    assert gmap.frame == 149 and gmap.following


def test_a_live_run_shown_on_the_map_only_needs_no_web_view(qtbot):
    """A live run on the map alone makes no web view; the globe shown later gets the frames so far."""
    view, feed = _live(qtbot, "map")
    _feed_samples(feed, 0, 60)
    qtbot.waitUntil(lambda: view.scene is not None and len(view.scene.times_s) == 60, timeout=20000)
    _mapped(qtbot, view)
    assert view.globe is None and view.ground_map.frame == 59
    view.set_layout("globe")  # the globe made now, with the frames so far
    _drawn(qtbot, view)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 60, timeout=20000)


def test_the_live_scene_extends_a_copy_and_leaves_the_shown_scene_whole():
    """live_frames on a snapshot leaves the scene the GUI thread holds as it was."""
    from spacemissionstudio import api
    from spacemissionstudio.engine import scene3d
    from spacemissionstudio.engine.live_view import LiveFeed
    from spacemissionstudio.gui.live_scene import live_batch, snapshot
    from spacemissionstudio.gui.mission_view_widget import live_frames, live_scene

    scenario = api.load(api.template("01_two_body_circular_orbit"))
    feed = LiveFeed(duration_s=5800.0)
    feed.start([scenario.spacecraft[0].name], [True], _RADIUS_M)
    feed.interval_used_s = 20.0  # [s]
    _feed_samples(feed, 0, 10)
    scene = live_scene(scenario, feed, feed.drain(live_batch(feed)))
    _feed_samples(feed, 10, 25)
    grown = live_frames(snapshot(scene), feed, feed.drain(live_batch(feed)))
    assert len(scene.times_s) == 10 and len(scene.crafts[0].path_km) == 10
    assert len(scene.crafts[0].ground_track_deg) == 10 and scene.station_visible.shape[-1] == 10
    assert len(grown.times_s) == 25 and len(grown.crafts[0].ground_track_deg) == 25
    np.testing.assert_allclose(grown.crafts[0].path_times_s, np.arange(25) * 20.0)
    assert isinstance(grown, scene3d.Scene) and grown is not scene


# -- the map in its own window ------------------------------------------------------------------------------------

@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.resize(1280, 720)  # [px]
    w.show()
    qtbot.waitExposed(w)
    w.on_new()
    return w


def test_the_view_menu_and_the_palette_switch_globe_map_and_both(window):
    """View > 3D View and the palette have Show globe, Show map and Show globe and map."""
    view = window.mission_view_widget
    menu = window.menus["3D View"]
    assert menu.menuAction() in window.menus["View"].actions()
    assert [a.text() for a in menu.actions()] == ["Show globe", "Show map", "Show globe and map"]
    labels = {entry.label for entry in window.palette_entries()}
    assert {"3D View > Show globe", "3D View > Show map", "3D View > Show globe and map"} <= labels
    window.commands.action("view.3d_view.map").trigger()
    assert view.layout_mode() == "map" and window.shell.current_area() == "results"
    window.commands.action("view.3d_view.both").trigger()
    assert view.layout_mode() == "both"


def test_the_map_opens_in_its_own_window_and_comes_back_beside_the_globe(window, qtbot):
    """The map in its own window has Play and the time, follows the playback, and comes back beside the globe."""
    from spacemissionstudio.gui.breakout import BreakoutButton

    view, gmap = window.mission_view_widget, window.mission_view_widget.ground_map
    view.set_layout("globe")
    view.set_run(*_run())
    window.show_view(view)
    qtbot.waitUntil(lambda: view.scene is not None, timeout=30000)
    (button,) = [b for b in gmap.findChildren(BreakoutButton) if b.view_id == "map"]
    assert button.accessibleName() == "Open in own window: Map"
    window.breakouts.detach("map")
    assert gmap.isWindow() and gmap.isVisible() and window.breakouts.is_detached("map")
    assert gmap.play_button.isVisibleTo(gmap) and gmap.time_label.isVisibleTo(gmap)  # its own playback
    assert gmap.time_label.text() == view.time_label.text()
    _mapped(qtbot, view)
    view.show_frame(42)
    assert gmap.frame == 42
    gmap.play_button.click()
    assert view.is_playing()
    view.pause()
    window.breakouts.attach("map")
    assert not gmap.isWindow() and view.map_slot.isAncestorOf(gmap)
    assert view.layout_mode() == "both" and gmap.isVisible()  # brought back where it can be seen
    assert not gmap.play_button.isVisibleTo(gmap)
