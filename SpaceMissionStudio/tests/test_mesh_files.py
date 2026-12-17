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
"""Review slice S10: STL and glTF 2.0 mesh files, read by their extension
into the same groups as an ``.obj``, and the model written as glTF."""

import base64
import json
import struct

import numpy as np
import pytest

from spacemissionstudio import cli
from spacemissionstudio.model3d import mesh_files, obj_io, shapes
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d.obj_io import ObjError, ObjGroup
from spacemissionstudio.schema.scenario import ModelMeshConfig, ModelPartConfig, SpacecraftModelConfig

BOX = shapes.mesh("box", {"x": 1.0, "y": 2.0, "z": 3.0})


def _corners(mesh) -> np.ndarray:
    return mesh.vertices[mesh.triangles]


def _binary_stl(path, mesh, header=b"made by a CAD tool") -> None:
    corners = _corners(mesh).astype("<f4")
    records = b"".join(struct.pack("<3f", 0.0, 0.0, 0.0) + c.tobytes() + b"\0\0" for c in corners)
    path.write_bytes(header.ljust(80, b" ") + struct.pack("<I", len(corners)) + records)


def _ascii_solid(name, mesh) -> str:
    lines = [f"solid {name}"]
    for a, b, c in _corners(mesh):
        lines += ["  facet normal 0 0 0", "    outer loop"]
        lines += [f"      vertex {p[0]:.9g} {p[1]:.9g} {p[2]:.9g}" for p in (a, b, c)]
        lines += ["    endloop", "  endfacet"]
    return "\n".join(lines + [f"endsolid {name}"])


def _same_box(mesh, size=(1.0, 2.0, 3.0)) -> None:
    assert len(mesh.vertices) == 8 and len(mesh.triangles) == 12
    assert np.ptp(mesh.vertices, axis=0) == pytest.approx(size)
    assert shapes_volume(mesh) == pytest.approx(np.prod(size))


def shapes_volume(mesh) -> float:
    """The signed volume of a closed mesh (positive when wound outwards)."""
    a, b, c = mesh.corners()
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


# -- STL -----------------------------------------------------------------------------------------------------


def test_a_binary_stl_is_one_closed_group_named_after_the_file(tmp_path):
    """Each triangle's own corners are joined, so the box stays closed."""
    path = tmp_path / "bracket.stl"
    _binary_stl(path, BOX)
    read = mesh_files.read_mesh(path)
    assert [g.name for g in read.groups] == ["bracket"]
    _same_box(read.groups[0].mesh)


def test_a_binary_stl_whose_header_says_solid_is_still_binary(tmp_path):
    """Many tools start the binary header with "solid": the size decides."""
    path = tmp_path / "part.stl"
    _binary_stl(path, BOX, header=b"solid part exported")
    _same_box(mesh_files.read_mesh(path).groups[0].mesh)


def test_stl_units_and_up_axis_convert_like_an_obj(tmp_path):
    """Millimetres to metres, and a Y-up file turned to Z-up: the 3 m side
    along file z ends along body -y."""
    path = tmp_path / "part.stl"
    _binary_stl(path, BOX)
    mesh = mesh_files.read_mesh(path, units="mm", up_axis="y").groups[0].mesh
    assert np.ptp(mesh.vertices, axis=0) == pytest.approx([0.001, 0.003, 0.002])
    assert shapes_volume(mesh) > 0.0


def test_an_ascii_stl_gives_one_group_per_solid(tmp_path):
    """Two solids give two parts, named after the solids; a loop of four
    corners is split into two triangles."""
    quad = ("solid lid\n facet normal 0 0 1\n  outer loop\n   vertex 0 0 0\n   vertex 1 0 0\n   vertex 1 1 0\n"
            "   vertex 0 1 0\n  endloop\n endfacet\nendsolid lid\n")
    path = tmp_path / "parts.stl"
    path.write_text(_ascii_solid("body", BOX) + "\n" + quad)
    read = mesh_files.read_mesh(path)
    assert [g.name for g in read.groups] == ["body", "lid"]
    _same_box(read.groups[0].mesh)
    assert len(read.groups[1].mesh.triangles) == 2


@pytest.mark.parametrize("text, reason", [
    ("not a mesh at all", "neither a binary STL file"),
    ("solid a\n facet normal 0 0 1\n  outer loop\n   vertex 0 0\n  endloop\nendsolid a\n", "three numbers"),
    ("solid a\n facet normal 0 0 1\n  outer loop\n   vertex 0 0 0\n   vertex 1 0 0\n  endloop\nendsolid a\n",
     "three vertices"),
    ("solid empty\nendsolid empty\n", "no faces"),
])
def test_a_broken_stl_says_why(tmp_path, text, reason):
    """Each malformed file is refused with its reason."""
    path = tmp_path / "bad.stl"
    path.write_text(text)
    with pytest.raises(ObjError, match=reason):
        mesh_files.read_mesh(path)


def test_an_stl_above_the_triangle_limit_is_refused(tmp_path, monkeypatch):
    """The .obj limit applies: checked before the triangles are built."""
    monkeypatch.setattr(mesh_files, "MAX_TRIANGLES", 10)
    path = tmp_path / "big.stl"
    _binary_stl(path, BOX)
    with pytest.raises(ObjError, match="more than 10 triangles"):
        mesh_files.read_mesh(path)


# -- glTF ----------------------------------------------------------------------------------------------------


def _gltf_document(nodes, positions, indices, extra=None):
    """A glTF document with one mesh (the given triangles) used by ``nodes``,
    its buffer as a data URI."""
    positions = np.asarray(positions, dtype="<f4")
    indices = np.asarray(indices, dtype="<u2").reshape(-1)
    blob = positions.tobytes() + indices.tobytes()
    document = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": nodes,
        "meshes": [{"name": "block", "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "material": 0}]}],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [0.2, 0.4, 0.6, 1.0]}}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3"},
                      {"bufferView": 1, "componentType": 5123, "count": len(indices), "type": "SCALAR"}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": positions.nbytes},
                        {"buffer": 0, "byteOffset": positions.nbytes, "byteLength": indices.nbytes}],
        "buffers": [{"byteLength": len(blob),
                     "uri": "data:application/octet-stream;base64," + base64.b64encode(blob).decode()}]}
    document.update(extra or {})
    return document


def _box_y_up():
    """BOX in glTF's frame (+Y up): body (x, y, z) is glTF (x, z, -y)."""
    v = BOX.vertices
    return np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]), BOX.triangles


def test_a_gltf_file_is_read_in_metres_and_turned_to_z_up(tmp_path):
    """The glTF frame (+Y up) is turned to the body frame (+Z up), and the
    node's name and material colour come with the part."""
    positions, triangles = _box_y_up()
    path = tmp_path / "sat.gltf"
    path.write_text(json.dumps(_gltf_document([{"name": "bus", "mesh": 0}], positions, triangles)))
    assert mesh_files.fixed_frame(path) == ("m", "y")
    read = mesh_files.read_mesh(path, *mesh_files.fixed_frame(path))
    assert [g.name for g in read.groups] == ["bus"] and read.groups[0].color == pytest.approx((0.2, 0.4, 0.6))
    mesh = read.groups[0].mesh
    assert mesh.vertices.min(axis=0) == pytest.approx(BOX.vertices.min(axis=0))
    assert mesh.vertices.max(axis=0) == pytest.approx(BOX.vertices.max(axis=0))
    _same_box(mesh)


def test_the_node_tree_places_each_node(tmp_path):
    """A child's transform follows its parent's: a parent moved 2 m along
    glTF x and a child turned 90 deg about glTF y and scaled 2 times, with
    a mirrored node whose winding is turned back outwards."""
    positions, triangles = _box_y_up()
    nodes = [{"name": "frame", "translation": [2.0, 0.0, 0.0], "children": [1, 2]},
             {"name": "arm", "mesh": 0, "rotation": [0.0, np.sin(np.pi / 4), 0.0, np.cos(np.pi / 4)],
              "scale": [2.0, 2.0, 2.0]},
             {"name": "twin", "mesh": 0, "matrix": [-1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]}]
    path = tmp_path / "tree.gltf"
    path.write_text(json.dumps(_gltf_document(nodes, positions, triangles)))
    read = mesh_files.read_mesh(path, "m", "y")
    arm, twin = (read.group(name).mesh for name in ("arm", "twin"))
    assert np.mean(arm.vertices, axis=0) == pytest.approx([2.0, 0.0, 0.0])
    # glTF extents (1, 3, 2), turned about glTF y to (2, 3, 1), scaled to (4, 6, 2): body (4, 2, 6).
    assert np.ptp(arm.vertices, axis=0) == pytest.approx([4.0, 2.0, 6.0])
    assert shapes_volume(arm) == pytest.approx(48.0)
    assert shapes_volume(twin) == pytest.approx(6.0)  # mirrored, still wound outwards


def test_buffers_come_from_the_glb_or_a_file_beside_the_gltf(tmp_path):
    """A .bin beside the .gltf is read; one in another folder is refused."""
    positions, triangles = _box_y_up()
    document = _gltf_document([{"name": "bus", "mesh": 0}], positions, triangles)
    blob = base64.b64decode(document["buffers"][0]["uri"].split(",", 1)[1])
    (tmp_path / "sat.bin").write_bytes(blob)
    document["buffers"][0]["uri"] = "sat.bin"
    path = tmp_path / "sat.gltf"
    path.write_text(json.dumps(document))
    _same_box(mesh_files.read_mesh(path, "m", "y").groups[0].mesh)
    assert mesh_files.companion_files(path) == [tmp_path / "sat.bin"]
    document["buffers"][0]["uri"] = "../elsewhere.bin"
    path.write_text(json.dumps(document))
    with pytest.raises(ObjError, match="not in the file's own folder"):
        mesh_files.read_mesh(path, "m", "y")
    assert mesh_files.companion_files(path) == []


@pytest.mark.parametrize("extra, reason", [
    ({"extensionsRequired": ["KHR_draco_mesh_compression"]}, "KHR_draco_mesh_compression"),
    ({"asset": {"version": "1.0"}}, "only 2.0"),
])
def test_a_gltf_file_this_reader_cannot_read_says_why(tmp_path, extra, reason):
    """Compressed meshes and glTF 1.0 are refused with the reason."""
    positions, triangles = _box_y_up()
    path = tmp_path / "bad.gltf"
    path.write_text(json.dumps(_gltf_document([{"mesh": 0}], positions, triangles, extra)))
    with pytest.raises(ObjError, match=reason):
        mesh_files.read_mesh(path, "m", "y")


def test_sparse_accessors_and_malformed_files_are_refused(tmp_path):
    """A sparse accessor and a node naming a missing mesh give ObjError."""
    positions, triangles = _box_y_up()
    document = _gltf_document([{"mesh": 0}], positions, triangles)
    document["accessors"][0]["sparse"] = {"count": 1}
    path = tmp_path / "bad.gltf"
    path.write_text(json.dumps(document))
    with pytest.raises(ObjError, match="sparse"):
        mesh_files.read_mesh(path, "m", "y")
    path.write_text(json.dumps(_gltf_document([{"mesh": 5}], positions, triangles)))
    with pytest.raises(ObjError, match="malformed"):
        mesh_files.read_mesh(path, "m", "y")


def test_lines_and_points_are_left_out_with_a_warning(tmp_path):
    """Only triangles make a part: a lines primitive is said and skipped."""
    positions, triangles = _box_y_up()
    document = _gltf_document([{"name": "bus", "mesh": 0}], positions, triangles)
    document["meshes"][0]["primitives"].append({"attributes": {"POSITION": 0}, "mode": 1})
    path = tmp_path / "lines.gltf"
    path.write_text(json.dumps(document))
    read = mesh_files.read_mesh(path, "m", "y")
    assert len(read.groups[0].mesh.triangles) == 12 and "points or lines" in read.warnings[0]


@pytest.mark.parametrize("suffix", [".glb", ".gltf"])
def test_the_written_gltf_reads_back_as_the_same_parts(tmp_path, suffix):
    """write_gltf then read_gltf: the same names, colours and vertices
    (to float32), in the body frame again."""
    panel = shapes.mesh("box", {"x": 0.02, "y": 1.0, "z": 0.5}).transformed(np.eye(3), [0.0, 1.2, 0.3])
    groups = [ObjGroup("bus", BOX, (0.8, 0.7, 0.1)), ObjGroup("panel +y", panel, None)]
    path = mesh_files.write_mesh(tmp_path / f"sat{suffix}", groups)
    read = mesh_files.read_mesh(path, "m", "y")
    assert [g.name for g in read.groups] == ["bus", "panel +y"]
    assert read.groups[0].color == pytest.approx((0.8, 0.7, 0.1)) and read.groups[1].color == pytest.approx(
        (0.7, 0.7, 0.7))
    for written, back in zip(groups, read.groups):
        assert back.mesh.vertices == pytest.approx(written.mesh.vertices, abs=1e-6)
        assert np.array_equal(back.mesh.triangles, written.mesh.triangles)
    if suffix == ".glb":
        assert path.read_bytes()[:4] == b"glTF"


def test_a_model_part_can_come_from_an_stl_file(tmp_path):
    """derive reads the mesh by its extension: the box's mass properties."""
    path = tmp_path / "block.stl"
    _binary_stl(path, BOX)
    model = SpacecraftModelConfig(meshes=[ModelMeshConfig(path="block.stl", units="m", up_axis="z")], parts=[
        ModelPartConfig(name="block", shape="mesh", mesh_index=0, mesh_group="block", mass_kg=6.0)])
    derived = model3d.derive(model, tmp_path)
    assert derived.errors == []
    assert np.diag(derived.mass_properties.inertia_kg_m2) == pytest.approx(
        [6.0 / 12.0 * (4.0 + 9.0), 6.0 / 12.0 * (1.0 + 9.0), 6.0 / 12.0 * (1.0 + 4.0)])


def test_the_extension_picks_the_reader_and_others_are_refused(tmp_path):
    """.OBJ in capitals is an .obj; a .ply file is not read."""
    path = tmp_path / "BOX.OBJ"
    obj_io.write_obj(path, [ObjGroup("box", BOX)])
    assert [g.name for g in mesh_files.read_mesh(path).groups] == ["box"]
    with pytest.raises(ObjError, match="not a mesh file this app reads"):
        mesh_files.read_mesh(tmp_path / "part.ply")
    assert mesh_files.companion_files(path) == [tmp_path / "BOX.mtl"]


def test_the_model_command_writes_gltf(tmp_path, capsys):
    """``spacemissionstudio model --export-gltf`` writes a .glb the reader reads."""
    from spacemissionstudio.schema.scenario import GravityConfig, OrbitIC, Scenario, SpacecraftConfig

    model = SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=10.0)])
    sc = SpacecraftConfig(name="sat", model=model, orbit=OrbitIC(
        type="cartesian", position_km=[6678.0, 0.0, 0.0], velocity_km_s=[0.0, 7.7258, 0.0]))  # [km], [km/s]
    model3d.apply(sc, model3d.derive(model))
    scenario = Scenario(name="m", epoch_utc="2030-01-01T00:00:00", simulation_mode="full_attitude",
                        gravity=GravityConfig(central_body="earth", central_body_degree=0), spacecraft=[sc])
    path = tmp_path / "s.json"
    scenario.save(path)
    assert cli.main(["model", str(path), "--export-gltf", str(tmp_path / "sat.glb")]) == 0
    assert "glTF 2.0" in capsys.readouterr().out
    assert [g.name for g in mesh_files.read_mesh(tmp_path / "sat.glb", "m", "y").groups] == ["bus"]
