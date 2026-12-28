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
"""A run with pulsed thrusters flies with rkf45 in place of rkf78
(``Scenario.run_integrator``, decisions TPI-1 to TPI-3).

rkf78 estimates its error from derivatives at the two ends of the step. A
pulse that starts with the step and ends inside it cancels there, so rkf78
gave each pulse the same strength, whatever its length.
"""

import logging

import numpy as np
import pytest

from spacemissionstudio.engine import scenario_checks
from spacemissionstudio.engine.scenario_explainer import simulation_summary
from spacemissionstudio.scenarios import catalog
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import ActuatorConfig


def _template(prefix: str):
    return load_scenario(next(catalog.TEMPLATES_DIR.glob(f"{prefix}*.json")))


@pytest.mark.parametrize("prefix", ["11_", "12_", "17_"])
def test_a_run_with_pulsed_thrusters_uses_rkf45_and_keeps_its_setting(prefix):
    """The three templates with thrusters choose rkf78 and run with rkf45;
    the scenario itself does not change."""
    scenario = _template(prefix)
    assert scenario.run_integrator() == "rkf45"
    assert scenario.sim_settings.integrator == "rkf78"


@pytest.mark.parametrize("chosen", ["euler", "rk2", "rkf45"])
def test_another_chosen_integrator_stays(chosen):
    """Only rkf78 has a stand-in: a user who chose another one gets it."""
    scenario = _template("11_")
    scenario.sim_settings.integrator = chosen
    assert scenario.run_integrator() == chosen


def test_only_simulated_thrusters_count():
    """A run without thrusters keeps rkf78, and so does an orbit-only run,
    which flies no thruster actuator."""
    assert _template("07_").run_integrator() == "rkf78"
    scenario = _template("01_")
    assert scenario.run_integrator() == "rkf78"
    scenario.spacecraft[0].actuators.append(ActuatorConfig(kind="thruster", name="thr-1"))
    scenario.simulation_mode = "orbit_only"
    assert not scenario.has_pulsed_thrusters()
    assert scenario.run_integrator() == "rkf78"


def test_explain_names_the_integrator_that_runs():
    """Explain gives rkf45, why, and rkf45's own tolerances."""
    from spacemissionstudio.config import registry

    rows = {name: value for name, value, _unit in simulation_summary(_template("11_")).settings}
    assert rows["Integrator"].startswith("RKF45 (instead of RKF78:")
    assert rows["Relative tolerance"] == f"{registry.value('dynamics.rkf45_relative_tolerance'):g}"


def test_problems_warns_about_rk2_with_pulsed_thrusters():
    """rk2 at a step short enough for the orbit still counts each short
    pulse as half a step, so Problems says so; without thrusters it is
    silent."""
    for prefix, expected in (("11_", 1), ("01_", 0)):
        scenario = _template(prefix)
        scenario.sim_settings.integrator = "rk2"
        scenario.sim_settings.dynamics_task_rate_s = 0.02  # [s] below checks.long_step_rk2_s
        found = [w for w in scenario_checks.scenario_warnings(scenario) if w.rule_id == "step.low_order"]
        assert len(found) == expected, prefix
        assert all("thruster pulse" in str(w) for w in found)


def _attitude_error_deg(step_s: float, duration_s: float) -> tuple[float, object]:
    """Template 11's attitude error [deg] at ``duration_s`` with its flight
    software at 0.5 s and the dynamics at ``step_s``, and the results."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("11_")
    scenario.sim_settings.dynamics_task_rate_s = step_s
    scenario.sim_settings.fsw_task_rate_s = 0.5
    scenario.sim_settings.record_interval_s = 0.5
    scenario.sim_settings.duration_days = duration_s / 86400.0
    results = SimulationService(scenario).run()
    sigma = next(series for name, series in results.series.items() if name.endswith("attitude_sigma_BN"))
    return float(np.degrees(4.0 * np.arctan(np.linalg.norm(sigma.data[-1])))), results


@pytest.mark.requires_basilisk
def test_template_11_points_as_with_a_ten_times_shorter_step(caplog):
    """At its own 0.5 s step, the attitude error after 60 s is that of a run
    with a 0.05 s step, within 0.05 deg; the log and the provenance name the
    integrator that ran."""
    with caplog.at_level(logging.INFO, logger="spacemissionstudio"):
        error_deg, results = _attitude_error_deg(0.5, 60.0)
    assert "uses the rkf45 integrator instead of rkf78" in caplog.text
    assert results.provenance.integrator == "rkf45"
    assert results.provenance.integrator_relative_tolerance == 1e-12
    reference_deg, _ = _attitude_error_deg(0.05, 60.0)
    assert reference_deg == pytest.approx(18.55, abs=0.05)
    assert error_deg == pytest.approx(reference_deg, abs=0.05)


@pytest.mark.requires_basilisk
def test_rkf78_itself_gives_the_pulses_the_wrong_strength(monkeypatch):
    """Why the stand-in exists: with rkf78 the same run is more than 10 deg
    off. When a Basilisk release corrects this, the stand-in can go."""
    monkeypatch.setattr("spacemissionstudio.schema.scenario.PULSE_INTEGRATORS", {})
    error_deg, results = _attitude_error_deg(0.5, 60.0)
    assert results.provenance.integrator == "rkf78"
    assert error_deg - 20.20 > 10.0


@pytest.mark.requires_basilisk
def test_the_build_journal_names_the_stand_in():
    """The journal's integrator entry gives RKF45, the setting it replaces
    and rkf45's tolerance parameters."""
    from spacemissionstudio.engine.service import SimulationService

    scenario = _template("17_")
    service = SimulationService(scenario, journal=True)
    service.build()
    name = scenario.spacecraft[0].name
    entry = service.journal.last(name, "integrator")
    assert entry.value == "svIntegratorRKF45"
    assert entry.detail.startswith("sim_settings.integrator (rkf78; rkf45 because")
    assert service.journal.last(name, "integrator.relTol").detail == "dynamics.rkf45_relative_tolerance"
