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

"""Results › 3D View (``gui.mission_view_widget``): the run drawn by the
app's own three.js page, played back, kept in step with the shared time
cursor, followed at true size, seen from the Earth's frame and from an
instrument; empty until there is a run. The page is tested by its state
(``MV.state()``), not by its pixels."""

import json
import math
import re
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from run_view import ask_page as _js, set_camera, state as _state, wait_until_drawn, wait_until_ready

pytestmark = pytest.mark.requires_gui

_RADIUS_M = 7000e3  # [m]


def _run(stations: bool = False):
    from spacemissionstudio import api
    from spacemissionstudio.engine.results import ResultSet, TimeSeries
    from spacemissionstudio.schema.scenario import GroundStationConfig

    scenario = api.load(api.template("01_two_body_circular_orbit"))
    scenario.spacecraft[0].model = None  # drawn as the 1 m cube, whose size and colour these tests use
    if stations:
        scenario.ground_stations = [GroundStationConfig(name="equator-gs", latitude_deg=0.0, longitude_deg=0.0)]
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 5800.0, 300)
    angle = 2.0 * math.pi * t / 5800.0
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          np.column_stack([_RADIUS_M * np.cos(angle), _RADIUS_M * np.sin(angle), 0 * t]), units="m"))
    result.add(TimeSeries(f"{name}.attitude_sigma_BN", t, ("s1", "s2", "s3"),
                          np.column_stack([0 * t, 0 * t, np.tan(angle / 4.0)])))
    return scenario, result


def _open(qtbot, run):
    from spacemissionstudio.gui.mission_view_widget import MissionViewWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    view = MissionViewWidget()
    qtbot.addWidget(view)
    cursor = TimeCursor()
    view.set_time_cursor(cursor)
    view.resize(900, 600)
    view.show()
    view.set_run(*run)
    wait_until_ready(qtbot, view)
    if view.web_view is not None:
        assert _js(qtbot, view, "JSON.stringify(MV_ERRORS)") == "[]"
    return view, cursor


@pytest.fixture
def shown(qtbot):
    """The view with a run, shown, its scene built and drawn."""
    return _open(qtbot, _run())


def test_without_a_run_the_view_says_what_to_do(qtbot):
    """No run: an empty state with what to do, nothing to draw in yet, and the
    controls off; a run without its scenario leaves it empty."""
    from spacemissionstudio.gui.mission_view_widget import MissionViewWidget

    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.show()
    assert "Run a scenario" in view.empty.text() and view.globe is None
    assert not view.play_button.isEnabled() and not view.slider.isEnabled()
    assert not view.show_button.isEnabled()
    view.set_run(None, None)
    assert view.stack.currentWidget() is view.empty


def test_the_control_bar_wraps_instead_of_widening_the_results(shown, qtbot, app_look):
    """With a run shown, the bar's least width is its wider group's, not
    both groups side by side (1054 px, which made every Results page scroll
    sideways with the Inspector open, visual sweep VS-01). Narrow, the view
    group goes under the playback group and no control is cut; wide, they
    share one row. The camera choice says "Camera" before a run (VS-06) and
    selects the first view once the run is shown."""
    view, _cursor = shown
    bar = view.controls_bar
    assert view.minimumSizeHint().width() <= 700
    assert view.view_combo.currentIndex() == 0 and view.view_combo.placeholderText() == "Camera"
    view.resize(bar.minimumSizeHint().width() + 20, 600)
    qtbot.waitUntil(lambda: bar.stacked())
    for control in (view.play_button, view.speed_combo, view.view_combo, view.show_button):
        assert control.width() >= control.minimumSizeHint().width(), control.objectName()
    view.resize(1600, 600)
    qtbot.waitUntil(lambda: not bar.stacked())


def test_the_run_is_drawn_with_all_that_it_shows(shown, qtbot):
    """The Earth (textured, turning, with its atmosphere), the stars, the
    Moon, the spacecraft with its path, trail, body axes and arrows; the
    slider spans the run; the speed plays it in about 30 s; the spacecraft
    is enlarged, and the note says by how much."""
    view, _cursor = shown
    state = _state(qtbot, view)
    assert state["ready"] and state["frames"] == 300 and state["view"] == {"mode": "orbit"}
    (craft,) = state["crafts"]
    assert craft["path"] and craft["trail"] and craft["axes"] and craft["headings"] and craft["scale"] > 1.0
    assert state["moon"] is not None
    assert view.slider.maximum() == len(view.scene.times_s) - 1 == 299
    assert view.speed_combo.currentData() == 300  # 5800 s / 30 s: 5 min/s
    assert "larger than they are" in view.scale_note.text()
    assert [view.view_combo.itemText(i) for i in range(3)] == [
        "Whole orbit", f"Follow {view.scene.crafts[0].name}", "Earth-fixed"]


@pytest.mark.web_3d
def test_the_page_is_the_app_s_own_file(shown, qtbot):
    """The page and its three.js are the package's own files, and WebGL 2
    draws them."""
    from spacemissionstudio.gui.mission_view_widget import PAGE

    view, _cursor = shown
    assert _state(qtbot, view)["gl2"] is True
    assert view.web_view.url().isLocalFile() and Path(view.web_view.url().toLocalFile()) == PAGE


@pytest.mark.web_3d
def test_without_webgl_the_view_says_so_and_keeps_working(shown, qtbot):
    """A computer where WebGL cannot start (no graphics driver and no
    software fallback): the page says so in the view instead of failing
    on every frame, and playback and the views still work."""
    view, _cursor = shown
    _js(qtbot, view, "MV.createRenderer = function () { throw new Error('no WebGL'); };"
                     "MV.makeRenderer(); MV.setView({mode: 'follow', craft: 0}); MV.setFrame(10); MV.dirty = true; true")
    qtbot.wait(200)
    state = _state(qtbot, view)
    assert state["webgl"] is False and state["gl2"] is False and state["frame"] == 10
    assert "could not start WebGL" in _js(qtbot, view, "document.getElementById('view').textContent")
    assert _js(qtbot, view, "JSON.stringify(MV_ERRORS)") == "[]"


def test_the_earth_and_star_textures_are_loaded(shown, qtbot):
    """NASA's Blue Marble on the Earth and the star map on the sky, from
    the package (4096 x 2048 each in full quality)."""
    view, _cursor = shown
    view._send_quality(reduced=False)
    qtbot.waitUntil(lambda: _state(qtbot, view)["earthTexture"] == [4096, 2048]
                    and _state(qtbot, view)["starsTexture"] == [4096, 2048], timeout=30000)
    state = _state(qtbot, view)
    assert state["stars"] is True and state["atmosphere"] is True and state["quality"] == "full"


def test_playback_moves_the_frame_and_pausing_moves_the_cursor(shown, qtbot):
    """Play advances the frames (the slider and the page follow); Pause
    puts the shared time cursor at the time shown."""
    view, cursor = shown
    view.toggle_play()
    assert view.is_playing() and view.play_button.text() == "Pause"
    qtbot.waitUntil(lambda: view.slider.value() > 5, timeout=10000)
    view.toggle_play()
    assert not view.is_playing()
    frame = view.slider.value()
    assert cursor.time_s == pytest.approx(view.scene.times_s[frame])
    wait_until_drawn(qtbot, view, frame)


def test_the_time_cursor_moves_the_view(shown, qtbot):
    """A time picked elsewhere (a plot, the Timeline) is shown here."""
    view, cursor = shown
    cursor.set_time(2900.0)
    expected = int(np.argmin(np.abs(view.scene.times_s - 2900.0)))
    assert view.slider.value() == expected
    assert "T+00:48:20" in view.time_label.text() or "T+00:48:" in view.time_label.text()
    wait_until_drawn(qtbot, view, expected)


def test_a_time_picked_before_the_view_is_built_is_shown_first(qtbot):
    """A click in the Timeline, then the first visit of the 3D view: the
    view opens at the picked time, not at the start of the run."""
    from spacemissionstudio.gui.mission_view_widget import MissionViewWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    view = MissionViewWidget()
    qtbot.addWidget(view)
    cursor = TimeCursor()
    view.set_time_cursor(cursor)
    cursor.set_time(2900.0)  # [s]
    view.resize(900, 600)
    view.show()
    view.set_run(*_run())
    wait_until_ready(qtbot, view)
    expected = int(np.argmin(np.abs(view.scene.times_s - 2900.0)))
    assert view.slider.value() == expected
    assert "T+00:48:" in view.time_label.text()
    wait_until_drawn(qtbot, view, expected)
    assert cursor.time_s == 2900.0  # opening a view moves nothing


def test_the_overlay_shows_the_time_in_iso_8601_utc(shown, qtbot):
    """The overlay's first line is the frame's UTC time, ISO 8601 with Z,
    the same as the controls'; then the elapsed time and the speed."""
    view, _cursor = shown
    view.show_frame(150)
    wait_until_drawn(qtbot, view, 150)
    qtbot.waitUntil(lambda: _state(qtbot, view)["hud"].count("\n") >= 1, timeout=10000)
    hud = _state(qtbot, view)["hud"]
    first, second = hud.split("\n")[:2]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", first)
    epoch = datetime.fromisoformat(view.scene.epoch_utc.replace("Z", ""))
    assert first == (epoch + timedelta(seconds=float(np.round(view.scene.times_s[150], 3)))).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    assert first in view.time_label.text()
    assert second.startswith("T+") and "5 min/s" in second


def test_following_a_spacecraft_shows_it_at_true_size_with_its_axes(shown, qtbot):
    """Follow: the spacecraft at the origin (the floating origin: it stays
    there, whatever its distance from the Earth), true size, its body axes
    from the run's attitude, the overlay with its altitude and speed
    (without the orbit's values, which have both)."""
    view, _cursor = shown
    view.toggle_actions["orbitValues"].setChecked(False)
    view.show_frame(150)  # half an orbit: B turned 180 degrees about z
    view.view_combo.setCurrentIndex(1)
    assert "True size" in view.scale_note.text()
    qtbot.waitUntil(lambda: _state(qtbot, view)["view"].get("mode") == "follow", timeout=10000)
    now = _state(qtbot, view)
    (craft,) = now["crafts"]
    assert craft["scale"] == 1 and craft["axes"] is True
    assert np.linalg.norm(craft["world"]) < 1e-9  # [km] drawn at the origin
    np.testing.assert_allclose(now["origin"], view.scene.crafts[0].position_km[150], atol=1e-4)
    np.testing.assert_allclose(craft["xAxis"][:2], [-1.0, 0.0], atol=0.05)  # x_B in N, half an orbit on: -x_N
    for frame in (0, 75, 299):  # the origin moves with it
        view.show_frame(frame)
        wait_until_drawn(qtbot, view, frame)
        state = _state(qtbot, view)
        assert np.linalg.norm(state["crafts"][0]["world"]) < 1e-9
        assert np.linalg.norm(state["origin"]) == pytest.approx(_RADIUS_M / 1000.0, rel=1e-3)
    assert re.search(r"altitude \d+\.\d km  speed 7\.\d{3} km/s", _state(qtbot, view)["hud"])


def test_the_earth_fixed_view_turns_with_the_earth(shown, qtbot):
    """Earth-fixed: from one frame to another the camera turns about z by
    the Earth's rotation between them."""
    view, _cursor = shown
    view.view_combo.setCurrentIndex(2)
    qtbot.waitUntil(lambda: _state(qtbot, view)["view"] == {"mode": "earth"}, timeout=10000)
    before = _state(qtbot, view)
    view.show_frame(100)
    wait_until_drawn(qtbot, view, 100)
    after = _state(qtbot, view)
    turned = math.atan2(*after["camera"][1::-1]) - math.atan2(*before["camera"][1::-1])
    expected = after["rotation"] - before["rotation"]
    assert math.remainder(turned - expected, 2.0 * math.pi) == pytest.approx(0.0, abs=1e-6)
    assert expected != pytest.approx(0.0)
    assert after["camera"][2] == pytest.approx(before["camera"][2])


def test_the_instrument_view_looks_along_a_body_axis(shown, qtbot):
    """From the spacecraft along +x_B: the camera just outside the model on
    its x_B axis (the 1 m cube's face 0.5 m from B, plus 2 % of its size),
    near the origin (the spacecraft), looking along x_B in N, with the
    view's 60 degree field."""
    view, _cursor = shown
    index = view.view_combo.findText(f"From {view.scene.crafts[0].name} along +x_B")
    view.show_frame(75)  # a quarter orbit: x_B is +y_N
    view.view_combo.setCurrentIndex(index)
    qtbot.waitUntil(lambda: _state(qtbot, view)["view"].get("mode") == "instrument", timeout=10000)
    wait_until_drawn(qtbot, view)
    state = _state(qtbot, view)
    np.testing.assert_allclose(state["camera"], [0.0, 0.00052, 0.0], atol=1e-5)  # [km] frame 75 is 0.3 deg past a quarter
    assert state["fov"] == 60
    np.testing.assert_allclose(state["cameraLooks"], [0.0, 1.0, 0.0], atol=0.03)


def test_an_instrument_view_takes_the_instrument_s_field_of_view(qtbot):
    """Template 32's star tracker: a view from it, with its 20 degree field
    of view, its own cone hidden; the other cones (the antenna's, the
    thruster's plume) drawn."""
    from spacemissionstudio import api
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    scenario = api.load(api.template("32_smallsat_design_checks"))
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 600.0, 61)
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          np.column_stack([_RADIUS_M + 0 * t, 7.5e3 * t, 0 * t]), units="m"))
    view, _cursor = _open(qtbot, (scenario, result))
    index = view.view_combo.findText(f"From {name}: st-1 (20° field of view)")
    assert index > 0
    assert len(_state(qtbot, view)["crafts"][0]["cones"]) == 3  # star tracker, antenna, plume
    view.view_combo.setCurrentIndex(index)
    qtbot.waitUntil(lambda: _state(qtbot, view)["view"].get("mode") == "instrument", timeout=10000)
    state = _state(qtbot, view)
    assert state["fov"] == 20
    assert state["crafts"][0]["cones"].count(False) == 1 and "st-1" in view.scale_note.text()


def test_a_driven_solar_array_turns_with_its_recorded_drive(qtbot):
    """Decision SAD-11, template 51: the page turns each wing's triangles
    to the frame's recorded drive angle (wing-2 also tipped by its
    elevation, but not its boom), as engine.scene3d.turned_vertices does;
    the bus stays."""
    from spacemissionstudio import api
    from spacemissionstudio.engine import scene3d
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    scenario = api.load(api.template("51_sun_tracking_solar_arrays"))
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 600.0, 61)
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          np.column_stack([_RADIUS_M + 0 * t, 7.5e3 * t, 0 * t]), units="m"))
    for array, rate in (("wing-1", 0.15), ("wing-2", -0.05)):
        result.add(TimeSeries(f"{name}.solar_array.{array}.drive_angle", t, ("drive_angle",),
                              np.radians(rate * t), units="rad"))
    result.add(TimeSeries(f"{name}.solar_array.wing-2.drive_elevation", t, ("drive_elevation",),
                          np.radians(0.03 * t), units="rad"))
    view, cursor = _open(qtbot, (scenario, result))
    cursor.set_time(600.0)
    wait_until_drawn(qtbot, view, 60)
    qtbot.waitUntil(lambda: _state(qtbot, view)["crafts"][0]["turned"] == ["90 0", "-30 18", "-30 0"], timeout=10000)
    craft = view.scene.crafts[0]
    expected, _normals = scene3d.turned_vertices(craft, 60)
    if view.web_view is not None:  # the C++ view turns the wing as it draws (cpp/tests/test_native_view3d.py)
        drawn = np.array(json.loads(_js(qtbot, view, "JSON.stringify(Array.from("
                                                     "MV.crafts[0].mesh.geometry.getAttribute('position').array))")))
        np.testing.assert_allclose(drawn.reshape(-1, 3), expected, atol=2e-8)  # [km] page rounding, float32
    built, _ = scene3d.mesh_normals(craft.vertices_km, craft.triangles)
    wing = np.repeat(craft.part_of_triangle, 3) == craft.part_names.index("wing-1")
    assert np.abs(expected[wing] - built[wing]).max() > 1e-4  # [km] the wing has turned


@pytest.mark.parametrize("kept, reference", [("eme2000", "scenario"), ("rtn", "rtn"), ("lvlh", "lvlh")])
def test_the_attitudes_reference_of_an_earlier_version_is_kept(qtbot, kept, reference):
    """An orbit frame chosen in an earlier version stays; EME2000 was only
    the first choice then, so it becomes what suits the scenario (VAL-10)."""
    from spacemissionstudio.gui.mission_view_widget import MissionViewWidget, _settings

    _settings().setValue("mission_view/attitude_reference", kept)
    view = MissionViewWidget()
    qtbot.addWidget(view)
    assert view.values_menu.reference() == reference


def test_the_values_entries_follow_the_switches_and_the_view(shown, monkeypatch):
    """Show › Values of, Attitude relative to and Copy values work in the
    app's own view with a switch on; V turns both switches off, and on
    again; the attitude's reference and Every value are remembered. The web
    page has no values: all of it is off there, and says why."""
    from spacemissionstudio.gui import native_view3d
    from spacemissionstudio.gui.mission_view_values import VALUE_TOGGLES
    from spacemissionstudio.gui.mission_view_widget import MissionViewWidget

    view, _cursor = shown
    menu, switches = view.values_menu, [view.toggle_actions[key] for key in VALUE_TOGGLES]
    entries = (menu.reference_menu, menu.copy_action, menu.details_action)
    monkeypatch.setattr(native_view3d, "library", lambda: None)
    menu.update_enabled()
    assert not any(a.isEnabled() for a in (*switches, menu.craft_menu, *entries))
    assert "web page" in switches[0].toolTip()
    menu.switch()
    assert all(a.isChecked() for a in switches)  # V does nothing there
    monkeypatch.setattr(native_view3d, "library", object)
    menu.update_enabled()
    assert all(a.isEnabled() for a in (*switches, *entries))
    assert not menu.craft_menu.isEnabled()  # one spacecraft: nothing to choose
    menu.switch_action.trigger()
    menu.update_enabled()
    assert not any(a.isChecked() for a in switches) and not menu.copy_action.isEnabled()
    menu.switch_action.trigger()
    assert all(a.isChecked() for a in switches)
    assert menu.reference() == "scenario"
    menu.reference_group.actions()[2].trigger()
    menu.details_action.trigger()
    assert menu.details == {"orbitDetails": True, "attitudeDetails": True, "systemsDetails": True}
    again = MissionViewWidget().values_menu
    assert again.reference() == "rtn" and again.details_action.isChecked()


def test_the_values_are_of_the_followed_spacecraft_or_the_chosen_one(shown):
    """A spacecraft that is followed gives the values; another one can be
    chosen after that, and stays chosen when the scene is shown again."""
    view, _cursor = shown
    menu = view.values_menu
    menu.set_crafts(["a", "b", "c"])
    assert menu.craft() == 0
    menu.follow(2)
    menu.follow(None)  # Whole orbit: the last one
    assert menu.craft() == 2 and json.loads(menu.choice()) == {"craft": 2, "reference": "scenario"}
    menu.craft_group.actions()[1].trigger()
    menu.set_crafts(["b", "c"])
    assert menu.craft() == 0 and menu.craft_group.checkedAction().text() == "b"
    menu.set_crafts(["x", "y"])
    assert menu.craft_group.checkedAction().text() == "x"


def test_copied_values_are_lines_for_a_spreadsheet(shown):
    """Tab-separated name, value and unit, under the spacecraft, the time
    and where the numbers come from; a sheet without a value is left out."""
    from spacemissionstudio.gui.mission_view_values import copy, values_text

    view, _cursor = shown
    values = {"craft": "sat-1", "sheets": [
        {"title": "Osculating orbit", "frame": "Earth, EME2000",
         "rows": [["sat-1", "", ""], ["Altitude", "622.000", "km"], ["Eccentricity", "0.000100", ""]]},
        {"title": "Attitude", "frame": "body from EME2000", "rows": [["No attitude in this run", "", ""]]}]}
    lines = values_text(values, "T+00:10:00", view._shown_scenario).splitlines()
    assert lines[:2] == ["Spacecraft\tsat-1", "Time\tT+00:10:00"]
    assert any(line.startswith("# Scenario SHA-256") for line in lines)
    assert lines[-3:] == ["Osculating orbit\tEarth, EME2000", "Altitude\t622.000\tkm", "Eccentricity\t0.000100"]
    assert copy(None, "") is False and copy({"craft": "sat-1", "sheets": []}, "") is False


def test_the_show_menu_switches_what_is_drawn_and_remembers_it(shown, qtbot):
    """Each item of Show hides its part of the scene in the page, and is
    remembered for the next view."""
    from spacemissionstudio.gui.mission_view_widget import TOGGLES, MissionViewWidget

    view, _cursor = shown
    assert [action.text() for action in view.toggle_actions.values()] == [text for _key, text in TOGGLES]
    assert view.toggle_actions["groundTrack"].isChecked()  # on by default since 2.12.0 (Q1)
    for key in ("paths", "trails", "axes", "headings", "stars", "labels"):
        view.toggle_actions[key].setChecked(False)
    view.toggle_actions["groundTrack"].setChecked(True)
    qtbot.waitUntil(lambda: _state(qtbot, view)["toggles"]["groundTrack"] is True, timeout=10000)
    wait_until_drawn(qtbot, view)
    state = _state(qtbot, view)
    craft = state["crafts"][0]
    assert not (craft["path"] or craft["trail"] or craft["axes"] or craft["headings"]) and craft["track"] is True
    assert state["stars"] is False and state["labels"] == []
    again = MissionViewWidget()
    qtbot.addWidget(again)
    assert not again.toggle_actions["paths"].isChecked() and again.toggle_actions["groundTrack"].isChecked()
    assert again.toggle_actions["cones"].isChecked()


def test_the_sun_sensors_cones_are_hidden_until_they_are_switched_on(qtbot):
    """Template 07 has six coarse Sun sensors, whose 110 degree cones hide
    the spacecraft: none is drawn at first, although the other fields of view
    are on; "Sun sensor fields of view" shows them (decision VAL-8)."""
    from spacemissionstudio import api
    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    scenario = api.load(api.template("07_attitude_pointing_with_adcs_hardware"))
    t = np.linspace(0.0, 600.0, 61)  # [s]
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{scenario.spacecraft[0].name}.position_N", t, ("x", "y", "z"),
                          np.column_stack([_RADIUS_M + 0 * t, 7.5e3 * t, 0 * t]), units="m"))
    view, _cursor = _open(qtbot, (scenario, result))
    switch = view.toggle_actions["sunSensors"]
    assert not switch.isChecked() and view.toggle_actions["cones"].isChecked()
    qtbot.waitUntil(lambda: _state(qtbot, view)["toggles"]["sunSensors"] is False, timeout=10000)
    wait_until_drawn(qtbot, view)
    assert _state(qtbot, view)["crafts"][0]["cones"] == [False] * 6
    switch.setChecked(True)
    qtbot.waitUntil(lambda: all(_state(qtbot, view)["crafts"][0]["cones"]), timeout=10000)


def test_a_station_s_line_of_sight_follows_its_elevation(qtbot):
    """A station at 0 deg, 0 deg: its line to the spacecraft is drawn on
    exactly the frames where the spacecraft is above its minimum elevation
    (``scene.station_visible``), and not on the others."""
    view, _cursor = _open(qtbot, _run(stations=True))
    visible = view.scene.station_visible[0, 0]
    assert visible.any() and not visible.all()
    for frame in (int(np.argmax(visible)), int(np.argmin(visible))):
        view.show_frame(frame)
        wait_until_drawn(qtbot, view, frame)
        assert _state(qtbot, view)["links"] == [bool(visible[frame])]
    view.toggle_actions["stations"].setChecked(False)
    view.show_frame(int(np.argmax(visible)))
    qtbot.waitUntil(lambda: _state(qtbot, view)["links"] == [False], timeout=10000)


def test_reduced_quality_by_choice(shown, qtbot):
    """Reduced quality: 2k textures and no atmosphere."""
    view, _cursor = shown
    view._send_quality(reduced=False)
    view.quality_action.setChecked(False)
    view.quality_action.setChecked(True)
    qtbot.waitUntil(lambda: _state(qtbot, view)["earthTexture"] == [2048, 1024]
                    and _state(qtbot, view)["starsTexture"] == [2048, 1024], timeout=30000)
    wait_until_drawn(qtbot, view)
    state = _state(qtbot, view)
    assert state["quality"] == "reduced" and state["atmosphere"] is False
    view.quality_action.setChecked(False)
    qtbot.waitUntil(lambda: _state(qtbot, view)["quality"] == "full", timeout=10000)


@pytest.mark.web_3d
def test_the_page_chooses_reduced_quality_by_itself(shown, qtbot):
    """Reduced, the page draws one pixel per screen pixel. It chooses it by
    itself when the median frame takes longer than 50 ms, and the menu
    item follows."""
    view, _cursor = shown
    view.quality_action.setChecked(True)
    qtbot.waitUntil(lambda: _state(qtbot, view)["quality"] == "reduced", timeout=10000)
    assert _state(qtbot, view)["pixelRatio"] == 1
    assert json.loads(_js(qtbot, view, "JSON.stringify([MV.shouldReduce([40, 60, 70]), "
                                       "MV.shouldReduce([20, 30, 70])])")) == [True, False]
    view.quality_action.setChecked(False)
    qtbot.waitUntil(lambda: _state(qtbot, view)["quality"] == "full", timeout=10000)
    _js(qtbot, view, "document.title = 'mv:ready'; 1")
    _js(qtbot, view, "document.title = 'mv:reduced-auto'; 1")  # what the page says when it reduces by itself
    qtbot.waitUntil(view.quality_action.isChecked, timeout=10000)


def test_a_theme_change_restyles_the_view_without_reloading(shown, qtbot, restored_theme):
    """Dark theme: the view takes the dark style (overlay surface, colours)
    at once; the textures and the scene stay as they are."""
    from spacemissionstudio.gui.theme import TOKENS, apply_theme
    from spacemissionstudio.gui.theme.palettes import categorical

    view, _cursor = shown
    qtbot.waitUntil(lambda: _state(qtbot, view)["earthTexture"] is not None, timeout=30000)
    if view.web_view is not None:
        _js(qtbot, view, "window.KEEP = [MV.body.material.map, MV.crafts[0].mesh]; 1")
    apply_theme(restored_theme, "dark")
    qtbot.waitUntil(lambda: _state(qtbot, view)["styleMode"] == "dark", timeout=10000)
    wait_until_drawn(qtbot, view)
    state = _state(qtbot, view)
    assert state["hudBackground"] == TOKENS["bg.raised"].lower() and state["earthTexture"] is not None
    assert state["crafts"][0]["colour"] == categorical("dark")[0].lower()
    if view.web_view is not None:
        assert _js(qtbot, view, "MV.body.material.map === KEEP[0] && MV.crafts[0].mesh === KEEP[1]") is True


def test_the_page_data_and_style_come_from_the_scene_and_the_theme():
    """The page gets the scene's numbers in km and s, each 3D part's own
    colour as linear light with a normal per corner, and the theme's
    colours and overlay style (``theme.mission_view_style``)."""
    from spacemissionstudio.engine import scene3d
    from spacemissionstudio.gui.mission_view_widget import scene_payload
    from spacemissionstudio.gui.theme.tokens import tokens
    from spacemissionstudio.gui.theme.mission_view_style import mission_view_style
    from spacemissionstudio.gui.theme.palettes import AXIS_COLOURS, depicted

    scenario, result = _run(stations=True)
    scene = scene3d.build_scene(scenario, result)
    payload = scene_payload(scene)
    assert "style" not in payload and payload["body"]["earth"] is True
    assert np.linalg.norm(payload["crafts"][0]["pos"][0]) == pytest.approx(_RADIUS_M / 1000.0)
    mesh = payload["crafts"][0]["mesh"]
    assert len(mesh["p"]) == len(mesh["n"]) == len(mesh["c"]) == 12 * 3 * 3
    assert mesh["c"][0] == pytest.approx(((176 / 255 + 0.055) / 1.055) ** 2.4, abs=1e-4)
    assert payload["stations"][0]["min_el"] == 10.0 and len(payload["stations"][0]["visible"][0]) == 300
    assert payload["epoch_ms"] == (datetime.fromisoformat(scenario.epoch_utc.replace("Z", ""))
                                   - datetime(1970, 1, 1)).total_seconds() * 1000.0
    for mode in ("light", "dark"):
        style = mission_view_style(mode)
        assert style["crafts"] == depicted() and style["axes"] == list(AXIS_COLOURS)
        assert tokens(mode)["bg.raised"] in style["css"] and tokens(mode)["text.primary"] in style["css"]
        assert style["fov"] == tokens(mode)["accent"] and style["plume"] == tokens(mode)["status.caution"]


# -- live: the run shown as it is computed ---------------------------------------------------------
def _feed_samples(feed, start: int, stop: int, period_s: float = 5800.0, step_s: float = 20.0) -> None:
    """Samples ``start`` to ``stop`` of a circular orbit, ``step_s`` apart, as the probe pushes them."""
    for n in range(start, stop):
        t = n * step_s  # [s]
        angle = 2.0 * math.pi * t / period_s  # [rad]
        speed = 2.0 * math.pi * _RADIUS_M / period_s  # [m/s]
        feed.push(t, [(_RADIUS_M * math.cos(angle), _RADIUS_M * math.sin(angle), 0.0)],
                  [(-speed * math.sin(angle), speed * math.cos(angle), 0.0)], [(0.0, 0.0, math.tan(angle / 4.0))])


def _live_view(qtbot, samples: int = 30):
    """A view showing a live run fed by hand, its scene built and drawn."""
    from spacemissionstudio import api
    from spacemissionstudio.engine.live_view import LiveFeed
    from spacemissionstudio.gui.mission_view_widget import MissionViewWidget
    from spacemissionstudio.gui.time_cursor import TimeCursor

    scenario = api.load(api.template("01_two_body_circular_orbit"))
    feed = LiveFeed(duration_s=5800.0)
    feed.start([scenario.spacecraft[0].name], [True], _RADIUS_M)
    feed.interval_used_s = 20.0  # [s]
    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.set_time_cursor(TimeCursor())
    view.resize(900, 600)
    view.show()
    view.start_live(scenario, feed)
    assert view.is_live() and "Waiting" in view.empty.text()
    _feed_samples(feed, 0, samples)
    wait_until_ready(qtbot, view)
    return view, feed, scenario


def test_a_live_run_is_drawn_as_it_is_computed(qtbot):
    """Samples pushed by the run reach the view (``append``), the path
    grows, the view follows the newest state with the LIVE badge, and
    the frames' Earth rotation and Sun are the scene's own
    (``scene3d.extend_scene``)."""
    from spacemissionstudio.engine import scene3d

    view, feed, _scenario = _live_view(qtbot)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 30, timeout=20000)
    _feed_samples(feed, 30, 120)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 120, timeout=20000)
    wait_until_drawn(qtbot, view)
    state = _state(qtbot, view)
    assert state["live"] is True and state["frame"] == 119 and state["badge"] == "LIVE"
    assert state["pathPoints"] == [120] and state["times"] == [0.0, 2380.0]
    assert view.following and view.slider.maximum() == 119 and view.slider.value() == 119
    assert view.play_button.text() == "Pause" and not view.live_button.isEnabled()
    # the Earth-fixed frame the run flies in and the Sun in J2000 (audit 2026-12 SIM-12)
    expected = scene3d.earth_fixed_frames(view.scene.epoch_utc, np.arange(120) * 20.0)
    assert state["rotation"] == pytest.approx(expected.rotation_rad[119], abs=1e-6)
    if view.web_view is not None:
        rotation = json.loads(_js(qtbot, view, "JSON.stringify(MV.data.body.rotation)"))
        np.testing.assert_allclose(rotation, expected.rotation_rad, atol=1e-6)
    np.testing.assert_allclose(view.scene.sun_direction_N, expected.sun_direction_N)
    np.testing.assert_allclose(view.scene.crafts[0].dcm_BN[60], scene3d.mrp_to_dcm(
        np.array([[0.0, 0.0, math.tan(2.0 * math.pi * 1200.0 / 5800.0 / 4.0)]]))[0], atol=1e-12)


def test_a_live_run_s_solar_arrays_turn_with_their_drives(qtbot):
    """Decision SAD-12, template 51: each live frame turns both wings to
    the drive's angle at that time, and wing-2 to its tip as well; its
    boom turns and does not tip."""
    from spacemissionstudio import api
    from spacemissionstudio.engine.live_view import LiveFeed
    from spacemissionstudio.gui.mission_view_widget import MissionViewWidget

    scenario = api.load(api.template("51_sun_tracking_solar_arrays"))
    name = scenario.spacecraft[0].name
    feed = LiveFeed(duration_s=600.0)
    feed.start([name], [False], _RADIUS_M, [(name, "wing-1"), (name, "wing-2")])
    feed.interval_used_s = 10.0  # [s]

    def push(start, stop):
        for n in range(start, stop):
            feed.push(10.0 * n, [(_RADIUS_M, 7.5e4 * n, 0.0)], [(0.0, 7.5e3, 0.0)], [(math.nan,) * 3],
                      [(math.radians(2.0 * n), 0.0), (math.radians(-n), math.radians(0.5 * n))])

    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.resize(900, 600)
    view.show()
    view.start_live(scenario, feed)
    push(0, 5)
    wait_until_ready(qtbot, view)
    push(5, 21)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 21, timeout=20000)
    wait_until_drawn(qtbot, view, 20)
    assert _state(qtbot, view)["crafts"][0]["turned"] == ["40 0", "-20 10", "-20 0"]
    view.slider.setValue(3)
    wait_until_drawn(qtbot, view, 3)
    assert _state(qtbot, view)["crafts"][0]["turned"] == ["6 0", "-3 1.5", "-3 0"]


def test_pausing_a_live_run_and_going_live_again(qtbot):
    """Pause or the slider leave the view where it is while the run goes
    on (no LIVE badge, Go live enabled); Go live (End) returns to the
    newest state."""
    view, feed, _scenario = _live_view(qtbot)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 30, timeout=20000)
    view.slider.setValue(10)
    assert not view.following and view.live_button.isEnabled() and view.play_button.text() == "Play"
    _feed_samples(feed, 30, 60)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 60, timeout=20000)
    state = _state(qtbot, view)
    assert state["frame"] == 10 and state["live"] is False and view.slider.value() == 10
    view.go_live()
    qtbot.waitUntil(lambda: _state(qtbot, view)["frame"] == 59, timeout=10000)
    assert view.following and _state(qtbot, view)["live"] is True and not view.live_button.isEnabled()
    view.toggle_play()  # Pause
    assert not view.following and view.play_button.text() == "Play"
    _feed_samples(feed, 60, 70)
    qtbot.waitUntil(lambda: view.slider.maximum() == 69, timeout=10000)
    assert view.slider.value() == 59
    view.toggle_play()  # Play: catches up with the run, then follows it
    qtbot.waitUntil(lambda: view.following, timeout=10000)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frame"] == 69, timeout=10000)


def test_the_run_s_result_replaces_the_live_frames_in_the_same_view(qtbot):
    """At the end the full result replaces the live frames (``set_run``):
    the view and its camera stay, the newest time is shown, no LIVE badge."""
    view, feed, scenario = _live_view(qtbot)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 30, timeout=20000)
    view.view_combo.setCurrentIndex(1)  # Follow
    qtbot.waitUntil(lambda: _state(qtbot, view)["view"].get("mode") == "follow", timeout=10000)
    set_camera(qtbot, view, (0.001, 0.002, 0.003))
    view.go_live()
    _scenario, result = _run()
    view.set_run(scenario, result)
    assert not view.is_live()
    qtbot.waitUntil(lambda: view.scene is not None and len(view.scene.times_s) == 300, timeout=30000)
    qtbot.waitUntil(lambda: _state(qtbot, view)["frames"] == 300, timeout=20000)
    state = _state(qtbot, view)
    assert state["view"]["mode"] == "follow" and view.view_combo.currentIndex() == 1
    assert state["frame"] == 299 and view.slider.value() == 299 and state["live"] is False
    np.testing.assert_allclose(state["camera"], [0.001, 0.002, 0.003], atol=1e-9)
    assert view.live_button.isHidden()


def test_a_software_renderer_starts_in_reduced_quality(shown, qtbot):
    """Without a graphics card (SwiftShader, llvmpipe: as in this test
    run) the view starts in reduced quality, before any slow frame, and
    the menu says so."""
    view, _cursor = shown
    state = _state(qtbot, view)
    assert state["software"] is True, state["rendererName"]
    assert state["quality"] == "reduced" and state["autoReduced"] is True
    qtbot.waitUntil(view.quality_action.isChecked, timeout=10000)


@pytest.mark.web_3d
def test_the_page_knows_software_renderers_by_their_names(shown, qtbot):
    """The names of real graphics cards are not taken for the processor's."""
    view, _cursor = shown
    assert json.loads(_js(qtbot, view, "JSON.stringify(['ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device "
                                       "(Subzero) (0x0000C0DE)), SwiftShader driver)', 'llvmpipe (LLVM 15.0.7, "
                                       "256 bits)', 'Software Rasterizer', 'NVIDIA GeForce RTX 3060/PCIe/SSE2', "
                                       "'ANGLE (Apple, ANGLE Metal Renderer: Apple M2, Unspecified Version)', "
                                       "'ANGLE (Microsoft, Microsoft Basic Render Driver (0x0000008C) Direct3D11 "
                                       "vs_5_0 ps_5_0, D3D11)']"
                                       ".map(function (s) { return SOFTWARE_RENDERER.test(s); }))")) == [
        True, True, True, False, False, True]


def test_a_quality_chosen_in_the_menu_is_kept_over_the_page_s_own(qtbot):
    """Full quality chosen in Show is kept on the next view, even with a
    software renderer."""
    from spacemissionstudio.gui.mission_view_widget import _settings

    _settings().setValue("mission_view/reduced", False)
    view, _cursor = _open(qtbot, _run())
    qtbot.waitUntil(lambda: _state(qtbot, view)["quality"] == "full", timeout=10000)
    assert not view.quality_action.isChecked() and _state(qtbot, view)["autoQuality"] is False


def _run_with_estimates():
    """``_run()`` plus what the flight software believes: an attitude a
    quarter turn ahead about z, and a Sun heading along +y_B."""
    from spacemissionstudio.engine.results import TimeSeries

    scenario, result = _run()
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 5800.0, 300)
    angle = 2.0 * math.pi * t / 5800.0 + math.pi / 2.0
    result.add(TimeSeries(f"{name}.navigation_error.believed_attitude_sigma_BN", t, ("s1", "s2", "s3"),
                          np.column_stack([0 * t, 0 * t, np.tan(angle / 4.0)])))
    result.add(TimeSeries(f"{name}.navigation_error.believed_sun_heading_body", t, ("x", "y", "z"),
                          np.column_stack([0 * t, 2.0 + 0 * t, 0 * t])))
    return scenario, result


def test_the_on_board_estimates_are_drawn_beside_the_truth(qtbot):
    """42 review I42-19: a run with navigation error draws a ghost of the
    body at the believed attitude and the estimated Sun heading from the
    true body; Show › On-board estimates hides both, and a run without
    estimates draws neither."""
    view, _cursor = _open(qtbot, _run_with_estimates())
    craft = view.scene.crafts[0]
    assert craft.believed_dcm_BN is not None
    np.testing.assert_allclose(craft.estimated_sun_B[0], [0.0, 1.0, 0.0])  # normalised
    view.show_frame(0)
    wait_until_drawn(qtbot, view, 0)
    state = _state(qtbot, view)["crafts"][0]
    assert state["ghost"] is True and state["estimatedSun"] is True
    np.testing.assert_allclose(state["ghostX"][:2], [0.0, 1.0], atol=0.02)  # a quarter turn ahead of x_N
    view.toggle_actions["estimates"].setChecked(False)
    qtbot.waitUntil(lambda: _state(qtbot, view)["crafts"][0]["ghost"] is False, timeout=10000)
    assert _state(qtbot, view)["crafts"][0]["estimatedSun"] is False
    view.toggle_actions["estimates"].setChecked(True)
    plain, _cursor = _open(qtbot, _run())
    state = _state(qtbot, plain)["crafts"][0]
    assert state["ghost"] is None and state["estimatedSun"] is None


def test_frame_indices_spread_the_frames_and_drop_repeats():
    """Export frames picks the nearest frame to each evenly spread time and
    drops repeats; a page's picture comes only from a PNG data URL."""
    from spacemissionstudio.gui.frame_export import frame_indices, frame_name
    from spacemissionstudio.gui.mission_view_widget import _png_of

    times = np.linspace(0.0, 100.0, 11)  # a frame every 10 s
    assert frame_indices(times, 0.0, 100.0, 3) == [0, 5, 10]
    assert frame_indices(times, 100.0, 0.0, 3) == [0, 5, 10]  # either order
    assert frame_indices(times, 0.0, 20.0, 10) == [0, 1, 2]  # fewer frames than asked: no repeats
    assert frame_name("demo", 7) == "demo_0007.png"
    assert _png_of("data:image/png;base64,iVBORw0KGgo=") == b"\x89PNG\r\n\x1a\n"
    assert _png_of(None) is None and _png_of("data:,") is None


def test_export_frames_writes_the_view_s_pictures(shown, qtbot, tmp_path):
    """42 review I42-20: Export frames writes each chosen frame as a PNG of
    the view's canvas, numbered, and shows the frame shown before."""
    view, _cursor = shown
    view.show_frame(42)
    done = []
    exporter = view.write_frames(0.0, 5800.0, 4, tmp_path / "frames")
    exporter.finished.connect(done.append)
    exporter.failed.connect(lambda message: done.append(message))
    qtbot.waitUntil(lambda: bool(done), timeout=60000)
    paths = done[0]
    assert isinstance(paths, list), paths
    assert [path.name for path in paths] == [f"{view._shown_result.scenario_name}_000{k}.png".replace(" ", "_")
                                             for k in range(1, 5)]
    assert all(path.read_bytes().startswith(b"\x89PNG") for path in paths)
    assert view.slider.value() == 42 and view.exporter is None


def test_snapshot_writes_stills_at_the_times_asked(qtbot, tmp_path):
    """``spacemissionstudio snapshot`` (I42-20): one PNG of the asked size
    per time, named by the time, and a camera the run lacks is refused with
    the run's cameras."""
    import struct

    from spacemissionstudio.gui.stills import write_stills

    scenario, result = _run()
    paths = write_stills(scenario, result, [0.0, 2900.0], tmp_path, size=(640, 360))
    prefix = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in result.scenario_name)
    assert [path.name for path in paths] == [f"{prefix}_t000000.png", f"{prefix}_t002900.png"]
    head = paths[0].read_bytes()[:24]
    assert head.startswith(b"\x89PNG") and struct.unpack(">II", head[16:24]) == (640, 360)
    with pytest.raises(RuntimeError, match="Whole orbit"):
        write_stills(scenario, result, [0.0], tmp_path, camera="From the Moon")


def test_the_snapshot_arguments_are_checked():
    """``snapshot --size`` takes WIDTHxHEIGHT of 64 to 4096 pixels and
    ``--at`` times of 0 s or more."""
    import argparse

    from spacemissionstudio.commands.views import _seconds_arg, _size_arg

    assert _size_arg("1280x720") == (1280, 720) and _seconds_arg("90.5") == 90.5
    for bad in ("1280", "10x10", "axb"):
        with pytest.raises(argparse.ArgumentTypeError):
            _size_arg(bad)
    for bad in ("-1", "nan", "soon"):
        with pytest.raises(argparse.ArgumentTypeError):
            _seconds_arg(bad)


def test_the_sun_centred_camera_shows_the_planets(shown, qtbot):
    """42 review I42-21: the Sun-centred camera draws the planets' orbits
    and names, the run's spacecraft by its label at the Earth, and hides the
    stations; Whole orbit hides the planets again."""
    from spacemissionstudio.engine import orrery

    view, _cursor = shown
    texts = [view.view_combo.itemText(k) for k in range(view.view_combo.count())]
    assert "Sun-centred (planets)" in texts
    earth = view.scene.body_helio_km[0]
    assert 0.98 * orrery.AU_KM < np.linalg.norm(earth) < 1.02 * orrery.AU_KM
    view.view_combo.setCurrentIndex(texts.index("Sun-centred (planets)"))
    qtbot.waitUntil(lambda: _state(qtbot, view)["view"].get("mode") == "orrery", timeout=10000)
    wait_until_drawn(qtbot, view)
    state = _state(qtbot, view)
    assert state["orrery"]["visible"] is True
    assert state["orrery"]["cameraDistance"] > orrery.AU_KM
    assert {"Mercury", "Venus", "Earth", "Mars"} <= set(state["labels"])
    assert state["crafts"][0]["visible"] is False
    view.view_combo.setCurrentIndex(0)
    qtbot.waitUntil(lambda: _state(qtbot, view)["orrery"]["visible"] is False, timeout=10000)
    # The labels follow on the next drawn frame.
    qtbot.waitUntil(lambda: "Mars" not in _state(qtbot, view)["labels"], timeout=10000)
