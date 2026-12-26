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
"""Thermal review R10 (decisions ML-01 to ML-07): the project material
library file, its link from a model with the copies the model keeps, the
end-of-life optics and the mission age that moves the optics toward
them. No Basilisk."""

from __future__ import annotations

import dataclasses
import json
from types import SimpleNamespace as NS

import pytest

from spacemissionstudio.config import material_library as ml
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import (MaterialConfig, MaterialLibraryConfig, ModelPartConfig,
                                                SpacecraftModelConfig)
from spacemissionstudio.schema.thermal import (ThermalCaseConfig, ThermalConfig, ThermalEnvironmentConfig,
                                               ThermalFaceConfig, ThermalNodeConfig, compact)
from spacemissionstudio.thermal import cases, geometry, library, network

_PAINT = MaterialConfig("project white paint", solar_absorptance=0.2, emissivity=0.88, solar_absorptance_eol=0.5,
                        emissivity_eol=0.86, eol_years=10.0, source="supplier datasheet WP-1, rev B")
_STRAP = MaterialConfig("project copper strap", density_kg_m3=8900.0, specific_heat_j_kg_k=385.0,
                        conductivity_w_m_k=390.0, source="handbook table 3")


def _write(path, materials):
    ml.write(path, materials)
    return path


def test_a_library_file_saves_its_set_fields_by_name_and_reads_back(tmp_path):
    """A file holds the format, the version and the materials sorted by
    name with only their set fields; reading it gives the same materials."""
    path = _write(tmp_path / "project.materials.json", [_STRAP, _PAINT])
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["format"] == ml.FORMAT and data["version"] == ml.VERSION
    assert [m["name"] for m in data["materials"]] == ["project copper strap", "project white paint"]
    assert "emissivity" not in data["materials"][0] and "library" not in data["materials"][1]
    assert ml.read(path) == [_STRAP, _PAINT]


@pytest.mark.parametrize(("data", "message"), [
    ({"format": "other", "version": 1, "materials": []}, "not a material library"),
    ({"format": ml.FORMAT, "version": 99, "materials": []}, "newer than this SpaceMissionStudio"),
    ({"format": ml.FORMAT, "version": 1, "materials": [{"name": "a"}, {"name": "a"}]}, "unique"),
    ({"format": ml.FORMAT, "version": 1, "materials": [{"name": "aluminium_6061_t6"}]}, "built-in"),
    ({"format": ml.FORMAT, "version": 1, "materials": [{"name": "a", "colour": "red"}]}, "unexpected field"),
    ({"format": ml.FORMAT, "version": 1, "materials": [{"name": "a", "solar_absorptance": 0.2,
                                                        "solar_absorptance_eol": 0.4}]}, "eol_years"),
    ({"format": ml.FORMAT, "version": 1, "materials": [{"name": "a", "solar_absorptance_eol": 0.4,
                                                        "eol_years": 5.0}]}, "beginning of life"),
    ({"format": ml.FORMAT, "version": 1, "materials": [{"name": "a", "emissivity": 1.2}]}, r"\[0, 1\]"),
])
def test_a_wrong_library_file_is_refused_saying_why(data, message):
    """Another format, a newer version, a name twice, a built-in's name,
    an unknown field, end-of-life optics without their age or without the
    beginning-of-life value, or optics outside [0, 1] are refused."""
    with pytest.raises(ml.LibraryError, match=message):
        ml.from_dict(data)


def _model() -> SpacecraftModelConfig:
    plate = ModelPartConfig(name="plate", shape="panel", dimensions_m={"width": 1.0, "length": 2.0,
                                                                       "thickness": 0.01}, mass_kg=2.0)
    return SpacecraftModelConfig(parts=[plate], materials=[MaterialConfig("own foam", density_kg_m3=30.0)])


def test_linking_copies_the_file_s_materials_and_the_status_follows_the_file(tmp_path):
    """Linking keeps the model's own materials, copies the file's marked
    library, stores the path relative to the scenario's folder with the
    file's SHA-256. The status is "same", then "changed" naming what the
    file changed, then "missing" when the file is gone; linking again
    brings the copies up to date."""
    path = _write(tmp_path / "project.materials.json", [_PAINT, _STRAP])
    model = _model()
    assert ml.status(model, tmp_path).state == "none"
    assert ml.link(model, path, tmp_path) == ["project copper strap", "project white paint"]
    assert [m.name for m in model.materials] == ["own foam", "project copper strap", "project white paint"]
    assert [m.library for m in model.materials] == [None, True, True]
    assert model.material_library.path == "project.materials.json" and len(model.material_library.sha256) == 64
    model.validate("sat")
    assert ml.status(model, tmp_path).state == "same"

    brighter = dataclasses.replace(_PAINT, solar_absorptance=0.25)
    _write(path, [brighter, MaterialConfig("project kapton", emissivity=0.7)])
    status = ml.status(model, tmp_path)
    assert status.state == "changed"
    assert (status.added, status.removed, status.differ) == (("project kapton",), ("project copper strap",),
                                                             ("project white paint",))
    ml.link(model, path, tmp_path)
    assert ml.status(model, tmp_path).state == "same"
    assert next(m for m in model.materials if m.name == "project white paint").solar_absorptance == 0.25

    path.unlink()
    status = ml.status(model, tmp_path)
    assert status.state == "missing" and "keeps its copies" in status.text


def test_a_link_that_would_clash_or_drop_a_used_material_changes_nothing(tmp_path):
    """An own material with a library material's name, or a file that no
    longer has a material a part uses, is refused and the model stays as
    it was."""
    path = _write(tmp_path / "lib.materials.json", [_PAINT])
    model = _model()
    model.materials.append(MaterialConfig("project white paint", emissivity=0.9))
    with pytest.raises(ml.LibraryError, match="own materials named"):
        ml.link(model, path, tmp_path)
    assert model.material_library is None

    model = _model()
    ml.link(model, path, tmp_path)
    model.parts[0].material = "project white paint"
    _write(path, [_STRAP])
    before = list(model.materials)
    with pytest.raises(ml.LibraryError, match="no longer has"):
        ml.link(model, path, tmp_path)
    assert model.materials == before


def test_unlinking_keeps_the_copies_as_the_model_s_own(tmp_path):
    """Ending the link keeps every material, no longer marked library."""
    model = _model()
    ml.link(model, _write(tmp_path / "lib.materials.json", [_PAINT]), tmp_path)
    ml.unlink(model)
    assert model.material_library is None and [m.library for m in model.materials] == [None, None]
    model.validate("sat")


def test_a_material_marked_library_needs_the_link():
    """A material marked library in a model without a library file is
    refused."""
    model = _model()
    model.materials.append(dataclasses.replace(_PAINT, library=True))
    with pytest.raises(ScenarioValidationError, match="needs material_library"):
        model.validate("sat")


def test_a_model_with_a_library_saves_and_reads_back_and_one_without_saves_as_before():
    """The link and the new material fields are written only when set:
    the scenario's dict of a model without them has no new key."""
    from spacemissionstudio import api
    from spacemissionstudio.schema.scenario import Scenario

    scenario = api.load(api.template("48_eo_detailed_thermal"))
    sc = scenario.spacecraft[0]
    before = scenario.to_dict()
    assert "material_library" not in before["spacecraft"][0]["model"]
    sc.model.materials.append(dataclasses.replace(_PAINT, library=True))
    sc.model.material_library = MaterialLibraryConfig("lib.materials.json", "0" * 64)
    data = scenario.to_dict()
    saved = data["spacecraft"][0]["model"]
    assert saved["material_library"] == {"path": "lib.materials.json", "sha256": "0" * 64}
    assert saved["materials"][-1]["library"] is True and saved["materials"][-1]["eol_years"] == 10.0
    again = Scenario.from_dict(data)
    assert again.spacecraft[0].model.material_library == sc.model.material_library
    assert again.spacecraft[0].model.materials[-1] == sc.model.materials[-1]


def test_the_optics_move_linearly_from_beginning_to_end_of_life():
    """At age 0 or without an age the optics are the beginning-of-life
    ones; half the way at half the end-of-life age; the end-of-life ones
    at it and after. A material without end-of-life optics never moves,
    and the source says how far a material has gone."""
    assert library.aged([_PAINT], None) == [_PAINT] and library.aged([_PAINT], 0.0) == [_PAINT]
    half = library.aged([_PAINT, _STRAP], 5.0)
    assert half[0].solar_absorptance == pytest.approx(0.35) and half[0].emissivity == pytest.approx(0.87)
    assert "50% of the way" in half[0].source and half[0].source.startswith("supplier datasheet WP-1")
    assert half[1] is _STRAP
    for age in (10.0, 25.0):
        end = library.aged([_PAINT], age)[0]
        assert (end.solar_absorptance, end.emissivity) == pytest.approx((0.5, 0.86))
    assert library.degrading([_PAINT, _STRAP]) == ["project white paint"]


def test_the_network_takes_a_coating_s_optics_at_the_mission_age():
    """A face coated with a degrading material absorbs more at an older
    mission age; a case can set the age as an override."""
    model = _model()
    model.materials.append(_PAINT)
    geom = geometry.build(model)
    sc = NS(name="sat", model=model)

    def optics(thermal):
        facets = network.build(sc, thermal, geom).facets
        return facets[0].absorptance, facets[0].emissivity, facets[0].source

    def section(age):
        return ThermalConfig(nodes=[ThermalNodeConfig("plate", ["plate"], specific_heat_j_kg_k=900.0)],
                             faces=[ThermalFaceConfig("plate", coating="project white paint")],
                             environment=ThermalEnvironmentConfig(age_years=age))

    assert optics(section(None))[:2] == pytest.approx((0.2, 0.88))
    assert optics(section(10.0))[:2] == pytest.approx((0.5, 0.86))
    case = ThermalCaseConfig("hot EOL", "hot", overrides={"environment.age_years": 5.0})
    resolved = cases.resolve(section(None), case, "earth", "low", 0.0).thermal
    assert resolved.environment.age_years == 5.0
    assert optics(resolved)[0] == pytest.approx(0.35)


def test_the_mission_age_saves_as_version_10_also_when_a_case_sets_it():
    """The environment's age, or a case override, dispersion or parameter
    target naming it, make the section version 10; without it the section
    keeps its version."""
    base = ThermalConfig(nodes=[ThermalNodeConfig("bus", capacitance_j_k=1.0)])
    assert compact(dataclasses.asdict(base))["version"] == 1
    aged = dataclasses.replace(base, environment=ThermalEnvironmentConfig(age_years=7.0))
    saved = compact(dataclasses.asdict(aged))
    assert saved["version"] == 10 and saved["environment"] == {"age_years": 7.0}
    by_case = dataclasses.replace(base, cases=[ThermalCaseConfig("eol", "hot",
                                                                 overrides={"environment.age_years": 7.0})])
    assert compact(dataclasses.asdict(by_case))["version"] == 10


def test_a_mission_age_out_of_range_is_refused():
    """A negative mission age, or one over 100 years, is refused."""
    for age in (-1.0, 150.0):
        with pytest.raises(ScenarioValidationError, match="age_years"):
            ThermalEnvironmentConfig(age_years=age).validate("sat: thermal")
