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
"""The rest of ray-traced radiation (thermal review R8, decisions RT-01
to RT-04): planet shading lowers the albedo and infrared of faces other
parts hide the planet from, the flexible arrays without a drive join the
traced scene, parts inside another exchange heat with its inner wall,
and the three options are thermal section version 11, written only when
on. No Basilisk."""

import math
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.schema.scenario import ModelPartConfig, SolarArrayConfig, SpacecraftModelConfig
from spacemissionstudio.schema.thermal import ThermalRadiationConfig, compact, required_version
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.thermal import geometry, network, radiation


def _plate(name, y) -> ModelPartConfig:
    """A 1 m x 1 m plate, 10 mm thick, its large faces normal to y, at ``y``."""
    return ModelPartConfig(name=name, shape="box", dimensions_m={"x": 1.0, "y": 0.01, "z": 1.0},
                           position_b_m=[0.0, y, 0.0], mass_kg=1.0)


def _facet(geom, key) -> int:
    return next(i for i, f in enumerate(geom.facets) if f.key == key)


def test_a_plate_hides_the_planet_from_the_plate_behind_it():
    """The planet straight along +y: a small disc (0.5 deg) is hidden
    whole from the back plate's +y face; a wide one (66 deg, low orbit)
    only in part, as the plate covers the middle of the cone; the front
    plate sees it all, and with the planet on -y nothing is hidden."""
    model = SpacecraftModelConfig(parts=[_plate("back", 0.0), _plate("front", 1.0)])
    geom = geometry.build(model)
    back, front = _facet(geom, "back:+y"), _facet(geom, "front:+y")
    nadir = np.array([[0.0, 1.0, 0.0], [0.0, 1.0, 0.0], [0.0, -1.0, 0.0]])
    small = radiation.planet_fractions(model, geom, nadir[:1], np.radians([0.5]), samples=256)
    assert small.lit[0, back] == pytest.approx(0.0, abs=0.02) and small.lit[0, front] == 1.0
    wide = radiation.planet_fractions(model, geom, nadir, np.radians([66.0, 66.0, 66.0]), samples=256)
    assert 0.2 < wide.lit[0, back] < 0.9 and wide.lit[0, front] == 1.0
    assert wide.lit[2, back] == 1.0 and wide.worst[back] == pytest.approx(1.0 - wide.lit[0, back])
    assert wide.directions == 2  # one cast per distinct nadir direction


def _wing(**kw) -> SolarArrayConfig:
    """A 2 m x 1 m wing from (0, 0.5, 0) along +y, its cells facing +x."""
    values = dict(name="wing", mass_kg=6.0, span_m=2.0, width_m=1.0, hinge_position_b=[0.0, 0.5, 0.0],
                  deploy_direction_b=[0.0, 1.0, 0.0], normal_b=[1.0, 0.0, 0.0], first_mode_hz=0.3,
                  damping_ratio=0.01)
    values.update(kw)
    return SolarArrayConfig(**values)


def _with_wing(wing):
    """A bus and a 1 m box in front of the wing's cells (x 0.5 to 1.5, y 1 to 2)."""
    model = SpacecraftModelConfig(parts=[
        ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=100.0),
        ModelPartConfig(name="box", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=5.0,
                        position_b_m=[1.0, 1.5, 0.0])])
    return model, geometry.build(model, arrays=[wing])


def test_a_fixed_array_in_the_scene_shades_and_is_shaded():
    """With arrays traced, the wing hides the box's -x face from a Sun on
    -x, and the box hides half of the wing's cells from a Sun on +x;
    without them, as before, nothing is shaded; a driven wing stays out."""
    sun = np.array([[-1.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    model, geom = _with_wing(_wing())
    box, cells = _facet(geom, "box:-x"), _facet(geom, "solar array wing:cells")
    traced = radiation.lit_fractions(model, geom, sun, np.ones(2), samples=400, arrays=True)
    assert traced.lit[0, box] == pytest.approx(0.0, abs=1e-9)
    assert traced.lit[1, cells] == pytest.approx(0.5, abs=0.05)
    plain = radiation.lit_fractions(model, geom, sun, np.ones(2), samples=400)
    assert plain.lit[0, box] == 1.0 and plain.lit[1, cells] == 1.0
    model, geom = _with_wing(_wing(drive="sun_tracking"))
    driven = radiation.lit_fractions(model, geom, sun, np.ones(2), samples=400, arrays=True)
    assert driven.lit[0, _facet(geom, "box:-x")] == 1.0


def test_a_traced_array_exchanges_heat_with_the_part_it_faces():
    """The wing's cells see the box: their view factor to it is the
    catalogue's for a 1 m square half a metre in front of a 1 m x 2 m
    panel's middle (about 0.2); the back sees none of the box, mostly
    space and a little of the bus beside its hinge."""
    model, geom = _with_wing(_wing())
    factors = radiation.view_factors(model, geom, rays=8000, arrays=True)
    cells, back = _facet(geom, "solar array wing:cells"), _facet(geom, "solar array wing:back")
    assert factors.traced[cells] and 0.1 < factors.matrix[cells, _facet(geom, "box:-x")] < 0.35
    assert factors.matrix[back, _facet(geom, "box:-x")] == 0.0 and 0.85 < factors.to_space()[back] < 1.0


def _box(name, size, position, **kw) -> ModelPartConfig:
    return ModelPartConfig(name=name, shape="box", dimensions_m=dict(zip("xyz", size, strict=True)),
                           position_b_m=list(position), mass_kg=1.0, **kw)


def _enclosed(battery_material=""):
    """A 1 m bus (6 m^2 of wall) holding a battery (0.38 m^2) and a 0.2 m
    unit (0.24 m^2), each its own node; the bus's six faces in node bus."""
    model = SpacecraftModelConfig(parts=[
        _box("bus", (1, 1, 1), (0, 0, 0)),
        _box("battery", (0.4, 0.3, 0.1), (0, 0, -0.3), in_surface_model=False, material=battery_material),
        _box("unit", (0.2, 0.2, 0.2), (0, 0, 0.2), in_surface_model=False)])
    geom = geometry.build(model)
    facets = [network.FacetOptics(k, 0, f.area_m2, 0.5, 0.8, False, "test") for k, f in enumerate(geom.facets)]
    net = network.Network(["bus", "battery", "unit"], np.ones(3), ["", "", ""], facets, [], [], [], np.zeros(3), [],
                          [], [None] * 3, [None] * 3, np.full(3, np.nan))
    thermal = SimpleNamespace(nodes=[SimpleNamespace(name=n, parts=[n]) for n in ("bus", "battery", "unit")])
    return SimpleNamespace(model=model), thermal, geom, net


def test_parts_inside_a_bus_exchange_heat_with_its_wall_and_through_it():
    """One star network: g = eps A for each part, eps_w A_w / (1 - eps_w)
    for the wall (24 m^2 at 0.8); a part's link to the bus is the small
    body in an enclosure, made a little weaker by its neighbour, and the
    two parts exchange a little through the wall. A black wall absorbs
    all: no link between the parts."""
    spacecraft, thermal, geom, net = _enclosed()
    out, inner = radiation.inner_exchange(net, spacecraft, thermal, geom, 0.8)
    g_b, g_u, g_w = 0.8 * 0.38, 0.8 * 0.24, 0.8 * 6.0 / 0.2
    total = g_b + g_u + g_w
    links = {(a, b): v for a, b, v in inner.links}
    assert links == pytest.approx({("bus", "battery"): g_b * g_w / total, ("bus", "unit"): g_u * g_w / total,
                                   ("battery", "unit"): g_b * g_u / total})
    alone = 0.38 / (1.0 / 0.8 + 0.38 / 6.0 * (1.0 / 0.8 - 1.0))  # Incropera's small body in an enclosure
    assert g_b * g_w / (g_b + g_w) == pytest.approx(alone)
    assert inner.holders == {"bus": ["battery", "unit"]} and inner.assumed == ["battery", "unit"]
    assert [link.how for link in out.links] == ["inner exchange"] * 3
    _sc, _th, _g, black = _enclosed()
    _out, inner = radiation.inner_exchange(black, spacecraft, thermal, geom, 1.0)
    assert {(a, b) for a, b, _v in inner.links} == {("bus", "battery"), ("bus", "unit")}


def test_a_part_inside_takes_its_material_emissivity():
    """A battery of a library coating (buffed aluminium) uses its emissivity, not the
    wall's; a part in no node is left out and named."""
    spacecraft, thermal, geom, net = _enclosed("buffed_aluminium")
    from spacemissionstudio.thermal import library

    eps = library.emissivity("buffed_aluminium").value
    _out, inner = radiation.inner_exchange(net, spacecraft, thermal, geom, 0.8)
    g_b, g_u, g_w = eps * 0.38, 0.8 * 0.24, 24.0
    assert dict(((a, b), v) for a, b, v in inner.links)[("bus", "battery")] == pytest.approx(
        g_b * g_w / (g_b + g_u + g_w))
    assert inner.assumed == ["unit"]
    thermal.nodes = thermal.nodes[:2]
    _out, inner = radiation.inner_exchange(net, spacecraft, thermal, geom, 0.8)
    assert inner.left_out == [("unit", "it is in no node")]


def test_planet_shading_and_arrays_are_version_11_and_off_by_default():
    """Each option alone saves version 11 when on; off they are not
    written and the section keeps its version. An inner emissivity must
    be above 0 and at most 1."""
    assert required_version({"radiation": {"shading": True, "planet_shading": True}}) == 11
    assert required_version({"radiation": {"shading": True, "arrays": True}}) == 11
    assert required_version({"radiation": {"inner_emissivity": 0.85}}) == 11
    assert required_version({"radiation": {"shading": True, "inner_emissivity": None}}) == 4
    assert not ThermalRadiationConfig(inner_emissivity=0.85).is_default()
    with pytest.raises(ScenarioValidationError, match=r"inner_emissivity must be in \(0, 1\]"):
        ThermalRadiationConfig(inner_emissivity=0.0).validate("radiation")
    off = {"version": 4, "environment": {}, "solver": {},
           "radiation": {"shading": True, "exchange": False, "shading_samples": 64, "view_factor_rays": 4000,
                         "planet_shading": False, "arrays": False}}
    assert compact(off) == {"version": 4, "radiation": {"shading": True, "exchange": False}}
    assert not ThermalRadiationConfig(planet_shading=True).is_default()
    assert ThermalRadiationConfig(arrays=True).is_default()  # traces nothing on its own
    assert math.isclose(radiation.PLANET_STEP_DEG, 2.0)
