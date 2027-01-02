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
"""The C++ view of the model editor's and the thermal pages' figures
(decision CPP-10) in today's pages: no web page, the colours of the
figure, the words under the pointer, clicks, and the camera."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QImage, QWheelEvent
from PySide6.QtWidgets import QApplication
from shiboken6 import Shiboken

from spacemissionstudio.gui import native_model_view, native_view3d
from spacemissionstudio.gui.model_view_widget import ModelViewWidget, camera_for_view, model_spec
from spacemissionstudio.gui.thermal_map import TemperatureMap, band_of, map_spec
from spacemissionstudio.model3d.model import derive
from spacemissionstudio.schema.scenario import GravityConfig, ModelPartConfig, SpacecraftModelConfig

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "gui"))
from model_view import click, mouse, places, point_at, shown_camera, turn, wait_until_shown  # noqa: E402


@pytest.fixture(autouse=True)
def _library():
    assert native_view3d.library() is not None, "SMS_VIEW3D_LIBRARY names no library that fits"


def _derived():
    return derive(SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", mass_kg=50.0, dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}),
        ModelPartConfig(name="mast", shape="box", mass_kg=2.0, dimensions_m={"x": 0.1, "y": 0.1, "z": 0.8},
                        position_b_m=[0.0, 0.0, 0.9])]))


def _view(qtbot, size=(800, 600)) -> ModelViewWidget:
    view = ModelViewWidget()
    qtbot.addWidget(view)
    view.resize(*size)
    view.show()
    return view


def _pixels(picture: QImage) -> np.ndarray:
    """(height, width, 3) the red, green and blue of ``picture``."""
    image = picture.convertToFormat(QImage.Format.Format_RGB888)
    rows = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :3 * image.width()].reshape(image.height(), image.width(), 3).astype(int)


def _strip(values) -> TemperatureMap:
    """A square metre in the y-z plane, cut into one triangle pair, an
    element, for each of ``values`` [degC] from -y to +y."""
    count = len(values)
    y = np.linspace(-0.5, 0.5, count + 1)
    corners = [[[0.0, a, -0.5], [0.0, b, -0.5], [0.0, b, 0.5], [0.0, a, -0.5], [0.0, b, 0.5], [0.0, a, 0.5]]
               for a, b in zip(y[:-1], y[1:], strict=True)]
    return TemperatureMap(vertices=np.array(corners).reshape(-1, 3), triangle_element=np.repeat(np.arange(count), 2),
                          values_c=np.asarray(values, dtype=float), labels=[f"plate {k}" for k in range(count)],
                          edge_x=[], edge_y=[], edge_z=[], caption="A strip of plates")


def test_the_model_is_drawn_without_a_web_page_in_its_parts_colours(qtbot):
    """The C++ view takes the page's place; the bus is drawn in its own
    grey, lit, and the picture has the figure's background around it."""
    view = _view(qtbot)
    assert view.web_view is None and view.view is view.native.widget
    view.show_model(_derived())
    wait_until_shown(qtbot, view, "mast")
    said = view.native.state()
    assert said["fault"] == "" and said["traces"] == [t.name for t in view.figure.data]
    picture = _pixels(view.picture())
    assert picture.shape[:2] == (view.view.height(), view.view.width())
    x, y = places(view, [[0.5, 0.0, 0.25]])[0].round().astype(int)  # on the face towards the camera
    face, ground = picture[y, x], picture[4, 4]
    assert np.ptp(face) <= 2 and abs(face - ground).min() > 40


def test_a_view_draws_when_another_is_closed(qtbot):
    """Without a screen all views share the system's one display: closing a
    view before the next one has drawn leaves that one its pictures."""
    closed = ModelViewWidget()
    closed.show()
    closed.show_model(_derived())
    wait_until_shown(qtbot, closed)
    kept = _view(qtbot)
    Shiboken.delete(closed)
    kept.show_model(_derived())
    assert not kept.picture().isNull()


def test_a_map_has_the_colours_of_its_bands_and_names_the_element_clicked(qtbot):
    """Each element is as bright as its band's colour in the legend, seen
    from the front; pointing at one says its label and temperature, and a
    click picks it."""
    view = _view(qtbot)
    data = _strip([0.0, 10.0, 20.0, 30.0])
    view.set_view("+x")
    view.show_temperature_map(data, bands=4, edges=False)
    wait_until_shown(qtbot, view, "temperature")
    from spacemissionstudio.gui.theme.palettes import contour_band_colours

    colours = contour_band_colours(4, "Plasma")
    assert list(band_of(data.values_c, np.linspace(0.0, 30.0, 5))) == [0, 1, 2, 3]
    picture = _pixels(view.picture())
    where = places(view, [[0.0, -0.375 + 0.25 * k, 0.1] for k in range(4)])
    for (x, y), colour in zip(where, colours, strict=True):
        wanted = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
        np.testing.assert_allclose(picture[int(y), int(x)], wanted, atol=6)
    mouse(view.view, QEvent.Type.MouseMove, QPointF(*where[2]))
    assert view.native.state()["hover"] == "plate 2: 20.00 °C"
    with qtbot.waitSignal(view.element_picked, timeout=5000) as signal:
        for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
            mouse(view.view, kind, QPointF(*where[2]), Qt.MouseButton.LeftButton)
    assert signal.args == [2]


def test_what_is_hidden_is_not_found_and_a_coordinate_is_written(qtbot):
    """The centre of mass is inside the bus: the pointer finds the bus
    there. In the wireframe's place, alone, its words are its position."""
    view = _view(qtbot)
    view.show_model(_derived())
    wait_until_shown(qtbot, view, "center of mass")
    com = next(t for t in view.figure.data if t.name == "center of mass")
    at = QPointF(*places(view, [[com.x[0], com.y[0], com.z[0]]])[0])
    mouse(view.view, QEvent.Type.MouseMove, at)
    assert view.native.state()["pointed"] == "bus" and view.native.state()["hover"] == "bus"
    figure = model_spec(_derived())
    figure["data"] = [trace for trace in figure["data"] if trace["type"] != "mesh3d"]
    view.native.show(native_model_view.described(figure))
    mouse(view.view, QEvent.Type.MouseMove, QPointF(*places(view, [[com.x[0], com.y[0], com.z[0]]])[0]))
    assert view.native.state()["hover"].startswith("center of mass<br>[0, 0, 0.0346")


def test_the_users_camera_stays_until_a_view_is_asked_for(qtbot):
    """Turned and zoomed by the mouse, the camera stays when the model
    changes; parallel rays keep it as well; a standard view replaces it,
    and a double click brings that view back."""
    view = _view(qtbot)
    view.show_model(_derived())
    wait_until_shown(qtbot, view)
    turned = turn(qtbot, view)
    at = QPointF(view.view.rect().center())
    QApplication.sendEvent(view.view, QWheelEvent(at, view.view.mapToGlobal(at), at.toPoint() * 0, at.toPoint() * 0
                                                  + QPointF(0, 120).toPoint(), Qt.MouseButton.NoButton,
                                                  Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    zoomed = view.camera()
    size = {k: np.linalg.norm(list(c["eye"].values())) for k, c in (("turned", turned), ("zoomed", zoomed))}
    assert size["zoomed"] == pytest.approx(0.92 * size["turned"])
    view.set_wireframe(True)
    assert shown_camera(qtbot, view)["eye"] == zoomed["eye"]
    view.set_orthographic(True)
    camera = shown_camera(qtbot, view)
    assert camera["eye"] == zoomed["eye"] and camera["projection"]["type"] == "orthographic"
    view.set_view("+z")
    assert shown_camera(qtbot, view)["eye"]["z"] == pytest.approx(camera_for_view("+z")["eye"]["z"])
    turn(qtbot, view)
    mouse(view.view, QEvent.Type.MouseButtonDblClick, at, Qt.MouseButton.LeftButton)
    assert view.camera()["eye"] == pytest.approx(camera_for_view("+z")["eye"])


def test_a_turned_handle_is_found_in_parallel_rays_too(qtbot):
    """With an orthographic projection the pointer finds what is drawn
    under it: a move cone, and a turn marker's own direction."""
    view = _view(qtbot)
    view.enable_editing()
    view.set_handles(True)
    view.show_model(_derived(), "mast")
    view.set_orthographic(True)
    done = []
    view.handle_clicked.connect(done.append)
    click(qtbot, view, "handle move +x")
    click(qtbot, view, "handle turn z", point=1)
    assert done == ["move +x", "turn -z"]
    point_at(qtbot, view, "handle move +x")
    assert view.native.state()["hover"] == "Move along +x"


def test_a_figure_that_makes_no_sense_is_refused_or_drawn_empty(qtbot):
    """Text that is no figure raises; a corner that is not there leaves the
    mesh out and does not reach the graphics card."""
    view = _view(qtbot)
    with pytest.raises(ValueError, match="cannot read"):
        view.native.show((b"[1, 2]", np.zeros(1), np.zeros(1, dtype=np.int64)))
    text, values, starts = native_model_view.described(map_spec(_strip([1.0, 2.0])))
    mesh = json.loads(text)["traces"][0]
    values = values.copy()
    values[starts[mesh["triangles"]["array"]]] = 1.0e6
    view.native.show((text, values, starts))
    wait_until_shown(qtbot, view, "temperature")
    mouse(view.view, QEvent.Type.MouseMove, QPointF(view.view.rect().center()))
    assert view.native.state()["pointed"] == "" and view.native.state()["fault"] == ""


def test_the_generate_dialog_opens_with_a_preview_large_enough_to_see(qtbot):
    from spacemissionstudio.gui.thermal_generate_dialog import GenerateThermalDialog
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.scenarios.catalog import TEMPLATES_DIR

    scenario = load_scenario(TEMPLATES_DIR / "33_microsat_thermal.json")
    dialog = GenerateThermalDialog(scenario.spacecraft[0], replaces=True)
    qtbot.addWidget(dialog)
    dialog.show()
    assert dialog.preview.native is not None
    # the width it asks for: the offscreen platform's screen is only 800 pixels wide, and cuts it
    assert dialog.sizeHint().width() >= 1200  # [px]; 645 before
    assert dialog.preview.view.height() >= 200  # [px]; 60 before
    qtbot.waitUntil(lambda: not dialog.busy(), timeout=60000)


def test_a_saved_satellite_has_the_picture_of_the_side_it_was_turned_to(qtbot, monkeypatch, tmp_path):
    """Save to the gallery: the picture, on a transparent ground, is drawn
    from where the user turned the 3D view, and the gallery shows it."""
    from spacemissionstudio.engine import own_satellites
    from spacemissionstudio.engine import satellite_gallery as gallery
    from spacemissionstudio.gui.satellite_save_dialog import SaveSatelliteDialog

    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path))
    spacecraft = gallery.new_spacecraft(gallery.BY_KEY["earth-observation-150"].variants[0], "eo-1")
    setup = gallery.Setup(gravity=GravityConfig(third_body_perturbers=["sun"]))  # its arrays turn to the Sun
    pictures, views = [], []
    for name, move in (("As it opens", 0.0), ("Turned", 90.0)):  # [px] how far the mouse turns it
        dialog = SaveSatelliteDialog(spacecraft, setup)
        qtbot.addWidget(dialog)
        dialog.show()
        view, left = dialog._native.widget, Qt.MouseButton.LeftButton
        qtbot.waitUntil(lambda native=dialog._native: native.state()["room"][0] > 0, timeout=10000)  # [ms]
        if move:
            middle = QPointF(view.rect().center())
            mouse(view, QEvent.Type.MouseButtonPress, middle, left, left)
            mouse(view, QEvent.Type.MouseMove, middle + QPointF(move, 0.0), held=left)
            mouse(view, QEvent.Type.MouseButtonRelease, middle + QPointF(move, 0.0), left)
        dialog.name_edit.setText(name)
        dialog.accept()
        picture = QImage(str(dialog.satellite.picture))
        assert picture.hasAlphaChannel() and picture.pixelColor(0, 0).alpha() == 0
        assert picture.pixelColor(picture.width() // 2, picture.height() // 2).alpha() == 255
        pictures.append(picture)
        views.append(np.array(dialog.satellite.view))
    assert pictures[0].size() == pictures[1].size() and pictures[0] != pictures[1]
    angle = np.degrees(np.arccos(views[0] @ views[1] / np.linalg.norm(views[0]) / np.linalg.norm(views[1])))
    assert angle > 10.0  # [deg]
    assert [satellite.name for satellite in own_satellites.listed()[0]] == ["As it opens", "Turned"]
