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
"""External validation of orbits (docs/validation.md, cases ORB): the app
against NASA's GMAT, CS Group's Orekit and TU Delft's Tudat."""

import numpy as np
import pytest
from external_cases import ECLIPSES, EVENTS, FINITE, GMAT_ORBITS, IMPULSES, LOW_THRUST, OREKIT_ORBITS, STATES
from external_check import agrees, at, cartesian, fly, reference, scenario, series, worst

pytestmark = [pytest.mark.requires_basilisk, pytest.mark.requirement("E-ST-40C 5.6.3.1", "E-ST-40C 5.6.4.1")]

CASE_OF = {"earth_order_cut": "ORB-02", "sun_planets": "ORB-03", "geo_month": "ORB-04", "molniya": "ORB-05",
           "drag_jacchia_roberts": "ORB-06"}


def orbit_of(case):
    made = scenario(**{"epoch_utc": case.epoch_utc, "gravity.central_body": case.central_body,
                       "gravity.central_body_degree": case.degree, "gravity.central_body_order": case.order,
                       "gravity.third_body_perturbers": list(case.third_bodies),
                       "sim_settings.duration_days": case.hours / 24.0, "sim_settings.dynamics_task_rate_s": case.step_s,
                       "sim_settings.record_interval_s": case.output_step_s,
                       **cartesian(case.r_km, case.v_km_s), **case.changes})
    return fly(made)


@pytest.mark.parametrize("case", GMAT_ORBITS, ids=lambda case: case.name)
def test_an_orbit_agrees_with_gmat(case, real_earth_orientation):
    """The position over the whole arc is GMAT's, with the same field, GM and ephemeris."""
    theirs = np.array(reference(f"gmat_{case.name}")["results"]["state_km_km_s"])
    times, position = series(orbit_of(case), "sat-1.position_N")
    wanted = np.arange(len(theirs)) * case.output_step_s
    keep = wanted <= times[-1] + 1e-6
    agrees(CASE_OF.get(case.name, "ORB-01"), f"position, {case.note}",
           worst(at(times, position, wanted[keep]), theirs[keep, :3] * 1e3), case.tolerance_m, "m")


@pytest.mark.parametrize("case", OREKIT_ORBITS, ids=lambda case: case.name)
def test_an_orbit_agrees_with_orekit(case):
    """The fields of Mercury and Jupiter, with Orekit's sum of the harmonics."""
    theirs = np.array(reference(f"orekit_{case.name}")["results"]["state_km_km_s"])
    times, position = series(orbit_of(case), "sat-1.position_N")
    wanted = np.arange(len(theirs)) * case.output_step_s
    keep = wanted <= times[-1] + 1e-6
    agrees("ORB-01", f"position, {case.note}", worst(at(times, position, wanted[keep]), theirs[keep, :3] * 1e3),
           case.tolerance_m, "m")


def point_mass(case, **changes):
    """The scenario of a case around the Earth as a point mass."""
    return scenario(**{"epoch_utc": case["epoch_utc"], **cartesian(case["r_km"], case["v_km_s"]),
                       "sim_settings.dynamics_task_rate_s": 10.0, **changes})


def sequence(made, *commands):
    """Run a Mission Sequence of ``(kind, params)``; the results."""
    from spacemissionstudio import api
    from spacemissionstudio.schema.command import Command

    made.mission_sequence = [Command(kind=kind, params=params) for kind, params in commands]
    return api.run(made)


def coast(seconds: float):
    return "propagate", {"stop_condition": "duration", "duration_days": seconds / 86400.0}


def state_at(result, time_s: float):
    """Position [m] and velocity [m/s] at the last sample of a time (after an impulse)."""
    out = []
    for name in ("position_N", "velocity_N"):
        times, values = series(result, f"sat-1.{name}")
        found = np.flatnonzero(np.abs(times - time_s) < 1e-3)
        assert len(found), f"no sample at {time_s} s"
        out.append(values[found[-1]])
    return out


def test_impulses_agree_with_gmat():
    """ORB-07: three impulses in the inertial, VNB and RTN frames, with coasts between them."""
    theirs = np.array(reference("gmat_impulses")["results"]["state_km_km_s"]) * 1e3
    steps = []
    for frame, delta_v in IMPULSES["burns"]:
        steps += [coast(IMPULSES["coast_s"]), ("maneuver", {"spacecraft": "sat-1", "delta_v_m_s": list(delta_v),
                                                            "frame": frame})]
    result = sequence(point_mass(IMPULSES), *steps, coast(IMPULSES["coast_s"]))
    ours = [state_at(result, IMPULSES["coast_s"] * k) for k in range(1, len(steps) // 2 + 1)]
    ours.append(state_at(result, IMPULSES["coast_s"] * (len(steps) // 2 + 1)))
    agrees("ORB-07", "position after impulses in three frames", worst([r for r, _ in ours], theirs[:, :3]), 1.0, "m")
    agrees("ORB-07", "speed one coast after the last impulse", worst(ours[-1][1], theirs[-1, 3:]), 1e-3, "m/s")


@pytest.mark.parametrize("name", FINITE["directions"])
def test_a_finite_burn_agrees_with_gmat(name):
    """ORB-08: a 15-minute burn whose thrust turns with the velocity, or keeps its direction. The tolerance is
    0.01 % of the distance that the burn moves the spacecraft (3000 km): the app sets the thrust once per step."""
    theirs = np.array(reference("gmat_finite_burns")["results"][name])
    start, end = FINITE["coast_s"], FINITE["coast_s"] + FINITE["burn_s"]
    burn = {"spacecraft": "sat-1", "delta_v_m_s": list(FINITE["directions"][name]), "frame": "vnb", "burn": "finite",
            "thrust_n": FINITE["thrust_n"], "isp_s": FINITE["isp_s"], "burn_time_s": FINITE["burn_s"],
            "timing": "start", "steering": name.split("_")[1]}
    made = point_mass(FINITE, **{"sat.dry_mass_kg": FINITE["mass_kg"]})
    result = sequence(made, coast(start), ("maneuver", burn), coast(FINITE["after_s"]))
    ours = [state_at(result, time_s) for time_s in (start, end, end + FINITE["after_s"])]
    agrees("ORB-08", f"position, {FINITE['after_s'] / 60:.0f} min after the burn, thrust {name.split('_')[1]}",
           worst([r for r, _ in ours], theirs[:, :3] * 1e3), 300.0, "m")


def test_low_thrust_agrees_with_gmat():
    """ORB-09: a small thrust along the velocity for two days, with a tolerance of 0.01 % of the distance that
    it moves the spacecraft along the orbit (15000 km)."""
    theirs = np.array(reference("gmat_low_thrust")["results"]["state_and_mass"])
    from spacemissionstudio.schema.scenario import ConstantThrustConfig

    made = point_mass(LOW_THRUST, **{
        "sat.dry_mass_kg": LOW_THRUST["mass_kg"], "sim_settings.duration_days": LOW_THRUST["hours"] / 24.0,
        "sim_settings.record_interval_s": LOW_THRUST["output_step_s"],
        "sat.constant_thrust": ConstantThrustConfig(frame="VNB", direction=[1.0, 0.0, 0.0],
                                                    thrust_n=LOW_THRUST["thrust_n"], isp_s=LOW_THRUST["isp_s"],
                                                    propellant_kg=LOW_THRUST["propellant_kg"])})
    result = fly(made)
    times, position = series(result, "sat-1.position_N")
    wanted = np.arange(len(theirs)) * LOW_THRUST["output_step_s"]
    keep = wanted <= times[-1] + 1e-6
    agrees("ORB-09", "position with a small thrust for two days",
           worst(at(times, position, wanted[keep]), theirs[keep, :3] * 1e3), 1500.0, "m")
    left = series(result, "sat-1.constant_thrust.propellant_remaining")[1]
    agrees("ORB-09", "propellant left", abs(float(np.ravel(left)[-1]) - (theirs[keep][-1, 6] - LOW_THRUST["mass_kg"])),
           1e-3, "kg")


STOP_VALUES = {"true_anomaly": ("true_anomaly", {"true_anomaly_deg": 200.0}),
               "distance_rising": ("distance_rising", {"distance_km": 7600.0}),
               "distance_falling": ("distance_falling", {"distance_km": 7600.0}),
               "latitude_northbound": ("latitude_northbound", {"latitude_deg": 30.0}),
               "latitude_southbound": ("latitude_southbound", {"latitude_deg": 30.0})}


@pytest.mark.parametrize("name", ["periapsis", "apoapsis", "true_anomaly", "ascending_node", "descending_node",
                                  "distance_rising", "distance_falling", "latitude_northbound", "latitude_southbound"])
def test_a_stop_event_agrees_with_gmat(name, real_earth_orientation):
    """ORB-10: a Mission Sequence step stops at the first simulation step after the event."""
    theirs = reference("gmat_events")["results"][name][0]
    event, values = STOP_VALUES.get(name, (name, {}))
    made = point_mass(EVENTS, **{"sim_settings.dynamics_task_rate_s": 1.0})
    result = sequence(made, ("propagate", {"stop_condition": "event", "spacecraft": "sat-1", "event_kind": event, **values}))
    stop = series(result, "sat-1.position_N")[0][-1]
    agrees("ORB-10", f"stop time, {name.replace('_', ' ')}", abs(stop - theirs - 0.5), 0.55, "s")


@pytest.mark.parametrize("name", ECLIPSES)
def test_eclipses_agree_with_gmat(name):
    """ORB-11: the start and the end of each eclipse. GMAT has the Earth as an ellipsoid and the app as a sphere
    of its largest radius, so its eclipses in a low orbit are up to 6 s longer at each end (the same test against
    Orekit with a sphere is in test_external_orbit_tools.py)."""
    from spacemissionstudio.engine.events import ECLIPSE, extract_events

    case = ECLIPSES[name]
    theirs = np.array([row[1:] for row in reference("gmat_eclipses")["results"][name]])
    whole = [[theirs[0][0], theirs[0][1]]]
    for start, end in theirs[1:]:  # the umbra and the penumbra of one eclipse follow each other
        if start - whole[-1][1] < 60.0:
            whole[-1][1] = end
        else:
            whole.append([start, end])
    step = 5.0 if name == "geo" else 1.0
    made = point_mass(case, **{"sim_settings.duration_days": case["hours"] / 24.0, "sat.enable_srp": True, "gravity.third_body_perturbers": ["sun"],
                               "sat.srp_area_m2": 1e-9, "sim_settings.dynamics_task_rate_s": step})
    ours = [(event.start_s, event.end_s) for event in extract_events(fly(made)) if event.kind == ECLIPSE]
    agrees("ORB-11", f"start and end of eclipses, {name}, GMAT's Earth an ellipsoid",
           worst(np.ravel(ours), np.ravel(whole)), 10.0, "s")


def test_classical_elements_agree_with_gmat():
    """ORB-12: a state given as classical elements, with the true and the mean anomaly."""
    from spacemissionstudio.engine.orbit_conversion import to_classical
    from spacemissionstudio.schema.scenario import OrbitIC

    shapes, angles = [], []
    for (r_km, v_km_s), theirs in zip(STATES, reference("gmat_elements")["results"]["osculating"]):
        state = OrbitIC(type="cartesian", position_km=list(r_km), velocity_km_s=list(v_km_s))
        ours = [to_classical(state, anomaly_type=kind) for kind in ("true", "mean")]
        shapes.append([ours[0].semi_major_axis_km / theirs[0] - 1.0, ours[0].eccentricity - theirs[1]])
        angles.append([a - b for a, b in zip((ours[0].inclination_deg, ours[0].raan_deg, ours[0].arg_periapsis_deg,
                                              ours[0].true_anomaly_deg, ours[1].mean_anomaly_deg), theirs[2:])])
    agrees("ORB-12", "semi-major axis (relative) and eccentricity", np.abs(shapes).max(), 1e-7, "-")
    turned = (np.array(angles) + 180.0) % 360.0 - 180.0
    agrees("ORB-12", "angles of the classical elements", np.abs(turned).max(), 1e-3, "deg")


def test_mean_elements_agree_with_gmat():
    """ORB-13: the first-order mean elements (Brouwer and Lyddane's theory with J2) of the same states. The
    tolerance is about 1 % of the largest correction (78 km at the perigee of a very elliptical orbit): the two
    programs differ in the terms of the second order."""
    from Basilisk.utilities import orbitalMotion, simIncludeGravBody

    from spacemissionstudio.engine.mean_elements import cl_mean_osc_map

    axis, perigee, plane = [], [], []
    earth = simIncludeGravBody.gravBodyFactory().createEarth()
    for (r_km, v_km_s), theirs in zip(STATES, reference("gmat_elements")["results"]["brouwer_mean_short"]):
        state = orbitalMotion.rv2elem(earth.mu, np.array(r_km) * 1e3, np.array(v_km_s) * 1e3)
        mean = orbitalMotion.ClassicElements()
        cl_mean_osc_map(earth.radEquator, 1.0826e-3, state, mean, -1)
        axis.append(mean.a / 1e3 - theirs[0])
        perigee.append(mean.a * (1.0 - mean.e) / 1e3 - theirs[0] * (1.0 - theirs[1]))
        plane.append([np.degrees(mean.i) - theirs[2], (np.degrees(mean.Omega) - theirs[3] + 180.0) % 360.0 - 180.0])
    agrees("ORB-13", "mean semi-major axis", np.abs(axis).max(), 1.0, "km")
    agrees("ORB-13", "mean perigee height", np.abs(perigee).max(), 1.0, "km")
    agrees("ORB-13", "mean inclination and node", np.abs(plane).max(), 3e-3, "deg")
