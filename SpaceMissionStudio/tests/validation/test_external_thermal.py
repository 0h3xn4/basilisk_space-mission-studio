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
"""The thermal analysis (cases THM-01 to THM-06): the app against ngspice,
CalculiX, pyViewFactor and CS Group's Orekit."""

from types import SimpleNamespace

import numpy as np
import pytest
from external_cases import BETA, CONTROLS, EXCHANGE, NETWORK, PLATES, SHELL
from external_check import agrees, reference, worst

from spacemissionstudio.schema import thermal as schema
from spacemissionstudio.schema.scenario import ModelPartConfig, SpacecraftModelConfig
from spacemissionstudio.thermal import geometry, meshed, network, radiation, solver

pytestmark = [pytest.mark.requirement("E-ST-40C 5.6.3.1", "E-ST-40C 5.6.4.1")]


def craft(thermal, *parts):
    return SimpleNamespace(name="sat", model=SpacecraftModelConfig(parts=list(parts)), thermal=thermal, solar_arrays=[])


def box(name, edges, place=(0.0, 0.0, 0.0), turn=(0.0, 0.0, 0.0)):
    return ModelPartConfig(name=name, shape="box", mass_kg=1.0, dimensions_m=dict(zip("xyz", edges, strict=True)),
                           position_b_m=list(place), rotation_deg=list(turn))


def test_a_network_agrees_with_ngspice():
    """THM-01: capacities, a table of specific heat, each kind of conductor, a heat pipe, a radiative link, a
    thermostat, sunlight, infrared, and the heat to space."""
    case, nodes, faces, parts, loads = NETWORK, [], [], [], []
    for k, (name, item) in enumerate(case["boxes"].items()):
        parts.append(box(name, [item["edge_m"]] * 3, (10.0 * k, 0.0, 0.0)))
        table = [list(row) for row in item["cp_table"]] if "cp_table" in item else None
        nodes.append(schema.ThermalNodeConfig(name, [name], capacitance_j_k=item.get("capacity_j_k"),
                                              mass_kg=item.get("mass_kg"), specific_heat_table=table))
        faces.append(schema.ThermalFaceConfig(name, absorptance=item["absorptance"], emissivity=item["emissivity"]))
        if item["power_w"]:
            loads.append(schema.ThermalDissipationConfig(name, name, item["power_w"]))
    (a, b, value), (c, d, area, coefficient), rod = case["value"], case["contact"], case["material"]
    pipe, heater, (e, f, effective) = case["pipe"], case["heater"], case["link"]
    thermal = schema.ThermalConfig(nodes=nodes, faces=faces, dissipations=loads, conductors=[
        schema.ThermalConductorConfig("value", a, b, conductance_w_k=value),
        schema.ThermalConductorConfig("contact", c, d, "contact", contact_area_m2=area,
                                      contact_coefficient_w_m2_k=coefficient),
        schema.ThermalConductorConfig("rod", *rod["ends"], "material", length_m=rod["length_m"],
                                      section_m2=rod["section_m2"], conductivity_table=[list(r) for r in rod["table"]])],
        heat_pipes=[schema.ThermalHeatPipeConfig("pipe", *pipe["ends"], pipe["on_w_k"], list(pipe["range_c"]),
                                                 pipe["off_w_k"])],
        radiative_links=[schema.ThermalRadiativeLinkConfig("link", e, f, effective)],
        heaters=[schema.ThermalHeaterConfig("heater", heater["node"], heater["power_w"], heater["on_c"], heater["off_c"])])
    sat = craft(thermal, *parts)
    shape = geometry.build(sat.model)
    net = network.build(sat, thermal, shape)
    times = np.arange(0.0, case["seconds"] + 1.0, 30.0)
    light = case["flux_w_m2"] * np.maximum(0.0, np.sin(2.0 * np.pi * times / case["period_s"]))
    sunny = np.array([1.0 if f.normal_b[0] > 0.9 else 0.0 for f in shape.facets])
    below = np.array([1.0 if f.normal_b[2] > 0.9 else 0.0 for f in shape.facets])
    solar = light[:, None] * sunny
    heat = solver.loads(net, times, solar, np.zeros_like(solar), case["infrared_w_m2"] * np.ones_like(light)[:, None] * below)
    flown = solver.integrate(net, heat, np.arange(0.0, case["seconds"] + 1.0, 2.0), np.full(4, case["start_k"]))
    theirs = reference("ngspice_network")["results"]
    rows = np.array(theirs["rows"])
    ours = flown.temperature_k[np.searchsorted(flown.time_s, rows[:, 0])]
    for k, name in enumerate(case["boxes"]):  # the battery's heater cycles by 7 K, and its phase drifts by seconds
        agrees("THM-01", f"temperature of node {name}", worst(ours[:, k], rows[:, k + 1]), 1.5 if name == "battery" else 0.1, "K")
    agrees("THM-01", "share of the time that the heater is on", abs(flown.heater_on[1:, 0].mean() - theirs["heater_duty"]), 0.01, "-")


def test_heaters_and_blankets_agree_with_ngspice():
    """THM-08: one specific heat and one conductivity, first temperatures, a blanket of foils, a larger radiator, and
    heaters with a duty, a sensor on another node, a stuck thermostat with a backup, and one that is switched off."""
    case, nodes, faces, parts, loads, heaters = CONTROLS, [], [], [], [], []
    for k, (name, item) in enumerate(case["boxes"].items()):
        parts.append(box(name, [item["edge_m"]] * 3, (10.0 * k, 0.0, 0.0)))
        nodes.append(schema.ThermalNodeConfig(name, [name], mass_kg=item["mass_kg"], specific_heat_j_kg_k=item["cp"],
                                              initial_c=None if name == "battery" else item["start_c"]))
        faces.append(schema.ThermalFaceConfig(name, absorptance=item["absorptance"], emissivity=item["emissivity"],
                                              mli_effective_emittance=item.get("blanket"), area_scale=item.get("area_scale")))
        if item["power_w"]:
            loads.append(schema.ThermalDissipationConfig(name, name, item["power_w"]))
    for name, item in case["heaters"].items():
        control = schema.ThermalHeaterControlConfig(
            sensor_node=item.get("sensor", ""), duty=item.get("duty"), failure="stuck_closed" if "backup_c" in item else "",
            backup_c=list(item["backup_c"]) if "backup_c" in item else None)
        heaters.append(schema.ThermalHeaterConfig(name, item["node"], item["power_w"], item["on_c"], item["off_c"],
                                                  enabled=item.get("enabled", True), control=control))
    (a, b, rod), (c, d, value) = case["rod"], case["value"]
    thermal = schema.ThermalConfig(nodes=nodes, faces=faces, dissipations=loads, heaters=heaters, conductors=[
        schema.ThermalConductorConfig("rod", a, b, "material", **rod), schema.ThermalConductorConfig("value", c, d, conductance_w_k=value)])
    sat = craft(thermal, *parts)
    shape = geometry.build(sat.model)
    net = network.build(sat, thermal, shape)
    times = np.arange(0.0, case["seconds"] + 1.0, 30.0)
    light = case["flux_w_m2"] * np.maximum(0.0, np.sin(2.0 * np.pi * times / case["period_s"]))
    sunny, below = (np.array([1.0 if f.normal_b[axis] > 0.9 else 0.0 for f in shape.facets]) for axis in (0, 2))
    solar = light[:, None] * sunny
    heat = solver.loads(net, times, solar, np.zeros_like(solar), case["infrared_w_m2"] * np.ones_like(light)[:, None] * below)
    settings = schema.ThermalSolverConfig(time_step_s=0.25, start="fixed", initial_c=case["boxes"]["battery"]["start_c"])
    flown = solver.solve(net, heat, settings, case["period_s"], step_check=False)
    theirs = reference("ngspice_controls")["results"]
    rows = np.array(theirs["rows"])
    ours = flown.integration.temperature_k[np.searchsorted(flown.time_s, rows[:, 0])]
    for k, name in enumerate(case["boxes"]):
        agrees("THM-08 heaters and blankets", f"temperature of node {name}", worst(ours[:, k], rows[:, k + 1]), 0.5, "K")
    assert len(net.heaters) == 2
    for k, share in enumerate(theirs["heater_duty"]):
        agrees("THM-08 heaters and blankets", "share of the time that a heater is on", abs(flown.integration.heater_on[1:, k].mean() - share),
               0.01, "-")


def shell():
    wall, inner = SHELL["thickness_m"], [edge - 2.0 * SHELL["thickness_m"] for edge in SHELL["edges_m"]]
    thermal = schema.ThermalConfig(
        nodes=[schema.ThermalNodeConfig("box", ["box"], mesh=schema.ThermalMeshConfig(
            element_size_m=SHELL["element_m"], thickness_m=wall,
            conductivity_w_m_k=SHELL["conductivity_w_m_k"]),
            capacitance_j_k=SHELL["density_kg_m3"] * SHELL["specific_heat_j_kg_k"]
            * (np.prod(SHELL["edges_m"]) - np.prod(inner)))],
        faces=[schema.ThermalFaceConfig("box", absorptance=SHELL["absorptance"], emissivity=SHELL["emissivity"])])
    sat = craft(thermal, box("box", SHELL["edges_m"]))
    shape = meshed.build_geometry(sat, thermal)
    return shape, *meshed.build_network(sat, thermal, shape)


def test_a_meshed_box_agrees_with_calculix():
    """THM-02: conduction in the walls, steady and while it cools."""
    shape, net, groups = shell()
    flux = np.array([[SHELL["flux_w_m2"] if f.normal_b[0] > 0.9 else 0.0 for f in shape.facets]] * 2)
    heat = solver.loads(net, np.array([0.0, SHELL["seconds"]]), flux, np.zeros_like(flux), np.zeros_like(flux))
    places = np.array([shape.mesh.elements[e].centroid_b for e in groups.element_of])
    steady = solver.steady_state(net, heat.total()[0], heat.emission_w_k4)
    moving = solver.integrate(net, heat, np.arange(0.0, SHELL["seconds"] + 1.0, 10.0),
                              np.full(len(net.names), SHELL["start_k"])).temperature_k[-1]
    for name, ours in (("steady", steady), ("transient", moving)):
        rows = np.array(reference("calculix_shell")["results"][name])
        near = np.linalg.norm(places[None] - rows[:, None, :3], axis=2)
        assert near.min(axis=1).max() < 1e-6
        theirs = rows[:, 3]
        agrees("THM-02", f"temperature of each element, {name}", worst(ours[near.argmin(axis=1)], theirs), 0.5, "K")


def facing(shape, part, toward):
    return next(k for k, f in enumerate(shape.facets) if f.key.startswith(part + ":") and f.normal_b @ toward > 0.999)


@pytest.mark.parametrize("name", PLATES)
def test_view_factors_agree_with_pyviewfactor(name):
    """THM-03: rays against pyViewFactor's integrals along the edges."""
    first, second, place, turn = PLATES[name]
    model = SpacecraftModelConfig(parts=[box("one", (*first, 0.01)), box("two", (*second, 0.01), place, (turn, 0.0, 0.0))])
    shape = geometry.build(model)
    a = np.radians(turn)
    one, two = facing(shape, "one", np.array([0.0, 0.0, 1.0])), facing(shape, "two", np.array([0.0, np.sin(a), -np.cos(a)]))
    found = radiation.view_factors(model, shape, rays=20000).matrix
    theirs = reference("pyviewfactor_plates")["results"][name]["values"]
    agrees("THM-03", "view factors between two plates", max(abs(found[one, two] - theirs[0]), abs(found[two, one] - theirs[1])),
           0.01, "-")


def test_two_plates_that_heat_each_other_agree_with_calculix():
    """THM-04: grey plates, with the reflections between them."""
    case = EXCHANGE
    edges = (case["edge_m"], case["edge_m"], case["thickness_m"])
    parts = [box("one", edges), box("two", edges, (0.0, 0.0, case["gap_m"] + case["thickness_m"]))]
    thermal = schema.ThermalConfig(
        nodes=[schema.ThermalNodeConfig(p.name, [p.name], capacitance_j_k=1000.0) for p in parts],
        faces=[schema.ThermalFaceConfig(p.name, absorptance=0.5, emissivity=case["emissivity"]) for p in parts],
        dissipations=[schema.ThermalDissipationConfig("heat", "one", case["power_w"])])
    sat = craft(thermal, *parts)
    shape = geometry.build(sat.model)
    net, _ = radiation.apply_exchange(network.build(sat, thermal, shape), radiation.view_factors(sat.model, shape, 20000))
    dark = np.zeros((1, len(shape.facets)))
    heat = solver.loads(net, np.array([0.0]), dark, dark, dark)
    ours = solver.steady_state(net, heat.total()[0], heat.emission_w_k4)
    agrees("THM-04", "temperature of two plates that heat each other",
           worst(ours, reference("calculix_exchange")["results"]["temperatures_k"]), 1.0, "K")


def test_the_light_of_a_planet_agrees_with_pyviewfactor():
    """THM-05: how much of its view a plate near a planet has of it."""
    from spacemissionstudio.thermal.environment import plate_sphere_view_factor

    rows = np.array(reference("pyviewfactor_sphere")["results"]["rows"])
    ours = plate_sphere_view_factor(np.cos(np.radians(rows[:, 1])), rows[:, 0])
    agrees("THM-05", "view factor from a plate to a planet", worst(ours, rows[:, 2]), 0.005, "-")


def test_the_suns_angle_to_an_orbit_agrees_with_orekit():
    """THM-06: over a year, with the turn of the orbit by J2; the days of its extremes."""
    from datetime import datetime

    from spacemissionstudio.thermal import case_runs

    elements = case_runs._elements_from_state(np.array(BETA["r_km"]) * 1e3, np.array(BETA["v_km_s"]) * 1e3)
    rows = np.array(reference("orekit_beta")["results"]["rows"])
    epoch = datetime.fromisoformat(BETA["epoch_utc"])
    ours = case_runs.beta_deg(elements, epoch, rows[:, 0])
    agrees("THM-06", "angle of the Sun to the orbit over 30 days", worst(ours[:31], rows[:31, 1]), 0.5, "deg")
    agrees("THM-06", "angle of the Sun to the orbit over a year", worst(ours, rows[:, 1]), 1.0, "deg")
    agrees("THM-06", "largest angle in a year", abs(np.abs(ours).max() - np.abs(rows[:, 1]).max()), 0.5, "deg")
