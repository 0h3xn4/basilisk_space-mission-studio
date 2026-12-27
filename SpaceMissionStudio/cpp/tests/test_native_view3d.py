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
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QMouseEvent, QWheelEvent
from PySide6.QtWidgets import QApplication

from spacemissionstudio import api
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.gui import native_view3d
from spacemissionstudio.gui.mission_view_widget import MissionViewWidget

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "gui"))
from run_view import state, wait_until_drawn, wait_until_ready  # noqa: E402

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


def test_an_unknown_command_is_refused(qtbot):
    """A name the widget does not have is an error, not silence."""
    view = _open(qtbot, _run())
    with pytest.raises(ValueError, match="cannot do dance"):
        view.native.do("dance")
