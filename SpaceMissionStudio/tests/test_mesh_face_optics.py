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

"""Optical properties per face for imported meshes (model editor review
2026-12, slice S14, decisions OP-1 to OP-5): a mesh's plane faces are
grouped by the part-frame axis they face, so a face property, an excluded
face and thermal's face material reach them as they reach a box's faces."""

import copy

import numpy as np
import pytest

from spacemissionstudio.model3d import shapes, surfaces
from spacemissionstudio.model3d.model import derive
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import FacePropertyConfig, MaterialConfig


def _template_43():
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
    from spacemissionstudio.schema.scenario import load_scenario

    path = sorted(TEMPLATES_DIR.glob("43_*.json"))[0]
    return load_scenario(path), path.parent


def _facets_of(derived, part: str) -> dict:
    return {f.name: f for f in derived.facets if f.name.startswith(f"{part}: ")}


def test_mesh_faces_are_grouped_by_the_axis_they_face():
    """A box read as a mesh gives one plane per side, each in the group of
    the axis it faces; a tilted normal goes to its largest component, and a
    tie to x, then y."""
    faces = surfaces.mesh_faces(shapes.mesh("box", {"x": 1.2, "y": 0.8, "z": 0.5}))
    assert sorted(f.group for f in faces) == sorted(["+x", "-x", "+y", "-y", "+z", "-z"])
    for face in faces:
        assert surfaces.direction_group(face.normal) == face.group
    assert surfaces.direction_group([0.3, 0.2, -0.9]) == "-z"
    assert surfaces.direction_group([0.0, -0.7071, 0.7071]) == "-y"
    assert surfaces.direction_group([1.0, 1.0, 0.0]) == "+x"


def test_a_face_property_on_a_mesh_part_sets_the_facets_it_faces():
    """A face property for "+x" of a mesh part sets the reflection of the
    facets of that part that face +x, and of no other facet; the scenario
    still validates. A face group a mesh does not have is refused."""
    scenario, base_dir = _template_43()
    sc = scenario.spacecraft[0]
    before = derive(sc.model, base_dir)
    model = copy.deepcopy(sc.model)
    model.face_properties.append(FacePropertyConfig("camera body", "+x", diffuse_coeff=0.6, specular_coeff=0.05))
    after = derive(model, base_dir)
    groups = {f.name: f.group for f in after.faces}
    changed = [name for name, facet in _facets_of(after, "camera body").items() if groups[name] == "+x"]
    assert changed
    for name, facet in {f.name: f for f in after.facets}.items():
        old = next(f for f in before.facets if f.name == name)
        if name in changed:
            assert (facet.diffuse_coeff, facet.specular_coeff) == (0.6, 0.05)
        else:
            assert (facet.diffuse_coeff, facet.specular_coeff) == (old.diffuse_coeff, old.specular_coeff)
    sc.model = model
    scenario.validate()
    model.face_properties.append(FacePropertyConfig("camera hood", "sides", diffuse_coeff=0.5))
    with pytest.raises(ScenarioValidationError, match="not a face of 'camera hood'"):
        scenario.validate()


def test_an_excluded_mesh_direction_drops_its_facets():
    """Unticking "-z" of a mesh part leaves out its facets that face -z,
    and only those."""
    scenario, base_dir = _template_43()
    model = scenario.spacecraft[0].model
    before = derive(model, base_dir)
    part = next(p for p in model.parts if p.name == "camera body")
    part.excluded_faces = ["-z"]
    after = derive(model, base_dir)
    dropped = {f.name for f in before.faces if f.name.startswith("camera body: ") and f.group == "-z"}
    assert dropped
    assert {f.name for f in after.faces} == {f.name for f in before.faces} - dropped
    scenario.validate()


def test_thermal_takes_a_mesh_faces_material():
    """Thermal's facets of a mesh part carry the direction group, so a
    face property's material reaches the facets that face that way."""
    from spacemissionstudio.thermal import geometry, network

    scenario, base_dir = _template_43()
    model = scenario.spacecraft[0].model
    model.materials.append(MaterialConfig("probe white", solar_absorptance=0.2, emissivity=0.9, source="probe"))
    model.face_properties.append(FacePropertyConfig("camera body", "+y", material="probe white"))
    facets = [f for f in geometry.build(model, base_dir).facets if f.part == "camera body"]
    assert {f.group for f in facets} <= {"+x", "-x", "+y", "-y", "+z", "-z"}
    parts = {p.name: p for p in model.parts}
    for facet in facets:
        expected = "probe white" if facet.group == "+y" else parts["camera body"].material
        assert network._model_material(model, parts["camera body"], facet.group) == expected
    assert any(f.group == "+y" for f in facets)


def test_the_mesh_template_keeps_its_facets():
    """Grouping mesh faces by direction changes no facet of the template
    with meshes: names, areas and coefficients are those it stores."""
    scenario, base_dir = _template_43()
    sc = scenario.spacecraft[0]
    derived = derive(sc.model, base_dir)
    stored = {f.name: f for f in sc.facets}
    assert set(stored) == {f.name for f in derived.facets}
    for facet in derived.facets:
        old = stored[facet.name]
        assert facet.area_m2 == pytest.approx(old.area_m2, rel=1e-9)
        assert (facet.diffuse_coeff, facet.specular_coeff) == (old.diffuse_coeff, old.specular_coeff)
        np.testing.assert_allclose(facet.normal_b, old.normal_b, atol=1e-9)
