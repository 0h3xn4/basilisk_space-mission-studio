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
"""What a spacecraft's state is right after a labelled Mission Sequence
command: the quantities a goal of a solve names (UXR-S6, decision TG-2).

Numpy only (no Basilisk), so it is tested with states made by hand. The
elements are osculating two-body elements about the central body, with
the body's gravitational parameter the run used; the altitude is the
distance less the body's equatorial radius, the same altitude the sweep
writes (``engine.sweep_values``).
"""

from __future__ import annotations

import math
from typing import NamedTuple

import numpy as np


class GoalQuantity(NamedTuple):
    """One quantity a goal may name: its title, unit, and whether it is an
    angle (a difference of angles is taken the short way round)."""

    title: str
    unit: str
    angle: bool = False


GOAL_QUANTITIES: dict[str, GoalQuantity] = {
    "radius_km": GoalQuantity("Distance from the central body", "km"),
    "altitude_km": GoalQuantity("Altitude (distance less the equatorial radius)", "km"),
    "speed_km_s": GoalQuantity("Speed", "km/s"),
    "position_x_km": GoalQuantity("Position, x (inertial)", "km"),
    "position_y_km": GoalQuantity("Position, y (inertial)", "km"),
    "position_z_km": GoalQuantity("Position, z (inertial)", "km"),
    "semi_major_axis_km": GoalQuantity("Semi-major axis", "km"),
    "eccentricity": GoalQuantity("Eccentricity", "-"),
    "inclination_deg": GoalQuantity("Inclination", "deg", True),
    "raan_deg": GoalQuantity("RAAN", "deg", True),
    "arg_periapsis_deg": GoalQuantity("Argument of periapsis", "deg", True),
    "true_anomaly_deg": GoalQuantity("True anomaly", "deg", True),
    "periapsis_altitude_km": GoalQuantity("Periapsis altitude", "km"),
    "apoapsis_altitude_km": GoalQuantity("Apoapsis altitude", "km"),
}


def elements(r_m, v_m_s, mu_m3_s2: float) -> dict[str, float]:
    """Osculating elements of a state: semi-major axis [m] (negative on a
    hyperbola), eccentricity, inclination, RAAN, argument of periapsis and
    true anomaly [rad, 0 to 2 pi]. On a circular orbit the argument of
    periapsis is 0 and the anomaly is counted from the node; on an
    equatorial one the RAAN is 0 and angles are counted from x."""
    r = np.asarray(r_m, dtype=float)
    v = np.asarray(v_m_s, dtype=float)
    rn, vn = float(np.linalg.norm(r)), float(np.linalg.norm(v))
    h = np.cross(r, v)
    hn = float(np.linalg.norm(h))
    e_vec = ((vn ** 2 - mu_m3_s2 / rn) * r - float(np.dot(r, v)) * v) / mu_m3_s2
    e = float(np.linalg.norm(e_vec))
    energy = 0.5 * vn ** 2 - mu_m3_s2 / rn  # [m^2/s^2]
    a = -mu_m3_s2 / (2.0 * energy) if energy != 0.0 else math.inf
    inc = math.acos(max(-1.0, min(1.0, h[2] / hn)))
    node = np.cross([0.0, 0.0, 1.0], h)
    nn = float(np.linalg.norm(node))
    tiny = 1e-11
    raan = math.atan2(node[1], node[0]) % (2 * math.pi) if nn > tiny * hn else 0.0
    node_hat = np.array([math.cos(raan), math.sin(raan), 0.0])
    h_hat = h / hn
    # Argument of latitude, from the node (or from x when equatorial).
    u = math.atan2(float(np.dot(np.cross(node_hat, r), h_hat)), float(np.dot(node_hat, r)))
    if e > tiny:
        nu = math.atan2(float(np.dot(np.cross(e_vec, r), h_hat)), float(np.dot(e_vec, r)))
        argp = (u - nu) % (2 * math.pi)
    else:
        nu, argp = u, 0.0
    return {"a": a, "e": e, "i": inc, "raan": raan, "argp": argp, "nu": nu % (2 * math.pi)}


def quantity(name: str, r_m, v_m_s, mu_m3_s2: float, radius_m: float) -> float:
    """The value of ``name`` (one of :data:`GOAL_QUANTITIES`), in its unit,
    for the state (``r_m`` [m], ``v_m_s`` [m/s]) about a body of
    gravitational parameter ``mu_m3_s2`` and equatorial radius
    ``radius_m``."""
    r = np.asarray(r_m, dtype=float)
    v = np.asarray(v_m_s, dtype=float)
    if name == "radius_km":
        return float(np.linalg.norm(r)) / 1e3
    if name == "altitude_km":
        return (float(np.linalg.norm(r)) - radius_m) / 1e3
    if name == "speed_km_s":
        return float(np.linalg.norm(v)) / 1e3
    if name.startswith("position_"):
        return float(r["xyz".index(name[len("position_")])]) / 1e3
    el = elements(r, v, mu_m3_s2)
    if name == "semi_major_axis_km":
        return el["a"] / 1e3
    if name == "eccentricity":
        return el["e"]
    if name in ("periapsis_altitude_km", "apoapsis_altitude_km"):
        if name == "apoapsis_altitude_km" and el["e"] >= 1.0:
            return math.inf
        side = -1.0 if name == "periapsis_altitude_km" else 1.0
        return (el["a"] * (1.0 + side * el["e"]) - radius_m) / 1e3
    angle = {"inclination_deg": "i", "raan_deg": "raan", "arg_periapsis_deg": "argp", "true_anomaly_deg": "nu"}
    if name in angle:
        return math.degrees(el[angle[name]])
    raise ValueError(f"unknown goal quantity {name!r}: one of {tuple(GOAL_QUANTITIES)}")


def difference(name: str, achieved: float, target: float) -> float:
    """``achieved - target`` in the quantity's unit; for an angle, the
    short way round (-180 to 180 deg)."""
    delta = achieved - target
    if GOAL_QUANTITIES[name].angle:
        delta = (delta + 180.0) % 360.0 - 180.0
    return delta
