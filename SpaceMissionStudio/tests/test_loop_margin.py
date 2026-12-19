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
"""The gain and delay stage of the control margins analysis
(``engine.loop_margin``, 42 review I42-03): with gain 1 and no delay a run
is bit for bit the run without it, for ideal torque, reaction wheels and
thrusters; the delay is whole steps; the gain scales; bad settings are
refused."""

import copy
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("Basilisk")

from Basilisk.architecture import messaging, sysModel  # noqa: E402
from Basilisk.utilities import SimulationBaseClass, macros  # noqa: E402

from spacemissionstudio.engine import loop_margin  # noqa: E402
from spacemissionstudio.engine.service import SimulationService  # noqa: E402
from spacemissionstudio.schema import load_scenario  # noqa: E402

_TEMPLATES = Path(__file__).resolve().parents[1] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.mark.parametrize("template", ["06_attitude_pointing_basic", "07_attitude_pointing_with_adcs_hardware",
                                      "11_thruster_attitude_control"])
def test_gain_one_and_no_delay_leave_the_run_unchanged(template):
    """Ideal torque (06), reaction wheels (07) and thrusters (11): every
    series of the spacecraft is identical with the stage in the loop."""
    scenario = load_scenario(_TEMPLATES / f"{template}.json")
    scenario.sim_settings.duration_days = 120.0 / 86400.0  # [day]
    name = scenario.spacecraft[0].name
    plain = SimulationService(copy.deepcopy(scenario)).run()
    service = SimulationService(copy.deepcopy(scenario), loop_margin={name: (1.0, 0)})
    staged = service.run()
    assert service.spacecraft_handles[name].loop_margin is not None
    keys = [key for key in plain.series if key.startswith(name)]
    assert keys and set(keys) <= set(staged.series)
    for key in keys:
        assert np.array_equal(np.asarray(plain.series[key].data), np.asarray(staged.series[key].data)), key
    assert len(service.spacecraft_handles[name].loop_margin.error_rad) > 1


class _Ramp(sysModel.SysModel):
    """Writes a torque of (k, 2k, 3k) N*m at step k."""

    def __init__(self):
        super().__init__()
        self.ModelTag = "ramp"
        self.cmdTorqueOutMsg = messaging.CmdTorqueBodyMsg()
        self.step = 0

    def Reset(self, CurrentSimNanos):
        self.step = 0

    def UpdateState(self, CurrentSimNanos):
        payload = messaging.CmdTorqueBodyMsgPayload()
        payload.torqueRequestBody = [float(self.step), 2.0 * self.step, 3.0 * self.step]  # [N*m]
        self.cmdTorqueOutMsg.write(payload, CurrentSimNanos, self.moduleID)
        self.step += 1


def _staged(gain, delay_steps, steps=6):
    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("p")
    process.addTask(sim.CreateNewTask("t", macros.sec2nano(1.0)))
    ramp = _Ramp()
    sim.AddModelToTask("t", ramp)
    guidance = messaging.AttGuidMsg().write(messaging.AttGuidMsgPayload(sigma_BR=[0.1, 0.0, 0.0]))
    stage = loop_margin.attach(sim, "t", "sc", ramp, guidance, gain, delay_steps)
    recorder = stage.cmdTorqueOutMsg.recorder()
    sim.AddModelToTask("t", recorder)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(steps - 1.0))
    sim.ExecuteSimulation()
    return stage, np.asarray(recorder.torqueRequestBody)


def test_the_delay_is_whole_steps_and_the_gain_scales_the_command():
    """Gain 2, delay 2 steps: zero for the first two steps, then twice the
    command of two steps before; the error log is 4 atan |sigma_BR|."""
    stage, written = _staged(2.0, 2)
    assert written[:2].tolist() == [[0.0, 0.0, 0.0]] * 2
    assert written[2:, 0].tolist() == [0.0, 2.0, 4.0, 6.0]
    assert written[2:, 2].tolist() == [0.0, 6.0, 12.0, 18.0]
    _, undelayed = _staged(1.0, 0)
    assert undelayed[:, 1].tolist() == [0.0, 2.0, 4.0, 6.0, 8.0, 10.0]
    assert stage.error_rad == pytest.approx([4.0 * np.arctan(0.1)] * 6)
    assert stage.time_s == pytest.approx([0.0, 1.0, 2.0, 3.0, 4.0, 5.0])


@pytest.mark.parametrize("gain, delay", [(-1.0, 0), (float("nan"), 0), (True, 0), (1.0, -1), (1.0, 1.5)])
def test_a_negative_or_not_finite_gain_or_a_fractional_delay_is_refused(gain, delay):
    """Reset refuses a gain that is negative, not finite or a bool, and a
    delay that is not a whole number of steps >= 0 (Basilisk passes the
    ValueError on as a RuntimeError)."""
    with pytest.raises((ValueError, RuntimeError)):
        _staged(gain, delay)
