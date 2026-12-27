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
"""The numbers of a finite burn (``maneuver`` with ``burn`` "finite";
decisions FB-1 to FB-8): how long it lasts, the propellant it uses, where
it points and what it loses against an instant burn. No Basilisk here:
``engine.finite_burn_controller`` flies the burn in the simulation.

**Rocket equation.** With thrust F, specific impulse Isp, standard gravity
g0 and the mass m0 at ignition, a delta-V dV takes the propellant
``m0 (1 - exp(-dV / (g0 Isp)))`` at the flow ``F / (g0 Isp)`` (G. P. Sutton
and O. Biblarz, Rocket Propulsion Elements, 9th ed., Sec. 4.1).

**Gravity loss.** An instant burn works at one point of the orbit. A finite
burn works along an arc, partly where the speed is lower and, held in
inertial axes, partly at an angle to the velocity. :func:`gravity_loss_m_s`
is the delta-V of the finite burn less that of the instant burn, at the
planned point and in the same direction, that gives the orbit the same
energy (H. M. Robbins, "An Analytical Study of the Impulsive
Approximation", AIAA Journal 4(8), 1966). Both burns fly in two-body
gravity from the state at ignition, so the figure is the loss alone and not
the perturbations during the burn. A burn across the velocity hardly
changes the energy: it has no such figure.
"""

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np

from .. import constants

G0_M_S2 = constants.STANDARD_GRAVITY_M_S2  # [m/s^2]
#: What the numbers leave out, shown with them (docs/models/finite-burns.md).
LIMITS = ("Constant thrust and specific impulse, without the attitude or a tank. The gravity loss is against an "
          "instant burn in two-body gravity.")
#: Below this cosine between the burn and the velocity, a loss in energy says nothing about the burn.
MIN_ENERGY_COSINE = 0.1  # [-]
#: The most of the spacecraft's mass one burn may use.
MAX_PROPELLANT_FRACTION = 0.95  # [-]


class FiniteBurnError(ValueError):
    """A burn that the spacecraft cannot fly."""


def burn_time_s(delta_v_m_s: float, mass_kg: float, thrust_n: float, isp_s: float) -> float:
    """How long [s] a burn of ``delta_v_m_s`` lasts from the mass ``mass_kg``."""
    return propellant_kg(delta_v_m_s, mass_kg, isp_s) * G0_M_S2 * isp_s / thrust_n


def propellant_kg(delta_v_m_s: float, mass_kg: float, isp_s: float) -> float:
    """The propellant [kg] that ``delta_v_m_s`` takes from the mass ``mass_kg``."""
    return -mass_kg * math.expm1(-delta_v_m_s / (G0_M_S2 * isp_s))


def delta_v_m_s(time_s: float, mass_kg: float, thrust_n: float, isp_s: float) -> float:
    """The delta-V [m/s] of a burn of ``time_s``; infinite when the mass is burnt before its end."""
    left = 1.0 - thrust_n * time_s / (G0_M_S2 * isp_s * mass_kg)  # [-]
    return -G0_M_S2 * isp_s * math.log(left) if left > 0.0 else math.inf


def check_mass(delta_v: float, mass_kg: float, isp_s: float) -> None:
    """Raises :class:`FiniteBurnError` when ``delta_v`` [m/s] would burn more of the spacecraft than it can hold."""
    used = propellant_kg(delta_v, mass_kg, isp_s) if math.isfinite(delta_v) else mass_kg
    if used > MAX_PROPELLANT_FRACTION * mass_kg:
        raise FiniteBurnError(f"the burn would use {used:.4g} kg of propellant; the spacecraft's whole mass is "
                              f"{mass_kg:.4g} kg")


def _gravity(r_m: np.ndarray, mu: float) -> np.ndarray:
    return -mu * r_m / float(np.linalg.norm(r_m)) ** 3  # [m/s^2]


def fly(r_m, v_m_s, mu: float, time_s: float, mass_kg: float, thrust_n: float, isp_s: float,
        direction: Callable[[np.ndarray, np.ndarray], np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """The state after a burn of ``time_s`` in two-body gravity: fixed-step
    RK4 with the exact mass at each stage. ``direction(r, v)`` is the unit
    vector of the thrust."""
    y = np.concatenate([np.asarray(r_m, dtype=float), np.asarray(v_m_s, dtype=float)])
    natural_s = math.sqrt(float(np.linalg.norm(y[:3])) ** 3 / mu)  # [s] a radian of the circular orbit here
    steps = min(max(64, math.ceil(time_s / (0.02 * natural_s))), 20_000)
    h = time_s / steps  # [s]
    flow = thrust_n / (G0_M_S2 * isp_s)  # [kg/s]

    def rate(t: float, state: np.ndarray) -> np.ndarray:
        push = thrust_n / (mass_kg - flow * t) * direction(state[:3], state[3:])  # [m/s^2]
        return np.concatenate([state[3:], _gravity(state[:3], mu) + push])

    for k in range(steps):
        t = k * h
        k1 = rate(t, y)
        k2 = rate(t + 0.5 * h, y + 0.5 * h * k1)
        k3 = rate(t + 0.5 * h, y + 0.5 * h * k2)
        k4 = rate(t + h, y + h * k3)
        y = y + h / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
    return y[:3], y[3:]


def gravity_loss_m_s(r_m, v_m_s, planned: tuple[np.ndarray, np.ndarray], mu: float, delta_v: float, mass_kg: float,
                     thrust_n: float, isp_s: float,
                     direction: Callable[[np.ndarray, np.ndarray], np.ndarray]) -> float | None:
    """The burn's loss [m/s] (module docstring), or None where the burn is
    across the velocity. ``r_m`` and ``v_m_s`` are the state at ignition,
    ``planned`` the position and velocity on the orbit without the burn
    where the instant burn would work. Negative when the finite burn gives
    more energy than the instant one (one that starts early, before a
    faster part of the orbit)."""
    r_ref, v_ref = planned
    along = float(np.dot(v_ref, direction(r_ref, v_ref)))  # [m/s]
    if abs(along) < MIN_ENERGY_COSINE * float(np.linalg.norm(v_ref)):
        return None
    r_end, v_end = fly(r_m, v_m_s, mu, burn_time_s(delta_v, mass_kg, thrust_n, isp_s), mass_kg, thrust_n, isp_s,
                       direction)
    gained = _energy(r_end, v_end, mu) - _energy(r_ref, v_ref, mu)  # [J/kg]
    inside = along * along + 2.0 * gained
    if inside < 0.0:  # no instant burn in that direction reaches the energy
        return None
    return delta_v - (math.copysign(math.sqrt(inside), along) - along)


def _energy(r_m: np.ndarray, v_m_s: np.ndarray, mu: float) -> float:
    return 0.5 * float(np.dot(v_m_s, v_m_s)) - mu / float(np.linalg.norm(r_m))  # [J/kg]
