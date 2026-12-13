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

"""Sun-synchronous orbit design helpers -- ``math``, ``datetime`` and ERFA,
Basilisk-free (same "independently-testable, no Basilisk import needed"
precedent as :mod:`engine.constellation`'s own docstring describes about
itself).

Moved here (Phase 6 audit fix) from ``scripts/_generate_templates.py``,
where these were originally written as the dev-only template generator's
own private helpers -- real, verified orbital-mechanics functions that
happened to be trapped somewhere the running app could never import them.
That meant 12 of the 20 bundled templates used a Sun-synchronous orbit a
user could SEE in the GUI but never actually reproduce by hand when
building a bespoke scenario from scratch (there was no way to compute the
matching inclination/RAAN without reading this project's own source). The
generator script now imports these from here instead of defining its own
copy, so there's exactly one implementation and zero drift risk between
the bundled templates and whatever the GUI computes.
"""

from __future__ import annotations

import math
from datetime import UTC

import erfa
import numpy as np

from .. import constants
from ..schema.epochs import parse_epoch_utc
from . import time_system

# J2/Req/mu below are Basilisk's own real Earth constants, confirmed
# directly against a real build (not guessed):
#   from Basilisk.utilities import orbitalMotion, simIncludeGravBody
#   orbitalMotion.J2_EARTH == 0.001082616
#   simIncludeGravBody.gravBodyFactory().createEarth().radEquator == 6378136.6 [m]
#   simIncludeGravBody.gravBodyFactory().createEarth().mu == 398600436000000.0 [m^3/s^2]
# Matches gui.template_wizard's own already-established _EARTH_RADIUS_KM
# constant exactly (same source).
_EARTH_J2 = constants.EARTH_J2  # [-] the one set (spacemissionstudio.constants)
_EARTH_REQUATOR_KM = constants.EARTH_EQUATORIAL_RADIUS_M / 1000.0  # [km]
_EARTH_MU_KM3_S2 = constants.EARTH_GM_M3_S2 / 1e9  # [km^3/s^2]
_TROPICAL_YEAR_DAYS = 365.2421897  # [day] mean interval between vernal equinoxes

# Default LTAN used throughout this project's bundled templates -- the
# most common real operational choice for Earth-observation/commercial
# smallsats ("SSO (10:30 AM) orbits").
DEFAULT_LTAN_HOUR = 10.5  # [hr]


def sun_synchronous_inclination_deg(semi_major_axis_km: float, eccentricity: float = 0.0) -> float:
    """The real inclination (deg) whose J2 secular nodal regression rate
    exactly matches the mean Sun's own apparent eastward motion
    (360 deg / tropical year) -- the defining property of a Sun
    -synchronous orbit (RAAN drifts in step with the Sun, so local solar
    time at the ascending node stays constant year-round).

    Standard first-order J2 secular RAAN-rate formula (e.g. Vallado,
    *Fundamentals of Astrodynamics and Applications*):
    ``dRAAN/dt = -1.5 * n * J2 * (Req/p)^2 * cos(i)``, ``n = sqrt(mu/a^3)``,
    ``p = a*(1-e^2)``. Solved here for ``i`` given the target rate.

    Verified directly against this project's own existing reference value
    (not just derived in the abstract): evaluates to 97.40 deg at a
    6878.1366 km semi-major axis (500 km altitude circular) -- matching
    ``engine.spacecraft_templates._placeholder_orbit()``'s own
    ``inclination_deg=97.4  # sun-synchronous at ~500 km`` comment exactly.
    """
    a = semi_major_axis_km
    p = a * (1.0 - eccentricity**2)
    mean_motion = math.sqrt(_EARTH_MU_KM3_S2 / a**3)  # [rad/s]
    target_raan_rate = 2.0 * math.pi / (_TROPICAL_YEAR_DAYS * 86400.0)  # [rad/s]
    cos_i = -target_raan_rate / (1.5 * mean_motion * _EARTH_J2 * (_EARTH_REQUATOR_KM / p) ** 2)
    # Rounded to 2 decimal places: real orbit-insertion dispersion and the
    # first-order J2-only model above both dwarf anything past this
    # precision, so carrying more digits would be false precision -- and
    # it keeps this value exactly representable by the Customize wizard's
    # own 2-decimal inclination spin box (template_wizard.py).
    return round(math.degrees(math.acos(cos_i)), 2)


#: The mean Sun's apparent eastward motion: the node rate of a
#: Sun-synchronous orbit [deg/day].
SUN_MEAN_MOTION_DEG_PER_DAY = 360.0 / _TROPICAL_YEAR_DAYS


def nodal_rate_deg_per_day(semi_major_axis_km: float, eccentricity: float, inclination_deg: float) -> float:
    """The J2 secular rate of the ascending node [deg/day], by the formula
    :func:`sun_synchronous_inclination_deg` solves:
    ``-1.5 * n * J2 * (Req/p)^2 * cos(i)``. Positive is eastward."""
    a = semi_major_axis_km
    p = a * (1.0 - eccentricity**2)
    mean_motion = math.sqrt(_EARTH_MU_KM3_S2 / a**3)  # [rad/s]
    rate = -1.5 * mean_motion * _EARTH_J2 * (_EARTH_REQUATOR_KM / p) ** 2 * math.cos(math.radians(inclination_deg))
    return math.degrees(rate) * 86400.0


def orbital_period_s(semi_major_axis_km: float) -> float:
    """The two-body period [s] of an Earth orbit."""
    return 2.0 * math.pi * math.sqrt(semi_major_axis_km**3 / _EARTH_MU_KM3_S2)


def mean_sun_right_ascension_j2000_deg(epoch_utc: str) -> float:
    """The right ascension [deg] of the mean Sun in J2000 at ``epoch_utc``.

    Local mean solar time, the time LTAN is stated in, is the hour angle of
    the mean Sun plus 12 h. Universal Time is mean solar time at Greenwich,
    so the mean Sun's hour angle at Greenwich is ``15 deg/h * (UT - 12 h)``
    and its right ascension of date is ``GMST - 15 deg/h * (UT - 12 h)``
    (GMST: IAU 2006, ``erfa.gmst06``; UT1 taken as UTC, under 0.9 s or
    0.004 deg apart). The point on the mean equator of date is then turned
    into J2000 with the IAU 2006 precession (``erfa.pmat06``): the RAAN it
    sets is a J2000 element.

    Matches SPICE (the J2000 right ascension of the ITRF93 Greenwich
    meridian at 12:00 UTC) to 0.001 deg (``tests/test_orbit_design.py``).
    The earlier helper used the true Sun of date (the Astronomical
    Almanac's low-precision formula): it was off by the equation of time
    (up to 4 deg, 16 min of LTAN) plus the precession since 2000 (0.4 deg
    in 2030; audit 2026-12 SIM-03).
    """
    epoch = time_system._naive_utc(epoch_utc)
    seconds = epoch.second + epoch.microsecond / 1.0e6  # [s]
    utc1, utc2 = time_system._quiet(erfa.dtf2d, "UTC", epoch.year, epoch.month, epoch.day, epoch.hour,
                                    epoch.minute, seconds)
    tai1, tai2 = time_system._quiet(erfa.utctai, utc1, utc2)
    tt1, tt2 = erfa.taitt(tai1, tai2)
    gmst_rad = erfa.gmst06(utc1, utc2, tt1, tt2)  # [rad] UT1 ~ UTC
    ut_hour = epoch.hour + epoch.minute / 60.0 + seconds / 3600.0  # [h]
    ra_of_date_rad = gmst_rad - math.radians(15.0 * (ut_hour - 12.0))  # [rad]
    on_equator_of_date = np.array([math.cos(ra_of_date_rad), math.sin(ra_of_date_rad), 0.0])
    in_j2000 = erfa.pmat06(tt1, tt2).T @ on_equator_of_date  # pmat06: J2000 (GCRS) -> mean of date
    return math.degrees(math.atan2(in_j2000[1], in_j2000[0])) % 360.0


def raan_for_ltan_deg(epoch_utc: str, ltan_hour: float = DEFAULT_LTAN_HOUR) -> float:
    """RAAN [deg, J2000] that puts the ascending node at local time of
    ascending node ``ltan_hour`` (24 h clock, local MEAN solar time) at
    ``epoch_utc``: ``RAAN = RA_mean_sun + 15 deg/h * (LTAN - 12 h)``, with
    the mean Sun's right ascension in J2000
    (:func:`mean_sun_right_ascension_j2000_deg`). Rounded to 0.01 deg.
    """
    raan = (mean_sun_right_ascension_j2000_deg(epoch_utc) + 15.0 * (ltan_hour - 12.0)) % 360.0
    return round(raan, 2) % 360.0


def geostationary_elements_deg(epoch_utc: str, east_longitude_deg: float):
    """(inclination, RAAN, true anomaly) [deg] of a circular orbit lying in
    Earth's TRUE equator, over ``east_longitude_deg`` at ``epoch_utc``,
    expressed in the J2000 frame the simulation integrates in.

    Earth's pole has precessed away from J2000's z axis (IAU_EARTH, as in
    SPICE's pck00010: alpha0 = -0.641 T, delta0 = 90 - 0.557 T deg, T in
    Julian centuries from J2000), so "equatorial" is ~0.17 deg inclined in
    J2000 by 2030. The node of the true equator sits at alpha0 + 90 deg, and
    the prime meridian is W = 190.147 + 360.9856235 d deg past it.
    """
    epoch = parse_epoch_utc(epoch_utc)
    if epoch.tzinfo is not None:
        epoch = epoch.astimezone(UTC).replace(tzinfo=None)
    days = time_system.tdb_seconds_past_j2000(epoch) / 86400.0  # [day] TDB from J2000, leap seconds of the date
    centuries = days / 36525.0
    alpha0 = -0.641 * centuries  # [deg]
    delta0 = 90.0 - 0.557 * centuries  # [deg]
    prime_meridian = (constants.IAU_EARTH_PRIME_MERIDIAN_DEG
                      + constants.IAU_EARTH_PRIME_MERIDIAN_RATE_DEG_DAY * days)  # [deg]
    return 90.0 - delta0, (alpha0 + 90.0) % 360.0, (prime_meridian + east_longitude_deg) % 360.0
