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
"""Meshed thermal models (decisions TM-01 to TM-07), without a run: the
elements of each shape cover its faces exactly; neighbours share edges,
also across a face's edge; parts touch element by element; the sparse
solver agrees with the dense one; a meshed bar conducts as k t W / dx
says; a meshed model with very conductive shells behaves as the lumped
one; the section's version 5 holds the mesh; the generator meshes."""

import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import thermal as thermal_schema
from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig
from spacemissionstudio.schema.thermal import (ThermalConductorConfig, ThermalConfig, ThermalFaceConfig,
                                               ThermalHeaterConfig, ThermalMeshConfig, ThermalNodeConfig,
                                               ThermalRadiativeLinkConfig, compact, required_version)
from spacemissionstudio.thermal import generate, mesh, meshed, network, solver

ALUMINIUM_K = 167.0  # [W/(m*K)] the default shell conductivity (TM-02)


def _model(*parts):
    return SpacecraftModelConfig(parts=list(parts))


def _box(name="bus", x=1.0, y=0.8, z=0.6, mass=50.0, **kw):  # [m], [kg]
    return ModelPartConfig(name=name, shape="box", mass_kg=mass, dimensions_m={"x": x, "y": y, "z": z}, **kw)


def test_the_elements_of_each_shape_cover_its_faces():
    """The elements of a box, cylinder, prism, cone and panel add up to
    the area of their faces."""
    parts = [_box(),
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
    model = _model(*parts)
    cut = mesh.build(model, {p.name: 0.1 for p in parts})
    from spacemissionstudio.model3d import shapes

    for part in parts:
        dims = {k: float(v) for k, v in part.dimensions_m.items()}
        true = {f.name: f.area_m2 for f in shapes.faces(part.shape, dims, sides=part.sides, segments=part.segments)}
        got: dict = {}
        for element in cut.of_part(part.name):
            for skin in element.skins:
                got[skin.face] = got.get(skin.face, 0.0) + skin.area_m2
        assert set(got) == set(true), part.name
        for face, area in true.items():
            assert got[face] == pytest.approx(area, rel=1e-9), (part.name, face)
    assert len(cut.of_part("bus")) == 2 * (10 * 8 + 10 * 6 + 8 * 6)  # ceil(edge / 0.1) per edge
    assert len(cut.of_part("plate")) == 6 * 5 and all(len(e.skins) == 2 for e in cut.of_part("plate"))


def test_a_part_in_a_moved_group_is_meshed_where_it_sits():
    """A plate in a group that sits 2 m out along +y, turned 30 deg about z:
    its elements lie on the part as the 3D model draws it, and look the
    same way. The mesh used to leave the group's place out."""
    from spacemissionstudio.model3d import model as model3d
    from spacemissionstudio.schema.model import ModelGroupConfig

    model = SpacecraftModelConfig(
        parts=[ModelPartConfig(name="bus", shape="box", dimensions_m={"x": 1.0, "y": 1.0, "z": 1.0}, mass_kg=10.0),
               ModelPartConfig(name="plate", shape="box", dimensions_m={"x": 0.5, "y": 0.1, "z": 0.5}, mass_kg=1.0,
                               group="wing")],
        groups=[ModelGroupConfig("wing", [0.0, 2.0, 0.0], [0.0, 0.0, 30.0])])  # [m], [deg]
    corners = np.vstack([np.asarray(skin.corners_b) for element in mesh.build(model, {"plate": 0.1}).of_part("plate")
                         for skin in element.skins])
    drawn = next(part.mesh.vertices for part in model3d.derive(model).parts if part.name == "plate")
    np.testing.assert_allclose(corners.min(axis=0), drawn.min(axis=0), atol=1e-12)
    np.testing.assert_allclose(corners.max(axis=0), drawn.max(axis=0), atol=1e-12)
    out = next(e.skins[0].normal_b for e in mesh.build(model, {"plate": 0.1}).of_part("plate") if e.face == "+y")
    np.testing.assert_allclose(out, [-0.5, math.sqrt(0.75), 0.0], atol=1e-12)


def test_neighbours_share_edges_also_across_a_faces_edge():
    """Every element of a box has four neighbours; a cylinder's side
    elements meet its caps; the path across a right-angled edge is the
    two legs, not the straight line."""
    parts = [_box(x=0.4, y=0.4, z=0.4),
             ModelPartConfig(name="tube", shape="cylinder", mass_kg=5.0, dimensions_m={"diameter": 0.3, "height": 0.5},
                             position_b_m=[2.0, 0.0, 0.0])]
    cut = mesh.build(_model(*parts), {"bus": 0.1, "tube": 0.1})
    degree: dict = {}
    for edge in mesh.edges(cut):
        degree[edge.a] = degree.get(edge.a, 0) + 1
        degree[edge.b] = degree.get(edge.b, 0) + 1
    assert {degree[e.index] for e in cut.of_part("bus")} == {4}
    assert min(degree[e.index] for e in cut.of_part("tube")) == 3  # the triangles at a cap's centre
    corner = [e for e in mesh.edges(cut) if cut.elements[e.a].part == "bus"
              and abs(float(cut.elements[e.a].skins[0].normal_b @ cut.elements[e.b].skins[0].normal_b)) < 1e-9]
    assert corner and all(e.distance_m == pytest.approx(0.1) for e in corner)  # 0.05 m to the edge, twice


def test_parts_touch_element_by_element():
    """A 0.6 x 0.5 m plate flat on the bus's -z face touches it over its
    whole area, shared out over the element pairs."""
    plate = ModelPartConfig(name="plate", shape="panel", mass_kg=2.0,
                            dimensions_m={"width": 0.6, "length": 0.5, "thickness": 0.01},
                            position_b_m=[0.0, 0.0, -0.305])
    cut = mesh.build(_model(_box(), plate), {"bus": 0.1, "plate": 0.1})
    touches = mesh.contacts(cut)
    assert sum(t.area_m2 for t in touches) == pytest.approx(0.3, rel=1e-9)
    assert {cut.elements[t.a].part for t in touches} | {cut.elements[t.b].part for t in touches} == {"bus", "plate"}


def _spacecraft(thermal, *parts):
    from types import SimpleNamespace

    return SimpleNamespace(name="sat", model=_model(*parts), thermal=thermal, solar_arrays=[])


def _bar(count=20, length=1.0, thickness=0.002):  # [-], [m], [m]
    """A thin bar along x, meshed into ``count`` square elements along its
    length (one across)."""
    width = length / count  # [m]
    bar = ModelPartConfig(name="bar", shape="panel", mass_kg=0.5, material="white_paint_z93",
                          dimensions_m={"width": length, "length": width, "thickness": thickness})
    size = length / count
    thermal = ThermalConfig(nodes=[ThermalNodeConfig("bar", ["bar"], mesh=ThermalMeshConfig(
        element_size_m=size, thickness_m=thickness))])
    sc = _spacecraft(thermal, bar)
    geom = meshed.build_geometry(sc, thermal)
    return sc, thermal, geom


def test_a_meshed_bar_conducts_as_k_t_w_over_dx():
    """Heat Q into the first element of a bar whose last element alone
    radiates: in the steady state each element is Q dx / (k t W) warmer
    than the next."""
    sc, thermal, geom = _bar()
    net, groups = meshed.build_network(sc, thermal, geom)
    assert len(net.names) == 20 and net.sparse
    order = np.argsort([geom.mesh.elements[groups.element_of[k]].centroid_b[0] for k in range(20)])
    net.dissipation_w[:] = 0.0
    net.dissipation_w[order[0]] = 5.0  # [W]
    emission = np.zeros(20)
    emission[order[-1]] = 1.0e-6  # [W/K^4] a strong radiator at the far end
    t = solver.steady_state(net, np.zeros(20), emission)
    steps = -np.diff(t[order])
    expected = 5.0 * 0.05 / (ALUMINIUM_K * 0.002 * 0.05)  # [K] Q dx / (k t W)
    assert steps == pytest.approx(np.full(19, expected), rel=1e-6)


def test_the_sparse_solver_agrees_with_the_dense_one():
    """The same meshed network, transient and with radiative links, solved
    densely and sparsely."""
    sc, thermal, geom = _bar(count=12)
    net, _groups = meshed.build_network(sc, thermal, geom)
    net.links = [network.Link("r", 0, 7, 0.01), network.Link("r", 3, 11, 0.02)]  # [m^2]
    net.dissipation_w[:] = 0.0
    net.dissipation_w[2] = 3.0  # [W]
    times = np.linspace(0.0, 3000.0, 3)  # [s]
    loads = solver.Loads(times, np.zeros((3, 12)), np.zeros((3, 12)), np.zeros((3, 12)),
                         np.full(12, 1.0e-9))  # [W/K^4]
    start = np.full(12, 280.0)  # [K]
    sparse_run = solver.integrate(net, loads, np.linspace(0.0, 3000.0, 31), start)
    import dataclasses

    dense = dataclasses.replace(net, sparse=False, _arrays={})
    dense_run = solver.integrate(dense, loads, np.linspace(0.0, 3000.0, 31), start)
    assert np.max(np.abs(sparse_run.temperature_k - dense_run.temperature_k)) < 1e-6


def test_very_conductive_shells_behave_as_the_lumped_node():
    """A bus heated on one side: with shells a million times more
    conductive than aluminium, the meshed bus is isothermal at the lumped
    bus's temperature."""
    bus = _box(material="white_paint_z93")
    lumped = ThermalConfig(nodes=[ThermalNodeConfig("bus", ["bus"])])
    sc = _spacecraft(lumped, bus)
    from spacemissionstudio.thermal import geometry

    geom_lumped = geometry.build(sc.model)
    net_lumped = network.build(sc, lumped, geom_lumped)
    meshed_thermal = ThermalConfig(nodes=[ThermalNodeConfig("bus", ["bus"], mesh=ThermalMeshConfig(
        element_size_m=0.2, conductivity_w_m_k=1.0e8))])
    geom = meshed.build_geometry(sc, meshed_thermal)
    net, groups = meshed.build_network(sc, meshed_thermal, geom)

    def solar(geom_, net_):
        flux = np.array([[1000.0 if f.normal_b[0] > 0.5 else 0.0 for f in geom_.facets]])  # [W/m^2] Sun on +x
        loads = solver.loads(net_, np.array([0.0]), flux, np.zeros_like(flux), np.zeros_like(flux))
        return loads

    loads_l, loads_m = solar(geom_lumped, net_lumped), solar(geom, net)
    t_l = solver.steady_state(net_lumped, loads_l.total()[0], loads_l.emission_w_k4)
    t_m = solver.steady_state(net, loads_m.total()[0], loads_m.emission_w_k4)
    assert np.ptp(t_m) < 0.01
    assert t_m.mean() == pytest.approx(t_l[0], abs=0.01)
    assert len(groups.members[0]) == len(net.names)


def test_links_and_heaters_land_on_elements():
    """A contact conductor lands on the touching element pairs; a
    radiative link on every element of the meshed end; a heater's power is
    spread by area and its thermostat reads the capacity-weighted mean."""
    plate = ModelPartConfig(name="plate", shape="panel", mass_kg=2.0, material="white_paint_z93",
                            dimensions_m={"width": 0.6, "length": 0.5, "thickness": 0.01},
                            position_b_m=[0.0, 0.0, -0.305])
    unit = _box("unit", 0.2, 0.2, 0.1, 3.0, material="white_paint_z93", position_b_m=[0.0, 0.0, 0.0],
                in_surface_model=False)
    thermal = ThermalConfig(
        nodes=[ThermalNodeConfig("bus", ["bus"], mesh=ThermalMeshConfig(element_size_m=0.1)),
               ThermalNodeConfig("plate", ["plate"], mesh=ThermalMeshConfig(element_size_m=0.1)),
               ThermalNodeConfig("unit", ["unit"])],
        conductors=[ThermalConductorConfig("bus-plate", "bus", "plate", kind="contact", contact_area_m2=0.3,
                                               contact_coefficient_w_m2_k=500.0),
                    ThermalConductorConfig("bus-unit", "bus", "unit", kind="value", conductance_w_k=1.0)],
        radiative_links=[ThermalRadiativeLinkConfig("unit-bus", "unit", "bus", 0.05)],
        heaters=[ThermalHeaterConfig("htr", "plate", 10.0, 0.0, 5.0)])
    sc = _spacecraft(thermal, _box(material="white_paint_z93"), plate, unit)
    geom = meshed.build_geometry(sc, thermal)
    net, groups = meshed.build_network(sc, thermal, geom)
    contact = [link for link in net.conductors if link.name == "bus-plate"]
    from spacemissionstudio.thermal import conductors

    whole = conductors.conductance(thermal.conductors[0]).value_w_k
    # The plate's 0.1 m grid sits 0.05 m off the bus's in y: each of its 30 elements touches two of the bus's.
    assert len(contact) == 60 and sum(link.value for link in contact) == pytest.approx(whole, rel=1e-9)
    strap = [link for link in net.conductors if link.name == "bus-unit"]
    assert sum(link.value for link in strap) == pytest.approx(1.0)
    radiative = [link for link in net.links if link.name == "unit-bus"]
    assert sum(link.value for link in radiative) == pytest.approx(0.05)
    heater = net.heaters[0]
    assert sum(heater.shares) == pytest.approx(1.0) and len(heater.targets) == len(groups.members[1])
    t = np.linspace(270.0, 290.0, len(net.names))
    assert heater.sense(t) == pytest.approx(float(t[groups.members[1]] @ groups.weights[1]))
    assert net.capacitance_j_k[groups.members[1]].sum() == pytest.approx(
        network.node_capacitance(thermal.nodes[1], {"plate": plate}, [], "sat")[0])


def test_version_5_holds_the_mesh_and_lumped_sections_keep_their_version():
    """A section with a meshed node saves as version 5 and reads back the
    same; a lumped section keeps its earlier version."""
    meshed_section = ThermalConfig(nodes=[ThermalNodeConfig("bus", ["bus"], mesh=ThermalMeshConfig(0.05))])
    lumped_section = ThermalConfig(nodes=[ThermalNodeConfig("bus", ["bus"])])
    import dataclasses

    saved = compact(dataclasses.asdict(meshed_section))
    assert saved["version"] == 5 and saved["nodes"][0]["mesh"] == {"element_size_m": 0.05}
    assert required_version(dataclasses.asdict(lumped_section)) == 1
    assert thermal_schema.THERMAL_VERSION >= 5  # version 6 (MW-01) reads it too
    with pytest.raises(ValueError, match="element_size_m"):
        ThermalMeshConfig(element_size_m=0.0).validate("thermal")


def test_the_generator_meshes_when_asked():
    """The generator gives lumped nodes by default and meshed nodes when
    given an element size."""
    sc = _spacecraft(None, _box(material="white_paint_z93"))
    lumped = generate.generate(sc)
    assert all(node.mesh is None for node in lumped.thermal.nodes)
    made = generate.generate(sc, element_size_m="auto")
    size = mesh.suggested_element_size_m(sc.model)
    assert all(node.mesh == ThermalMeshConfig(size) for node in made.thermal.nodes)
    assert made.notes[0].startswith(f"meshed: every node cut into elements of about {size:g} m")
    assert math.isclose(generate.generate(sc, element_size_m=0.2).thermal.nodes[0].mesh.element_size_m, 0.2)


def test_a_face_entry_moves_its_elements_to_another_node():
    """As in a lumped model, a face entry naming a node moves that face
    (here the bus's +x face, all its elements) to the other node; the two
    nodes are joined by the user's conductors only, not the shell; a
    meshed node that owns only a face of a lumped node's part still gets
    that face cut."""
    thermal = ThermalConfig(
        nodes=[ThermalNodeConfig("bus", ["bus"], mesh=ThermalMeshConfig(element_size_m=0.2)),
               ThermalNodeConfig("radiator", [], mass_kg=1.0, mesh=ThermalMeshConfig(element_size_m=0.2))],
        faces=[ThermalFaceConfig("bus", "+x", node="radiator")])
    sc = _spacecraft(thermal, _box(material="white_paint_z93"))
    geom = meshed.build_geometry(sc, thermal)
    net, groups = meshed.build_network(sc, thermal, geom)
    radiator = [geom.mesh.elements[groups.element_of[k]] for k in groups.members[1]]
    assert radiator and {e.face for e in radiator} == {"+x"} and len(radiator) == 4 * 3
    assert not any(groups.group_of[link.i] != groups.group_of[link.j] for link in net.conductors)
    thermal.nodes[0].mesh = None
    net, groups = meshed.build_network(sc, thermal, meshed.build_geometry(sc, thermal))
    assert len(groups.members[1]) == 4 * 3 and len(groups.members[0]) == 1


def test_ray_traced_exchange_refuses_a_meshed_model():
    """Exchange needs view factors per whole face (TW-12): on a meshed
    model it is refused with what to do. Each facet of a meshed geometry
    is an element's, which is what shading samples per element."""
    from spacemissionstudio.thermal import radiation

    thermal = ThermalConfig(nodes=[ThermalNodeConfig("bus", ["bus"], mesh=ThermalMeshConfig(element_size_m=0.2))])
    sc = _spacecraft(thermal, _box(material="white_paint_z93"))
    geom = meshed.build_geometry(sc, thermal)
    with pytest.raises(radiation.RadiationError, match="not available for a meshed model"):
        radiation.view_factors(sc.model, geom, rays=100)
    assert all(facet.element >= 0 for facet in geom.facets)


def test_the_kept_inverse_gives_the_same_solution_as_the_diagonal():
    """The preconditioner changes how fast the conjugate gradients
    converge, not where: the same step solved with the diagonal and with a
    kept (even stale) inverse agrees to the tolerance."""
    from spacemissionstudio.thermal import sparse

    rng = np.random.default_rng(3)
    m = 60
    i = np.arange(m - 1)
    j = i + 1
    g = rng.uniform(0.1, 2.0, m - 1)
    diagonal = rng.uniform(0.5, 5.0, m)
    rhs = rng.normal(size=m)
    plain = sparse.solve_spd(diagonal, i, j, g, rhs)
    kept = sparse.Preconditioner()
    first = sparse.solve_spd(diagonal, i, j, g, rhs, kept)
    stale = sparse.solve_spd(diagonal * 1.3, i, j, g, rhs, kept)  # the inverse of the first matrix
    assert np.allclose(first, plain, rtol=0.0, atol=1e-9)
    assert np.allclose(stale, sparse.solve_spd(diagonal * 1.3, i, j, g, rhs), rtol=0.0, atol=1e-9)


def test_the_kept_inverse_stays_off_the_blas_thread_pool(monkeypatch):
    """The preconditioner is made and applied without LAPACK or a BLAS
    matrix product (``thermal.sparse`` docstring): numpy's OpenBLAS runs
    those on a thread pool whose threads wait on one another when other
    processes keep the processors busy, which made template 48's analysis
    five times slower in a parallel test run. A kept inverse of a
    186-node meshed network is made with ``np.linalg`` switched off."""
    from spacemissionstudio.thermal import sparse

    def refused(*_args, **_kwargs):
        raise AssertionError("np.linalg in the sparse solve")

    for name in ("inv", "solve", "cholesky", "lstsq", "pinv"):
        monkeypatch.setattr(np.linalg, name, refused)
    rng = np.random.default_rng(4)
    m = 186
    i = np.concatenate([np.arange(m - 1), rng.integers(0, m, 3 * m)])
    j = np.concatenate([np.arange(1, m), rng.integers(0, m, 3 * m)])
    g = rng.uniform(0.01, 2.0, len(i))
    diagonal = rng.uniform(1e-3, 0.1, m)
    rhs = rng.normal(size=m)
    kept = sparse.Preconditioner()
    assert kept.usable(m)
    x = sparse.solve_spd(diagonal, i, j, g, rhs, kept)
    assert kept.inverse is not None
    residual = rhs - (diagonal * x - sparse.flow_in(i, j, g, x))
    assert float(np.sqrt(residual @ residual)) <= 1e-9 * float(np.sqrt(rhs @ rhs))


def test_the_gauss_jordan_inverse_matches_the_exact_inverse():
    """``sparse.spd_inverse`` inverts a symmetric positive definite matrix
    (capacity diagonal plus a conductor Laplacian) to rounding."""
    from spacemissionstudio.thermal import sparse

    rng = np.random.default_rng(5)
    m = 40
    matrix = np.diag(rng.uniform(0.01, 1.0, m))
    for _ in range(3 * m):
        a, b = rng.integers(0, m, 2)
        if a != b:
            w = rng.uniform(0.1, 3.0)
            matrix[a, a] += w
            matrix[b, b] += w
            matrix[a, b] -= w
            matrix[b, a] -= w
    inverse = sparse.spd_inverse(matrix)
    assert np.allclose(inverse @ matrix, np.eye(m), rtol=0.0, atol=1e-10)
    assert np.allclose(inverse, np.linalg.inv(matrix), rtol=1e-10, atol=1e-12)


def test_the_api_always_meshes_a_generated_model():
    """``api.thermal_model`` meshes every node at the suggested size and
    refuses to make a lumped model (TM-09). In a detailed satellite, a
    group of units that do not touch is one lumped node (SM-6)."""
    from spacemissionstudio import api

    detailed = api.thermal_model(api.load(api.template("32_smallsat_design_checks"))).thermal
    assert any(node.mesh is not None for node in detailed.nodes)
    assert all(node.mesh is not None or len(node.parts) > 1 for node in detailed.nodes)
    scenario = api.load(Path(__file__).parent / "data" / "simple_satellites" / "32_smallsat_design_checks.json")
    made = api.thermal_model(scenario).thermal
    size = mesh.suggested_element_size_m(scenario.spacecraft[0].model)
    assert made.nodes and all(node.mesh is not None and node.mesh.element_size_m == size for node in made.nodes)
    with pytest.raises(ValueError, match="always meshed"):
        api.thermal_model(scenario, element_size_m=None)
