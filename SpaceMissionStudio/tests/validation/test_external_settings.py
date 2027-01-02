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
"""Settings beside the main ones: an attitude timeline and forces with other
coefficients against Orekit, a solve against GMAT's targeter, a docked pair
against Pinocchio, a contact against SciPy and a power schedule against
ngspice."""

import numpy as np
import pytest
from external_cases import BOUNCE, GUIDANCE, JOINED, PUSHES, SCHEDULE, TIMELINE, TIMELINE_INERTIAL, TRANSFER
from external_check import agrees, cartesian, fly, reference, scenario, series, worst
from test_external_attitude import from_mrp, rotation, turn_deg


@pytest.mark.requires_basilisk
def test_an_attitude_timeline_points_where_orekit_says():
    """ATT-20: each entry points one axis at its target and brings a second one as near as it can to another."""
    from spacemissionstudio.schema.scenario import AttitudeEntryConfig, AttitudeTargetConfig

    def target(kind):
        return AttitudeTargetConfig(kind, vector_n=list(TIMELINE_INERTIAL) if kind == "inertial" else None)

    made = scenario(**{
        "epoch_utc": GUIDANCE["epoch_utc"], **cartesian(GUIDANCE["r_km"], GUIDANCE["v_km_s"]), "simulation_mode": "full_attitude",
        "sim_settings.duration_days": GUIDANCE["seconds"] / 86400.0, "sim_settings.dynamics_task_rate_s": 0.5,
        "gravity.third_body_perturbers": ["sun"], "sat.dry_mass_kg": 100.0,
        "sat.inertia_kg_m2": [10.0, 0, 0, 0, 10.0, 0, 0, 0, 10.0], "sat.fsw_mode": "attitudeTimeline",
        "sat.control_params": {"K": 5.0, "P": 12.0}, "sat.attitude_timeline": [
            AttitudeEntryConfig(f"entry {k}", "time", list(first), target(one), list(second), target(two), time_s=start)
            for k, (start, first, one, second, two) in enumerate(TIMELINE)]})
    made.validate()
    when, sigma = series(fly(made), "sat-1.attitude_sigma_BN")
    off = [turn_deg(from_mrp(sigma[np.argmin(np.abs(when - row[0]))]), np.array(row[1:]).reshape(3, 3).T)
           for row in reference("orekit_timeline")["results"]["rows"]]
    agrees("ATT-20 attitude timeline", f"attitude at {len(off)} times in four entries", max(off), 0.05, "deg")


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("name", ["drag", "sunlight"])
def test_the_coefficients_of_drag_and_sunlight_and_constant_air_agree_with_orekit(name):
    """ORB-36."""
    made = scenario(**{"epoch_utc": PUSHES["epoch_utc"], **cartesian(PUSHES["r_km"], PUSHES["v_km_s"]),
                       "sim_settings.duration_days": PUSHES["hours"] / 24.0, "sat.dry_mass_kg": PUSHES["mass_kg"],
                       "sim_settings.dynamics_task_rate_s": 10.0})
    if name == "drag":
        for key in ("drag_coeff", "drag_area_m2"):
            setattr(made.spacecraft[0], key, PUSHES[key])
        made.spacecraft[0].enable_drag = True
        made.space_weather.atmosphere_model = "constant"
        made.space_weather.constant_density_kg_m3 = PUSHES["density_kg_m3"]
    else:
        for key in ("srp_coeff", "srp_area_m2"):
            setattr(made.spacecraft[0], key, PUSHES[key])
        made.spacecraft[0].enable_srp, made.gravity.third_body_perturbers = True, ["sun"]
    made.validate()
    _when, place = series(fly(made), "sat-1.position_N")
    theirs = np.array(reference("orekit_pushes")["results"][name])
    agrees(f"ORB-36 {name}", "position after a day", worst([place[-1]], [theirs]), 50.0, "m")


@pytest.mark.requires_basilisk
@pytest.mark.timeout(300)
def test_a_solve_finds_the_burns_of_gmats_targeter():
    """SOL-01: two burns for an apoapsis and a semi-major axis."""
    from spacemissionstudio.engine import solve
    from spacemissionstudio.schema.command import Command
    from spacemissionstudio.schema.solve import SolveConfig, SolveGoalConfig, SolveVariableConfig

    def coast(seconds):
        return Command(kind="propagate", params={"stop_condition": "duration", "duration_days": seconds / 86400.0})

    def burn(label, size):
        return Command(kind="maneuver", params={"spacecraft": "sat-1", "delta_v_m_s": [size, 0.0, 0.0], "frame": "vnb"}, label=label)

    made = scenario(**{"epoch_utc": TRANSFER["epoch_utc"], **cartesian(TRANSFER["r_km"], TRANSFER["v_km_s"]),
                       "sim_settings.dynamics_task_rate_s": 10.0})
    made.mission_sequence = [coast(TRANSFER["first_coast_s"]), burn("up", TRANSFER["guess_m_s"][0]), coast(TRANSFER["between_s"]),
                             burn("round", TRANSFER["guess_m_s"][1]), coast(60.0)]
    made.solve = SolveConfig(
        variables=[SolveVariableConfig("maneuver.delta_v_x_m_s", name, perturbation=0.01, minimum=0.0, maximum=1000.0, max_step=200.0)
                   for name in ("up", "round")],
        goals=[SolveGoalConfig("up", "sat-1", "apoapsis_altitude_km", TRANSFER["apoapsis_km"] - 6378.1366, 1e-4),
               SolveGoalConfig("round", "sat-1", "semi_major_axis_km", TRANSFER["axis_km"], 1e-4)], thread_count=2)
    made.validate()
    found = solve.solve(made)
    assert found.status == solve.MET, found.reason
    agrees("SOL-01 solve", "size of the two burns",
           worst(list(found.values.values()), reference("gmat_transfer")["results"]["burns_m_s"]), 1e-3, "m/s")


@pytest.mark.requires_basilisk
def test_a_docked_pair_tumbles_as_one_body_and_parts_as_pinocchio_says():
    """DOC-01."""
    from copy import deepcopy

    from spacemissionstudio.schema.docking import DockingConfig

    made = scenario(**{"epoch_utc": "2026-03-01T00:00:00", "simulation_mode": "full_attitude",
                       **cartesian((100000.0, 0.0, 0.0), (0.0, 1.9965, 0.0)), "sim_settings.duration_days": JOINED["seconds"] / 86400.0, "sim_settings.dynamics_task_rate_s": 0.05,
                       "sat.omega_bn_b_init_rad_s": list(JOINED["omega_rad_s"])})
    made.spacecraft.append(deepcopy(made.spacecraft[0]))
    for craft, name, mass, inertia in zip(made.spacecraft, ("one", "two"), JOINED["mass_kg"], JOINED["inertia"], strict=True):
        craft.name, craft.dry_mass_kg, craft.inertia_kg_m2 = name, mass, [float(x) for x in np.diag(inertia).ravel()]
    half = JOINED["apart_m"] / 2.0
    made.dockings = [DockingConfig("pair", "one", "two", port_1_b_m=[half, 0.0, 0.0], port_2_b_m=[-half, 0.0, 0.0],
                                   release_at_s=JOINED["release_s"], frequency_hz=1.0, damping_ratio=0.7)]
    made.validate()
    result, theirs = fly(made), reference("pinocchio_joined")["results"]
    rows = np.array(theirs["rows"])
    for name in ("one", "two"):
        when, sigma = series(result, f"{name}.attitude_sigma_BN")
        off = max(turn_deg(from_mrp(sigma[np.argmin(np.abs(when - r[0]))]), rotation(r[1:5])) for r in rows)
        agrees("DOC-01 docked pair", "attitude until the release", off, 0.05, "deg")
    # After it each flies by itself: the way between them grows with the speeds that they had.
    when, first = series(result, "one.position_N")
    _w, second = series(result, "two.position_N")
    begin, end = (int(np.argmin(np.abs(when - t))) for t in (JOINED["release_s"], JOINED["release_s"] + 20.0))
    apart = (second[end] - first[end] - (second[begin] - first[begin])) / (when[end] - when[begin])
    speeds = np.array(theirs["speeds_m_s"])
    agrees("DOC-01 docked pair", "speed of the two from each other after the release", worst([apart], [speeds[1] - speeds[0]]), 5e-4, "m/s")


@pytest.mark.requires_basilisk
def test_a_cube_bounces_as_scipy_says():
    """CON-01."""
    from spacemissionstudio.engine import contact
    from spacemissionstudio.schema.contact import ContactStudyConfig
    from spacemissionstudio.schema.model import ModelPartConfig, SpacecraftModelConfig

    edge, mass = BOUNCE["edge_m"], BOUNCE["mass_kg"]
    made = scenario(**{"sat.dry_mass_kg": mass, "sat.inertia_kg_m2": [float(x) for x in (np.eye(3) * mass * edge ** 2 / 6.0).ravel()],
                       "sat.model": SpacecraftModelConfig(parts=[ModelPartConfig(
                           name="bus", shape="box", mass_kg=mass, dimensions_m=dict.fromkeys("xyz", edge))])})
    study = ContactStudyConfig("fall", spacecraft="sat-1", gravity_m_s2=BOUNCE["gravity_m_s2"], distance_m=BOUNCE["fall_m"],
                               closing_speed_m_s=BOUNCE["down_m_s"], stiffness_n_m=BOUNCE["stiffness_n_m"],
                               restitution=BOUNCE["restitution"], duration_s=BOUNCE["seconds"])
    flown = contact.simulate(contact.set_up(study, made))
    rows = np.array(reference("scipy_bounce")["results"]["rows"])
    # Basilisk's step gives the restitution back within about half a per cent, so later bounces come some milliseconds apart.
    agrees("CON-01 contact", f"height over three seconds with {flown.touches} touches",
           worst(np.interp(rows[:, 0], flown.t_s, flown.gap_m), rows[:, 1]), 4e-3, "m")


def test_a_power_schedule_warms_a_box_as_in_ngspice():
    """THM-07."""
    from spacemissionstudio.schema.thermal import ThermalProfileConfig
    from spacemissionstudio.thermal import schedules, solver
    from test_external_thermal import box, craft

    from spacemissionstudio.schema import thermal as schema
    from spacemissionstudio.thermal import geometry, network

    profile = ThermalProfileConfig("table", table=[list(r) for r in SCHEDULE["table"]], repeat_s=SCHEDULE["repeat_s"])
    thermal = schema.ThermalConfig(
        nodes=[schema.ThermalNodeConfig("box", ["box"], capacitance_j_k=SCHEDULE["capacity_j_k"])],
        faces=[schema.ThermalFaceConfig("box", absorptance=0.5, emissivity=SCHEDULE["emissivity"])],
        dissipations=[schema.ThermalDissipationConfig("unit", "box", SCHEDULE["power_w"], profile=profile)])
    sat = craft(thermal, box("box", [SCHEDULE["edge_m"]] * 3))
    shape = geometry.build(sat.model)
    net = network.build(sat, thermal, shape)
    times = np.arange(0.0, SCHEDULE["seconds"] + 1.0, 10.0)
    dark = np.zeros((len(times), len(shape.facets)))
    heat = solver.loads(net, times, dark, dark, dark)
    heat.internal_w = schedules.scheduled_loads(net, "sat", None, times, np.zeros(len(times)))[0]
    flown = solver.integrate(net, heat, times, np.full(1, SCHEDULE["start_k"]))
    rows = np.array(reference("ngspice_schedule")["results"]["rows"])
    agrees("THM-07", "temperature with a schedule of the power",
           worst(flown.temperature_k[np.searchsorted(flown.time_s, rows[:, 0]), 0], rows[:, 1]), 0.1, "K")
