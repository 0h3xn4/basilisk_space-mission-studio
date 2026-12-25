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
"""The Prince-Dormand 8(7) integrator for long orbit-only runs
(``sim_settings.integrator = "dp87"``, schema 16, decisions LRI-1 to
LRI-6): its table, the scenario rules, its accuracy at long steps against
Kepler's solution and against a short step, the mid-step environment it
reads, and that the other integrators build as before."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import (GravityConfig, OrbitIC, Scenario, ScenarioValidationError,
                                                SimSettings, SpacecraftConfig, SpaceWeatherConfig, scenario_text)

_TESTS = Path(__file__).resolve().parent
_TEMPLATES = _TESTS.parent / "spacemissionstudio" / "scenarios" / "templates"
_TWO_BODY = _TESTS.parent / "spacemissionstudio" / "scenarios" / "two_body_validation.json"


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


# -- the scenario ----------------------------------------------------------------------------------

def test_dp87_is_an_integrator_for_orbit_only_runs():
    """An orbit-only scenario takes dp87; a full-attitude one is refused,
    naming orbit-only and rkf78 (decision LRI-4)."""
    scenario = _template("01")
    assert scenario.simulation_mode == "orbit_only"
    scenario.sim_settings.integrator = "dp87"
    scenario.sim_settings.dynamics_task_rate_s = 300.0  # [s]
    scenario.validate()

    attitude = _template("06")
    assert attitude.simulation_mode == "full_attitude"
    attitude.sim_settings.integrator = "dp87"
    with pytest.raises(ScenarioValidationError, match="orbit-only runs.*rkf78"):
        attitude.validate()


def test_the_step_from_15_to_16_only_sets_the_version():
    """A version 15 file opens as it was; dp87 needs version 16 (LRI-6)."""
    from spacemissionstudio.schema import migrations
    from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION

    data = json.loads(scenario_text(_template("01")))
    data["schema_version"] = 15
    assert migrations.MIGRATIONS[15](json.loads(json.dumps(data))) == {**data, "schema_version": 16}
    changes: list = []
    migrated = migrations.migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION >= 16
    assert {k: v for k, v in migrated.items() if k != "schema_version"} == \
        {k: v for k, v in data.items() if k != "schema_version"}


def test_a_dp87_scenario_saves_and_opens_with_its_integrator(tmp_path):
    """dp87 survives a save and a load."""
    from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION

    scenario = _template("01")
    scenario.sim_settings.integrator = "dp87"
    path = tmp_path / "dp87.json"
    path.write_text(scenario_text(scenario), encoding="utf-8")
    assert json.loads(path.read_text(encoding="utf-8"))["schema_version"] == CURRENT_SCHEMA_VERSION >= 16
    assert load_scenario(path).sim_settings.integrator == "dp87"


def test_the_long_step_check_has_its_own_limit_for_dp87():
    """With dp87 a 300 s step passes and one above
    ``checks.long_step_prince_dormand_s`` (600 s) is flagged; rkf78 keeps
    ``checks.long_step_s`` (60 s)."""
    from spacemissionstudio.engine.scenario_checks import scenario_warnings

    def step_findings(integrator, step_s):
        scenario = _template("01")
        scenario.sim_settings.integrator = integrator
        scenario.sim_settings.dynamics_task_rate_s = step_s
        return [w for w in scenario_warnings(scenario) if getattr(w, "rule_id", None) == "step.long"]

    assert step_findings("dp87", 300.0) == []
    assert step_findings("dp87", 600.0) == []
    flagged = step_findings("dp87", 900.0)
    assert len(flagged) == 1 and flagged[0].limit == "600 s"
    assert step_findings("rkf78", 300.0)[0].limit == "60 s"


def test_the_explainer_names_dp87_and_its_tolerances():
    """Explain's Simulation section names Prince-Dormand 8(7) and the dp87
    tolerance parameters' values."""
    from spacemissionstudio.config import registry
    from spacemissionstudio.engine import scenario_explainer

    scenario = _template("01")
    scenario.sim_settings.integrator = "dp87"
    rows = {name: value for name, value, _unit in scenario_explainer._simulation_settings(scenario)}
    assert rows["Integrator"] == "Prince-Dormand 8(7)"
    assert rows["Relative tolerance"] == f"{registry.default('dynamics.prince_dormand_relative_tolerance'):g}"
    assert rows["Absolute tolerance"] == f"{registry.default('dynamics.prince_dormand_absolute_tolerance'):g}"


# -- the table and the helpers ---------------------------------------------------------------------

@pytest.mark.requires_basilisk
def test_the_table_meets_its_order_conditions():
    """Row sums equal c to the rational approximations' 1e-17, b8 meets the
    quadrature conditions to order 8 at least and b7 to order 7 only: the
    propagated solution is the higher-order one."""
    from spacemissionstudio.engine import integrators

    conditions = integrators.order_conditions()
    assert conditions["row_sum_error"] < 1e-16
    assert conditions["b8_quadrature_order"] >= 8
    assert conditions["b7_quadrature_order"] == 7


def test_rotated_turns_a_spinning_frame_exactly():
    """An Earth-like frame spinning about +Z: the orientation moved by a
    half step of 900 s is the rotation by omega * 900 s, orthonormal to
    1e-15 (the one-step re-orthonormalisation left 1e-5 here, decision
    LRI-2)."""
    from spacemissionstudio.engine import planet_rotation

    def r3(angle):
        c, s = math.cos(angle), math.sin(angle)
        return np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])

    omega = 7.2921159e-5  # [rad/s]
    theta = 1.234  # [rad]
    dcm = r3(theta)
    rate = omega * np.array([[-math.sin(theta), math.cos(theta), 0.0],
                             [-math.cos(theta), -math.sin(theta), 0.0], [0.0, 0.0, 0.0]])
    for shift_s in (-900.0, 450.0):  # [s]
        moved = planet_rotation.rotated(dcm, rate, shift_s)
        assert np.abs(moved - r3(theta + omega * shift_s)).max() < 1e-14
        assert np.abs(moved @ moved.T - np.eye(3)).max() < 1e-15
    linear = planet_rotation._nearest_rotation(dcm + rate * -900.0)
    assert np.abs(linear @ linear.T - np.eye(3)).max() > 1e-7  # what the exact turn replaces


@pytest.mark.requires_basilisk
@pytest.mark.parametrize("eccentricity", [0.001, 0.7, 1.5])
def test_kepler_shift_matches_basilisks_kepler(eccentricity):
    """The universal-anomaly Kepler shift agrees with Basilisk's
    orbitalMotion (mean anomaly advanced, elements back to a state) for a
    circle, an ellipse and a hyperbola, to a millimetre."""
    from Basilisk.utilities import orbitalMotion as om

    from spacemissionstudio.engine.mid_step import kepler_shift

    mu = 3.986004415e14  # [m^3/s^2]
    oe = om.ClassicElements()
    oe.a = 7.0e6 if eccentricity < 1.0 else -2.0e7  # [m]
    oe.e, oe.i, oe.Omega, oe.omega, oe.f = eccentricity, 0.9, 0.7, 0.5, 0.3
    r0, v0 = om.elem2rv(mu, oe)
    dt = 300.0  # [s]
    r1, v1 = kepler_shift(np.array(r0), np.array(v0), mu, dt)
    n = math.sqrt(mu / abs(oe.a) ** 3)  # [rad/s]
    moved = om.ClassicElements()
    moved.a, moved.e, moved.i, moved.Omega, moved.omega = oe.a, oe.e, oe.i, oe.Omega, oe.omega
    if eccentricity < 1.0:
        moved.f = om.E2f(om.M2E(om.E2M(om.f2E(oe.f, oe.e), oe.e) + n * dt, oe.e), oe.e)
    else:
        moved.f = om.H2f(om.N2H(om.H2N(om.f2H(oe.f, oe.e), oe.e) + n * dt, oe.e), oe.e)
    r_ref, v_ref = om.elem2rv(mu, moved)
    assert np.linalg.norm(r1 - np.array(r_ref)) < 1e-3  # [m]
    assert np.linalg.norm(v1 - np.array(v_ref)) < 1e-6  # [m/s]
    r_same, v_same = kepler_shift(np.array(r0), np.array(v0), mu, 0.0)
    assert np.array_equal(r_same, np.array(r0)) and np.array_equal(v_same, np.array(v0))


# -- runs ------------------------------------------------------------------------------------------

def _kepler_error_m(integrator, step_s, days=1.0):
    """[m] the largest distance between a two-body run and Kepler's solution
    (the mean anomaly wrapped to one turn, so Basilisk's M2E converges on
    long runs)."""
    from Basilisk.utilities import orbitalMotion as om

    def _analytical_state_at(mu, oe0, elapsed_s):
        mean = om.E2M(om.f2E(oe0.f, oe0.e), oe0.e) + math.sqrt(mu / oe0.a ** 3) * elapsed_s  # [rad]
        oe = om.ClassicElements()
        oe.a, oe.e, oe.i, oe.Omega, oe.omega = oe0.a, oe0.e, oe0.i, oe0.Omega, oe0.omega
        oe.f = om.E2f(om.M2E(math.fmod(mean, 2.0 * math.pi), oe0.e), oe0.e)
        return om.elem2rv(mu, oe)

    from spacemissionstudio.engine.service import SimulationService

    scenario = load_scenario(_TWO_BODY)
    scenario.simulation_mode = "orbit_only"
    scenario.sim_settings.integrator = integrator
    scenario.sim_settings.dynamics_task_rate_s = step_s  # [s]
    scenario.sim_settings.duration_days = days  # [day]
    scenario.sim_settings.record_interval_s = max(step_s, 600.0)  # [s]
    scenario.validate()
    service = SimulationService(scenario)
    result = service.run()
    mu = service.mu or 3.98600436e14  # [m^3/s^2] the Earth GM a run uses; a segmented run keeps none on the service
    orbit = scenario.spacecraft[0].orbit
    oe0 = om.ClassicElements()
    oe0.a = orbit.semi_major_axis_km * 1000.0  # [m]
    oe0.e = orbit.eccentricity
    oe0.i, oe0.Omega = math.radians(orbit.inclination_deg), math.radians(orbit.raan_deg)
    oe0.omega, oe0.f = math.radians(orbit.arg_periapsis_deg), math.radians(orbit.true_anomaly_deg)
    position = result.series[f"{scenario.spacecraft[0].name}.position_N"]
    return max(float(np.linalg.norm(position.data[i] - np.array(_analytical_state_at(mu, oe0, float(t))[0])))
               for i, t in enumerate(position.time_s))


@pytest.mark.requires_basilisk
def test_dp87_keeps_a_two_body_orbit_at_long_steps():
    """One two-body day against Kepler's solution: dp87 is within 0.5 m at
    600 s and 1800 s steps, where rkf78 is 11 m and 8.6 km off (audit E3,
    the reason for ``checks.long_step_s``)."""
    assert _kepler_error_m("dp87", 600.0) < 0.5  # [m]
    assert _kepler_error_m("dp87", 1800.0) < 0.5  # [m]
    assert _kepler_error_m("rkf78", 1800.0) > 1000.0  # [m]


def _leo_run(integrator, step_s, days):
    """A 700 km Sun-synchronous orbit with degree-4 gravity, exponential
    drag, SRP and the Sun: its positions [m]."""
    from spacemissionstudio.engine.service import SimulationService

    spacecraft = SpacecraftConfig(name="s", enable_drag=True, enable_srp=True, orbit=OrbitIC(
        type="classical_elements", semi_major_axis_km=7078.0, eccentricity=0.001,  # [km]
        inclination_deg=98.19,  # [deg]
        raan_deg=30.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0))
    scenario = Scenario(name="leo", epoch_utc="2030-03-01T00:00:00", simulation_mode="orbit_only",
                        spacecraft=[spacecraft],
                        gravity=GravityConfig(central_body="earth", central_body_degree=4,
                                              third_body_perturbers=["sun"]),
                        space_weather=SpaceWeatherConfig(atmosphere_model="exponential"),
                        sim_settings=SimSettings(duration_days=days, dynamics_task_rate_s=step_s,  # [day], [s]
                                                 integrator=integrator, record_interval_s=1800.0))  # [s]
    scenario.validate()
    result = SimulationService(scenario).run()
    return result.series["s.position_N"].data


@pytest.mark.requires_basilisk
def test_the_adaptive_integrators_stay_close_to_a_short_step():
    """Two days of a perturbed LEO orbit against dp87 at a 10 s step. With
    the mid-step eclipse and density (engine.mid_step), rkf78 at 60 s, the
    step today's long runs use, is within 1 m (measured 0.16 m; 13.9 m with
    the start-of-step state, decision MSE-1), and dp87 at 300 s within 20 m
    (measured 7.3 m; it drifted further than rkf78 at 60 s without the
    mid-step state, decision LRI-2). rkf45 at 10 s is within 0.5 m
    (measured 0.06 m; 2.2 m with the start-of-step state, decision MSE-4),
    and at 60 s within 1 m with its own tolerance (measured 0.05 m; 13.0 m
    at rkf78's 1e-10, decision RKT-1)."""
    days = 2.0  # [day]
    reference = _leo_run("dp87", 10.0, days)
    dp87_off = float(np.linalg.norm(_leo_run("dp87", 300.0, days) - reference, axis=1).max())  # [m]
    rkf78_off = float(np.linalg.norm(_leo_run("rkf78", 60.0, days) - reference, axis=1).max())  # [m]
    rkf45_off = float(np.linalg.norm(_leo_run("rkf45", 10.0, days) - reference, axis=1).max())  # [m]
    rkf45_long_off = float(np.linalg.norm(_leo_run("rkf45", 60.0, days) - reference, axis=1).max())  # [m]
    assert rkf78_off < 1.0, rkf78_off
    assert dp87_off < 20.0, dp87_off
    assert rkf45_off < 0.5, rkf45_off
    assert rkf45_long_off < 1.0, rkf45_long_off


@pytest.mark.requires_basilisk
def test_the_adaptive_integrators_build_the_mid_step_environment():
    """dp87, rkf78 and rkf45 give the eclipse model and the atmosphere the
    mid-step state (decisions LRI-2, MSE-1, MSE-4); only dp87 has the exact
    mid-step orientation. rk2 builds as before (no mid-step state, the
    one-step orientation), so its results do not change."""
    from spacemissionstudio.engine.service import SimulationService

    for integrator, mid_step, exact in (("rk2", False, False), ("rkf45", True, False), ("rkf78", True, False),
                                         ("dp87", True, True)):
        scenario = _template("42")  # orbit only, drag
        scenario.gravity.third_body_perturbers = ["sun"]
        scenario.spacecraft[0].enable_srp = True
        scenario.sim_settings.integrator = integrator
        scenario.sim_settings.duration_days = 0.01  # [day]
        service = SimulationService(scenario)
        service.build()
        assert [module.exact for module in service._planet_orientation_modules] == \
            [exact] * len(service._planet_orientation_modules)
        assert sorted(service._mid_step_states) == ([scenario.spacecraft[0].name] if mid_step else [])


@pytest.mark.requires_basilisk
def test_a_dp87_run_records_its_integrator_and_tolerances():
    """The run's provenance names dp87 with the dp87 tolerance parameters;
    a project configuration that sets them is recorded."""
    from spacemissionstudio.config import registry
    from spacemissionstudio.config.registry import Configuration
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("01")
    scenario.sim_settings.integrator = "dp87"
    scenario.sim_settings.dynamics_task_rate_s = 300.0  # [s]
    scenario.sim_settings.duration_days = 0.1  # [day]
    provenance = SimulationService(scenario).run().provenance
    assert provenance.integrator == "dp87"
    assert provenance.integrator_relative_tolerance == registry.default("dynamics.prince_dormand_relative_tolerance")
    assert provenance.integrator_absolute_tolerance == registry.default("dynamics.prince_dormand_absolute_tolerance")
    scenario.configuration = Configuration({"dynamics.prince_dormand_relative_tolerance": 1e-9})
    assert SimulationService(scenario).run().provenance.integrator_relative_tolerance == 1e-9


@pytest.mark.requires_basilisk
def test_an_rkf45_run_takes_its_own_tolerances():
    """rkf45 runs at its own tolerance parameters, not rkf78's (decision
    RKT-1): the provenance records them, a project configuration that sets
    them is recorded, and rkf78's parameter leaves an rkf45 run alone."""
    from spacemissionstudio.config import registry
    from spacemissionstudio.config.registry import Configuration
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("01")
    scenario.sim_settings.integrator = "rkf45"
    scenario.sim_settings.duration_days = 0.01  # [day]
    provenance = SimulationService(scenario).nominal_provenance()
    assert provenance.integrator_relative_tolerance == registry.default("dynamics.rkf45_relative_tolerance") == 1e-12
    assert provenance.integrator_absolute_tolerance == registry.default("dynamics.rkf45_absolute_tolerance")
    scenario.configuration = Configuration({"dynamics.integrator_relative_tolerance": 1e-9})
    service = SimulationService(scenario, journal=True)
    service.build(initialize=False)
    relative = service.journal.last(scenario.spacecraft[0].name, "integrator.relTol")
    assert (relative.value, relative.detail) == (1e-12, "dynamics.rkf45_relative_tolerance")
    assert service.journal.last(scenario.spacecraft[0].name, "integrator.absTol").detail == \
        "dynamics.rkf45_absolute_tolerance"
    scenario.configuration = Configuration({"dynamics.rkf45_relative_tolerance": 1e-9})
    assert SimulationService(scenario).nominal_provenance().integrator_relative_tolerance == 1e-9


@pytest.mark.requires_basilisk
def test_a_dp87_run_longer_than_one_segment_runs_on():
    """A 101-day two-body run with dp87 at 1800 s crosses the segment
    boundary (engine.long_run) and stays within 100 m of Kepler's solution
    (measured 50 m; rkf78 at 60 s was 62 m off over the same span, the
    error of both growing with the square of the time)."""
    assert _kepler_error_m("dp87", 1800.0, days=101.0) < 100.0  # [m]
