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
"""Task rates for the environment and the attitude flight software
(``sim_settings.environment_task_rate_s`` and ``fsw_task_rate_s``,
schema 27, transparency slices TR-R4-04 to TR-R4-09, decisions TRATE-1 to
TRATE-6): the scenario rules, the schema step, the tasks the build makes
and what goes in them, a run with the rates against one without, the
flight-software export and SIL rate, and that an empty or equal rate
builds and runs exactly as before."""

import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import ScenarioValidationError, load_scenario
from spacemissionstudio.schema.scenario import SimSettings, scenario_text

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _short(prefix, duration_s=600.0, environment=None, fsw=None):
    """The template, ``duration_s`` long [s], with the two rates."""
    scenario = _template(prefix)
    scenario.mission_sequence = []
    scenario.sim_settings.duration_days = duration_s / 86400.0  # [day]
    scenario.sim_settings.environment_task_rate_s = environment
    scenario.sim_settings.fsw_task_rate_s = fsw
    scenario.validate()
    return scenario


# -- the scenario ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("rate", [None, 10.0, 20.0, 600.0, 86400.0])
def test_empty_or_whole_steps_are_accepted(rate):
    """Empty, the dynamics step itself and whole numbers of steps up to a
    day are valid rates (TRATE-1)."""
    SimSettings(dynamics_task_rate_s=10.0, environment_task_rate_s=rate, fsw_task_rate_s=rate).validate()


@pytest.mark.parametrize("name", ["environment_task_rate_s", "fsw_task_rate_s"])
@pytest.mark.parametrize("rate, rule", [(5.0, "from the dynamics step"), (15.0, "whole number of dynamics steps"),
                                        (90000.0, "from the dynamics step"), (float("nan"), "number of seconds")])
def test_a_rate_below_the_step_or_between_steps_is_refused(name, rate, rule):
    """A rate below the dynamics step, or not a whole number of steps, is
    refused with its rule (TRATE-1)."""
    settings = SimSettings(dynamics_task_rate_s=10.0)
    setattr(settings, name, rate)
    with pytest.raises(ScenarioValidationError, match=rule):
        settings.validate()


def test_a_rate_makes_a_task_only_when_longer_than_the_step():
    """A rate makes a task of its own only when it is longer than the
    dynamics step; an empty rate means every step (TRATE-2)."""
    settings = SimSettings(dynamics_task_rate_s=0.5)
    assert not settings.separate_task(None) and not settings.separate_task(0.5)
    assert settings.separate_task(1.0)
    settings.environment_task_rate_s, settings.fsw_task_rate_s = 2.0, None
    assert settings.environment_rate_s() == 2.0 and settings.fsw_rate_s() == 0.5


def test_the_rates_are_written_only_when_set(tmp_path):
    """A scenario without rates saves as before (no new keys); one with
    them keeps them through a save and a load."""
    scenario = _template("23")
    assert "environment_task_rate_s" not in json.loads(scenario_text(scenario))["sim_settings"]
    scenario.sim_settings.environment_task_rate_s = 60.0
    scenario.sim_settings.fsw_task_rate_s = 5.0
    path = tmp_path / "rates.json"
    path.write_text(scenario_text(scenario), encoding="utf-8")
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["sim_settings"]["environment_task_rate_s"] == 60.0 and saved["schema_version"] >= 27
    loaded = load_scenario(path)
    assert (loaded.sim_settings.environment_task_rate_s, loaded.sim_settings.fsw_task_rate_s) == (60.0, 5.0)


def test_the_step_from_26_to_27_only_sets_the_version():
    """A version 26 file opens as it was (TRATE-1)."""
    from spacemissionstudio.schema import migrations
    from spacemissionstudio.schema.base import CURRENT_SCHEMA_VERSION

    data = json.loads(scenario_text(_template("01")))
    data["schema_version"] = 26
    assert migrations.MIGRATIONS[26](json.loads(json.dumps(data))) == {**data, "schema_version": 27}
    changes: list = []
    migrated = migrations.migrate(json.loads(json.dumps(data)), changes)
    assert changes == [] and migrated["schema_version"] == CURRENT_SCHEMA_VERSION >= 27


# -- the build -------------------------------------------------------------------------------------------------


def _tasks(scenario):
    from spacemissionstudio.engine.service import SimulationService

    service = SimulationService(scenario)
    service.build(initialize=False)
    return service, {task.Name: task for task in service.scSim.TaskList}


def _tags(task):
    return [str(getattr(model, "ModelTag", "")) for model in task.TaskModels]


@pytest.mark.requires_basilisk
def test_without_rates_there_is_one_task():
    """Without rates the build makes one task, as before (TRATE-2)."""
    service, tasks = _tasks(_short("23"))
    assert list(tasks) == ["dynTask"]
    assert service.env_task_name == service.fsw_task_name == service.dyn_task_name == "dynTask"


@pytest.mark.requires_basilisk
def test_an_equal_rate_keeps_one_task():
    """Rates equal to the dynamics step make no task of their own (TRATE-2)."""
    scenario = _short("23")
    step = scenario.sim_settings.dynamics_task_rate_s
    scenario.sim_settings.environment_task_rate_s = scenario.sim_settings.fsw_task_rate_s = step
    assert list(_tasks(scenario)[1]) == ["dynTask"]


@pytest.mark.requires_basilisk
def test_the_environment_and_the_flight_software_get_their_own_tasks():
    """Template 23 (albedo, eclipse, magnetic torque bars, wheels): the
    environment's models in envTask, the attitude flight software in
    fswTask, sensors and actuators stay with the dynamics (TRATE-2,
    TRATE-3)."""
    from Basilisk.utilities import macros

    _, tasks = _tasks(_short("23", environment=6.0, fsw=3.0))
    assert set(tasks) == {"dynTask", "envTask", "fswTask"}
    assert int(tasks["envTask"].TaskData.TaskPeriod) == macros.sec2nano(6.0)
    assert int(tasks["fswTask"].TaskData.TaskPeriod) == macros.sec2nano(3.0)
    env, fsw, dyn = _tags(tasks["envTask"]), _tags(tasks["fswTask"]), _tags(tasks["dynTask"])
    assert "eclipse" in env
    assert any("albedo" in tag.lower() for tag in env)
    assert any(tag.endswith("mrpFeedback") for tag in fsw)
    assert any("mtbMomentumManagement" in tag for tag in fsw) and any("tamComm" in tag for tag in fsw)
    assert any("mtbEffector" in tag for tag in dyn) and any("desatTAM" in tag for tag in dyn)
    assert not any(tag.endswith("mrpFeedback") for tag in dyn) and "eclipse" not in dyn
    assert any("SimpleNav" in tag or "simpleNav" in tag for tag in dyn)


@pytest.mark.requires_basilisk
def test_the_dynamics_process_runs_dynamics_then_environment_then_flight_software():
    """On a shared tick the dynamics task runs first (TRATE-1): the
    environment and the flight software have lower priorities."""
    from spacemissionstudio.engine import service as service_module

    assert service_module.ENVIRONMENT_TASK_PRIORITY < -1
    assert service_module.FSW_TASK_PRIORITY < service_module.ENVIRONMENT_TASK_PRIORITY


@pytest.mark.requires_basilisk
def test_the_drag_environment_moves_to_its_task_with_its_mid_step_state():
    """Template 42 (tabular atmosphere, drag, rkf78): the atmosphere, its
    geodetic proxy and the mid-step state in envTask, the mid-step state
    moved half the environment's step (TRATE-2)."""
    service, tasks = _tasks(_short("42", environment=60.0))
    env = _tags(tasks["envTask"])
    assert "tabularAtmosphere" in env and any(tag.startswith("midStepState_") for tag in env)
    state = next(iter(service._mid_step_states.values()))
    assert state.shift_s == 30.0 and state.shift_at_start
    assert service._env_planet_orientation is not None and service._env_planet_orientation.shift_s == 30.0


# -- the run ---------------------------------------------------------------------------------------------------


def _run(scenario):
    from spacemissionstudio.engine.service import SimulationService

    return SimulationService(scenario).run()


@pytest.mark.requires_basilisk
def test_an_equal_rate_runs_bit_for_bit_as_before():
    """Rates equal to the step change nothing (TRATE-1)."""
    before = _run(_short("23", 300.0))
    step = before.provenance.dynamics_task_rate_s if before.provenance else 1.0
    after = _run(_short("23", 300.0, environment=step, fsw=step))
    assert sorted(before.series) == sorted(after.series)
    for name, series in before.series.items():
        np.testing.assert_array_equal(series.time_s, after.series[name].time_s, err_msg=name)
        np.testing.assert_array_equal(series.data, after.series[name].data, err_msg=name)


@pytest.mark.requires_basilisk
def test_a_run_with_rates_samples_each_task_at_its_rate_and_stays_close():
    """Template 23 at a 1 s step, the environment every 6 s and the flight
    software every 3 s: the commands are recorded at the flight software's
    ticks, the sunlight at the environment's, and the orbit stays within a
    millimetre of the run with one task over ten minutes."""
    one = _run(_short("23"))
    rates = _run(_short("23", environment=6.0, fsw=3.0))
    torque = rates.series["smallsat-1.control_torque"]
    np.testing.assert_allclose(np.diff(torque.time_s), 3.0)
    sunlight = rates.series["smallsat-1.eclipse.illumination_factor"]
    np.testing.assert_allclose(np.diff(sunlight.time_s), 6.0)
    assert sunlight.time_s[0] == 3.0  # rkf78: the state half the environment's step on (TRATE-2)
    position = np.linalg.norm(rates.series["smallsat-1.position_N"].data
                              - one.series["smallsat-1.position_N"].data, axis=1)
    assert position.max() < 1e-3  # [m]


@pytest.mark.requires_basilisk
def test_the_comms_pointing_mode_is_held_on_the_link_grid():
    """Template 19: the arbitrator runs at the flight software's rate, the
    link margin is still worked out on the slant range's grid (TRATE-6)."""
    result = _run(_short("19", 600.0, fsw=2 * _template("19").sim_settings.dynamics_task_rate_s))
    margin = result.series["berlin-gs.access_to_leo-comms-1.link_margin_db"]
    assert len(margin.time_s) == len(result.series["berlin-gs.access_to_leo-comms-1.slant_range"].time_s)
    assert len(result.series["leo-comms-1.comms_pointing.active_mode"].time_s) < len(margin.time_s)


def test_a_coarser_series_is_held_from_its_last_sample():
    """A series recorded at a coarser rate is held from its last sample on
    the finer times; the same times or no series pass through."""
    from spacemissionstudio.engine.link_budget import _held_on
    from spacemissionstudio.engine.results import TimeSeries

    coarse = TimeSeries("mode", np.array([0.0, 2.0, 4.0]), ("mode",), np.array([[1.0], [0.0], [1.0]]))
    held = _held_on(coarse, np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.0]), "x")
    np.testing.assert_array_equal(held.data[:, 0], [1.0, 1.0, 0.0, 0.0, 1.0, 1.0])
    assert _held_on(coarse, coarse.time_s, "x") is coarse and _held_on(None, coarse.time_s, "x") is None


# -- flight software export, SIL, control margins ---------------------------------------------------------------


@pytest.mark.requires_basilisk
def test_the_export_records_at_the_flight_software_rate():
    """Template 07 with the flight software every 2 s at a 1 s step: the
    capture's rate and its recorded times are the flight software's
    (TRATE-4), and its modules are the same."""
    from Basilisk.utilities import macros

    from spacemissionstudio.fsw_export.capture import capture

    scenario = _template("07")
    scenario.sim_settings.fsw_task_rate_s = 2.0 * scenario.sim_settings.dynamics_task_rate_s
    c = capture(scenario, "sat-1", steps=4)
    assert c.rate_ns == macros.sec2nano(scenario.sim_settings.fsw_task_rate_s)
    assert list(np.diff(c.times_ns)) == [c.rate_ns] * 3
    assert [m.name for m in c.modules] == ["sunSafePoint", "mrpFeedback", "rwMotorTorque"]


@pytest.mark.requires_basilisk
def test_momentum_dumping_runs_at_a_flight_software_rate_of_its_own():
    """With a flight software rate of its own, the exported capture has the
    momentum dumping at that rate (TRATE-4)."""
    from spacemissionstudio.fsw_export.capture import capture

    scenario = _template("12")
    scenario.sim_settings.fsw_task_rate_s = 2.0 * scenario.sim_settings.dynamics_task_rate_s
    c = capture(scenario, "sat-1", steps=3)
    assert "thrMomentumManagement" in [m.name for m in c.modules]
    assert list(np.diff(c.times_ns)) == [c.rate_ns] * 2


def test_the_export_digest_changes_only_with_a_rate_of_its_own():
    """An export made before the rates existed stays current; a rate of
    its own makes it stale (TRATE-4)."""
    from spacemissionstudio.fsw_export.digest import changed_parts, fsw_config_parts

    scenario = _template("07")
    before = fsw_config_parts(scenario, "sat-1")
    step = scenario.sim_settings.dynamics_task_rate_s
    scenario.sim_settings.fsw_task_rate_s = step
    assert fsw_config_parts(scenario, "sat-1") == before
    scenario.sim_settings.fsw_task_rate_s = 4.0 * step
    assert changed_parts(before, fsw_config_parts(scenario, "sat-1")) == ["flight software rate"]


def test_the_control_margins_use_the_flight_software_step():
    """The margins analysis samples the controller at its own rate
    (TRATE-5)."""
    from spacemissionstudio.analyses import control_margins

    scenario = _template("07")
    assert control_margins.prepare(scenario, "sat-1").step_s == scenario.sim_settings.dynamics_task_rate_s
    scenario.sim_settings.fsw_task_rate_s = 5.0 * scenario.sim_settings.dynamics_task_rate_s
    assert control_margins.prepare(scenario, "sat-1").step_s == scenario.sim_settings.fsw_task_rate_s


# -- the explainer ---------------------------------------------------------------------------------------------


def test_the_settings_sheet_lists_a_rate_of_its_own():
    """Explain's settings sheet lists a rate only when the scenario gives
    one."""
    from spacemissionstudio.engine.scenario_explainer import _simulation_settings

    scenario = _template("23")
    assert not any(row[0].endswith("every") and row[0] != "Recording interval" for row in
                   _simulation_settings(scenario))
    scenario.sim_settings.environment_task_rate_s = 60.0
    assert ("Environment every", "60", "s") in _simulation_settings(scenario)
