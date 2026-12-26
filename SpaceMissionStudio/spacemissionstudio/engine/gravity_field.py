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
and Mars's GGM2B, both from Basilisk's support data.

**Reference radius (SRelD K-04).** A field's normalised coefficients
belong to the reference radius in its file header (GGM03S 6378136.3 m,
GGM2B 3397 km). Basilisk 2.12's
``SphericalHarmonicsGravityModel::initializeParameters(body)`` replaces
that radius with the body's equatorial radius (Earth 6378136.6 m, Mars
3396.19 km), which scales every degree-n term by ``(R_body/R_file)^n``:
about 1e-7 on Earth's J2, but 4.8e-4 on Mars's. So the model is built
here with each coefficient multiplied by ``(R_file/R_body)^n``, which
gives back the field the file describes when Basilisk evaluates it with
the body's radius. Basilisk itself is not changed: the model is its own
``SphericalHarmonicsGravityModel``, filled through its public fields.

The GM is left as Basilisk's (the body's), as deviation D-07 records: the
field's GM differs by 1.4e-8 (Earth) and 1.4e-6 (Mars), which on the
perturbing terms is far below everything else.

**Build journal.** A gravity body has no ModelTag. Its tag in the build
journal (``engine.build_journal``) is :func:`body_tag`, e.g.
``gravBody.earth``. :func:`attach` records the model it sets on the
body. The coefficients are not copied into the journal: the entries of
``gravityModel.cBar`` and ``gravityModel.sBar`` give the file and the
degree.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from Basilisk.simulation.gravityEffector import loadGravFromFileToList
from Basilisk.simulation.sphericalHarmonicsGravityModel import SphericalHarmonicsGravityModel
from Basilisk.utilities.supportDataTools.dataFetcher import DataFile

from . import build_journal, kernels

#: Central body -> the Basilisk support-data field file it uses.
FIELD_FILES = {
    "earth": DataFile.LocalGravData.GGM03S,
    "mars barycenter": DataFile.LocalGravData.GGM2BData,
}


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
    path = kernels.cached_path(FIELD_FILES[body_name])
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
