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
"""Tests for the 3D model view's picking and view tools (model editor
review 2026-12, slice S4: ME-05, ME-08, the axis labels of ME-14): a
click on a part names it, the standard views and Fit set the camera, the
Display menu's projection, wireframe and facet normals, the outline of a
hidden selected part, and labels the scene does not cut."""

import json

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui


def _model(visible=True):
    from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig

    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", mass_kg=50.0, dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}),
        ModelPartConfig(name="mast", shape="box", mass_kg=2.0, dimensions_m={"x": 0.1, "y": 0.1, "z": 0.8},
                        position_b_m=[0.0, 0.0, 0.9], visible=visible)])


def _derived(visible=True):
    from spacemissionstudio.model3d.model import derive

    return derive(_model(visible))


def _trace(figure, name):
    return next(trace for trace in figure.data if trace.name == name)


def _points(trace):
    return np.column_stack([np.asarray(trace.x, dtype=float), np.asarray(trace.y, dtype=float),
                            np.asarray(trace.z, dtype=float)])


def test_the_axis_labels_have_room_in_the_scene():
    """ME-14: with no part, each axis label sat on the scene's box (its
    tip at the end of one range, at the start of the others) and was cut.
    The scene now reaches beyond each tip and below zero on every axis."""
    from spacemissionstudio.model3d.model import derive
    from spacemissionstudio.gui.model_view_widget import model_figure
    from spacemissionstudio.schema.scenario import SpacecraftModelConfig

    figure = model_figure(derive(SpacecraftModelConfig(parts=[])))
    every = np.vstack([_points(trace) for trace in figure.data])
    for axis, label in enumerate("xyz"):
        tip = _points(_trace(figure, f"{label} axis"))[1, axis]
        assert np.nanmax(every[:, axis]) >= 1.2 * tip
        assert np.nanmin(every[:, axis]) <= -0.1 * tip


def test_the_standard_views_look_along_the_body_axes():
    """Each standard view looks from its body axis (or from +x+y+z) at
    the model's centre, at the distance that shows the whole model; the
    top and bottom views keep +y up, the others +z."""
    from spacemissionstudio.gui.model_view_widget import FIT_DISTANCE, STANDARD_VIEWS, camera_for_view

    assert list(STANDARD_VIEWS) == ["+x", "-x", "+y", "-y", "+z", "-z", "iso"]
    for name, expected in (("+x", [1, 0, 0]), ("-y", [0, -1, 0]), ("+z", [0, 0, 1]), ("-z", [0, 0, -1])):
        camera = camera_for_view(name)
        eye = np.array([camera["eye"][k] for k in "xyz"])
        assert np.allclose(eye, FIT_DISTANCE * np.array(expected))
        assert camera["center"] == {"x": 0.0, "y": 0.0, "z": 0.0}
        assert camera["up"] == ({"x": 0.0, "y": 1.0, "z": 0.0} if "z" in name else {"x": 0.0, "y": 0.0, "z": 1.0})
    iso = camera_for_view("iso")["eye"]
    assert iso["x"] == pytest.approx(iso["y"]) == pytest.approx(iso["z"]) == pytest.approx(FIT_DISTANCE / np.sqrt(3))


def test_fit_keeps_the_direction_and_shows_the_whole_model():
    """Fit moves the camera to the fitting distance in the direction it
    looks from, re-centred; without a camera it starts from Plotly's."""
    from spacemissionstudio.gui.model_view_widget import FIT_DISTANCE, fitted_camera

    turned = {"eye": {"x": 0.2, "y": 0.0, "z": 0.1}, "up": {"x": 0.0, "y": 1.0, "z": 0.0},
              "center": {"x": 0.3, "y": -0.2, "z": 0.0}}
    fitted = fitted_camera(turned)
    eye = np.array([fitted["eye"][k] for k in "xyz"])
    assert np.linalg.norm(eye) == pytest.approx(FIT_DISTANCE)
    assert np.allclose(eye / np.linalg.norm(eye), np.array([0.2, 0.0, 0.1]) / np.hypot(0.2, 0.1))
    assert fitted["up"] == turned["up"] and fitted["center"] == {"x": 0.0, "y": 0.0, "z": 0.0}
    start = fitted_camera(None)["eye"]
    assert start["x"] == pytest.approx(1.25) and start["z"] == pytest.approx(1.25)


def test_the_wireframe_draws_a_boxs_twelve_edges_not_its_diagonals():
    """A box is 12 triangles; its wireframe is its 12 edges, also when
    each triangle has vertices of its own (as in many .obj files)."""
    from spacemissionstudio.gui.model_view_widget import feature_edges
    from spacemissionstudio.model3d import shapes

    box = shapes.mesh("box", {"x": 1.0, "y": 2.0, "z": 3.0})
    edges = feature_edges(box.vertices, box.triangles)
    assert edges.shape == (12, 2, 3)
    lengths = sorted(np.round(np.linalg.norm(edges[:, 1] - edges[:, 0], axis=1), 9))
    assert lengths == [1.0] * 4 + [2.0] * 4 + [3.0] * 4
    loose = box.vertices[box.triangles].reshape(-1, 3)
    assert feature_edges(loose, np.arange(len(loose)).reshape(-1, 3)).shape == (12, 2, 3)
    assert feature_edges(np.zeros((0, 3)), np.zeros((0, 3), dtype=int)).shape == (0, 2, 3)


def test_the_figure_carries_the_view_and_the_display_options():
    """The camera and projection are in the layout, the revision is
    Plotly's uirevision, each part's mesh names its part for a click, the
    wireframe adds each part's edges over faint faces and the normals add
    an arrow per facet from its centroid along its outward normal."""
    from spacemissionstudio.gui.model_view_widget import camera_for_view, model_figure

    derived = _derived()
    plain = model_figure(derived)
    assert plain.layout.scene.camera.projection.type == "perspective"
    assert _trace(plain, "bus").meta == {"part": "bus"} and _trace(plain, "bus").opacity == 1.0
    assert not [t for t in plain.data if t.name in ("bus edges", "facet normals")]
    camera = camera_for_view("+y")
    figure = model_figure(derived, camera=camera, orthographic=True, wireframe=True, normals=True, revision=3)
    assert figure.layout.uirevision != plain.layout.uirevision
    assert figure.layout.scene.camera.projection.type == "orthographic"
    assert figure.layout.scene.camera.eye.y == pytest.approx(camera["eye"]["y"])
    assert _trace(figure, "bus").opacity < 0.5
    assert len(_trace(figure, "bus edges").x) == 3 * 12  # 12 edges: two ends and a gap each
    normals = _points(_trace(figure, "facet normals")).reshape(-1, 3, 3)
    assert len(normals) == len(derived.faces)
    for (start, tip, _gap), face in zip(normals, derived.faces):
        assert np.allclose(start, face.centroid_m)
        direction = tip - start
        assert np.allclose(direction / np.linalg.norm(direction), face.normal)


def test_a_selected_hidden_part_is_outlined():
    """ME-08: a hidden part that is selected showed nowhere while the
    others faded; now its bounding box is drawn dashed."""
    from spacemissionstudio.gui.model_view_widget import model_figure

    figure = model_figure(_derived(visible=False), selected="mast")
    assert "mast" not in [t.name for t in figure.data]
    outline = _trace(figure, "mast (hidden)")
    assert outline.line.dash == "dash"
    corners = _points(outline)
    assert np.allclose(np.nanmin(corners, axis=0), [-0.05, -0.05, 0.5])
    assert np.allclose(np.nanmax(corners, axis=0), [0.05, 0.05, 1.3])
    assert "mast (hidden)" not in [t.name for t in model_figure(_derived(visible=False), selected="bus").data]


def test_the_page_messages_are_read():
    """The page's title carries a pick or a camera as JSON; anything else
    is ignored."""
    from spacemissionstudio.gui.model_view_widget import CAMERA_MESSAGE, PICK_MESSAGE, parse_message

    assert parse_message(PICK_MESSAGE + json.dumps("panel | +y") + "|7") == (PICK_MESSAGE, "panel | +y")
    assert parse_message(CAMERA_MESSAGE + '{"eye": {"x": 1}}|2') == (CAMERA_MESSAGE, {"eye": {"x": 1}})
    assert parse_message("model.html") is None
    assert parse_message(PICK_MESSAGE + "{not json|3") is None


def _js(qtbot, view, script):
    out = []
    view.web_view.page().runJavaScript(script, 0, out.append)
    qtbot.waitUntil(lambda: bool(out), timeout=20000)
    return out[0]


def _shown_view(qtbot, derived=None):
    from spacemissionstudio.gui.model_view_widget import ModelViewWidget

    view = ModelViewWidget()
    qtbot.addWidget(view)
    view.resize(640, 480)
    view.show()
    view.show_model(derived or _derived())
    qtbot.waitUntil(lambda: view._ready, timeout=30000)
    qtbot.waitUntil(lambda: _js(qtbot, view, "!!(document.getElementById('model-view').data || []).length"),
                    timeout=30000)
    return view


def _shown_camera(qtbot, view):
    return json.loads(_js(qtbot, view, "JSON.stringify(document.getElementById('model-view')"
                                       "._fullLayout.scene.camera)"))


def test_a_click_on_a_part_names_the_part(qtbot):
    """ME-05: a click on a part's mesh in the view emits part_picked with
    its name; a click on anything else (an axis) emits nothing."""
    view = _shown_view(qtbot)
    picked = []
    view.part_picked.connect(picked.append)
    click = "var gd = document.getElementById('model-view'); gd.emit('plotly_click', {points: [{data: gd.data[%d]}]}); 1"
    names = [trace.name for trace in view.figure.data]
    _js(qtbot, view, click % names.index("x axis"))
    with qtbot.waitSignal(view.part_picked, timeout=10000) as signal:
        _js(qtbot, view, click % names.index("mast"))
    assert signal.args == ["mast"] and picked == ["mast"]


def test_the_view_bar_sets_the_camera_and_fit_keeps_the_turned_direction(qtbot):
    """A standard view's button shows that view on the page; a camera
    the user turns to is remembered, and Fit keeps its direction at the
    fitting distance. With the view focused (as after a click in it), the
    keys 1 to 7 and F do the same."""
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.model_view_widget import FIT_DISTANCE

    view = _shown_view(qtbot)
    view.view_actions["+z"].trigger()
    qtbot.waitUntil(lambda: abs(_shown_camera(qtbot, view)["eye"]["z"] - FIT_DISTANCE) < 1e-6, timeout=20000)
    turned = {"eye": {"x": 0.0, "y": -0.5, "z": 0.2}, "up": {"x": 0.0, "y": 0.0, "z": 1.0},
              "center": {"x": 0.1, "y": 0.0, "z": 0.0}}
    _js(qtbot, view, "Plotly.relayout(document.getElementById('model-view'), "
                     f"{{'scene.camera': {json.dumps(turned)}}}); 1")
    qtbot.waitUntil(lambda: view.camera() is not None and view.camera()["eye"]["y"] == -0.5, timeout=20000)
    view.activateWindow()
    qtbot.waitActive(view)
    view.web_view.setFocus()
    qtbot.waitUntil(lambda: view.isAncestorOf(QApplication.focusWidget()), timeout=10000)
    qtbot.keyClick(QApplication.focusWidget(), "f")

    def fitted():
        eye = _shown_camera(qtbot, view)["eye"]
        return (abs(np.linalg.norm([eye["x"], eye["y"], eye["z"]]) - FIT_DISTANCE) < 1e-6 and eye["y"] < 0
                and abs(eye["x"]) < 1e-9)
    qtbot.waitUntil(fitted, timeout=20000)
    qtbot.keyClick(QApplication.focusWidget(), "2")  # the second view, -x
    qtbot.waitUntil(lambda: _shown_camera(qtbot, view)["eye"]["x"] == pytest.approx(-FIT_DISTANCE), timeout=20000)


def test_the_display_menu_switches_projection_wireframe_and_normals(qtbot):
    """Display › Orthographic, Wireframe and Facet normals change the
    drawn figure, and their menu entries show the state."""
    view = _shown_view(qtbot)
    assert [action.text() for action in view.display_menu.actions()] == ["Orthographic", "Wireframe",
                                                                          "Facet normals"]
    view.orthographic_action.trigger()
    assert view.figure.layout.scene.camera.projection.type == "orthographic"
    qtbot.waitUntil(lambda: _shown_camera(qtbot, view)["projection"]["type"] == "orthographic", timeout=20000)
    view.wireframe_action.trigger()
    view.set_normals(True)
    assert view.normals_action.isChecked()
    names = [trace.name for trace in view.figure.data]
    assert "bus edges" in names and "facet normals" in names
    view.wireframe_action.trigger()
    assert "bus edges" not in [trace.name for trace in view.figure.data]


def test_a_part_picked_in_the_editors_view_is_selected_in_its_list(qtbot):
    """ME-05 end to end: a click on a part in the model editor's view
    selects that part in the list, so its form shows."""
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.parts_list.setCurrentRow(0)
    view = dialog.view
    qtbot.waitUntil(lambda: view._ready, timeout=30000)
    qtbot.waitUntil(lambda: _js(qtbot, view, "!!(document.getElementById('model-view').data || []).length"),
                    timeout=30000)
    index = [trace.name for trace in view.figure.data].index("mast")
    _js(qtbot, view, "var gd = document.getElementById('model-view'); "
                     f"gd.emit('plotly_click', {{points: [{{data: gd.data[{index}]}}]}}); 1")
    qtbot.waitUntil(lambda: dialog.selected_part() is not None and dialog.selected_part().name == "mast",
                    timeout=10000)
