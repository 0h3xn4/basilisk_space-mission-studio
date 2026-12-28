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

"""Schema 41 (decisions MB-13 to MB-18): two spacecraft that fly joined at
their ports, join and separate. The schema's refusals, round trip and
migration and the stiffness of the port without Basilisk; with Basilisk,
the momentum of the pair, its frequency, the capture, the separation
against hand calculations, a chain of three, and a run with its script."""

import copy
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from spacemissionstudio.engine import docking
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.docking import groups, placement_order, validate_dockings
from spacemissionstudio.schema.scenario import (DockingConfig, ScenarioValidationError, parse_scenario_text,
                                                scenario_text)

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _docking(name="port", one="tug", two="client", **changes):
    return DockingConfig(name, one, two, **changes)


def _turned(**changes):
    """Ports that are not along one axis: spacecraft 2 sits on the +x side
    of spacecraft 1 with its own +y side to it, turned about the way out."""
    values = dict(port_1_b_m=[1.0, 0.2, 0.0], axis_1_b=[2.0, 0.0, 0.0], up_1_b=[0.0, 0.0, 1.0],
                  port_2_b_m=[0.0, 0.5, 0.1], axis_2_b=[0.0, 1.0, 0.0], up_2_b=[1.0, 0.3, 0.0])
    return _docking(**{**values, **changes})


def _scenario(*dockings, prefix="32"):
    """Template 32's satellite as "tug", with a simple one, "client"."""
    scenario = _template(prefix)
    client = copy.deepcopy(_template("06").spacecraft[0])
    client.name, client.orbit = "client", copy.deepcopy(scenario.spacecraft[0].orbit)
    scenario.spacecraft[0].name = "tug"
    scenario.spacecraft.append(client)
    scenario.dockings = list(dockings)
    return scenario


# -- without Basilisk ---------------------------------------------------------------

def test_a_docking_round_trips_and_is_left_out_when_unset():
    """A docking comes back unchanged from the saved text, and a scenario
    without one saves no field of it."""
    assert "dockings" not in scenario_text(_template("32"))
    scenario = _scenario(_turned(release_at_s=60.0, separation_speed_m_s=0.1))
    scenario.validate()
    assert parse_scenario_text(scenario_text(scenario), "test").dockings == scenario.dockings


def test_the_step_from_40_only_sets_the_version():
    """The migration to schema 41 changes only the version number."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 40
    assert migrations.MIGRATIONS[40](copy.deepcopy(data)) == {**data, "schema_version": 41}


@pytest.mark.parametrize("dockings, match", [
    ([_docking(two="nobody")], "spacecraft_2"),
    ([_docking(two="tug")], "with itself"),
    ([_docking(port_1_b_m=[0.0, 1.0])], "port_1_b_m"),
    ([_docking(axis_2_b=[0.0, 0.0, 0.0])], "axis_2_b"),
    ([_docking(up_1_b=[3.0, 0.0, 0.0])], "up_1_b must not be along axis_1_b"),
    ([_docking(capture_distance_m=0.0)], "capture_distance_m"),
    ([_docking(capture_angle_deg=120.0)], "capture_angle_deg"),
    ([_docking(frequency_hz=0.0)], "frequency_hz"),
    ([_docking(damping_ratio=-0.1)], "damping_ratio"),
    ([_docking(release_at_s=-1.0)], "release_at_s"),
    ([_docking(separation_speed_m_s=0.1)], "needs a release_at_s"),
    ([_docking("a.b")], "a.b"),
    ([_docking(), _docking("Port", "tug", "third")], "unique"),
    ([_docking("a"), _docking("b", "third", "client")], "two places"),
    ([_docking("a"), _docking("b", "client", "tug")], "circle"),
])
def test_bad_dockings_are_refused(dockings, match):
    """Each bad docking is refused with a message that names the problem."""
    with pytest.raises(ScenarioValidationError, match=match):
        validate_dockings(dockings, ["tug", "client", "third"])


def test_a_docking_needs_attitude_dynamics_an_adaptive_integrator_no_sequence_and_one_simulation():
    """What a run with a docking cannot have is refused (decision MB-18)."""
    from spacemissionstudio.schema.command import Command

    for change, match in ((lambda s: setattr(s.sim_settings, "integrator", "rk2"), "adaptive"),
                          (lambda s: setattr(s.sim_settings, "duration_days", 150.0), "at most 100 days"),
                          (lambda s: s.mission_sequence.append(Command("propagate", params={"duration_days": 0.001})),
                           "mission sequence")):
        scenario = _scenario(_docking())
        change(scenario)
        with pytest.raises(ScenarioValidationError, match=match):
            scenario.validate()
    scenario = _template("05")  # orbit only, two spacecraft
    scenario.simulation_mode = "orbit_only"
    scenario.dockings = [_docking("port", *(sc.name for sc in scenario.spacecraft[:2]))]
    with pytest.raises(ScenarioValidationError, match="full_attitude"):
        scenario.validate()


def test_a_renamed_spacecraft_keeps_its_docking():
    """The references name the docking, and a new name goes into it."""
    from spacemissionstudio.schema import references

    scenario = _scenario(_docking())
    assert "dockings[0] ('port').spacecraft_2" in [r.path for r in references.find_spacecraft_references(scenario, "client")]
    references.rename_spacecraft(scenario, "client", "cargo")
    assert scenario.dockings[0].spacecraft_2 == "cargo"


def test_a_stack_is_placed_from_its_first_spacecraft_outward():
    """The order of the dockings in the list does not matter."""
    top, bottom, free = _docking("top", "b", "c"), _docking("bottom", "a", "b"), _docking("free", "d", "e", starts_docked=False)
    assert [d.name for d in placement_order([top, free, bottom])] == ["bottom", "top"]
    assert [set(group) for group in groups([top, free, bottom])] == [{"d", "e"}, {"a", "b", "c"}]


def test_the_joined_attitude_turns_the_ports_to_each_other():
    """Joined, the ways out of the ports are opposite and the up
    directions, across them, agree; the state of spacecraft 2 has the
    ports at one place with one velocity."""
    config = _turned()
    turn = docking.joined_attitude(config)  # frame 1 to frame 2
    assert turn @ turn.T == pytest.approx(np.eye(3)) and np.linalg.det(turn) == pytest.approx(1.0)
    assert turn @ [1.0, 0.0, 0.0] == pytest.approx([0.0, -1.0, 0.0])
    assert turn @ [0.0, 0.0, 1.0] == pytest.approx([1.0, 0.0, 0.0])
    omega = np.array([0.1, -0.2, 0.3])  # [rad/s]
    r_2, v_2, dcm_2, omega_2 = docking.joined_state(config, np.zeros(3), np.zeros(3), np.eye(3), omega)
    gap, angle = docking.separation(config, np.zeros(3), np.eye(3), r_2, dcm_2)
    assert np.linalg.norm(gap) < 1e-12 and angle < 1e-12
    assert v_2 + dcm_2.T @ np.cross(omega_2, config.port_2_b_m) == pytest.approx(np.cross(omega, config.port_1_b_m))


def _body(mass_kg, size_m, center=(0.0, 0.0, 0.0)):
    """A cube with its center of mass at ``center``."""
    return docking.Body(mass_kg, (mass_kg * size_m ** 2 / 6.0 * np.eye(3)).ravel().tolist(), list(center))


def test_the_stiffness_of_the_port_by_hand():
    """Ports at the centers of mass: the pair moves as two masses on a
    spring, k = m w^2, and turns as two inertias on one."""
    config = _docking(port_1_b_m=[0.0, 0.0, 0.0], port_2_b_m=[0.0, 0.0, 0.0], frequency_hz=0.2, damping_ratio=0.3)
    found = docking.gains(config, _body(300.0, 1.0), _body(100.0, 1.0))
    w = 2.0 * math.pi * 0.2  # [rad/s]
    assert found.k_d == pytest.approx(75.0 * w ** 2) and found.c_d == pytest.approx(2.0 * 0.3 * 75.0 * w)
    assert found.k_a == pytest.approx(12.5 * w ** 2) and found.c_a == pytest.approx(2.0 * 0.3 * 12.5 * w)
    assert found.fastest == pytest.approx(w)
    assert docking.push_force(_docking(separation_speed_m_s=0.2), 300.0, 100.0, 0.5) == pytest.approx(30.0)


# -- with Basilisk ------------------------------------------------------------------

def _fly(config, duration_s, step_s=1.0, setup=None, center_2=(0.0, 0.0, 0.0)):
    """The pair of ``config`` in free space: the times, gaps [m], angles
    [rad], momenta, the speed of the centers of mass to each other, the
    flag and the joint. ``setup(first, second)`` sets initial states."""
    pytest.importorskip("Basilisk")
    from Basilisk.simulation import spacecraft, svIntegrators
    from Basilisk.utilities import RigidBodyKinematics as rbk
    from Basilisk.utilities import SimulationBaseClass, macros

    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("p").addTask(sim.CreateNewTask("t", macros.sec2nano(step_s)))
    bodies = (docking.Body(500.0, [150.0, 0.0, 0.0, 0.0, 180.0, 0.0, 0.0, 0.0, 135.0], [0.1, 0.05, 0.0]),
              docking.Body(150.0, [45.0, 0.0, 0.0, 0.0, 54.0, 0.0, 0.0, 0.0, 40.0], list(center_2)))
    crafts, configs = [], []
    for name, body in zip((config.spacecraft_1, config.spacecraft_2), bodies):
        craft = spacecraft.Spacecraft()
        craft.ModelTag = name
        craft.hub.mHub = body.mass_kg
        craft.hub.IHubPntBc_B = np.reshape(body.inertia_kg_m2, (3, 3)).tolist()
        craft.hub.r_BcB_B = [[v] for v in body.center_of_mass_b_m]
        craft.setIntegrator(svIntegrators.svIntegratorRKF45(craft))
        sim.AddModelToTask("t", craft, 10)
        crafts.append(craft)
        configs.append(SimpleNamespace(dry_mass_kg=body.mass_kg, inertia_kg_m2=body.inertia_kg_m2, solar_arrays=[], slosh=[],
                                       hinged_segments=[], sliding_segments=[], center_of_mass_b_m=body.center_of_mass_b_m))
    crafts[0].hub.sigma_BNInit = [[0.1], [0.2], [-0.1]]
    crafts[0].hub.omega_BN_BInit = [[0.01], [-0.02], [0.03]]  # [rad/s]
    if setup is not None:
        setup(*crafts)
    joint = docking.build_docking(sim, "t", config, *configs, *crafts, crafts[0], step_s)
    states = [craft.scStateOutMsg.recorder() for craft in crafts]
    flag = joint.control.joinedOutMsg.recorder()
    for recorder in (*states, flag):
        sim.AddModelToTask("t", recorder)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(duration_s))
    sim.ExecuteSimulation()
    turns = [np.array([rbk.MRP2C(s) for s in state.sigma_BN]) for state in states]
    centers, speeds, spins = [], [], []
    for state, turn, body in zip(states, turns, bodies):
        c = np.asarray(body.center_of_mass_b_m)
        centers.append(state.r_BN_N + np.einsum("tji,j->ti", turn, c))
        speeds.append(state.v_BN_N + np.einsum("tji,tj->ti", turn, np.cross(state.omega_BN_B, c)))
        spins.append(np.einsum("tji,tj->ti", turn, state.omega_BN_B @ np.reshape(body.inertia_kg_m2, (3, 3))))
    masses = [body.mass_kg for body in bodies]
    momentum = sum(m * v for m, v in zip(masses, speeds))
    spin = sum(h + m * np.cross(r, v) for h, m, r, v in zip(spins, masses, centers, speeds))
    parts = [docking.separation(config, states[0].r_BN_N[k], turns[0][k], states[1].r_BN_N[k], turns[1][k])
             for k in range(len(flag.times()))]
    return SimpleNamespace(t=flag.times() * 1.0e-9, gap=np.array([np.linalg.norm(gap) for gap, _angle in parts]),
                           angle=np.array([angle for _gap, angle in parts]), momentum=momentum, spin=spin,
                           apart=speeds[1] - speeds[0], joined=np.array(flag.deviceStatus), joint=joint)


def test_a_joined_pair_starts_on_its_ports_and_turns_as_one_body():
    """The place of spacecraft 2 comes from spacecraft 1, whatever its own
    orbit says; the pair keeps its momentum, and the ports stay together
    to a centimeter while it tumbles with 2 deg/s on a port of 0.1 Hz."""
    def elsewhere(_first, second):
        second.hub.r_CN_NInit = [50.0, -20.0, 7.0]  # [m]

    flight = _fly(_turned(), 100.0, setup=elsewhere)
    assert flight.gap[0] < 1e-9 and flight.angle[0] < 1e-9
    assert flight.gap.max() < 1e-2 and flight.angle.max() < 1e-2 and flight.joined.min() == 1
    assert np.abs(flight.momentum - flight.momentum[0]).max() < 1e-6 * np.linalg.norm(flight.momentum[0]) + 1e-9
    assert np.abs(flight.spin - flight.spin[0]).max() < 1e-3 * np.linalg.norm(flight.spin[0])


def _slow(gap_m, speed_m_s, angle_deg):
    """Two spacecraft at rest, the second in front of the port, turned a
    little about z and coming closer."""
    def setup(first, second):
        first.hub.sigma_BNInit, first.hub.omega_BN_BInit = [[0.0]] * 3, [[0.0]] * 3
        first.hub.r_CN_NInit = [0.1, 0.05, 0.0]  # [m] its body origin at zero
        second.hub.r_CN_NInit = [2.0 + gap_m, 0.0, 0.0]  # [m]
        second.hub.v_CN_NInit = [-speed_m_s, 0.0, 0.0]  # [m/s]
        second.hub.sigma_BNInit = [[0.0], [0.0], [math.tan(math.radians(angle_deg) / 4.0)]]
    return setup


def test_the_ports_join_when_they_are_close_enough_and_swing_at_the_frequency_asked_for():
    """Free until the ports are within the distance and the angle, joined
    from that step on: the load starts and the pair rings at the frequency
    of the port. The momentum stays."""
    config = _docking(port_1_b_m=[1.0, 0.0, 0.0], starts_docked=False, capture_distance_m=0.05, frequency_hz=0.05,
                      damping_ratio=0.0)
    flight = _fly(config, 200.0, step_s=0.5, setup=_slow(0.3, 0.01, 0.5))
    at = int(np.argmax(flight.joined))
    assert flight.gap[at] <= 0.05 < flight.gap[at - 1] and flight.joined[at:].min() == 1
    assert flight.apart[at - 1] == pytest.approx([-0.01, 0.0, 0.0], abs=1e-12)
    assert np.abs(flight.momentum - flight.momentum[0]).max() < 1e-9
    found, signal = flight.joint.gains, flight.gap[at:]
    # Along x both centers of mass are on the line of the ports but for 0.05 m, so the pair is two masses on a spring.
    w = math.sqrt(found.k_d * (1.0 / 500.0 + 1.0 / 150.0))  # [rad/s]
    lows = [k for k in range(1, len(signal) - 1) if signal[k] < signal[k - 1] and signal[k] <= signal[k + 1]]
    period_s = 2.0 * float(np.mean(np.diff(flight.t[at:][lows])))  # [s] the gap is smallest twice a period
    assert period_s == pytest.approx(2.0 * math.pi / w, rel=0.05)


@pytest.mark.parametrize("change", [dict(capture_distance_m=0.01), dict(capture_angle_deg=0.4)])
def test_ports_that_miss_do_not_join(change):
    """Too far from each other, or turned too much, they fly past."""
    config = _docking(port_1_b_m=[1.0, 0.0, 0.0], starts_docked=False, **change)

    def setup(first, second):
        _slow(0.1, 0.01, 0.5)(first, second)
        if "capture_distance_m" in change:
            second.hub.r_CN_NInit = [2.1, 0.02, 0.0]  # [m]

    flight = _fly(config, 30.0, setup=setup)
    assert flight.joined.max() == 0 and flight.gap.min() < 0.03


def test_the_separation_gives_the_speed_asked_for_and_the_spacecraft_do_not_join_again():
    """At the release the push gives the centers of mass 0.1 m/s along the
    way out of port 1 within one step; the momentum stays, and after it no
    force acts. By hand: the masses are 500 kg and 150 kg."""
    config = _turned(release_at_s=20.0, separation_speed_m_s=0.1)

    def still(first, _second):
        first.hub.omega_BN_BInit = [[0.0]] * 3

    flight = _fly(config, 60.0, step_s=0.2, setup=still)
    at = int(np.argmin(flight.joined))
    assert flight.t[at] == pytest.approx(20.0) and flight.joined[at:].max() == 0
    from Basilisk.utilities import RigidBodyKinematics as rbk

    way_out = rbk.MRP2C([0.1, 0.2, -0.1])[0]  # the x axis of spacecraft 1, inertial
    assert flight.apart[at] == pytest.approx(np.zeros(3), abs=1e-6)
    assert flight.apart[at + 1] == pytest.approx(0.1 * way_out, abs=1e-3)
    assert np.linalg.norm(flight.apart[at + 1]) == pytest.approx(0.1, rel=1e-4)
    assert flight.apart[-1] == pytest.approx(flight.apart[at + 1], abs=1e-12)
    assert np.abs(flight.momentum - flight.momentum[0]).max() < 1e-6
    assert np.linalg.norm(flight.spin[-1] - flight.spin[at]) < 0.01 * 0.1 * 115.0  # 1 % of the push at a lever of 1 m


def test_a_docking_without_a_push_lets_go_with_no_force():
    """A release alone changes no speed."""
    flight = _fly(_turned(release_at_s=5.0), 10.0, step_s=0.5)
    at = int(np.argmin(flight.joined))
    assert flight.joint.push is None
    assert flight.apart[at + 3] == pytest.approx(flight.apart[at], abs=1e-9)


def _short(scenario, duration_s=60.0):
    scenario.sim_settings.duration_days = duration_s / 86400.0
    scenario.sim_settings.dynamics_task_rate_s = 0.5
    scenario.sim_settings.record_interval_s = 0.0
    scenario.validate()
    return scenario


def test_a_run_records_the_docking_and_the_calls_of_the_script_build_the_same():
    """A run with a docking that separates records the expected series,
    each with a lineage, and its script's calls build it as the app does."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine import script_calls, script_export
    from spacemissionstudio.engine.lineage import lineage_of
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService

    scenario = _short(_scenario(_docking(release_at_s=30.0, separation_speed_m_s=0.1, frequency_hz=0.2)))
    result = SimulationService(scenario).run()
    assert set(expected_series_names(scenario)) <= set(result.series)
    assert not [name for name in result.series if name.startswith("docking.") and name not in expected_series_names(scenario)]
    joined, gap = result.series["docking.port.joined"], result.series["docking.port.gap"]
    assert joined.data[:60, 0].min() == 1.0 and joined.data[60:, 0].max() == 0.0
    assert gap.data[:60, 0].max() < 0.01 and gap.data[-1, 0] == pytest.approx(3.0, abs=0.3)
    assert result.series["docking.port.force"].data[62:, 0].max() == 0.0
    assert {name: lineage_of(f"docking.port.{name}", scenario).producer for name in ("joined", "gap", "force")} == {
        "joined": "sms_module", "gap": "python_post", "force": "basilisk_message"}
    assert "client.position_N" in lineage_of("docking.port.gap", scenario).derived_from
    text = script_export.export(scenario, _TEMPLATES, "docking.json")
    assert text.count("= docking.build_docking(") == 1
    namespace = {"__name__": "docking_script"}
    exec(compile(text, "docking_script.py", "exec"), namespace)
    report = script_calls.check_build(namespace["build_basilisk"](), namespace["scenario_from_values"](), _TEMPLATES)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


def test_a_stack_of_three_flies_as_one_and_a_long_step_is_refused():
    """Two dockings on one spacecraft: Basilisk integrates all three
    together, and the ports of both stay joined."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.service import SimulationService, SimulationServiceError

    scenario = _scenario(_docking("top", "client", "cargo"), _docking("bottom", port_1_b_m=[1.0, 0.0, 0.0]))
    cargo = copy.deepcopy(scenario.spacecraft[1])
    cargo.name = "cargo"
    scenario.spacecraft.insert(0, cargo)  # first in the task, last in the stack
    result = SimulationService(_short(scenario)).run()
    assert result.series["docking.top.gap"].data.max() < 0.01 and result.series["docking.bottom.gap"].data.max() < 0.01
    scenario.dockings[0].frequency_hz = 5.0
    with pytest.raises(SimulationServiceError, match="too long for the joined ports"):
        SimulationService(scenario).run()


def test_the_checks_name_what_a_run_with_a_docking_cannot_do():
    """A step that the run refuses, a separation after the end, two attitude
    controls on one pair and an unused dispersion each give their finding."""
    from spacemissionstudio.engine.scenario_checks import scenario_warnings
    from spacemissionstudio.schema.scenario import DispersionConfig, MonteCarloConfig

    def rules(scenario):
        return {w.rule_id for w in scenario_warnings(scenario) if getattr(w, "rule_id", "").startswith(("docking.", "check."))}

    docking = _docking()
    scenario = _scenario(docking)
    scenario.sim_settings.dynamics_task_rate_s = 0.5
    one, two = scenario.spacecraft
    one.fsw_mode, two.fsw_mode = "inertial3D", None
    assert rules(scenario) == set()
    two.fsw_mode = "inertial3D"
    assert rules(scenario) == {"docking.two_controls"}
    two.fsw_mode, docking.release_at_s = None, scenario.sim_settings.duration_days * 86400.0
    assert rules(scenario) == {"docking.late_release"}
    docking.release_at_s, docking.frequency_hz = None, 50.0
    assert rules(scenario) == {"docking.step_too_large"}
    docking.frequency_hz = 0.1
    scenario.monte_carlo = MonteCarloConfig(dispersions=[
        DispersionConfig("client", "attitude_sigma_bn", "uniform_euler_mrp", bounds=[0.0, 0.1]),
        DispersionConfig("client", "dry_mass_kg", "uniform", bounds=[100.0, 101.0])])
    assert rules(scenario) == {"docking.dispersion_unused"}
    docking.starts_docked = False
    assert rules(scenario) == set()
