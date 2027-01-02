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
"""References for the external validation from Python packages and the
Fortran programs they carry (see README.md in this folder):

- IRBEM (LGPL-3.0), through SpacePy: McIlwain's L, the belt models AP8 and
  AE8, and NIST's SHIELDOSE-2;
- ppigrf (MIT): the magnetic field IGRF-14;
- pymsis (MIT): the U.S. Naval Research Laboratory's own NRLMSISE-00.

    python library_refs.py [--only belts dose ...]"""

from __future__ import annotations

import argparse
import contextlib
import io
import math
import sys
from datetime import datetime, timedelta
from importlib.metadata import version
from pathlib import Path

import numpy as np
import reference_file

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

MADE_WITH = "library_refs.py"
WGS84_A_KM, WGS84_F, R_EARTH_KM = 6378.137, 1.0 / 298.257223563, 6371.2


def earth_fixed_km(lat_deg: float, lon_deg: float, height_km: float) -> list[float]:
    """Geodetic to Earth-fixed coordinates (WGS 84), written here so that no code of the app is used."""
    lat, lon, e2 = math.radians(lat_deg), math.radians(lon_deg), WGS84_F * (2.0 - WGS84_F)
    n = WGS84_A_KM / math.sqrt(1.0 - e2 * math.sin(lat) ** 2)
    return [(n + height_km) * math.cos(lat) * math.cos(lon), (n + height_km) * math.cos(lat) * math.sin(lon),
            (n * (1.0 - e2) + height_km) * math.sin(lat)]


def when_of(year: float) -> datetime:
    start, end = datetime(int(year), 1, 1), datetime(int(year) + 1, 1, 1)
    return start + timedelta(seconds=(year - int(year)) * (end - start).total_seconds())


def magnetic() -> None:
    """ENV-02: IGRF-14 at points near the Earth."""
    import ppigrf

    fields = {}
    for year in cases.FIELD_YEARS:
        rows = []
        for lat, lon, height in cases.FIELD_POINTS:
            x, y, z = earth_fixed_km(lat, lon, height)
            r, theta, phi = math.sqrt(x * x + y * y + z * z), math.acos(z / math.sqrt(x * x + y * y + z * z)), math.atan2(y, x)
            b_r, b_t, b_p = (float(np.ravel(b)[0]) for b in
                             ppigrf.igrf_gc(r, math.degrees(theta), math.degrees(phi), when_of(year)))
            s, c, sp, cp = math.sin(theta), math.cos(theta), math.sin(phi), math.cos(phi)
            rows.append([x, y, z, b_r * s * cp + b_t * c * cp - b_p * sp, b_r * s * sp + b_t * c * sp + b_p * cp,
                         b_r * c - b_t * s])
        fields[f"{year:g}"] = rows
    reference_file.write("ppigrf_field", f"ppigrf {version('ppigrf')} (IGRF-14)", MADE_WITH,
                         {"years": cases.FIELD_YEARS, "points": cases.FIELD_POINTS}, fields,
                         "Earth-fixed position [km] and field [nT]")


def shells() -> None:
    """ENV-03: McIlwain's L in IGRF."""
    import spacepy.coordinates as spc
    import spacepy.irbempy as ib
    import spacepy.time as spt

    found = {}
    for year in cases.FIELD_YEARS[:2]:
        rows = []
        for lat, lon, height in cases.FIELD_POINTS:
            place = spc.Coords([[x / 6371.2 for x in earth_fixed_km(lat, lon, height)]], "GEO", "car", use_irbem=True)
            what = ib.get_Lm(spt.Ticktock([when_of(year).isoformat()], "ISO"), place, [90.0], extMag="0",
                             intMag="IGRF")
            rows.append([abs(float(np.ravel(what["Lm"])[0])), float(np.ravel(what["Blocal"])[0])])
        found[f"{year:g}"] = rows
    reference_file.write("irbem_shells", program("IRBEM"), MADE_WITH,
                         {"years": cases.FIELD_YEARS[:2], "points": cases.FIELD_POINTS}, found,
                         "L [Earth radii] of a particle that turns at the point (IRBEM's sign, which marks "
                         "the loss cone, is taken off), and the field there [nT]")


def program(name: str) -> str:
    return f"{name}, in SpacePy {version('spacepy')}"


def belts() -> None:
    """ENV-04: the flux above an energy at B/B0 and L."""
    import spacepy.irbempy as ib

    found = {}
    for particle, energies in cases.BELT_ENERGIES.items():
        for solar in ("min", "max"):
            found[f"{particle}_{solar}"] = [
                [float(np.nan_to_num(ib.get_AEP8(energy, [ratio, shell], model=solar, fluxtype="int",
                                                 particles=particle[0])))  # IRBEM marks "no flux" as a bad value
                 for energy in energies] for ratio, shell in cases.BELT_POINTS]
    reference_file.write("irbem_belts", program("AP8 and AE8 of IRBEM"), MADE_WITH,
                         {"points": cases.BELT_POINTS, "energies_mev": cases.BELT_ENERGIES}, found,
                         "omnidirectional flux above each energy [1/(cm^2 s)]")


def dose() -> None:
    """ENV-05: the dose behind aluminium by NIST's SHIELDOSE-2."""
    import spacepy.irbempy as ib

    found = {}
    for particle, code in (("electron", "e"), ("proton", "p_un")):
        spectrum = cases.DOSE[particle]
        energy = np.geomspace(spectrum["low_mev"], spectrum["high_mev"], 200)
        model = ib.Shieldose2()
        model.set_shielding(depths=list(cases.DOSE["depths_mm"]), units="mm")
        model.set_flux(spectrum["amplitude"] * np.exp(-energy / spectrum["folding_mev"]), energy, species=code)
        for material, number in cases.DOSE["materials"].items():
            with contextlib.redirect_stdout(io.StringIO()):
                model.get_dose(detector=number, nucmeth=1)
            results = model.results
            keys = ("dose_electron", "dose_bremsstrahlung") if particle == "electron" else ("dose_proton_untrapped",)
            found[f"{particle}_{material}"] = {key: np.asarray(results[key]).tolist() for key in keys}
    reference_file.write("shieldose2", program("SHIELDOSE-2 of IRBEM"), MADE_WITH, cases.DOSE, found,
                         "dose [rad] behind each depth, by shield shape (columns: in a thick slab, behind a "
                         "slab, in half a sphere)")


def density() -> None:
    """ENV-01: NRLMSISE-00 by the Naval Research Laboratory's own program, with the solar flux and the magnetic
    indices that Orekit reads from CelesTrak's file (orekit_density.json)."""
    import json

    import pymsis

    read = json.loads((reference_file.DATA / "orekit_density.json").read_text(encoding="utf-8"))["results"]["points"]
    rows = []
    for (when, lat, lon, height), (_x, _y, _z, _density, flux, mean_flux, *indices) in zip(cases.DENSITY_POINTS, read, strict=True):
        found = pymsis.calculate(np.datetime64(when), lon, lat, height, f107s=[flux], f107as=[mean_flux], aps=[indices],
                                 version=0, geomagnetic_activity=1)  # the index of the day, as the app and Orekit take it
        rows.append(float(np.ravel(found)[0]))
    reference_file.write("nrlmsise00", f"NRLMSISE-00 of the NRL, in pymsis {version('pymsis')}", MADE_WITH,
                         {"points": cases.DENSITY_POINTS}, {"density_kg_m3": rows},
                         "total density [kg/m^3]")


def asteroid() -> None:
    """ORB-35: an orbit of Eros. The attraction of the shape (the app's file, of the NEAR mission) is polyhedral-gravity's,
    the turn of Eros is SPICE's (pck00010.tpc), the integrator is SciPy's DOP853."""
    import polyhedral_gravity
    import spiceypy
    from scipy.integrate import solve_ivp

    support = Path.home() / ".cache" / "bsk_support_data" / "supportData"
    case, points, faces = cases.EROS, [], []
    for line in (support / "LocalGravData" / "eros007790.tab").read_text(encoding="ascii").splitlines():
        kind, *numbers = line.split()
        (points if kind == "v" else faces).append([float(x) * 1e3 if kind == "v" else int(x) for x in numbers])
    points, faces = np.array(points), np.array(faces)
    a, b, c = (points[faces[:, k]] for k in range(3))
    volume = float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0
    shape = polyhedral_gravity.Polyhedron((points, faces), case["gm_m3_s2"] / 6.67430e-11 / volume,
                                          integrity_check=polyhedral_gravity.PolyhedronIntegrity.DISABLE)
    field = polyhedral_gravity.GravityEvaluable(shape)
    for name in ("naif0012.tls", "pck00010.tpc"):
        spiceypy.furnsh(str(support / "EphemerisData" / name))
    start = spiceypy.utc2et(case["epoch_utc"])

    def rate(t: float, state: np.ndarray) -> np.ndarray:
        turn = np.array(spiceypy.pxform("J2000", "IAU_EROS", start + t))
        pull = np.array(field(turn @ state[:3], False)[1])
        return np.concatenate([state[3:], turn.T @ pull * sign])

    sign = 1.0
    if rate(0.0, np.array([5e4, 0.0, 0.0, 0.0, 0.0, 0.0]))[3] > 0:  # the sign of the potential differs between fields
        sign = -1.0
    first = np.concatenate([np.array(case["r_km"]), np.array(case["v_km_s"])]) * 1e3
    path = solve_ivp(rate, (0.0, case["seconds"]), first, method="DOP853", rtol=1e-10, atol=1e-6,
                     t_eval=np.arange(0.0, case["seconds"] + 1.0, case["step_s"]))
    program_names = f"polyhedral-gravity {version('polyhedral-gravity')} with SpiceyPy {version('spiceypy')}"
    reference_file.write("polyhedral_eros", program_names, MADE_WITH, case,
                         path.y[:3].T, "positions in J2000 [m], a step apart")


JOBS = {"asteroid": asteroid, "magnetic": magnetic, "shells": shells, "belts": belts, "dose": dose, "density": density}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS))
    for name in parser.parse_args().only or JOBS:
        JOBS[name]()


if __name__ == "__main__":
    main()
