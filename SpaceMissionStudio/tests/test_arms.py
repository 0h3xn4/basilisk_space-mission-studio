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

"""Schema 39 (decisions MB-1 to MB-8): arms and booms, chains of hinged or
sliding segments. The schema's refusals, round trip and migration, the
motor's spring and the segments' share of the mass and inertia without
Basilisk; with Basilisk, the reaction on the body against hand
calculations, the momentum of a moving arm and boom, and a run."""

import copy
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.engine import arms, joint_loads, solar_arrays
from spacemissionstudio.engine.scenario_checks import scenario_warnings
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.arms import chains, move_duration
from spacemissionstudio.schema.scenario import (HingedSegmentConfig, ScenarioValidationError, SlidingSegmentConfig,
                                                parse_scenario_text, scenario_text)

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_NO_INERTIA = [0.0] * 9  # [kg*m^2] of a segment without mass


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _diagonal(x, y, z):
    return [x, 0.0, 0.0, 0.0, y, 0.0, 0.0, 0.0, z]


def _hinged(name="arm", **changes):
    values = dict(name=name, mass_kg=4.0, joint_position_b_m=[0.5, 0.0, 0.0], joint_axis_b=[0.0, 0.0, 1.0],
                  center_of_mass_b_m=[1.0, 0.0, 0.0], inertia_kg_m2=_diagonal(0.02, 0.4, 0.4),
                  moves=[[10.0, 30.0]])
    values.update(changes)
    return HingedSegmentConfig(**values)


def _sliding(name="mast", **changes):
    values = dict(name=name, mass_kg=2.0, joint_axis_b=[-1.0, 0.0, 0.0], center_of_mass_b_m=[-0.5, 0.0, 0.0],
                  inertia_kg_m2=_diagonal(0.01, 0.2, 0.2), moves=[[5.0, 0.8]])
    values.update(changes)
    return SlidingSegmentConfig(**values)


def _arm():
    """A shoulder that turns about two axes (a joint without mass, then the
    upper arm) and an elbow."""
    return [_hinged("shoulder", mass_kg=0.0, inertia_kg_m2=_NO_INERTIA, center_of_mass_b_m=[0.5, 0.0, 0.0],
                    initial_angle_deg=10.0, moves=[[10.0, 60.0]]),
            _hinged("upper", attached_to="shoulder", joint_axis_b=[0.0, 1.0, 0.0], moves=[[30.0, -40.0]]),
            _hinged("fore", attached_to="upper", mass_kg=2.0, joint_position_b_m=[1.5, 0.0, 0.0],
                    joint_axis_b=[0.0, 1.0, 0.0], center_of_mass_b_m=[2.0, 0.0, 0.0], initial_angle_deg=20.0,
                    moves=[[40.0, 45.5]])]


def _boom():
    return [_sliding("stage-1"), _sliding("stage-2", attached_to="stage-1", moves=[[30.0, 0.5]])]


def _scenario(hinged=(), sliding=()):
    scenario = _template("32")
    scenario.spacecraft[0].hinged_segments = list(hinged)
    scenario.spacecraft[0].sliding_segments = list(sliding)
    return scenario


# -- without Basilisk ---------------------------------------------------------------

def test_arms_round_trip_and_are_left_out_when_unset():
    """Arms and booms come back unchanged from the saved text, and a
    spacecraft without them saves no field of theirs."""
    assert "_segments" not in scenario_text(_template("32"))
    scenario = _scenario(_arm(), _boom())
    scenario.validate()
    again = parse_scenario_text(scenario_text(scenario), "test")
    assert again.spacecraft[0].hinged_segments == scenario.spacecraft[0].hinged_segments
    assert again.spacecraft[0].sliding_segments == scenario.spacecraft[0].sliding_segments


@pytest.mark.parametrize("version", [38, 39])
def test_the_steps_from_38_and_39_only_set_the_version(version):
    """The migrations to schema 39 and 40 change only the version number."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = version
    assert migrations.MIGRATIONS[version](copy.deepcopy(data)) == {**data, "schema_version": version + 1}


@pytest.mark.parametrize("hinged, sliding, match", [
    ([_hinged(mass_kg=-1.0)], [], "mass_kg"),
    ([_hinged(joint_axis_b=[0.0, 0.0, 0.0])], [], "joint_axis_b"),
    ([_hinged(joint_position_b_m=[0.0, 1.0])], [], "joint_position_b_m"),
    ([_hinged(inertia_kg_m2=_diagonal(0.1, 0.1, 0.5))], [], "not the inertia of a body"),
    ([_hinged(inertia_kg_m2=[1.0, 0.2, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0])], [], "symmetric"),
    ([_hinged(mass_kg=0.0, inertia_kg_m2=_NO_INERTIA)], [], "last of its chain"),
    ([_hinged(drive_frequency_hz=0.0)], [], "drive_frequency_hz"),
    ([_hinged(max_rate_deg_s=0.0)], [], "max_rate_deg_s"),
    ([_hinged(moves=[[-1.0, 5.0]])], [], "starts before the run"),
    ([_hinged(moves=[[0.0, 30.0], [20.0, 0.0]])], [], "the joint moves until 40 s"),
    ([_hinged(moves=[[0.0]])], [], "moves"),
    ([_hinged(attached_to="nothing")], [], "attached_to"),
    ([_hinged("a", attached_to="b"), _hinged("b", attached_to="a")], [], "circle"),
    ([_hinged("a"), _hinged("b", attached_to="a"), _hinged("c", attached_to="a")], [], "already carries"),
    ([_hinged("a")], [_sliding("b", attached_to="a")], "cannot be mixed"),
    ([_hinged("a")], [_sliding("a")], "unique"),
    ([], [_sliding(mass_kg=500.0)], "dry_mass_kg"),
    ([], [_sliding(max_speed_m_s=100.0)], "max_speed_m_s"),
    ([_hinged(drive="rope")], [], "drive must be one of motor, spring"),
    ([_hinged(drive="spring", moves=[[1.0, 30.0], [90.0, 0.0]])], [], "moves once"),
    ([_hinged(latch_frequency_hz=1.0, moves=[[1.0, 30.0], [90.0, 0.0]])], [], "moves once"),
    ([_hinged(latch_frequency_hz=-1.0)], [], "latch_frequency_hz"),
    ([_hinged(latch_damping_ratio=-0.1)], [], "latch_damping_ratio"),
    ([], [_sliding(cell_area_m2=-1.0)], "cell_area_m2"),
    ([], [_sliding(cell_normal_b=[0.0, 0.0, 0.0])], "cell_normal_b"),
    ([], [_sliding(cells_covered_until_move="yes")], "cells_covered_until_move"),
])
def test_bad_segments_are_refused(hinged, sliding, match):
    """Each bad segment is refused with a message that names the problem."""
    with pytest.raises(ScenarioValidationError, match=match):
        _scenario(hinged, sliding).validate()


def test_arms_need_attitude_dynamics_an_adaptive_integrator_and_one_simulation():
    """Segments are refused in an orbit-only run, with a fixed-step
    integrator and in a run that is split in parts."""
    scenario = _template("01")
    scenario.spacecraft[0].hinged_segments = [_hinged()]
    with pytest.raises(ScenarioValidationError, match="full_attitude"):
        scenario.validate()
    scenario = _scenario([_hinged()])
    scenario.sim_settings.integrator = "rk2"
    with pytest.raises(ScenarioValidationError, match="rkf78"):
        scenario.validate()
    scenario = _scenario([_hinged()])
    scenario.sim_settings.duration_days = 150.0
    with pytest.raises(ScenarioValidationError, match="100"):
        scenario.validate()


def test_chains_go_from_the_body_outward_in_any_order_of_the_list():
    """The order of the segments in the list does not matter to a chain."""
    shoulder, upper, fore = _arm()
    assert chains([fore, _hinged("other"), upper, shoulder]) == [[1], [3, 2, 0]]


def test_the_plan_speeds_up_keeps_its_rate_and_slows_down():
    """A long move reaches the largest rate; a short one turns round in
    its middle; times and angles by hand."""
    joint = _hinged(max_rate_deg_s=1.0, max_acceleration_deg_s2=0.1, moves=[[10.0, 30.0], [60.0, 27.5]])
    assert move_duration(30.0, 1.0, 0.1) == pytest.approx(40.0)  # 10 s up, 20 s at 1 deg/s, 10 s down
    assert move_duration(-2.5, 1.0, 0.1) == pytest.approx(10.0)  # 2 sqrt(2.5 / 0.1)
    assert [joint.commanded(t) for t in (0.0, 10.0, 20.0, 30.0, 50.0)] == pytest.approx([0.0, 0.0, 5.0, 15.0, 30.0])
    assert joint.commanded(65.0) == pytest.approx(28.75)  # half of the second move
    assert arms.bang_duration(joint, 30.0) == pytest.approx(10.0) and arms.bang_duration(joint, 2.5) == 0.0


def test_the_motors_spring_carries_all_that_the_joint_carries():
    """The spring and damper give the frequency and the damping ratio with
    the inertia of every segment further out, about the joint's axis."""
    chain = [_hinged("a", drive_frequency_hz=0.2, drive_damping_ratio=0.7),
             _hinged("b", attached_to="a", joint_position_b_m=[1.5, 0.0, 0.0], center_of_mass_b_m=[2.0, 0.0, 0.0])]
    carried = 0.4 + 4.0 * 0.5**2 + 0.4 + 4.0 * 1.5**2  # [kg*m^2] both segments about x = 0.5 m
    k, c = arms.spring_damper(chain, 0)
    assert math.sqrt(k / carried) / (2.0 * math.pi) == pytest.approx(0.2)
    assert c / (2.0 * math.sqrt(k * carried)) == pytest.approx(0.7)
    boom = _boom()
    assert arms.carried_inertia(boom, 0) == 4.0 and arms.carried_inertia(boom, 1) == 2.0  # [kg]


def test_the_segments_take_their_mass_from_the_body_and_add_their_inertia_where_they_start():
    """The body has the dry mass less the segments'; the flight software's
    inertia adds a segment turned to its start angle, by hand."""
    scenario = _scenario([_hinged(initial_angle_deg=90.0, moves=[])], [_sliding(initial_extension_m=0.5, moves=[])])
    sc = scenario.spacecraft[0]
    plain = _template("32").spacecraft[0]
    assert solar_arrays.hub_mass_kg(sc) == pytest.approx(solar_arrays.hub_mass_kg(plain) - 6.0)
    # The hinged segment points along +y from (0.5, 0, 0): center at (0.5, 0.5, 0). The mast's center: (-1, 0, 0).
    turned = np.diag([0.4, 0.02, 0.4]) + 4.0 * np.array([[0.25, -0.25, 0.0], [-0.25, 0.25, 0.0], [0.0, 0.0, 0.5]])
    mast = np.diag([0.01, 0.2, 0.2]) + 2.0 * np.diag([0.0, 1.0, 1.0])
    added = np.subtract(solar_arrays.fsw_inertia_kg_m2(sc), solar_arrays.fsw_inertia_kg_m2(plain))
    assert np.allclose(added.reshape(3, 3), turned + mast, atol=1e-12)


def test_the_checks_name_a_long_step_and_a_move_after_the_end():
    """A step that the run refuses, one that is long for the motor, and a
    move that the end of the run cuts off each give their finding."""
    def rules(scenario):
        return {w.rule_id for w in scenario_warnings(scenario) if getattr(w, "rule_id", "").startswith("arms.")}

    scenario = _scenario([_hinged()])
    assert rules(scenario) == set()
    scenario.spacecraft[0].hinged_segments[0].drive_frequency_hz = 0.3
    assert rules(scenario) == {"arms.coarse_step"}
    scenario.spacecraft[0].hinged_segments[0].drive_frequency_hz = 5.0
    assert rules(scenario) == {"arms.step_too_large"}
    scenario = _scenario([_hinged(moves=[[scenario.sim_settings.duration_days * 86400.0 - 10.0, 30.0]])])
    assert rules(scenario) == {"arms.late_move"}


def _wing():
    """A folded solar array of three panels, 1 m each, that open along +y on
    spring hinges and latch; the cells face +z when it is open."""
    names = ("inner", "middle", "outer")
    return [_hinged(name, attached_to=names[k - 1] if k else "", mass_kg=3.0, joint_position_b_m=[0.0, 0.4 + k, 0.4],
                    joint_axis_b=[1.0, 0.0, 0.0], center_of_mass_b_m=[0.0, 0.9 + k, 0.4],
                    inertia_kg_m2=_diagonal(0.25, 0.12, 0.37), initial_angle_deg=(-90.0, 180.0, -180.0)[k],
                    moves=[[20.0, 0.0]], drive="spring", drive_frequency_hz=0.02, latch_frequency_hz=0.3,
                    cell_area_m2=0.8, cells_covered_until_move=True)
            for k, name in enumerate(names)]


def test_a_released_spring_pulls_to_the_target_from_its_move_on():
    """A spring joint has no profile: its command is the start, then the target."""
    segment = _hinged(drive="spring", initial_angle_deg=-90.0, moves=[[10.0, 0.0]])
    assert [segment.commanded(t) for t in (0.0, 9.9, 10.0, 50.0)] == [-90.0, -90.0, 0.0, 0.0]
    assert segment.held_first and not segment.latches and not _hinged().held_first


def test_the_longest_step_counts_the_latches():
    """A latch that is stiffer than the motor shortens the step that a run
    takes."""
    slow, latching = (_scenario([_hinged(latch_frequency_hz=f)]).spacecraft[0] for f in (0.0, 1.0))
    longest = arms.longest_step(slow, 150.0)
    # 10 times the motor's frequency; the motor's damping, which the latch does not have, makes the motor's |s| larger.
    assert longest / 10.0 < arms.longest_step(latching, 150.0) < longest / 5.0


# -- with Basilisk ------------------------------------------------------------------

def _free_run(hinged, sliding, duration_s, hub_mass_kg, hub_inertia, step_s=0.5, rate=(0.0, 0.0, 0.0)):
    """The chains on a body in free space, without forces, each with the
    loads of its joints: ``(chains, the spacecraft's recorder)``."""
    pytest.importorskip("Basilisk")
    from Basilisk.simulation import spacecraft, svIntegrators
    from Basilisk.utilities import macros, SimulationBaseClass

    config = SimpleNamespace(name="sat", hinged_segments=hinged, sliding_segments=sliding)
    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("process")
    process.addTask(sim.CreateNewTask("task", macros.sec2nano(step_s)))
    body = spacecraft.Spacecraft()
    body.ModelTag = "sat"
    body.hub.mHub = hub_mass_kg
    body.hub.IHubPntBc_B = np.asarray(hub_inertia).tolist()
    body.hub.omega_BN_BInit = [[w] for w in rate]  # [rad/s]
    integrator = svIntegrators.svIntegratorRKF78(body)
    body.setIntegrator(integrator)
    sim.AddModelToTask("task", body, 10)
    built = arms.build(sim, "task", "sat", config, body, lambda message: message.recorder())
    for chain in built:
        chain.loads = joint_loads.build_loads(sim, "task", "sat", chain, body, [], 0.0)
    recorder = body.scStateOutMsg.recorder()
    sim.AddModelToTask("task", recorder)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(duration_s))
    sim.ExecuteSimulation()
    return built, recorder


def test_a_turning_joint_turns_the_body_the_other_way_by_the_ratio_of_the_inertias():
    """A segment that turns about its own center of mass, at the body's:
    with no momentum at the start the body turns back by
    J / (J + I) of the joint's angle."""
    segment = _hinged(joint_position_b_m=[0.0] * 3, center_of_mass_b_m=[0.0] * 3, inertia_kg_m2=_diagonal(4.0, 4.0, 5.0),
                      drive_damping_ratio=1.0, moves=[[10.0, 60.0]])
    built, recorder = _free_run([segment], [], 200.0, 100.0, np.diag([20.0, 20.0, 15.0]))
    joint = np.asarray(built[0].state_recorders[0].theta)[-1]
    assert math.degrees(joint) == pytest.approx(60.0, abs=1e-3)
    turned = 4.0 * math.atan(np.asarray(recorder.sigma_BN)[-1, 2])  # [rad] about z
    assert math.degrees(turned) == pytest.approx(-60.0 * 5.0 / 20.0, abs=1e-3)


def test_a_boom_moves_the_body_back_by_the_ratio_of_the_masses():
    """A mast that slides through the body's center of mass: the common
    center of mass stays, so the body moves by -m / (m + M) of it."""
    built, recorder = _free_run([], [_sliding(center_of_mass_b_m=[0.0] * 3)], 200.0, 98.0, np.diag([20.0, 20.0, 15.0]))
    assert np.asarray(built[0].state_recorders[0].rho)[-1] == pytest.approx(0.8, abs=1e-5)
    assert np.allclose(np.asarray(recorder.r_BN_N)[-1], [0.8 * 2.0 / 100.0, 0.0, 0.0], atol=1e-6)


def _parts(built, recorder, hub_mass, hub_inertia, at):
    """The mass, the place, the speed and the spin of the hub and of every
    segment at the record ``at``, inertial, from the recorded motion."""
    from Basilisk.utilities import RigidBodyKinematics

    to_inertial = RigidBodyKinematics.MRP2C(recorder.sigma_BN[at]).T
    omega = np.asarray(recorder.omega_BN_B[at])
    parts = [(hub_mass, np.zeros(3), np.zeros(3), hub_inertia @ omega)]
    small = 1.0e-6  # [s] of the numerical rates of the segments
    for chain in built:
        names, scale = (("theta", "thetaDot"), 180.0 / math.pi) if chain.kind == "hinged" else (("rho", "rhoDot"), 1.0)
        q, qd = ([float(np.asarray(getattr(r, name))[at]) * scale for r in chain.state_recorders] for name in names)
        now = arms.poses(chain.segments, q)
        later = arms.poses(chain.segments, [a + small * b for a, b in zip(q, qd)])
        for segment, (turn, shift), (turn_2, shift_2) in zip(chain.segments, now, later):
            center = np.asarray(segment.center_of_mass_b_m)
            place = turn @ center + shift
            speed = (turn_2 @ center + shift_2 - place) / small
            spin = (turn_2 - turn) / small @ turn.T
            relative = np.array([spin[2, 1] - spin[1, 2], spin[0, 2] - spin[2, 0], spin[1, 0] - spin[0, 1]]) / 2.0
            inertia = turn @ np.asarray(segment.inertia_kg_m2).reshape(3, 3) @ turn.T
            parts.append((segment.mass_kg, place, speed + np.cross(omega, place), inertia @ (omega + relative)))
    origin, along = np.asarray(recorder.r_BN_N[at]), np.asarray(recorder.v_BN_N[at])
    return [(m, origin + to_inertial @ r, along + to_inertial @ v, to_inertial @ h) for m, r, v, h in parts]


def _momentum(parts):
    """``(H, r)`` of :func:`_parts`: the angular momentum about their common
    center of mass and its place."""
    total = sum(part[0] for part in parts)
    middle = sum(part[0] * part[1] for part in parts) / total
    velocity = sum(part[0] * part[2] for part in parts) / total
    return sum(m * np.cross(r - middle, v - velocity) + h for m, r, v, h in parts), middle


def test_a_moving_arm_and_boom_keep_the_momentum_and_the_center_of_mass():
    """An arm with three joints and a boom with two move on a slowly
    turning body in free space. The angular momentum about the common
    center of mass, summed here part by part from the recorded motion,
    stays the same, and the center of mass keeps its place; every joint
    ends on its target and its profile is the plan."""
    hub_mass, hub_inertia = 150.0, np.diag([30.0, 40.0, 35.0])  # [kg], [kg*m^2]
    built, recorder = _free_run(_arm(), _boom(), 200.0, hub_mass, hub_inertia, rate=(0.01, 0.0, 0.0))
    times = np.asarray(recorder.times()) * 1.0e-9
    for chain in built:
        for k, segment in enumerate(chain.segments):
            position, command = (np.asarray(getattr(r[k], "theta" if chain.kind == "hinged" else "rho"))
                                 for r in (chain.state_recorders, chain.command_recorders))
            scale = 180.0 / math.pi if chain.kind == "hinged" else 1.0
            assert np.allclose(command * scale, [segment.commanded(t) for t in times], atol=1e-9), segment.name
            assert position[-1] * scale == pytest.approx(segment.moves[-1][1], abs=1e-2), segment.name

    start, middle = _momentum(_parts(built, recorder, hub_mass, hub_inertia, 0))
    for at in range(0, len(times), 20):
        now, place = _momentum(_parts(built, recorder, hub_mass, hub_inertia, at))
        assert np.linalg.norm(now - start) < 1e-6 * np.linalg.norm(start)
        assert np.linalg.norm(place - middle) < 1e-6  # [m]


def test_a_wing_that_opens_and_latches_keeps_the_momentum():
    """Three panels on spring hinges and a boom that latches, on a turning
    body in free space: each joint stays locked until its move, latches at
    its target, and stays there. The momentum and the common center of
    mass stay the same through the releases and the latches."""
    hub_mass, hub_inertia = 150.0, np.diag([30.0, 40.0, 35.0])  # [kg], [kg*m^2]
    mast = _sliding(latch_frequency_hz=0.3)
    built, recorder = _free_run(_wing(), [mast], 300.0, hub_mass, hub_inertia, step_s=0.25, rate=(0.01, 0.0, 0.005))
    times = np.asarray(recorder.times()) * 1.0e-9
    for chain in built:
        for index, segment in enumerate(chain.segments):
            hold = arms.series("sat", built)
            held, latched = next(s for s in hold if s.name.endswith(f".{segment.name}.hold")).data.T
            released = segment.moves[0][0]
            assert np.array_equal(held > 0.0, times < released), segment.name
            position = np.asarray(getattr(chain.state_recorders[index], "theta" if chain.kind == "hinged" else "rho"))
            scale = 180.0 / math.pi if chain.kind == "hinged" else 1.0
            assert np.allclose(position[times < released - 0.1] * scale, segment.start, atol=1e-12)
            assert latched[0] == 0.0 and latched[-1] == 1.0 and np.all(np.diff(latched) >= 0.0)
            assert position[-1] * scale == pytest.approx(segment.moves[0][1], abs=0.1), segment.name
    start, middle = _momentum(_parts(built, recorder, hub_mass, hub_inertia, 0))
    for at in range(0, len(times), 20):
        now, place = _momentum(_parts(built, recorder, hub_mass, hub_inertia, at))
        assert np.linalg.norm(now - start) < 1e-6 * np.linalg.norm(start)
        assert np.linalg.norm(place - middle) < 1e-6  # [m]


def test_a_latched_joint_rings_at_its_frequency_with_no_energy_from_the_latch():
    """A segment that turns about its own center of mass, at the body's,
    comes to its target with a rate and latches: it then swings with
    w = 2 pi f sqrt((J + I) / I), and no farther than rate / w."""
    j, body = 5.0, 15.0  # [kg*m^2]
    segment = _hinged(joint_position_b_m=[0.0] * 3, center_of_mass_b_m=[0.0] * 3, inertia_kg_m2=_diagonal(4.0, 4.0, j),
                      drive="spring", drive_frequency_hz=0.01, drive_damping_ratio=0.2, moves=[[10.0, 60.0]],
                      latch_frequency_hz=0.1, latch_damping_ratio=0.0)
    built, _recorder = _free_run([segment], [], 150.0, 100.0, np.diag([20.0, 20.0, body]), step_s=0.05)
    angle, rate = (np.asarray(getattr(built[0].state_recorders[0], name)) for name in ("theta", "thetaDot"))
    times = np.asarray(built[0].state_recorders[0].times()) * 1.0e-9
    first = int(np.argmax(arms._flags(built[0].hold_recorders[1], 0))) - 1  # the latch acts on the step that ends there
    assert first > 0 and rate[first] > 0.01  # [rad/s] it latches in motion
    w = 2.0 * math.pi * segment.latch_frequency_hz * math.sqrt((j + body) / body)
    after = angle[first + 1:] - angle[first]
    assert np.max(np.abs(after)) == pytest.approx(rate[first] / w, rel=0.01)
    turns = times[first + 1:][:-1][np.diff(np.signbit(rate[first + 1:])) != 0]  # [s] the ends of the swings
    assert np.mean(np.diff(turns)) == pytest.approx(math.pi / w, rel=0.01)


def test_the_cells_of_a_wing_make_power_once_it_opens_and_the_script_builds_the_same():
    """A run of template 32 with the folded wing: the cells make no power
    before the move, then what the Sun gives a panel at the segment's
    angle. Every series has a lineage, and the script's calls build the
    wing as the app does."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine import script_calls, script_export
    from spacemissionstudio.engine.lineage import lineage_of
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(_wing())
    scenario.sim_settings.duration_days = 150.0 / 86400.0
    scenario.sim_settings.dynamics_task_rate_s = 0.25
    scenario.sim_settings.record_interval_s = 0.0
    scenario.validate()
    result = SimulationService(scenario).run()
    name = scenario.spacecraft[0].name
    ours = {series for series in result.series if ".hinged." in series}
    assert ours == {series for series in expected_series_names(scenario) if ".hinged." in series}
    assert {lineage_of(series, scenario).model_tag for series in ours} == {
        f"{name}Hinged_inner", f"{name}HingedPlan_inner", f"{name}Hinged_inner_loads", *(f"{name}HingedCells_{s.name}" for s in _wing())}
    for segment in _wing():
        power = result.series[f"{name}.hinged.{segment.name}.power"]
        assert np.all(power.data[power.time_s < 20.0] == 0.0) and power.data[-1, 0] > 100.0  # [W]
    # Open and flat, the three panels see the Sun as one plane does.
    ends = [result.series[f"{name}.hinged.{segment.name}.power"].data[-1, 0] for segment in _wing()]
    assert max(ends) - min(ends) < 0.05 * max(ends)
    text = script_export.export(scenario, _TEMPLATES, "wing.json")
    namespace = {"__name__": "wing_script"}
    exec(compile(text, "wing_script.py", "exec"), namespace)
    report = script_calls.check_build(namespace["build_basilisk"](), namespace["scenario_from_values"](), _TEMPLATES)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


def test_a_run_records_every_joint_and_the_calls_of_the_script_build_the_same():
    """A run of template 32 with an arm and a boom records the expected
    series, each with a lineage, and its script's calls build the arm as
    the app does."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine import script_calls, script_export
    from spacemissionstudio.engine.lineage import lineage_of
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(_arm(), _boom())
    scenario.sim_settings.duration_days = 120.0 / 86400.0
    scenario.sim_settings.dynamics_task_rate_s = 0.5
    scenario.sim_settings.record_interval_s = 0.0
    scenario.validate()
    result = SimulationService(scenario).run()
    assert set(expected_series_names(scenario)) <= set(result.series)
    name = scenario.spacecraft[0].name
    angle = result.series[f"{name}.hinged.upper.angle"]
    assert angle.columns == ("angle", "command") and angle.units == "rad"
    assert math.degrees(angle.data[-1, 0]) == pytest.approx(-40.0, abs=0.05)
    assert result.series[f"{name}.sliding.stage-2.extension"].data[-1, 0] == pytest.approx(0.5, abs=1e-3)
    for series in result.series:
        if ".hinged." in series or ".sliding." in series:
            made_by = "sms_module" if ".joint_" in series else "basilisk_message"
            assert lineage_of(series, scenario).producer == made_by, series
    assert lineage_of(f"{name}.hinged.fore.angle", scenario).model_tag == f"{name}Hinged_shoulder"
    text = script_export.export(scenario, _TEMPLATES, "arm.json")
    assert text.count("= arms.build_chain(") == text.count("= joint_loads.build_loads(") == 2
    namespace = {"__name__": "arm_script"}
    exec(compile(text, "arm_script.py", "exec"), namespace)
    report = script_calls.check_build(namespace["build_basilisk"](), namespace["scenario_from_values"](), _TEMPLATES)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


def test_a_step_that_the_motors_cannot_take_is_refused_with_the_step_that_works():
    """The run refuses a dynamics step that is too long for the joints, and
    runs with the step that its message gives."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.service import SimulationService, SimulationServiceError

    scenario = _scenario([_hinged(drive_frequency_hz=5.0, max_rate_deg_s=5.0, max_acceleration_deg_s2=5.0,
                                  moves=[[1.0, 10.0]])])
    scenario.sim_settings.duration_days = 5.0 / 86400.0
    scenario.sim_settings.record_interval_s = 0.0
    with pytest.raises(SimulationServiceError, match="too long for the joints") as refused:
        SimulationService(scenario).run()
    step_s = float(str(refused.value).split("take ")[1].split(" s")[0])  # [s]
    assert 0.0 < step_s < 1.0
    scenario.sim_settings.dynamics_task_rate_s = step_s
    result = SimulationService(scenario).run()
    angle = result.series[f"{scenario.spacecraft[0].name}.hinged.arm.angle"].data[-1, 0]
    assert math.degrees(angle) == pytest.approx(10.0, abs=0.5)
