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
"""Orbit design, lifetime, orbit knowledge and the integrators against CS Group's Orekit, and an orbit of Eros against
polyhedral-gravity."""

import math
from datetime import datetime

import numpy as np
import pytest
from external_cases import AIR, DECAYS, DESIGNS, EROS, KEPLER, KNOWLEDGE, LYAPUNOVS, REFOUND, TLES
from external_check import agrees, at, cartesian, fly, reference, scenario, series, worst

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
    agrees("ORB-31 lifetime", f"days to re-entry (relative), {name}, of {reference('orekit_decay')['results'][name]:.1f} days",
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
        agrees("ORB-32 orbit knowledge", f"standard deviation of the position (relative), {name}",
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
    agrees(title, "drag term B* (relative)", abs(found.bstar / given.bstar - 1.0), 0.02, "-")
    agrees(title, "eccentricity", abs(found.ecco - given.ecco), 1e-6, "-")
    agrees(title, "inclination and node", math.degrees(max(abs(found.inclo - given.inclo), abs(found.nodeo - given.nodeo))),
           1e-4, "deg")
    agrees(title, "perigee and anomaly together", abs(math.degrees(
        (found.argpo + found.mo - given.argpo - given.mo + math.pi) % (2.0 * math.pi) - math.pi)), 1e-4, "deg")


#: The order of each method with a fixed step (Hairer, Norsett and Wanner, 1993), None: the step is the method's own.
ORDERS = {"euler": 1, "rk2": 2, "rkf45": None, "rkf78": None, "dp87": None}


@pytest.mark.parametrize("integrator", ORDERS)
def test_each_integrator_follows_keplers_orbit(integrator):
    """ORB-34: an orbit of 7000 by 14,000 km. Euler's method and RK2 drift, as their order says: for teaching."""
    theirs, order = np.array(reference("orekit_kepler")["results"]), ORDERS[integrator]

    def miss(step: float, count: int) -> float:
        made = scenario(**{"epoch_utc": KEPLER["epoch_utc"], **cartesian(KEPLER["r_km"], KEPLER["v_km_s"]),
                           "sim_settings.duration_days": (count - 1) * KEPLER["step_s"] / 86400.0,
                           "sim_settings.integrator": integrator, "sim_settings.dynamics_task_rate_s": step,
                           "simulation_mode": "orbit_only" if integrator == "dp87" else "full_attitude"})
        times, position = series(fly(made), "sat-1.position_N")
        return worst(at(times, position, np.arange(count) * KEPLER["step_s"]), theirs[:count])

    if order:
        agrees("ORB-34 integrators", f"order of {integrator}, less {order}",
               abs(math.log2(miss(2.0, 2) / miss(1.0, 2)) - order), 0.1, "-")
    else:
        agrees("ORB-34 integrators", f"position after six hours, {integrator}, step of 10 s", miss(10.0, len(theirs)), 0.01,
               "m")


def test_an_orbit_of_eros_agrees_with_polyhedral_gravity(real_small_body_files):
    """ORB-35: the attraction of the shape model and the turn of the asteroid."""
    theirs = np.array(reference("polyhedral_eros")["results"])
    made = scenario(**{"epoch_utc": EROS["epoch_utc"], **cartesian(EROS["r_km"], EROS["v_km_s"]),
                       "gravity.central_body": "eros", "gravity.polyhedral_gravity": True,
                       "sim_settings.duration_days": EROS["seconds"] / 86400.0, "sim_settings.dynamics_task_rate_s": 20.0})
    times, position = series(fly(made), "sat-1.position_N")
    agrees("ORB-35 orbit of Eros", "position in six hours, 30 km from the centre",
           worst(at(times, position, np.arange(len(theirs)) * EROS["step_s"]), theirs), 1.0, "m")


def test_lyapunov_orbits_agree_with_orekit():
    """ORB-22: planar periodic orbits about L1 and L2."""
    from spacemissionstudio.engine import libration

    starts, periods = [], []
    for where, sizes in LYAPUNOVS.items():
        for size in sizes:
            theirs = reference("orekit_lyapunovs")["results"][f"{where} {size:g}"]
            guess = np.array(theirs["state"])
            guess[4] *= 1.0 + 1e-4
            state, half, *_ = libration.correct(guess, theirs["mu"], planar=True)
            starts.append(np.abs(np.asarray(state) - theirs["state"]).max())
            periods.append(abs(2.0 * float(half) / theirs["period"] - 1.0))
    agrees("ORB-22", "start of a Lyapunov orbit (part of the primaries' distance and speed)", max(starts), 1e-7, "-")
    agrees("ORB-22", "period of a Lyapunov orbit (relative)", max(periods), 1e-7, "-")
