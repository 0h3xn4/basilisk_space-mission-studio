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

"""Spherical-harmonics gravity fields of the central body
(:attr:`schema.scenario.GravityConfig.central_body_degree`): Earth's GGM03S
and Mars's GGM2B from Basilisk's support data, and the Moon, Venus, Mercury
and Jupiter from the package's own ``data/gravity`` (written by
``scripts/build_gravity_data.py``; the README there gives the sources).

**What the four fields hold (decision GF-1).** The Moon: GRGM900C to degree
and order 180. Venus: MGNP180U to 70. Mercury: HgM008, all of its 100.
Jupiter: the zonal terms J2 to J10 of NAIF's ephemeris JUP365.

**The frames of the Moon's and Mercury's fields (decision GF-2).** GRGM900C
belongs to the Moon's principal axes. The simulation turns the Moon with
SPICE's IAU_MOON, which follows its mean-Earth axes, about 870 m away on the
surface. HgM008 belongs to Mercury's long axis, which points at the Sun at
perihelion. SPICE's IAU_MERCURY follows a crater instead, 0.216 deg from it,
which is 9 km on the equator. :func:`frame_turns` gives the constant rotation
between the two frames, and :mod:`engine.planet_rotation` applies it to the
orientation that the gravity model alone reads. What a constant rotation
leaves out stays: at the Moon up to 137 m on the surface between 2000 and 2050
(measured against the principal axes of DE421), at Mercury up to 1.7 km in the
same years (its spin rate in HgM008 is not SPICE's).

**Reference radius (SRelD K-04).** A field's normalised coefficients
belong to the reference radius in its file header (GGM03S 6378136.3 m,
GGM2B 3397 km, GRGM900C 1738 km, ...). Up to Basilisk 2.12,
``SphericalHarmonicsGravityModel::initializeParameters(body)`` replaced
that radius with the body's equatorial radius (Earth 6378136.6 m, Mars
3396.19 km), and since 2.13 it does so only when the model has none. That
scales every degree-n term by ``(R_body/R_file)^n``:
about 1e-7 on Earth's J2, but 4.8e-4 on Mars's. So the model is built
here with each coefficient multiplied by ``(R_file/R_body)^n``, which
gives back the field the file describes when Basilisk evaluates it with
the body's radius. Basilisk itself is not changed: the model is its own
``SphericalHarmonicsGravityModel``, filled through its public fields.

The GM is left as Basilisk's (the body's), as deviation D-07 records: the
field's GM differs by 1.4e-8 (Earth) and 1.4e-6 (Mars), and at most by
1e-5 (Mercury; Jupiter's file has the planet's GM and the run its system's,
2e-4), which on the perturbing terms is far below everything else.

**Build journal.** A gravity body has no ModelTag. Its tag in the build
journal (``engine.build_journal``) is :func:`body_tag`, e.g.
``gravBody.earth``. :func:`attach` records the model it sets on the
body. The coefficients are not copied into the journal: the entries of
``gravityModel.cBar`` and ``gravityModel.sBar`` give the file and the
degree.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
from Basilisk.simulation.gravityEffector import loadGravFromFileToList
from Basilisk.simulation.sphericalHarmonicsGravityModel import SphericalHarmonicsGravityModel
from Basilisk.utilities.supportDataTools.dataFetcher import DataFile

from . import build_journal, kernels

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "gravity"
#: Central body -> the field file it uses: Basilisk's support data, or a file of the package.
FIELD_FILES = {
    "earth": DataFile.LocalGravData.GGM03S,
    "mars barycenter": DataFile.LocalGravData.GGM2BData,
    "moon": DATA_DIR / "grgm900c.txt",
    "venus": DATA_DIR / "mgnp180u.txt",
    "mercury": DATA_DIR / "hgm008.txt",
    "jupiter barycenter": DATA_DIR / "jup365.txt",
}
#: Central body -> the angles about the axes 3, 2 and 1 [arcsec] from the axes that SPICE's IAU frame follows to
#: those of the body's field. The Moon: mean Earth to the principal axes of DE421, of NAIF's frame kernel
#: moon_080317.tf (Williams, Boggs and Folkner 2008). Mercury: the difference of the prime meridian between
#: HgM008's label (281.0082 deg right ascension, 61.4164 deg declination, 329.75 + 6.138505441 d deg) and
#: IAU_MERCURY of pck00010, on 2013-04-09, the middle of MESSENGER's orbits of Mercury. The poles are 0.002 deg
#: apart: that is left out.
FIELD_AXES_ARCSEC = {"moon": (67.92, 78.56, 0.30), "mercury": (777.4, 0.0, 0.0)}


@dataclass(frozen=True)
class GravityField:
    """The field attached to the central body: its file, and the reference
    radius and GM in the file header."""

    path: Path
    reference_radius_m: float
    gm_m3_s2: float


def body_tag(name: str) -> str:
    """The tag of the gravity body ``name`` (as the scenario and Basilisk's
    ``gravBodyFactory`` name it) in the build journal."""
    return f"gravBody.{name}"


def field_path(body_name: str) -> Path:
    """The field file of a central body of :data:`FIELD_FILES`."""
    file = FIELD_FILES[body_name]
    return file if isinstance(file, Path) else kernels.cached_path(file)


def field_axes(central_body: str) -> np.ndarray:
    """The rotation from the axes of SPICE's IAU frame to those of the
    body's gravity field: R3 R2 R1 with the angles of
    :data:`FIELD_AXES_ARCSEC`, as SPICE turns MOON_ME_DE421 into
    MOON_PA_DE421."""
    a, b, c = (math.radians(angle / 3600.0) for angle in FIELD_AXES_ARCSEC[central_body])  # [rad]
    turn_3 = np.array([[math.cos(a), math.sin(a), 0.0], [-math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])
    turn_2 = np.array([[math.cos(b), 0.0, -math.sin(b)], [0.0, 1.0, 0.0], [math.sin(b), 0.0, math.cos(b)]])
    turn_1 = np.array([[1.0, 0.0, 0.0], [0.0, math.cos(c), math.sin(c)], [0.0, -math.sin(c), math.cos(c)]])
    return turn_3 @ turn_2 @ turn_1


def frame_turns(central_body: str, degree: int) -> dict[str, list[list[float]]]:
    """``{body: rotation}`` for :func:`engine.planet_rotation.attach`: the
    constant rotation from the body-fixed frame that SPICE gives to the
    frame of the body's gravity field, where the two differ (the Moon and
    Mercury)."""
    return {central_body: field_axes(central_body).tolist()} if central_body in FIELD_AXES_ARCSEC and degree > 0 else {}


def field_model(path: Path, degree: int, body_radius_m: float, body_gm_m3_s2: float, order: int | None = None):
    """``(model, field)``: Basilisk's ``SphericalHarmonicsGravityModel`` of
    ``path`` to ``degree``, with each degree-n coefficient scaled by
    ``(R_file / body_radius_m)^n`` so that evaluated with the body's radius
    it gives the file's field. The model's radius and GM are set to the
    body's, as Basilisk sets them when the simulation initialises.
    ``order`` below ``degree`` sets every coefficient of a higher order to
    0 (``order`` 0: the zonal terms only; decision GO-1); None keeps them
    all, as before."""
    c_bar, s_bar, gm_file, radius_file = loadGravFromFileToList(str(path), degree)
    ratio = radius_file / body_radius_m  # [-]
    top = degree if order is None else order

    def kept(row, n):
        return [value * ratio ** n if m <= top else 0.0 for m, value in enumerate(row)]

    model = SphericalHarmonicsGravityModel()
    if order is None:  # the same lists as before the order existed, value for value
        model.cBar = [[value * ratio ** n for value in row] for n, row in enumerate(c_bar)]
        model.sBar = [[value * ratio ** n for value in row] for n, row in enumerate(s_bar)]
    else:
        model.cBar = [kept(row, n) for n, row in enumerate(c_bar)]
        model.sBar = [kept(row, n) for n, row in enumerate(s_bar)]
    model.maxDeg = degree
    model.radEquator = body_radius_m  # [m]
    model.muBody = body_gm_m3_s2  # [m^3/s^2]
    return model, GravityField(Path(path), radius_file, gm_file)


def attach(central_body, body_name: str, degree: int, order: int | None = None) -> GravityField:
    """Give ``central_body`` (a Basilisk ``GravBodyData``) its field to
    ``degree`` and ``order`` (None: the degree); returns what was attached.
    ``body_name`` must be one of :data:`FIELD_FILES` (the schema refuses
    others)."""
    path = field_path(body_name)
    model, field = field_model(path, degree, central_body.radEquator, central_body.mu, order)
    central_body.gravityModel = model
    if build_journal.enabled():
        _journal(body_tag(body_name), model, field, degree, order)
    return field


def _journal(tag: str, model, field: GravityField, degree: int, order: int | None = None) -> None:
    """Record in the build journal the model that :func:`attach` set on
    the body ``tag``."""
    record = build_journal.record
    record(tag, "gravityModel", type(model).__name__, build_journal.FIELD, "gravity.central_body_degree (> 0)")
    record(tag, "gravityModel.maxDeg", model.maxDeg, build_journal.FIELD, "gravity.central_body_degree")
    coefficients = (f"{field.path.name} to degree {degree}, each degree-n term times "
                    f"(R_file / R_body)^n, R_file = {field.reference_radius_m} m (SRelD K-04)")
    if order is not None and order < degree:
        coefficients += f"; the terms of order above {order} set to 0 (gravity.central_body_order)"
    for attribute in ("gravityModel.cBar", "gravityModel.sBar"):
        record(tag, attribute, field.path.name, build_journal.ENGINE_DEFAULT,
               f"engine.gravity_field.FIELD_FILES: {coefficients}")
    record(tag, "gravityModel.radEquator", model.radEquator, build_journal.BASILISK_DEFAULT,
           "the body's radEquator", unit="m")
    record(tag, "gravityModel.muBody", model.muBody, build_journal.BASILISK_DEFAULT, "the body's mu",
           unit="m^3/s^2")
