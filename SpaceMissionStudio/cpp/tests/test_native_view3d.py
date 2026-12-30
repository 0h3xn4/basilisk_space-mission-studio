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
"""Results › 3D View drawn by the C++ widget (decision CPP-9): what only
that view has. Run it with the built library in ``SMS_VIEW3D_LIBRARY``;
the app's own tests of the view run with it too, but for those that look
into the web page (``web_3d``)."""

import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QWheelEvent
from PySide6.QtWidgets import QApplication

from spacemissionstudio import api
from spacemissionstudio.constants import CENTRAL_BODY_EQUATORIAL_RADIUS_KM
from spacemissionstudio.engine import footprint, small_bodies
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import mission_view_widget, native_view3d
from spacemissionstudio.gui.mission_view_widget import MissionViewWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "gui"))
from run_view import set_camera, state, wait_until_drawn, wait_until_ready, with_camera  # noqa: E402

RADIUS_M = 7000e3  # [m]


@pytest.fixture(autouse=True)
def _library(tmp_path, monkeypatch):
    """The library is there, and a choice made in one test is not the
    user's own nor the next test's."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert native_view3d.library() is not None, "SMS_VIEW3D_LIBRARY names no library that fits"


def _run(template: str = "01_two_body_circular_orbit", still: bool = False):
    """A circular orbit of ``template``'s first spacecraft, Earth-pointing;
    ``still``: it stays where it is, so only what turns on it moves."""
    scenario = api.load(api.template(template))
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 600.0, 61)  # [s]
    angle = 0.0 * t if still else 2.0 * math.pi * t / 5800.0  # [rad]
    result = ResultSet(scenario_name=scenario.name)
    result.add(TimeSeries(f"{name}.position_N", t, ("x", "y", "z"),
                          RADIUS_M * np.column_stack([np.cos(angle), np.sin(angle), 0.0 * t]), units="m"))
    result.add(TimeSeries(f"{name}.attitude_sigma_BN", t, ("s1", "s2", "s3"),
                          np.column_stack([0.0 * t, 0.0 * t, np.tan(angle / 4.0)])))
    return scenario, result


def _open(qtbot, run) -> MissionViewWidget:
    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.resize(900, 640)
    view.show()
    view.set_run(*run)
    wait_until_ready(qtbot, view)
    wait_until_drawn(qtbot, view)
    return view


def _pixels(picture: QImage) -> np.ndarray:
    """(height, width, 3) the red, green and blue of ``picture``."""
    image = picture.convertToFormat(QImage.Format.Format_RGB888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :3 * image.width()].reshape(image.height(), image.width(), 3).astype(int)


def _frame(view, frame: int) -> np.ndarray:
    return _pixels(QImage.fromData(view.native.picture(frame), "PNG"))


def test_no_web_page_is_made_and_the_earth_is_drawn(qtbot):
    """The view is the C++ widget and no web view; the picture has the
    widget's size, the Earth (not black) in its middle and space (nearly
    black) in its corners once the stars are off."""
    view = _open(qtbot, _run())
    assert view.web_view is None and view.globe is view.native.widget
    assert view.globe.metaObject().className() == "QWidget"
    view.toggle_actions["stars"].setChecked(False)
    picture = _frame(view, 0)
    height, width, _ = picture.shape
    assert (width, height) == (view.globe.width(), view.globe.height())
    assert picture[height // 2 - 20:height // 2 + 20, width // 2 - 20:width // 2 + 20].mean() > 15.0
    assert max(picture[:20, -20:].max(), picture[-20:, :20].max()) < 12


def test_the_mouse_turns_and_moves_the_camera_and_a_double_click_brings_it_back(qtbot):
    """Drag: around the Earth at the same distance; wheel: nearer; double
    click: as it was."""
    view = _open(qtbot, _run())
    at = QPointF(view.globe.rect().center())

    def mouse(kind, place, button=Qt.MouseButton.LeftButton, held=Qt.MouseButton.LeftButton):
        QApplication.sendEvent(view.globe, QMouseEvent(kind, place, QPointF(view.globe.mapToGlobal(place)), button,
                                                       held, Qt.KeyboardModifier.NoModifier))

    first = np.array(state(qtbot, view)["camera"])
    mouse(QEvent.Type.MouseButtonPress, at)
    mouse(QEvent.Type.MouseMove, at + QPointF(120.0, 30.0), Qt.MouseButton.NoButton)
    mouse(QEvent.Type.MouseButtonRelease, at + QPointF(120.0, 30.0), held=Qt.MouseButton.NoButton)
    turned = np.array(state(qtbot, view)["camera"])
    assert np.linalg.norm(turned) == pytest.approx(np.linalg.norm(first), rel=1e-6)
    assert np.linalg.norm(turned - first) > 0.1 * np.linalg.norm(first)
    QApplication.sendEvent(view.globe, QWheelEvent(at, QPointF(view.globe.mapToGlobal(at)), QPoint(), QPoint(0, 120),
                                                   Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                                                   Qt.ScrollPhase.NoScrollPhase, False))
    assert state(qtbot, view)["cameraDistance"] < 0.99 * np.linalg.norm(first)
    mouse(QEvent.Type.MouseButtonDblClick, at)
    np.testing.assert_allclose(state(qtbot, view)["camera"], first, rtol=1e-9)
    wait_until_drawn(qtbot, view)


def test_a_driven_solar_array_is_seen_to_turn(qtbot):
    """Decision SAD-11, template 51, nothing else moving: turned by its
    drive the wing's picture changes, back at the same angle it is the
    same again."""
    scenario, result = _run("51_sun_tracking_solar_arrays", still=True)
    name = scenario.spacecraft[0].name
    t = np.linspace(0.0, 600.0, 61)  # [s]
    angle = np.radians(80.0) * np.sin(2.0 * math.pi * t / 400.0)  # [rad] 0 at 0 s and at 200 s
    for array in ("wing-1", "wing-2"):
        result.add(TimeSeries(f"{name}.solar_array.{array}.drive_angle", t, ("drive_angle",), angle, units="rad"))
    view = _open(qtbot, (scenario, result))
    view.view_combo.setCurrentIndex(1)  # follow it
    for key in ("headings", "trails", "paths", "stars", "stations"):  # what else could move
        view.toggle_actions[key].setChecked(False)
    built, turned, again = (_frame(view, k) for k in (0, 10, 20))
    changed = (np.abs(turned - built).max(axis=2) > 24).mean()
    assert changed > 0.003, f"{100 * changed:.2f} % of the picture changed"
    assert (np.abs(again - built).max(axis=2) > 24).mean() < 0.1 * changed


def test_an_arm_and_a_boom_are_seen_to_move(qtbot):
    """Decision MB-37, template 51 with an arm and a boom, nothing else
    moving: the picture changes with the joints, and back at the same
    joints it is the same again."""
    from spacemissionstudio.schema.arms import HingedSegmentConfig, SlidingSegmentConfig

    scenario, result = _run("51_sun_tracking_solar_arrays", still=True)
    (craft,) = scenario.spacecraft
    slender = [0.1, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]  # [kg*m^2] about 1.7 m long and 0.4 m thick
    craft.hinged_segments = [HingedSegmentConfig("arm", mass_kg=4.0, center_of_mass_b_m=[1.2, 0.0, 0.5], inertia_kg_m2=slender,
                                                 joint_position_b_m=[0.4, 0.0, 0.5])]
    craft.sliding_segments = [SlidingSegmentConfig("mast", mass_kg=4.0, center_of_mass_b_m=[-1.2, 0.0, 0.5],
                                                   joint_axis_b=[-1.0, 0.0, 0.0], inertia_kg_m2=slender)]
    t = np.linspace(0.0, 600.0, 61)  # [s]
    moved = np.sin(2.0 * math.pi * t / 400.0)  # [-] 0 at 0 s and at 200 s
    result.add(TimeSeries(f"{craft.name}.hinged.arm.angle", t, ("angle", "command"), np.column_stack([moved, moved]),
                          units="rad"))
    result.add(TimeSeries(f"{craft.name}.sliding.mast.extension", t, ("extension", "command"),
                          np.column_stack([moved, moved]), units="m"))
    view = _open(qtbot, (scenario, result))
    view.view_combo.setCurrentIndex(1)  # follow it
    for key in ("headings", "trails", "paths", "stars", "stations", "cones"):  # what else is there
        view.toggle_actions[key].setChecked(False)
    first, moved_on, again = (_frame(view, k) for k in (0, 10, 20))
    (arm, mast) = state(qtbot, view)["crafts"][0]["segments"]
    np.testing.assert_allclose([arm, mast], 0.0, atol=1e-9)
    changed = (np.abs(moved_on - first).max(axis=2) > 24).mean()
    assert changed > 0.003, f"{100 * changed:.2f} % of the picture changed"
    assert (np.abs(again - first).max(axis=2) > 24).mean() < 0.1 * changed


def _of(run, body: str, factor=None):
    """``run`` around ``body``, 1.5 of its radii from its middle, with the
    eclipse model's ``factor`` for its spacecraft."""
    scenario, result = run
    scenario.gravity.central_body = body
    series = result.series[f"{scenario.spacecraft[0].name}.position_N"]
    size = {"eros": 20.0e3}.get(body) or 1000.0 * CENTRAL_BODY_EQUATORIAL_RADIUS_KM[body]  # [m]
    series.data[:] *= 1.5 * size / RADIUS_M
    if factor is not None:
        result.add(TimeSeries(f"{scenario.spacecraft[0].name}.eclipse.illumination_factor", series.time_s, ("factor",),
                              np.asarray(factor, dtype=float)[:, None]))
    return scenario, result


@pytest.mark.parametrize("body,colour", [("mars barycenter", "red"), ("jupiter barycenter", None), ("venus", "red"),
                                         ("mercury", "grey"), ("moon", "grey"), ("eros", "grey")])
def test_each_central_body_is_drawn_as_itself(qtbot, body, colour):
    """Its own map (Eros: its own shape) instead of a plain ball: the lit
    side has more than one shade, Mars and Venus more red than blue, and
    it turns with its own axes (42 review I42-47)."""
    if body == "eros" and small_bodies.shape_path(small_bodies.EROS) is None:
        pytest.skip("Eros shape model (eros007790.tab) not installed")
    view = _open(qtbot, _of(_run(), body))
    view.toggle_actions["stars"].setChecked(False)
    picture = _frame(view, 0)
    height, width, _ = picture.shape
    middle = picture[height // 2 - 60:height // 2 + 60, width // 2 - 60:width // 2 + 60]
    red, _green, blue = middle.reshape(-1, 3).mean(axis=0)
    assert middle.mean() > 15.0 and middle.std() > 3.0
    assert colour is None or (red > 1.3 * blue if colour == "red" else abs(red - blue) < 0.15 * red)
    said = state(qtbot, view)
    assert said["earthTexture"] is None if body == "eros" else said["earthTexture"][0] >= 2048
    first = np.array(said["bodyX"])
    np.testing.assert_allclose(np.linalg.norm(first), 1.0, atol=1e-6)
    _frame(view, 60)
    assert not np.allclose(state(qtbot, view)["bodyX"], first, atol=1e-7)


def test_the_spacecraft_goes_dark_in_the_umbra(qtbot):
    """The same place seen from the same side with full light, half of it
    and none: darker each time, but never black (42 review I42-45)."""
    factor = np.interp(np.arange(61), [0, 20, 40, 60], [1.0, 1.0, 0.0, 0.0])
    view = _open(qtbot, _of(_run(still=True), "earth", factor=factor))
    view.view_combo.setCurrentIndex(1)  # follow it
    for key in ("headings", "trails", "paths", "stars", "stations", "axes"):  # what the Sun does not light
        view.toggle_actions[key].setChecked(False)
    brightness = []
    for frame in (0, 30, 60):
        picture = _frame(view, frame)
        height, width, _ = picture.shape
        brightness.append(picture[height // 2 - 40:height // 2 + 40, width // 2 - 40:width // 2 + 40].mean())
        assert state(qtbot, view)["crafts"][0]["sunlight"] == pytest.approx(factor[frame])
    assert brightness[0] > 1.2 * brightness[1] > 1.4 * brightness[2] > 1.0


def test_slow_pictures_reduce_the_quality_once_and_the_menu_follows(qtbot):
    """The median of the first pictures over the limit: reduced quality,
    said in the menu; not when the user has chosen the quality."""
    view = _open(qtbot, _run())
    view.quality_action.blockSignals(True)
    view.quality_action.setChecked(False)
    view.quality_action.blockSignals(False)
    view.native.do("setQuality", '"full"')
    view.native.do("configure", json.dumps({"auto_quality": True, "reduce_above_ms": 1e-3}))
    qtbot.waitUntil(view.quality_action.isChecked, timeout=20000)
    said = state(qtbot, view)
    assert said["quality"] == "reduced" and said["autoReduced"] is True
    view.quality_action.setChecked(False)  # the user's choice
    for frame in range(8):
        view.show_frame(frame)
        wait_until_drawn(qtbot, view, frame)
    assert state(qtbot, view)["quality"] == "full"


def test_a_view_can_close_while_it_draws(qtbot):
    """Closed at once after a new run and a new frame, pictures still on
    their way: nothing is drawn into what is gone."""
    for _round in range(3):
        view = _open(qtbot, _run())
        for frame in range(5):
            view.show_frame(frame)
        view.close()
        view.setParent(None)
        view.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        qtbot.wait(50)  # [ms]


_WITHOUT_OPENGL = """
import json, sys
from PySide6.QtWidgets import QApplication
app = QApplication([])
from pathlib import Path
from spacemissionstudio.gui.native_view3d import NativeMissionView
view = NativeMissionView(Path("nowhere"))
view.do("setStyle", json.dumps({"panel": {}}))
view.widget.resize(300, 200)
view.widget.show()
app.processEvents()
view.widget.grab()
print(json.dumps([view.state()["why"], len(view.picture(0))]))
"""


def test_without_opengl_the_view_says_so_and_goes_on():
    """A computer where OpenGL cannot start: the view says why, a picture
    is empty, and nothing fails."""
    env = {**os.environ, "__EGL_VENDOR_LIBRARY_DIRS": "/nonexistent", "QT_QPA_PLATFORM": "offscreen"}
    if sys.platform != "linux":
        pytest.skip("OpenGL is taken away with EGL's own variable, on Linux")
    ran = subprocess.run([sys.executable, "-c", _WITHOUT_OPENGL], env=env, capture_output=True, text=True, timeout=120)
    assert ran.returncode == 0, ran.stderr
    why, size = json.loads(ran.stdout.splitlines()[-1])
    assert "OpenGL" in why and size == 0


def _values(view) -> dict:
    """What the view's sheets say: each row's text by its name."""
    return {row[0]: row[1] for sheet in view.native.state()["values"]["sheets"] for row in sheet["rows"]}


def test_the_values_are_the_run_s_own_elements_and_attitude(qtbot):
    """A real run with reaction wheels: at each frame the orbit's elements
    in the view are those the run recorded, the quaternion and the 3-2-1
    angles those of its recorded MRPs, the rate the recorded one, to the last digit shown."""
    from Basilisk.utilities import RigidBodyKinematics as rbk

    scenario = api.load(api.template("07_attitude_pointing_with_adcs_hardware"))
    scenario.sim_settings.duration_days = 0.01
    result = api.run(scenario)
    name = scenario.spacecraft[0].name
    view = _open(qtbot, (scenario, result))
    series = {key: result.series[f"{name}.{key}"] for key in (
        "orbit_elements.semi_major_axis", "orbit_elements.eccentricity", "orbit_elements.inclination",
        "orbit_elements.raan", "orbit_elements.arg_periapsis", "orbit_elements.true_anomaly", "attitude_sigma_BN")}
    rows = ("Semi-major axis", "Eccentricity", "Inclination", "RAAN", "Arg. of periapsis", "True anomaly")
    for frame in (0, len(view.scene.times_s) // 2, len(view.scene.times_s) - 1):
        view.slider.setValue(frame)
        shown = _values(view)
        for row, item in zip(rows, series.values()):
            k = int(np.searchsorted(item.time_s, view.scene.times_s[frame]))
            assert item.time_s[k] == view.scene.times_s[frame]
            wanted = float(item.data[k, 0]) / (1000.0 if item.units == "m" else 1.0)  # [km]
            wanted = math.degrees(wanted) if item.units == "rad" else wanted
            assert float(shown[row]) == pytest.approx(wanted, abs=6e-7 if row == "Eccentricity" else 6e-4), row
        mrp = series["attitude_sigma_BN"]
        dcm = rbk.MRP2C(mrp.data[int(np.searchsorted(mrp.time_s, view.scene.times_s[frame])), :3])
        quaternion = rbk.C2EP(dcm)
        np.testing.assert_allclose([float(shown[q]) for q in ("q1", "q2", "q3", "q4 (scalar)")],
                                   np.roll(quaternion, -1) * (1.0 if quaternion[0] >= 0.0 else -1.0), atol=6e-7)
        np.testing.assert_allclose([float(shown[angle]) for angle in ("Yaw", "Pitch", "Roll")],
                                   np.degrees(rbk.C2Euler321(dcm)), atol=6e-4)
        rate = result.series[f"{name}.body_rate_omega_BN_B"]
        np.testing.assert_allclose([float(shown[f"Rate {axis}"]) for axis in "xyz"], np.degrees(
            rate.data[int(np.searchsorted(rate.time_s, view.scene.times_s[frame])), :3]), atol=6e-7)


def test_a_run_without_attitude_has_none_in_its_values(qtbot):
    """The view draws such a spacecraft facing the Earth (template 03);
    that attitude is not the run's, so the card has no such section, and
    says why where nothing else is asked for."""
    scenario, result = _run("03_geo_station_keeping")
    del result.series[f"{scenario.spacecraft[0].name}.attitude_sigma_BN"]
    view = _open(qtbot, (scenario, result))
    assert view.scene.crafts[0].nominal_axes is not None and view.scene.crafts[0].dcm_BN is not None
    assert "Attitude" not in [sheet["title"] for sheet in view.native.state()["values"]["sheets"]]
    for key in ("orbitValues", "systemsValues"):
        view.toggle_actions[key].setChecked(False)
    assert [row[0] for row in view.native.state()["values"]["sheets"][0]["rows"]] == ["No attitude in this run"]


def test_the_values_go_on_with_a_live_run(qtbot):
    """While a run goes on the sheets show its newest state; the orbit
    frame as reference takes the turn of the orbit out of the attitude."""
    from spacemissionstudio.engine.live_view import LiveFeed

    scenario = api.load(api.template("01_two_body_circular_orbit"))
    speed = math.sqrt(3.986004418e14 / RADIUS_M)  # [m/s]
    feed = LiveFeed(duration_s=5800.0)
    feed.start([scenario.spacecraft[0].name], [True], RADIUS_M)
    feed.interval_used_s = 20.0  # [s]
    feed.mu_m3_s2 = 3.986004418e14  # [m^3/s^2]

    def push(start, stop):
        for n in range(start, stop):
            angle = 20.0 * n * speed / RADIUS_M  # [rad]
            feed.push(20.0 * n, [(RADIUS_M * math.cos(angle), RADIUS_M * math.sin(angle), 0.0)],
                      [(-speed * math.sin(angle), speed * math.cos(angle), 0.0)], [(0.0, 0.0, math.tan(angle / 4.0))])
        return f"{math.degrees(angle):.3f}"

    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.resize(900, 640)
    view.show()
    view.start_live(scenario, feed)
    for start, stop in ((0, 10), (10, 25)):
        turned = push(start, stop)
        wait_until_ready(qtbot, view)
        qtbot.waitUntil(lambda: _values(view)["True anomaly"] == turned, timeout=20000)
        shown = _values(view)
        assert shown["Semi-major axis"] == "7000.000" and shown["Yaw"] == turned
        assert "Body rate: once the run has finished" in shown and "Rate y" not in shown
    view.values_menu.reference_group.actions()[2].trigger()
    assert _values(view)["Yaw"] == "0.000" and _values(view)["q4 (scalar)"] == "1.000000"


def test_the_values_are_drawn_and_leave_with_their_switches(qtbot):
    """With the sheets on the view has their panel at the top left; V takes
    them away, and the followed spacecraft's line comes back to the time."""
    view = _open(qtbot, _run())
    view.view_combo.setCurrentIndex(1)
    boxes = [sheet["box"] for sheet in view.native.state()["values"]["sheets"]]
    assert len(boxes) == 2 and all(boxes) and "altitude" not in view.native.state()["hud"]

    def panel() -> bool:
        wait_until_drawn(qtbot, view)
        picture = _pixels(view.globe.grab().toImage())
        ratio = picture.shape[1] / view.globe.width()
        x, y, wide, high = (int(ratio * v) for v in boxes[0])
        colour = np.array(QColor(view.native.state()["hudBackground"]).getRgb()[:3])
        inside = picture[y + 2:y + high - 2, x + 2:x + wide - 2]
        return float((np.abs(inside - colour).max(axis=2) < 4).mean()) > 0.5

    qtbot.waitUntil(panel, timeout=20000)
    view.values_menu.switch_action.trigger()
    qtbot.waitUntil(lambda: not panel(), timeout=20000)
    assert view.native.state()["values"]["sheets"] == [] and "altitude" in view.native.state()["hud"]


def test_a_section_opens_with_a_click_and_stays_open_in_the_next_view(qtbot):
    """Closed, a section shows its few values with few digits; a click on it
    shows the rest, the menu follows, and the next view has it open too."""
    view = _open(qtbot, _run())
    wait_until_drawn(qtbot, view)

    def drawn(which: int) -> list:
        return [row[0] for row in view.native.state()["values"]["sheets"][which]["drawn"]]

    assert (drawn(0), drawn(1)) == (["Altitude", "Speed", "Inclination"], ["Yaw", "Pitch", "Roll"])
    for which, count in ((1, 7), (0, 8)):
        x, y, wide, high = view.native.state()["values"]["sheets"][which]["box"]
        assert not view.values_menu.details_action.isChecked()
        qtbot.mouseClick(view.globe, Qt.MouseButton.LeftButton, pos=QPoint(int(x + wide / 2), int(y + high - 12)))
        assert len(drawn(which)) >= count
    assert view.values_menu.details_action.isChecked()
    again = _open(qtbot, _run())
    assert all(sheet["open"] for sheet in again.native.state()["values"]["sheets"])
    again.values_menu.details_action.trigger()
    assert not any(sheet["open"] for sheet in again.native.state()["values"]["sheets"])


def test_the_copied_values_are_those_of_the_frame(qtbot):
    """Show › Copy values: the frame's numbers, as text for a spreadsheet;
    all of them with all digits, also those that the closed card leaves out."""
    view = _open(qtbot, _run())
    view.slider.setValue(30)
    view.values_menu.copy_action.trigger()
    text = QApplication.clipboard().text()
    assert f"True anomaly\t{_values(view)['True anomaly']}\tdeg" in text and "T+00:05:00" in text
    assert all(f"\n{name}\t{value}" in text for name, value in _values(view).items() if value)


@pytest.mark.parametrize("fov_deg, boresight", [(20.0, (-1.0, 0.0, 0.0)), (60.0, (-0.5, 0.2, 0.8)), (170.0, (-1.0, 0.0, 0.0))])
def test_the_cameras_outlines_are_those_of_the_2d_map(qtbot, fov_deg, boresight):
    """FOV-2: the outline that the view works out from its samples is
    ``engine.footprint``'s, straight down, over the horizon and as wide as
    the Earth, to a few metres."""
    scenario, result = _run()
    view = _open(qtbot, (with_camera(scenario, fov_deg, boresight), result))
    craft = view.scene.crafts[0]
    for frame in (0, 33, 60):
        view.show_frame(frame)
        wait_until_drawn(qtbot, view, frame)
        (look,) = state(qtbot, view)["crafts"][0]["looks"]
        at, dcm = footprint.standpoints(view.scene, craft, np.array([frame]))
        (outline,) = footprint.outlines(craft.looks[0], at, dcm, footprint.ellipsoid(view.scene))
        assert look["name"] == "camera"
        np.testing.assert_allclose(look["outline"], outline, atol=0.01)  # [km]


def test_the_ground_covered_grows_with_the_time_and_goes_with_its_switch(qtbot):
    """FOV-4: the strip is as long as the time shown says, also when the
    time goes back; it is seen on the globe, and not with its switch off."""
    scenario, result = _run()
    view = _open(qtbot, (with_camera(scenario, 60.0), result))

    def strip(frame):
        view.show_frame(frame)
        wait_until_drawn(qtbot, view, frame)
        return state(qtbot, view)["crafts"][0]["looks"][0]["strip"]

    first, half, whole = strip(0), strip(30), strip(60)
    assert first < half < whole and strip(30) == half
    for key in ("footprints", "groundTrack", "labels"):
        view.toggle_actions[key].setChecked(False)
    with_it = _frame(view, 60)
    view.toggle_actions["strips"].setChecked(False)
    assert (np.abs(_frame(view, 60) - with_it).max(axis=2) > 8).sum() > 200


def test_a_target_is_seen_from_a_low_orbit(qtbot):
    """LBL-1: 31 degrees from the equator the ground is 6 km below a sphere of the equator's radius, and the view
    hid the target from a camera above it. From beyond the horizon it is still hidden."""
    view = _open(qtbot, _run())
    latitude = math.radians(31.0)
    place = np.array([math.cos(latitude), 0.0, math.sin(latitude)])
    view.native.do("setTargets", json.dumps({"targets": [{"name": "delta", "p": (6372.5 * place).tolist()}]}))
    turned = state(qtbot, view)["rotation"]  # [rad]
    turn = np.array([[math.cos(turned), -math.sin(turned), 0.0], [math.sin(turned), math.cos(turned), 0.0],
                     [0.0, 0.0, 1.0]])

    def seen(position_km) -> bool:
        set_camera(qtbot, view, turn @ position_km)
        wait_until_drawn(qtbot, view)
        return state(qtbot, view)["targets"][0]["glyph"]

    assert seen(6920.0 * place) is True
    assert seen(6920.0 * np.array([1.0, 0.0, 0.0])) is False and seen(-6920.0 * place) is False


def test_where_a_camera_looks_is_not_drawn_from_an_attitude_that_is_not_the_run_s(qtbot):
    """FOV-5: no outline without a recorded attitude."""
    scenario, result = _run("03_geo_station_keeping")
    del result.series[f"{scenario.spacecraft[0].name}.attitude_sigma_BN"]
    view = _open(qtbot, (with_camera(scenario), result))
    (look,) = state(qtbot, view)["crafts"][0]["looks"]
    assert look["outline"] == [] and look["strip"] == 0


def test_a_live_run_s_camera_is_drawn_from_the_samples_as_they_come(qtbot):
    """NP-1: outline and strip follow a run that goes on, worked out in the view."""
    from spacemissionstudio.engine.live_view import LiveFeed

    scenario = with_camera(api.load(api.template("01_two_body_circular_orbit")))
    speed = 7546.0  # [m/s]
    feed = LiveFeed(duration_s=5800.0)
    feed.start([scenario.spacecraft[0].name], [True], RADIUS_M)
    feed.interval_used_s = 20.0  # [s]
    view = MissionViewWidget()
    qtbot.addWidget(view)
    view.resize(900, 640)
    view.show()
    view.start_live(scenario, feed)
    strips = []
    for start, stop in ((0, 10), (10, 60)):
        for n in range(start, stop):
            angle = 20.0 * n * speed / RADIUS_M  # [rad]
            feed.push(20.0 * n, [(RADIUS_M * math.cos(angle), RADIUS_M * math.sin(angle), 0.0)],
                      [(-speed * math.sin(angle), speed * math.cos(angle), 0.0)], [(0.0, 0.0, math.tan(angle / 4.0))])
        wait_until_ready(qtbot, view)
        qtbot.waitUntil(lambda: state(qtbot, view)["frames"] == stop, timeout=20000)
        wait_until_drawn(qtbot, view)
        (look,) = state(qtbot, view)["crafts"][0]["looks"]
        at, dcm = footprint.standpoints(view.scene, view.scene.crafts[0], np.array([stop - 1]))
        (outline,) = footprint.outlines(view.scene.crafts[0].looks[0], at, dcm, footprint.ellipsoid(view.scene))
        np.testing.assert_allclose(look["outline"], outline, atol=0.01)  # [km]
        strips.append(look["strip"])
    assert 0 < strips[0] < strips[1]


def _near_the_ground(qtbot, view, altitude_km: float = 500.0) -> dict:
    """The camera goes to ``altitude_km`` above the coast of Greece; the state once all squares are there."""
    lon, lat = np.radians([23.0, 38.0]) + np.array([state(qtbot, view)["rotation"], 0.0])
    away = CENTRAL_BODY_EQUATORIAL_RADIUS_KM["earth"] + altitude_km
    set_camera(qtbot, view, away * np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon),
                                             math.sin(lat)]))

    def there():
        said = state(qtbot, view)
        return not said["waiting"] and said["squares"]["waiting"] == 0 and said["squares"]["level"] > 3

    qtbot.waitUntil(there, timeout=30000)
    return state(qtbot, view)


def _detail(picture: np.ndarray) -> float:
    """How much neighbouring pixels differ in the middle of ``picture``."""
    height, width, _ = picture.shape
    middle = picture[height // 4:3 * height // 4, width // 4:3 * width // 4].sum(axis=2)
    return float(np.abs(np.diff(middle, axis=0)).mean() + np.abs(np.diff(middle, axis=1)).mean())


def _summer(run):
    """``run`` on a July noon, with the Mediterranean in the Sun."""
    run[0].epoch_utc = "2026-07-05T11:00:00"
    return run


def test_the_earth_gets_sharper_as_the_camera_comes_nearer(qtbot):
    """Decision GLB-1: from far away its picture as a whole is enough,
    near the ground the finest squares are drawn, no more than the
    graphics memory may hold; less of both in the reduced quality."""
    view = _open(qtbot, _summer(_run(still=True)))
    view.native.do("configure", json.dumps({"auto_quality": False}))
    view.native.do("setQuality", '"full"')
    set_camera(qtbot, view, [400000.0, 0.0, 0.0])
    wait_until_drawn(qtbot, view)
    assert state(qtbot, view)["squares"]["level"] == -1
    said = _near_the_ground(qtbot, view)["squares"]
    assert said["level"] == 6 and 0 < said["drawn"] <= said["kept"] <= 128
    view.native.do("setQuality", '"reduced"')
    said = _near_the_ground(qtbot, view)["squares"]
    assert 0 < said["drawn"] <= said["kept"] <= 32


def test_without_its_squares_the_earth_is_drawn_from_one_picture(qtbot, monkeypatch, tmp_path):
    """An installation without the folder of squares: the same place in
    the same light, with far less detail, and no fault."""
    sharp = _open(qtbot, _summer(_run(still=True)))
    _near_the_ground(qtbot, sharp)
    pictures = tmp_path / "pictures"
    pictures.mkdir()
    for path in mission_view_widget.ASSETS.glob("*.jpg"):
        shutil.copy(path, pictures)
    monkeypatch.setattr(mission_view_widget, "ASSETS", pictures)
    plain = _open(qtbot, _summer(_run(still=True)))
    set_camera(qtbot, plain, state(qtbot, sharp)["camera"])
    fine, coarse = _frame(sharp, 0), _frame(plain, 0)
    said = state(qtbot, plain)
    assert said["squares"] == {"level": -1, "drawn": 0, "waiting": 0, "kept": 0} and not said["fault"]
    middle = np.s_[fine.shape[0] // 4:3 * fine.shape[0] // 4, fine.shape[1] // 4:3 * fine.shape[1] // 4]
    np.testing.assert_allclose(fine[middle].mean(axis=(0, 1)), coarse[middle].mean(axis=(0, 1)), atol=6.0)
    assert _detail(fine) > 3.0 * _detail(coarse)


@pytest.mark.parametrize("key, toggles", [("orbit_px", ("paths", "trails")), ("track_px", ("groundTrack",)),
                                          ("arrow_px", ("axes",))])
def test_the_lines_to_follow_have_a_width_of_their_own(qtbot, key, toggles):
    """Decision GLB-5: orbits, ground tracks and arrows are as wide as the
    style says, at least 2 px, and twice as wide covers about twice as much."""
    from spacemissionstudio.gui.theme.mission_view_style import mission_view_style

    view = _open(qtbot, _run())
    if key == "arrow_px":
        view.native.do("setView", json.dumps({"mode": "follow", "craft": 0}))
    style = mission_view_style("light")
    assert style[key] >= 2.0

    def covered(width: float) -> int:
        view.native.do("setStyle", json.dumps({**style, key: width}))
        for name in ("paths", "trails", "groundTrack", "axes", "headings", "labels"):
            view.toggle_actions[name].setChecked(name in toggles)
        shown = _frame(view, 30)
        for name in toggles:
            view.toggle_actions[name].setChecked(False)
        return int((np.abs(shown - _frame(view, 30)).max(axis=2) > 8).sum())

    heads = covered(1e-3)  # what does not get wider: the arrows' heads
    narrow, wide = covered(4.0) - heads, covered(8.0) - heads
    assert narrow > 100 and wide == pytest.approx(2.0 * narrow, rel=0.3)


def test_an_unknown_command_is_refused(qtbot):
    """A name the widget does not have is an error, not silence."""
    view = _open(qtbot, _run())
    with pytest.raises(ValueError, match="cannot do dance"):
        view.native.do("dance")
