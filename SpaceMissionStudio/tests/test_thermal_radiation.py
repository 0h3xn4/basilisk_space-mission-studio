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
"""Ray-traced radiation (thermal review R8, decisions TW-10 to TW-13):
the ``radiation`` options of thermal section version 4, the lit
fractions of shaded faces, the Monte Carlo view factors against the
catalogue value for two parallel squares, the Gebhart exchange and its
energy balance, and a template solved with and without it (off by
default: the results of version 3)."""

import copy
import json
import math

import numpy as np
import pytest

from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.scenario import ModelPartConfig, Scenario, SpacecraftModelConfig, scenario_text
from spacemissionstudio.schema.thermal import ThermalRadiationConfig, compact, required_version
from spacemissionstudio.thermal import geometry, network, radiation

from test_scenario_hashes import _TEMPLATES

_TEMPLATE_33 = _TEMPLATES / "33_microsat_thermal.json"


def _raw() -> dict:
    """Template 33 as it was before its bus, arrays and radiator were
    meshed (TM-07): a version 1, lumped section."""
    raw = json.loads(_TEMPLATE_33.read_text(encoding="utf-8"))
    section = next(sc for sc in raw["spacecraft"] if sc.get("thermal"))["thermal"]
    section["version"] = 1
    for node in section["nodes"]:
        node.pop("mesh", None)
    return raw


def _thermal_of(raw: dict) -> dict:
    return next(sc for sc in raw["spacecraft"] if sc.get("thermal"))["thermal"]


def _plate(name, y) -> ModelPartConfig:
    """A 1 m x 1 m plate, 10 mm thick, its large faces normal to y, at ``y``."""
    return ModelPartConfig(name=name, shape="box", dimensions_m={"x": 1.0, "y": 0.01, "z": 1.0},
                           position_b_m=[0.0, y, 0.0], mass_kg=1.0)


def _facet(geom, key) -> int:
    return next(i for i, f in enumerate(geom.facets) if f.key == key)


# -- the format ---------------------------------------------------------------------------------------------

def test_radiation_saves_as_version_4_and_only_when_it_does_something():
    """Radiation saves as version 4 and only when it does something."""
    raw = _raw()
    _thermal_of(raw)["radiation"] = {"shading": True}
    scenario = Scenario.from_dict(copy.deepcopy(raw))
    scenario.validate()
    section = _thermal_of(json.loads(scenario_text(scenario)))
    assert section["version"] == 4
    assert section["radiation"] == {"shading": True, "exchange": False}  # the default ray counts are not written
    assert required_version({"radiation": {"shading": False, "exchange": True}}) == 4
    off = {"version": 4, "environment": {}, "solver": {},
           "radiation": {"shading": False, "exchange": False, "shading_samples": 64, "view_factor_rays": 4000}}
    assert compact(off) == {"version": 1}  # options that change nothing keep version 1 (template hashes stay)
    assert ThermalRadiationConfig().is_default() and not ThermalRadiationConfig(exchange=True).is_default()


@pytest.mark.parametrize("fields, message", [
    ({"shading": "yes"}, "radiation: shading must be true or false"),
    ({"exchange": True, "view_factor_rays": 10}, "view_factor_rays must be a whole number from 100 to 200000"),
    ({"shading": True, "shading_samples": 1.5}, "shading_samples must be a whole number from 16 to 4096"),
])
def test_wrong_radiation_options_are_refused_with_the_spacecraft(fields, message):
    """Wrong radiation options are refused with the spacecraft."""
    raw = _raw()
    _thermal_of(raw)["radiation"] = fields
    with pytest.raises(ScenarioValidationError, match=message):
        Scenario.from_dict(raw).validate()


# -- shading ------------------------------------------------------------------------------------------------

def test_a_plate_in_front_of_another_shades_it_from_the_sun_behind_it():
    """Two plates 1 m apart along y: with the Sun on +y the front plate
    hides the back plate's +y face; with the Sun tilted toward +x so the
    shadow moves half a plate (tan = 0.5 over the 0.99 m gap) half of it is
    lit; with the Sun on -y the back plate's +y face is unlit and
    nothing is shaded."""
    model = SpacecraftModelConfig(parts=[_plate("back", 0.0), _plate("front", 1.0)])
    geom = geometry.build(model)
    back = _facet(geom, "back:+y")
    tilt = np.array([0.5, 1.0, 0.0]) / math.sqrt(1.25)
    sun = np.array([[0.0, 1.0, 0.0], tilt, [0.0, -1.0, 0.0], [0.0, 1.0, 0.0]])
    shading = radiation.lit_fractions(model, geom, sun, np.array([1.0, 1.0, 1.0, 0.0]), samples=400)
    assert shading.lit[0, back] == pytest.approx(0.0, abs=1.0e-9)
    assert shading.lit[1, back] == pytest.approx(0.5, abs=0.06)
    assert shading.lit[2, back] == 1.0  # facing away: no sunlight to shade
    assert shading.lit[3, back] == 1.0  # in eclipse: nothing cast
    assert shading.lit[0, _facet(geom, "front:+y")] == 1.0
    assert shading.worst[back] == pytest.approx(1.0)
    assert shading.directions == 3  # one cast per distinct direction, none for the eclipse


# -- view factors and exchange ------------------------------------------------------------------------------

def test_view_factor_between_parallel_squares_matches_the_catalogue():
    """Two directly opposed 1 m squares 1 m apart: F = 0.19982 (Howell's
    catalogue, case C-11), within four standard errors of the Monte Carlo
    estimate; reciprocity holds and the rest goes to space."""
    model = SpacecraftModelConfig(parts=[_plate("a", 0.0), _plate("b", 1.01)])
    geom = geometry.build(model)
    factors = radiation.view_factors(model, geom, rays=40000)
    a_up, b_down = _facet(geom, "a:+y"), _facet(geom, "b:-y")
    sigma = math.sqrt(0.2 * 0.8 / 40000)
    assert factors.matrix[a_up, b_down] == pytest.approx(0.19982, abs=4.0 * sigma)
    assert factors.matrix[b_down, a_up] == pytest.approx(factors.matrix[a_up, b_down], abs=6.0 * sigma)
    assert factors.matrix[a_up].sum() == pytest.approx(factors.matrix[a_up, b_down], abs=0.01)  # the edges: ~0
    assert factors.to_space()[_facet(geom, "a:-y")] == pytest.approx(1.0)  # facing away from b
    assert factors.traced.all()
    again = radiation.view_factors(model, geom, rays=40000)
    assert np.array_equal(again.matrix, factors.matrix)  # a fixed seed: the same model solves the same


def _optics(facet, node, area, eps) -> network.FacetOptics:
    return network.FacetOptics(facet, node, area, 0.5, eps, False, "test")


def _two_plate_network(eps_a, eps_b) -> network.Network:
    return network.Network(["a", "b"], np.array([1.0, 1.0]), ["", ""],
                           [_optics(0, 0, 1.0, eps_a), _optics(1, 1, 1.0, eps_b)], [], [], [],
                           np.zeros(2), [], [], [None, None], [None, None], np.full(2, np.nan))


def test_gebhart_exchange_between_two_black_and_two_grey_faces():
    """Two faces that see one another with F = 0.2: black, each sends 0.8
    of its emission to space and the link is A F; grey (eps 0.5), the
    reflections add to both and every face's shares still sum to 1."""
    factors = radiation.ViewFactors(np.array([[0.0, 0.2], [0.2, 0.0]]), np.array([True, True]), 1000, 0.0)
    net, exchange = radiation.apply_exchange(_two_plate_network(1.0, 1.0), factors)
    assert [f.space_view for f in net.facets] == pytest.approx([0.8, 0.8])
    assert exchange.links == [("a", "b", pytest.approx(0.2))]
    assert net.links[-1].how == "ray-traced view factors"
    grey, exchange = radiation.apply_exchange(_two_plate_network(0.5, 0.5), factors)
    # B_ab = F eps / (1 - F^2 rho^2) and B_space = (1 - F)(1 + F rho) / (1 - F^2 rho^2), rho = 0.5.
    b_ab = 0.2 * 0.5 / (1.0 - 0.04 * 0.25)
    b_space = 0.8 * (1.0 + 0.1) / (1.0 - 0.04 * 0.25)
    assert grey.facets[0].space_view == pytest.approx(b_space)
    assert exchange.links[0][2] == pytest.approx(0.5 * 1.0 * b_ab)
    b_aa = 0.2 * 0.5 * b_ab  # a's emission back on a after a reflection off b
    assert b_space + b_ab + b_aa == pytest.approx(1.0)
    assert exchange.space_share == {"a": pytest.approx(b_space), "b": pytest.approx(b_space)}


def test_untraced_faces_keep_radiating_to_space():
    """Untraced faces keep radiating to space."""
    factors = radiation.ViewFactors(np.array([[0.0, 0.3], [0.3, 0.0]]), np.array([False, True]), 1000, 0.0)
    net, _ = radiation.apply_exchange(_two_plate_network(1.0, 1.0), factors)
    assert net.facets[0].space_view == 1.0
    assert net.facets[1].space_view == pytest.approx(0.7)


# -- on a real run ------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def run_33():
    pytest.importorskip("Basilisk")
    from spacemissionstudio import api

    scenario = api.load(_TEMPLATE_33)
    scenario.sim_settings.duration_days = 0.07
    for node in scenario.spacecraft[0].thermal.nodes:
        node.mesh = None  # the lumped model these tests were written on (TM-07 meshes the template)
    return scenario, api.run(scenario)


@pytest.mark.requires_basilisk
def test_template_33_with_ray_traced_radiation(run_33):
    """Off (no ``radiation``, or every option off) the results are those
    of version 3; on, the shading warning gives way to the traced shadows,
    the faces that see one another exchange heat and the record says so."""
    from spacemissionstudio import api
    from spacemissionstudio.thermal import records

    scenario, result = run_33
    plain = api.thermal(scenario, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    assert plain.prepared.shading is not None and plain.prepared.shading.rule.rule_id == "thermal.shading"
    off = copy.deepcopy(scenario)
    off.spacecraft[0].thermal.radiation = ThermalRadiationConfig()
    same = api.thermal(off, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    for before, after in zip(plain.cases, same.cases, strict=True):
        assert [n.max_c for n in after.summary] == [n.max_c for n in before.summary]
        assert after.radiation == {}
    traced = copy.deepcopy(scenario)
    traced.spacecraft[0].thermal.radiation = ThermalRadiationConfig(shading=True, exchange=True,
                                                                    view_factor_rays=2000)
    traced.validate()
    done = api.thermal(traced, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    assert done.prepared.shading is None
    assert "thermal.shading" not in {getattr(f.rule, "rule_id", None) for f in done.findings()}
    hot = done.case("hot")
    assert hot.radiation["shading"]["faces"]["radiator:+z"] > 0.5
    share = hot.radiation["exchange"]["space_share"]
    assert 0.8 < share["bus"] < 1.0 and share["radiator"] == pytest.approx(1.0)
    assert any(link.how == "ray-traced view factors" for link in hot.network.links)
    assert any(note.startswith("ray-traced shading: ") for note in hot.notes)
    assert any(note.startswith("ray-traced exchange: ") for note in hot.notes)
    before = {n.name: n.max_c for n in plain.case("hot").summary}
    assert any(abs(n.max_c - before[n.name]) > 0.5 for n in hot.summary)  # the results change when it is on
    record = records.record(traced, done, result)
    case = next(c for c in record["results"]["cases"] if c["name"] == "hot")
    assert set(case["radiation"]) == {"shading", "exchange"}
    assert "radiation" not in records.record(scenario, plain, result)["results"]["cases"][0]


@pytest.mark.requires_basilisk
def test_template_33_with_planet_shading_and_inner_exchange(run_33):
    """Version 11 on template 33: planet shading lowers some faces'
    albedo and infrared, inner exchange links the parts inside the bus to
    it, and the record and notes say both; the results change."""
    from spacemissionstudio import api
    from spacemissionstudio.thermal import records

    scenario, result = run_33
    plain = api.thermal(scenario, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    traced = copy.deepcopy(scenario)
    traced.spacecraft[0].thermal.radiation = ThermalRadiationConfig(planet_shading=True, inner_emissivity=0.85,
                                                                    shading_samples=32)
    traced.validate()
    done = api.thermal(traced, result, base_dir=_TEMPLATE_33.parent, size_heaters=False)
    hot = done.case("hot")
    assert "planet_shading" in hot.radiation and hot.radiation["inner"]["holders"]
    assert any(link.how == "inner exchange" for link in hot.network.links)
    assert any(note.startswith("inner exchange: ") for note in hot.notes)
    assert any(note.startswith("ray-traced planet shading: ") for note in hot.notes)
    before = {n.name: n.max_c for n in plain.case("hot").summary}
    assert any(abs(n.max_c - before[n.name]) > 0.05 for n in hot.summary)
    case = next(c for c in records.record(traced, done, result)["results"]["cases"] if c["name"] == "hot")
    assert set(case["radiation"]) == {"planet_shading", "inner"}
