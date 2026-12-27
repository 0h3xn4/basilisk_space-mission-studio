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
"""The calculations in C++ against the numpy code they replace (decision
CPP-7). Run it with the built library in ``SMS_CORE_LIBRARY``."""

import copy

import numpy as np
import pytest

from spacemissionstudio import api, native
from spacemissionstudio.gui import results_widget
from spacemissionstudio.model3d import raycast
from spacemissionstudio.model3d.geometry import rotation_matrix

SHAPES = [
    ("box", {"x": 1.0, "y": 2.0, "z": 0.5}, {}),
    ("panel", {"width": 2.0, "length": 1.0, "thickness": 0.02}, {}),
    ("prism", {"width_across_flats": 1.0, "height": 1.5}, {"sides": 6}),
    ("cylinder", {"diameter": 1.0, "height": 2.0}, {}),
    ("cone", {"base_diameter": 1.5, "height": 1.0}, {}),
    ("sphere", {"diameter": 1.2}, {}),
]


@pytest.fixture(autouse=True)
def _library():
    assert native.core() is not None, "SMS_CORE_LIBRARY names no library that fits"


def _in_numpy(scene, monkeypatch):
    """The same scene without the library."""
    parts = [copy.copy(p) for p in scene.parts]
    for part in parts:
        part._bvh = None
    with monkeypatch.context() as without:
        without.setattr(native, "core", lambda: None)
        return raycast.Scene(parts)


def _rays(scene, count, seed):
    """Rays toward the model from around and inside it, some along its axes."""
    rng = np.random.default_rng(seed)
    centre = np.mean([p.position for p in scene.parts], axis=0)
    origins = centre + rng.normal(size=(count, 3)) * scene.size_m
    directions = centre + rng.normal(size=(count, 3)) * 0.3 * scene.size_m - origins
    directions[::40] = np.eye(3)[np.arange(len(directions[::40])) % 3]
    origins[::97] = centre
    return origins, directions


def _compare(scene, monkeypatch, count=4000, exclude=()):
    origins, directions = _rays(scene, count, len(scene.parts))
    distance, part = scene.nearest(origins, directions, exclude)
    expected_distance, expected_part = _in_numpy(scene, monkeypatch).nearest(origins, directions, exclude)
    assert np.array_equal(part, expected_part)
    hit = expected_part >= 0
    assert np.array_equal(np.isfinite(distance), hit)
    assert np.abs(distance[hit] - expected_distance[hit]).max(initial=0.0) < 1.0e-11  # [-] of the direction's length
    return int(hit.sum())


@pytest.mark.parametrize("shape,dims,more", SHAPES, ids=[s[0] for s in SHAPES])
def test_rays_meet_each_shape_where_numpy_meets_it(shape, dims, more, monkeypatch):
    part = raycast.ScenePart("p", shape, dims, rotation_matrix((20.0, -35.0, 50.0)), np.array([0.3, -0.2, 0.1]), **more)
    assert _compare(raycast.Scene([part]), monkeypatch) > 200


def test_parts_can_be_left_out(monkeypatch):
    parts = [raycast.ScenePart(shape, shape, dims, np.eye(3), np.array([1.2 * k, 0.0, 0.0]), **more)
             for k, (shape, dims, more) in enumerate(SHAPES)]
    scene = raycast.Scene(parts)
    assert _compare(scene, monkeypatch) > _compare(scene, monkeypatch, exclude=("box", "cone")) > 200


@pytest.mark.parametrize("template", ["27_flexible_solar_arrays", "43_3d_model_cylinders_spheres_and_mesh",
                                      "48_eo_detailed_thermal"])
def test_the_templates_models_are_hit_alike(template, monkeypatch):
    path = api.template(template)
    model = next(s.model for s in api.load(path).spacecraft if s.model is not None and s.model.parts)
    scene = raycast.scene_from_model(model, base_dir=path.parent)
    assert _compare(scene, monkeypatch, 20_000) > 200


def test_the_scene_keeps_a_mesh_that_another_scene_shares():
    corners = np.random.default_rng(5).normal(size=(3, 500, 3))
    mesh = native.Mesh(*corners)
    first, second = native.Scene(1.0e-9), native.Scene(1.0e-9)
    for scene in (first, second):
        scene.add_mesh((np.full(3, -9.0), np.full(3, 9.0)), mesh)
    del mesh, first
    distance, part = second.nearest(np.full((1, 3), -5.0), np.ones((1, 3)), [])
    assert part[0] in (-1, 0) and distance.shape == (1,)


def test_a_long_plot_line_keeps_the_same_samples(monkeypatch):
    values = np.random.default_rng(2).normal(size=50_001).round(1)
    values[::9] = np.nan
    in_cpp = results_widget._display_indices(values, 1000)
    monkeypatch.setattr(native, "core", lambda: None)
    assert np.array_equal(in_cpp, results_widget._display_indices(values, 1000))


def _thermal_network(sparse, nodes=40):
    """Every kind of part a network has, in one: tables, heat pipes, radiative links, and heaters with a backup
    thermostat, a stuck one, set points for each mode and a spread over nodes."""
    from spacemissionstudio.schema.thermal import ThermalConductorConfig
    from spacemissionstudio.thermal.network import Heater, HeatPipe, Link, Network

    rng = np.random.default_rng(nodes)
    pairs = [(k, k + 1) for k in range(nodes - 1)] + [tuple(rng.choice(nodes, 2, replace=False)) for _ in range(nodes)]
    conductors = [Link(f"c{k}", int(i), int(j), 0.2 + float(rng.random())) for k, (i, j) in enumerate(pairs)]  # [W/K]
    links = [Link(f"r{k}", int(i), int(j), 0.05 * float(rng.random())) for k, (i, j) in enumerate(pairs[::3])]  # [m^2]
    table = ThermalConductorConfig(name="strap", a="n0", b="n1", kind="material", length_m=0.1, section_m2=1.0e-3,
                                   conductivity_table=[[-80.0, 60.0], [0.0, 150.0], [60.0, 130.0]])
    heats = np.array([[150.0, 600.0], [250.0, 850.0], [320.0, 950.0]])  # [K], [J/(kg*K)]
    dissipation = np.where(np.arange(nodes) % 7 == 0, 4.0, 0.0)  # [W]
    heaters = [
        Heater("plain", 3, 6.0, 268.0, 272.0),
        Heater("backup", 9, 9.0, 285.0, 290.0, backup_k=(262.0, 266.0)),
        Heater("modes", 12, 5.0, 263.0, 266.0, mode_k=((1, 275.0, 280.0),)),
        Heater("stuck", 15, 1.0, 200.0, 201.0, failure="stuck_closed"),
        Heater("open", 18, 50.0, 300.0, 301.0, failure="stuck_open"),
        Heater("spread", 20, 6.0, 266.0, 271.0, targets=(20, 21, 22), shares=(0.5, 0.25, 0.25), sensed=(20, 22),
               sensed_weights=(0.4, 0.6)),
    ]
    return Network(
        names=[f"n{k}" for k in range(nodes)], capacitance_j_k=200.0 + 800.0 * rng.random(nodes),
        capacitance_how=[""] * nodes, facets=[], conductors=conductors,
        heat_pipes=[HeatPipe("pipe", 2, 30, 8.0, 0.05, 255.0, 290.0), HeatPipe("cold", 5, 35, 8.0, 0.05, 400.0, 500.0)],
        links=links, dissipation_w=dissipation, dissipations=[], heaters=heaters, operating_k=[None] * nodes,
        survival_k=[None] * nodes, initial_k=np.full(nodes, np.nan), conductance_tables={4: (table, ())},
        capacitance_tables={k: (0.5 + 0.1 * k, heats) for k in (1, 6, 25)}, sparse=sparse)


@pytest.mark.parametrize("sparse,nodes", [(False, 40), (True, 40), (True, 350)], ids=["full", "links", "many-links"])
def test_the_thermal_solver_gives_the_temperatures_of_the_numpy_one(sparse, nodes, monkeypatch):
    from spacemissionstudio.thermal import solver

    network = _thermal_network(sparse, nodes)
    time_s = np.linspace(0.0, 6000.0, 201)  # [s]
    sun = np.clip(np.sin(time_s / 900.0), 0.0, None)[:, None]
    solar = 25.0 * sun * (np.arange(nodes) % 3 == 0)  # [W]
    loads = solver.Loads(time_s, solar, 0.1 * solar, np.full_like(solar, 0.5),
                         np.where(np.arange(nodes) % 2 == 0, solver.SIGMA * 0.03, 0.0),
                         mode=np.where(time_s < 2000.0, np.nan, (time_s // 1500.0) % 3))
    times = solver.grid(0.0, 6000.0, 20.0, np.array([1234.5]))
    start = np.linspace(240.0, 300.0, nodes)  # [K]

    def both(**given):
        in_cpp = solver.integrate(network, loads, times, start, **given)
        with monkeypatch.context() as without:
            without.setattr(native, "core", lambda: None)
            in_numpy = solver.integrate(network, loads, times, start, **given)
        assert np.abs(in_cpp.temperature_k - in_numpy.temperature_k).max() < 1.0e-6  # [K]
        assert np.array_equal(in_cpp.heater_on, in_numpy.heater_on)
        assert np.array_equal(in_cpp.pipe_on, in_numpy.pipe_on)
        return in_cpp

    run = both()
    switched = run.heater_on.any(axis=0) & ~run.heater_on.all(axis=0)
    assert switched[[0, 1, 2, 5]].all() and run.heater_on[:, 3].all() and not run.heater_on[:, 4].any()
    assert run.pipe_on[1:, 0].any() and not run.pipe_on[:, 1].any()
    both(heaters_on=run.heater_on[-1], fixed_heaters={"spread": 2.5}, before=(start - 0.05, 20.0))


@pytest.mark.parametrize("sparse", [False, True])
def test_a_node_that_nothing_holds_stops_the_solver_with_the_same_words(sparse, monkeypatch):
    from spacemissionstudio.thermal import solver

    network = _thermal_network(sparse)
    network.conductors, network.links, network.heat_pipes = network.conductors[:4], [], []
    network.capacitance_j_k[39] = 0.0
    network.conductance_tables = {}
    zero = np.zeros((2, 40))
    loads = solver.Loads(np.array([0.0, 100.0]), zero, zero, zero, np.zeros(40))
    said = []
    for core in (native.core, lambda: None):
        monkeypatch.setattr(native, "core", core)
        with pytest.raises(solver.ThermalSolveError) as stopped:
            solver.integrate(network, loads, np.array([0.0, 50.0, 100.0]), np.full(40, 280.0))
        said.append(str(stopped.value))
    assert said[0] == said[1] and "t = 50 s" in said[0]
