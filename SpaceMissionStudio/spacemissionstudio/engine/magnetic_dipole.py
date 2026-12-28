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
"""The magnetic field of Mercury and Jupiter: Basilisk's centred dipole
(``magneticFieldCenteredDipole``), for the devices and torques that read the
Earth's World Magnetic Model in an Earth orbit (decision GF-3). No other
central body of the app has a dipole in Basilisk.

- **Mercury**: Basilisk's own values
  (``simSetPlanetEnvironment.centeredDipoleMagField``): 200 nT at the
  equator, along the spin axis, reference radius 2440 km. MESSENGER measured
  190 nT, and a dipole 479 km north of the planet's centre (Anderson et al.
  2012, doi:10.1029/2012JE004159). A centred dipole leaves that offset out:
  400 km above the north pole the real field is about 1.7 times this one.
- **Jupiter**: the dipole of JRM33 (Connerney et al. 2022,
  doi:10.1029/2021JE007055): 4.177 gauss at the equatorial radius of 71492 km,
  tilted by 10.25 deg toward the System III longitude 196.38 deg west, which is
  the longitude of SPICE's IAU_JUPITER. Basilisk's helper gives Jupiter the
  Earth's polarity (``g10 < 0``), but Jupiter's is the opposite: at its
  equator the field points south. So the coefficients are set here, through
  the module's public fields.

A dipole leaves out the higher terms: at Jupiter's surface the field of JRM33
goes from about 2 to 22 gauss, its dipole's from 4.2 to 8.4. It also leaves
out the currents of the magnetosphere: Jupiter's magnetodisc adds about
100 nT near the planet (the same paper), as much as this dipole gives at the
equator 16 radii out."""

from __future__ import annotations

import math

import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.simulation import magneticFieldCenteredDipole
from Basilisk.utilities import simSetPlanetEnvironment

from . import build_journal

#: JRM33's dipole: its size at the equator [T], its tilt from the spin axis [rad], the east longitude it tilts
#: toward [rad] (360 - 196.38 deg west) and the reference radius [m].
JUPITER_DIPOLE_T = 4.177e-4
JUPITER_TILT_RAD = math.radians(10.25)
JUPITER_EAST_LONGITUDE_RAD = math.radians(360.0 - 196.38)
JUPITER_RADIUS_M = 71492.0e3
#: Central body -> where its coefficients come from, for the build journal.
SOURCES = {
    "mercury": "Basilisk's simSetPlanetEnvironment.centeredDipoleMagField('mercury')",
    "jupiter barycenter": "the dipole of JRM33 (Connerney et al. 2022)",
}


def build(scSim, task_name: str, body_name: str, planet_state_out_msg):
    """The scenario's one ``magneticFieldCenteredDipole`` for the central
    body ``body_name`` (one of :data:`SOURCES`); each reader adds its
    spacecraft to it, as to the WMM model."""
    module = magneticFieldCenteredDipole.MagneticFieldCenteredDipole()
    module.ModelTag = "magneticFieldCenteredDipole"
    if body_name == "mercury":
        simSetPlanetEnvironment.centeredDipoleMagField(module, "mercury")
    else:
        across = JUPITER_DIPOLE_T * math.sin(JUPITER_TILT_RAD)  # [T] in the equator's plane
        module.g10 = JUPITER_DIPOLE_T * math.cos(JUPITER_TILT_RAD)  # [T]
        module.g11 = across * math.cos(JUPITER_EAST_LONGITUDE_RAD)  # [T]
        module.h11 = across * math.sin(JUPITER_EAST_LONGITUDE_RAD)  # [T]
        module.planetRadius = JUPITER_RADIUS_M
    module.planetPosInMsg.subscribeTo(planet_state_out_msg)
    scSim.AddModelToTask(task_name, module)
    return module


def journal(module, body_name: str, central_link: str) -> None:
    """Record in the build journal what :func:`build` set on ``module``."""
    record = build_journal.record
    source = f"engine.magnetic_dipole: {SOURCES[body_name]}"
    for attribute, unit in (("g10", "T"), ("g11", "T"), ("h11", "T"), ("planetRadius", "m")):
        record(module, attribute, getattr(module, attribute), build_journal.ENGINE_DEFAULT, source, unit=unit)
    record(module, "planetPosInMsg", central_link, build_journal.ENGINE_DEFAULT,
           "engine.service: the central body's SPICE state")
    for attribute in ("envMinReach", "envMaxReach"):
        record(module, attribute, getattr(module, attribute), build_journal.BASILISK_DEFAULT,
               "MagneticFieldBase (-1: no limit)", unit="m")
