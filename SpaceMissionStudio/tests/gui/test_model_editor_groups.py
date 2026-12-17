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

"""The 3D model editor's groups (model editor review slice S12, ME-11):
the Groups tab, the part form's Group choice, several parts selected and
changed at once, and the placement helpers on a part in a group."""

import numpy as np
import pytest

from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig

pytestmark = pytest.mark.requires_gui


def _model() -> SpacecraftModelConfig:
    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=100.0),
        ModelPartConfig(name="panel +y", shape="panel", dimensions_m={"width": 1.0, "length": 2.0, "thickness": 0.03},
                        mass_kg=6.0, distribution="shell", position_b_m=[0.0, 1.5, 0.0]),
        ModelPartConfig(name="hinge +y", shape="box", dimensions_m={"x": 0.1, "y": 0.1, "z": 0.1}, mass_kg=0.5,
                        position_b_m=[0.0, 0.55, 0.0])])


def _editor(qtbot):
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    return dialog


def _select(dialog, *names) -> None:
    rows = [[p.name for p in dialog.model().parts].index(name) for name in names]
    dialog.parts_list.setCurrentRow(rows[0])
    for row in rows[1:]:
        dialog.parts_list.item(row).setSelected(True)


def _body_vertices(dialog, name):
    dialog.recompute_now()
    return next(p for p in dialog.derived.parts if p.name == name).mesh.vertices.copy()


def test_new_group_from_the_selected_parts_keeps_them_in_place(qtbot):
    """New group takes the selected parts; they do not move, the list and
    tree show the group, and one undo takes it all back."""
    dialog = _editor(qtbot)
    before = _body_vertices(dialog, "panel +y")
    _select(dialog, "panel +y", "hinge +y")
    assert [p.name for p in dialog.selected_parts()] == ["panel +y", "hinge +y"]
    group = dialog.groups_tab.group_selected("wing +y")
    assert group.name == "wing +y"
    assert [p.group for p in dialog.model().parts] == ["", "wing +y", "wing +y"]
    assert "in wing +y" in dialog.parts_list.item(1).text()
    assert dialog.groups_tab.tree.topLevelItem(0).childCount() == 2
    assert np.allclose(_body_vertices(dialog, "panel +y"), before, atol=1e-9)
    dialog.undo()
    assert dialog.model().groups == [] and {p.group for p in dialog.model().parts} == {""}


def test_moving_the_group_moves_its_parts(qtbot):
    """A group's position typed in the Groups tab moves every part in it;
    the parts' own fields stay as they are (they are in the group's frame)."""
    dialog = _editor(qtbot)
    _select(dialog, "panel +y", "hinge +y")
    dialog.groups_tab.group_selected("wing")
    start = _body_vertices(dialog, "hinge +y")
    tab = dialog.groups_tab
    tab.position.fields[2].setValue(tab.position.fields[2].value() + 0.25)
    assert np.allclose(_body_vertices(dialog, "hinge +y"), start + [0.0, 0.0, 0.25], atol=1e-9)
    assert dialog.model().parts[2].position_b_m == pytest.approx([0.0, 0.55 - 1.025, 0.0])


def test_the_group_choice_in_the_part_form(qtbot):
    """The part form's Group puts the part in a group where it is, as one
    undo step; its fields then show the pose in the group's frame."""
    dialog = _editor(qtbot)
    _select(dialog, "panel +y")
    dialog.groups_tab.group_selected("wing")
    dialog.select_part("hinge +y")
    combo = dialog.part_widgets["group"]
    combo.setCurrentIndex(combo.findData("wing"))
    qtbot.waitUntil(lambda: dialog.model().parts[2].group == "wing")
    assert [b.value() for b in dialog.part_widgets["position_b_m"]] == pytest.approx([0.0, -0.95, 0.0])
    dialog.undo()
    assert dialog.model().parts[2].group == ""
    assert dialog.model().parts[2].position_b_m == pytest.approx([0.0, 0.55, 0.0])


def test_bulk_edit_hides_and_sets_the_material_in_one_step(qtbot):
    """The Selected parts menu changes every selected part: Hide, then a
    material, each one undo step; the menu lists the model's groups."""
    dialog = _editor(qtbot)
    _select(dialog, "panel +y", "hinge +y")
    assert dialog.bulk_set("visible", False, "Hide") == 2
    assert [p.visible for p in dialog.model().parts] == [True, False, False]
    assert dialog.bulk_set("material", "aluminium", "Material") == 2
    dialog.undo()
    assert [p.material for p in dialog.model().parts][1:] == ["", ""]
    assert [p.visible for p in dialog.model().parts] == [True, False, False]
    dialog.groups_tab.group_selected("wing")
    dialog._fill_bulk_menu()
    into = next(a.menu() for a in dialog.bulk_menu.actions() if a.text() == "Put in group")
    assert [a.text() for a in into.actions()] == ["(no group)", "wing", "New group"]


def test_the_filter_hides_rows_but_keeps_their_places(qtbot):
    """Filter parts hides the rows that do not match (name, shape or
    group) without moving them: a row is still its part's index."""
    dialog = _editor(qtbot)
    dialog.parts_filter.setText("+Y")
    assert [dialog.parts_list.isRowHidden(row) for row in range(3)] == [True, False, False]
    dialog.parts_filter.setText("box")
    assert [dialog.parts_list.isRowHidden(row) for row in range(3)] == [False, True, False]
    dialog.parts_filter.clear()
    assert not any(dialog.parts_list.isRowHidden(row) for row in range(3))


def test_placement_helpers_work_in_the_body_frame_for_a_grouped_part(qtbot):
    """Turn and mirror on a part in a turned group act about the body
    axes, as for a part in no group; the copy stays in the group."""
    dialog = _editor(qtbot)
    _select(dialog, "panel +y", "hinge +y")
    dialog.groups_tab.group_selected("wing")
    group = dialog._model.groups[0]  # the editor's own model, not a copy
    group.rotation_deg = [0.0, 0.0, 90.0]
    group.position_b_m = [0.3, 1.0, 0.0]
    dialog.groups_tab.refresh()
    dialog.select_part("panel +y")  # 1 m x 2 m x 30 mm: a quarter turn changes its corners
    before = _body_vertices(dialog, "panel +y")
    assert dialog.turn_part(90.0, "x")
    turned = _body_vertices(dialog, "panel +y")
    centre = before.mean(axis=0)
    expected = (before - centre) @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]]).T + centre
    assert not np.allclose(np.sort(turned, axis=0), np.sort(before, axis=0), atol=1e-3)
    assert np.allclose(np.sort(turned, axis=0), np.sort(expected, axis=0), atol=1e-9)
    twin = dialog.mirror_part("y")
    assert twin.group == "wing" and twin.name == "panel -y"
    image = _body_vertices(dialog, "panel -y")
    assert np.allclose(np.sort(image * [1, -1, 1], axis=0), np.sort(turned, axis=0), atol=1e-9)


def test_ungroup_and_mirror_copy_from_the_tab(qtbot):
    """Mirror copy adds the mirrored group with its parts; Remove group takes a
    group apart with its parts where they were."""
    dialog = _editor(qtbot)
    _select(dialog, "panel +y", "hinge +y")
    dialog.groups_tab.group_selected("wing +y")
    twin = dialog.groups_tab.mirror_current("y")
    assert twin.name == "wing -y"
    assert [p.name for p in dialog.model().parts][3:] == ["panel -y", "hinge -y"]
    assert np.allclose(_body_vertices(dialog, "panel -y").mean(axis=0), [0.0, -1.5, 0.0], atol=1e-9)
    assert dialog.groups_tab.current_group().name == "wing -y"
    assert dialog.groups_tab.ungroup_current()
    assert [g.name for g in dialog.model().groups] == ["wing +y"]
    assert np.allclose(_body_vertices(dialog, "panel -y").mean(axis=0), [0.0, -1.5, 0.0], atol=1e-9)
