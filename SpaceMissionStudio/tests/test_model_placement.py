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

"""Placement helpers for model parts (model editor review slice S5,
ME-06): Euler angles back from a matrix, quarter turns, pointing an axis,
placing against a face and mirrored copies."""

import numpy as np
import pytest

from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d import placement
from spacemissionstudio.model3d.geometry import rotation_matrix
from spacemissionstudio.schema.scenario import ModelMeshConfig, ModelPartConfig, SpacecraftModelConfig


@pytest.mark.parametrize("angles", [[10.0, 20.0, 30.0], [-170.0, 45.0, 100.0], [0.0, -89.0, 5.0], [33.0, 0.0, -150.0]])
def test_euler_angles_round_trip(angles):
    """Angles back from a rotation matrix give the same rotation."""
    assert rotation_matrix(placement.euler_from_matrix(rotation_matrix(angles))) == pytest.approx(
        rotation_matrix(angles))


def test_euler_angles_at_gimbal_lock_still_give_the_same_rotation():
    """At pitch +/-90 deg the angles from the matrix (roll 0) still give the
    same rotation."""
    for angles in ([0.0, 90.0, 30.0], [20.0, -90.0, 0.0]):
        assert rotation_matrix(placement.euler_from_matrix(rotation_matrix(angles))) == pytest.approx(
            rotation_matrix(angles), abs=1e-12)


def test_quarter_turns_are_exact_and_about_the_body_axes():
    """ME-06: +/-90 deg turns are about the body axes, stored as exact
    angles, and four make a full turn."""
    assert placement.turned([0.0, 0.0, 0.0], "z", 90.0) == [0.0, 0.0, 90.0]
    assert placement.turned([0.0, 0.0, 0.0], "x", -90.0) == [-90.0, 0.0, 0.0]
    turned = placement.turned([0.0, 0.0, 90.0], "y", 90.0)
    # About the body y: the part's x axis (now along body +y after the yaw) stays put.
    assert rotation_matrix(turned) @ [1.0, 0.0, 0.0] == pytest.approx([0.0, 1.0, 0.0])
    four = [0.0, 0.0, 0.0]
    for _ in range(4):
        four = placement.turned(four, "x", 90.0)
    assert four == [0.0, 0.0, 0.0]


def test_a_turn_about_the_parts_own_axis():
    """A turn in the part's frame is about the part's own axis, not the
    body's."""
    turned = placement.turned([0.0, 0.0, 90.0], "x", 90.0, frame="part")
    # Rx(90) takes local z to local -y, which the yaw put along body -x: so along body +x.
    assert rotation_matrix(turned) @ [0.0, 0.0, 1.0] == pytest.approx([1.0, 0.0, 0.0])


def test_pointing_an_axis_takes_the_smallest_turn():
    """Pointing a part axis along a body axis takes the smallest turn, a
    half turn when opposite, and none when already there."""
    rotation = placement.pointed([0.0, 0.0, 0.0], "+z", "-y")
    assert rotation == [90.0, 0.0, 0.0]
    assert rotation_matrix(rotation) @ [0.0, 0.0, 1.0] == pytest.approx([0.0, -1.0, 0.0])
    flipped = placement.pointed([0.0, 0.0, 0.0], "+z", "-z")
    assert rotation_matrix(flipped) @ [0.0, 0.0, 1.0] == pytest.approx([0.0, 0.0, -1.0])
    assert placement.pointed([0.0, 0.0, 0.0], "+x", "+x") == [0.0, 0.0, 0.0]


def _bus_and_panel():
    bus = ModelPartConfig(name="bus", shape="prism", dimensions_m={"width_across_flats": 1.2, "height": 1.4})
    panel = ModelPartConfig(name="panel +y", shape="panel",
                            dimensions_m={"width": 1.0, "length": 2.0, "thickness": 0.03}, position_b_m=[3.0, 2.0, 1.0])
    model = SpacecraftModelConfig(parts=[bus, panel])
    return model, model3d.derive(model)


def test_the_review_example_panel_against_the_bus_face():
    """ME-06's template 28 case: a 2 m panel 0.1 m off the +y flat of a
    bus 1.2 m across flats sits at y = 0.6 + 0.1 + 1.0 = 1.7 m."""
    model, derived = _bus_and_panel()
    bus, panel = model.parts
    position, rotation = placement.placed_against(derived.parts[1].mesh, panel.position_b_m, panel.rotation_deg, "-y",
                                                  derived.parts[0].mesh, bus.position_b_m, bus.rotation_deg, "+y",
                                                  0.1)
    assert position == pytest.approx([0.0, 1.7, 0.0])
    assert rotation == [0.0, 0.0, 0.0]


def test_placing_turns_the_part_to_face_the_target_and_can_keep_its_place_in_the_plane():
    """Place against turns the part so its face looks at the target face,
    and keep moves it only along the normal."""
    model, derived = _bus_and_panel()
    bus, panel = model.parts
    # The panel's +z face (its large side) on the bus top (+z face, z = 0.7): the panel turns over.
    position, rotation = placement.placed_against(derived.parts[1].mesh, panel.position_b_m, panel.rotation_deg, "+z",
                                                  derived.parts[0].mesh, bus.position_b_m, bus.rotation_deg, "+z",
                                                  alignment="keep")
    assert rotation_matrix(rotation) @ [0.0, 0.0, 1.0] == pytest.approx([0.0, 0.0, -1.0])
    assert position == pytest.approx([3.0, 2.0, 0.7 + 0.015])
    moved = model3d.derive(SpacecraftModelConfig(parts=[bus, ModelPartConfig(
        name="p", shape="panel", dimensions_m=panel.dimensions_m, position_b_m=position, rotation_deg=rotation)]))
    assert moved.parts[1].mesh.vertices[:, 2].min() == pytest.approx(0.7)


def test_placing_against_a_turned_target():
    """Place against uses the target's faces as turned in the body frame."""
    model, _ = _bus_and_panel()
    bus, panel = model.parts
    bus.rotation_deg = [0.0, 0.0, 90.0]  # its +x face now looks along body +y
    derived = model3d.derive(model)
    position, rotation = placement.placed_against(derived.parts[1].mesh, panel.position_b_m, panel.rotation_deg, "-z",
                                                  derived.parts[0].mesh, bus.position_b_m, bus.rotation_deg, "+z")
    assert position == pytest.approx([0.0, 0.0, 0.7 + 0.015])
    with pytest.raises(ValueError):
        placement.placed_against(derived.parts[1].mesh, panel.position_b_m, panel.rotation_deg, "up",
                                 derived.parts[0].mesh, bus.position_b_m, bus.rotation_deg, "+z")


def _vertices(part, model=None):
    model = model or SpacecraftModelConfig(parts=[part])
    return model3d.derive(model).parts[-1].mesh.vertices


def _same_points(a, b):
    a = np.round(np.asarray(a), 9)
    b = np.round(np.asarray(b), 9)
    return sorted(map(tuple, a)) == sorted(map(tuple, b))


@pytest.mark.parametrize("plane", ["x", "y", "z"])
def test_a_mirrored_copy_is_the_mirror_image(plane):
    """A mirror copy of a turned cone has exactly the mirrored vertices
    across each plane."""
    cone = ModelPartConfig(name="feed +y", shape="cone", dimensions_m={"base_diameter": 0.4, "height": 0.5},
                           position_b_m=[0.3, 0.8, -0.2], rotation_deg=[20.0, 35.0, -60.0])
    twin = placement.mirrored(cone, plane, ["feed +y"])
    k = "xyz".index(plane)
    expected = _vertices(cone).copy()
    expected[:, k] = -expected[:, k]
    assert _same_points(_vertices(twin), expected)
    assert twin.name == ("feed -y" if plane == "y" else "feed +y mirror")
    assert twin.source_id == ""


def test_a_mirrored_mesh_part_gets_a_negative_scale(tmp_path):
    """A mirrored mesh part gets its y scale negated and its vertices are
    the mirror image, wound outwards."""
    obj = tmp_path / "wedge.obj"
    obj.write_text("o wedge\nv 0 0 0\nv 1 0 0\nv 0 2 0\nv 0 0 3\nf 1 3 2\nf 1 2 4\nf 1 4 3\nf 2 3 4\n")
    part = ModelPartConfig(name="wedge", shape="mesh", mesh_index=0, mesh_group="wedge", mass_kg=1.0,
                           position_b_m=[0.5, 0.2, 0.1], rotation_deg=[0.0, 30.0, 10.0])
    model = SpacecraftModelConfig(parts=[part], meshes=[ModelMeshConfig(path=str(obj))])
    twin = placement.mirrored(part, "x", ["wedge"])
    assert twin.scale == [1.0, -1.0, 1.0]
    mirrored_model = SpacecraftModelConfig(parts=[twin], meshes=model.meshes)
    expected = model3d.derive(model).parts[0].mesh.vertices.copy()
    expected[:, 0] = -expected[:, 0]
    derived = model3d.derive(mirrored_model)
    assert _same_points(derived.parts[0].mesh.vertices, expected)
    assert derived.mass_properties.center_of_mass_m[0] == pytest.approx(
        -model3d.derive(model).mass_properties.center_of_mass_m[0])


def test_a_mirrored_box_swaps_its_y_faces():
    """Mirroring a box swaps its +y and -y face settings and gives it a
    unique name."""
    box = ModelPartConfig(name="radiator", shape="box", dimensions_m={"x": 0.1, "y": 0.5, "z": 0.5},
                          excluded_faces=["+y", "-x"])
    twin = placement.mirrored(box, "y", ["radiator", "radiator mirror"])
    assert twin.excluded_faces == ["-y", "-x"]
    assert twin.name == "radiator mirror 2"
    assert placement.mirrored_face("box", "+y") == "-y" and placement.mirrored_face("prism", "+z") == "+z"
