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
"""Element editing and FE mesh import (thermal coherence review S5,
decisions EE-01 to EE-06): element moves split a meshed node and keep the
moved elements' heat capacity, a move made on another cut is refused, an
imported mesh's own triangles can be the elements, and a Nastran bulk
data file reads as a mesh. Section version 11 holds only what uses them.
No Basilisk."""

import dataclasses
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.model3d import mesh_files
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d.obj_io import ObjError
from spacemissionstudio.schema.model import ModelMeshConfig
from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.thermal import (ThermalConfig, ThermalContext, ThermalElementMoveConfig,
                                               ThermalMeshConfig, ThermalNodeConfig, compact, required_version)
from spacemissionstudio.thermal import mesh, meshed
from spacemissionstudio.thermal.network import ThermalModelError

# A box 1 x 2 x 3 m centred on the origin: GRIDs in small, large and free field, a real with its exponent
# without E (5.-1), CQUAD4s wound outwards, two properties (2 named by a Femap comment) and a solid left out.
_BOX_BDF = """\
$ a box for the thermal import test
$ Femap Property 2 : radiator
BEGIN BULK
GRID           1        -5.-1   -1.0    -1.5
GRID           2         0.5    -1.0    -1.5
GRID*                  3                             0.5             1.0
*                   -1.5
GRID,4,,-0.5,1.0,-1.5
GRID           5        -0.5    -1.0     1.5
GRID           6         0.5    -1.0     1.5
GRID           7         0.5     1.0     1.5
GRID           8        -0.5     1.0     1.5
CQUAD4       101       1       1       4       3       2
CQUAD4       102       1       5       6       7       8
CQUAD4       103       1       1       2       6       5
CQUAD4       104       1       3       4       8       7
CQUAD4       105       2       1       5       8       4
CQUAD4       106       2       2       3       7       6
CHEXA        201       9       1       2       3       4       5       6
+              7       8
ENDDATA
"""


def _bdf(tmp_path, text=_BOX_BDF, name="box.bdf"):
    path = tmp_path / name
    path.write_text(text)
    return path


def test_a_nastran_file_reads_as_a_mesh_a_group_per_property(tmp_path):
    """Six CQUAD4s give twelve triangles in two groups, named by the
    property comment or "property <PID>"; the solid is named as left out;
    millimetres are converted."""
    read = mesh_files.read_mesh(_bdf(tmp_path), "m", "z")
    assert [g.name for g in read.groups] == ["property 1", "radiator"]
    assert [len(g.mesh.triangles) for g in read.groups] == [8, 4]
    assert read.warnings == ["1 CHEXA element left out: only shell elements make the surface"]
    points = np.vstack([g.mesh.vertices for g in read.groups])
    assert points.min(axis=0) == pytest.approx([-0.5, -1.0, -1.5]) and points.max(axis=0) == pytest.approx(
        [0.5, 1.0, 1.5])
    in_mm = mesh_files.read_mesh(_bdf(tmp_path, name="box.nas"), "mm", "z")
    assert np.vstack([g.mesh.vertices for g in in_mm.groups]).max(axis=0) == pytest.approx([5e-4, 1e-3, 1.5e-3])


def test_a_nastran_file_the_reader_cannot_take_is_refused_with_the_line(tmp_path):
    """A GRID in another coordinate system, an element naming a missing
    GRID, an INCLUDE and a file without shells are refused."""
    for text, message in ((_BOX_BDF.replace("GRID           2        ", "GRID           2       5"),
                           "coordinate system 5"),
                          (_BOX_BDF.replace("CQUAD4       106       2       2", "CQUAD4       106       2      99"),
                           "names GRID 99"),
                          ("BEGIN BULK\nINCLUDE 'more.bdf'\n", "INCLUDE is not read"),
                          ("BEGIN BULK\nGRID,1,,0.,0.,0.\nENDDATA\n", "no shell elements")):
        with pytest.raises(ObjError, match=message):
            mesh_files.read_mesh(_bdf(tmp_path, text), "m", "z")


def _spacecraft(tmp_path, thermal):
    """A spacecraft whose 3D model is the Nastran box, one part per
    property (each an open surface: mass over the shell)."""
    model = SpacecraftModelConfig(meshes=[ModelMeshConfig(path=str(_bdf(tmp_path)), units="m", up_axis="z")], parts=[
        ModelPartConfig(name="walls", shape="mesh", mesh_index=0, mesh_group="property 1", mass_kg=8.0,
                        material="white_paint_z93", distribution="shell"),
        ModelPartConfig(name="radiator", shape="mesh", mesh_index=0, mesh_group="radiator", mass_kg=2.0,
                        material="white_paint_z93", distribution="shell")])
    return SimpleNamespace(name="sat", model=model, thermal=thermal, solar_arrays=[])


def test_a_model_part_comes_from_a_nastran_file(tmp_path):
    """derive reads the parts of the .bdf by their property groups."""
    sc = _spacecraft(tmp_path, None)
    derived = model3d.derive(sc.model, tmp_path)
    assert derived.errors == [] and {p.name for p in derived.parts} == {"walls", "radiator"}


def test_the_imported_element_type_keeps_the_meshs_own_triangles(tmp_path):
    """Element type imported: each of the mesh's triangles is an element
    (eight for the walls), covering their area; triangle cuts them to
    size, quad once per face; a shape part is refused."""
    thermal = ThermalConfig(nodes=[ThermalNodeConfig("walls", ["walls"], mesh=ThermalMeshConfig(
        element_size_m=0.5, element_type="imported")), ThermalNodeConfig("radiator", ["radiator"])])
    sc = _spacecraft(tmp_path, thermal)
    geom = meshed.build_geometry(sc, thermal, tmp_path)
    walls = geom.mesh.of_part("walls")
    assert len(walls) == 8 and sum(e.area_m2 for e in walls) == pytest.approx(2 * (1 * 2 + 1 * 3))  # the -z, +z, -y and +y faces
    thermal.nodes[0].mesh.element_type = "triangle"
    assert len(meshed.build_geometry(sc, thermal, tmp_path).mesh.of_part("walls")) > 8
    box = ModelPartConfig(name="bus", shape="box", mass_kg=5.0, dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0})
    with pytest.raises(mesh.MeshError, match="it is a box: use quad or triangle"):
        mesh.build(SpacecraftModelConfig(parts=[box]), {"bus": mesh.Cut(0.5, "imported")})


def _split(element_size=0.5):
    """A box node "bus" meshed at ``element_size`` and an empty meshed
    node "spot" that gets bus #1 and #2."""
    box = ModelPartConfig(name="bus", shape="box", mass_kg=50.0, material="white_paint_z93",
                          dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0})
    thermal = ThermalConfig(nodes=[ThermalNodeConfig("bus", ["bus"], mesh=ThermalMeshConfig(element_size_m=element_size)),
                                   ThermalNodeConfig("spot", [], mesh=ThermalMeshConfig(element_size_m=element_size))])
    sc = SimpleNamespace(name="sat", model=SpacecraftModelConfig(parts=[box]), thermal=thermal, solar_arrays=[])
    return sc, thermal


def test_an_element_move_splits_a_node_and_moves_the_heat_capacity_with_it():
    """bus #1 and #2 move to spot: spot has those two elements and their
    capacity, bus the rest, and the total heat capacity is unchanged."""
    sc, thermal = _split()
    plain_thermal = dataclasses.replace(thermal, nodes=thermal.nodes[:1])
    plain, _groups = meshed.build_network(sc, plain_thermal, meshed.build_geometry(sc, plain_thermal))
    geom = meshed.build_geometry(sc, thermal)
    mine, cut = meshed.picked_cut(geom.mesh, thermal, "bus")
    assert len(mine) == 24 and cut == mesh.fingerprint([geom.mesh.elements[k] for k in mine])
    thermal.element_moves = [ThermalElementMoveConfig("hot spot", "bus", "spot", [1, 2], cut)]
    net, groups = meshed.build_network(sc, thermal, geom)
    assert [len(m) for m in groups.members] == [22, 2]
    assert [groups.element_of[k] for k in groups.members[1]] == mine[:2]
    assert net.capacitance_j_k.sum() == pytest.approx(plain.capacitance_j_k.sum(), rel=1e-12)
    assert net.capacitance_j_k[groups.members[1]] == pytest.approx(plain.capacitance_j_k[:2], rel=1e-12)
    assert groups.weights[1].sum() == pytest.approx(1.0) and "(moved)" in net.capacitance_how[groups.members[1][0]]
    assert {net.group_of[f.node] for f in net.facets} == {0, 1}


def test_a_move_picked_on_another_cut_or_past_the_last_element_is_refused():
    """With bus cut finer, the numbers name other elements: the solve
    refuses the move and says to pick them again; #25 of 24 is refused."""
    sc, thermal = _split()
    geom = meshed.build_geometry(sc, thermal)
    _mine, cut = meshed.picked_cut(geom.mesh, thermal, "bus")
    thermal.element_moves = [ThermalElementMoveConfig("hot spot", "bus", "spot", [25], cut)]
    with pytest.raises(ThermalModelError, match="has 24 elements, no #25"):
        meshed.build_network(sc, thermal, geom)
    finer, thermal = _split(0.25)
    thermal.element_moves = [ThermalElementMoveConfig("hot spot", "bus", "spot", [1], cut)]
    with pytest.raises(ThermalModelError, match="cut otherwise than when its elements were picked"):
        meshed.build_network(finer, thermal, meshed.build_geometry(finer, thermal))


def _context(parts):
    return ThermalContext(parts, {"white_paint_z93"}, (), ())


@pytest.mark.parametrize("change, message", [
    (lambda t: t.nodes[1].__setattr__("mesh", None), "node 'spot' is not meshed"),
    (lambda t: t.element_moves.append(ThermalElementMoveConfig("again", "bus", "spot", [2], "0" * 12)),
     "bus #2 is moved by 'hot spot' too"),
    (lambda t: t.element_moves.append(ThermalElementMoveConfig("chain", "spot", "bus", [1], "0" * 12)),
     "gets elements of another move"),
    (lambda t: t.element_moves[0].__setattr__("cut", "xyz"), "12-character fingerprint"),
    (lambda t: t.nodes[0].mesh.__setattr__("element_type", "imported"), "bus is a shape: use quad or triangle"),
])
def test_each_element_move_rule_names_what_is_wrong(change, message):
    """A move to a lumped node, an element moved twice, a move from a node
    that got moved elements, a bad fingerprint and imported on a shape."""
    _sc, thermal = _split()
    thermal.element_moves = [ThermalElementMoveConfig("hot spot", "bus", "spot", [1, 2], "0123456789ab")]
    thermal.validate("sat", _context({"bus": ("+x", "-x", "+y", "-y", "+z", "-z")}))
    change(thermal)
    with pytest.raises(ScenarioValidationError, match=message):
        thermal.validate("sat", _context({"bus": ("+x", "-x", "+y", "-y", "+z", "-z")}))


def test_version_11_holds_only_moves_and_imported_elements():
    """A meshed section stays version 5; a move or the imported element
    type makes it 11, and the move saves as given."""
    _sc, thermal = _split()
    assert compact(dataclasses.asdict(thermal))["version"] == 5
    thermal.element_moves = [ThermalElementMoveConfig("hot spot", "bus", "spot", [1, 2], "0123456789ab")]
    saved = compact(dataclasses.asdict(thermal))
    assert saved["version"] == 11 and saved["element_moves"] == [
        {"name": "hot spot", "from_node": "bus", "node": "spot", "elements": [1, 2], "cut": "0123456789ab"}]
    thermal.element_moves = []
    thermal.nodes[0].mesh.element_type = "imported"
    assert required_version(dataclasses.asdict(thermal)) == 11
