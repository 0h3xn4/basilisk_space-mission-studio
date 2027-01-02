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
"""The sensors: their readings against Orekit's directions and forces, and
their noise against the limits of R's distributions (docs/validation.md)."""

import functools
import math

import numpy as np
import pytest
from external_cases import FACES, GUIDANCE, SWEEP, WALK
from external_check import agrees, at, below, fly, normal, reference, series, worst
from test_external_attitude import attitude_scenario, from_mrp

pytest.importorskip("Basilisk")
STILL = {"step_s": 1.0, "mass_kg": 100.0, "inertia_kg_m2": (1e9, 0, 0, 0, 1e9, 0, 0, 0, 1e9)}


def with_sensors(case, sensors, **changes):
    from spacemissionstudio.schema.scenario import SensorConfig

    made = attitude_scenario({**case, **STILL}, **{"gravity.third_body_perturbers": ["sun"], **changes})
    made.spacecraft[0].sensors = [SensorConfig(kind, name, params) for kind, name, params in sensors]
    made.validate()
    return fly(made)


def test_the_sun_sensors_read_the_angles_to_orekits_sun():
    """SEN-02 and SEN-03: a coarse sensor reads the cosine of the angle to the Sun inside its field of view, times the
    strength of the sunlight over that at 1 au. A fine sensor reads two angles, rounded to its smallest step."""
    sigma, rows = (0.2, -0.3, 0.1), np.array(reference("orekit_guidance")["results"]["rows"])
    sun_b = rows[:, 19:22] @ from_mrp(sigma)  # the body's axes
    towards = sun_b[0] / np.linalg.norm(sun_b[0])
    tilted = towards + 0.4 * np.cross(towards, [0.0, 0.0, 1.0])
    tilted /= np.linalg.norm(tilted)
    first = np.cross(tilted, [0.0, 1.0, 0.0])
    first /= np.linalg.norm(first)
    result = with_sensors(GUIDANCE, [
        ("coarse_sun_sensor", "css", {"nHat_B": tilted.tolist(), "fov_deg": 120.0}),
        ("coarse_sun_sensor", "away", {"nHat_B": (-tilted).tolist(), "fov_deg": 180.0}),
        ("fine_sun_sensor", "fss", {"nHat_B": tilted.tolist(), "x_axis_B": first.tolist(), "fov_deg": 120.0}),
        ("fine_sun_sensor", "steps", {"nHat_B": tilted.tolist(), "x_axis_B": first.tolist(), "fov_deg": 120.0,
                                      "lsb_arcsec": 360.0})], **{"sat.sigma_bn_init": list(sigma)})
    when, light = series(result, "sat-1.eclipse.illumination_factor")
    lit = np.interp(rows[:, 0], when, light[:, 0]) == 1.0
    times, sun_b = rows[lit, 0], sun_b[lit]
    assert len(times) >= 8
    cosine = sun_b @ tilted
    agrees("SEN-02 coarse sun sensor", "reading", worst(at(*series(result, "sat-1.sensor.css"), times)[:, 0],
                                                               cosine / rows[lit, 28] ** 2), 1e-4, "-")
    agrees("SEN-02 coarse sun sensor", "reading away from the Sun", np.max(np.abs(series(result, "sat-1.sensor.away")[1])),
           1e-12, "-")
    angles = np.degrees(np.column_stack([np.arctan2(sun_b @ first, cosine), np.arctan2(sun_b @ np.cross(tilted, first), cosine)]))
    agrees("SEN-03 fine sun sensor", "angles", worst(at(*series(result, "sat-1.sensor.fss"), times), angles), 0.01, "deg")
    agrees("SEN-03 fine sun sensor", "angles in steps of 0.1 deg",
           worst(at(*series(result, "sat-1.sensor.steps"), times), np.round(angles, 1)), 0.1001, "deg")


def test_an_accelerometer_reads_the_forces_of_the_air_and_the_sunlight():
    """SEN-04: the specific force on a spacecraft with flat faces, in sunlight without air."""
    from spacemissionstudio.schema.scenario import FacetConfig

    rows = np.array(reference("orekit_faces")["results"]["rows"])[1:]
    result = with_sensors(FACES, [("accelerometer", "acc", {}), ("imu", "imu", {"accel_bias_m_s2": [1e-6, 0.0, -2e-6]})], **{
        "sat.sigma_bn_init": list(FACES["sigma"]), "sat.enable_srp": True,
        "sat.center_of_mass_b_m": [0.0, 0.0, 0.0],
        "sat.facets": [FacetConfig(f"f{k}", face["area_m2"], list(face["normal_b"]), list(face["location_b"]),
                                   face["drag_coeff"], face["specular_coeff"], face["diffuse_coeff"])
                       for k, face in enumerate(FACES["faces"])]})
    when, light = series(result, "sat-1.eclipse.illumination_factor")
    lit = np.interp(rows[:, 0], when, light[:, 0]) == 1.0
    wanted = rows[lit, 1:4] / STILL["mass_kg"]
    for name, bias in (("acc", 0.0), ("imu", np.array([1e-6, 0.0, -2e-6]))):
        ours = at(*series(result, f"sat-1.sensor.{name}.accel"), rows[lit, 0]) - bias
        agrees("SEN-04 accelerometer", f"specific force, sensor {name}", worst(ours, wanted), 2e-10, "m/s^2")


def test_the_noise_of_the_sensors_is_normal_with_the_spread_that_was_set():
    """SEN-01 and SEN-05: the noise of each sensor, and GNSS fixes."""
    arcsec = math.radians(1.0 / 3600.0)
    result = with_sensors({**GUIDANCE, "seconds": 3100.0}, [
        ("star_tracker", "str", {"noise_arcsec": 10.0}),
        ("imu", "imu", {"gyro_noise_rad_s": 1e-4, "accel_noise_m_s2": 1e-3, "gyro_bias_rad_s": [1e-3, 0.0, -1e-3]}),
        ("magnetometer", "tam", {"noise_std_tesla": [1e-7, 2e-7, 3e-7]}), ("magnetometer", "clean", {}),
        ("coarse_sun_sensor", "css", {"nHat_B": [0.0, 0.0, 1.0], "fov_deg": 180.0, "noise_std": 0.01}),
        ("coarse_sun_sensor", "exact", {"nHat_B": [0.0, 0.0, 1.0], "fov_deg": 180.0}),
        ("gnss_receiver", "gnss", {"position_noise_m": 5.0, "velocity_noise_m_s": 0.05})])
    read = lambda name: series(result, f"sat-1.{name}")[1][1:]  # noqa: E731
    normal("SEN-01 star tracker", 2.0 * read("sensor.str")[:, 1:] / arcsec, 10.0)
    normal("SEN-01 gyro", read("sensor.imu.gyro") - [1e-3, 0.0, -1e-3], 1e-4)
    normal("SEN-01 accelerometer", read("sensor.imu.accel"), 1e-3)
    normal("SEN-01 magnetometer", (read("sensor.tam") - read("sensor.clean")) / [1.0, 2.0, 3.0], 1e-7)
    normal("SEN-05 GNSS position", read("sensor.gnss.position") - read("position_N"), 5.0)
    normal("SEN-05 GNSS velocity", read("sensor.gnss.velocity") - read("velocity_N"), 0.05)


@functools.cache
def sweep():
    """The run of a spacecraft that turns at a fixed rate, with two solar arrays on drives and three star trackers."""
    from spacemissionstudio.schema.model import ModelAnalysesConfig, MountConfig
    from spacemissionstudio.schema.scenario import SensorConfig, SolarArrayConfig

    made = attitude_scenario({**SWEEP, **STILL}, **{
        "gravity.third_body_perturbers": ["sun", "moon"], "sat.sigma_bn_init": list(SWEEP["sigma"]),
        "sat.omega_bn_b_init_rad_s": [math.radians(x) for x in SWEEP["omega_deg_s"]]})
    sat = made.spacecraft[0]
    sat.solar_arrays = [SolarArrayConfig(name=name, mass_kg=5.0, span_m=2.0, width_m=0.8, hinge_position_b=[0.0, 0.0, 0.0],
                                         first_mode_hz=0.5, damping_ratio=0.05,
                                         **{k: list(v) if isinstance(v, tuple) else v for k, v in given.items()})
                        for name, given in SWEEP["arrays"].items()]
    sat.sensors = [SensorConfig("star_tracker", name, {}, mount=MountConfig(
        **{k: list(v) if isinstance(v, tuple) else v for k, v in given.items()})) for name, given in SWEEP["trackers"].items()]
    sat.model_analyses = ModelAnalysesConfig(sensor_blinding=True)
    made.validate()
    return fly(made)


def turned(vector, axis, angle):
    """A vector turned about an axis by an angle [rad], by the right-hand rule."""
    c, s = math.cos(angle), math.sin(angle)
    vector, axis = np.array(vector), np.array(axis)
    return c * vector + s * np.cross(axis, vector) + (1.0 - c) * float(axis @ vector) * axis


def apart_deg(first, second) -> float:
    return math.degrees(math.atan2(float(np.linalg.norm(np.cross(first, second))), float(np.dot(first, second))))


def test_the_solar_arrays_follow_orekits_sun():
    """ATT-22: a drive with one axis has the normal of Orekit's panel that turns about its axis toward the Sun; a drive
    with two axes points at the Sun."""
    result, rows = sweep(), np.array(reference("orekit_sweep")["results"]["rows"])
    for name, theirs in (("one", rows[:, 1:4]), ("two", rows[:, 4:7])):
        given, off = SWEEP["arrays"][name], []
        angles = at(*series(result, f"sat-1.solar_array.{name}.drive_angle"), rows[:, 0])[:, 0]
        tips = at(*series(result, f"sat-1.solar_array.{name}.drive_elevation"), rows[:, 0])[:, 0] if name == "two" \
            else np.zeros(len(rows))
        axis, first = given["deploy_direction_b"], given["normal_b"]
        line = np.cross(axis, first)
        for angle, tip, wanted in zip(angles, tips, theirs, strict=True):
            off.append(apart_deg(turned(turned(first, line, tip), axis, angle), wanted))
        # The second axis has no feed-forward, so it stays behind the Sun while the body turns.
        agrees("ATT-22 solar array drives", f"direction of the array with {name} ax{'i' if name == 'one' else 'e'}s", max(off),
               0.01 if name == "one" else 0.5, "deg")


@pytest.mark.parametrize("body", ["sun", "earth", "moon"])
def test_the_star_trackers_are_blinded_when_orekit_sees_the_body_in_the_cone(body):
    """SEN-06: when the limb of the Sun (while it shines), the Earth with its air, and the Moon come into and leave the
    exclusion cones."""
    result, theirs = sweep(), reference("orekit_sweep")["results"]
    off = []
    for name in SWEEP["trackers"]:
        when, columns = series(result, f"sat-1.blinding.{name}")
        ours = columns[:, ["sun", "earth", "moon"].index(body)] > 0.5
        changes = when[1:][ours[1:] != ours[:-1]]
        wanted = [[a, b] for a, b in theirs["blinded"][name][body]]
        if body == "sun":  # not while the Earth hides it
            for dark, light in theirs["umbra"]:
                wanted = [piece for a, b in wanted for piece in ([a, min(b, dark)], [max(a, light), b]) if piece[0] < piece[1]]
        edges = [t for piece in wanted for t in piece if 0.0 < t < SWEEP["seconds"]]
        assert len(changes) == len(edges), f"{name}: {changes} and {edges}"
        off += [abs(a - b) for a, b in zip(changes, edges, strict=True)]
    step = float(when[1] - when[0])
    agrees("SEN-06 blinding of star trackers", f"when the {'Earth' if body == 'earth' else body.title()} starts and stops to blind them",
           max(off), step + 1.0, "s")


def test_the_navigation_errors_walk_as_in_r():
    """SEN-07: the errors on what the flight software is told. The body keeps its attitude with the Sun on its z axis,
    so a turn about that axis does not move the Sun's heading."""
    from spacemissionstudio.schema.scenario import NavigationErrorConfig

    count, apart, limits = int(reference("r_noise")["inputs"]["samples"]), WALK["apart"], reference("r_walk")["results"]
    sun = np.array(reference("orekit_guidance")["results"]["rows"][0][19:22])
    turn = np.cross([0.0, 0.0, 1.0], sun)
    sigma = turn / np.linalg.norm(turn) * math.tan(math.acos(sun[2]) / 4.0)
    steps = {k: v for k, v in WALK.items() if "_step_" in k and k != "bound_over_step"}
    bounds = {k.replace("_step_", "_bound_"): WALK["bound_over_step"] * v for k, v in steps.items()}
    made = attitude_scenario({**GUIDANCE, **STILL}, (count + 1) * apart, **{
        "gravity.third_body_perturbers": ["sun"], "sat.fsw_mode": "inertial3D",
        "sat.fsw_params": {"sigma_R0N": sigma.tolist()}, "sat.sigma_bn_init": sigma.tolist()})
    made.spacecraft[0].navigation_error = NavigationErrorConfig(**steps, **bounds, seed=7)
    made.validate()
    result = fly(made)
    for channel, name in (("attitude", "attitude_bound_deg"), ("rate", "rate_bound_deg_s"), ("sun_heading", "sun_bound_deg"),
                          ("position", "position_bound_m"), ("velocity", "velocity_bound_m_s")):
        when, errors = series(result, f"sat-1.navigation_error.{channel}")
        assert when[1] - when[0] == pytest.approx(1.0)  # every step
        below("SEN-07 navigation errors", errors[apart::apart, 0][:count] / bounds[name],
              limits["two" if channel == "sun_heading" else "three"])
