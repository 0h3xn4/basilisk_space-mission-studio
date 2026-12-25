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
"""Solving for values that meet goals (UXR-S6, decisions TG-1 to TG-8):
the method, the goal quantities, the ``solve`` section, the solver on
real runs (GMAT's Hohmann transfer sample and a Lambert transfer) and the
``solve`` command."""

import json
import math

import numpy as np
import pytest

from spacemissionstudio import cli
from spacemissionstudio.engine import command_outcomes, solve, sweep_values
from spacemissionstudio.schema import GravityConfig, OrbitIC, Scenario, SpacecraftConfig
from spacemissionstudio.schema.command import Command
from spacemissionstudio.schema.migrations import migrate
from spacemissionstudio.schema.scenario import ScenarioValidationError, SimSettings, load_scenario
from spacemissionstudio.schema.solve import (GOAL_QUANTITY_NAMES, SOLVABLE_VALUES, SolveConfig, SolveGoalConfig,
                                             SolveVariableConfig)
from spacemissionstudio.schema.sweep import SWEEPABLE_VALUES

MU_EARTH = 398600.4418e9  # [m^3/s^2] a round value for the hand-made states


# -- the method ---------------------------------------------------------------------------------------------------

def _evaluator(function, flown):
    """``engine.solve.newton``'s evaluate for a plain function of x, keeping
    each point flown in ``flown``."""
    def evaluate(points, kinds):
        out = []
        for x, kind in zip(points, kinds):
            flown.append((kind, np.array(x)))
            value = function(np.array(x))
            out.append((None, "it failed") if value is None else (np.asarray(value, float), ""))
        return out
    return evaluate


def test_the_method_meets_two_goals_of_two_variables_measuring_once():
    """Himmelblau's two equations from (1, 1) to the root (3, 2): the misses
    fall within tolerance, and Broyden's rule keeps it to one measurement
    (two forward-difference runs) when every step is taken."""
    def misses(x):
        return np.array([x[0] ** 2 + x[1] - 11.0, x[0] + x[1] ** 2 - 7.0]) / 1e-6

    flown = []
    status, _reason, x, steps = solve.newton(_evaluator(misses, flown), [1.0, 1.0], [-10, -10], [10, 10],
                                             [1e-7, 1e-7], [math.inf, math.inf], 50)
    assert status == solve.MET
    assert x == pytest.approx([3.0, 2.0], abs=1e-6)
    assert steps < 20
    measured = [kind for kind, _ in flown if kind == "measure"]
    assert len(measured) % 2 == 0 and len(measured) <= 6


def test_a_step_is_cut_to_each_variables_max_step_keeping_its_direction():
    """A linear goal 100 units away with a max step of 1: every step moves
    the variable by at most 1."""
    flown = []
    status, _reason, x, _steps = solve.newton(_evaluator(lambda x: np.array([(x[0] - 100.0) / 0.01]), flown),
                                              [0.0], [-1e3], [1e3], [1e-3], [1.0], 200)
    assert status == solve.MET and x[0] == pytest.approx(100.0, abs=0.01)
    steps = [point[0] for kind, point in flown if kind in ("start", "step")]
    assert max(abs(b - a) for a, b in zip(steps, steps[1:])) <= 1.0 + 1e-12


def test_a_variable_held_at_its_limit_stops_the_solve_and_says_so():
    """The goal needs x = 5 but x may go to 2 at most: not met, and the
    reason names the limit."""
    status, reason, x, _steps = solve.newton(_evaluator(lambda x: np.array([(x[0] - 5.0) / 0.01]), []),
                                             [0.0], [0.0], [2.0], [1e-4], [math.inf], 20)
    assert status == solve.NOT_MET and x[0] == pytest.approx(2.0)
    assert "limit" in reason


def test_a_goal_that_no_variable_moves_is_named_as_such():
    """A miss that no variable changes stops the solve with that reason."""
    flown = []
    status, reason, _x, _steps = solve.newton(_evaluator(lambda x: np.array([3.0]), flown), [1.0], [-5], [5],
                                              [1e-3], [math.inf], 10)
    assert status == solve.NOT_MET and "no variable changes a goal" in reason


def test_starting_values_that_do_not_fly_stop_the_solve_with_the_runs_reason():
    """A start run that fails ends the solve at once, with the run's own reason."""
    status, reason, _x, steps = solve.newton(_evaluator(lambda x: None, []), [1.0], [-5], [5], [1e-3],
                                             [math.inf], 10)
    assert status == solve.NOT_MET and steps == 0
    assert reason == "the starting values do not fly: it failed"


def test_more_goals_than_variables_take_the_least_squares_step_and_stop_when_none_helps():
    """Two goals x = 1 and x = 3 of one variable: the best is x = 2, which
    meets neither, so the solve ends not met near 2."""
    status, _reason, x, _steps = solve.newton(
        _evaluator(lambda x: np.array([(x[0] - 1.0) / 0.1, (x[0] - 3.0) / 0.1]), []),
        [0.0], [-10], [10], [1e-4], [math.inf], 30)
    assert status == solve.NOT_MET
    assert x[0] == pytest.approx(2.0, abs=1e-3)


# -- the goal quantities ------------------------------------------------------------------------------------------

def _state(a_m, e, inc, raan, argp, nu, mu=MU_EARTH):
    """Position and velocity of an orbit given by its elements (radians)."""
    p = a_m * (1 - e ** 2)
    r_pf = p / (1 + e * math.cos(nu)) * np.array([math.cos(nu), math.sin(nu), 0.0])
    v_pf = math.sqrt(mu / p) * np.array([-math.sin(nu), e + math.cos(nu), 0.0])

    def rot(axis, angle):
        c, s = math.cos(angle), math.sin(angle)
        if axis == 3:
            return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])

    q = rot(3, raan) @ rot(1, inc) @ rot(3, argp)
    return q @ r_pf, q @ v_pf


def test_the_goal_quantities_of_a_state_are_its_elements_and_geometry():
    """Each goal quantity of a state made from known elements is that
    element, or its distance, speed or position."""
    a, e = 7200e3, 0.05
    r, v = _state(a, e, math.radians(28.5), math.radians(40.0), math.radians(60.0), math.radians(110.0))
    radius = 6378.1366e3
    value = {name: command_outcomes.quantity(name, r, v, MU_EARTH, radius) for name in GOAL_QUANTITY_NAMES}
    assert value["semi_major_axis_km"] == pytest.approx(7200.0, rel=1e-12)
    assert value["eccentricity"] == pytest.approx(0.05, rel=1e-10)
    assert value["inclination_deg"] == pytest.approx(28.5, abs=1e-10)
    assert value["raan_deg"] == pytest.approx(40.0, abs=1e-10)
    assert value["arg_periapsis_deg"] == pytest.approx(60.0, abs=1e-9)
    assert value["true_anomaly_deg"] == pytest.approx(110.0, abs=1e-9)
    assert value["radius_km"] == pytest.approx(np.linalg.norm(r) / 1e3)
    assert value["altitude_km"] == pytest.approx(np.linalg.norm(r) / 1e3 - 6378.1366)
    assert value["speed_km_s"] == pytest.approx(np.linalg.norm(v) / 1e3)
    assert [value[f"position_{c}_km"] for c in "xyz"] == pytest.approx(list(r / 1e3))
    assert value["periapsis_altitude_km"] == pytest.approx(7200.0 * 0.95 - 6378.1366)
    assert value["apoapsis_altitude_km"] == pytest.approx(7200.0 * 1.05 - 6378.1366)


def test_a_circular_equatorial_orbit_counts_its_angles_from_x():
    """With no node and no periapsis, the RAAN and the argument of periapsis
    are 0 and the anomaly counts from x."""
    r, v = _state(7000e3, 0.0, 0.0, 0.0, 0.0, math.radians(75.0))
    el = command_outcomes.elements(r, v, MU_EARTH)
    assert el["raan"] == 0.0 and el["argp"] == 0.0
    assert math.degrees(el["nu"]) == pytest.approx(75.0, abs=1e-9)


def test_an_angle_misses_its_target_the_short_way_round():
    """An angle's miss wraps to -180..180 deg; a distance's does not."""
    assert command_outcomes.difference("raan_deg", 359.0, 1.0) == pytest.approx(-2.0)
    assert command_outcomes.difference("true_anomaly_deg", 1.0, 359.0) == pytest.approx(2.0)
    assert command_outcomes.difference("radius_km", 359.0, 1.0) == pytest.approx(358.0)


def test_the_schema_and_the_engine_name_the_same_goal_quantities():
    """The schema's list of quantities (no numpy) and the engine's table hold
    the same names in the same order."""
    assert tuple(command_outcomes.GOAL_QUANTITIES) == GOAL_QUANTITY_NAMES


# -- the section --------------------------------------------------------------------------------------------------

def _scenario(variables=(), goals=(), **settings) -> Scenario:
    """A two-body 500 km orbit with a labelled burn and coast."""
    sc = SpacecraftConfig(
        name="sat-1", dry_mass_kg=100.0,
        orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6878.1366, eccentricity=0.001,
                      inclination_deg=51.6, raan_deg=10.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0))
    scenario = Scenario(
        name="solve test", epoch_utc="2030-01-01T00:00:00", simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=0), spacecraft=[sc],
        sim_settings=SimSettings(duration_days=0.05, dynamics_task_rate_s=10.0),
        mission_sequence=[Command("maneuver", label="burn", params={"spacecraft": "sat-1",
                                                                     "delta_v_m_s": [5.0, 0.0, 0.0],
                                                                     "frame": "vnb"}),
                          Command("propagate", label="coast", params={"stop_condition": "event",
                                                                       "event_kind": "apoapsis",
                                                                       "spacecraft": "sat-1"})])
    if variables or goals:
        scenario.solve = SolveConfig(variables=list(variables), goals=list(goals), **settings)
    return scenario


def _raise_apoapsis(target_km=6978.1366 + 20.0, tolerance=0.01, **variable):
    return _scenario([SolveVariableConfig("maneuver.delta_v_x_m_s", "burn", **variable)],
                     [SolveGoalConfig("coast", "sat-1", "radius_km", target_km, tolerance)])


def test_a_solve_section_saves_compact_and_loads_the_same(tmp_path):
    """A section saves only what is set, reads back equal, and a scenario without one saves no solve key."""
    scenario = _raise_apoapsis(max_step=5.0)
    scenario.validate()
    path = tmp_path / "s.json"
    scenario.save(path)
    saved = json.loads(path.read_text())["solve"]
    assert saved == {"variables": [{"value": "maneuver.delta_v_x_m_s", "target": "burn", "max_step": 5.0}],
                     "goals": [{"command": "coast", "spacecraft": "sat-1", "quantity": "radius_km",
                                "target": pytest.approx(6998.1366), "tolerance": 0.01}]}
    loaded = load_scenario(path)
    assert loaded.solve == scenario.solve
    without = _scenario()
    without.save(tmp_path / "plain.json")
    assert "solve" not in json.loads((tmp_path / "plain.json").read_text())


@pytest.mark.parametrize("change, message", [
    (lambda s: setattr(s.solve.variables[0], "value", "power.panel_area_m2"), "must be one of"),
    (lambda s: setattr(s.solve.variables[0], "value", "environment.density_scale"), "must be one of"),
    (lambda s: setattr(s.solve.variables[0], "target", "nothing"), "is not the label"),
    (lambda s: setattr(s.solve.variables[0], "max_step", 0.0), "max_step must be > 0"),
    (lambda s: setattr(s.solve.variables[0], "perturbation", -1.0), "perturbation must be > 0"),
    (lambda s: (setattr(s.solve.variables[0], "minimum", 10.0), setattr(s.solve.variables[0], "maximum", 5.0)),
     "minimum must be less than maximum"),
    (lambda s: setattr(s.solve.variables[0], "minimum", -1.0e6), "outside"),
    (lambda s: s.solve.variables.append(SolveVariableConfig("maneuver.delta_v_x_m_s", "burn")), "varied twice"),
    (lambda s: setattr(s.solve.goals[0], "command", "nowhere"), "is not the label"),
    (lambda s: setattr(s.solve.goals[0], "spacecraft", "sat-9"), "is not one of"),
    (lambda s: setattr(s.solve.goals[0], "quantity", "mass_kg"), "must be one of"),
    (lambda s: setattr(s.solve.goals[0], "tolerance", 0.0), "tolerance must be a number > 0"),
    (lambda s: s.solve.goals.append(SolveGoalConfig("coast", "sat-1", "radius_km", 1.0, 1.0)), "a goal twice"),
    (lambda s: setattr(s.solve, "goals", []), "give at least one goal"),
    (lambda s: setattr(s.solve, "max_iterations", 0), "max_iterations"),
])
def test_a_solve_section_that_cannot_be_solved_is_refused_with_the_reason(change, message):
    """Each malformed section fails validation with a message that names the problem."""
    scenario = _raise_apoapsis()
    change(scenario)
    with pytest.raises(ScenarioValidationError, match=message):
        scenario.validate()


def test_the_solvable_values_move_a_spacecraft_and_can_be_written_back():
    """The solvable values are sweep values that move a spacecraft; power,
    links, stations, run length and step and the density scale are left
    out."""
    assert set(SOLVABLE_VALUES) <= set(SWEEPABLE_VALUES)
    for left_out in ("power.panel_area_m2", "rf_link.tx_power_w", "ground_station.min_elevation_deg",
                     "run.duration_days", "run.dynamics_step_s", "environment.density_scale"):
        assert left_out not in SOLVABLE_VALUES
    assert "maneuver.delta_v_x_m_s" in SOLVABLE_VALUES and "orbit.altitude_km" in SOLVABLE_VALUES


def test_a_renamed_spacecraft_or_command_is_followed_by_the_solve():
    """``schema.solve.rename`` takes the variables' targets and the goals' commands and spacecraft along."""
    from spacemissionstudio.schema import solve as solve_schema

    section = _raise_apoapsis().solve
    solve_schema.rename(section, "command", "burn", "TOI")
    solve_schema.rename(section, "command", "coast", "arrive")
    solve_schema.rename(section, "spacecraft", "sat-1", "probe")
    assert section.variables[0].target == "TOI"
    assert (section.goals[0].command, section.goals[0].spacecraft) == ("arrive", "probe")


def test_a_version_18_file_reads_as_19_unchanged():
    """The 18 -> 19 step sets the version and adds no solve section."""
    data = {"schema_version": 18, "name": "x"}
    migrated = migrate(dict(data))
    assert migrated["schema_version"] >= 19 and "solve" not in migrated


def test_reading_a_value_gives_what_writing_it_wrote():
    """For each solvable value of the test scenario: write a number, read it back."""
    scenario = _scenario()
    scenario.spacecraft[0].drag_coeff = 2.2
    for value, target in [("orbit.altitude_km", "sat-1"), ("orbit.eccentricity", "sat-1"),
                          ("orbit.inclination_deg", "sat-1"), ("orbit.raan_deg", "sat-1"),
                          ("orbit.arg_periapsis_deg", "sat-1"), ("orbit.anomaly_deg", "sat-1"),
                          ("orbit.semi_major_axis_km", "sat-1"), ("spacecraft.dry_mass_kg", "sat-1"),
                          ("spacecraft.drag_coeff", "sat-1"), ("maneuver.delta_v_x_m_s", "burn"),
                          ("maneuver.delta_v_y_m_s", "burn"), ("maneuver.delta_v_z_m_s", "burn")]:
        sweep_values.write(scenario, value, target, 0.0123 + SWEEPABLE_VALUES[value].minimum, {})
        assert sweep_values.read(scenario, value, target) == pytest.approx(0.0123 + SWEEPABLE_VALUES[value].minimum)
    assert sweep_values.read(scenario, "run.epoch_shift_days", None) == 0.0


def test_applying_solved_values_writes_them_into_a_copy_and_keeps_the_solve():
    """``engine.solve.applied`` writes the values into a copy and leaves the scenario as it was."""
    scenario = _raise_apoapsis()
    applied = solve.applied(scenario, {"maneuver.delta_v_x_m_s@burn": 5.75})
    assert applied.mission_sequence[0].params["delta_v_m_s"] == [5.75, 0.0, 0.0]
    assert scenario.mission_sequence[0].params["delta_v_m_s"] == [5.0, 0.0, 0.0]
    assert applied.solve == scenario.solve


# -- on real runs -------------------------------------------------------------------------------------------------

@pytest.mark.requires_basilisk
def test_a_labelled_command_keeps_the_exact_state_it_left():
    """The state after the burn is the start state plus the burn, and the
    state after the coast is at apoapsis (radial speed about 0)."""
    from spacemissionstudio.engine.mission_engine import MissionEngine

    scenario = _scenario()
    _result, summary = MissionEngine(scenario).run()
    assert set(summary.command_states) == {"burn", "coast"}
    coast = summary.command_states["coast"]
    r, v = coast.position_m["sat-1"], coast.velocity_m_s["sat-1"]
    assert abs(float(np.dot(r, v))) / (np.linalg.norm(r) * np.linalg.norm(v)) < 2e-3
    assert summary.command_states["burn"].t_s == 0.0 and coast.t_s > 2000.0


@pytest.mark.requires_basilisk
def test_the_solver_raises_an_apoapsis_by_a_burn():
    """One burn, one goal: the apoapsis 20 km higher; a two-body Hohmann
    half gives about 5.6 m/s."""
    result = solve.solve(_raise_apoapsis(tolerance=0.01))
    assert result.status == solve.MET, result.reason
    assert abs(result.achieved["radius_km@sat-1@coast"] - 6998.1366) <= 0.01
    from spacemissionstudio.engine.orbit_conversion import central_body_mu

    mu = central_body_mu("earth")
    a, r1, r2 = 6878.1366e3, 6878.1366e3 * (1 - 0.001), 6998.1366e3  # [m] the burn is at perigee
    expected = math.sqrt(mu * (2 / r1 - 2 / (r1 + r2))) - math.sqrt(mu * (2 / r1 - 1 / a))  # [m/s]
    assert result.values["maneuver.delta_v_x_m_s@burn"] == pytest.approx(expected, abs=0.05)
    assert result.tries[0].kind == "start" and len(result.tries) < 12


def _gmat_hohmann(toi=500.0, goi=500.0, tolerance_km=0.1, tolerance_ecc=1e-3) -> Scenario:
    """GMAT's sample application/samples/Ex_HohmannTransfer.script (GMAT
    fork): GMAT's default spacecraft (EarthMJ2000Eq r = [7100, 0, 1300] km,
    v = [0, 7.35, 1] km/s) to perigee, then TOI and GOI along the velocity
    (VNB) so that the apogee radius is 42165 km and the orbit after GOI is
    circular. Its vary and achieve settings, in m/s: start 500, perturbation
    0.1, limits 0 to 3141.59, max step 200; GMAT's tolerances are 0.1 km and
    0.1 in eccentricity, this one asks 1e-3 in eccentricity. Point-mass
    Earth, as GMAT's default force model."""
    sc = SpacecraftConfig(name="DefaultSC", dry_mass_kg=850.0,
                          orbit=OrbitIC(type="cartesian", position_km=[7100.0, 0.0, 1300.0],
                                        velocity_km_s=[0.0, 7.35, 1.0]))
    sequence = [
        Command("propagate", label="Prop to Perigee", params={"stop_condition": "event", "event_kind": "periapsis",
                                                             "spacecraft": "DefaultSC"}),
        Command("maneuver", label="Apply TOI", params={"spacecraft": "DefaultSC", "delta_v_m_s": [toi, 0.0, 0.0],
                                                       "frame": "vnb"}),
        Command("propagate", label="Prop to Apogee", params={"stop_condition": "event", "event_kind": "apoapsis",
                                                            "spacecraft": "DefaultSC"}),
        Command("maneuver", label="Apply GOI", params={"spacecraft": "DefaultSC", "delta_v_m_s": [goi, 0.0, 0.0],
                                                       "frame": "vnb"}),
    ]
    vary = {"perturbation": 0.1, "minimum": 0.0, "maximum": 3141.59, "max_step": 200.0}
    return Scenario(
        name="GMAT Hohmann transfer", epoch_utc="2000-01-01T11:59:28", simulation_mode="orbit_only",
        gravity=GravityConfig(central_body="earth", central_body_degree=0), spacecraft=[sc],
        sim_settings=SimSettings(duration_days=1.0, dynamics_task_rate_s=5.0, integrator="rkf78"),
        mission_sequence=sequence,
        solve=SolveConfig(
            variables=[SolveVariableConfig("maneuver.delta_v_x_m_s", "Apply TOI", **vary),
                       SolveVariableConfig("maneuver.delta_v_x_m_s", "Apply GOI", **vary)],
            goals=[SolveGoalConfig("Prop to Apogee", "DefaultSC", "radius_km", 42165.0, tolerance_km),
                   SolveGoalConfig("Apply GOI", "DefaultSC", "eccentricity", 0.0, tolerance_ecc)],
            thread_count=2))


def _hohmann_by_hand(mu):
    """TOI and GOI [m/s] of a Hohmann transfer from the perigee of GMAT's
    default orbit to a circle of 42165 km, two-body."""
    r = np.array([7100e3, 0.0, 1300e3])
    v = np.array([0.0, 7350.0, 1000.0])
    el = command_outcomes.elements(r, v, mu)
    rp, r2 = el["a"] * (1 - el["e"]), 42165e3
    v_perigee = math.sqrt(mu * (2 / rp - 1 / el["a"]))
    transfer = (rp + r2) / 2
    toi = math.sqrt(mu * (2 / rp - 1 / transfer)) - v_perigee
    goi = math.sqrt(mu / r2) - math.sqrt(mu * (2 / r2 - 1 / transfer))
    return toi, goi


@pytest.mark.requires_basilisk
def test_gmats_hohmann_transfer_sample_is_solved_to_the_hohmann_burns():
    """The solve meets both goals and its burns are the two-body Hohmann
    burns from the perigee (about 2240.7 and 1432.4 m/s; GMAT's Earth has
    the same gravitational parameter): TOI within 0.05 m/s and GOI within
    0.5 m/s, which the eccentricity tolerance of 1e-3 (about 3 m/s) allows.
    Seen: 1.5e-4 and 1.5e-3 m/s off. What is left comes from the event
    stops' 5 s grid: the burns fire up to a step past perigee and apogee."""
    from spacemissionstudio.engine.orbit_conversion import central_body_mu

    result = solve.solve(_gmat_hohmann())
    assert result.status == solve.MET, result.reason
    toi, goi = _hohmann_by_hand(central_body_mu("earth"))
    assert result.values["maneuver.delta_v_x_m_s@Apply TOI"] == pytest.approx(toi, abs=0.05)
    assert result.values["maneuver.delta_v_x_m_s@Apply GOI"] == pytest.approx(goi, abs=0.5)
    assert abs(result.achieved["radius_km@DefaultSC@Prop to Apogee"] - 42165.0) <= 0.1
    assert result.achieved["eccentricity@DefaultSC@Apply GOI"] <= 1e-3
    # GMAT's max step of 200 m/s: from 500 m/s, TOI needs at least 9 steps.
    assert result.iterations >= 9


def _lambert_scenario(sequence) -> Scenario:
    sc = SpacecraftConfig(name="sat-1", dry_mass_kg=100.0,
                          orbit=OrbitIC(type="classical_elements", semi_major_axis_km=6878.1366, eccentricity=0.01,
                                        inclination_deg=30.0, raan_deg=20.0, arg_periapsis_deg=10.0,
                                        true_anomaly_deg=0.0))
    return Scenario(name="Lambert check", epoch_utc="2030-01-01T00:00:00", simulation_mode="orbit_only",
                    gravity=GravityConfig(central_body="earth", central_body_degree=0), spacecraft=[sc],
                    sim_settings=SimSettings(duration_days=0.1, dynamics_task_rate_s=10.0, integrator="rkf78"),
                    mission_sequence=sequence)


@pytest.mark.requires_basilisk
def test_a_solved_burn_to_a_place_and_time_is_the_lambert_transfers_burn():
    """Three components of an inertial burn, three goals (the position
    2400 s later): the solve finds the burn that made the target (from a
    known burn), and the app's lambert_transfer command (Basilisk's
    lambertSolver) gives the same burn for the same place and time."""
    from spacemissionstudio.engine.mission_engine import MissionEngine

    known = [35.0, -20.0, 15.0]  # [m/s]
    coast = Command("propagate", label="coast", params={"duration_days": 600.0 / 86400.0})
    flown = _lambert_scenario([coast, Command("maneuver", label="burn", params={"spacecraft": "sat-1",
                                                                                "delta_v_m_s": known,
                                                                                "frame": "inertial"}),
                               Command("propagate", label="arrive", params={"duration_days": 2400.0 / 86400.0})])
    _result, summary = MissionEngine(flown).run()
    target_m = summary.command_states["arrive"].position_m["sat-1"]

    scenario = _lambert_scenario([coast, Command("maneuver", label="burn", params={"spacecraft": "sat-1",
                                                                                   "delta_v_m_s": [0.0, 0.0, 0.0],
                                                                                   "frame": "inertial"}),
                                  Command("propagate", label="arrive",
                                          params={"duration_days": 2400.0 / 86400.0})])
    scenario.solve = SolveConfig(
        variables=[SolveVariableConfig(f"maneuver.delta_v_{c}_m_s", "burn") for c in "xyz"],
        goals=[SolveGoalConfig("arrive", "sat-1", f"position_{c}_km", float(target_m[k]) / 1e3, 1e-4)
               for k, c in enumerate("xyz")], thread_count=3)
    result = solve.solve(scenario)
    assert result.status == solve.MET, result.reason
    solved = [result.values[f"maneuver.delta_v_{c}_m_s@burn"] for c in "xyz"]
    assert solved == pytest.approx(known, abs=1e-3)

    lambert = _lambert_scenario([coast, Command("lambert_transfer", label="burn", params={
        "spacecraft": "sat-1", "target_position_m": [float(v) for v in target_m], "time_of_flight_s": 2400.0,
        "max_distance_target_m": 500.0, "min_orbit_radius_m": 6378000.0})])
    _result, summary = MissionEngine(lambert).run()
    applied = summary.command_states["burn"].velocity_m_s["sat-1"] - summary.command_states["coast"].velocity_m_s["sat-1"]
    assert list(applied) == pytest.approx(solved, abs=0.05)


# -- the command --------------------------------------------------------------------------------------------------

def test_the_solve_command_refuses_a_scenario_without_a_solve_section(tmp_path, capsys):
    """``solve`` on a scenario without the section exits 1 and says what to add."""
    path = tmp_path / "plain.json"
    _scenario().save(path)
    assert cli.main(["solve", str(path)]) == 1
    assert "has no solve section" in capsys.readouterr().err


@pytest.mark.requires_basilisk
def test_the_solve_command_prints_the_runs_applies_the_values_and_writes_the_json(tmp_path, capsys):
    """``solve --apply --json`` prints each run, writes the solved scenario
    and the record, and leaves the given file alone."""
    path = tmp_path / "raise.json"
    _raise_apoapsis().save(path)
    applied, record = tmp_path / "solved.json", tmp_path / "solve.json"
    assert cli.main(["solve", str(path), "--apply", str(applied), "--json", str(record)]) == 0
    printed = capsys.readouterr().out
    assert "run 1 (start)" in printed and "Met: every goal is met" in printed
    kept = json.loads(record.read_text())
    assert kept["format"] == "spacemissionstudio-solve" and kept["status"] == "met"
    assert kept["scenario_file"] == "raise.json" and kept["scenario_file_sha256"] and len(kept["runs"]) >= 3
    solved = kept["values"]["maneuver.delta_v_x_m_s@burn"]
    assert load_scenario(applied).mission_sequence[0].params["delta_v_m_s"][0] == pytest.approx(solved)
    assert load_scenario(path).mission_sequence[0].params["delta_v_m_s"][0] == 5.0  # the file itself: unchanged


@pytest.mark.requires_basilisk
def test_the_solve_command_exits_5_and_applies_nothing_when_the_goals_are_not_met(tmp_path, capsys):
    """An apoapsis the burn may not reach: its maximum of 1 m/s holds it."""
    path = tmp_path / "short.json"
    _raise_apoapsis(maximum=1.0).save(path)
    applied = tmp_path / "solved.json"
    assert cli.main(["solve", str(path), "--apply", str(applied)]) == 5
    printed = capsys.readouterr()
    assert "Not met:" in printed.out and "limit" in printed.out
    assert "Not applied" in printed.err and not applied.exists()
