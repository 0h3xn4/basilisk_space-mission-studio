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
"""Copies of a planet's SPICE state: with its orientation in the axes of
its gravity field, and under another name.

The gravity model reads a planet's orientation from SPICE's message.
Basilisk 2.13 turns it as a rotation to the time of each stage of a step
(``gravityEffector.cpp``, by the message's own rate). Up to 2.12 it
extrapolated the matrix linearly, which is no rotation: 148 m after one day
in a 400 km two-body orbit at the 10 s step (Phase 3 finding F-01,
``compliance/phase3_log.md``). The app then gave the gravity model the
orientation at the middle of the step. It no longer does (decision B213-12).

**The axes of a gravity field.** The Moon's and Mercury's fields belong to
another body-fixed frame than SPICE's (:func:`engine.gravity_field.frame_turns`,
decision GF-2). :class:`FieldAxesOrientation` turns the orientation into it
for the gravity model. Ground stations, the atmosphere and attitude guidance
read SPICE's own message.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel

from . import step_modules

#: Task priority: after the SPICE interface (500), before the spacecraft.
PRIORITY = 450

#: The tag of a body's module is this and the body's name.
FIELD_AXES_PREFIX = "fieldAxes_"


class _PythonFieldAxes(sysModel.SysModel):
    """``FieldAxesOrientation`` of ``cpp/step_modules``, for an install without it."""

    def __init__(self):
        super().__init__()
        self.planetInMsg = messaging.SpicePlanetStateMsgReader()
        self.planetOutMsg = messaging.SpicePlanetStateMsg()
        self._turn = np.eye(3)

    def setFrameTurn(self, matrix):
        self._turn = np.array(matrix)

    def Reset(self, CurrentSimNanos):
        if self.planetInMsg.isWritten():
            self.UpdateState(CurrentSimNanos)

    def UpdateState(self, CurrentSimNanos):
        # The reader returns a view of the SPICE message: copy, never modify it.
        source = self.planetInMsg()
        payload = messaging.SpicePlanetStateMsgPayload()
        for name in ("J2000Current", "PlanetName", "PositionVector", "VelocityVector", "computeOrient"):
            setattr(payload, name, getattr(source, name))
        payload.J20002Pfix = (self._turn @ np.array(source.J20002Pfix)).tolist()
        payload.J20002Pfix_dot = (self._turn @ np.array(source.J20002Pfix_dot)).tolist()
        self.planetOutMsg.write(payload, CurrentSimNanos, self.moduleID)


_FieldAxesOrientation: Any = step_modules.base("FieldAxesOrientation", _PythonFieldAxes)


class FieldAxesOrientation(_FieldAxesOrientation):
    """Copies a ``SpicePlanetStateMsg`` with its orientation, and the rate
    of it, turned by ``frame_turn``: the constant rotation from SPICE's
    body-fixed frame to the gravity field's (decision GF-2)."""

    frame_turn: list | None = None  # on the class, for the extension's version takes no new attribute

    def __init__(self, name: str, frame_turn: list):
        super().__init__()
        self.ModelTag = name
        self.frame_turn = frame_turn
        self.setFrameTurn(np.asarray(frame_turn, dtype=float).tolist())


class _PythonRenamedPlanet(sysModel.SysModel):
    """``RenamedPlanetState`` of ``cpp/step_modules``, for an install without it."""

    def __init__(self):
        super().__init__()
        self.planetInMsg = messaging.SpicePlanetStateMsgReader()
        self.planetOutMsg = messaging.SpicePlanetStateMsg()
        self.planetName = ""

    def UpdateState(self, CurrentSimNanos):
        source = self.planetInMsg()
        payload = messaging.SpicePlanetStateMsgPayload()
        for name in ("J2000Current", "PositionVector", "VelocityVector", "J20002Pfix", "J20002Pfix_dot",
                     "computeOrient"):
            setattr(payload, name, getattr(source, name))
        payload.PlanetName = self.planetName
        self.planetOutMsg.write(payload, CurrentSimNanos, self.moduleID)


_RenamedPlanetState: Any = step_modules.base("RenamedPlanetState", _PythonRenamedPlanet)


class RenamedPlanetState(_RenamedPlanetState):
    """Copies a ``SpicePlanetStateMsg`` under another ``PlanetName``.
    Basilisk's ``eclipse`` knows the planets' radii by name and takes any
    other body only as ``"custom"`` with its ``rEqCustom``."""

    def __init__(self, name: str, planet_name: str):
        super().__init__()
        self.ModelTag = name
        self.planetName = planet_name


def attach(sim, task_name: str, spice_object, grav_bodies: dict, body_names, turns: dict) -> list:
    """Give each gravity body named in ``turns`` its orientation in the axes
    of its gravity field: one :class:`FieldAxesOrientation` between SPICE's
    message and the body. Every other body keeps SPICE's own message, which
    Basilisk's ``createSpiceInterface`` subscribed it to. Returns the
    modules (kept alive by the caller)."""
    modules = []
    for index, name in enumerate(body_names):
        if name not in turns or name not in grav_bodies:
            continue
        module = FieldAxesOrientation(FIELD_AXES_PREFIX + name, turns[name])
        module.planetInMsg.subscribeTo(spice_object.planetStateOutMsgs[index])
        sim.AddModelToTask(task_name, module, PRIORITY)
        grav_bodies[name].planetBodyInMsg.subscribeTo(module.planetOutMsg)
        modules.append(module)
    return modules
