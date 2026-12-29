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
"""A payload that looks down from one altitude: slant range, incidence,
speed over the ground and the width of what it sees, over a sphere with the
central body's equatorial radius, from a circular orbit, without the body's
rotation (the design case; :mod:`.over_run` has none of these limits).

Wertz, Everett and Puschell, *Space Mission Engineering: The New SMAD*
(2011), chapter 10: ``sin(rho) = R/(R+h)``, ``cos(eps) = sin(eta)/sin(rho)``,
``lambda = 90 deg - eta - eps`` with the nadir angle eta, the elevation eps
at the target and the angle lambda at the centre of the Earth.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

SECONDS_PER_DAY = 86400.0


class PayloadError(ValueError):
    """Why a payload gives no result, for the person to read."""


@dataclass(frozen=True)
class View:
    """The place that a payload looks at from ``altitude_m`` with the angle
    ``off_nadir_deg`` from straight down, across the flight direction."""

    altitude_m: float
    off_nadir_deg: float
    radius_m: float  # [m] of the central body
    mu_m3_s2: float  # [m^3/s^2] of the central body
    inclination_deg: float = 90.0  # of the orbit, for a payload that needs a whole day
    node_deg: float = 0.0  # its right ascension of the ascending node
    mean_axis_m: float | None = None  # its mean semi-major axis, with J2; None: the radius and the altitude

    def __post_init__(self) -> None:
        if abs(self.off_nadir_deg) >= self.horizon_deg:
            raise PayloadError(f"{abs(self.off_nadir_deg):g} deg off nadir is past the horizon, which is at "
                               f"{self.horizon_deg:.2f} deg from {self.altitude_m / 1000.0:g} km")

    @property
    def horizon_deg(self) -> float:
        """[deg] The nadir angle of the horizon."""
        return math.degrees(math.asin(self.radius_m / (self.radius_m + self.altitude_m)))

    def earth_angle_rad(self, nadir_deg: float) -> float:
        """[rad] At the body's centre, from the point below to the place seen
        at ``nadir_deg`` (same sign); at the horizon and past it, the horizon's."""
        nadir = math.radians(max(-self.horizon_deg, min(self.horizon_deg, nadir_deg)))
        sine = max(-1.0, min(1.0, (self.radius_m + self.altitude_m) / self.radius_m * math.sin(nadir)))
        return math.asin(sine) - nadir

    @property
    def incidence_deg(self) -> float:
        """[deg] Between the line of sight and the vertical at the place."""
        return math.degrees(math.asin((self.radius_m + self.altitude_m) / self.radius_m
                                      * math.sin(math.radians(abs(self.off_nadir_deg)))))

    @property
    def slant_range_m(self) -> float:
        orbit, angle = self.radius_m + self.altitude_m, self.earth_angle_rad(self.off_nadir_deg)
        return math.sqrt(orbit ** 2 + self.radius_m ** 2 - 2.0 * orbit * self.radius_m * math.cos(angle))

    @property
    def period_s(self) -> float:
        return 2.0 * math.pi * math.sqrt((self.radius_m + self.altitude_m) ** 3 / self.mu_m3_s2)

    @property
    def orbits_per_day(self) -> float:
        return SECONDS_PER_DAY / self.period_s

    @property
    def ground_speed_m_s(self) -> float:
        """[m/s] Of the place seen, along the ground track."""
        return 2.0 * math.pi / self.period_s * self.radius_m * math.cos(self.earth_angle_rad(self.off_nadir_deg))

    def swath_m(self, half_angle_deg: float) -> float:
        """[m] Along the ground, between the places seen at ``half_angle_deg``
        to each side of the look direction."""
        return self.radius_m * (self.earth_angle_rad(self.off_nadir_deg + half_angle_deg)
                                - self.earth_angle_rad(self.off_nadir_deg - half_angle_deg))

    def past_horizon(self, half_angle_deg: float) -> bool:
        return abs(self.off_nadir_deg) + half_angle_deg >= self.horizon_deg
