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
"""A spacecraft's own flight software chain and pointing modes (slice
SW-22): the modules of the chain connect by message type and fly the
spacecraft; the mode manager switches on its signals; a scenario without
the section builds and saves as before."""

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.flight_software import (
    CHAIN_MODULES,
    FlightSoftwareConfig,
    FswModeConfig,
    FswModuleConfig,
    ModeTransitionConfig,
    chain_labels,
    chain_problem,
)
from spacemissionstudio.schema.migrations import migrate

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"
_WHEELS = _TEMPLATES / "07_attitude_pointing_with_adcs_hardware.json"


def _scenario(section=None, hours: float = 0.5, step_s: float = 2.0, template: Path = _WHEELS):
    scenario = load_scenario(template)
    scenario.sim_settings.duration_days = hours / 24.0
    scenario.sim_settings.dynamics_task_rate_s = step_s
    scenario.monte_carlo.enabled = False
    scenario.spacecraft[0].flight_software = section
    return scenario


def _run(scenario):
    from spacemissionstudio.engine.service import SimulationService

    scenario.validate()
    service = SimulationService(scenario)
    service.build()
    return service, service.run()


def _chain(*modules):
    return FlightSoftwareConfig(chain=[FswModuleConfig(*m) if isinstance(m, tuple) else FswModuleConfig(m)
                                       for m in modules])


@pytest.mark.parametrize("modules, wanted", [
    (["mrpPD"], ""),
    (["mrpSteering", "rateServoFullNonlinear"], ""),
    ([("lowPassFilterTorqueCommand", {"wc": 0.1})], ""),
    (["eulerRotation", "mrpPD"], ""),
    (["rateServoFullNonlinear"], "needs a rate command"),
    (["mrpSteering"], "nothing reads the rate command"),
    (["mrpSteering", "mrpPD", "rateServoFullNonlinear"], "replaces it"),
    (["mrpPD", "eulerRotation"], "goes before the control modules"),
])
def test_the_modules_connect_by_their_message_types(modules, wanted):
    """Each input needs an earlier message of its type and each output a
    reader; the reason names the module and what to add."""
    problem = chain_problem(_chain(*modules).chain, "hillPoint")
    assert (wanted in problem) if wanted else not problem


def test_a_reference_module_needs_a_mode_with_a_reference():
    """sunSafePoint writes a guidance error at once, so there is no
    reference to turn."""
    assert "writes none" in chain_problem(_chain("attRefCorrection").chain, "sunSafePoint")
    assert chain_labels(_chain("eulerRotation", "mrpRotation", "eulerRotation").chain) == [
        "eulerRotation", "mrpRotation", "eulerRotation_2"]


@pytest.mark.parametrize("section, message", [
    (_chain("cssComm"), "must be one of"),
    (_chain(("mrpPD", {"Ki": 1.0})), "has no parameter 'Ki'"),
    (_chain(("mrpPD", {"K": -1.0})), "must be at least 0"),
    (_chain("lowPassFilterTorqueCommand"), "needs wc"),
    (_chain(("lowPassFilterTorqueCommand", {"wc": 2.0})), "half the flight software's rate"),
    (_chain(("attRefCorrection", {"sigma_BcB": [0.0]})), "must be 3 numbers"),
    (FlightSoftwareConfig(modes=[FswModeConfig("nominal", "sunSafePoint")]), "is taken"),
    (FlightSoftwareConfig(modes=[FswModeConfig("safe", "sunSafePoint")]), "no transition goes to 'safe'"),
    (FlightSoftwareConfig(modes=[FswModeConfig("safe", "sunSafePoint")],
                          transitions=[ModeTransitionConfig("any", "sfae", "time_s", "above", 1.0)]), "to_mode"),
    (FlightSoftwareConfig(modes=[FswModeConfig("look", "locationPointing", {"target_ground_station": "nowhere"})],
                          transitions=[ModeTransitionConfig("any", "look", "time_s", "above", 1.0)]),
     "'nowhere' is not one of"),
])
def test_validate_names_the_entry_and_the_reason(section, message):
    """A wrong module, value, mode or transition is refused with its place."""
    with pytest.raises(ScenarioValidationError, match=message) as refused:
        _scenario(section).validate()
    assert "flight_software" in str(refused.value)


def test_the_section_is_saved_only_when_set_and_reads_back(tmp_path):
    """A scenario without it saves as before; with it, the lists read back."""
    _scenario().save(tmp_path / "plain.json")
    assert "flight_software" not in (tmp_path / "plain.json").read_text(encoding="utf-8")
    section = _chain("mrpSteering", ("rateServoFullNonlinear", {"P": 3.0}))
    section.modes = [FswModeConfig("safe", "sunSafePoint", {"sHatBdyCmd": [1.0, 0.0, 0.0]})]
    section.transitions = [ModeTransitionConfig("nominal", "safe", "pointing_error_deg", "above", 30.0, 60.0)]
    scenario = _scenario(section)
    scenario.save(tmp_path / "own.json")
    assert load_scenario(tmp_path / "own.json").spacecraft[0].flight_software == section
    saved = json.loads((tmp_path / "own.json").read_text(encoding="utf-8"))["spacecraft"][0]["flight_software"]
    assert saved["chain"] == [{"module": "mrpSteering"}, {"module": "rateServoFullNonlinear", "params": {"P": 3.0}}]


def test_the_catalogue_names_basilisks_own_attributes():
    """Each parameter and message of the catalogue exists on its module."""
    from importlib import import_module

    from spacemissionstudio.engine import fsw_chain

    for kind, spec in CHAIN_MODULES.items():
        module = getattr(import_module(f"Basilisk.fswAlgorithms.{kind}"), kind)()
        for parameter in spec.parameters:
            value = getattr(module, parameter.name)
            assert (len(value) if parameter.size > 1 else 1) == parameter.size, (kind, parameter.name)
        assert hasattr(module, fsw_chain._OUTPUTS[spec.output])
        assert all(hasattr(module, fsw_chain._INPUTS[t]) for t in spec.inputs)


def _tags(service) -> list[str]:
    return [str(m.ModelTag) for task in service.scSim.TaskList for m in task.TaskModels]


@pytest.mark.parametrize("modules, controller", [
    (["mrpPD"], False), (["mrpSteering", "rateServoFullNonlinear"], False),
    (["prvSteering", "rateServoFullNonlinear"], False), ([("lowPassFilterTorqueCommand", {"wc": 0.5})], True)])
def test_each_controller_flies_the_spacecraft_to_its_attitude(modules, controller):
    """The chain replaces mrpFeedback, or follows it, and the pointing error
    goes to a small value with the default values."""
    section = _chain(*modules)
    section.modes = [FswModeConfig("never", "hillPoint")]  # its manager records the pointing error
    section.transitions = [ModeTransitionConfig("nominal", "never", "time_s", "above", 1.0e9)]
    scenario = _scenario(section, hours=1.0)
    scenario.spacecraft[0].sigma_bn_init = [0.2, -0.1, 0.1]
    name = scenario.spacecraft[0].name
    service, result = _run(scenario)
    assert (f"{name}_mrpFeedback" in _tags(service)) == controller
    error = result.series[f"{name}.pointing_modes.pointing_error_deg"].data[:, 0]
    assert error[0] > 10.0 and error[-10:].max() < 1.5  # mrpFeedback alone: 0.8 deg here
    assert set(np.unique(result.series[f"{name}.pointing_modes.mode"].data)) == {0.0}


def test_a_reference_module_turns_the_attitude_asked_for():
    """eulerRotation with 30 deg of yaw from an inertial reference: the
    spacecraft ends 30 deg from it."""
    turned = _chain(("eulerRotation", {"angleSet": [np.radians(30.0), 0.0, 0.0]}))
    scenario = _scenario(turned, hours=1.0)
    craft = scenario.spacecraft[0]
    craft.fsw_mode, craft.fsw_params = "inertial3D", {"sigma_R0N": [0.0, 0.0, 0.0]}
    _service, result = _run(scenario)
    sigma = result.series[f"{craft.name}.attitude_sigma_BN"].data[-1]
    assert np.degrees(4.0 * np.arctan(np.linalg.norm(sigma))) == pytest.approx(30.0, abs=0.3)
    assert abs(sigma[2]) > 0.99 * np.linalg.norm(sigma)


def test_the_modes_switch_on_their_signals_and_hold():
    """After 600 s the spacecraft goes to its second mode, and after 300 s
    in it back: the hold time counts, and the run flies both."""
    section = FlightSoftwareConfig(
        modes=[FswModeConfig("inertial", "inertial3D")],
        transitions=[ModeTransitionConfig("nominal", "inertial", "time_s", "above", 500.0, 100.0),
                     ModeTransitionConfig("inertial", "nominal", "time_in_mode_s", "above", 300.0)])
    scenario = _scenario(section, hours=0.27)
    name = scenario.spacecraft[0].name
    service, result = _run(scenario)
    switches = service._handles[name].mode_manager.switches
    assert [(round(t), mode) for t, _transition, mode in switches] == [(602, 1), (904, 0)]
    series = result.series[f"{name}.pointing_modes.mode"]
    during = (series.time_s > 610.0) & (series.time_s < 900.0)
    assert series.data[during].min() == 1.0 and series.data[series.time_s < 600.0].max() == 0.0


def test_a_scenario_without_the_section_runs_bit_for_bit_as_one_with_an_empty_one():
    """The section changes a run only where it says something."""
    _service, plain = _run(_scenario(hours=0.1))
    _service, empty = _run(_scenario(FlightSoftwareConfig(), hours=0.1))
    assert plain.series.keys() == empty.series.keys()
    for name, series in plain.series.items():
        assert np.array_equal(series.data, empty.series[name].data, equal_nan=True), name


def test_renaming_a_station_renames_it_in_the_modes():
    """A mode's station follows its name, and counts as a reference."""
    from spacemissionstudio.schema import references

    scenario = load_scenario(next(p for p in sorted(_TEMPLATES.glob("*.json"))
                                  if json.loads(p.read_text(encoding="utf-8")).get("ground_stations")
                                  and json.loads(p.read_text(encoding="utf-8"))["spacecraft"][0].get("fsw_mode")))
    station = scenario.ground_stations[0].name
    section = FlightSoftwareConfig(modes=[FswModeConfig("look", "locationPointing", {"target_ground_station": station})],
                                   transitions=[ModeTransitionConfig("any", "look", "time_s", "above", 10.0)])
    scenario.spacecraft[0].flight_software = copy.deepcopy(section)
    assert any("flight_software.modes[0]" in ref.path
               for ref in references.find_ground_station_references(scenario, station))
    references.rename_ground_station(scenario, station, "renamed")
    assert scenario.spacecraft[0].flight_software.modes[0].fsw_params["target_ground_station"] == "renamed"


@pytest.mark.parametrize("steering, wheel_gain", [("mrpSteering", 3.0), ("prvSteering", 3.0), ("mrpSteering", 0.3)])
def test_the_loops_gains_are_those_of_basilisks_steering_law_and_servo(steering, wheel_gain):
    """Near zero error the torque of the two modules is -K sigma - P omega
    with the K that the app reads out, feed-forward included."""
    from Basilisk.architecture import messaging
    from Basilisk.utilities import SimulationBaseClass

    from spacemissionstudio.engine import control_gains, fsw_chain

    moments = [90.0, 80.0, 60.0]  # [kg*m^2]
    inertia = [moments[0], 0.0, 0.0, 0.0, moments[1], 0.0, 0.0, 0.0, moments[2]]
    scenario = _scenario(_chain((steering, {"K1": 0.02}), ("rateServoFullNonlinear", {"P": wheel_gain})))
    craft = scenario.spacecraft[0]
    law, servo = (fsw_chain._new("t", m.module, m, inertia, "x") for m in craft.flight_software.chain)
    sigma, omega = np.array([1.0e-6, -2.0e-6, 3.0e-6]), np.array([2.0e-8, 1.0e-8, -3.0e-8])
    guidance = messaging.AttGuidMsg().write(messaging.AttGuidMsgPayload(sigma_BR=sigma, omega_BR_B=omega))
    vehicle = messaging.VehicleConfigMsg().write(messaging.VehicleConfigMsgPayload(ISCPntB_B=inertia))
    law.guidInMsg.subscribeTo(guidance)
    servo.guidInMsg.subscribeTo(guidance)
    servo.vehConfigInMsg.subscribeTo(vehicle)
    servo.rateSteeringInMsg.subscribeTo(law.rateCmdOutMsg)
    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("p").addTask(sim.CreateNewTask("t", 10**9))
    for module in (law, servo):
        sim.AddModelToTask("t", module)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(0)
    sim.ExecuteSimulation()
    torque = np.array(servo.cmdTorqueOutMsg.read().torqueRequestBody)
    gains = [control_gains.loop_gains(craft, inertia, moment)[0] for moment in moments]
    wanted = [-g["K"] * s - g["P"] * w for g, s, w in zip(gains, sigma, omega)]
    assert torque == pytest.approx(wanted, rel=1.0e-6)


def test_the_checks_name_gains_that_nothing_reads_and_a_steering_law_that_is_too_fast():
    """The control gains of the form with an own controller, and a steering
    law faster than its rate servo, which the run then shows not to settle."""
    from spacemissionstudio.engine import scenario_checks

    def rules(section):
        scenario = _scenario(section)
        scenario.spacecraft[0].control_params = {"K": 3.0, "P": 30.0}
        return {f.rule_id for f in scenario_checks.plausibility_warnings(scenario) if hasattr(f, "rule_id")} & {
            "attitude.gains_unused", "attitude.steering_too_fast"}

    assert rules(None) == rules(_chain(("lowPassFilterTorqueCommand", {"wc": 0.5}))) == set()
    assert rules(_chain("mrpSteering", "rateServoFullNonlinear")) == {"attitude.gains_unused"}
    fast = _chain(("mrpSteering", {"K1": 1.0}), "rateServoFullNonlinear")
    assert rules(fast) == {"attitude.gains_unused", "attitude.steering_too_fast"}


def test_the_planners_slews_keep_to_the_steering_laws_rate():
    """A steering law asks for no more than omega_max: a slew over 90 deg
    takes at least that long, and longer than with the app's controller."""
    from types import SimpleNamespace

    from spacemissionstudio.operations.attitude import slew_model

    controller = SimpleNamespace(source="controller")
    plain = _scenario().spacecraft[0]
    own = _scenario(_chain(("mrpSteering", {"omega_max": 0.005}), "rateServoFullNonlinear")).spacecraft[0]
    seconds = slew_model(own, controller).time_s(90.0)
    assert seconds > np.radians(90.0) / 0.005 and seconds > slew_model(plain, controller).time_s(90.0)
    assert "steering up to 0.005 rad/s" in slew_model(own, controller).description


def test_the_events_the_lineage_and_the_controls_read_out_name_the_modes_and_modules():
    """The mode changes are events; the torque and the mode trace back to
    the modules that write them; the pre-run summary names the chain."""
    from spacemissionstudio.engine import events, lineage, scenario_explainer

    section = _chain("mrpSteering", "rateServoFullNonlinear")
    section.modes = [FswModeConfig("inertial", "inertial3D")]
    section.transitions = [ModeTransitionConfig("nominal", "inertial", "time_s", "above", 100.0)]
    scenario = _scenario(section, hours=0.1)
    name = scenario.spacecraft[0].name
    _service, result = _run(scenario)
    assert any("pointing mode 1" in e.label for e in events.extract_events(result) if 95.0 < e.start_s < 110.0)
    torque = lineage.lineage_of(f"{name}.control_torque", scenario)
    assert "rateServoFullNonlinear" in str(torque) and "ModeManager" in str(
        lineage.lineage_of(f"{name}.pointing_modes.mode", scenario))
    summary = scenario_explainer._spacecraft_control_summary(scenario.spacecraft[0])
    assert "modules mrpSteering > rateServoFullNonlinear" in summary and "inertial (Inertial hold)" in summary


def test_a_version_31_file_reads_as_32_unchanged():
    """The 31 -> 32 step sets the version and adds none of the new optional parts."""
    data = {"schema_version": 31, "name": "x", "spacecraft": [{"name": "sat-1"}],
            "firmware": {"version": 1, "projects": [{"id": "p", "source": {"folder": "fw"}}],
                         "sil": [{"spacecraft": "sat-1", "criteria": []}]}}
    migrated = migrate(copy.deepcopy(data))
    assert migrated.pop("schema_version") >= 32
    del data["schema_version"]
    assert migrated == data
