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
"""Tests for the rest of the 3D model view's slice S4 (model editor
review 2026-12): the section through the parts, part labels, the grid,
the move and turn handles on the selected part, and Larger view."""

import json

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui


def _model():
    from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig

    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", mass_kg=50.0, dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}),
        ModelPartConfig(name="mast", shape="box", mass_kg=2.0, dimensions_m={"x": 0.1, "y": 0.1, "z": 0.8},
                        position_b_m=[0.0, 0.0, 0.9])])


def _names(figure):
    return [trace.name for trace in figure.data]


def _areas_and_normals(vertices, triangles):
    v = np.asarray(vertices)[np.asarray(triangles)]
    cross = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    return 0.5 * np.linalg.norm(cross, axis=1), 0.5 * cross


def test_a_section_keeps_one_side_and_cuts_the_crossed_triangles():
    """A unit box cut at x = 0 keeps its -x face and half of the four
    sides (area 3 m²), every kept point on the kept side, the triangles'
    winding kept (the area-weighted normals add up to the -x face's), and
    the cut's outline is the 4 m around the plane. Keep the other side:
    the +x half."""
    from spacemissionstudio.model3d import shapes
    from spacemissionstudio.model3d.section import clip

    box = shapes.mesh("box", {"x": 1.0, "y": 1.0, "z": 1.0})
    cut = clip(box.vertices, box.triangles, "x", 0.0)
    areas, weighted = _areas_and_normals(cut.vertices, cut.triangles)
    assert areas.sum() == pytest.approx(3.0)
    assert np.allclose(weighted.sum(axis=0), [-1.0, 0.0, 0.0])
    used = cut.vertices[np.unique(cut.triangles)]
    assert used[:, 0].max() <= 1e-12
    assert np.allclose(cut.outline[:, :, 0], 0.0)
    assert np.linalg.norm(cut.outline[:, 1] - cut.outline[:, 0], axis=1).sum() == pytest.approx(4.0)
    other = clip(box.vertices, box.triangles, "x", 0.0, keep_above=True)
    _, weighted = _areas_and_normals(other.vertices, other.triangles)
    assert np.allclose(weighted.sum(axis=0), [1.0, 0.0, 0.0])
    assert len(clip(box.vertices, box.triangles, "z", 2.0).triangles) == 12  # the plane misses: all kept
    assert len(clip(box.vertices, box.triangles, "z", -2.0).triangles) == 0
    with pytest.raises(ValueError):
        clip(box.vertices, box.triangles, "w", 0.0)


def test_the_grid_spacing_is_one_two_or_five_times_a_power_of_ten():
    """About ten lines across the model, at a round spacing."""
    from spacemissionstudio.gui.model_view_widget import nice_step

    assert nice_step(1.0) == pytest.approx(0.1)
    assert nice_step(1.5) == pytest.approx(0.2)
    assert nice_step(3.0) == pytest.approx(0.5)
    assert nice_step(40.0) == pytest.approx(5.0)


def test_the_figure_draws_labels_grid_section_and_handles():
    """Labels name each shown part above it; the grid lies in z = 0 and
    says its spacing; a section cuts every part and outlines the cut; the
    handles sit on the selected part only, six move cones that name their
    move and two turn markers per axis."""
    from spacemissionstudio.gui.model_view_widget import HANDLES, model_figure
    from spacemissionstudio.model3d.model import derive

    derived = derive(_model())
    plain = _names(model_figure(derived, selected="mast"))
    assert not [name for name in plain if name in ("grid", "part labels") or name.startswith("handle")]
    figure = model_figure(derived, selected="mast", labels=True, grid=True, section=("y", 0.0, False),
                          handles=True)
    names = _names(figure)
    labels = next(t for t in figure.data if t.name == "part labels")
    assert list(labels.text) == ["bus", "mast"] and labels.z[1] > 1.3
    grid = next(t for t in figure.data if t.name == "grid")
    assert np.nanmax(np.abs(np.asarray(grid.z, dtype=float))) == 0.0
    assert next(t for t in figure.data if t.name == "grid spacing").text[0] == "grid 0.2 m"
    assert "bus section" in names and "mast section" in names
    bus = next(t for t in figure.data if t.name == "bus")
    assert max(bus.y) <= 1e-12 and min(bus.y) == pytest.approx(-0.5)
    moves = [t.meta["handle"] for t in figure.data if t.name.startswith("handle move")]
    turns = [d for t in figure.data if t.name.startswith("handle turn") for d in t.customdata]
    assert sorted(moves + turns) == sorted(HANDLES)
    plus_z = next(t for t in figure.data if t.name == "handle move +z")
    assert min(plus_z.z) > 1.3  # beyond the mast's top at 1.3 m
    assert not [n for n in _names(model_figure(derived, handles=True)) if n.startswith("handle")]


def test_a_handle_moves_or_turns_the_selected_part_with_undo(qtbot):
    """A move handle moves the selected part one move step along its body
    axis, a turn handle turns it one turn step about it (the steps under
    the view's bar); each is one undo step. A part in a turned group moves
    along the body axis, not the group's."""
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    dialog.parts_list.setCurrentRow(1)
    dialog.view.move_step.setValue(0.25)
    dialog.view.turn_step.setValue(30.0)
    assert dialog.use_handle("move -x")
    assert dialog.selected_part().position_b_m == pytest.approx([-0.25, 0.0, 0.9])
    assert dialog.use_handle("turn +z")
    assert dialog.selected_part().rotation_deg == pytest.approx([0.0, 0.0, 30.0])
    assert not dialog.use_handle("spin +z")
    dialog.undo()
    assert dialog.model().parts[1].rotation_deg == pytest.approx([0.0, 0.0, 0.0])
    dialog.undo()
    assert dialog.model().parts[1].position_b_m == pytest.approx([0.0, 0.0, 0.9])

    from spacemissionstudio.schema.scenario import ModelGroupConfig

    model = _model()
    model.groups = [ModelGroupConfig(name="arm", rotation_deg=[0.0, 0.0, 90.0])]  # its x is the body's y
    model.parts[1].group = "arm"
    grouped = ModelEditorDialog(model, spacecraft_name="sat-1")
    qtbot.addWidget(grouped)
    grouped.select_part("mast")
    grouped.view.move_step.setValue(0.25)
    before = np.array(grouped._body_pose(grouped.selected_part())[0])
    grouped.use_handle("move +x")
    after = np.array(grouped._body_pose(grouped.selected_part())[0])
    assert np.allclose(after - before, [0.25, 0.0, 0.0])
    assert grouped.selected_part().position_b_m == pytest.approx([0.0, -0.25, 0.9])


def test_the_handles_show_only_on_the_deployed_model(qtbot):
    """Tools › Move and turn handles draws them on the selected part and
    shows the steps under the bar; while the Stowed tab shows the stowed
    model they are not drawn (they move the deployed placement)."""
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.parts_list.setCurrentRow(0)
    view = dialog.view
    assert view.tool_row.isHidden()
    view.handles_action.trigger()
    assert view.move_step.isVisibleTo(view) and "handle move +x" in _names(view.figure)
    view.handles_allowed = False
    view.show_model(dialog.shown, "bus")
    assert "handle move +x" not in _names(view.figure)
    dialog._redraw()  # the deployed model shown again: the editor allows them
    assert "handle move +x" in _names(view.figure)


def test_the_section_row_moves_and_flips_the_plane(qtbot):
    """Tools › Section › Cut across z starts at the model's middle and
    shows where the plane is under the bar; the field moves it, Keep the
    other side flips it, No section takes it away."""
    from spacemissionstudio.gui.model_view_widget import ModelViewWidget
    from spacemissionstudio.model3d.model import derive

    view = ModelViewWidget()
    qtbot.addWidget(view)
    view.show_model(derive(_model()))
    assert [a.text() for a in view.tools_menu.actions() if not a.isSeparator()] == ["Part labels", "Grid", "Section"]
    view.section_actions["z"].trigger()
    assert view.section() == ("z", pytest.approx(0.4), False)  # the box spans -0.5 to 1.3 m
    assert view.section_offset.isVisibleTo(view) and view.section_offset.value() == pytest.approx(0.4)
    view.section_offset.setValue(1.0)
    view.flip_section_action.trigger()
    assert view.section() == ("z", 1.0, True)
    mast = next(t for t in view.figure.data if t.name == "mast")
    assert min(mast.z) == pytest.approx(1.0)
    view.section_actions[""].trigger()
    assert view.section() is None and view.tool_row.isHidden()


def test_larger_view_gives_the_view_the_window_and_back(qtbot):
    """Tools › Larger view (M) hides the parts list, the form and the
    bottom tabs; again brings them back, but the tabs stay hidden when
    the Spacecraft model area asked for that (its Parts page)."""
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.view.larger_view_action.trigger()
    assert dialog.larger_view()
    assert dialog._form_area.isHidden() and dialog.bottom_tabs.isHidden() and dialog.parts_list.isHidden() is False
    assert not dialog.parts_list.isVisible()
    dialog.view.larger_view_action.trigger()
    assert dialog._form_area.isVisible() and dialog.bottom_tabs.isVisible() and dialog.parts_list.isVisible()
    dialog.set_tabs_shown(False)
    dialog.set_larger_view(True)
    dialog.set_larger_view(False)
    assert dialog.bottom_tabs.isHidden() and not dialog.view.larger_view_action.isChecked()


def test_a_click_on_a_handle_in_the_page_moves_the_part(qtbot):
    """End to end: a click on a move cone, or on a turn marker, in the
    page reaches the editor, which moves or turns the selected part."""
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    dialog.show()
    dialog.parts_list.setCurrentRow(1)
    view = dialog.view
    view.set_handles(True)
    qtbot.waitUntil(lambda: view._ready, timeout=30000)

    def js(script):
        out = []
        view.web_view.page().runJavaScript(script, 0, out.append)
        qtbot.waitUntil(lambda: bool(out), timeout=20000)
        return out[0]

    qtbot.waitUntil(lambda: js("(document.getElementById('model-view').data || []).some("
                               "function(t) { return t.name === 'handle move +y'; })"), timeout=30000)
    names = json.loads(js("JSON.stringify(document.getElementById('model-view').data.map(function(t) "
                          "{ return t.name; }))"))
    js("var gd = document.getElementById('model-view'); "
       f"gd.emit('plotly_click', {{points: [{{data: gd.data[{names.index('handle move +y')}]}}]}}); 1")
    qtbot.waitUntil(lambda: dialog.selected_part().position_b_m[1] == pytest.approx(0.05), timeout=10000)
    turn = names.index("handle turn x")
    js("var gd = document.getElementById('model-view'); "
       f"gd.emit('plotly_click', {{points: [{{data: gd.data[{turn}], customdata: 'turn -x'}}]}}); 1")
    qtbot.waitUntil(lambda: dialog.selected_part().rotation_deg[0] == pytest.approx(-15.0), timeout=10000)
