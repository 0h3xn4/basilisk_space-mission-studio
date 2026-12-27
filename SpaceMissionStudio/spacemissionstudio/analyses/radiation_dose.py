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
"""The dose of the trapped protons and electrons behind an aluminium shield
(Orbit › Radiation belts › Dose): the flux along a run's orbit
(:mod:`.trapped_radiation`) through NIST's depth-dose tables
(:mod:`..engine.shielding_dose`).

The dose is that of a mission of some years at the run's mean flux, in a
small piece of a material behind the shield. Nothing is stored with the
run and nothing in the run changes.

**It covers** the belts' protons, their electrons, and the X-rays the
electrons make in the shield (bremsstrahlung).

**It leaves out** solar particle events, cosmic rays, storms, the
protons' nuclear reactions, and every part of the spacecraft but the
shield. Without the electron maps (AE8) it is the protons' dose alone:
then there is **no total** (:attr:`Dose.complete`), and the first note
says so, because behind a thin shield the electrons are most of the dose.

Numpy only: no Basilisk, no Qt.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..engine import radiation_belts, shielding_dose
from ..engine.shielding_dose import GY_PER_KRAD, DepthDose
from .trapped_radiation import MAP_LIMITS, TrappedRadiation

#: [mm] of aluminium, of the table.
TABLE_THICKNESS_MM = (0.05, 0.1, 0.2, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 7.0, 10.0, 15.0, 20.0, 30.0, 50.0, 100.0)
DEFAULT_THICKNESS_MM = 2.0  # [mm]
MAX_YEARS = 100.0  # [yr]
#: The parts of the dose in order: key -> label.
PARTS = {"proton": "Protons", "electron": "Electrons", "x_ray": "X-rays (bremsstrahlung)"}
NOT_THE_TOTAL = ("Protons only. This is not the total dose: the electrons are missing, and behind a thin shield they are "
                 "most of it in many orbits.")
_LEFT_OUT = ("This is the dose of the belts' protons and electrons. Solar particle events and cosmic rays are not in it. In "
             "high and polar orbits, solar protons can add a large part.")


@dataclass
class Dose:
    """The dose of one spacecraft's orbit behind aluminium."""

    spacecraft: str
    material: str  # of shielding_dose.MATERIALS
    geometry: str  # of shielding_dose.GEOMETRIES
    years: float  # [yr] of the mission, at the run's mean flux
    yearly: dict[str, DepthDose]  # particle -> the dose of a year
    notes: list = field(default_factory=list)

    @property
    def complete(self) -> bool:
        """Whether both particles are in it, so that a total means something."""
        return set(self.yearly) == {"proton", "electron"}

    def parts_gy(self, thickness_mm) -> dict[str, np.ndarray]:
        """Part of :data:`PARTS` -> the mission's dose [Gy] behind each of
        ``thickness_mm`` (n,) [mm]; with ``"total"`` when it is complete."""
        parts = {}
        if "proton" in self.yearly:
            parts["proton"] = self.years * self.yearly["proton"].at(thickness_mm)[0]
        if "electron" in self.yearly:
            direct, x_ray = self.yearly["electron"].at(thickness_mm)
            parts["electron"], parts["x_ray"] = self.years * direct, self.years * x_ray
        if self.complete:
            parts["total"] = sum(parts.values())
        return parts

    def of_years(self, years: float) -> Dose:
        """The same for another length of the mission."""
        return Dose(self.spacecraft, self.material, self.geometry, checked_years(years), self.yearly, self.notes)


def checked_years(years: float) -> float:
    """``years`` [yr]; raises when it is not above 0 and at most :data:`MAX_YEARS`."""
    if not (math.isfinite(years) and 0.0 < years <= MAX_YEARS):
        raise shielding_dose.ShieldingDoseError(f"the mission takes more than 0 and at most {MAX_YEARS:g} years, "
                                                f"not {years:g}")
    return float(years)


def checked_thickness(thickness_mm) -> np.ndarray:
    """``thickness_mm`` as (n,) [mm]; raises when one is outside the range the app answers for."""
    values = np.atleast_1d(np.asarray(thickness_mm, dtype=float))
    low, high = shielding_dose.MIN_THICKNESS_MM, shielding_dose.MAX_THICKNESS_MM
    if not np.all((values >= low) & (values <= high)):  # false for a nan too
        raise shielding_dose.ShieldingDoseError(f"a shield is {low:g} to {high:g} mm of aluminium")
    return values


def dose(found: TrappedRadiation, material: str = "silicon", geometry: str = "sphere", years: float = 1.0) -> Dose:
    """The dose behind aluminium in ``material``, of ``years`` at the mean
    flux of ``found``. ``geometry``: of :data:`GEOMETRIES`."""
    checked_years(years)
    yearly = {particle: shielding_dose.depth_dose(particle, belt.energies_mev, belt.fluence_per_year, material, geometry)
              for particle, belt in found.belts.items()}
    result = Dose(found.spacecraft, material, geometry, years, yearly)
    notes = [] if result.complete else [NOT_THE_TOTAL, radiation_belts.MISSING_ELECTRONS]
    of_the_run = [note for note in found.notes if note not in (MAP_LIMITS, radiation_belts.MISSING_ELECTRONS)]
    result.notes = [*notes, _LEFT_OUT, *shielding_dose.LIMITS, MAP_LIMITS, *of_the_run]
    return result


def table_headers(result: Dose) -> tuple[str, ...]:
    """The columns of :func:`table_rows`."""
    names = {"proton": "Protons", "electron": "Electrons", "x_ray": "X-rays", "total": "Total"}
    parts = result.parts_gy(DEFAULT_THICKNESS_MM)
    return ("Aluminium [mm]", "Aluminium [g/cm²]", *(f"{names[part]} [krad]" for part in parts))


def table_rows(result: Dose, thickness_mm=TABLE_THICKNESS_MM) -> list[tuple]:
    """Per thickness [mm], the columns of :func:`table_headers` as text."""
    values = checked_thickness(thickness_mm)
    parts = result.parts_gy(values)
    return [(f"{thickness:g}", f"{shielding_dose.areal_density(thickness):.3g}",
             *(krad_text(part[k]) for part in parts.values())) for k, thickness in enumerate(values)]


def krad_text(dose_gy: float) -> str:
    """``dose_gy`` [Gy] in krad, as text."""
    return f"{dose_gy / GY_PER_KRAD:.3g}"


def record(result: Dose, found: TrappedRadiation, scenario, run=None, thickness_mm=TABLE_THICKNESS_MM) -> dict:
    """The analysis record (kind ``trapped_dose``): the choices, the dose
    per thickness, what is left out, the files and the provenance."""
    from .. import dependencies
    from . import trapped_radiation

    flux = trapped_radiation.record(found, scenario, run)
    values = checked_thickness(thickness_mm)
    files = flux["provenance"]["data_files"]
    for particle in result.yearly:
        path = shielding_dose.TABLE_FILES[particle]
        files[path.stem] = dependencies.file_record(path)
    return {"kind": "trapped_dose", "spacecraft": result.spacecraft,
            "inputs": {**flux["inputs"], "material": result.material, "shield_shape": result.geometry,
                       "mission_years": result.years},
            "model": {"method": "NASA AP8/AE8 fluence at the run's mean flux, through the depth-dose tables of NIST "
                                "SHIELDOSE-2 (engine.shielding_dose)",
                      "shield": "aluminium", "shield_density_g_cm3": shielding_dose.ALUMINIUM_DENSITY},
            "results": {"complete": result.complete, "thickness_mm": values,
                        "dose_gy": result.parts_gy(values), "belts": flux["results"]["belts"]},
            "notes": list(result.notes), "provenance": flux["provenance"]}
