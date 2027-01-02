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
"""Station keeping against what Orekit says the orbit needs; the circuits of
the firmware benches against ngspice; the factors of a pointing budget
against R."""

import math

import numpy as np
import pytest
from external_cases import CIRCUITS, GEO_YEAR, HOLD, POINTING
from external_check import TOOL, agrees, fly, reference, scenario, worst


@pytest.mark.requires_basilisk
@pytest.mark.timeout(300)
def test_a_year_of_geostationary_station_keeping_costs_what_the_orbit_needs(real_earth_orientation):
    """SKP-01: template 03 for a year. North to south: the turn of the pole that Orekit finds, times the speed (Soop,
    Handbook of Geostationary Orbits, 1994: 41 to 51 m/s a year). East to west: the speeding up of the longitude."""
    from spacemissionstudio.schema import load_scenario

    made = load_scenario(TOOL / "spacemissionstudio" / "scenarios" / "templates" / "03_geo_station_keeping.json")
    assert made.epoch_utc == GEO_YEAR["epoch_utc"]
    assert made.spacecraft[0].geo_station_keeping.target_longitude_deg == GEO_YEAR["longitude_deg"]
    made.sim_settings.duration_days, made.sim_settings.dynamics_task_rate_s = GEO_YEAR["days"], 300.0
    result, theirs = fly(made), reference("orekit_keeping")["results"]
    used = lambda part: float(np.ravel(result.series[f"geo-sat-1.geo_station_keeping.{part}.delta_v"].data)[-1])  # noqa: E731
    speed, axis = 3074.7, 42166.2e3  # [m/s], [m]
    title = "SKP-01 geostationary station keeping"
    north, east = used("north_south"), used("east_west")
    assert 41.0 <= north <= 51.0
    agrees(title, f"north-south, {north:.1f} m/s in a year (relative)",
           abs(north / (speed * math.radians(theirs["turned_deg"])) - 1.0), 0.05, "-")
    # The controller's burns set a parabola across the box, and sunlight and the Moon add to the swing that it sees: it uses
    # more than the least, and 1.95 to 2.25 m/s when the epoch moves by some seconds. Soop gives up to about 2 m/s.
    least = math.radians(theirs["speeding_deg_day2"]) / 86400.0 ** 2 * axis / 3.0 * GEO_YEAR["days"] * 86400.0
    agrees(title, f"east-west, {east:.2f} m/s in a year, more than the least (relative)", abs(east / least - 1.0), 0.75, "-")
    assert east > least


@pytest.mark.requires_basilisk
def test_station_keeping_in_low_orbit_gives_back_what_drag_takes():
    """SKP-02."""
    from spacemissionstudio.schema.scenario import StationKeepingConfig

    made = scenario(**{
        "epoch_utc": HOLD["epoch_utc"], "sim_settings.duration_days": HOLD["days"], "sim_settings.dynamics_task_rate_s": 30.0,
        "simulation_mode": "orbit_only", "gravity.central_body_degree": 2, "gravity.third_body_perturbers": ["sun"],
        "sat.orbit.type": "classical_elements", "sat.orbit.semi_major_axis_km": HOLD["axis_km"], "sat.orbit.eccentricity": 0.0,
        "sat.orbit.inclination_deg": HOLD["inclination_deg"], "sat.orbit.raan_deg": HOLD["node_deg"],
        "sat.orbit.arg_periapsis_deg": 0.0, "sat.orbit.true_anomaly_deg": 0.0, "sat.dry_mass_kg": HOLD["mass_kg"] - 1.0,
        "sat.enable_drag": True, "sat.drag_area_m2": HOLD["area_m2"], "sat.drag_coeff": HOLD["drag_coeff"],
        "sat.station_keeping": StationKeepingConfig(target_altitude_km=HOLD["altitude_km"], deadband_km=0.2,
                                                    thrust_n=0.05, isp_s=1500.0, propellant_kg=1.0)})
    made.spacecraft[0].orbit.position_km = made.spacecraft[0].orbit.velocity_km_s = None
    result = fly(made)
    used = float(np.ravel(result.series["sat-1.station_keeping.delta_v"].data)[-1])
    axis = np.ravel(result.series["sat-1.orbit_elements_mean.semi_major_axis"].data)
    fallen = float(axis[0] - axis[-1])  # [m] what is still to be given back
    used += fallen / (2.0 * float(axis[0])) * math.sqrt(3.986004415e14 / float(axis[0]))
    agrees("SKP-02 station keeping at 400 km", "speed given in 14 days (relative)",
           abs(used / reference("orekit_keeping")["results"]["hold_m_s"] - 1.0), 0.02, "-")


def test_the_coil_and_the_motor_carry_the_current_of_ngspice():
    """FIL-05."""
    from spacemissionstudio.fil.plants import mtb_drive, wheel_drive
    from spacemissionstudio.schema.firmware import CoilParameters, DriveParameters

    theirs, period = reference("ngspice_circuits")["results"], CIRCUITS["period_s"]
    coil = mtb_drive.CoilDrive(CoilParameters(coil_resistance_ohm=CIRCUITS["coil"]["ohm"], current_max_A=5.0, duty_max=1.0,
                                              coil_inductance_H=CIRCUITS["coil"]["henry"], bus_voltage_V=28.0), 30.0)
    steps = [coil.step(mtb_drive.DRIVE_PWM, abs(v) / 28.0, int(np.sign(v)), 0.0, period, 28.0, 20.0)
             for v in CIRCUITS["coil"]["volts"]]
    motor = wheel_drive.MotorDrive(DriveParameters(
        winding_resistance_ohm=CIRCUITS["motor"]["ohm"], winding_inductance_H=CIRCUITS["motor"]["henry"],
        ke_V_s_per_rad=CIRCUITS["motor"]["ke"], current_max_A=20.0, duty_max=1.0, bus_voltage_V=28.0))
    turns = [motor.step(wheel_drive.DRIVE_VOLTAGE, 0.0, v, CIRCUITS["motor"]["rad_s"], period)
             for v in CIRCUITS["motor"]["volts"]]
    for name, done in (("coil", steps), ("motor", turns)):
        agrees(f"FIL-05 {name}", "current at the end of each step",
               worst([s.current_A for s in done], theirs[name]["end_a"]), 1e-3, "A")
        agrees(f"FIL-05 {name}", "mean current of each step",
               worst([s.mean_current_A for s in done], theirs[name]["mean_a"]), 1e-3, "A")


def test_the_factors_of_a_pointing_budget_match_r():
    """PNT-01."""
    from spacemissionstudio.engine import pointing_budget

    theirs, title = reference("r_pointing")["results"], "PNT-01 pointing budget"
    agrees(title, "factor about one axis",
           worst([pointing_budget.probability_factor(p) for p in POINTING["probabilities"]], theirs["one_axis"]), 1e-9, "-")
    agrees(title, "factor of a cone",
           worst([pointing_budget.cone_factor(p) for p in POINTING["probabilities"]], theirs["cone"]), 1e-9, "-")
    agrees(title, "share of a sinusoid in a window",
           worst([pointing_budget.relative_share(r) for r in POINTING["windows"]], theirs["relative"]), 1e-4, "-")
