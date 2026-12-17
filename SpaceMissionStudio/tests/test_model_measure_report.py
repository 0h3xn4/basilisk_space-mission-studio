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

"""Measuring and checking a model (model editor review slice S6) and the
mass properties report (slice S7, findings ME-09 and ME-13)."""

import json
import math

import numpy as np
import pytest

from spacemissionstudio.model3d import mass_import, mass_report, measure, shapes
from spacemissionstudio.model3d import model as model3d
from spacemissionstudio.model3d.geometry import Mesh, rotation_matrix
from spacemissionstudio.schema.scenario import (MaterialConfig, ModelPartConfig, MountedEquipmentConfig, MountConfig,
                                                SpacecraftModelConfig)


def _box(x, y, z, position=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0)) -> Mesh:
    return shapes.mesh("box", {"x": x, "y": y, "z": z}).transformed(rotation_matrix(rotation), position)


def _derived(*named_meshes) -> model3d.DerivedModel:
    derived = model3d.DerivedModel()
    derived.parts = [model3d.DerivedPart(name, mesh, (0.5, 0.5, 0.5), True) for name, mesh in named_meshes]
    return derived


# -- distance ------------------------------------------------------------------------------------------------

def test_the_distance_between_two_boxes_face_to_face():
    """Two unit boxes 3 m apart along x, one shifted in y: 2 m between their
    facing faces, along x, measured exactly."""
    gap = measure.distance(_box(1, 1, 1), _box(1, 1, 1, (3.0, 0.2, 0.0)))
    assert gap.distance_m == pytest.approx(2.0)
    assert gap.delta_m[0] == pytest.approx(2.0)
    assert gap.exact


def test_the_distance_between_two_boxes_edge_to_edge():
    """Boxes offset diagonally in x and y: their nearest edges are sqrt(2) m
    apart."""
    gap = measure.distance(_box(1, 1, 1), _box(1, 1, 1, (2.0, 2.0, 0.0)))
    assert gap.distance_m == pytest.approx(math.sqrt(2.0))


def test_the_distance_between_crossed_bars_comes_from_their_edges():
    """Two bars crossed one above the other: no vertex is closest to a
    face, so only the edge-to-edge test finds the gap."""
    low = _box(1.0, 0.1, 0.1)
    high = _box(0.1, 1.0, 0.1, (0.0, 0.0, 0.5))
    assert measure.distance(low, high).distance_m == pytest.approx(0.4)


def test_a_turned_box_is_measured_to_its_nearest_corner():
    """A box turned 45 deg about z: the distance goes to its corner that
    points at the other box."""
    turned = _box(1, 1, 1, (2.0, 0.0, 0.0), rotation=(0.0, 0.0, 45.0))
    expected = 2.0 - 0.5 - math.sqrt(0.5)
    assert measure.distance(_box(1, 1, 1), turned).distance_m == pytest.approx(expected)


def test_crossing_surfaces_are_zero_apart():
    """Two bars crossing each other: their surfaces cross, so the distance
    is 0."""
    gap = measure.distance(_box(2.0, 0.2, 0.2), _box(0.2, 2.0, 0.2, (0.0, 0.0, 0.05)))
    assert gap.distance_m == 0.0


def test_very_detailed_parts_are_measured_from_their_vertices(monkeypatch):
    """Above MAX_PAIR_WORK the distance comes from the vertices alone and
    says it is not exact."""
    monkeypatch.setattr(measure, "MAX_PAIR_WORK", 100)  # exact needs 516 pairs; 64 vertex pairs fit
    gap = measure.distance(_box(1, 1, 1), _box(1, 1, 1, (3.0, 0.0, 0.0)))
    assert not gap.exact
    assert gap.distance_m == pytest.approx(2.0)


def test_the_bounding_box_of_several_parts():
    """The box around two parts: its low corner, size and centre; no parts
    give no box."""
    box = measure.bounding_box([_box(1, 1, 1), _box(1, 2, 1, (2.0, 0.0, 0.0))])
    assert box.low == pytest.approx((-0.5, -1.0, -0.5))
    assert box.size_m == pytest.approx((3.0, 2.0, 1.0))
    assert box.center_m == pytest.approx((1.0, 0.0, 0.0))
    assert measure.bounding_box([]) is None


# -- checks --------------------------------------------------------------------------------------------------

def test_parts_side_by_side_or_apart_raise_no_warning():
    """Parts that only touch, or stand apart, give no check warning."""
    assert measure.check(_derived(("a", _box(1, 1, 1)), ("b", _box(1, 1, 1, (1.0, 0.0, 0.0))))) == []
    assert measure.check(_derived(("a", _box(1, 1, 1)), ("b", _box(1, 1, 1, (5.0, 0.0, 0.0))))) == []


def test_crossed_bars_overlap():
    """Bars whose surfaces cross are reported as overlapping."""
    warnings = measure.check(_derived(("a", _box(2.0, 0.2, 0.2)), ("b", _box(0.2, 2.0, 0.2))))
    assert warnings == ["parts 'a' and 'b' overlap: their surfaces cross"]


def test_boxes_of_the_same_section_that_overlap_are_found():
    """A panel placed 0.1 m into the bus: every edge lies in the other's
    faces, so only the points just inside each part show the overlap."""
    warnings = measure.check(_derived(("bus", _box(1, 1, 1)), ("panel", _box(1, 1, 1, (0.9, 0.0, 0.0)))))
    assert warnings == ["parts 'bus' and 'panel' overlap: one reaches into the other"]


def test_an_inner_part_is_reported_only_when_its_faces_are_facets():
    """A tank inside the bus is reported only while its faces count in the
    surface model (they would be facets out in the flow)."""
    bus, tank = ("bus", _box(2, 2, 2)), ("tank", _box(0.5, 0.5, 0.5))
    parts = [ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 2, "y": 2, "z": 2}),
             ModelPartConfig(name="tank", shape="box", dimensions_m={"x": 0.5, "y": 0.5, "z": 0.5})]
    warnings = measure.check(_derived(bus, tank), parts)
    assert len(warnings) == 1 and warnings[0].startswith("part 'tank' lies inside part 'bus' but its faces")
    parts[1].in_surface_model = False
    assert measure.check(_derived(bus, tank), parts) == []


def test_a_mesh_wound_inside_out_is_reported():
    """A closed mesh part whose triangles face inwards is reported; the same
    mesh wound outwards is not."""
    box = _box(1, 1, 1)
    inside_out = Mesh(box.vertices, box.triangles[:, ::-1])
    parts = [ModelPartConfig(name="cad", shape="mesh", mesh_index=0, mesh_group="g")]
    warnings = measure.check(_derived(("cad", inside_out)), parts)
    assert len(warnings) == 1 and "wound inside out" in warnings[0]
    assert measure.check(_derived(("cad", box)), parts) == []


def test_winding_numbers_inside_outside():
    """The winding number of a closed box is 1 for a point inside and 0 for
    a point outside."""
    numbers = measure.winding_numbers(np.array([[0.0, 0.0, 0.0], [2.0, 0.0, 0.0]]), _box(1, 1, 1))
    assert numbers == pytest.approx([1.0, 0.0], abs=1e-9)


# -- mass report ---------------------------------------------------------------------------------------------

def _model() -> SpacecraftModelConfig:
    return SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=100.0),
        ModelPartConfig(name="tank", shape="sphere", dimensions_m={"diameter": 0.4}, mass_kg=20.0,
                        position_b_m=[0.0, 0.0, 0.2], material="titanium_6al_4v"),
        ModelPartConfig(name="wing", shape="panel", dimensions_m={"width": 1.0, "length": 2.0, "thickness": 0.02},
                        mass_kg=6.0, distribution="shell", position_b_m=[0.0, 1.5, 0.0], counts_toward_mass=False),
        ModelPartConfig(name="feed", shape="cylinder", dimensions_m={"diameter": 0.1, "height": 0.2},
                        position_b_m=[0.0, 0.0, 0.6])])


def test_the_report_adds_up_to_the_computed_mass_properties():
    """ME-13: one row per counted part and mounted equipment, adding up to
    the model's computed mass properties."""
    model = _model()
    model.equipment = [MountedEquipmentConfig(name="camera", kind="camera", mass_kg=2.0,
                                              mount=MountConfig(part="bus", position_m=[0.0, 0.0, 0.5]))]
    derived = model3d.derive(model)
    rep = mass_report.report(model, derived)
    assert [row.name for row in rep.rows] == ["bus", "tank", "wing", "feed", "camera"]
    counted = [row.props for row in rep.rows if row.props is not None]
    combined = mass_report.mp.combine(counted)
    assert combined.mass_kg == pytest.approx(122.0) == pytest.approx(derived.computed.mass_kg)
    assert combined.inertia_kg_m2 == pytest.approx(derived.computed.inertia_kg_m2)
    assert sum(row.share(rep.total.mass_kg) for row in rep.rows) == pytest.approx(1.0)
    wing = rep.rows[2]
    assert not wing.counts and wing.props is None and wing.share(rep.total.mass_kg) == 0.0


def test_inertia_about_b_and_a_custom_point_follow_the_parallel_axis_theorem():
    """The inertia about B and about a custom point follow the parallel axis
    theorem from the one about the centre of mass."""
    rep = mass_report.report(_model(), model3d.derive(_model()))
    total = rep.total
    d = total.center_of_mass_m
    expected = total.inertia_kg_m2 + total.mass_kg * (d @ d * np.eye(3) - np.outer(d, d))
    assert rep.inertia_about("origin") == pytest.approx(expected)
    assert rep.inertia_about("custom", total.center_of_mass_m) == pytest.approx(total.inertia_kg_m2)
    with pytest.raises(ValueError):
        rep.inertia_about("elsewhere")


@pytest.mark.parametrize("shape, dims, volume, area", [
    ("box", {"x": 1.0, "y": 2.0, "z": 3.0}, 6.0, 22.0),
    ("panel", {"width": 1.0, "length": 2.0, "thickness": 0.5}, 1.0, 7.0),
    ("cylinder", {"diameter": 2.0, "height": 1.0}, math.pi, 4.0 * math.pi),
    ("sphere", {"diameter": 2.0}, 4.0 / 3.0 * math.pi, 4.0 * math.pi),
    ("cone", {"base_diameter": 2.0, "height": 1.0}, math.pi / 3.0, math.pi + math.pi * math.sqrt(2.0)),
])
def test_shape_volumes_and_areas_are_the_exact_closed_forms(shape, dims, volume, area):
    """Each shape's volume and area are the closed-form values."""
    assert mass_report.shape_volume_area(shape, dims) == pytest.approx((volume, area))


def test_a_prisms_volume_matches_its_mesh():
    """A prism's closed-form volume and area match those of its mesh."""
    dims = {"width_across_flats": 1.0, "height": 2.0}
    volume, area = mass_report.shape_volume_area("prism", dims, sides=8)
    assert (volume, area) == pytest.approx(mass_report.mesh_volume_area(shapes.mesh("prism", dims, sides=8)))


def test_an_open_mesh_has_no_volume():
    """A mesh with a missing face has an area but no volume."""
    box = _box(1, 1, 1)
    volume, area = mass_report.mesh_volume_area(Mesh(box.vertices, box.triangles[:-2]))
    assert volume is None and area == pytest.approx(5.0)


def test_zero_mass_parts_are_the_counted_ones_without_mass():
    """ME-09: the zero-mass list names the parts that count toward the mass
    but have none."""
    assert mass_report.zero_mass_parts(_model()) == ["feed"]


def test_mass_from_density_uses_the_models_own_material_first():
    """Mass from density takes the model's own material before the
    library's, and says why when it cannot."""
    model = _model()
    derived = model3d.derive(model)
    tank = model.parts[1]
    library, why = mass_report.mass_from_density(model, tank, None)
    assert why == "" and library > 0.0
    model.materials = [MaterialConfig(name="titanium_6al_4v", density_kg_m3=1000.0)]
    mass, _ = mass_report.mass_from_density(model, tank, None)
    assert mass == pytest.approx(1000.0 * 4.0 / 3.0 * math.pi * 0.2 ** 3)
    wing = model.parts[2]
    assert mass_report.mass_from_density(model, wing, None)[0] is None  # a shell
    assert "no material" in mass_report.mass_from_density(model, model.parts[3], derived.parts[3])[1]


def test_a_mass_spreads_by_volume():
    """A total mass spread over parts goes to each in proportion to its
    volume."""
    model = _model()
    derived = model3d.derive(model)
    masses = mass_report.spread_by_volume(model, derived, 10.0, ["bus", "feed"])
    feed_volume = math.pi * 0.05 ** 2 * 0.2
    assert sum(masses.values()) == pytest.approx(10.0)
    assert masses["feed"] / masses["bus"] == pytest.approx(feed_volume / 1.0)


def test_the_json_export_imports_back_the_same_values(tmp_path):
    """The JSON export carries the spacecraft, the parts and the totals, and
    the mass import reads the same values back."""
    model = _model()
    rep = mass_report.report(model, model3d.derive(model))
    path = tmp_path / "mass.json"
    mass_report.write_json(path, rep, "sat-1", "origin")
    data = json.loads(path.read_text())
    assert data["spacecraft"] == "sat-1" and len(data["parts"]) == 4
    assert data["reference_point_m"] == [0.0, 0.0, 0.0]
    config, notes = mass_import.read_mass_properties(path)
    tidy = model3d.tidy(rep.total)
    assert notes == []
    assert config.mass_kg == pytest.approx(tidy.mass_kg)
    assert config.center_of_mass_b_m == pytest.approx(list(tidy.center_of_mass_m))
    assert config.inertia_kg_m2 == pytest.approx(list(tidy.inertia_kg_m2.reshape(9)))


def test_the_csv_export_imports_back_the_same_values(tmp_path):
    """The CSV export reads back through the mass import with the same mass,
    centre of mass and inertia."""
    model = _model()
    rep = mass_report.report(model, model3d.derive(model))
    path = tmp_path / "mass.csv"
    mass_report.write_csv(path, rep)
    config, _ = mass_import.read_mass_properties(path)
    assert config.inertia_kg_m2 == pytest.approx(list(model3d.tidy(rep.total).inertia_kg_m2.reshape(9)))


def test_the_parts_table_has_one_row_per_part(tmp_path):
    """The parts table CSV has a header and one row per part."""
    model = _model()
    rep = mass_report.report(model, model3d.derive(model))
    path = tmp_path / "parts.csv"
    mass_report.write_parts_csv(path, rep)
    lines = path.read_text().splitlines()
    assert lines[0] == ",".join(mass_report.PARTS_CSV_HEADER)
    assert len(lines) == 5 and lines[1].startswith("bus,part,100,yes,")


def test_a_model_without_mass_cannot_be_exported(tmp_path):
    """Exporting the report of a model with no parts and no mass raises ValueError."""
    model = SpacecraftModelConfig(parts=[])
    rep = mass_report.report(model, model3d.derive(model))
    with pytest.raises(ValueError):
        mass_report.write_json(tmp_path / "x.json", rep)
