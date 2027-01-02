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
"""External validation of the environment (docs/validation.md, cases ENV):
the atmosphere, the magnetic field and the radiation belts against CS
Group's Orekit, the IRBEM library, ppigrf and NIST's SHIELDOSE-2."""

from datetime import datetime

import numpy as np
import pytest
from external_cases import BELT_ENERGIES, BELT_POINTS, DENSITY_POINTS, DOSE, FALLS, MAGNETOMETER, STANDARD_KM
from external_check import agrees, at, cartesian, fly, reference, scenario, series, worst

pytestmark = [pytest.mark.requires_basilisk, pytest.mark.requirement("E-ST-40C 5.6.3.1", "E-ST-40C 5.6.4.1")]


def test_the_density_agrees_with_orekit_and_the_models_own_program():
    """ENV-01: NRLMSISE-00 with the observed Sun, from CelesTrak's file to the density."""
    from spacemissionstudio.engine.lifetime import density_for_scenario

    ratios, naval = [], reference("nrlmsise00")["results"]["density_kg_m3"]
    for (when, *_place), row in zip(DENSITY_POINTS, reference("orekit_density")["results"]["points"]):
        made = scenario(epoch_utc=when)
        density, _years, _notes = density_for_scenario(made, datetime.fromisoformat(when), 0.02, points=1)
        ours = float(density(0.0, np.array([row[:3]]))[0])
        ratios.append([ours / row[3] - 1.0, ours / naval[len(ratios)] - 1.0])
    for program, largest in zip(("Orekit", "NRLMSISE-00 of the Naval Research Laboratory"), np.abs(ratios).max(axis=0)):
        agrees("ENV-01", f"density at 18 places, against {program} (relative)", largest, 0.02, "-")


def test_igrf_agrees_with_ppigrf():
    """ENV-02: IGRF-14 to degree 13 (the radiation page takes it to degree 10, as the belt maps' own field)."""
    from spacemissionstudio.engine.magnetic_shell import InternalField

    largest = []
    for year, rows in reference("ppigrf_field")["results"].items():
        rows = np.array(rows)
        largest.append(worst(InternalField.igrf(float(year), degree=13)(rows[:, :3] / 6371.2) * 1e5, rows[:, 3:]))
    agrees("ENV-02", "magnetic field IGRF-14 at 54 places and times", max(largest), 1.0, "nT")


def test_shells_agree_with_irbem():
    """ENV-03: McIlwain's L, up to L = 7, the part that the belts need."""
    from external_cases import FIELD_POINTS

    from spacemissionstudio.engine import magnetic_shell

    places = np.array([row[:3] for row in reference("ppigrf_field")["results"]["1960"]]) / 6371.2
    assert len(places) == len(FIELD_POINTS)
    shells, fields = [], []
    for year, rows in reference("irbem_shells")["results"].items():
        rows = np.array(rows)
        field = magnetic_shell.InternalField.igrf(float(year))
        strength, shell = magnetic_shell.magnetic_shell(field, places, 0.311653)
        near = rows[:, 0] < 7.0
        shells.append(np.abs(shell[near] / rows[near, 0] - 1.0).max())
        fields.append(np.abs(strength * 1e5 / rows[:, 1] - 1.0).max())
    agrees("ENV-03", "field strength (relative)", max(fields), 0.01, "-")
    agrees("ENV-03", "McIlwain's L (relative)", max(shells), 0.01, "-")


@pytest.mark.parametrize("particle", BELT_ENERGIES)
@pytest.mark.parametrize("solar", ["min", "max"])
def test_the_belts_agree_with_irbem(particle, solar):
    """ENV-04: the flux of AP8 and AE8 at B/B0 and L."""
    from spacemissionstudio.engine import radiation_belts

    if not radiation_belts.available(particle):
        pytest.skip("the AE8 maps are not installed (spacemissionstudio radiation-maps --fetch)")
    belt = radiation_belts.load(f"a{particle[0]}8{solar}")
    theirs = np.array(reference("irbem_belts")["results"][f"{particle}_{solar}"])
    points = np.array(BELT_POINTS)
    ours = belt.flux(points[:, 0], points[:, 1], BELT_ENERGIES[particle])
    some = theirs > 10.0
    agrees("ENV-04", f"flux of {particle}s in the belts, solar {solar}imum (relative)",
           np.abs(ours[some] / theirs[some] - 1.0).max(), 0.05, "-")
    agrees("ENV-04", f"flux of {particle}s where the map has nearly none, solar {solar}imum",
           np.abs(ours[~some] - theirs[~some]).max(), 30.0, "1/(cm^2 s)")


@pytest.mark.parametrize("particle", ["electron", "proton"])
def test_the_dose_agrees_with_shieldose(particle):
    """ENV-05: the dose behind aluminium. SHIELDOSE-2 prints the dose of half a sphere, the app of the whole one. Its
    sphere comes from the slope of the dose between the depths that it is asked for, here 20 to a
    decade: that slope has an error of a few percent of its own."""
    from spacemissionstudio.engine.shielding_dose import depth_dose

    case = DOSE[particle]
    energy = np.geomspace(case["low_mev"], case["high_mev"], 200)
    folding = case["folding_mev"]
    above = case["amplitude"] * folding * (np.exp(-energy / folding) - np.exp(-case["high_mev"] / folding))
    shapes = {"medium": (0, 1.0), "slab": (1, 1.0), "sphere": (2, 2.0)}
    for shape, (column, times) in shapes.items():
        off = []
        for material in DOSE["materials"]:
            theirs = reference("shieldose2")["results"][f"{particle}_{material}"]
            direct, x_ray = depth_dose(particle, energy, above, material, shape).at(np.array(DOSE["depths_mm"]))
            total = sum(np.array(part)[:, column] for part in theirs.values()) * 0.01 * times  # [Gy]
            off.append(np.abs((direct + x_ray) / total - 1.0))
        agrees("ENV-05", f"dose of {particle}s in four materials, shield shape {shape} (relative)", np.max(off),
               0.1 if shape == "sphere" else 0.05, "-")


def test_the_magnetometer_agrees_with_orekit(real_earth_orientation):
    """ENV-06: the World Magnetic Model along an orbit, as a magnetometer without errors measures it."""
    from spacemissionstudio.schema.scenario import SensorConfig

    case = MAGNETOMETER
    made = scenario(**{"epoch_utc": case["epoch_utc"], **cartesian(case["r_km"], case["v_km_s"]),
                       "simulation_mode": "full_attitude", "sim_settings.duration_days": case["hours"] / 24.0 + 1e-4,
                       "sat.sigma_bn_init": [0.0, 0.0, 0.0], "sat.omega_bn_b_init_rad_s": [0.0, 0.0, 0.0]})
    made.spacecraft[0].sensors = [SensorConfig(kind="magnetometer", name="tam",
                                               params={"noise_std_tesla": [0.0] * 3, "bias_tesla": [0.0] * 3})]
    result = fly(made)
    times, field = series(result, "sat-1.sensor.tam")
    theirs = np.array(reference("orekit_magnetometer")["results"]["field_nt"])[1:]
    agrees("ENV-06", "magnetic field along an orbit", worst(at(times, field, theirs[:, 0]) * 1e9, theirs[:, 1:]), 50.0,
           "nT")


def test_the_standard_atmosphere_agrees_with_tudat():
    """ENV-07: the table of the US Standard Atmosphere 1976."""
    from spacemissionstudio.engine.lifetime import TabularDensity

    air = TabularDensity("us_standard_1976")
    ours = air(0.0, np.array([[6378137.0 + height * 1e3, 0.0, 0.0] for height in STANDARD_KM]))
    agrees("ENV-07", "density of the US Standard Atmosphere 1976, 0 to 85 km (relative)",
           np.abs(ours / np.array(reference("tudat_us76")["results"]) - 1.0).max(), 0.01, "-")


def test_a_part_that_falls_heats_and_lands_as_in_tudat():
    """REE-01: the descent of the re-entry estimate, with a part that does not melt."""
    from spacemissionstudio.analyses import reentry

    never = {"melting_temperature_k": 1e6, "heat_of_fusion_j_kg": 1e6, "specific_heat_j_kg_k": 900.0}
    speeds, heats = [], []
    for name, (mass, surface) in FALLS.items():
        theirs = reference("tudat_falls")["results"][name]
        _, left, speed, heat = reentry.descent(mass, surface, never, 0.0, 78e3, reentry._Atmosphere())
        assert left == mass
        speeds.append(speed / theirs["impact_m_s"] - 1.0)
        heats.append(heat / theirs["heat_j"] - 1.0)
    agrees("REE-01 re-entry descent", "speed at the ground (relative)", np.abs(speeds).max(), 0.001, "-")
    agrees("REE-01 re-entry descent", "heat that a part absorbs (relative)", np.abs(heats).max(), 0.005, "-")
