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
"""The attitude motion, its moving parts, control, sensors and guidance
against established programs (docs/validation.md)."""

import math

import numpy as np
import pytest
from external_cases import CONTROL, CONTROLLED, MOVING_PARTS, TUMBLE
from external_check import agrees, at, cartesian, fly, reference, scenario, series

pytest.importorskip("Basilisk")


def rotation(quaternion) -> np.ndarray:
    """The rotation matrix of a unit quaternion (x, y, z, w)."""
    x, y, z, w = np.asarray(quaternion, dtype=float) / np.linalg.norm(quaternion)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def from_mrp(sigma) -> np.ndarray:
    """The rotation matrix, body to inertial, of the app's modified Rodrigues parameters."""
    s = np.asarray(sigma, dtype=float)
    n2 = float(s @ s)
    return rotation([*(2.0 * s), 1.0 - n2])


def turn_deg(first, second) -> float:
    """The angle [deg] of the rotation between two attitudes."""
    difference = first.T @ second
    size = np.linalg.norm([difference[2, 1] - difference[1, 2], difference[0, 2] - difference[2, 0],
                           difference[1, 0] - difference[0, 1]])
    return math.degrees(math.atan2(size, np.trace(difference) - 1.0))


def worst_turn(result, times, quaternions, name="sat-1") -> float:
    """The largest angle [deg] between the attitude of a run and the reference's. The attitude is taken at the
    recorded times: an interpolation of its parameters would cross their jump at 180 degrees."""
    when, sigma = series(result, f"{name}.attitude_sigma_BN")
    return max(turn_deg(from_mrp(sigma[np.argmin(np.abs(when - t))]), rotation(q))
               for t, q in zip(times, quaternions, strict=True))


PARTS = {"panel": ("SolarArrayConfig", "solar_arrays"), "slosh": ("SloshConfig", "slosh"),
         "hinged": ("HingedSegmentConfig", "hinged_segments"), "sliding": ("SlidingSegmentConfig", "sliding_segments")}
#: [deg] The part's motor follows its plan once in a step of 0.1 s in the app and always in the reference, and the
#: latch closes at the end of a step.
TURN_TOLERANCE = {"rigid": 1e-4, "flexible_panel": 1e-3, "slosh_spring": 1e-3, "slosh_pendulum": 1e-3, "arm": 0.1,
                  "boom": 0.1, "spring_latch": 0.3}

STEP_S = {"spring_latch": 0.02}  # [s] the release and the latch act at the start of a step


@pytest.mark.parametrize("name", MOVING_PARTS)
def test_the_tumble_of_a_spacecraft_with_a_moving_part(name):
    """ATT-01 (rigid) to ATT-07: the attitude and the joints of a tumbling spacecraft are Pinocchio's."""
    from spacemissionstudio.schema import arms, scenario as names

    case, rows = MOVING_PARTS[name], np.array(reference("pinocchio_moving_parts")["results"][name])
    parts = [{k: [list(m) for m in v] if k == "moves" else list(v) if isinstance(v, tuple) else v
              for k, v in part.items()} for part in case["parts"]]
    made = scenario(**{
        "epoch_utc": TUMBLE["epoch_utc"], **cartesian(TUMBLE["r_km"], TUMBLE["v_km_s"]), "simulation_mode": "full_attitude",
        "sim_settings.duration_days": TUMBLE["seconds"] / 86400.0, "sim_settings.dynamics_task_rate_s": STEP_S.get(name, TUMBLE["step_s"]),
        "sat.dry_mass_kg": TUMBLE["hub_mass_kg"] + sum(p["mass_kg"] for p in parts),
        "sat.inertia_kg_m2": list(TUMBLE["hub_inertia_kg_m2"]), "sat.sigma_bn_init": list(TUMBLE["sigma0"]),
        "sat.center_of_mass_b_m": list(TUMBLE["hub_center_of_mass_b_m"]),
        "sat.omega_bn_b_init_rad_s": list(TUMBLE["omega0_rad_s"])})
    if parts:
        kind, where = PARTS[case["kind"]]
        make = getattr(names, kind, None) or getattr(arms, kind)
        setattr(made.spacecraft[0], where, [make(**part) for part in parts])
    made.validate()
    result = fly(made)
    agrees(f"ATT {name}", "attitude", worst_turn(result, rows[:, 0], rows[:, 1:5]), TURN_TOLERANCE[name], "deg")
    when, rate = series(result, "sat-1.body_rate_omega_BN_B")
    off = np.degrees(np.max(np.abs(at(when, rate, rows[:, 0]) - rows[:, 5:8])))
    agrees(f"ATT {name}", "body rate", off, 0.2 * TURN_TOLERANCE[name], "deg/s")


def controlled(case):
    """The run of a case of CONTROLLED: the turn to a fixed attitude with wheels or control moment gyros."""
    from spacemissionstudio.schema.scenario import ActuatorConfig

    setting = {**CONTROL, **case}
    made = scenario(**{
        "epoch_utc": TUMBLE["epoch_utc"], **cartesian(TUMBLE["r_km"], TUMBLE["v_km_s"]), "simulation_mode": "full_attitude",
        "sim_settings.duration_days": setting["seconds"] / 86400.0, "sim_settings.dynamics_task_rate_s": setting["step_s"],
        "sat.dry_mass_kg": setting["mass_kg"], "sat.inertia_kg_m2": list(setting["inertia_kg_m2"]),
        "sat.sigma_bn_init": list(setting["sigma0"]), "sat.omega_bn_b_init_rad_s": list(setting["omega0_rad_s"]),
        "sat.fsw_mode": "inertial3D", "sat.fsw_params": {"sigma_R0N": list(setting["target_sigma"])},
        "sat.control_params": {key: setting[key] for key in ("K", "P", "Ki", "integral_limit") if key in setting}})
    made.spacecraft[0].actuators = [
        ActuatorConfig("reaction_wheel", f"w{n}", {
            "gsHat_B": list(w["axis"]), "rw_type": "custom", "Omega_max": 20000.0, "u_max": w["most_torque"],
            "Js": w["inertia"], "Omega": w["speed_rpm"]}) for n, w in enumerate(case.get("wheels", []))] + [
        ActuatorConfig("control_moment_gyro", f"c{n}", {
            "gimbal_axis_b": list(c["gimbal"]), "spin_axis_b": list(c["spin"]), "wheel_inertia_kg_m2": c["wheel_inertia"],
            "gimbal_inertia_kg_m2": c["gimbal_inertia"], "wheel_speed_rpm": c["speed_rpm"]})
        for n, c in enumerate(case.get("cmgs", []))]
    made.validate()
    return fly(made)


@pytest.mark.parametrize("name", CONTROLLED)
def test_a_turn_with_wheels_or_control_moment_gyros(name):
    """ATT-08 to ATT-11: the attitude, the wheels' speeds and the gimbals' angles of a controlled turn.
    With gyros the difference falls in proportion to the step (0.34 deg at 0.05 s, 0.07 deg at 0.01 s): Basilisk's
    steering reads the gimbals' angles of the step before."""
    rows = np.array(reference("pinocchio_control")["results"][name])
    result = controlled(CONTROLLED[name])
    agrees(f"ATT {name}", "attitude", worst_turn(result, rows[:, 0], rows[:, 1:5]),
           0.1 if name == "cmg" else 0.01, "deg")
    if "wheels" in CONTROLLED[name]:
        when, speeds = series(result, "sat-1.rw_speeds")
        agrees(f"ATT {name}", "speeds of the wheels", np.max(np.abs(at(when, speeds, rows[:, 0]) - rows[:, 8:12])), 0.1, "rad/s")
        return
    when, angles = series(result, "sat-1.cmg_gimbal_angles")
    off = np.max(np.abs(at(when, angles, rows[:, 0]) - np.degrees(rows[:, 8:12])))
    agrees(f"ATT {name}", "angles of the gimbals", off, 0.3, "deg")
