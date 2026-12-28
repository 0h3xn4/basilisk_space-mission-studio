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
"""The loads in the joints of arms and booms (engine.joint_loads, decisions
MB-34 to MB-36), against hand calculations, against the motors that hold
the joints, and with a spacecraft on the arm."""


import numpy as np
import pytest
from tests.test_arm_docking import _arm, _CLIENT_KG, _fly, _grip, _scenario
from tests.test_arms import _diagonal, _free_run, _hinged, _sliding

from spacemissionstudio.engine import arms, joint_loads


def _state(now, *, centers, speeds, spins=None, grips=(), pushed=(0.0, 0.0, 0.0), speed=(0.0, 0.0, 0.0)):
    count = len(centers)
    return joint_loads._State(now, np.array(speed), np.array(pushed), np.array([np.eye(3)] * count), np.array(centers, float),
                              np.array(speeds, float), np.array(spins if spins is not None else np.zeros((count, 3)), float),
                              list(grips))


def test_the_loads_of_two_segments_and_a_port_by_hand():
    """Two segments of 2 kg and 3 kg at 1 m and 3 m along x speed up by
    0.4 m/s^2 along y, in a gravity that adds 1 m/s^2 along x and that no
    joint carries. A port on the second pulls it with 5 N along -y and
    turns it with 0.7 N*m, at its frame's origin at x = 2 m. The outer
    joint at 2 m carries 3 * 0.4 + 5 N, the inner one at 0 m all."""
    grips = [(1, np.array([0.0, -5.0, 0.0]), np.array([0.0, 0.0, 0.7]))]
    places = [[1.0, 0.0, 0.0], [3.0, 0.0, 0.0]]
    before = _state(0, centers=places, speeds=np.zeros((2, 3)), grips=grips)
    after = _state(500_000_000, centers=places, speeds=[[0.5, 0.2, 0.0]] * 2, speed=(0.5, 0.0, 0.0), grips=grips)
    forces, torques = joint_loads.joint_loads(before, after, np.array([2.0, 3.0]), np.array([[-1.0, 0, 0], [-1.0, 0, 0]]),
                                              np.array([[-1.0, 0, 0], [-1.0, 0, 0]]))
    assert forces == pytest.approx(np.array([[0.0, 2.0 * 0.4 + 3.0 * 0.4 + 5.0, 0.0], [0.0, 3.0 * 0.4 + 5.0, 0.0]]))
    assert torques == pytest.approx(np.array([[0.0, 0.0, 0.8 * 1.0 + 1.2 * 3.0 + 5.0 * 2.0 - 0.7],
                                              [0.0, 0.0, 1.2 * 1.0 - 0.7]]))


def _loads(chain, name):
    return {series.name.split(".", 2)[2]: series for series in joint_loads.series(chain.loads, name, chain)}


def test_a_turning_body_pulls_its_segment_with_the_centripetal_force():
    """A segment of 4 kg at 1 m from the center of mass of a body that
    turns with 0.1 rad/s: the joint pulls it with m w^2 r along its axis
    and has nothing else to carry. The records start with the run."""
    pytest.importorskip("Basilisk")
    segment = _hinged(moves=[], joint_axis_b=[0.0, 1.0, 0.0], center_of_mass_b_m=[1.0, 0.0, 0.0], drive_frequency_hz=1.0)
    hub_kg = 1.0e6
    built, recorder = _free_run([segment], [], 5.0, hub_kg, np.diag([1.0e6] * 3), step_s=0.05, rate=(0.0, 0.0, 0.1))
    found = _loads(built[0], "sat")
    force, torque = found["arm.joint_force"], found["arm.joint_torque"]
    assert force.time_s == pytest.approx(recorder.times() * 1.0e-9) and force.columns == ("x", "y", "z")
    expected = -4.0 * 0.1 ** 2 * 1.0
    assert force.data == pytest.approx(np.array([[expected, 0.0, 0.0]] * len(force.data)), abs=1e-5)
    assert np.abs(torque.data).max() < 1e-5


@pytest.mark.parametrize("kind", ["hinged", "sliding"])
def test_about_its_axis_a_joint_carries_what_its_motor_gives(kind):
    """The part of the load that the motor holds is the motor's own spring
    and damper, with the command of the step's end as Basilisk holds it."""
    pytest.importorskip("Basilisk")
    motor = dict(drive_frequency_hz=0.5)
    hinged = [_hinged("upper", moves=[[1.0, 10.0]], **motor),
              _hinged("fore", attached_to="upper", joint_position_b_m=[1.5, 0.0, 0.0], center_of_mass_b_m=[2.0, 0.0, 0.0],
                      moves=[[2.0, 20.0]], **motor)] if kind == "hinged" else []
    sliding = [_sliding("one", moves=[[1.0, 0.4]], **motor),
               _sliding("two", attached_to="one", moves=[[2.0, 0.3]], **motor)] if kind == "sliding" else []
    built, _recorder = _free_run(hinged, sliding, 15.0, 150.0, np.diag([30.0, 40.0, 35.0]), step_s=0.02, rate=(0.0, 0.01, 0.0))
    chain, found = built[0], _loads(built[0], "sat")
    names = ("theta", "thetaDot") if kind == "hinged" else ("rho", "rhoDot")
    for index, segment in enumerate(chain.segments):
        (q, qd), (r, rd) = ([np.asarray(getattr(recorder[index], name)).ravel() for name in names]
                            for recorder in (chain.state_recorders, chain.command_recorders))
        k, c = arms.spring_damper(chain.segments, index)
        dt = 0.02  # [s]; over a step the mean of the rate is the way, and that of the place is of Hermite's cubic
        mean, rate = (q[1:] + q[:-1]) / 2.0 - dt * np.diff(qd) / 12.0, np.diff(q) / dt
        motor = k * (r[1:] - mean) + c * (rd[1:] - rate)
        axis = np.asarray(segment.joint_axis_b) / np.linalg.norm(segment.joint_axis_b)
        load = found[f"{segment.name}.{'joint_torque' if kind == 'hinged' else 'joint_force'}"].data[1:] @ axis
        assert np.abs(motor).max() > 1e-3
        assert np.abs(load - motor).max() < 0.02 * np.abs(motor).max(), segment.name


def test_a_joint_carries_the_spacecraft_on_the_arm():
    """The force in each joint is what changes the momentum of everything
    outward of it: here from the motion of the segments and of the client
    itself, which the module does not read."""
    flight = _fly(_grip(frequency_hz=0.3), 30.0, _arm(0.5, moves=[[2.0, 15.0]]), step_s=0.05)
    found = _loads(flight.built[0], "tug")
    momentum = np.array([np.cumsum([m * v for m, _r, v, _h in flight.parts(at)[:0:-1]], axis=0) for at in range(len(flight.t))])
    dt = flight.t[1]
    for number, name in ((1, "fore"), (2, "upper")):  # the client is first in the sum, then the segments inward
        expected = np.linalg.norm(np.diff(momentum[:, number], axis=0) / dt, axis=1)
        force = np.linalg.norm(found[f"{name}.joint_force"].data[1:], axis=1)
        assert expected.max() > 1.0e-3 * _CLIENT_KG * 0.1
        assert np.abs(force - expected).max() < 0.03 * expected.max(), name


def test_a_released_spacecraft_no_longer_loads_the_joints():
    """After the arm lets go, its joints carry only the arm."""
    flight = _fly(_grip(release_at_s=10.0), 20.0, _arm(0.5), step_s=0.05)
    force = np.linalg.norm(_loads(flight.built[0], "tug")["upper.joint_force"].data, axis=1)
    assert force[flight.t < 9.9].max() > 10.0 * force[flight.t > 10.2].max()


def test_a_run_keeps_the_loads_at_the_record_interval():
    """The series are in the results at the interval of the records and in
    the list of the expected ones, with a lineage and a plot."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.lineage import lineage_of
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.plot_categories import categorize

    scenario = _scenario(grip=_grip(frequency_hz=0.1, damping_ratio=0.1), segments=_arm(0.5, moves=[[5.0, 10.0]]))
    scenario.spacecraft[0].sliding_segments = [_sliding(inertia_kg_m2=_diagonal(0.01, 0.2, 0.2))]
    scenario.sim_settings.duration_days = 20.0 / 86400.0
    scenario.sim_settings.dynamics_task_rate_s, scenario.sim_settings.record_interval_s = 0.02, 1.0
    scenario.validate()
    result = SimulationService(scenario).run()
    names = [name for name in expected_series_names(scenario) if ".joint_" in name]
    assert len(names) == 6 and set(names) <= set(result.series)
    for name in names:
        series = result.series[name]
        assert series.time_s == pytest.approx(np.arange(21.0)) and np.isfinite(series.data).all()
        assert lineage_of(name, scenario).module_class == "joint_loads.JointLoadsModule"
        assert categorize(name, series).title.startswith(("Force in the Joint", "Torque in the Joint"))

