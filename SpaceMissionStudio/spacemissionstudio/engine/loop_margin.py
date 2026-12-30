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
"""A gain and a delay on the attitude controller's torque command, for the
control margins analysis (42 review I42-03, ``analyses.control_margins``).

**Why a module of its own.** A stability margin is found by making the
loop worse until it goes unstable: a larger loop gain gives the gain
margin, a longer delay the delay margin. :class:`LoopMargin` sits between
``mrpFeedback``'s ``cmdTorqueOutMsg`` and what reads it (``rwMotorTorque``,
``thrForceMapping`` or the ideal torque of ``extForceTorque``): each step
it reads the command and writes ``gain`` times the command of ``delay_steps``
steps before (zero torque until there is one). It has the attributes the
``engine.fsw`` builders read from the controller (``ModelTag`` and
``cmdTorqueOutMsg``), so the service hands it to them in the controller's
place. No change to Basilisk; built only for that analysis
(``SimulationService(loop_margin=...)``), so no other run changes.

It also keeps the attitude error of each step (``sigma_BR`` of the
guidance that ``mrpFeedback`` reads), as the principal angle
``4 atan |sigma_BR|`` [rad], for the analysis to judge the response.

Added after ``mrpFeedback`` and before the modules that read the command,
at the same priority, it runs between them in each step, so with a gain of
1 and no delay the loop is the same as without it.
"""

from __future__ import annotations

import math
from collections import deque

import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel

from . import native_modules


class LoopMargin(sysModel.SysModel):
    """Writes ``gain`` times the torque command of ``delay_steps`` steps
    before; logs the attitude error."""

    def __init__(self, name: str = "loopMargin", gain: float = 1.0, delay_steps: int = 0):
        super().__init__()
        self.ModelTag = name
        self.gain = gain  # [-]
        self.delay_steps = delay_steps  # [-] whole steps of the task the module runs in
        self.cmdInMsg = messaging.CmdTorqueBodyMsgReader()
        self.guidInMsg = messaging.AttGuidMsgReader()
        self.cmdTorqueOutMsg = messaging.CmdTorqueBodyMsg()
        self._buffer: deque = deque()
        self.time_s: list[float] = []  # [s] the time of each step
        self.error_rad: list[float] = []  # [rad] principal angle of sigma_BR at each step

    def Reset(self, CurrentSimNanos):
        gain, delay = self.gain, self.delay_steps
        if isinstance(gain, bool) or not isinstance(gain, (int, float)) or not math.isfinite(gain) or gain < 0.0:
            raise ValueError(f"the loop gain must be a finite number >= 0, got {gain!r}")
        if isinstance(delay, bool) or not isinstance(delay, int) or delay < 0:
            raise ValueError(f"the loop delay must be a whole number of steps >= 0, got {delay!r}")
        self.gain = float(gain)
        self._buffer = deque(maxlen=delay + 1)
        self.time_s, self.error_rad = [], []
        # A written output before the first step, so the reader of the command finds one.
        self.cmdTorqueOutMsg.write(messaging.CmdTorqueBodyMsgPayload(), CurrentSimNanos, self.moduleID)

    def UpdateState(self, CurrentSimNanos):
        torque = list(self.cmdInMsg().torqueRequestBody) if self.cmdInMsg.isWritten() else [0.0, 0.0, 0.0]  # [N*m]
        self._buffer.append(torque)
        payload = messaging.CmdTorqueBodyMsgPayload()
        if len(self._buffer) == self._buffer.maxlen:  # the command of delay_steps steps before
            payload.torqueRequestBody = [self.gain * value for value in self._buffer[0]]
        self.cmdTorqueOutMsg.write(payload, CurrentSimNanos, self.moduleID)
        if self.guidInMsg.isLinked() and self.guidInMsg.isWritten():
            sigma = self.guidInMsg().sigma_BR
            norm = math.sqrt(sigma[0] ** 2 + sigma[1] ** 2 + sigma[2] ** 2)  # [-]
            self.time_s.append(CurrentSimNanos * 1.0e-9)
            self.error_rad.append(4.0 * math.atan(norm) if math.isfinite(norm) else math.inf)


def attach(sim, task_name: str, tag: str, controller, guid_msg, gain: float = 1.0,
           delay_steps: int = 0) -> LoopMargin:
    """A :class:`LoopMargin` that reads ``controller.cmdTorqueOutMsg`` and
    ``guid_msg``, added to ``task_name``. Hand it to the builders of the
    actuators in the controller's place."""
    module = native_modules.of(LoopMargin)(f"{tag}_loopMargin", gain, delay_steps)
    module.cmdInMsg.subscribeTo(controller.cmdTorqueOutMsg)
    module.guidInMsg.subscribeTo(guid_msg)
    sim.AddModelToTask(task_name, module)
    return module
