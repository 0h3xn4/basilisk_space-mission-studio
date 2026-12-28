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
"""Switches a spacecraft between its pointing modes in the run (FSW review
slice SW-22, ``schema.flight_software``: ``modes`` and ``transitions``).

Every mode's guidance runs all the time. :class:`ModeManager` passes on the
guidance message of the mode in force, so a switch changes the attitude
asked for and never the attitude itself: the controller and the actuators
fly the slew. Each step it looks at the transitions of the mode in force,
in the scenario's order, and takes the first whose signal has been past its
value for ``hold_s``.

A SysModel of this app, as ``engine.fsw``'s comms-pointing switch: Python,
so the flight software export does not take it.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel

from ..schema.flight_software import ANY_MODE
from .orbit_maintenance import LogThinner


class ModeManager(sysModel.SysModel):
    """See the module docstring. ``names`` are the modes in order, the
    spacecraft's own first; ``guidInMsgs`` holds each one's reader."""

    def __init__(self, name: str, names: list[str], transitions: list, record_interval_s: float = 0.0) -> None:
        super().__init__()
        self.ModelTag = name
        self.names = list(names)
        self.transitions = list(transitions)  # schema.flight_software.ModeTransitionConfig
        self.guidInMsgs = [messaging.AttGuidMsgReader() for _ in names]
        self.attGuidOutMsg = messaging.AttGuidMsg()
        self.navInMsg = messaging.NavAttMsgReader()
        self.batteryInMsg = messaging.PowerStorageStatusMsgReader()  # linked when a transition looks at it
        self.eclipseInMsg = messaging.EclipseMsgReader()
        self.rwSpeedsInMsg = messaging.RWSpeedMsgReader()
        self.battery_capacity_ws = 0.0  # [W*s]
        self.wheel_limits_rad_s: list[float] = []  # each wheel's largest speed
        self.active = 0
        self._since_s = 0.0  # [s] when the mode in force began
        self._held_from: dict[int, float] = {}  # transition -> [s] since when its condition holds
        self.logThinner = LogThinner(record_interval_s)
        self.tLog: list = []
        self.modeLog: list = []
        self.pointingErrorDegLog: list = []
        self.switches: list[tuple[float, int, int]] = []  # [s], transition, mode

    def Reset(self, CurrentSimNanos):
        self.active = 0
        self._since_s = CurrentSimNanos / 1.0e9
        self._held_from.clear()
        self.switches.clear()

    def _error_deg(self) -> float:
        """[deg] the angle of the guidance error of the mode in force."""
        return math.degrees(4.0 * math.atan(float(np.linalg.norm(self.guidInMsgs[self.active]().sigma_BR))))

    def signal(self, name: str, t: float) -> float:
        """The value of one of ``schema.flight_software.MODE_SIGNALS`` now."""
        if name == "pointing_error_deg":
            return self._error_deg()
        if name == "body_rate_deg_s":
            return math.degrees(float(np.linalg.norm(self.navInMsg().omega_BN_B)))
        if name == "wheel_speed_fraction":
            speeds = self.rwSpeedsInMsg().wheelSpeeds
            return max(abs(float(speeds[k])) / limit for k, limit in enumerate(self.wheel_limits_rad_s))
        if name == "battery_fraction":
            return float(self.batteryInMsg().storageLevel) / self.battery_capacity_ws
        if name == "sunlight_fraction":
            return float(self.eclipseInMsg().shadowFactor)
        return t - self._since_s if name == "time_in_mode_s" else t

    def _due(self, index: int, transition, t: float) -> bool:
        """Whether ``transition``'s condition has held for its ``hold_s``."""
        value = self.signal(transition.signal, t)
        past = value > transition.value if transition.test == "above" else value < transition.value
        if not past:
            self._held_from.pop(index, None)
            return False
        return t - self._held_from.setdefault(index, t) >= transition.hold_s - 1.0e-9

    def _switch(self, t: float) -> None:
        mode = self.names[self.active]
        due = [index for index, transition in enumerate(self.transitions)
               if transition.from_mode in (ANY_MODE, mode) and transition.to_mode != mode
               and self._due(index, transition, t)]
        if due:
            self.active = self.names.index(self.transitions[due[0]].to_mode)
            self._since_s = t
            self._held_from.clear()
            self.switches.append((t, due[0], self.active))

    def UpdateState(self, CurrentSimNanos):
        t = CurrentSimNanos / 1.0e9  # [s] exactly rounded, for the comparisons
        self._switch(t)
        self.attGuidOutMsg.write(self.guidInMsgs[self.active](), CurrentSimNanos, self.moduleID)
        if self.logThinner.due(t):
            self.tLog.append(t)
            self.modeLog.append(self.active)
            self.pointingErrorDegLog.append(self._error_deg())


def result_series(module: ModeManager, name: str) -> list:
    """``<sc>.pointing_modes.*``: the mode in force (0 is the spacecraft's
    own ``fsw_mode``) and the angle from the attitude it asks for [deg]."""
    from .results import TimeSeries

    t = np.asarray(module.tLog, dtype=float)
    if not len(t):
        return []
    series: list[Any] = [
        TimeSeries(f"{name}.pointing_modes.mode", t, ("mode",), np.asarray(module.modeLog, dtype=float)[:, None], "-"),
        TimeSeries(f"{name}.pointing_modes.pointing_error_deg", t, ("pointing_error",),
                   np.asarray(module.pointingErrorDegLog, dtype=float)[:, None], "deg")]
    return series
