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
"""The mesh workbench's engine and format (thermal coherence review
TC-03/TC-04, decisions MW-01 to MW-03): triangles cover each shape's faces
exactly and stay joined; a face cut to its own size stays joined to its
neighbours along the length they share; a sphere and an imported mesh are
cut to size in triangles; a version 5 mesh cuts as before, bit for bit;
the element type, the face sizes and the kept Generate choices save as
thermal section version 6 and only when used."""

import collections
import copy
import dataclasses
import json

import numpy as np
import pytest

from spacemissionstudio.model3d import shapes
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import ModelPartConfig, Scenario, SpacecraftModelConfig, scenario_text
from spacemissionstudio.schema.thermal import (ThermalConfig, ThermalGenerationConfig, ThermalGenerationPartConfig,
                                               ThermalMeshConfig, ThermalNodeConfig, compact, required_version)
from spacemissionstudio.thermal import generate, mesh, meshed, network, solver

from test_scenario_hashes import _TEMPLATES

_TEMPLATE_33 = _TEMPLATES / "33_microsat_thermal.json"


def _model(*parts):
    return SpacecraftModelConfig(parts=list(parts))


def _box(name="bus", x=1.0, y=0.8, z=0.6, mass=50.0, **kw):  # [m], [kg]
    return ModelPartConfig(name=name, shape="box", mass_kg=mass, dimensions_m={"x": x, "y": y, "z": z}, **kw)


def _spacecraft(thermal, *parts):
    from types import SimpleNamespace

    return SimpleNamespace(name="sat", model=_model(*parts), thermal=thermal, solar_arrays=[])


def _faces_areas(cut, part):
    got: dict = {}
    for element in cut.of_part(part.name):
        for skin in element.skins:
            got[skin.face] = got.get(skin.face, 0.0) + skin.area_m2
    return got


def _degrees(cut):
    degree = collections.Counter()
    for edge in mesh.edges(cut):
        degree[edge.a] += 1
        degree[edge.b] += 1
    return degree


def _connected(cut, part) -> bool:
    indices = cut.by_part[part]
    links = collections.defaultdict(set)
    for edge in mesh.edges(cut):
        links[edge.a].add(edge.b)
        links[edge.b].add(edge.a)
    seen, todo = {indices[0]}, [indices[0]]
    while todo:
        for other in links[todo.pop()]:
            if other not in seen:
                seen.add(other)
                todo.append(other)
    return seen == set(indices)


_SHAPES = [_box(),
           ModelPartConfig(name="tube", shape="cylinder", mass_kg=5.0, dimensions_m={"diameter": 0.3, "height": 0.5},
                           position_b_m=[0.0, 0.0, 0.55]),
           ModelPartConfig(name="hex", shape="prism", mass_kg=2.0, dimensions_m={"width_across_flats": 0.2,
                                                                                  "height": 0.3},
                           position_b_m=[0.0, 0.6, 0.0]),
           ModelPartConfig(name="cone", shape="cone", mass_kg=1.0, dimensions_m={"base_diameter": 0.2, "height": 0.3},
                           position_b_m=[0.7, 0.0, 0.0], rotation_deg=[0.0, 90.0, 0.0]),
           ModelPartConfig(name="plate", shape="panel", mass_kg=2.0,
                           dimensions_m={"width": 0.6, "length": 0.5, "thickness": 0.01},
                           position_b_m=[0.0, 0.0, -0.305])]


def test_triangles_cover_each_shapes_faces_and_stay_joined():
    """Cut in triangles, the elements of a box, cylinder, prism, cone and
    panel add up to their faces' areas; a box has twice its quadrilaterals,
    each triangle joined to three neighbours; every part stays one piece."""
    model = _model(*_SHAPES)
    quads = mesh.build(model, {p.name: 0.1 for p in _SHAPES})
    cut = mesh.build(model, {p.name: mesh.Cut(0.1, "triangle") for p in _SHAPES})
    for part in _SHAPES:
        dims = {k: float(v) for k, v in part.dimensions_m.items()}
        true = {f.name: f.area_m2 for f in shapes.faces(part.shape, dims, sides=part.sides, segments=part.segments)}
        got = _faces_areas(cut, part)
        assert set(got) == set(true), part.name
        for face, area in true.items():
            assert got[face] == pytest.approx(area, rel=1e-9), (part.name, face)
        assert all(len(s.corners_b) == 3 for e in cut.of_part(part.name) for s in e.skins), part.name
        assert _connected(cut, part.name), part.name
    assert len(cut.of_part("bus")) == 2 * len(quads.of_part("bus"))
    assert {_degrees(cut)[e.index] for e in cut.of_part("bus")} == {3}
    assert all(len(e.skins) == 2 for e in cut.of_part("plate"))  # a panel's triangles keep both sides


def test_a_face_cut_finer_stays_joined_along_the_length_it_shares():
    """A box's +x face at a quarter of the size: it has 16 times the
    elements, and the elements on its border are joined to the coarse faces
    over exactly the face's perimeter (not only corner to corner)."""
    box = _box(x=0.8, y=0.8, z=1.0)
    coarse = mesh.build(_model(box), {"bus": 0.1})
    fine = mesh.build(_model(box), {"bus": mesh.Cut(0.1, "quad", (("+x", 0.025),))})
    count = collections.Counter(e.face for e in fine.of_part("bus"))
    assert count["+x"] == 16 * collections.Counter(e.face for e in coarse.of_part("bus"))["+x"]
    assert "bus" in fine.irregular and _connected(fine, "bus")
    across = sum(edge.length_m for edge in mesh.edges(fine)
                 if (fine.elements[edge.a].face == "+x") != (fine.elements[edge.b].face == "+x"))
    assert across == pytest.approx(2 * (0.8 + 1.0), rel=1e-9)  # [m] the +x face's perimeter
    assert _faces_areas(fine, box)["+x"] == pytest.approx(0.8, rel=1e-9)  # [m^2]


def test_a_sphere_is_cut_to_size_in_triangles():
    """Quadrilaterals give a sphere one element per face; triangles cut
    its faces to size, cover the same area and stay joined."""
    ball = ModelPartConfig(name="tank", shape="sphere", mass_kg=3.0, dimensions_m={"diameter": 0.4})
    once = mesh.build(_model(ball), {"tank": 0.05})
    cut = mesh.build(_model(ball), {"tank": mesh.Cut(0.05, "triangle")})
    assert len(cut.of_part("tank")) > 4 * len(once.of_part("tank"))
    area = sum(e.area_m2 for e in once.of_part("tank"))
    assert sum(e.area_m2 for e in cut.of_part("tank")) == pytest.approx(area, rel=1e-9)
    quality = mesh.quality(cut, ["tank"])
    assert quality.largest_m <= 0.05 * 1.0001 and _connected(cut, "tank")


def test_subdivide_keeps_area_and_winding():
    """A triangle cut into n x n triangles keeps its area and its normal."""
    tri = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 2.0, 0.0]]])  # [m]
    subs = mesh.subdivide(tri, 4)
    assert subs.shape == (16, 3, 3)
    cross = np.cross(subs[:, 1] - subs[:, 0], subs[:, 2] - subs[:, 0])
    assert 0.5 * np.linalg.norm(cross, axis=1).sum() == pytest.approx(1.0)
    assert np.all(cross[:, 2] > 0.0)


def test_a_version_5_mesh_cuts_as_before():
    """Template 33's nodes give plain sizes (no Cut), so the model is cut
    and joined exactly as version 5 cut it."""
    from spacemissionstudio.schema import load_scenario

    sc = load_scenario(_TEMPLATE_33).spacecraft[0]
    sizes = meshed.sizes_of(sc.thermal)
    assert sizes and all(isinstance(size, float) for size in sizes.values())
    cut = mesh.build(sc.model, sizes, arrays=sc.solar_arrays)
    assert not cut.irregular
    tri = copy.deepcopy(sc.thermal)
    tri.nodes[0].mesh.element_type = "triangle"
    assert isinstance(meshed.sizes_of(tri)[tri.nodes[0].parts[0]], mesh.Cut)


def test_triangles_conduct_close_to_quadrilaterals():
    """A bus heated on +x: in triangles the steady temperatures differ from
    the quadrilaterals' by a little, not by their spread (MW-02: slightly
    different temperatures only where the user picks triangles)."""
    bus = _box(material="white_paint_z93")
    temps = {}
    for kind in ("quad", "triangle"):
        thermal = ThermalConfig(nodes=[ThermalNodeConfig("bus", ["bus"], mesh=ThermalMeshConfig(
            element_size_m=0.1, thickness_m=0.002, element_type=kind))])
        sc = _spacecraft(thermal, bus)
        geom = meshed.build_geometry(sc, thermal)
        net, _groups = meshed.build_network(sc, thermal, geom)
        flux = np.array([[1000.0 if f.normal_b[0] > 0.5 else 0.0 for f in geom.facets]])  # [W/m^2] Sun on +x
        loads = solver.loads(net, np.array([0.0]), flux, np.zeros_like(flux), np.zeros_like(flux))
        t = solver.steady_state(net, loads.total()[0], loads.emission_w_k4)
        temps[kind] = (float(t.max()), float(t.min()))
        assert isinstance(net, network.Network)
    spread = temps["quad"][0] - temps["quad"][1]
    assert spread > 1.0  # [K] the face in the Sun is hotter
    assert abs(temps["triangle"][0] - temps["quad"][0]) < 0.25 * spread
    assert abs(temps["triangle"][1] - temps["quad"][1]) < 0.25 * spread


# -- the format (MW-01) --------------------------------------------------------------------------------------

def _raw() -> dict:
    return json.loads(_TEMPLATE_33.read_text(encoding="utf-8"))


def _thermal_of(raw: dict) -> dict:
    return next(sc for sc in raw["spacecraft"] if sc.get("thermal"))["thermal"]


def test_template_33_saves_as_version_5_text_unchanged():
    """A version 5 file saves as version 5, its section unchanged."""
    raw = _raw()
    saved = json.loads(scenario_text(Scenario.from_dict(copy.deepcopy(raw))))
    assert _thermal_of(saved) == _thermal_of(raw) and _thermal_of(saved)["version"] == 5


@pytest.mark.parametrize("change, written", [
    (lambda s: s["nodes"][0]["mesh"].update(element_type="triangle"), ("nodes", 0, "mesh", "element_type")),
    (lambda s: s["nodes"][0]["mesh"].update(face_sizes_m={"bus:+x": 0.02}), ("nodes", 0, "mesh", "face_sizes_m")),
    (lambda s: s.update(generation={"element_size_m": 0.05, "parts": [{"part": "bus", "element_type": "triangle"}]}),
     ("generation",)),
])
def test_version_6_is_written_only_when_used(change, written):
    """Triangles, a face size or kept Generate choices save as version 6
    and read back the same."""
    raw = _raw()
    section = _thermal_of(raw)
    change(section)
    scenario = Scenario.from_dict(copy.deepcopy(raw))
    scenario.validate()
    saved = _thermal_of(json.loads(scenario_text(scenario)))
    assert saved["version"] == 6
    value, expected = saved, section
    for key in written:
        value, expected = value[key], expected[key]
    assert value == expected
    again = _thermal_of(json.loads(scenario_text(Scenario.from_dict(json.loads(scenario_text(scenario))))))
    assert again == saved


def test_defaults_keep_version_5():
    """A quad element type and no face sizes are not written."""
    section = dataclasses.asdict(ThermalConfig(nodes=[ThermalNodeConfig("bus", ["bus"], mesh=ThermalMeshConfig(
        0.05, element_type="quad", face_sizes_m={}))]))
    out = compact(section)
    assert out["version"] == 5 and out["nodes"][0]["mesh"] == {"element_size_m": 0.05}
    assert required_version({"generation": {}}) == 6


@pytest.mark.parametrize("change, message", [
    (lambda s: s["nodes"][0]["mesh"].update(element_type="hexagon"), "element_type must be one of"),
    (lambda s: s["nodes"][0]["mesh"].update(face_sizes_m={"bus:+q": 0.02}), "'+q' is not a face of 'bus'"),
    (lambda s: s["nodes"][0]["mesh"].update(face_sizes_m={"radiator": 0.02}), "is not a face of the node's parts"),
    (lambda s: s["nodes"][0]["mesh"].update(face_sizes_m={"bus": 0.0}), "between 0.001 and 100 m"),
    (lambda s: s.update(generation={"element_type": "x"}), "generation: element_type must be one of"),
    (lambda s: s.update(generation={"parts": [{"part": "bus"}, {"part": "bus"}]}), "given more than once"),
])
def test_wrong_version_6_fields_are_refused(change, message):
    """A wrong element type, face or size is refused with what is wrong."""
    raw = _raw()
    change(_thermal_of(raw))
    with pytest.raises(ScenarioValidationError, match=message.replace("+", r"\+")):
        Scenario.from_dict(raw).validate()


def test_the_generator_takes_the_element_type_and_the_recipe_round_trips():
    """Triangles chosen for the model or one part land in the nodes'
    meshes; the choices become the section's generation and come back."""
    sc = _spacecraft(None, _box(material="white_paint_z93"), _box("tank", 0.2, 0.2, 0.2, 5.0,
                                                                   position_b_m=[0.0, 0.0, 1.0]))
    options = generate.GenerateOptions(element_size_m=0.2, element_type="quad",
                                       parts={"tank": generate.PartChoice(element_type="triangle")})
    made = generate.generate(sc, options=options)
    kinds = {node.name: node.mesh.element_type for node in made.thermal.nodes}
    assert kinds == {"bus": "quad", "tank": "triangle"}
    assert any(note.startswith("triangles: tank") for note in made.notes)
    recipe = generate.recipe_of(options)
    assert recipe == ThermalGenerationConfig(element_size_m=0.2, parts=[
        ThermalGenerationPartConfig(part="tank", element_type="triangle")])
    assert generate.options_of(recipe) == options
    auto = generate.recipe_of(generate.GenerateOptions())
    assert auto.element_size_m is None and auto.contact_coefficient_w_m2_k is None
    assert generate.options_of(auto) == generate.GenerateOptions()
