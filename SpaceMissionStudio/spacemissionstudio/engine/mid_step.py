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
"""The spacecraft state at the middle of the dynamics step, for the
models that Basilisk refreshes only once per step (decision LRI-2).

**Problem.** Basilisk integrates a spacecraft from ``t - h`` to ``t`` when
the dynamics task runs at ``t``. The modules before it on the task (the
eclipse model, the atmosphere) read the spacecraft state of ``t - h``, and
the forces hold their output for the whole step: the shadow and the
density lag the orbit by half a step on average. That lag is a bias, not
noise: the eclipse arc and the density pattern move along the orbit, and
the along-track work of SRP and drag changes in one direction. Measured
2026-12-19, 700 km Sun-synchronous orbit, degree 8, drag, SRP, Sun and
Moon, ten days against a 10 s step: SRP alone moved the orbit 330 m at a
60 s step and 4.2 km at 600 s (without SRP, 5 m and 0.5 km).

**Workaround** (no change to Basilisk; public messaging API only), for
the dp87 integrator only, so the results of the others do not change:
:class:`MidStepState` writes a copy of the spacecraft state moved forward
by half a step along a Kepler orbit (:func:`kepler_shift`), and the
eclipse model, the atmosphere's geodetic proxy and the wind model read
that copy. A value held over the step then belongs to its middle (the
midpoint rule), so the half-step lag is gone. The force models (drag,
SRP) still use the real state at every stage of the integrator. The
Kepler shift leaves out the perturbations over half a step: J2 moves a
LEO spacecraft a few hundred metres from it in 300 s, which shifts an
eclipse edge by well under a second.
"""

from __future__ import annotations

from typing import Any

import math

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.architecture import messaging, sysModel

from . import step_modules

PRIORITY = 452  # after the SPICE interface (500), before the planet orientation copies (450) and the proxies


def _stumpff(z: float) -> tuple[float, float]:
    """Stumpff's ``(C(z), S(z))``."""
    if z > 1e-6:
        root = math.sqrt(z)
        return (1.0 - math.cos(root)) / z, (root - math.sin(root)) / (root ** 3)
    if z < -1e-6:
        root = math.sqrt(-z)
        return (math.cosh(root) - 1.0) / -z, (math.sinh(root) - root) / (root ** 3)
    return 0.5 - z / 24.0 + z * z / 720.0, 1.0 / 6.0 - z / 120.0 + z * z / 5040.0


def kepler_shift(r_m: np.ndarray, v_m_s: np.ndarray, mu_m3_s2: float, dt_s: float) -> tuple[np.ndarray, np.ndarray]:
    """Position and velocity ``dt_s`` after ``(r_m, v_m_s)`` on the
    two-body orbit about a body of ``mu_m3_s2``: Lagrange's f and g with
    the universal anomaly (H. D. Curtis, Orbital Mechanics for Engineering
    Students, Algorithm 3.3 and 3.4), so ellipses, parabolas and
    hyperbolas alike."""
    r0 = float(np.linalg.norm(r_m))  # [m]
    if dt_s == 0.0 or r0 == 0.0 or mu_m3_s2 <= 0.0:
        return np.array(r_m, dtype=float), np.array(v_m_s, dtype=float)
    sqrt_mu = math.sqrt(mu_m3_s2)
    radial = float(np.dot(r_m, v_m_s)) / r0  # [m/s]
    alpha = 2.0 / r0 - float(np.dot(v_m_s, v_m_s)) / mu_m3_s2  # [1/m] reciprocal semi-major axis
    chi = sqrt_mu * abs(alpha) * dt_s if alpha != 0.0 else sqrt_mu * dt_s / r0  # [m^0.5] first guess
    for _ in range(50):
        z = alpha * chi * chi
        c, s = _stumpff(z)
        f = (r0 * radial / sqrt_mu * chi * chi * c + (1.0 - alpha * r0) * chi ** 3 * s + r0 * chi
             - sqrt_mu * dt_s)
        df = r0 * radial / sqrt_mu * chi * (1.0 - z * s) + (1.0 - alpha * r0) * chi * chi * c + r0
        step = f / df
        chi -= step
        if abs(step) <= 1e-12 * max(1.0, abs(chi)):
            break
    z = alpha * chi * chi
    c, s = _stumpff(z)
    f_l = 1.0 - chi * chi / r0 * c
    g_l = dt_s - chi ** 3 / sqrt_mu * s  # [s]
    r_new = f_l * np.asarray(r_m, dtype=float) + g_l * np.asarray(v_m_s, dtype=float)
    r1 = float(np.linalg.norm(r_new))
    fdot = sqrt_mu / (r1 * r0) * (alpha * chi ** 3 * s - chi)  # [1/s]
    gdot = 1.0 - chi * chi / r1 * c
    v_new = fdot * np.asarray(r_m, dtype=float) + gdot * np.asarray(v_m_s, dtype=float)
    return r_new, v_new


class _PythonMidStep(sysModel.SysModel):
    """``MidStepState`` of ``cpp/step_modules``, for an install without it."""

    def __init__(self):
        super().__init__()
        self.scStateInMsg = messaging.SCStatesMsgReader()
        self.scStateOutMsg = messaging.SCStatesMsg()
        self.shift_s = 0.0  # [s] from the start of the step to its middle
        self.mu_m3_s2 = 0.0  # [m^3/s^2]
        self.shift_at_start = False

    def Reset(self, CurrentSimNanos):
        if self.scStateInMsg.isWritten():
            self.UpdateState(CurrentSimNanos)

    def UpdateState(self, CurrentSimNanos):
        source = self.scStateInMsg()
        payload = messaging.SCStatesMsgPayload()
        for name in ("r_CN_N", "v_CN_N", "sigma_BN", "omega_BN_B", "TotalAccumDVBdy", "TotalAccumDV_BN_B",
                     "nonConservativeAccelpntB_B", "omegaDot_BN_B", "MRPSwitchCount"):
            setattr(payload, name, getattr(source, name))
        shift_s = self.shift_s if CurrentSimNanos > 0 or self.shift_at_start else 0.0  # [s]
        r_m, v_m_s = kepler_shift(np.array(source.r_BN_N), np.array(source.v_BN_N), self.mu_m3_s2, shift_s)
        payload.r_BN_N = r_m.tolist()
        payload.v_BN_N = v_m_s.tolist()
        self.scStateOutMsg.write(payload, CurrentSimNanos, self.moduleID)


_MidStepState: Any = step_modules.base("MidStepState", _PythonMidStep)


class MidStepState(_MidStepState):
    """Copies an ``SCStatesMsg`` with the position and velocity moved half a
    dynamics step forward on the Kepler orbit about the central body (the
    state relative to it: ``r_BN_N`` is central-body-centred, as
    ``spice_object.zeroBase`` makes it). Attitude and the rest are copied
    unchanged. At t = 0 the state is copied as it is: no step integrates
    with what the models read then, and the series recorded then (the
    sunlight, the density) keep the initial state's time (decision MSE-2)."""

    def __init__(self, name: str, step_s: float, mu_m3_s2: float, shift_at_start: bool = False):
        super().__init__()
        self.ModelTag = name
        self.shift_s = 0.5 * step_s  # [s] from the start of the step to its middle
        self.mu_m3_s2 = mu_m3_s2  # [m^3/s^2]
        # In an environment task of its own (decision TRATE-2) the value read
        # at t = 0 is held over the first steps, so it is moved too.
        self.shift_at_start = shift_at_start

    @property
    def RNGSeed(self):
        """None: this model draws no random numbers, so it has no seed to
        give (decision MSE-3). Basilisk's Monte Carlo Controller draws one
        seed for every model that has ``RNGSeed`` before it draws the
        dispersions, from the same generator; a seed for this model would
        move every dispersion drawn after it. ``engine.seeds`` skips it too,
        so the provenance lists no seed for it."""
        raise AttributeError("MidStepState draws no random numbers")


def attach(sim, task_name: str, name: str, sc_state_out_msg, step_s: float, mu_m3_s2: float,
           shift_at_start: bool = False) -> MidStepState:
    """Insert a :class:`MidStepState` for one spacecraft; returns it (the
    caller keeps it alive and gives its ``scStateOutMsg`` to the models
    that need the mid-step state). ``step_s`` is the step of the task the
    models run in: the dynamics step, or the environment's own rate."""
    module = MidStepState(f"midStepState_{name}", step_s, mu_m3_s2, shift_at_start)
    module.scStateInMsg.subscribeTo(sc_state_out_msg)
    sim.AddModelToTask(task_name, module, PRIORITY)
    return module
