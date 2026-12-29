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
"""Schema 43 (decisions MB-25 to MB-29): the guided approach that
spacecraft 2 of a docking flies to the port. The checks compare with hand
calculations: the way of the path, the frame of a turning port, the force
that holds a place above an orbiting spacecraft, the rocket equation.
"""

from __future__ import annotations

import copy
import json
import math

import numpy as np
import pytest

from spacemissionstudio.engine import approach
from spacemissionstudio.engine import docking as docking_engine
from spacemissionstudio.schema.docking import ApproachConfig
from spacemissionstudio.schema.scenario import ScenarioValidationError, parse_scenario_text, scenario_text
from tests.test_docking import _TEMPLATES, _docking, _scenario

GM = 398600.436e9  # [m^3/s^2] the Earth's, as Basilisk's gravBodyFactory gives it


def _approaching(duration_s=700.0, ahead_m=15.0, docking_changes=None, **changes):
    """The satellite "tug" flies to the port on the upper side of "client",
    which keeps its axis 1 up (hillPoint)."""
    values = dict(start_s=20.0, standoff_m=4.0, transfer_speed_m_s=0.1, hold_s=80.0, closing_speed_m_s=0.05,
                  max_force_n=2.0, frequency_hz=0.02)
    config = _docking("port", "client", "tug", frequency_hz=0.05,
                      port_1_b_m=[1.5, 0.0, 0.0], axis_1_b=[1.0, 0.0, 0.0], up_1_b=[0.0, 0.0, 1.0],
                      port_2_b_m=[1.0, 0.1, 0.0], axis_2_b=[1.0, 0.0, 0.0], up_2_b=[0.0, 0.0, 1.0],
                      approach=ApproachConfig(**{**values, **changes}), **{"starts_docked": False, **(docking_changes or {})})
    scenario = _scenario(config)
    tug, client = scenario.spacecraft
    tug.station_keeping = None
    client.orbit = copy.deepcopy(tug.orbit)
    client.orbit.true_anomaly_deg += math.degrees(ahead_m / (tug.orbit.semi_major_axis_km * 1.0e3))
    scenario.sim_settings.duration_days = duration_s / 86400.0
    scenario.sim_settings.record_interval_s = 1.0
    return scenario


# -- without Basilisk ---------------------------------------------------------------

def test_an_approach_round_trips_and_is_left_out_when_unset():
    """An approach comes back unchanged from the saved text, and a docking
    without one saves no field of it."""
    scenario = _approaching()
    scenario.validate()
    assert parse_scenario_text(scenario_text(scenario), "test").dockings == scenario.dockings
    assert "approach" not in scenario_text(_scenario(_docking()))


def test_the_step_from_42_only_sets_the_version():
    """The migration to schema 43 changes only the version number."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 42
    assert migrations.MIGRATIONS[42](copy.deepcopy(data)) == {**data, "schema_version": 43}


@pytest.mark.parametrize("changes, match", [
    ({"standoff_m": 0.0}, "standoff_m"),
    ({"start_s": -1.0}, "start_s"),
    ({"transfer_speed_m_s": 0.0}, "transfer_speed_m_s"),
    ({"closing_speed_m_s": 0.0}, "closing_speed_m_s"),
    ({"max_force_n": 0.0}, "max_force_n"),
    ({"frequency_hz": -0.1}, "frequency_hz"),
    ({"isp_s": 0.0}, "isp_s"),
    ({"hold_s": -1.0}, "hold_s"),
])
def test_an_approach_that_cannot_be_flown_is_refused(changes, match):
    """A value that no approach can have is refused with its name."""
    with pytest.raises(ScenarioValidationError, match=match):
        _approaching(**changes).validate()


def test_an_approach_needs_an_attitude_control_and_no_other_thrust():
    """The spacecraft that flies must be able to turn, must start apart,
    and must not have an orbit control that works against the approach."""
    scenario = _approaching()
    scenario.spacecraft[0].fsw_mode = None
    with pytest.raises(ScenarioValidationError, match="fsw_mode"):
        scenario.validate()
    with pytest.raises(ScenarioValidationError, match="starts_docked"):
        _approaching(docking_changes={"starts_docked": True}).validate()
    scenario = _approaching()
    scenario.spacecraft[0].station_keeping = _scenario(_docking()).spacecraft[0].station_keeping
    with pytest.raises(ScenarioValidationError, match="station_keeping"):
        scenario.validate()


def test_the_path_is_smooth_and_ends_at_the_port():
    """The way has the place and the speed of its start, waits at the
    standoff point, never jumps, and reaches the port at the closing speed."""
    config = ApproachConfig(standoff_m=5.0, transfer_speed_m_s=0.1, hold_s=30.0, closing_speed_m_s=0.05)
    place, speed = np.array([20.0, -3.0, 4.0]), np.array([0.02, -0.01, 0.0])
    path = approach.Path(config, place, speed, 0.01)
    first = path.at(0.0)
    np.testing.assert_allclose(first[0], place)
    np.testing.assert_allclose(first[1], speed, atol=1e-15)
    np.testing.assert_allclose(path.at(path.transfer_s + 10.0)[0], [5.0, 0.0, 0.0])
    end_s = path.close_s + 0.5 * path.ramp_s + 5.0 / 0.05  # [s] the ramp takes half its time of the way at full speed
    np.testing.assert_allclose(path.at(end_s - 1e-6)[0], 0.0, atol=1e-6)
    np.testing.assert_allclose(path.at(end_s - 1e-6)[1], [-0.05, 0.0, 0.0])
    t = np.linspace(0.0, end_s - 0.01, 20001)
    places, speeds, accelerations = (np.array(column) for column in zip(*(path.at(value) for value in t)))
    step = t[1] - t[0]
    np.testing.assert_allclose(np.gradient(places, step, axis=0)[2:-2], speeds[2:-2], atol=1e-5)
    # the acceleration steps where a part begins or ends, so compare its integral
    np.testing.assert_allclose(speeds[0] + np.cumsum(accelerations, axis=0)[-1] * step, speeds[-1], atol=1e-4)
    assert np.linalg.norm(speeds, axis=1).max() <= 0.1 * 1.1  # the speed at the start adds a little
    assert np.linalg.norm(accelerations, axis=1).max() <= approach.PATH_SHARE * 0.01 * 1.05


def test_the_frame_of_the_port_turns_with_spacecraft_1():
    """A place and a speed seen from the turning port give the state that
    the reference makes of them, and a point at rest in that frame moves on
    a circle."""
    config = _docking("port", "client", "tug", port_1_b_m=[1.0, 0.2, 0.0], axis_1_b=[0.0, 1.0, 0.0],
                      up_1_b=[0.0, 0.0, 1.0], port_2_b_m=[0.3, 0.0, -0.4])
    turn = docking_engine._port_axes([1.0, 1.0, 0.3], [0.0, 0.2, 1.0])  # any attitude
    omega = np.array([0.01, -0.02, 0.03])  # [rad/s]
    r_1, v_1 = np.array([7.0e6, 1.0, 2.0]), np.array([0.0, 7.5e3, 3.0])
    place, speed = np.array([6.0, -1.0, 2.0]), np.array([0.01, 0.02, -0.03])
    r_2, v_2, _ = approach.reference(config, place, speed, np.zeros(3), r_1, v_1, np.zeros(3), turn, omega)
    seen, moves = approach.seen_from_port(config, r_1, v_1, turn, omega, r_2, v_2)
    np.testing.assert_allclose(seen, place, atol=1e-8)
    np.testing.assert_allclose(moves, speed, atol=1e-10)
    r_2, v_2, a_2 = approach.reference(config, place, np.zeros(3), np.zeros(3), r_1, v_1, np.zeros(3), turn, omega)
    arm, spin = r_2 - r_1, turn.T @ omega
    np.testing.assert_allclose(v_2 - v_1, np.cross(spin, arm), atol=1e-9)
    np.testing.assert_allclose(a_2, np.cross(spin, np.cross(spin, arm)), atol=1e-12)


def test_the_propellant_is_that_of_the_rocket_equation():
    """100 kg with 220 s of specific impulse and 10 m/s."""
    assert approach.propellant_kg(100.0, 10.0, 220.0) == pytest.approx(
        100.0 * (1.0 - math.exp(-10.0 / (220.0 * 9.80665))))


def test_the_checks_name_a_long_step_and_a_late_start():
    """The Issues list has the step that the run refuses and the approach
    that never starts, and no longer warns of two attitude controls."""
    def rules(scenario):
        return {finding.rule.rule_id for finding in [*docking_engine.findings(scenario), *approach.findings(scenario)]}

    assert rules(_approaching()) == set()
    assert rules(_approaching(frequency_hz=0.2)) == {"docking.approach_step"}
    assert rules(_approaching(start_s=800.0)) == {"docking.late_approach"}


# -- with Basilisk ------------------------------------------------------------------

@pytest.fixture(scope="module")
def flight():
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.service import SimulationService

    scenario = _approaching()
    _upright(scenario.spacecraft[1])
    scenario.validate()
    return scenario, SimulationService(scenario).run()


def _upright(craft):
    """``craft`` starts as its mode hillPoint keeps it: axis 1 up, axis 3
    along the angular momentum, one turn per orbit."""
    from Basilisk.utilities import RigidBodyKinematics, macros, orbitalMotion

    found, orbit = orbitalMotion.ClassicElements(), craft.orbit
    found.a, found.e = orbit.semi_major_axis_km * 1.0e3, orbit.eccentricity
    found.i, found.Omega, found.omega, found.f = (value * macros.D2R for value in (
        orbit.inclination_deg, orbit.raan_deg, orbit.arg_periapsis_deg, orbit.true_anomaly_deg))
    r, v = (np.array(x) for x in orbitalMotion.elem2rv(GM, found))
    up, normal = r / np.linalg.norm(r), np.cross(r, v) / np.linalg.norm(np.cross(r, v))
    craft.sigma_bn_init = [float(x) for x in RigidBodyKinematics.C2MRP(np.array([up, np.cross(normal, up), normal]))]
    craft.omega_bn_b_init_rad_s = [0.0, 0.0, math.sqrt(GM / found.a ** 3)]


def _leaf(result, name):
    series = result.series[f"docking.port.{name}"]
    return np.asarray(series.time_s), np.asarray(series.data)[:, 0]


def test_the_spacecraft_flies_to_the_port_and_joins(flight):
    """It waits at the standoff point, comes in at the closing speed with
    its port to the other one, and joins; then its thrust and its attitude
    control let go."""
    _, result = flight
    t, joined = _leaf(result, "joined")
    _, gap = _leaf(result, "gap")
    _, angle = _leaf(result, "misalignment")
    at = int(np.argmax(joined))
    assert joined[at:].min() == 1.0 and 0 < at < len(t) - 100
    waits = np.flatnonzero(np.abs(gap[:at] - 4.0) < 0.01)
    assert len(waits) > 60  # [s] of the 80 s, while the rest of the error of the transfer decays
    before = slice(at - 20, at - 2)
    assert np.gradient(gap, t)[before] == pytest.approx(-0.05, abs=0.003)
    assert angle[before].max() < 0.1 and gap[at + 150:].max() < 2e-3
    force_t, force = _leaf(result, "approach_force")
    assert force.max() <= 2.0 + 1e-9 and force[force_t > t[at] + 1.0].max() == 0.0
    assert force[force_t < 20.0].max() == 0.0


def test_the_wait_above_the_port_takes_the_force_of_the_orbit(flight):
    """A place that turns with a spacecraft on a circular orbit, the
    distance x above its center, is on no orbit: it takes the acceleration
    3 n^2 x (Clohessy and Wiltshire)."""
    scenario, result = flight
    t, gap = _leaf(result, "gap")
    _, joined = _leaf(result, "joined")
    waits = np.flatnonzero((np.abs(gap - 4.0) < 0.01) & (joined == 0.0))
    late = waits[int(0.6 * len(waits)):int(0.85 * len(waits))]
    force_t, force = _leaf(result, "approach_force")
    held = np.interp(t[late], force_t, force).mean()
    n = math.sqrt(GM / (scenario.spacecraft[0].orbit.semi_major_axis_km * 1.0e3) ** 3)  # [rad/s]
    above = 4.0 + 1.5 + 1.0  # [m] the wait and the two ports
    assert held == pytest.approx(scenario.spacecraft[0].dry_mass_kg * 3.0 * n * n * above, rel=0.1)


def test_the_propellant_follows_the_force(flight):
    """The velocity change is the integral of the force over the mass, and
    the propellant follows from it."""
    scenario, result = flight
    t, force = _leaf(result, "approach_force")
    _, delta_v = _leaf(result, "approach_delta_v")
    _, used = _leaf(result, "approach_propellant")
    mass = scenario.spacecraft[0].dry_mass_kg
    whole = np.concatenate([[0.0], np.cumsum(force[:-1] * np.diff(t))]) / mass
    np.testing.assert_allclose(delta_v, whole, atol=1e-9)
    np.testing.assert_allclose(used, approach.propellant_kg(mass, delta_v, 220.0))


def test_the_approach_has_its_series_and_the_script_builds_the_same(flight):
    """Each expected series is there with a lineage, and the calls of the
    exported script build the approach as the app does."""
    from spacemissionstudio.engine import script_calls, script_export
    from spacemissionstudio.engine.lineage import lineage_of
    from spacemissionstudio.engine.series_names import expected_series_names

    scenario, result = flight
    expected = {name for name in expected_series_names(scenario) if name.startswith("docking.")}
    assert expected == {name for name in result.series if name.startswith("docking.")}
    assert lineage_of("docking.port.approach_force", scenario).producer == "sms_module"
    assert lineage_of("docking.port.approach_propellant", scenario).derived_from == ("docking.port.approach_delta_v",)
    text = script_export.export(scenario, _TEMPLATES, "approach.json")
    assert text.count("= approach.guidance_module(") == text.count("= approach.thrust_module(") == 1
    namespace = {"__name__": "approach_script"}
    exec(compile(text, "approach_script.py", "exec"), namespace)
    report = script_calls.check_build(namespace["build_basilisk"](), namespace["scenario_from_values"](), _TEMPLATES)
    assert report.ok, report.differences
    assert report.modules_not_shown == []


def test_a_release_gives_the_spacecraft_its_own_guidance_back():
    """After the separation the approach does not start again, and the
    spacecraft points as its own mode says."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.service import SimulationService

    scenario = _approaching(duration_s=900.0, docking_changes={"release_at_s": 650.0, "separation_speed_m_s": 0.1})
    _upright(scenario.spacecraft[1])
    scenario.validate()
    result = SimulationService(scenario).run()
    t, joined = _leaf(result, "joined")
    assert joined[(t > 600.0) & (t < 645.0)].min() == 1.0 and joined[t > 652.0].max() == 0.0
    force_t, force = _leaf(result, "approach_force")
    assert force[force_t > 652.0].max() == 0.0
    _, gap = _leaf(result, "gap")
    assert gap[-1] > 10.0
    _, angle = _leaf(result, "misalignment")
    assert angle[-1] > 5.0  # the Sun is not where the port was


def test_a_step_that_the_control_cannot_take_is_refused():
    """The run says so before it starts."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.engine.service_errors import SimulationServiceError

    with pytest.raises(SimulationServiceError, match="too long for the position control"):
        SimulationService(_approaching(frequency_hz=0.2)).run()
