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
"""External validation of the orbit tools (docs/validation.md, cases ORB-11
and ORB-20 to ORB-25, LNK-01 and TIM-01): the app against CS Group's
Orekit."""

import numpy as np
import pytest
from external_cases import EARTHSHINE, ECLIPSES, HALOS, LAMBERT, RELATIVE, STATION, TLES, WALKER
from external_check import agrees, at, cartesian, fly, reference, scenario, series, worst

pytestmark = [pytest.mark.requires_basilisk, pytest.mark.requirement("E-ST-40C 5.6.3.1", "E-ST-40C 5.6.4.1")]


@pytest.mark.parametrize("name", ECLIPSES)
def test_eclipses_agree_with_orekit(name):
    """ORB-11: with the Earth as a sphere, as the app takes it, for the whole eclipse."""
    from spacemissionstudio.engine.events import ECLIPSE, extract_events

    case, step = ECLIPSES[name], {"leo": 1.0, "geo": 5.0}[name]
    theirs = reference("orekit_eclipses")["results"][f"{name}_sphere"]
    made = scenario(**{"epoch_utc": case["epoch_utc"], **cartesian(case["r_km"], case["v_km_s"]),
                       "sim_settings.duration_days": case["hours"] / 24.0, "sat.enable_srp": True,
                       "gravity.third_body_perturbers": ["sun"], "sat.srp_area_m2": 1e-9,
                       "sim_settings.dynamics_task_rate_s": step})
    ours = [(event.start_s, event.end_s) for event in extract_events(fly(made)) if event.kind == ECLIPSE]
    agrees("ORB-11", f"start and end of eclipses, {name}, Earth as a sphere", worst(np.ravel(ours), np.ravel(theirs)),
           step + 0.1, "s")


@pytest.mark.parametrize("name", TLES)
def test_a_tle_agrees_with_orekit(name):
    """ORB-20: SGP4 and the turn to EME2000."""
    from spacemissionstudio.engine.tle import state_at

    theirs = np.array(reference("orekit_tle")["results"][name]) * 1e3
    ours = state_at(*TLES[name])
    agrees("ORB-20", "position from two-line elements", np.linalg.norm(ours.r_m - theirs[:3]), 1.0, "m")
    agrees("ORB-20", "speed from two-line elements", np.linalg.norm(ours.v_m_s - theirs[3:]), 1e-3, "m/s")


def test_a_walker_constellation_agrees_with_orekit():
    """ORB-21: the node and the argument of latitude of each slot."""
    from spacemissionstudio.engine.constellation import WalkerConstellationRequest, generate_walker_constellation

    request = WalkerConstellationRequest(WALKER["satellites"], WALKER["planes"], WALKER["phasing"],
                                         WALKER["altitude_km"], WALKER["inclination_deg"])
    made = generate_walker_constellation(request, scenario().spacecraft[0])
    ours = np.array([(sc.orbit.raan_deg, sc.orbit.mean_anomaly_deg + sc.orbit.arg_periapsis_deg) for sc in made])
    theirs = np.array(reference("orekit_walker")["results"]["slots"])[:, 2:]
    agrees("ORB-21", "node and argument of latitude of 24 satellites",
           np.abs((ours - theirs + 180.0) % 360.0 - 180.0).max(), 1e-6, "deg")


def test_halo_orbits_agree_with_orekit():
    """ORB-22: the state and the period of halo orbits around L1 and L2, with Orekit's mass ratio and height."""
    from spacemissionstudio.engine import libration

    places, speeds, periods = [], [], []
    for where, heights in HALOS.items():
        system, point = where.split()
        for height in heights:
            theirs = reference("orekit_halos")["results"][f"{where} {height:g}"]
            mu = libration.mass_ratio(system)
            agrees("ORB-22", "mass ratio of the primaries (relative)", abs(mu / theirs["mu"] - 1.0), 2e-5, "-")
            z = theirs["state"][2]
            guess = np.array(theirs["state"])
            # The app corrects the same height, from a start that is off by a little.
            guess[[0, 4]] *= 1.0 + 1e-4
            ours = libration.correct(guess, theirs["mu"], planar=False)
            state, period = np.asarray(ours[0]), 2.0 * float(ours[1])
            assert abs(state[2] - z) < 1e-12
            places.append(state[0] - theirs["state"][0])
            speeds.append(state[4] - theirs["state"][4])
            periods.append(period / theirs["period"] - 1.0)
    agrees("ORB-22", "start of a halo orbit (part of the primaries' distance)", np.abs(places).max(), 1e-8, "-")
    agrees("ORB-22", "speed at the start of a halo orbit (part of the primaries' speed)", np.abs(speeds).max(), 1e-7,
           "-")
    agrees("ORB-22", "period of a halo orbit (relative)", np.abs(periods).max(), 1e-7, "-")


def test_relative_motion_agrees_with_orekit():
    """ORB-23: the deputy in the chief's turning frame, from a run of both spacecraft."""
    import copy

    from external_check import change

    made = scenario(**{"epoch_utc": RELATIVE["epoch_utc"], "sim_settings.dynamics_task_rate_s": 10.0,
                       "sim_settings.duration_days": RELATIVE["hours"] / 24.0, **cartesian(*RELATIVE["chief"])})
    deputy = copy.deepcopy(made.spacecraft[0])
    deputy.name = "sat-2"
    made.spacecraft.insert(0, deputy)
    change(made, cartesian(*RELATIVE["deputy"]))
    from spacemissionstudio.engine.relative_motion import relative_motion

    found = relative_motion(fly(made), "sat-1", "sat-2")
    theirs = np.array(reference("orekit_relative")["results"]["states"])
    wanted = np.arange(len(theirs)) * RELATIVE["step_s"]
    agrees("ORB-23", "position in the chief's frame", worst(at(found.time_s, found.position_H, wanted), theirs[:, :3]),
           0.1, "m")
    agrees("ORB-23", "speed in the chief's frame", worst(at(found.time_s, found.velocity_H, wanted), theirs[:, 3:]),
           1e-3, "m/s")


@pytest.mark.parametrize("name", LAMBERT)
def test_a_lambert_transfer_agrees_with_orekit(name):
    """ORB-24: the speed after the burn. A transfer with whole turns has two solutions, which Tudat gives; the app
    flies the one with the smaller burn (finding EV-2)."""
    from spacemissionstudio import api
    from spacemissionstudio.schema.command import Command

    r_km, v_km_s, target_km, seconds, turns = LAMBERT[name]
    theirs = min((np.array(branch[0]) / 1e3 for branch in reference("tudat_lambert")["results"][name].values()),
                 key=lambda v: np.linalg.norm(v - np.array(v_km_s))) if turns else \
        np.array(reference("orekit_lambert")["results"][name]["velocity_km_s"])
    made = scenario(**cartesian(r_km, v_km_s))
    made.mission_sequence = [
        Command(kind="lambert_transfer", params={"spacecraft": "sat-1", "target_position_m": [x * 1e3 for x in target_km],
                                                 "time_of_flight_s": seconds, "num_revolutions": turns}),
        Command(kind="propagate", params={"stop_condition": "duration", "duration_days": seconds / 86400.0})]
    result = api.run(made)
    times, position = series(result, "sat-1.position_N")
    agrees("ORB-24", "distance from the target at arrival", np.linalg.norm(position[-1] - np.array(target_km) * 1e3),
           10.0, "m")
    velocity = series(result, "sat-1.velocity_N")[1]
    start = velocity[np.flatnonzero(times < 1e-6)[-1]]
    agrees("ORB-24", "speed after the burn", np.linalg.norm(start / 1e3 - theirs) * 1e3, 0.01, "m/s")


def test_the_push_of_the_earths_light_agrees_with_orekit():
    """ORB-25: Knocke's model. The app takes one albedo and one infrared flux for the whole Earth, Orekit lets
    them change with the latitude and the season, so the two agree in size and not in each digit."""
    made = scenario(**{"epoch_utc": EARTHSHINE["epoch_utc"], **cartesian(EARTHSHINE["r_km"], EARTHSHINE["v_km_s"]),
                       "sim_settings.duration_days": EARTHSHINE["seconds"] / 86400.0,
                       "gravity.third_body_perturbers": ["sun"], "sat.enable_srp": True,
                       "sat.earth_radiation_pressure": True, "sat.dry_mass_kg": EARTHSHINE["mass_kg"],
                       "sat.srp_area_m2": EARTHSHINE["area_m2"], "sat.srp_coeff": EARTHSHINE["coefficient"]})
    times, force = series(fly(made), "sat-1.earth_radiation.force_N")
    theirs = np.array(reference("orekit_earthshine")["results"]["force_n"])
    theirs = theirs[theirs[:, 0] <= times[-1]]
    ours = at(times, force, theirs[:, 0])
    size, wanted = np.linalg.norm(ours, axis=1), np.linalg.norm(theirs[:, 1:], axis=1)
    agrees("ORB-25", "mean force of the Earth's light over an orbit (relative)", abs(size.mean() / wanted.mean() - 1.0),
           0.15, "-")
    agrees("ORB-25", "force of the Earth's light at each time (relative to the largest)",
           np.linalg.norm(ours - theirs[:, 1:], axis=1).max() / wanted.max(), 0.25, "-")


def test_a_ground_station_agrees_with_orekit(real_earth_orientation):
    """LNK-01: where a station sees a spacecraft, and when its passes start and end."""
    from spacemissionstudio.schema.scenario import GroundStationConfig

    made = scenario(**{"epoch_utc": STATION["epoch_utc"], **cartesian(STATION["r_km"], STATION["v_km_s"]),
                       "sim_settings.duration_days": STATION["hours"] / 24.0, "sim_settings.dynamics_task_rate_s": 10.0})
    made.ground_stations = [GroundStationConfig(name="berlin", latitude_deg=STATION["latitude_deg"],
                                                longitude_deg=STATION["longitude_deg"],
                                                altitude_m=STATION["height_m"],
                                                min_elevation_deg=STATION["min_elevation_deg"])]
    result = fly(made)
    from spacemissionstudio.engine.events import ACCESS, extract_events

    theirs = reference("orekit_station")["results"]
    rows = np.array(theirs["above_horizon"])
    for what, column, scale, tolerance, unit in (("elevation", 1, 180 / np.pi, 0.02, "deg"),
                                                 ("slant_range", 3, 1.0, 200.0, "m")):
        times, values = series(result, f"berlin.access_to_sat-1.{what}")
        agrees("LNK-01", what.replace("_", " ") + " seen from a ground station",
               worst(np.ravel(at(times, values, rows[:, 0])) * scale, rows[:, column]), tolerance, unit)
    ours = [(event.start_s, event.end_s) for event in extract_events(result) if event.kind == ACCESS]
    agrees("LNK-01", "start and end of passes", worst(np.ravel(ours), np.ravel(theirs["passes"])), 10.1, "s")


def test_time_scales_and_rotations_agree_with_orekit():
    """TIM-01: leap seconds, TDB, and the axes of the Moon and the planets."""
    from spacemissionstudio.engine.body_rotation import body_dcm
    from spacemissionstudio.engine.time_system import tai_minus_utc_s, tdb_seconds_past_j2000

    theirs = reference("orekit_times")["results"]
    leap = [tai_minus_utc_s(when) - scales[0] for when, scales in theirs["scales"].items()]
    agrees("TIM-01", "TAI minus UTC", np.abs(leap).max(), 1e-9, "s")
    for body, turns in theirs["bodies"].items():
        angles = []
        for when, matrix in turns.items():
            ours = body_dcm("mars barycenter" if body == "mars" else body, when, [0.0])[0]
            angles.append(np.degrees(np.arccos(np.clip((np.trace(ours @ np.array(matrix).T) - 1.0) / 2.0, -1.0, 1.0))))
        agrees("TIM-02", f"axes of {body}", max(angles), 0.05, "deg")
    assert tdb_seconds_past_j2000("2026-03-01T06:00:00") > 0.0
