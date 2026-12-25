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
"""Tests for the joints of a spacecraft's 3D model (model editor review
2026-12, slice S13, articulation): what a joint carries, how it turns
its parts deployed and stowed, nested joints, the file format and its
checks, and what follows a renamed or removed part or group."""

import copy

import numpy as np
import pytest

from spacemissionstudio.model3d.model import derive, joint_angles, placements
from spacemissionstudio.schema.scenario import (ModelGroupConfig, ModelJointConfig, ModelPartConfig, Scenario,
                                                ScenarioValidationError, SpacecraftModelConfig)


def _model(**joint):
    """A bus and a panel on its +y side, hinged along x at the bus's +y edge."""
    parts = [ModelPartConfig(name="bus", shape="box", mass_kg=50.0, dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}),
             ModelPartConfig(name="panel", shape="panel", mass_kg=4.0,
                             dimensions_m={"width": 1.0, "length": 2.0, "thickness": 0.02},
                             position_b_m=[0.0, 1.5, 0.0])]
    joints = [ModelJointConfig(name="wing", parts=["panel"], origin_b_m=[0.0, 0.5, 0.0], axis_b=[1.0, 0.0, 0.0],
                               **joint)] if joint is not None else []
    return SpacecraftModelConfig(parts=parts, joints=joints)


def _scenario_with(model) -> Scenario:
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.schema.scenario import load_scenario

    scenario = load_scenario(sorted(TEMPLATES_DIR.glob("06_*.json"))[0])
    scenario.spacecraft[0].model = model
    return scenario


def test_a_joint_at_zero_changes_nothing_bit_for_bit():
    """A model whose joints are all at 0 deg derives exactly as one with
    none: the same placements, facets and mass properties, to the bit."""
    with_joint, without = derive(_model(angle_deg=0.0)), derive(_model())
    plain = copy.deepcopy(_model())
    plain.joints = []
    reference = derive(plain)
    for derived in (with_joint, without):
        assert [f.normal.tolist() for f in derived.faces] == [f.normal.tolist() for f in reference.faces]
        assert derived.mass_properties.inertia_kg_m2.tolist() == reference.mass_properties.inertia_kg_m2.tolist()


def test_the_deployed_angle_turns_the_carried_parts_about_the_hinge_line():
    """At 90 deg about +x through (0, 0.5, 0), the panel that lay along +y
    stands along +z; the bus stays; facets and mass properties follow."""
    model = _model(angle_deg=90.0)
    rotation, position = placements(model)["panel"]
    assert np.allclose(position, [0.0, 0.5, 1.0])
    assert np.allclose(rotation @ [0.0, 1.0, 0.0], [0.0, 0.0, 1.0])
    assert np.allclose(placements(model)["bus"][1], [0.0, 0.0, 0.0])
    derived = derive(model)
    panel = next(p for p in derived.parts if p.name == "panel")
    assert panel.mesh.vertices[:, 2].max() == pytest.approx(2.0)
    assert derived.mass_properties.center_of_mass_m[2] > 0.0
    assert derived.mass_properties.center_of_mass_m[2] == pytest.approx(4.0 * 1.0 / 54.0)


def test_stowed_takes_the_stowed_angle_and_a_stowed_pose_wins():
    """Stowed, the joint takes stowed_angle_deg (or the deployed angle when
    unset); a part with its own stowed pose keeps that pose."""
    from spacemissionstudio.schema.scenario import PartPoseConfig

    model = _model(angle_deg=0.0, stowed_angle_deg=-90.0)
    assert joint_angles(model, "stowed") == {"wing": -90.0} and joint_angles(model) == {"wing": 0.0}
    assert np.allclose(placements(model, "stowed")["panel"][1], [0.0, 0.5, -1.0])
    assert np.allclose(placements(_model(angle_deg=30.0), "stowed")["panel"][1],
                       placements(_model(angle_deg=30.0))["panel"][1])
    model.stowed = [PartPoseConfig("panel", [0.0, 0.6, 0.0], [0.0, 0.0, 0.0])]
    assert np.allclose(placements(model, "stowed")["panel"][1], [0.0, 0.6, 0.0])


def test_given_angles_replace_the_configurations():
    """The editor's Deploy slider: joint_angles given to placements and
    derive replace the configuration's."""
    model = _model(angle_deg=0.0, stowed_angle_deg=-90.0)
    assert np.allclose(placements(model, joint_angles={"wing": -45.0})["panel"][1],
                       [0.0, 0.5 + np.cos(np.radians(45.0)), -np.sin(np.radians(45.0))])
    panel = next(p for p in derive(model, joint_angles={"wing": 90.0}).parts if p.name == "panel")
    assert panel.mesh.vertices[:, 2].max() == pytest.approx(2.0)


def test_nested_joints_turn_the_inner_one_first():
    """A yoke joint carries the yoke and the panel; the panel's own hinge
    at the yoke's tip turns first, then the yoke turns both, whatever the
    list's order."""
    model = _model(angle_deg=90.0)
    model.parts.insert(1, ModelPartConfig(name="yoke", shape="box", mass_kg=1.0,
                                          dimensions_m={"x": 0.1, "y": 0.5, "z": 0.1}, position_b_m=[0.0, 0.75, 0.0]))
    model.parts[2].position_b_m = [0.0, 2.0, 0.0]  # the panel beyond the yoke, its hinge at y = 1
    model.joints[0].origin_b_m = [0.0, 1.0, 0.0]
    model.joints.insert(0, ModelJointConfig(name="yoke", parts=["yoke", "panel"], origin_b_m=[0.0, 0.5, 0.0],
                                            axis_b=[0.0, 0.0, 1.0], angle_deg=90.0))
    placed = placements(model)
    # The panel stands along +z at the yoke's tip (0, 1, 0); then the yoke turns both 90 deg about z through B's
    # +y edge: the tip goes to (-0.5, 0.5, 0) and the panel stands there.
    assert np.allclose(placed["yoke"][1], [-0.25, 0.5, 0.0])
    assert np.allclose(placed["panel"][1], [-0.5, 0.5, 1.0])
    model.joints.reverse()
    assert np.allclose(placements(model)["panel"][1], [-0.5, 0.5, 1.0])


def test_a_joint_carries_a_groups_parts():
    """A joint that carries a group turns the group's parts and those of
    its subgroups."""
    model = _model(angle_deg=90.0)
    model.groups = [ModelGroupConfig(name="wing group"), ModelGroupConfig(name="inner", parent="wing group")]
    model.parts[1].group = "inner"
    model.joints[0].parts, model.joints[0].groups = [], ["wing group"]
    assert model.joint_parts(model.joints[0]) == {"panel"}
    assert np.allclose(placements(model)["panel"][1], [0.0, 0.5, 1.0])


def test_the_file_keeps_joints_and_leaves_out_their_defaults():
    """Saved and loaded, the joints come back; a joint's empty lists, its
    unset stowed angle and solar array are not written; a model without
    joints writes no joints key."""
    scenario = _scenario_with(_model(angle_deg=10.0))
    data = scenario.to_dict()
    joint = data["spacecraft"][0]["model"]["joints"][0]
    assert "groups" not in joint and "stowed_angle_deg" not in joint and "solar_array" not in joint
    again = Scenario.from_dict(data)
    assert again.spacecraft[0].model.joints == scenario.spacecraft[0].model.joints
    plain = _model()
    plain.joints = []
    assert "joints" not in _scenario_with(plain).to_dict()["spacecraft"][0]["model"]


@pytest.mark.parametrize("change, message", [
    (lambda m: setattr(m.joints[0], "parts", ["mast"]), "not a part of the model"),
    (lambda m: setattr(m.joints[0], "parts", []), "at least one part or group"),
    (lambda m: setattr(m.joints[0], "groups", ["arm"]), "not a group of the model"),
    (lambda m: setattr(m.joints[0], "axis_b", [0.0, 0.0, 0.0]), "axis_b"),
    (lambda m: setattr(m.joints[0], "angle_deg", 200.0), "within its limits"),
    (lambda m: setattr(m.joints[0], "stowed_angle_deg", -181.0), "stowed_angle_deg"),
    (lambda m: (setattr(m.joints[0], "min_deg", 10.0), setattr(m.joints[0], "max_deg", 0.0)), "min_deg"),
    (lambda m: m.joints.append(ModelJointConfig(name="wing", parts=["bus"])), "joint names must be unique"),
    (lambda m: m.joints.append(ModelJointConfig(name="other", parts=["panel"])), "carry the same parts"),
    (lambda m: (m.parts.append(ModelPartConfig(name="tip", shape="sphere", dimensions_m={"diameter": 0.1})),
                m.joints[0].parts.append("tip"),
                m.joints.append(ModelJointConfig(name="other", parts=["tip", "bus"]))), "share some parts"),
])
def test_a_wrong_joint_is_refused(change, message):
    """Unknown parts or groups, nothing carried, a zero direction, angles
    outside the limits, a duplicate name, two joints carrying the same
    parts or overlapping ones are refused with a message."""
    model = _model(angle_deg=0.0)
    change(model)
    with pytest.raises(ScenarioValidationError, match=message):
        model.validate("sat-1")


def test_a_joints_solar_array_must_be_the_spacecrafts():
    """solar_array names one of the spacecraft's solar arrays."""
    scenario = _scenario_with(_model(angle_deg=0.0, solar_array="wing +y"))
    with pytest.raises(ScenarioValidationError, match="not a solar array of the spacecraft"):
        scenario.spacecraft[0].validate()


def test_renaming_a_part_or_group_and_taking_a_group_apart_keep_the_joints():
    """A renamed part is renamed in the joints; a renamed group too; a
    group taken apart leaves its parts (and subgroups) in the joint."""
    from types import SimpleNamespace

    from spacemissionstudio.model3d import groups
    from spacemissionstudio.schema import references

    model = _model(angle_deg=0.0)
    references.rename_part(SimpleNamespace(name="sat-1", model=model, sensors=[], actuators=[], rf_link=None),
                           "panel", "solar panel")
    assert model.joints[0].parts == ["solar panel"]
    model.groups = [ModelGroupConfig(name="g"), ModelGroupConfig(name="sub", parent="g")]
    model.joints[0].parts, model.joints[0].groups = [], ["g"]
    model.parts[1].group = "g"
    groups.rename(model, "g", "wing group")
    assert model.joints[0].groups == ["wing group"]
    groups.ungroup(model, "wing group")
    assert model.joints[0].parts == ["solar panel"] and model.joints[0].groups == ["sub"]
