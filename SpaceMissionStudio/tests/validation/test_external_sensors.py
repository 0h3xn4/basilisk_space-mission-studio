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

import math

import numpy as np
import pytest
from external_cases import FACES, GUIDANCE, NOISE
from external_check import agrees, at, fly, reference, series, worst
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


def normal(case: str, samples, spread: float) -> None:
    """Each column is a normal noise of zero mean and this spread, by R's limits."""
    limits = reference("r_noise")["results"]
    for column in np.asarray(samples)[:NOISE["samples"]].T:
        assert len(column) == NOISE["samples"]
        ratio = float(np.std(column, ddof=1)) / spread
        agrees(case, "spread of the noise over its setting, less 1", abs(ratio - 1.0), limits["spread"][1] - 1.0, "-")
        agrees(case, "mean of the noise in units of its spread", abs(float(np.mean(column))) / spread,
               ratio * limits["mean"][0], "-")
        below = [int(np.sum(column < q * spread)) for q in limits["quantiles"]]
        outside = [max(low - n, n - high, 0) for n, low, high in zip(below, limits["fewest"], limits["most"], strict=True)]
        agrees(case, "samples outside the limits at the deciles", max(outside), 0, "samples")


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
