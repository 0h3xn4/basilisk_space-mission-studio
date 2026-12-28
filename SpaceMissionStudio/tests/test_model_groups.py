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
"""Review slice S12 (ME-11): groups of parts with their own placement, in
the scenario file and in what the model derives; the group operations
keep every part where it is."""

import json

import numpy as np
import pytest

from spacemissionstudio.model3d import groups, origin
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import ModelGroupConfig, ModelPartConfig, PartPoseConfig, SpacecraftModelConfig


def _model() -> SpacecraftModelConfig:
    """A bus and a wing of two panels and a yoke, off +y, turned a little."""
    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=100.0),
        ModelPartConfig(name="yoke +y", shape="cylinder", dimensions_m={"diameter": 0.05, "height": 0.4},
                        position_b_m=[0.0, 0.7, 0.0], rotation_deg=[90.0, 0.0, 0.0], mass_kg=1.0),
        ModelPartConfig(name="panel 1 +y", shape="box", dimensions_m={"x": 0.8, "y": 1.0, "z": 0.02},
                        position_b_m=[0.1, 1.5, 0.0], rotation_deg=[0.0, 0.0, 10.0], mass_kg=4.0),
        ModelPartConfig(name="panel 2 +y", shape="box", dimensions_m={"x": 0.8, "y": 1.0, "z": 0.02},
                        position_b_m=[0.1, 2.55, 0.0], rotation_deg=[0.0, 0.0, 10.0], mass_kg=4.0)])


def _body_vertices(derived) -> dict:
    return {part.name: part.mesh.vertices for part in derived.parts}


def _same_place(first, second) -> None:
    a, b = _body_vertices(first), _body_vertices(second)
    assert a.keys() <= b.keys()
    for name, vertices in a.items():
        assert b[name] == pytest.approx(vertices, abs=1e-9), name


def _template():
    """Template 28 as it was before the detailed satellites: a few simple
    parts."""
    from pathlib import Path

    from spacemissionstudio.schema.scenario import load_scenario

    return load_scenario(Path(__file__).resolve().parent / "data" / "simple_satellites" / "28_octagonal_bus_3d_model.json")


def test_a_model_without_groups_saves_and_derives_as_before():
    """No ``groups`` and no part ``group`` in a saved file without them; an
    empty group changes nothing in the derived model."""
    saved = json.dumps(_template().to_dict())
    assert '"groups"' not in saved and '"group"' not in saved
    model = _model()
    before = model3d.derive(model)
    groups.new_group(model, [], "empty")
    assert model.groups[0].position_b_m == [0.0, 0.0, 0.0]
    _same_place(before, model3d.derive(model))


def test_a_new_group_keeps_its_parts_where_they_are():
    """The group sits at the middle of its parts; their own poses become
    poses in its frame, and the body-frame model does not change."""
    model = _model()
    before = model3d.derive(model)
    wing = groups.new_group(model, ["yoke +y", "panel 1 +y", "panel 2 +y"], "wing +y")
    assert wing.position_b_m == pytest.approx([0.2 / 3, 1.5833333333, 0.0])
    assert {p.name: p.group for p in model.parts} == {"bus": "", "yoke +y": "wing +y", "panel 1 +y": "wing +y",
                                                      "panel 2 +y": "wing +y"}
    _same_place(before, model3d.derive(model))
    assert model3d.derive(model).mass_properties.center_of_mass_m == pytest.approx(
        before.mass_properties.center_of_mass_m)


def test_moving_or_turning_the_group_moves_and_turns_its_parts():
    """A group's placement carries its parts: turned 90 deg about z, the
    wing points along -x, as one."""
    model = _model()
    wing = groups.new_group(model, ["yoke +y", "panel 1 +y", "panel 2 +y"], "wing")
    wing.position_b_m, wing.rotation_deg = [0.0, 0.0, 0.0], [0.0, 0.0, 90.0]
    for part in model.parts[1:]:  # put the wing's parts back to body-like numbers inside the group
        part.position_b_m = [part.position_b_m[0], part.position_b_m[1] + 1.5833333333, 0.0]
    placed = model3d.placements(model)
    assert placed["panel 2 +y"][1] == pytest.approx([-(2.55 - 0.0), 0.1 - 0.2 / 3, 0.0], abs=1e-6)
    assert placed["bus"][1] == pytest.approx([0.0, 0.0, 0.0])


def test_groups_nest_and_take_apart_without_moving_anything():
    """Nesting a group in another and taking groups apart leaves every
    part where it was in the body frame (GR-4)."""
    model = _model()
    before = model3d.derive(model)
    wing = groups.new_group(model, ["yoke +y", "panel 1 +y", "panel 2 +y"], "wing")
    wing.rotation_deg = [5.0, -3.0, 20.0]  # turn the wing, then compare from here
    turned = model3d.derive(model)
    panels = groups.new_group(model, ["panel 1 +y", "panel 2 +y"], "panels", parent="wing")
    assert panels.parent == "wing"
    _same_place(turned, model3d.derive(model))
    groups.ungroup(model, "wing")
    assert [g.name for g in model.groups] == ["panels"] and model.groups[0].parent == ""
    assert next(p for p in model.parts if p.name == "yoke +y").group == ""
    _same_place(turned, model3d.derive(model))
    groups.ungroup(model, "panels")
    assert model.groups == [] and all(p.group == "" for p in model.parts)
    _same_place(turned, model3d.derive(model))
    assert model3d.derive(model).parts[0].mesh.vertices == pytest.approx(before.parts[0].mesh.vertices)


def test_a_group_cannot_go_inside_itself():
    """A group cannot be put inside itself or a group inside it; the
    model's validation also names such a cycle."""
    model = _model()
    groups.new_group(model, ["panel 1 +y"], "wing")
    groups.new_group(model, ["panel 2 +y"], "tip", parent="wing")
    with pytest.raises(ValueError, match="inside itself"):
        groups.set_parent(model, "wing", "tip")
    model.groups[0].parent = "tip"
    with pytest.raises(ScenarioValidationError, match="inside itself"):
        model.validate("sat")


def test_validation_names_a_missing_group():
    """A part that names a group the model does not have is a validation
    error that names the group."""
    model = _model()
    model.parts[1].group = "nowhere"
    with pytest.raises(ScenarioValidationError, match="group 'nowhere' is not a group"):
        model.validate("sat")
    model.parts[1].group = ""
    model.groups = [ModelGroupConfig(name="a"), ModelGroupConfig(name="a")]
    with pytest.raises(ScenarioValidationError, match="group names must be unique"):
        model.validate("sat")


def test_groups_round_trip_through_the_scenario_file(tmp_path):
    """Written only when set; read back the same."""
    from spacemissionstudio.schema.scenario import load_scenario

    path = tmp_path / "s.json"
    scenario = _template()
    model = scenario.spacecraft[0].model
    groups.new_group(model, [model.parts[-1].name], "wing")
    scenario.save(path)
    saved = json.loads(path.read_text())["spacecraft"][0]["model"]
    assert saved["groups"] == [{"name": "wing", "position_b_m": model.groups[0].position_b_m,
                                "rotation_deg": [0.0, 0.0, 0.0]}]
    assert saved["parts"][-1]["group"] == "wing" and "group" not in saved["parts"][0]
    again = load_scenario(path).spacecraft[0].model
    assert again.groups == model.groups and again.parts[-1].group == "wing"


def test_a_mirror_copy_of_a_group_is_the_mirror_image():
    """The whole wing, turned in three axes, mirrored across y = 0: every
    vertex of the copy is a vertex of the original with y negated."""
    model = _model()
    wing = groups.new_group(model, ["yoke +y", "panel 1 +y", "panel 2 +y"], "wing +y")
    wing.rotation_deg = [7.0, -12.0, 25.0]
    groups.new_group(model, ["panel 2 +y"], "tip +y", parent="wing +y")
    model.groups[1].rotation_deg = [0.0, 30.0, 0.0]
    copy, parts = groups.mirror_copy(model, "wing +y", "y")
    assert copy.name == "wing -y" and [g.name for g in model.groups] == ["wing +y", "tip +y", "wing -y", "tip -y"]
    assert [p.name for p in parts] == ["yoke -y", "panel 1 -y", "panel 2 -y"]
    derived = model3d.derive(model)
    vertices = _body_vertices(derived)
    for source in ("yoke +y", "panel 1 +y", "panel 2 +y"):
        expected = vertices[source] * [1.0, -1.0, 1.0]
        mirrored = vertices[source.replace("+y", "-y")]
        assert sorted(map(tuple, np.round(mirrored, 9))) == sorted(map(tuple, np.round(expected, 9)))
    assert derived.mass_properties.center_of_mass_m[1] == pytest.approx(
        (100.0 * 0.0) / 118.0, abs=1e-9)  # the two wings balance in y


def test_moving_the_origin_moves_the_outer_groups_only():
    """A part in a group moves with its group; its own numbers stay."""
    model = _model()
    groups.new_group(model, ["panel 1 +y", "panel 2 +y"], "wing")
    groups.new_group(model, ["panel 2 +y"], "tip", parent="wing")
    model.stowed = [PartPoseConfig("panel 1 +y", [0.0, 0.1, 0.0]), PartPoseConfig("bus", [0.0, 0.0, 0.0])]
    before = model3d.derive(model)
    local = list(model.parts[2].position_b_m)
    moved = origin.move_model_origin(model, [0.5, 0.0, 0.0])
    assert moved[:2] == ["2 part(s)", "1 group(s)"]
    assert model.parts[2].position_b_m == local and model.stowed[0].position_b_m == [0.0, 0.1, 0.0]
    after = model3d.derive(model)
    for name, vertices in _body_vertices(before).items():
        assert _body_vertices(after)[name] == pytest.approx(vertices - [0.5, 0.0, 0.0], abs=1e-9)


def test_a_stowed_pose_of_a_grouped_part_is_in_its_group_frame():
    """Stowed, a part in a group is placed by its pose in the group's frame."""
    model = _model()
    wing = groups.new_group(model, ["panel 1 +y"], "wing")
    wing.position_b_m = [0.0, 1.0, 0.0]
    model.stowed = [PartPoseConfig("panel 1 +y", [0.0, 0.2, 0.0], [0.0, 0.0, 0.0])]
    assert model3d.placements(model, "stowed")["panel 1 +y"][1] == pytest.approx([0.0, 1.2, 0.0])
    groups.move_into(model, ["panel 1 +y"], "")
    assert model.stowed[0].position_b_m == pytest.approx([0.0, 1.2, 0.0])
