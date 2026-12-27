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

"""The planets around the Sun for the 3D view's Sun-centred camera (42
review I42-21, decisions VW-10 to VW-12): heliocentric positions from the
Keplerian elements of Standish's "Keplerian Elements for Approximate
Positions of the Major Planets" (JPL Solar System Dynamics, table 1, valid
1800 to 2050), turned from the J2000 ecliptic to EME2000.

The positions are good to a fraction of a degree in that span: enough to
show where the planets and the run are, not for navigation. A run around a
planet (or the Moon, drawn at the Earth) is placed at that planet.
"""

from __future__ import annotations

import math
from datetime import datetime

import numpy as np

AU_KM = 149597870.7  # [km] the astronomical unit (IAU 2012)
_OBLIQUITY_RAD = math.radians(23.43928)  # [rad] of the J2000 ecliptic to the equator
_J2000_JD = 2451545.0  # [d]

# a [AU], e [-], I [deg], L [deg], longitude of perihelion [deg], longitude of the node [deg], each with its rate
# per Julian century (Standish, table 1).
ELEMENTS = {
    "mercury": ((0.38709927, 0.00000037), (0.20563593, 0.00001906), (7.00497902, -0.00594749),
                (252.25032350, 149472.67411175), (77.45779628, 0.16047689), (48.33076593, -0.12534081)),
    "venus": ((0.72333566, 0.00000390), (0.00677672, -0.00004107), (3.39467605, -0.00078890),
              (181.97909950, 58517.81538729), (131.60246718, 0.00268329), (76.67984255, -0.27769418)),
    "earth": ((1.00000261, 0.00000562), (0.01671123, -0.00004392), (-0.00001531, -0.01294668),
              (100.46457166, 35999.37244981), (102.93768193, 0.32327364), (0.0, 0.0)),
    "mars": ((1.52371034, 0.00001847), (0.09339410, 0.00007882), (1.84969142, -0.00813131),
             (-4.55343205, 19140.30268499), (-23.94362959, 0.44441088), (49.55953891, -0.29257343)),
    "jupiter": ((5.20288700, -0.00011607), (0.04838624, -0.00013253), (1.30439695, -0.00183714),
                (34.39644051, 3034.74612775), (14.72847983, 0.21252668), (100.47390909, 0.20469106)),
}
PLANETS = tuple(ELEMENTS)
# 433 Eros the same way, for where its light comes from: fitted to JPL's ephemeris (engine.small_bodies) over 2000
# to 2050, and within 0.4 deg of it there. The view around the Sun does not show it.
_EROS = ((1.45811440, 0.00022538), (0.22277558, 0.00007309), (10.82976788, -0.00549588),
         (180.81947249, 20444.76627756), (123.05019677, 0.46454207), (-55.58064710, -0.55316743))
#: The planet a run's central body is drawn at ("earth" stands for the Earth-Moon barycentre).
BODY_PLANET = {"sun": None, "mercury": "mercury", "venus": "venus", "earth": "earth", "moon": "earth",
               "mars barycenter": "mars", "jupiter barycenter": "jupiter", "eros": None}


def _centuries(epoch: datetime, seconds) -> np.ndarray:
    base = (epoch - datetime(2000, 1, 1, 12)).total_seconds()
    return (base + np.asarray(seconds, dtype=float)) / (86400.0 * 36525.0)


def _elements(planet: str, t_cy: np.ndarray):
    (a, da), (e, de), (i, di), (mean_l, dl), (peri, dperi), (node, dnode) = \
        _EROS if planet == "eros" else ELEMENTS[planet]
    return (a + da * t_cy, e + de * t_cy, np.radians(i + di * t_cy), np.radians(mean_l + dl * t_cy),
            np.radians(peri + dperi * t_cy), np.radians(node + dnode * t_cy))


def _to_eme2000(a, e, inc, node, arg, anomaly_e) -> np.ndarray:
    """Positions [km] (n, 3) on the ellipse at eccentric anomalies
    ``anomaly_e``, turned to EME2000."""
    xp, yp = a * (np.cos(anomaly_e) - e), a * np.sqrt(1.0 - e * e) * np.sin(anomaly_e)
    cw, sw, cn, sn, ci, si = np.cos(arg), np.sin(arg), np.cos(node), np.sin(node), np.cos(inc), np.sin(inc)
    x = (cw * cn - sw * sn * ci) * xp + (-sw * cn - cw * sn * ci) * yp
    y = (cw * sn + sw * cn * ci) * xp + (-sw * sn + cw * cn * ci) * yp
    z = (sw * si) * xp + (cw * si) * yp
    ce, se = math.cos(_OBLIQUITY_RAD), math.sin(_OBLIQUITY_RAD)
    return AU_KM * np.column_stack([x, ce * y - se * z, se * y + ce * z])


def position_km(planet: str, epoch: datetime, seconds) -> np.ndarray:
    """``planet``'s heliocentric position [km] (n, 3), EME2000, at
    ``seconds`` after ``epoch`` (UTC, naive)."""
    a, e, inc, mean_l, peri, node = _elements(planet, _centuries(epoch, np.atleast_1d(seconds)))
    mean = np.mod(mean_l - peri + math.pi, 2.0 * math.pi) - math.pi
    anomaly_e = mean + e * np.sin(mean)
    for _ in range(30):  # Newton on Kepler's equation; e < 0.21
        anomaly_e = anomaly_e - (anomaly_e - e * np.sin(anomaly_e) - mean) / (1.0 - e * np.cos(anomaly_e))
    return _to_eme2000(a, e, inc, node, peri - node, anomaly_e)


def orbit_km(planet: str, epoch: datetime, points: int = 181) -> np.ndarray:
    """``planet``'s orbit at ``epoch`` as a closed line of ``points``
    positions [km], EME2000."""
    a, e, inc, _l, peri, node = (np.full(points, value) for value in _elements(planet, _centuries(epoch, [0.0])))
    return _to_eme2000(a, e, inc, node, peri - node, np.linspace(0.0, 2.0 * math.pi, points))


def body_position_km(central_body: str, epoch: datetime, seconds) -> np.ndarray | None:
    """Where the run's central body is drawn [km] (n, 3) about the Sun, or
    None for a body this view does not place (a small body)."""
    if central_body == "sun":
        return np.zeros((len(np.atleast_1d(seconds)), 3))
    planet = BODY_PLANET.get(central_body)
    return None if planet is None else position_km(planet, epoch, seconds)


def sun_direction(central_body: str, epoch: datetime, seconds) -> np.ndarray | None:
    """Unit vectors (n, 3), EME2000, from the run's central body to the Sun,
    good to a fraction of a degree; None around the Sun itself."""
    planet = "eros" if central_body == "eros" else BODY_PLANET.get(central_body)
    if planet is None:
        return None
    away = position_km(planet, epoch, seconds)
    return -away / np.linalg.norm(away, axis=1, keepdims=True)
