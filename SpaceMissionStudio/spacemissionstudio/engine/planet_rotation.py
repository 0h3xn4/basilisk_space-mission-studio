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
"""Mid-step planet orientation for the gravity model (ECSS-Q-ST-80C
7.1.7a numerical accuracy; Phase 3 finding V-04, see
``compliance/phase3_log.md``).

**Problem.** Up to Basilisk 2.12, ``GravBodyData::computeGravityInertial``
(``gravityEffector.cpp``) took the planet orientation from the SPICE
message written at the end of each dynamics task step and extrapolates it
linearly inside the step, ``dcm_PfixN + dcm_PfixN_dot * dt``. A linear
extrapolation of a rotation matrix is not a rotation: it stretches
equatorial vectors by about ``(omega dt)^2 / 2``, and every gravity
evaluation passes through it, point mass included. At the 10 s default
step this acts like a relative GM error of about 1e-7: 148 m along-track
after one day in a 400 km two-body orbit, against Kepler's solution.

**Workaround** (no change to Basilisk; public messaging API only). The
gravity body reads its own copy of the SPICE planet message, in which the
orientation is the one at the middle of the step being integrated
(Basilisk integrates from ``t - h`` to ``t`` with the message written at
``t``, so the middle is ``t - h/2``), re-orthonormalised, and the rate is
zero, so Basilisk uses that one rotation for the whole step. The
remaining error is the orientation's deviation from the mid-step value,
of order ``omega h / 2`` for the tesseral terms only. One-day results: two-body
(template 01's circular orbit, a = 6778 km, rkf78 at 10 s) within 0.10 m of
Kepler, and e = 0.3 at 60 s within 0.03 m (measured 2026-12-13, audit
SIM-13; an earlier "within 1 mm" was not reproduced); degree 10 at 10 s
within 2 cm of a 0.25 s reference (66 m without the workaround).

**Basilisk 2.13 turns the planet as a rotation at each stage's own time,**
so the stretch is gone there. The app still uses this module on 2.13.0, so
that the change of version and this change stay apart (decision B213-6).
Measured over 6 h in the test's orbit: without the module, degree 10 at
60 s is 0.8 mm from a 1 s reference, and with it 0.53 m.

Ground stations, the atmosphere and attitude guidance keep reading the
unmodified SPICE message. So a gravity field that belongs to another
body-fixed frame than SPICE's gets its rotation here, in ``frame_turn``: the
Moon's and Mercury's (:func:`engine.gravity_field.frame_turns`).
"""

from __future__ import annotations

from typing import Any

import math

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel

from . import step_modules

#: Task priority: after the SPICE interface (500), before the spacecraft.
PRIORITY = 450


def _nearest_rotation(matrix: np.ndarray) -> np.ndarray:
    """Orthonormalise a nearly orthonormal matrix (one Newton step of the
    polar decomposition, exact to the square of its deviation)."""
    return 1.5 * matrix - 0.5 * matrix @ matrix.T @ matrix


def rotated(matrix: np.ndarray, rate: np.ndarray, shift_s: float) -> np.ndarray:
    """The orientation ``matrix`` (a J2000-to-fixed DCM) moved by
    ``shift_s`` along its rate ``rate`` (its time derivative): an exact
    rotation about the spin axis by the angle ``omega * shift_s``, with the
    rate taken as constant over the shift.

    The one-step :func:`_nearest_rotation` of the linear extrapolation is
    exact to the square of the step's angle only: at a 1800 s step it left
    a stretch of about 1e-5, which a two-body day turned into 8.6 km. A
    long step (the Prince-Dormand integrator, decision LRI-2) needs this
    one instead."""
    # dcm_dot = -[omega x] dcm, so [omega x] = -dcm_dot dcm^T (omega in the fixed frame).
    skew = -rate @ matrix.T
    omega = 0.5 * np.array([skew[2, 1] - skew[1, 2], skew[0, 2] - skew[2, 0], skew[1, 0] - skew[0, 1]])
    speed = float(np.linalg.norm(omega))  # [rad/s]
    if speed == 0.0:
        return matrix
    axis = omega / speed
    angle = -speed * shift_s  # [rad] the frame turns by -omega t about its axis
    cross = np.array([[0.0, -axis[2], axis[1]], [axis[2], 0.0, -axis[0]], [-axis[1], axis[0], 0.0]])
    turn = np.eye(3) + math.sin(angle) * cross + (1.0 - math.cos(angle)) * (cross @ cross)
    return turn @ matrix


class _PythonPlanetOrientation(sysModel.SysModel):
    """``MidStepPlanetOrientation`` of ``cpp/step_modules``, for an install without it."""

    def __init__(self):
        super().__init__()
        self.planetInMsg = messaging.SpicePlanetStateMsgReader()
        self.planetOutMsg = messaging.SpicePlanetStateMsg()
        self.shift_s = 0.0  # [s] from the message's time to the middle of the step
        self.exact = False
        self._turn = None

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
        dcm = np.array(source.J20002Pfix)
        dcm_dot = np.array(source.J20002Pfix_dot)
        if dcm_dot.any():
            dcm = rotated(dcm, dcm_dot, self.shift_s) if self.exact else _nearest_rotation(dcm + dcm_dot * self.shift_s)
        if self._turn is not None:
            dcm = self._turn @ dcm
        payload.J20002Pfix = dcm.tolist()
        payload.J20002Pfix_dot = np.zeros((3, 3)).tolist()
        self.planetOutMsg.write(payload, CurrentSimNanos, self.moduleID)


_MidStepPlanetOrientation: Any = step_modules.base("MidStepPlanetOrientation", _PythonPlanetOrientation)


class MidStepPlanetOrientation(_MidStepPlanetOrientation):
    """Copies a ``SpicePlanetStateMsg`` with ``J20002Pfix`` moved to the
    middle of the integration step and ``J20002Pfix_dot`` set to zero.
    ``exact`` turns the orientation by its rate (:func:`rotated`) instead
    of re-orthonormalising its linear extrapolation once; the dp87
    integrator uses it, the others keep the one step, so their results do
    not change (decision LRI-2). ``frame_turn``: a constant rotation from
    SPICE's body-fixed frame to the gravity field's, or None (decision
    GF-2)."""

    frame_turn: list | None = None

    def __init__(self, name: str, step_s: float, exact: bool = False, frame_turn: list | None = None):
        super().__init__()
        self.ModelTag = name
        self.shift_s = -0.5 * step_s  # [s] middle of the step that ends at the message time
        self.exact = exact
        self.frame_turn = frame_turn
        if frame_turn is not None:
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


def attach(sim, task_name: str, spice_object, grav_bodies: dict, body_names, step_s: float,
           exact: bool = False, turns: dict | None = None) -> list:
    """Insert one :class:`MidStepPlanetOrientation` per gravity body and
    subscribe the body to it (``exact``: see the class; ``turns``: the
    ``frame_turn`` of a body, by name). Returns the modules (kept alive by
    the caller)."""
    modules = []
    for index, name in enumerate(body_names):
        if name not in grav_bodies:
            continue
        module = MidStepPlanetOrientation(f"midStepOrientation_{name}", step_s, exact, (turns or {}).get(name))
        module.planetInMsg.subscribeTo(spice_object.planetStateOutMsgs[index])
        sim.AddModelToTask(task_name, module, PRIORITY)
        grav_bodies[name].planetBodyInMsg.subscribeTo(module.planetOutMsg)
        modules.append(module)
    return modules
