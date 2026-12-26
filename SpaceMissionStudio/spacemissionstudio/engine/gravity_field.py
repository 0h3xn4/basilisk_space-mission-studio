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
and order 180. Venus: MGNP180U to 70. Mercury: the terms that the paper of
HgMUCLA40x40 prints, which are degree 2 complete and the zonal terms of
degrees 3 to 6; the other terms of degrees 3 to 6 are 0. Jupiter: the zonal
terms J2 to J10 of NAIF's ephemeris JUP365.

**The Moon's frame (decision GF-2).** GRGM900C belongs to the Moon's
principal axes. The simulation turns the Moon with SPICE's IAU_MOON, which
follows its mean-Earth axes, about 870 m away on the surface.
:func:`frame_turns` gives the constant rotation between the two, from NAIF's
frame kernel, and :mod:`engine.planet_rotation` applies it to the orientation
that the gravity model alone reads. What IAU_MOON leaves out stays: up to
137 m on the surface between 2000 and 2050 (measured against the principal
axes of DE421).

**Reference radius (SRelD K-04).** A field's normalised coefficients
belong to the reference radius in its file header (GGM03S 6378136.3 m,
GGM2B 3397 km, GRGM900C 1738 km, ...). Basilisk 2.12's
``SphericalHarmonicsGravityModel::initializeParameters(body)`` replaces
that radius with the body's equatorial radius (Earth 6378136.6 m, Mars
3396.19 km), which scales every degree-n term by ``(R_body/R_file)^n``:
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
    "mercury": DATA_DIR / "hgmucla40x40.txt",
    "jupiter barycenter": DATA_DIR / "jup365.txt",
}
#: The Moon's mean-Earth axes to its principal axes of DE421: the angles about the axes 3, 2 and 1 [arcsec] of
#: NAIF's frame kernel moon_080317.tf (Williams, Boggs and Folkner 2008).
MOON_PRINCIPAL_AXES_ARCSEC = (67.92, 78.56, 0.30)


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


def moon_principal_axes() -> np.ndarray:
    """The rotation from the Moon's mean-Earth axes, which IAU_MOON follows,
    to the principal axes of its gravity field: R3 R2 R1 with the angles of
    :data:`MOON_PRINCIPAL_AXES_ARCSEC`, as SPICE turns MOON_ME_DE421 into
    MOON_PA_DE421."""
    a, b, c = (math.radians(angle / 3600.0) for angle in MOON_PRINCIPAL_AXES_ARCSEC)  # [rad]
    turn_3 = np.array([[math.cos(a), math.sin(a), 0.0], [-math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])
    turn_2 = np.array([[math.cos(b), 0.0, -math.sin(b)], [0.0, 1.0, 0.0], [math.sin(b), 0.0, math.cos(b)]])
    turn_1 = np.array([[1.0, 0.0, 0.0], [0.0, math.cos(c), math.sin(c)], [0.0, -math.sin(c), math.cos(c)]])
    return turn_3 @ turn_2 @ turn_1


def frame_turns(central_body: str, degree: int) -> dict[str, list[list[float]]]:
    """``{body: rotation}`` for :func:`engine.planet_rotation.attach`: the
    constant rotation from the body-fixed frame that SPICE gives to the
    frame of the body's gravity field, where the two differ (the Moon)."""
    return {"moon": moon_principal_axes().tolist()} if central_body == "moon" and degree > 0 else {}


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
