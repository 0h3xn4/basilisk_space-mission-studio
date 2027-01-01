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
"""Orbit design, lifetime and orbit knowledge against CS Group's Orekit."""

import math
from datetime import datetime

import numpy as np
import pytest
from external_cases import AIR, DECAYS, DESIGNS, KNOWLEDGE, REFOUND, TLES
from external_check import agrees, cartesian, fly, reference, scenario, worst

pytestmark = [pytest.mark.requires_basilisk, pytest.mark.requirement("E-ST-40C 5.6.3.1", "E-ST-40C 5.6.4.1")]


def test_designed_orbits_repeat_and_stay_frozen_as_in_orekit():
    """ORB-30."""
    from spacemissionstudio.engine import orbit_finder

    theirs, title = reference("orekit_design")["results"], "ORB-30 orbit design"
    ours = [orbit_finder.repeat_orbit(*mission) for mission in DESIGNS["repeat"]]
    agrees(title, "mean semi-major axis of a track that repeats",
           worst([d.semi_major_axis_km for d in ours], [row[0] for row in theirs["repeat"]]), 0.05, "km")
    agrees(title, "Sun-synchronous inclination",
           worst([d.inclination_deg for d in ours], [row[1] for row in theirs["repeat"]]), 0.002, "deg")
    still = [orbit_finder.frozen(*mission) for mission in DESIGNS["frozen"]]
    assert all(d.arg_periapsis_deg == pytest.approx(90.0) for d in still)
    agrees(title, "eccentricity that holds the perigee", worst([d.eccentricity for d in still], theirs["frozen"]), 2e-5, "-")


@pytest.mark.parametrize("name", DECAYS)
def test_the_lifetime_agrees_with_an_orbit_that_is_integrated_in_full(name):
    """ORB-31: the mean orbit of the app, step by step, against the whole path."""
    from spacemissionstudio.engine import geodesy, lifetime

    case, start = DECAYS[name], datetime.fromisoformat(DECAYS[name]["epoch_utc"])
    density = lambda _t, r: AIR["density"] * np.exp(  # noqa: E731
        (AIR["height_m"] - np.array([geodesy.pcpf_to_geodetic(x)[2] for x in np.atleast_2d(r)])) / AIR["scale_m"])
    if case["air"] == "nrlmsise00":
        density = lifetime.density_for_scenario(scenario(epoch_utc=case["epoch_utc"]), start, 1.0)[0]
    orbit = lifetime.mean_orbit_from_state(np.array(case["r_km"]) * 1e3, np.array(case["v_km_s"]) * 1e3)
    found = lifetime.propagate_decay(orbit, start, case["area_m2_kg"], density, max_years=1.0)
    days = found.lifetime_s / 86400.0
    agrees("ORB-31 lifetime", f"days to re-entry, {name}, of {reference('orekit_decay')['results'][name]:.1f} days",
           abs(days / reference("orekit_decay")["results"][name] - 1.0), 0.01, "-")


def test_the_orbit_knowledge_agrees_with_orekits_derivatives():
    """ORB-32."""
    from spacemissionstudio.analyses import orbit_knowledge
    from spacemissionstudio.schema.scenario import GroundStationConfig

    case = KNOWLEDGE
    made = scenario(**{"epoch_utc": case["epoch_utc"], **cartesian(case["r_km"], case["v_km_s"]),
                       "gravity.central_body_degree": 2, "gravity.central_body_order": 0,
                       "sim_settings.duration_days": case["seconds"] / 86400.0, "ground_stations": [
                           GroundStationConfig(name, lat, lon, height, min_elevation_deg=case["lowest_deg"])
                           for name, lat, lon, height in case["stations"]]})
    result = fly(made)
    model = orbit_knowledge.Model(case["position_m"], case["velocity_m_s"], drag_pct=0.0, acceleration_m_s2=0.0)
    for name, tracking in case["tracking"].items():
        found = orbit_knowledge.knowledge(result, made, made.spacecraft[0].name, orbit_knowledge.Tracking(
            **{"range_m": None, "range_rate_m_s": None, "angle_deg": None, "gnss_m": None, **tracking},
            interval_s=case["step_s"], until_s=case["tracked_s"]), model)
        rows = [found.position_m[np.argmin(np.abs(found.time_s - when))] for when in (case["tracked_s"], case["seconds"])]
        theirs = np.array(reference("orekit_knowledge")["results"][name])
        agrees("ORB-32 orbit knowledge", f"standard deviation of the position, {name}",
               np.abs(np.array(rows) / theirs - 1.0).max(), 0.02, "-")


def test_a_tle_is_found_again_from_its_path():
    """ORB-33: the path is Orekit's SGP4."""
    from spacemissionstudio.engine import tle, tle_fit
    from spacemissionstudio.engine.trajectory_difference import hermite_states

    lines, rows = TLES[REFOUND["tle"]][:2], np.array(reference("orekit_refound")["results"])
    times = np.arange(len(rows)) * REFOUND["step_s"]
    epoch = tle.tle_epoch_utc(tle.parse(*lines))
    elements, with_drag = tle_fit._fit_elements(lambda t: hermite_states(t, times, rows[:, :3], rows[:, 3:]), 0.0,
                                                epoch, 0.0, float(times[-1]))
    found, given = tle_fit._satrec(elements, epoch), tle.parse(*lines)
    title = "ORB-33 two-line elements fitted to a path"
    assert with_drag
    agrees(title, "mean motion", abs(found.no_kozai / given.no_kozai - 1.0), 1e-7, "-")
    agrees(title, "drag term B*", abs(found.bstar / given.bstar - 1.0), 0.02, "-")
    agrees(title, "eccentricity", abs(found.ecco - given.ecco), 1e-6, "-")
    agrees(title, "inclination and node", math.degrees(max(abs(found.inclo - given.inclo), abs(found.nodeo - given.nodeo))),
           1e-4, "deg")
    agrees(title, "perigee and anomaly together", abs(math.degrees(
        (found.argpo + found.mo - given.argpo - given.mo + math.pi) % (2.0 * math.pi) - math.pi)), 1e-4, "deg")
