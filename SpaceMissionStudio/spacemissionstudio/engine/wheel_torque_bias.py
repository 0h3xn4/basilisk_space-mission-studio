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
"""A constant torque bias on each reaction wheel's motor (Monte Carlo plan
C1, decision MC-46).

**Why a module of its own.** Basilisk 2.13.0's reaction wheel model
(``RWConfigPayload``) has friction, imbalance and limits, but no bias on
the motor torque. :class:`WheelTorqueBias` sits between the flight
software's wheel torque command (``rwMotorTorque``, or the magnetic
desaturation that replaces it) and the wheels' ``rwMotorCmdInMsg``: it
reads the command and writes a copy whose torque of wheel i is the
commanded torque plus ``wheels[i].torque`` [N*m]. The wheels then apply
their own limits (``u_max``) as before. No change to Basilisk.

It runs at priority 21, before the wheel effector (20), so the effector
reads the copy in the same step in which it read the command before; the
timing of the loop does not change. The service builds it only for a
Monte Carlo run whose scenario has the dispersion
(``SimulationService(wheel_torque_bias=True)``); the Controller sets each
``wheels[i].torque`` (the path ``get_wheel_bias_<name>().wheels[i].torque``).
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel

from . import native_modules

#: Task priority: before the wheel effector (20), which reads the command it writes.
PRIORITY = 21


class WheelTorqueBias(sysModel.SysModel):
    """Adds ``wheels[i].torque`` [N*m] to the commanded torque of wheel i."""

    def __init__(self, count: int, name: str = "wheelTorqueBias"):
        super().__init__()
        self.ModelTag = name
        self.wheels = [SimpleNamespace(torque=0.0) for _ in range(count)]  # [N*m] each; the dispersion sets them
        self.cmdInMsg = messaging.ArrayMotorTorqueMsgReader()
        self.cmdOutMsg = messaging.ArrayMotorTorqueMsg()

    def Reset(self, CurrentSimNanos):
        for index, wheel in enumerate(self.wheels):
            value = wheel.torque
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError(f"the torque bias of wheel {index} must be a finite number [N*m], got {value!r}")
            wheel.torque = float(value)
        self.UpdateState(CurrentSimNanos)

    def UpdateState(self, CurrentSimNanos):
        # A new payload: the reader gives the command message's own payload, which must stay unbiased.
        torque = list(self.cmdInMsg().motorTorque) if self.cmdInMsg.isWritten() else []  # [N*m]
        payload = messaging.ArrayMotorTorqueMsgPayload()
        biased = list(payload.motorTorque)  # [N*m] zeros, one per possible wheel
        for index, value in enumerate(torque):
            biased[index] = value
        for index, wheel in enumerate(self.wheels):
            biased[index] += wheel.torque
        payload.motorTorque = biased
        self.cmdOutMsg.write(payload, CurrentSimNanos, self.moduleID)


def attach(sim, task_name: str, tag: str, count: int, command_msg, rw_state_effector) -> WheelTorqueBias:
    """Put a :class:`WheelTorqueBias` of ``count`` wheels between
    ``command_msg`` and ``rw_state_effector.rwMotorCmdInMsg`` in ``task_name``."""
    module = native_modules.of(WheelTorqueBias)(count, f"{tag}_wheelTorqueBias")
    module.cmdInMsg.subscribeTo(command_msg)
    rw_state_effector.rwMotorCmdInMsg.subscribeTo(module.cmdOutMsg)
    sim.AddModelToTask(task_name, module, PRIORITY)
    return module
