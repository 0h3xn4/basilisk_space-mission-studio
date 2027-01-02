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
"""References from Tudat (BSD-3-Clause, TU Delft): the turning of a body in
the gravity gradient, and Lambert transfers with whole turns.

    python tudat_refs.py [--only gradient lambert]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import reference_file
import tudatpy
from tudatpy.astro import element_conversion, two_body_dynamics
from tudatpy.dynamics import environment_setup, propagation_setup, simulator

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "validation"))
import external_cases as cases  # noqa: E402

PROGRAM, MADE_WITH = f"Tudat (tudatpy) {tudatpy.__version__}", "tudat_refs.py"
GM_EARTH = 3.986004360e14  # [m^3/s^2] the app's


def gradient() -> None:
    """ATT-12 and ATT-13: Euler's equations with the torque of the field's second degree, in a fixed orbit."""
    case, results = cases.GRADIENT, {}
    inertia = np.array(case["inertia_kg_m2"]).reshape(3, 3)
    start = np.concatenate([np.array(case["r_km"]), case["v_km_s"]]) * 1e3
    for name, (sigma, omega) in case["cases"].items():
        bodies = environment_setup.create_system_of_bodies(environment_setup.BodyListSettings("SSB", "J2000"))
        bodies.create_empty_body("Earth")
        bodies.create_empty_body("Sat")
        bodies.get("Earth").ephemeris = environment_setup.ephemeris.create_ephemeris(
            environment_setup.ephemeris.constant(np.zeros(6), "SSB", "J2000"), "Earth")
        environment_setup.add_gravity_field_model(bodies, "Earth", environment_setup.gravity_field.central(GM_EARTH))
        elements = element_conversion.cartesian_to_keplerian(start, GM_EARTH)
        bodies.get("Sat").ephemeris = environment_setup.ephemeris.create_ephemeris(
            environment_setup.ephemeris.keplerian(elements, 0.0, GM_EARTH, "Earth", "J2000"), "Sat")
        environment_setup.add_rigid_body_properties(
            bodies, "Sat", environment_setup.rigid_body.constant_rigid_body_properties(case["mass_kg"], np.zeros(3), inertia))
        torques = propagation_setup.create_torque_models(
            bodies, {"Sat": {"Earth": [propagation_setup.torque.second_degree_gravitational()]}}, ["Sat"])
        n2 = sum(x * x for x in sigma)
        quaternion = np.array([1.0 - n2, *(2.0 * x for x in sigma)]) / (1.0 + n2)  # body to inertial, scalar first
        integrator = propagation_setup.integrator.runge_kutta_fixed_step(
            2.0, propagation_setup.integrator.CoefficientSets.rkf_78)
        settings = propagation_setup.propagator.rotational(
            torques, ["Sat"], np.concatenate([quaternion, omega]), 0.0, integrator,
            propagation_setup.propagator.time_termination(case["seconds"]))
        history = simulator.create_dynamics_simulator(bodies, settings).state_history
        rows = [[t, *(float(x) for x in (*state[1:4], state[0], *state[4:7]))] for t, state in sorted(history.items())
                if abs(t / case["output_s"] - round(t / case["output_s"])) < 1e-9 and t <= case["seconds"]]
        results[name] = rows
    reference_file.write("tudat_gradient", PROGRAM, MADE_WITH, {**case, "gm_m3_s2": GM_EARTH}, results,
                         "rows: time [s], quaternion body to inertial (x, y, z, w), body rate [rad/s]")


def lambert() -> None:
    """ORB-24: both solutions of each transfer with whole turns."""
    results = {}
    for name, (r1, _v1, r2, seconds, turns) in cases.LAMBERT.items():
        if not turns:
            continue
        results[name] = {}
        for branch in (False, True):
            law = two_body_dynamics.MultiRevolutionLambertTargeterIzzo(
                np.array(r1) * 1e3, np.array(r2) * 1e3, seconds, GM_EARTH, turns, branch, False)
            results[name]["right" if branch else "left"] = law.get_velocity_vectors()
    reference_file.write("tudat_lambert", PROGRAM, MADE_WITH, {"cases": cases.LAMBERT, "gm_m3_s2": GM_EARTH},
                         {k: {b: [list(map(float, v)) for v in pair] for b, pair in both.items()}
                          for k, both in results.items()}, "departure and arrival velocity [m/s]")


def standard() -> None:
    """ENV-07: the US Standard Atmosphere 1976 as Tudat computes it."""
    from tudatpy.dynamics.environment_setup import atmosphere

    bodies = environment_setup.BodyListSettings("SSB", "J2000")
    bodies.add_empty_settings("Earth")
    bodies.get("Earth").atmosphere_settings = atmosphere.us76()
    air = environment_setup.create_system_of_bodies(bodies).get("Earth").atmosphere_model
    reference_file.write("tudat_us76", PROGRAM, MADE_WITH, cases.STANDARD_KM,
                         [float(air.get_density(height * 1e3, 0.0, 0.0, 0.0)) for height in cases.STANDARD_KM],
                         "density [kg/m3]")


def falls() -> None:
    """REE-01: a part that falls from a circular orbit at 78 km through the US Standard Atmosphere 1976, its drag
    coefficient 1 on a quarter of its surface; the heat is the formula of Sutton and Graves along Tudat's path."""
    radius, results = 6378136.6, {}
    for name, (mass, surface) in cases.FALLS.items():
        listed = environment_setup.BodyListSettings("SSB", "J2000")
        listed.add_empty_settings("Earth")
        earth = listed.get("Earth")
        earth.atmosphere_settings = environment_setup.atmosphere.us76()
        earth.shape_settings = environment_setup.shape.spherical(radius)
        earth.gravity_field_settings = environment_setup.gravity_field.central(GM_EARTH)
        earth.ephemeris_settings = environment_setup.ephemeris.constant(np.zeros(6), "SSB", "J2000")
        earth.rotation_model_settings = environment_setup.rotation_model.simple("J2000", "fixed", np.eye(3), 0.0, 0.0)
        listed.add_empty_settings("Part")
        listed.get("Part").constant_mass = mass
        listed.get("Part").aerodynamic_coefficient_settings = environment_setup.aerodynamic_coefficients.constant(
            surface / 4.0, [1.0, 0.0, 0.0])
        bodies = environment_setup.create_system_of_bodies(listed)
        pulls = propagation_setup.create_acceleration_models(bodies, {"Part": {"Earth": [
            propagation_setup.acceleration.point_mass_gravity(), propagation_setup.acceleration.aerodynamic()]}},
            ["Part"], ["Earth"])
        saved = propagation_setup.dependent_variable
        height = radius + 78e3
        path = simulator.create_dynamics_simulator(bodies, propagation_setup.propagator.translational(
            ["Earth"], pulls, ["Part"], np.array([height, 0.0, 0.0, 0.0, np.sqrt(GM_EARTH / height), 0.0]), 0.0,
            propagation_setup.integrator.runge_kutta_fixed_step(0.05, propagation_setup.integrator.CoefficientSets.rk_4),
            propagation_setup.propagator.hybrid_termination([
                propagation_setup.propagator.dependent_variable_termination(saved.altitude("Part", "Earth"), 0.0, True),
                propagation_setup.propagator.time_termination(5000.0)], True),
            output_variables=[saved.altitude("Part", "Earth"), saved.airspeed("Part", "Earth"),
                              saved.density("Part", "Earth")]))
        history = path.dependent_variable_history
        times = np.array(sorted(history))
        rows = np.array([history[t] for t in times])
        nose = np.sqrt(surface / 4.0 / np.pi)
        heat = 0.1113 / (2.0 * np.sqrt(101325.0)) * np.sqrt(rows[:, 2] / nose) * rows[:, 1] ** 3 * surface / 4.0
        half = int(np.argmax(rows[:, 1] < rows[0, 1] / 2.0))
        results[name] = {"seconds": float(times[-1]), "impact_m_s": float(rows[-1, 1]), "half_speed_m": float(rows[half, 0]),
                         "heat_j": float(np.trapezoid(heat, times))}
    reference_file.write("tudat_falls", PROGRAM, MADE_WITH, cases.FALLS, results, "time to the ground [s], speed there, "
                         "height at which half of the speed is left, heat that the part absorbs [J]")


JOBS = {"falls": falls, "standard": standard, "gradient": gradient, "lambert": lambert}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", nargs="+", choices=sorted(JOBS), default=sorted(JOBS))
    for name in parser.parse_args().only:
        JOBS[name]()


if __name__ == "__main__":
    main()
