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
"""A port on an arm (schema 44, decisions MB-30 to MB-33): spacecraft 1
catches, holds, moves and lets go of spacecraft 2 with a segment of its
arm, checked in free space against the momentum and against the same port
on the body, and in a run with its script."""

import copy
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from tests.test_approach import _approaching, _upright
from tests.test_arms import _diagonal, _hinged, _momentum, _parts, _sliding

from spacemissionstudio.engine import arms, contact, docking, joint_loads
from spacemissionstudio.schema import load_scenario, migrations
from spacemissionstudio.schema.docking import rename_segment
from spacemissionstudio.schema.scenario import DockingConfig, ScenarioValidationError, parse_scenario_text, scenario_text

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_HUB_INERTIA = np.diag([150.0, 180.0, 135.0])  # [kg*m^2]
_HUB_KG, _CLIENT_KG = 494.0, 150.0


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _arm(drive_hz=0.1, **fore):
    """An upper arm and a forearm of 1 m and 1.2 m along +x, the port at 2.7 m."""
    drive = dict(drive_frequency_hz=drive_hz, max_rate_deg_s=1.0, max_acceleration_deg_s2=0.05)
    return [_hinged("upper", moves=[], **drive),
            _hinged("fore", **{**dict(attached_to="upper", mass_kg=2.0, joint_position_b_m=[1.5, 0.0, 0.0],
                                      center_of_mass_b_m=[2.0, 0.0, 0.0], moves=[]), **drive, **fore})]


def _grip(**changes):
    values = dict(port_1_segment="fore", port_1_b_m=[2.7, 0.0, 0.0], port_2_b_m=[-0.5, 0.0, 0.1], frequency_hz=0.2,
                  damping_ratio=0.3)
    return DockingConfig("grip", "tug", "client", **{**values, **changes})


def _scenario(*, grip=None, segments=None):
    """Template 32's satellite as "tug" with an arm, and "client" on its end."""
    scenario = _template("32")
    client = copy.deepcopy(_template("06").spacecraft[0])
    client.name, client.orbit = "client", copy.deepcopy(scenario.spacecraft[0].orbit)
    scenario.spacecraft[0].name = "tug"
    scenario.spacecraft[0].hinged_segments = _arm() if segments is None else segments
    scenario.spacecraft.append(client)
    scenario.dockings = [grip or _grip()]
    return scenario


# -- without Basilisk ---------------------------------------------------------------

def test_the_segment_round_trips_and_is_left_out_when_unset():
    """The segment comes back from the saved text; a port on the body saves
    no field of it, and the migration only sets the version."""
    scenario = _scenario()
    scenario.validate()
    text = scenario_text(scenario)
    assert parse_scenario_text(text, "test").dockings == scenario.dockings
    scenario.dockings[0].port_1_segment = ""
    assert "port_1_segment" not in scenario_text(scenario)
    data = {**json.loads(text), "schema_version": 43}
    assert migrations.MIGRATIONS[43](copy.deepcopy(data)) == {**data, "schema_version": 44}


@pytest.mark.parametrize("changes, match", [
    (dict(port_1_segment="hand"), r"'hand' is not a segment of the arms and booms of tug: \['upper', 'fore'\]"),
    (dict(port_1_segment=None), "port_1_segment"),
    (dict(release_at_s=10.0, separation_speed_m_s=0.1), "lets go without a push"),
])
def test_a_port_on_no_segment_and_a_push_from_an_arm_are_refused(changes, match):
    """The message names the segments that there are, and the field."""
    with pytest.raises(ScenarioValidationError, match=match):
        _scenario(grip=_grip(**changes)).validate()


def test_a_renamed_segment_keeps_its_port():
    """One new name at the same place is followed; two are not one renamed segment."""
    old = _scenario().spacecraft[0]
    new = copy.deepcopy(old)
    new.hinged_segments[1].name = "hand"
    dockings = [_grip(), DockingConfig("x", "other", "client", port_1_segment="fore")]
    assert rename_segment(dockings, "tug", old, new) == 1
    assert [item.port_1_segment for item in dockings] == ["hand", "fore"]
    new.hinged_segments[0].name = "arm"
    assert rename_segment([_grip()], "tug", old, new) == 0


def test_the_port_starts_where_the_joints_have_it():
    """Joints at 90 and -30 deg about z: the port is at the hand-computed
    place and its axis turned by 60 deg. A contact study has it there."""
    segments = _arm(initial_angle_deg=-30.0)
    segments[0].initial_angle_deg = 90.0
    scenario = _scenario(segments=segments)
    held = docking.at_start(scenario.dockings[0], scenario.spacecraft[0])
    half = math.sqrt(3.0) / 2.0
    assert held.port_1_b_m == pytest.approx([0.5 + 1.2 * 0.5, 1.0 + 1.2 * half, 0.0])
    assert held.axis_1_b == pytest.approx([0.5, half, 0.0]) and held.up_1_b == pytest.approx([0.0, 0.0, 1.0])
    study = contact.ContactStudyConfig("touch", docking="grip")
    assert contact.set_up(study, scenario).docking.port_1_b_m == pytest.approx(held.port_1_b_m)


def test_a_loaded_arm_swings_slower_and_a_finding_says_so():
    """One joint through the center of mass of a heavy body: with the arm
    held at a distance L from it, a load m on its end makes the motor's
    frequency smaller by sqrt(J / (J + m L^2)). An arm set for that load
    gives no finding."""
    hinge = _hinged("arm", mass_kg=1.0, joint_position_b_m=[0.0] * 3, center_of_mass_b_m=[0.0] * 3,
                    inertia_kg_m2=_diagonal(5.0, 5.0, 5.0), moves=[])
    one = _config([hinge], 1.0e9 * _HUB_INERTIA, 1.0e9)
    two = _config([], np.diag([1.0e-6] * 3), 20.0)
    grip = _grip(port_1_segment="arm", port_1_b_m=[2.0, 0.0, 0.0], port_2_b_m=[0.0] * 3)
    alone_hz, loaded_hz = docking.arm_frequencies(grip, one, two)
    assert loaded_hz / alone_hz == pytest.approx(math.sqrt(5.0 / (5.0 + 20.0 * 2.0 ** 2)), rel=1e-4)
    for grip, warned in ((_grip(), True), (_grip(port_1_segment=""), False)):
        assert ("docking.soft_arm" in [found.rule.rule_id for found in docking.findings(_scenario(grip=grip))]) is warned


# -- with Basilisk ------------------------------------------------------------------

def _config(hinged, inertia, dry_kg, sliding=()):
    return SimpleNamespace(name="tug", dry_mass_kg=dry_kg, inertia_kg_m2=np.asarray(inertia).ravel().tolist(),
                           center_of_mass_b_m=[0.0] * 3, solar_arrays=[], slosh=[], hinged_segments=list(hinged),
                           sliding_segments=list(sliding))


def _fly(grip, duration_s, hinged=(), sliding=(), step_s=0.1, client_at=None):
    """The pair in free space, "tug" with its arm and the "client" of
    150 kg. ``client_at``: its place and speed when it does not start
    joined. Returns the records, and the parts for ``_momentum``."""
    pytest.importorskip("Basilisk")
    from Basilisk.simulation import spacecraft, svIntegrators
    from Basilisk.utilities import SimulationBaseClass, macros

    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("p").addTask(sim.CreateNewTask("t", macros.sec2nano(step_s)))
    client_inertia = np.diag([45.0, 54.0, 40.0])  # [kg*m^2]
    segments_kg = sum(segment.mass_kg for segment in (*hinged, *sliding))
    first, second = _config(hinged, _HUB_INERTIA, _HUB_KG + segments_kg, sliding), _config([], client_inertia, _CLIENT_KG)
    crafts = []
    for name, mass, inertia in (("tug", _HUB_KG, _HUB_INERTIA), ("client", _CLIENT_KG, client_inertia)):
        craft = spacecraft.Spacecraft()
        craft.ModelTag = name
        craft.hub.mHub, craft.hub.IHubPntBc_B = mass, inertia.tolist()
        craft.setIntegrator(svIntegrators.svIntegratorRKF45(craft))
        sim.AddModelToTask("t", craft, 10)
        crafts.append(craft)
    if client_at is not None:
        crafts[1].hub.r_CN_NInit, crafts[1].hub.v_CN_NInit = client_at
    else:
        crafts[0].hub.omega_BN_BInit = [[0.002], [-0.004], [0.01]]  # [rad/s]
    built = arms.build(sim, "t", "tug", first, crafts[0], lambda message: message.recorder())
    joint = docking.build_docking(sim, "t", grip, first, second, *crafts, crafts[0], step_s,
                                  built[0].effector if grip.port_1_segment else None)
    for chain in built:
        on = joint_loads.dockings_on([grip], "tug", chain.segments)
        chain.loads = joint_loads.build_loads(sim, "t", "tug", chain, crafts[0], [segment for _docking, segment in on], 0.0)
        for number, _on in enumerate(on):
            joint_loads.hold(chain.loads, number, joint)
    states = [message.recorder() for message in (*(craft.scStateOutMsg for craft in crafts), joint.carrier)]
    joint.joined_recorder, joint.load_recorder = joint.control.joinedOutMsg.recorder(), joint.port.constraintElements.recorder()
    for recorder in (*states, joint.joined_recorder, joint.load_recorder):
        sim.AddModelToTask("t", recorder)
    joint.carrier_recorder = states[2]
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(duration_s))
    sim.ExecuteSimulation()
    out = {series.name.rsplit(".", 1)[1]: series.data[:, 0] for series in
           docking.series([joint], {"tug": states[0], "client": states[1]})}

    def parts(at):
        return [*_parts(built, states[0], _HUB_KG, _HUB_INERTIA, at), *_parts([], states[1], _CLIENT_KG, client_inertia, at)]

    return SimpleNamespace(**out, t=states[0].times() * 1.0e-9, states=states, built=built, joint=joint, parts=parts)


def _keeps_the_momentum(flight, relative):
    start, middle = _momentum(flight.parts(0))
    along = sum(m * v for m, _r, v, _h in flight.parts(0)) / sum(part[0] for part in flight.parts(0))
    for at in range(0, len(flight.t), max(len(flight.t) // 40, 1)):
        now, place = _momentum(flight.parts(at))
        assert np.linalg.norm(now - start) < relative * np.linalg.norm(start), flight.t[at]
        assert np.linalg.norm(place - middle - along * flight.t[at]) < 1e-5, flight.t[at]  # [m]


def test_an_arm_moves_the_spacecraft_on_its_end_and_the_pair_keeps_its_momentum():
    """The forearm turns by 40 deg with the client on its end. The joint
    gets there, the ports stay together, and the momentum and the center
    of mass of hub, segments and client, summed here from the recorded
    motion, stay the same."""
    flight = _fly(_grip(frequency_hz=0.5), 200.0, _arm(0.5, moves=[[10.0, 40.0]]))
    assert flight.gap[0] < 1e-9 and flight.gap.max() < 0.005 and flight.misalignment.max() < 0.5
    angles = np.degrees([np.asarray(recorder.theta)[-1] for recorder in flight.built[0].state_recorders])
    assert angles == pytest.approx([0.0, 40.0], abs=0.5)
    _keeps_the_momentum(flight, 2e-3)


def test_a_stiff_arm_holds_the_spacecraft_as_a_port_on_the_body_does():
    """With joints far stiffer than the port, the pair moves as with the
    same port fixed to the body and the segments as part of it."""
    on_arm = _fly(_grip(), 60.0, _arm(5.0), step_s=0.02)
    on_body = _fly(_grip(port_1_segment=""), 60.0, _arm(5.0), step_s=0.02)
    turned = np.asarray(on_body.states[1].sigma_BN)
    assert np.abs(turned - turned[0]).max() > 0.1
    assert np.asarray(on_arm.states[1].sigma_BN) == pytest.approx(turned, abs=1e-3)
    assert np.asarray(on_arm.states[1].r_BN_N) == pytest.approx(np.asarray(on_body.states[1].r_BN_N), abs=5e-3)
    assert on_arm.force == pytest.approx(on_body.force, abs=0.05 * on_body.force.max())


def test_a_boom_catches_a_spacecraft_and_lets_it_go():
    """The client comes slowly to the end of a boom that is still sliding
    out, is caught, and is let go: from then on no force acts, and the
    momentum is the same all the way."""
    boom = _sliding("stage", joint_axis_b=[1.0, 0.0, 0.0], center_of_mass_b_m=[0.5, 0.0, 0.0], drive_frequency_hz=0.5,
                    moves=[[5.0, 0.8]])
    grip = _grip(port_1_segment="stage", port_1_b_m=[1.0, 0.0, 0.0], starts_docked=False, release_at_s=120.0)
    flight = _fly(grip, 150.0, sliding=[boom], client_at=([2.6, 0.0, -0.1], [-0.01, 0.0, 0.0]))
    caught = int(np.argmax(flight.joined))
    assert 20.0 < flight.t[caught] < 60.0 and flight.gap[caught] <= grip.capture_distance_m < flight.gap[caught - 1]
    assert flight.joined[flight.t > 120.1].max() == 0.0 and flight.force[flight.t > 120.1].max() == 0.0
    assert flight.force[caught:].max() > 0.0
    _keeps_the_momentum(flight, 1e-2)


def test_a_run_records_the_port_on_the_arm_and_the_calls_of_the_script_build_the_same():
    """The gap is that of the moving port, its lineage names the joints,
    and the calls of the script give the arm its port as the app does."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine import script_calls, script_export
    from spacemissionstudio.engine.lineage import lineage_of
    from spacemissionstudio.engine.service import SimulationService

    scenario = _scenario(grip=_grip(frequency_hz=0.1, damping_ratio=0.1), segments=_arm(0.5, moves=[[10.0, 20.0]]))
    scenario.sim_settings.duration_days = 60.0 / 86400.0
    scenario.sim_settings.dynamics_task_rate_s, scenario.sim_settings.record_interval_s = 0.02, 1.0
    scenario.validate()
    result = SimulationService(scenario).run()
    assert result.series["docking.grip.gap"].data.max() < 0.02
    assert result.series["tug.hinged.fore.angle"].data[-1, 0] == pytest.approx(math.radians(20.0), abs=0.05)
    assert "tug.hinged.fore.angle" in lineage_of("docking.grip.gap", scenario).derived_from
    text = script_export.export(scenario, _TEMPLATES, "grip.json")
    namespace = {"__name__": "grip_script"}
    exec(compile(text, "grip_script.py", "exec"), namespace)
    report = script_calls.check_build(namespace["build_basilisk"](), namespace["scenario_from_values"](), _TEMPLATES)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


def test_a_spacecraft_flies_to_the_port_on_an_arm():
    """The guided approach (schema 43) sees the port where the joints have
    it: the arm turns during the wait, the spacecraft follows, comes in and
    joins, and the script builds the same."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine import script_calls, script_export
    from spacemissionstudio.engine.service import SimulationService

    scenario = _approaching(duration_s=600.0, docking_changes=dict(port_1_segment="fore"))
    scenario.dockings[0].port_1_b_m = [2.7, 0.0, 0.0]
    host = scenario.spacecraft[1]
    host.hinged_segments = _arm(0.3, moves=[[60.0, 10.0]])
    scenario.sim_settings.dynamics_task_rate_s = 0.05
    _upright(host)
    scenario.validate()
    result = SimulationService(scenario).run()
    joined, gap, angle = (result.series[f"docking.port.{leaf}"].data[:, 0] for leaf in ("joined", "gap", "misalignment"))
    at = int(np.argmax(joined))
    assert joined[at:].min() == 1.0 and 0 < at < len(joined) - 60
    assert angle[at - 1] < 0.2 and gap[-20:].max() < 0.01
    bearing = result.series["tug.attitude_sigma_BN"], result.series["client.attitude_sigma_BN"]
    from Basilisk.utilities import RigidBodyKinematics as rbk
    dcm = rbk.MRP2C(bearing[0].data[at - 1]) @ rbk.MRP2C(bearing[1].data[at - 1]).T
    assert math.degrees(math.acos(-dcm[0, 0])) == pytest.approx(10.0, abs=0.3)  # the ports face each other on the turned arm
    text = script_export.export(scenario, _TEMPLATES, "grip.json")
    namespace = {"__name__": "grip_script"}
    exec(compile(text, "grip_script.py", "exec"), namespace)
    report = script_calls.check_build(namespace["build_basilisk"](), namespace["scenario_from_values"](), _TEMPLATES)
    assert report.ok, report.differences
    assert report.modules_not_shown == []
