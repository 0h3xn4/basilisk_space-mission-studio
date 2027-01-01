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
"""The one set of physical constants SpaceMissionStudio's own calculations
use (transparency plan, Phase 3c): Basilisk's, from
``architecture/utilities/astroConstants.h``, the ones every simulated orbit
already uses. The lifetime, the budget, the orbit design, the generators,
the checks and the explanations take them from here, so an estimate and a
run of the same orbit agree on the Earth they are about.

``tests/test_constants.py`` checks each value against Basilisk's own, so
they cannot drift apart. Without Basilisk, and without the GUI.

Not here: the gravity field files' own reference values (GGM03S, GGM2B),
which only the field's coefficients use, and the constants inside
Basilisk's modules (for instance its ``sensorThermal``'s 1366 W/m^2), which this
tool does not change (``docs/models/constants.md``).
"""

import math

# -- Earth -------------------------------------------------------------------------------------
EARTH_GM_M3_S2 = 398600.436e9  # [m^3/s^2] MU_EARTH
EARTH_EQUATORIAL_RADIUS_M = 6378136.6  # [m] REQ_EARTH, from SPICE
EARTH_J2 = 1082.616e-6  # [-] J2_EARTH
# The Earth turns as SPICE's pck00010 turns it (IAU 2009, IAU_EARTH): the prime meridian is W0 + W' d
# past the equator's node, d in TDB days from J2000. Not astroConstants.h's OMEGA_EARTH, whose
# 23.9345 h day is rounded and 1.2e-6 slow (docs/models/constants.md).
IAU_EARTH_PRIME_MERIDIAN_DEG = 190.147  # [deg] W0
IAU_EARTH_PRIME_MERIDIAN_RATE_DEG_DAY = 360.9856235  # [deg/day] W'
EARTH_ROTATION_RAD_S = math.radians(IAU_EARTH_PRIME_MERIDIAN_RATE_DEG_DAY) / 86400.0  # [rad/s]
# The Earth's triaxiality, from GGM03S's degree-2 order-2 coefficients (the field the run loads):
# J22 = sqrt(C22^2 + S22^2), lambda22 = atan2(S22, C22) / 2, unnormalized. GEO station keeping plans with them.
EARTH_J22 = 1.8155875285019523e-06  # [-]
EARTH_LAMBDA22_DEG = -14.928879893153685  # [deg] longitude of the bulge's axis

# -- Planets -----------------------------------------------------------------------------------
# The GM of each planet itself, without its moons, for an orbit about it: NAIF's gm_de440.tpc (JPL; BODY199_GM to
# BODY599_GM). Basilisk's own values are rounded, and its Jupiter has the GM of Jupiter with its moons (EV-3, EV-4).
PLANET_GM_M3_S2 = {
    "mercury": 22031.868551400003e9,  # [m^3/s^2]
    "venus": 324858.592e9,  # [m^3/s^2]
    "mars barycenter": 42828.37362069909e9,  # [m^3/s^2] Mars, body 499
    "jupiter barycenter": 126686531.9003704e9,  # [m^3/s^2] Jupiter, body 599
}

# -- Sun ---------------------------------------------------------------------------------------
ASTRONOMICAL_UNIT_M = 149597870693.0  # [m] AU2M
SOLAR_FLUX_1AU_W_M2 = 1361.0  # [W/m^2] SOLAR_FLUX_EARTH (ECSS-E-ST-10-04C Table 6-2 gives the same)

# -- defined values ----------------------------------------------------------------------------
STANDARD_GRAVITY_M_S2 = 9.80665  # [m/s^2] g0, CGPM 1901 (Basilisk's EARTH_GRAV): Isp in seconds to exhaust speed
SPEED_OF_LIGHT_M_S = 299792458.0  # [m/s] SI definition
PLANCK_CONSTANT_J_S = 6.62607015e-34  # [J s] SI definition
BOLTZMANN_CONSTANT_J_K = 1.380649e-23  # [J/K] SI definition
ELEMENTARY_CHARGE_C = 1.602176634e-19  # [C] SI definition

# -- the central bodies a run can use (schema.scenario.SUPPORTED_CENTRAL_BODIES) ---------------
CENTRAL_BODY_EQUATORIAL_RADIUS_KM = {  # [km] REQ_*
    "sun": 695000.0,
    "mercury": 2439.7,
    "venus": 6051.8,
    "earth": EARTH_EQUATORIAL_RADIUS_M / 1000.0,
    "moon": 1737.4,
    "mars barycenter": 3396.19,
    "jupiter barycenter": 71492.0,
}
CENTRAL_BODY_J2 = {  # [-] of the bodies a run can give spherical-harmonics gravity: J2_*
    "earth": EARTH_J2,
    "mars barycenter": 1960.45e-6,
    # The J2 of the package's own fields (data/gravity), for the radius above. Basilisk's J2_MERCURY, 60e-6, is
    # older than MESSENGER.
    "moon": 2.033690e-4,
    "venus": 4.403271e-6,
    "mercury": 5.030380e-5,
    "jupiter barycenter": 1.469651e-2,
}


def central_gm(name: str, basilisk_gm: float) -> float:
    """The GM [m^3/s^2] of the central body ``name``: a planet's own, without its moons
    (:data:`PLANET_GM_M3_S2`), else Basilisk's. A third body keeps Basilisk's value: from far away
    the planet and its moons pull together."""
    return PLANET_GM_M3_S2.get(name, float(basilisk_gm))
