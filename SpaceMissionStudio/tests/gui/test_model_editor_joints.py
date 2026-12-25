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
"""Tests for the model editor's Joints tab (model editor review 2026-12,
slice S13): a joint made from the selected parts, its form, a solar
array's hinge line, undo, the Deploy slider that only moves the view,
and a deleted part leaving its joint."""

from types import SimpleNamespace

import numpy as np
import pytest

pytestmark = pytest.mark.requires_gui


def _model():
    from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig

    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", mass_kg=50.0, dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}),
        ModelPartConfig(name="panel", shape="panel", mass_kg=4.0,
                        dimensions_m={"width": 1.0, "length": 2.0, "thickness": 0.02}, position_b_m=[0.0, 1.5, 0.0])])


def _array():
    from spacemissionstudio.schema.scenario import SolarArrayConfig

    return SolarArrayConfig(name="wing +y", mass_kg=4.0, span_m=2.0, width_m=1.0, hinge_position_b=[0.0, 0.5, 0.0],
                            deploy_direction_b=[0.0, 1.0, 0.0], normal_b=[0.0, 0.0, 1.0], first_mode_hz=1.0,
                            damping_ratio=0.01)


def _editor(qtbot, devices=None):
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(_model(), spacecraft_name="sat-1", devices=devices)
    qtbot.addWidget(dialog)
    return dialog


def _devices():
    return SimpleNamespace(sensors=[], actuators=[], rf_link=None, solar_arrays=[_array()])


def test_a_new_joint_carries_the_selected_parts_and_its_angle_turns_them(qtbot):
    """New joint carries the parts selected in the list, its hinge point at
    the first one's position; the deployed angle typed in the form turns
    the panel in the derived model, as one undo step."""
    dialog = _editor(qtbot)
    tab = dialog.joints_tab
    assert "No joints yet" in tab.summary.text() and not tab.remove_button.isEnabled()
    dialog.select_part("panel")
    joint = tab.new_joint()
    assert joint.parts == ["panel"] and joint.origin_b_m == [0.0, 1.5, 0.0]
    tab.origin.fields[1].setValue(0.5)
    tab.angle_box.setValue(90.0)
    dialog.recompute_now()
    panel = next(p for p in dialog.derived.parts if p.name == "panel")
    assert panel.mesh.vertices[:, 2].max() == pytest.approx(2.0)
    assert dialog.model().joints[0].angle_deg == 90.0
    dialog.undo()
    assert dialog.model().joints[0].angle_deg == 0.0
    dialog.undo()
    dialog.undo()
    assert dialog.model().joints == []
    assert tab.list.count() == 0


def test_a_solar_arrays_hinge_or_drive_axis_sets_the_line(qtbot):
    """Solar array › root hinge takes the array's hinge point and the axis
    along its width (normal x deploy direction); the drive axis is its
    deploy direction. The joint then names the array; "Not a solar array"
    unlinks it."""
    dialog = _editor(qtbot, _devices())
    dialog.select_part("panel")
    tab = dialog.joints_tab
    tab.new_joint()
    assert tab.link_array("wing +y", "hinge")
    joint = dialog.model().joints[0]
    assert joint.solar_array == "wing +y" and joint.origin_b_m == [0.0, 0.5, 0.0]
    assert np.allclose(joint.axis_b, [-1.0, 0.0, 0.0])
    tab.link_array("wing +y", "drive")
    assert np.allclose(dialog.model().joints[0].axis_b, [0.0, 1.0, 0.0])
    tab._fill_array_menu()
    texts = [action.text() for action in tab.array_menu.actions() if not action.isSeparator()]
    assert texts[-1] == "Not a solar array" and "wing +y: root hinge (folds the panel)" in texts
    tab.link_array("", "")
    assert dialog.model().joints[0].solar_array == ""
    dialog.model().validate("sat-1")


def test_the_deploy_slider_moves_the_view_only(qtbot):
    """At 0 % the view shows each joint at its stowed angle, half way at
    half of it, at 100 % the model as it is; the model and the derived
    (applied) model never change."""
    dialog = _editor(qtbot)
    dialog.select_part("panel")
    tab = dialog.joints_tab
    joint = tab.new_joint()
    tab.origin.fields[1].setValue(0.5)
    tab.stowed_check.setChecked(True)
    tab.stowed_box.setValue(-90.0)
    assert dialog.model().joints[0].stowed_angle_deg == -90.0
    tab.set_deploy_fraction(0.0)
    assert dialog.joint_preview() == {joint.name: -90.0}
    dialog.recompute_now()
    shown = next(p for p in dialog.shown.parts if p.name == "panel")
    assert shown.mesh.vertices[:, 2].min() == pytest.approx(-2.0)
    derived = next(p for p in dialog.derived.parts if p.name == "panel")
    assert abs(derived.mesh.vertices[:, 2]).max() < 0.05
    tab.set_deploy_fraction(0.5)
    assert dialog.joint_preview() == {joint.name: -45.0} and tab.deploy_value.text() == "50 %"
    tab.set_deploy_fraction(1.0)
    dialog.recompute_now()
    assert dialog.joint_preview() is None and dialog.shown is dialog.derived
    assert dialog.model().joints[0].angle_deg == 0.0


def test_a_deleted_part_leaves_its_joint_and_an_empty_joint_goes(qtbot):
    """Deleting the only part a joint carries removes the joint too."""
    dialog = _editor(qtbot)
    dialog.select_part("panel")
    dialog.joints_tab.new_joint()
    dialog.select_part("panel")
    dialog.delete_part()
    assert dialog.model().joints == [] and dialog.joints_tab.list.count() == 0


def test_a_joint_outside_its_limits_says_so(qtbot):
    """An angle typed outside the limits is named in the summary, and the
    model's check refuses it until it is fixed."""
    from spacemissionstudio.schema.scenario import ScenarioValidationError

    dialog = _editor(qtbot)
    dialog.select_part("panel")
    tab = dialog.joints_tab
    tab.new_joint()
    tab.max_box.setValue(45.0)
    tab.angle_box.setValue(60.0)
    assert "outside the limits" in tab.summary.text()
    with pytest.raises(ScenarioValidationError):
        dialog.model().validate("sat-1")


def test_the_editor_exports_glTF_for_stk(qtbot, tmp_path):
    """The editor's export for STK writes the joints as articulations and
    names a joint's solar array as a solar panel group (review slice S15)."""
    import json

    dialog = _editor(qtbot, _devices())
    dialog.select_part("panel")
    dialog.joints_tab.new_joint()
    dialog.joints_tab.link_array("wing +y", "hinge")
    path = dialog.export_stk_gltf(tmp_path / "sat-1.gltf")
    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["extensions"]["AGI_articulations"]["articulations"][0]["name"] == "hinge"
    assert document["extensions"]["AGI_stk_metadata"]["solarPanelGroups"] == [{"name": "wing +y"}]


def test_the_groups_menu_adds_and_takes_away_a_carried_group(qtbot):
    """Ticking a group in the joint's Groups menu makes the joint carry it
    (and all its parts); unticking it takes it away again."""
    from spacemissionstudio.schema.scenario import ModelGroupConfig

    model = _model()
    model.groups.append(ModelGroupConfig("wing", [0.0, 1.0, 0.0]))
    model.parts[1].group = "wing"
    from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog

    dialog = ModelEditorDialog(model, spacecraft_name="sat-1")
    qtbot.addWidget(dialog)
    dialog.select_part("bus")
    tab = dialog.joints_tab
    tab.new_joint()
    action = next(a for a in tab.groups_menu.actions() if a.text() == "wing")
    action.setChecked(True)
    assert dialog.model().joints[0].groups == ["wing"]
    action = next(a for a in tab.groups_menu.actions() if a.text() == "wing")
    action.setChecked(False)
    assert dialog.model().joints[0].groups == []
