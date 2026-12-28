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
"""When a ``propagate`` step stops at an orbital event (decisions SE-1 to
SE-6): :class:`Crossing` watches one quantity of the spacecraft's state at
each dynamics step and says when it passes its target in the wanted
direction. No Basilisk here: ``engine.mission_engine`` asks it from
Basilisk's own event handler.

Each kind of :data:`KINDS` is a **margin**: a number that is negative
before the event, zero at it and positive after it. The event is the step
at which the margin goes from below zero to zero or above, so the run
stops within one dynamics step after it.

* ``periapsis``, ``apoapsis``: the radial velocity, and its negative.
* ``ascending_node``, ``descending_node``: the distance above the equator
  of the inertial frame (the plane that the RAAN counts in), and its
  negative.
* ``true_anomaly``: the osculating true anomaly less the target, within
  half a turn either way. On a circular orbit the periapsis, and so the
  anomaly, is not defined: use a node or a latitude there.
* ``altitude_...``: the height over the central body's equatorial radius,
  as everywhere in the app. ``distance_...``: the distance from its centre.
* ``latitude_...``: the latitude under the spacecraft, geodetic on the
  Earth (WGS-84), from the body's own orientation.

A step that starts at its event does not stop there: the next one counts.
"""

from __future__ import annotations

import math
from collections.abc import Callable

import numpy as np

from ..schema.command import EVENT_VALUES
from . import geodesy

#: How near to zero the first margin counts as at the event, by the margin's unit.
_AT_START = {"m/s": 1.0e-6, "m": 1.0e-3, "rad": 1.0e-9}


def _radial_velocity(r_m, v_m_s) -> float:
    return float(np.dot(r_m, v_m_s) / np.linalg.norm(r_m))  # [m/s]


def true_anomaly_rad(r_m: np.ndarray, v_m_s: np.ndarray, mu: float) -> float:
    """The osculating true anomaly [rad], from 0 to 2 pi; NaN on a straight or exactly circular orbit."""
    h = np.cross(r_m, v_m_s)
    r_hat = r_m / np.linalg.norm(r_m)
    e_vec = np.cross(v_m_s, h) / mu - r_hat
    size = float(np.linalg.norm(h) * np.linalg.norm(e_vec))
    if size == 0.0:
        return math.nan
    return math.atan2(float(np.dot(h, np.cross(e_vec, r_hat))) / float(np.linalg.norm(h)),
                      float(np.dot(e_vec, r_hat))) % (2.0 * math.pi)


def latitude_rad(r_m: np.ndarray, dcm_PN: np.ndarray, ellipsoid: geodesy.Ellipsoid) -> float:
    """The geodetic latitude [rad] under an inertial position, with the body's orientation ``dcm_PN``."""
    return geodesy.pcpf_to_geodetic(np.asarray(dcm_PN) @ np.asarray(r_m), ellipsoid)[0]


#: Each event of the spacecraft's state: (the unit of its margin, margin(r [m], v [m/s], value in km or deg, body)).
KINDS: dict[str, tuple[str, Callable]] = {
    "periapsis": ("m/s", lambda r, v, value, body: _radial_velocity(r, v)),
    "apoapsis": ("m/s", lambda r, v, value, body: -_radial_velocity(r, v)),
    "ascending_node": ("m", lambda r, v, value, body: float(r[2])),
    "descending_node": ("m", lambda r, v, value, body: -float(r[2])),
    "true_anomaly": ("rad", lambda r, v, value, body: math.remainder(
        true_anomaly_rad(r, v, body.mu) - math.radians(value), 2.0 * math.pi)),
    "altitude_rising": ("m", lambda r, v, value, body: float(np.linalg.norm(r)) - body.radius_m - 1000.0 * value),
    "altitude_falling": ("m", lambda r, v, value, body: 1000.0 * value - (float(np.linalg.norm(r)) - body.radius_m)),
    "distance_rising": ("m", lambda r, v, value, body: float(np.linalg.norm(r)) - 1000.0 * value),
    "distance_falling": ("m", lambda r, v, value, body: 1000.0 * value - float(np.linalg.norm(r))),
    "latitude_northbound": ("rad", lambda r, v, value, body: body.latitude_rad(r) - math.radians(value)),
    "latitude_southbound": ("rad", lambda r, v, value, body: math.radians(value) - body.latitude_rad(r)),
}


class Body:
    """What a margin needs of the central body: ``mu`` [m^3/s^2], its
    equatorial radius [m] and, for a latitude, its orientation:
    ``dcm_PN()`` as it is now."""

    def __init__(self, name: str, mu: float, radius_m: float, dcm_PN: Callable[[], np.ndarray]):
        self.mu, self.radius_m, self._dcm_PN = mu, radius_m, dcm_PN
        self._ellipsoid = geodesy.ellipsoid_for(name, radius_m)

    def latitude_rad(self, r_m: np.ndarray) -> float:
        return latitude_rad(r_m, self._dcm_PN(), self._ellipsoid)


class Crossing:
    """Watches for the next event of ``kind`` (:data:`KINDS`), with the
    step's ``params`` for its value. ``shift(r, v)`` gives the state that is
    looked at instead of the one given: a centred burn looks half its burn
    time ahead."""

    def __init__(self, kind: str, params: dict, body: Body,
                 shift: Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]] | None = None):
        unit, self._margin = KINDS[kind]
        self._at_start = _AT_START[unit]
        self._value = float(params[EVENT_VALUES[kind][0]]) if kind in EVENT_VALUES else 0.0
        self._body, self._shift = body, shift
        self._previous: float | None = None

    def passed(self, r_m: np.ndarray, v_m_s: np.ndarray) -> bool:
        """True at the first state after the event; call it once per step, in order."""
        if self._shift is not None:
            r_m, v_m_s = self._shift(r_m, v_m_s)
        margin = self._margin(r_m, v_m_s, self._value, self._body)
        previous, self._previous = self._previous, margin
        if previous is None:
            if abs(margin) < self._at_start:
                # Starting at the event itself: it does not count, whatever the sign of the rounding;
                # the state is taken as just past it, so the next one ends the run (F-10).
                self._previous = self._at_start
            return False
        # An angle also goes from +pi to -pi: that is a jump, not the target. A real step is less than half a turn.
        return previous < 0.0 <= margin
