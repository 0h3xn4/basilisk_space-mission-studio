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
"""Tests for the glTF export for STK (model editor review 2026-12, slice
S15): joints as AGI articulations, mounted equipment as attach points,
solar arrays as solar panel groups, and geometry that reads back where
the model places it."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.model3d import mesh_files
from spacemissionstudio.model3d.gltf_stk import frame_along, quaternion, stk_scene, write_stk_gltf
from spacemissionstudio.model3d.model import derive
from spacemissionstudio.schema.scenario import (ModelJointConfig, ModelPartConfig, MountConfig,
                                                MountedEquipmentConfig, SpacecraftModelConfig)


def _spacecraft(efficiency=0.3):
    parts = [ModelPartConfig(name="bus", shape="box", mass_kg=50.0, dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}),
             ModelPartConfig(name="yoke", shape="box", mass_kg=1.0, dimensions_m={"x": 0.1, "y": 0.5, "z": 0.1},
                             position_b_m=[0.0, 0.75, 0.0]),
             ModelPartConfig(name="panel", shape="panel", mass_kg=4.0,
                             dimensions_m={"width": 1.0, "length": 2.0, "thickness": 0.02},
                             position_b_m=[0.0, 2.0, 0.0])]
    joints = [ModelJointConfig(name="panel hinge", parts=["panel"], origin_b_m=[0.0, 1.0, 0.0],
                               axis_b=[1.0, 0.0, 0.0], angle_deg=0.0, stowed_angle_deg=-90.0, min_deg=-90.0,
                               max_deg=0.0, solar_array="wing +y"),
              ModelJointConfig(name="drive", parts=["yoke", "panel"], origin_b_m=[0.0, 0.5, 0.0],
                               axis_b=[0.0, 1.0, 0.0], angle_deg=30.0)]
    equipment = [MountedEquipmentConfig(name="camera", kind="camera",
                                        mount=MountConfig(position_m=[0.5, 0.0, 0.0], boresight=[1.0, 0.0, 0.0])),
                 MountedEquipmentConfig(name="sun sensor", kind="sun_sensor",
                                        mount=MountConfig(part="panel", position_m=[0.0, 0.0, 0.01],
                                                          boresight=[0.0, 0.0, 1.0]))]
    model = SpacecraftModelConfig(parts=parts, joints=joints, equipment=equipment)
    power = SimpleNamespace(panel_efficiency=efficiency) if efficiency is not None else None
    return SimpleNamespace(name="sat-1", model=model, sensors=[], actuators=[], rf_link=None, power=power)


def test_quaternions_and_frames():
    """A frame along a direction is right-handed with that column; its
    quaternion turns the axes as the matrix does."""
    for direction, axis in (([0.0, 1.0, 0.0], 0), ([1.0, 1.0, 0.0], 2), ([0.0, 0.0, -1.0], 1)):
        frame = frame_along(direction, axis)
        assert np.allclose(frame @ frame.T, np.eye(3)) and np.linalg.det(frame) == pytest.approx(1.0)
        assert np.allclose(frame[:, axis], np.asarray(direction) / np.linalg.norm(direction))
        x, y, z, w = quaternion(frame)
        q_matrix = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        assert np.allclose(q_matrix, frame)
    assert frame_along([1.0, 0.0, 0.0], 0).tolist() == np.eye(3).tolist()


def test_the_scene_has_articulations_attach_points_and_solar_panel_groups():
    """Each joint is a node with its articulation (one xRotate stage, the
    limits, the deployed angle first), nested as the joints are; each
    mount is an attach point inside its part's joint; the solar array's
    joint makes a solar panel group with the power budget's efficiency in
    percent, which its parts join. Both extensions are used, none required."""
    nodes, roots, extensions, used = stk_scene(_spacecraft())
    names = [node.name for node in nodes]
    assert roots == [0] and names[0] == "sat-1" and sorted(used) == ["AGI_articulations", "AGI_stk_metadata"]
    articulations = {a["name"]: a for a in extensions["AGI_articulations"]["articulations"]}
    assert articulations["drive"]["stages"] == [{"name": "Angle", "type": "xRotate", "minimumValue": -180.0,
                                                 "maximumValue": 180.0, "initialValue": 30.0}]
    assert articulations["panel hinge"]["stages"][0]["minimumValue"] == -90.0
    drive, hinge = names.index("drive"), names.index("panel hinge")
    assert drive in nodes[0].children and hinge in nodes[drive].children
    assert names.index("panel") in nodes[hinge].children and names.index("yoke") in nodes[drive].children
    assert names.index("bus") in nodes[0].children
    assert nodes[hinge].extensions == {"AGI_articulations": {"articulationName": "panel hinge"}}
    sensor = nodes[names.index("sun sensor")]
    assert names.index("sun sensor") in nodes[hinge].children
    assert sensor.extensions == {"AGI_articulations": {"isAttachPoint": True}}
    assert names.index("camera") in nodes[0].children
    assert extensions["AGI_stk_metadata"] == {"solarPanelGroups": [{"name": "wing +y", "efficiency": 30.0}]}
    assert nodes[names.index("panel")].extensions == {"AGI_stk_metadata": {"solarPanelGroupName": "wing +y"}}
    assert nodes[names.index("yoke")].extensions == {}
    _, _, extensions, _ = stk_scene(_spacecraft(efficiency=None))
    assert extensions["AGI_stk_metadata"]["solarPanelGroups"] == [{"name": "wing +y"}]


@pytest.mark.parametrize("inner_first", [True, False])
def test_an_array_with_a_drive_and_a_hinge_has_the_hinge_s_parts_as_panels(inner_first):
    """Both joints name the array (decision SM-11): its solar panel group
    is what the inner one carries, not the yoke, in any order of the
    joints."""
    spacecraft = _spacecraft()
    spacecraft.model.joints[1].solar_array = "wing +y"
    if not inner_first:
        spacecraft.model.joints.reverse()
    nodes, _roots, extensions, _used = stk_scene(spacecraft)
    grouped = [node.name for node in nodes if "AGI_stk_metadata" in node.extensions]
    assert grouped == ["panel"]
    assert [group["name"] for group in extensions["AGI_stk_metadata"]["solarPanelGroups"]] == ["wing +y"]


def test_the_geometry_reads_back_where_the_model_places_it_at_angle_zero(tmp_path):
    """Read back as glTF (+y up, the node transforms applied), every part
    lies where the model places it with its joints at 0, so STK turns
    them from the placed pose; the attach point sits at its mount."""
    sc = _spacecraft()
    path = write_stk_gltf(tmp_path / "sat.glb", sc)
    read = mesh_files.read_mesh(path, up_axis="y")
    rest = derive(sc.model, joint_angles={"drive": 0.0, "panel hinge": 0.0})
    for group in read.groups:
        reference = next(p for p in rest.parts if p.name == group.name).mesh.vertices
        assert np.allclose(np.sort(group.mesh.vertices, axis=0), np.sort(reference, axis=0), atol=1e-6)
    text = write_stk_gltf(tmp_path / "sat.gltf", sc)
    document = json.loads(text.read_text(encoding="utf-8"))
    assert document["extensionsUsed"] == ["AGI_articulations", "AGI_stk_metadata"]
    assert "extensionsRequired" not in document
    assert sc.model.joints[1].angle_deg == 30.0  # the export leaves the model as it was


def test_a_model_without_joints_or_mounts_needs_no_extension(tmp_path):
    """A model with parts only is a plain tree under the spacecraft node,
    no extension used; a model with nothing to draw is refused."""
    sc = _spacecraft()
    sc.model.joints, sc.model.equipment = [], []
    nodes, _, extensions, used = stk_scene(sc)
    assert used == [] and extensions == {} and [n.name for n in nodes] == ["sat-1", "bus", "yoke", "panel"]
    sc.model.parts = [ModelPartConfig(name="hidden", shape="sphere", dimensions_m={"diameter": 0.1}, visible=False)]
    with pytest.raises(ValueError, match="no part that can be drawn"):
        stk_scene(sc)


def test_the_command_line_writes_the_stk_file(tmp_path, capsys):
    """``model --export-stk-gltf`` writes the file and names what it holds."""
    from spacemissionstudio import cli
    import shutil

    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.schema.scenario import load_scenario

    template = sorted(TEMPLATES_DIR.glob("28_*.json"))[0]
    scenario = load_scenario(template)
    scenario_path = tmp_path / "s.json"
    shutil.copy(template, scenario_path)
    out = tmp_path / "m.glb"
    name = next(sc.name for sc in scenario.spacecraft if sc.model is not None)
    assert cli.main(["model", str(scenario_path), "--spacecraft", name, "--export-stk-gltf", str(out)]) == 0
    assert out.is_file() and "glTF 2.0 for STK" in capsys.readouterr().out
