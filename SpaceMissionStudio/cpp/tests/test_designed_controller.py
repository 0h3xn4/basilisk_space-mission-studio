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
"""A user's own controller as Basilisk runs it (cpp/controller, decision
CTL-7): the module in C against the same law written out here, against
Basilisk's own controller, and in runs of a scenario.

The workflow "SpaceMissionStudio C++" runs this with the extension built, on
Linux and on Windows, and names it in SMS_CONTROLLER_LIBRARY."""

from __future__ import annotations

import math
import os
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "tests"))

from spacemissionstudio import api  # noqa: E402 -- the folder is on the path only now
from spacemissionstudio.engine import controller_extension  # noqa: E402
from spacemissionstudio.engine import designed_controller as engine  # noqa: E402
from spacemissionstudio.schema import flight_software as fs  # noqa: E402
from spacemissionstudio.schema import load_scenario  # noqa: E402
from spacemissionstudio.schema.designed_controller import (DesignedControllerConfig, StateSpaceConfig,  # noqa: E402
                                                           TorqueFilterConfig)

if not os.environ.get("SMS_CONTROLLER_LIBRARY"):
    pytest.skip("SMS_CONTROLLER_LIBRARY names no build of cpp/controller", allow_module_level=True)

_TEMPLATE = _ROOT / "spacemissionstudio" / "scenarios" / "templates" / "07_attitude_pointing_with_adcs_hardware.json"
_INERTIA = np.array([[1.0, 0.05, 0.0], [0.05, 1.2, 0.0], [0.0, 0.0, 0.8]])  # [kg*m^2]
_STEP = 0.1  # [s]
_AXES = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])  # of the wheels, in the body frame
_JS = 0.002  # [kg*m^2] of each wheel


@pytest.fixture(scope="module", autouse=True)
def _loaded():
    """A build that cannot be loaded fails here, not as a skip."""
    assert controller_extension.extension() is not None


def _torques(law, guidance: list[dict], wheels=None) -> np.ndarray:
    """The torque commands of ``law`` [N*m], a row for each step of
    ``guidance`` (the fields of the attitude error); ``wheels``: their speeds [rad/s]."""
    from Basilisk.architecture import messaging
    from Basilisk.utilities import SimulationBaseClass, macros

    sim = SimulationBaseClass.SimBaseClass()
    sim.CreateNewProcess("p").addTask(sim.CreateNewTask("t", macros.sec2nano(_STEP)))
    sim.AddModelToTask("t", law)
    message = messaging.AttGuidMsg()
    law.guidInMsg.subscribeTo(message)
    vehicle = messaging.VehicleConfigMsg().write(messaging.VehicleConfigMsgPayload(ISCPntB_B=_INERTIA.ravel().tolist()))
    law.vehConfigInMsg.subscribeTo(vehicle)
    if wheels is not None:
        array = messaging.RWArrayConfigMsgPayload(GsMatrix_B=_AXES.ravel().tolist(), JsList=[_JS] * 3, numRW=3)
        speeds = messaging.RWSpeedMsgPayload(wheelSpeeds=wheels)
        kept = messaging.RWArrayConfigMsg().write(array), messaging.RWSpeedMsg().write(speeds)
        law.rwParamsInMsg.subscribeTo(kept[0])
        law.rwSpeedsInMsg.subscribeTo(kept[1])
    log = law.cmdTorqueOutMsg.recorder()
    sim.AddModelToTask("t", log)
    message.write(messaging.AttGuidMsgPayload(**guidance[0]))
    sim.InitializeSimulation()
    for k, values in enumerate(guidance):
        message.write(messaging.AttGuidMsgPayload(**values), macros.sec2nano(k * _STEP))
        sim.ConfigureStopTime(macros.sec2nano(k * _STEP))
        sim.ExecuteSimulation()
    return np.array(log.torqueRequestBody)


def _errors(count: int = 60) -> np.ndarray:
    """Angles [rad] and rates [rad/s] that pass the limits, the deadband and zero."""
    t = np.arange(count) * _STEP
    angles = np.stack([0.5 * np.cos(1.3 * t), 0.02 * np.sin(5.0 * t), 0.3 * np.exp(-t)], axis=1)
    return np.hstack([angles, np.stack([0.1 * np.sin(2.0 * t), 0.01 * np.cos(5.0 * t), -0.3 * np.exp(-t)], axis=1)])


def _guidance(errors: np.ndarray) -> list[dict]:
    found = []
    for row in errors:
        angle = np.linalg.norm(row[:3])  # [rad]
        found.append({"sigma_BR": (row[:3] / angle * math.tan(0.25 * angle)).tolist(), "omega_BR_B": row[3:].tolist()})
    return found


def _by_hand(config: DesignedControllerConfig, errors: np.ndarray) -> np.ndarray:
    """The law written out, without feedforward."""
    made = engine.table(config, _STEP)
    q, x, torques = np.zeros(3), np.zeros(len(made.a)), []
    kept, held = np.zeros((len(made.filters), 3, 2)), np.zeros(3, dtype=bool)
    limit, most = np.radians(config.integral_limit_deg_s), np.array(config.max_torque_n_m)
    for error in errors:
        error = error.copy()
        rests = (np.abs(error[:3]) < np.radians(config.deadband_deg)) & (np.abs(error[3:]) < np.radians(config.deadband_rate_deg_s))
        error[:3][rests], error[3:][rests] = 0.0, 0.0
        moves = ~held | (error[:3] * q < 0.0)
        q = np.where(moves, np.clip(q + _STEP * error[:3], -limit, limit), q)
        u = -(made.gain @ np.concatenate([error, q]) + made.c @ x)
        x = made.a @ x + made.b @ error
        for k, (axes, (b0, b1, b2, a1, a2)) in enumerate(made.filters):
            for axis in range(3):
                if axes >> axis & 1:
                    y = b0 * u[axis] + kept[k, axis, 0]
                    kept[k, axis] = b1 * u[axis] - a1 * y + kept[k, axis, 1], b2 * u[axis] - a2 * y
                    u[axis] = y
        given = np.where(most > 0.0, np.clip(u, -most, most), u)
        held = given != u
        torques.append(given)
    return np.array(torques)


_FILTERS = [TorqueFilterConfig("low_pass_2", 2.0), TorqueFilterConfig("notch", 1.0, "xz"),
            TorqueFilterConfig("lead_lag", 0.3, "y", pole_hz=1.5), TorqueFilterConfig("low_pass", 3.0, "x")]
_BLOCK = np.hstack([-np.eye(3), np.eye(3)])
_LAWS = {
    "axes": DesignedControllerConfig(kp=[0.2, 0.3, 0.1], kd=[0.5, 0.6, 0.4], ki=[0.05, 0.04, 0.03], filters=_FILTERS,
                                     integral_limit_deg_s=[20.0, 0.1, 10.0], max_torque_n_m=[0.08, 0.0, 0.01],
                                     deadband_deg=[0.0, 0.8, 0.5], deadband_rate_deg_s=[0.0, 0.5, 0.5]),
    "matrix": DesignedControllerConfig("matrix", matrix=(np.arange(27).reshape(3, 9) / 50.0 - 0.2).tolist()),
    "states": DesignedControllerConfig("states", filters=_FILTERS[:1], states=StateSpaceConfig(
        a=(np.diag([-1.0, -2.0, -0.5]) + 0.1).tolist(), b=_BLOCK.tolist(), c=(0.2 * np.eye(3)).tolist(), d=_BLOCK.tolist())),
}


@pytest.mark.parametrize("name", _LAWS)
def test_the_module_gives_the_torque_of_the_law_written_out(name):
    """Each law with its filters, integral limit, deadband and torque limit,
    over steps that reach all of them."""
    config, errors = replace(_LAWS[name], gyroscopic=False, reference_acceleration=False), _errors()
    torque = _torques(engine.module(config, _STEP), _guidance(errors))
    assert torque == pytest.approx(_by_hand(config, errors), rel=1e-9, abs=1e-14)
    if name == "axes":  # the errors reach what they are for
        assert np.any(torque[:, 0] == 0.08)
        assert np.any(np.abs(errors[:, 1]) < math.radians(0.8))


def test_the_torque_without_an_error_is_that_of_basilisks_controller():
    """The gyroscopic torque of the body and its wheels, and the motion of
    the reference, as in mrpFeedback; each can be switched off."""
    from Basilisk.fswAlgorithms import mrpFeedback

    guidance = [{"omega_RN_B": [0.01, -0.02, 0.03], "domega_RN_B": [1e-3, 2e-3, -1e-3]}] * 2
    wheels = [100.0, -200.0, 50.0]  # [rad/s]
    theirs = mrpFeedback.mrpFeedback()
    theirs.K, theirs.P, theirs.Ki, theirs.integralLimit = 1.0, 1.0, -1.0, 0.0
    expected = _torques(theirs, guidance, wheels)[-1]
    config = DesignedControllerConfig(kp=[0.2] * 3, kd=[1.0] * 3)
    assert np.linalg.norm(expected) > 1e-3
    assert _torques(engine.module(config, _STEP), guidance, wheels)[-1] == pytest.approx(expected, rel=1e-12)
    config.gyroscopic = config.reference_acceleration = False
    config.known_torque_n_m = [0.0, 1e-3, 0.0]
    assert _torques(engine.module(config, _STEP), guidance, wheels)[-1] == pytest.approx([0.0, -1e-3, 0.0])


def _scenario(design: DesignedControllerConfig | None, duration_s: float = 1200.0):
    """Template 07 in the Hill frame, where the law holds all three axes."""
    scenario = load_scenario(_TEMPLATE)
    scenario.sim_settings.duration_days = duration_s / 86400.0
    sc = scenario.spacecraft[0]
    sc.fsw_mode, sc.fsw_params = "hillPoint", {}
    if design is not None:
        sc.flight_software = fs.FlightSoftwareConfig([fs.FswModuleConfig(fs.DESIGNED, design=design)])
    scenario.validate()
    return scenario


def test_a_run_with_the_same_gains_ends_as_with_the_standard_controller():
    """Wheels, sensors and all of template 07. The laws differ in large turns
    (rotation vector against MRP), not at the end."""
    standard = _scenario(None)
    sc = standard.spacecraft[0]
    ours, theirs = (np.asarray(api.run(s).series[f"{sc.name}.attitude_sigma_BN"].data, float)
                    for s in (_scenario(engine.like(sc, sc.inertia_kg_m2)), standard))
    assert np.abs(theirs - theirs[0]).max() > 0.1
    assert 1e-6 < np.abs(ours - theirs).max() < 0.05
    assert np.abs(ours[-1] - theirs[-1]).max() < 1e-3


def test_a_loop_that_blows_up_ends_the_run_with_the_reason():
    """Gains far too high for the step: the torque is not a number after some
    steps, and the user reads why."""
    design = DesignedControllerConfig("matrix", matrix=[[1e200] * 9] * 3)
    law = engine.module(design, _STEP)
    law.gain = (np.full((3, 9), 1e308)).tolist()
    with pytest.raises(Exception, match="not a number"):
        _torques(law, _guidance(np.full((3, 6), 0.5)))


def test_the_calculated_delay_margin_is_the_one_of_the_whole_simulation():
    """With a delay 10 % below it the error dies away; 10 % above it the
    spacecraft tumbles."""
    from spacemissionstudio.analyses import control_margins

    sc = _scenario(None).spacecraft[0]
    scenario = _scenario(engine.like(sc, sc.inertia_kg_m2))
    found = control_margins.prepare(scenario, sc.name)
    steps = min(axis.delay_margin_s for axis in found.loop.axes) / found.step_s
    for delay, tumbles in ((math.floor(0.9 * steps), False), (math.ceil(1.1 * steps), True)):
        _times, errors, failure = control_margins.run_trial(scenario, sc.name, 1.0, delay, 6000.0, found.responses)
        assert not failure
        early, late = (np.max(part) for part in (errors[:1000], errors[-1000:]))
        assert late > 1.0 if tumbles else late < 0.5 * early, (delay, early, late)  # [rad]


def test_the_exported_software_replays_the_run(tmp_path):
    """The export has the user's law as C, builds without a warning, and
    gives the recorded outputs."""
    from test_fsw_export import _builds_and_reproduces

    design = DesignedControllerConfig(**engine.gains_for(load_scenario(_TEMPLATE).spacecraft[0].inertia_kg_m2, 0.005, 0.8, 200.0),
                                      max_torque_n_m=[0.01] * 3, filters=[TorqueFilterConfig("low_pass_2", 0.1),
                                                                          TorqueFilterConfig("notch", 0.3, "xy")])
    scenario = _scenario(design)
    _builds_and_reproduces(tmp_path, scenario, scenario.spacecraft[0].name)
    table = (tmp_path / "fsw" / "TRACEABILITY.md").read_text(encoding="utf-8")
    assert "flight_software.chain[module=designedController].design" in table


def test_the_pipeline_reads_the_module_with_its_units():
    """Software › Pipeline shows each value of the module with the unit and
    the meaning that its C header gives."""
    from spacemissionstudio.engine import pipeline

    law = engine.module(_LAWS["axes"], _STEP)
    assert pipeline._struct_name(type(law)) == "designedControllerConfig"
