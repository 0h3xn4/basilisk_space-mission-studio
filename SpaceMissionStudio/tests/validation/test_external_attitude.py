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
from external_cases import (BIAS, CONTROL, CONTROLLED, DETUMBLE, FACES, GRADIENT, GUIDANCE, MOVING_PARTS, SPIN,
                            TUMBLE, TWO_BOOMS)
from external_check import agrees, at, change, cartesian, fly, reference, scenario, series

pytest.importorskip("Basilisk")


def numbered(name: str) -> str:
    """The case of a spacecraft with moving parts (ATT-01 to ATT-07) or with wheels or gyros (ATT-08 to ATT-11)."""
    return f"ATT-{[*MOVING_PARTS, *CONTROLLED].index(name) + 1:02d} {name.replace('_', ' ')}"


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
    tumble(numbered(name), MOVING_PARTS[name], reference("pinocchio_moving_parts")["results"][name], TURN_TOLERANCE[name],
           STEP_S.get(name, TUMBLE["step_s"]))


def test_the_tumble_of_a_spacecraft_with_two_booms():
    """ATT-21: a boom with a motor and a boom with a spring and a latch, both on the body."""
    tumble("ATT-21 two booms", TWO_BOOMS, reference("pinocchio_two_booms")["results"], 0.1, 0.02)


def tumble(where, case, rows, tolerance, step_s):
    from spacemissionstudio.schema import arms, scenario as names

    rows = np.array(rows)
    parts = [{k: [list(m) for m in v] if k == "moves" else list(v) if isinstance(v, tuple) else v
              for k, v in part.items()} for part in case["parts"]]
    made = scenario(**{
        "epoch_utc": TUMBLE["epoch_utc"], **cartesian(TUMBLE["r_km"], TUMBLE["v_km_s"]), "simulation_mode": "full_attitude",
        "sim_settings.duration_days": TUMBLE["seconds"] / 86400.0, "sim_settings.dynamics_task_rate_s": step_s,
        "sat.dry_mass_kg": TUMBLE["hub_mass_kg"] + sum(p["mass_kg"] for p in parts),
        "sat.inertia_kg_m2": list(TUMBLE["hub_inertia_kg_m2"]), "sat.sigma_bn_init": list(TUMBLE["sigma0"]),
        "sat.center_of_mass_b_m": list(TUMBLE["hub_center_of_mass_b_m"]),
        "sat.omega_bn_b_init_rad_s": list(TUMBLE["omega0_rad_s"])})
    if parts:
        kind, section = PARTS[case["kind"]]
        make = getattr(names, kind, None) or getattr(arms, kind)
        setattr(made.spacecraft[0], section, [make(**part) for part in parts])
    made.validate()
    result = fly(made)
    agrees(where, "attitude", worst_turn(result, rows[:, 0], rows[:, 1:5]), tolerance, "deg")
    when, rate = series(result, "sat-1.body_rate_omega_BN_B")
    off = np.degrees(np.max(np.abs(at(when, rate, rows[:, 0]) - rows[:, 5:8])))
    agrees(where, "body rate", off, 0.2 * tolerance, "deg/s")


def controlled(case):
    """A case of CONTROLLED: the turn to a fixed attitude with wheels or control moment gyros."""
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
    return made


@pytest.mark.parametrize("name", CONTROLLED)
def test_a_turn_with_wheels_or_control_moment_gyros(name):
    """ATT-08 to ATT-11: the attitude, the wheels' speeds and the gimbals' angles of a controlled turn.
    With gyros the difference falls in proportion to the step (0.34 deg at 0.05 s, 0.07 deg at 0.01 s): Basilisk's
    steering reads the gimbals' angles of the step before."""
    rows = np.array(reference("pinocchio_control")["results"][name])
    result = fly(controlled(CONTROLLED[name]))
    agrees(numbered(name), "attitude", worst_turn(result, rows[:, 0], rows[:, 1:5]),
           0.1 if name == "cmg" else 0.01, "deg")
    if "wheels" in CONTROLLED[name]:
        when, speeds = series(result, "sat-1.rw_speeds")
        agrees(numbered(name), "speeds of the wheels", np.max(np.abs(at(when, speeds, rows[:, 0]) - rows[:, 8:12])), 0.1, "rad/s")
        return
    when, angles = series(result, "sat-1.cmg_gimbal_angles")
    off = np.max(np.abs(at(when, angles, rows[:, 0]) - np.degrees(rows[:, 8:12])))
    agrees(numbered(name), "angles of the gimbals", off, 0.3, "deg")


def attitude_scenario(case, seconds=None, **changes):
    """The orbit, the mass and the inertia of ``case`` with the attitude dynamics on."""
    made = scenario(**{
        "epoch_utc": case["epoch_utc"], **cartesian(case["r_km"], case["v_km_s"]), "simulation_mode": "full_attitude",
        "sim_settings.duration_days": (seconds or case["seconds"]) / 86400.0, "sat.dry_mass_kg": case["mass_kg"],
        "sim_settings.dynamics_task_rate_s": case["step_s"], "sat.inertia_kg_m2": list(case["inertia_kg_m2"])})
    change(made, changes)
    return made


@pytest.mark.parametrize("name", GRADIENT["cases"])
def test_the_gravity_gradient_turns_a_spacecraft_as_in_tudat(name):
    """ATT-12 and ATT-13: a swing that the gradient holds, and a tumble, for two orbits."""
    sigma, omega = GRADIENT["cases"][name]
    result = fly(attitude_scenario(GRADIENT, **{"sat.enable_gravity_gradient": True, "sat.sigma_bn_init": list(sigma),
                                                "sat.omega_bn_b_init_rad_s": list(omega)}))
    rows = np.array(reference("tudat_gradient")["results"][name])
    agrees(f"ATT-{12 if name == 'swing' else 13} gradient {name}", "attitude", worst_turn(result, rows[:, 0], rows[:, 1:5]), 0.05, "deg")


def test_the_spin_mode_turns_the_momentum_to_its_target():
    """ATT-14: the spin rate, the nutation and the turn of the momentum, with ideal torques."""
    case = {**TUMBLE, **SPIN}
    result = fly(attitude_scenario(case, **{
        "sat.sigma_bn_init": list(SPIN["sigma0"]), "sat.omega_bn_b_init_rad_s": list(SPIN["omega0_rad_s"]),
        "sat.fsw_mode": "spinStabilised", "sat.fsw_params": {
            "spin_axis_b": [0.0, 0.0, 1.0], "spin_rate_rpm": SPIN["spin_rate_rpm"], "spin_axis_target_n": list(SPIN["target_n"]),
            "precession_time_constant_s": SPIN["precession_s"], "nutation_time_constant_s": SPIN["nutation_s"],
            "spin_rate_time_constant_s": SPIN["spin_s"], "max_torque_nm": 0.0}}))
    rows = np.array(reference("pinocchio_modes")["results"]["spin"])
    agrees("ATT-14 spin", "attitude", worst_turn(result, rows[:, 0], rows[:, 1:5]), 0.01, "deg")


def test_the_momentum_bias_mode_holds_the_pitch_with_one_wheel():
    """ATT-15: a wheel against the orbit's normal; roll and yaw are stiff by its momentum."""
    from spacemissionstudio.schema.scenario import ActuatorConfig

    results = reference("pinocchio_modes")["results"]
    made = attitude_scenario(BIAS, **{
        "sat.sigma_bn_init": results["bias_start_sigma"], "sat.omega_bn_b_init_rad_s": results["bias_start_rate"],
        "sat.fsw_mode": "momentumBias", "sat.fsw_params": {"nadir_axis_b": [0.0, 0.0, 1.0],
                                                           "pitch_time_constant_s": BIAS["pitch_time_s"]}})
    made.spacecraft[0].actuators = [ActuatorConfig("reaction_wheel", "bias", {
        "gsHat_B": list(BIAS["wheel_axis"]), "rw_type": "custom", "Omega_max": 10000.0, "u_max": 1.0,
        "Js": BIAS["wheel_inertia"], "Omega": BIAS["wheel_speed_rpm"]})]
    result, rows = fly(made), np.array(results["bias"])
    agrees("ATT-15 momentum bias", "attitude", worst_turn(result, rows[:, 0], rows[:, 1:5]), 0.05, "deg")
    when, speed = series(result, "sat-1.rw_speeds")
    agrees("ATT-15 momentum bias", "speed of the wheel", np.max(np.abs(at(when, speed, rows[:, 0])[:, 0] - rows[:, 8])),
           0.1, "rad/s")


def test_the_detumble_with_torque_rods():
    """ATT-16: the B-dot law in the Earth's field, for one orbit. The body turns by many whole turns, so the size of
    the body's rate is compared."""
    from spacemissionstudio.schema.scenario import ActuatorConfig, DetumbleConfig

    made = attitude_scenario(DETUMBLE, **{
        "sat.omega_bn_b_init_rad_s": list(DETUMBLE["omega0_rad_s"]), "sat.fsw_mode": "inertial3D",
        "sat.detumble": DetumbleConfig(until_rate_deg_s=0.01, gain_n_m_s=DETUMBLE["gain"])})
    made.spacecraft[0].actuators = [ActuatorConfig("magnetic_torque_rod", f"m{k}", {
        "gtHat_B": [float(k == n) for n in range(3)], "max_dipole_a_m2": DETUMBLE["most_dipole_a_m2"]}) for k in range(3)] + [
        ActuatorConfig("reaction_wheel", f"w{k}", {"gsHat_B": [float(k == n) for n in range(3)], "rw_type": "custom",
                                                   "Omega_max": 6000.0, "u_max": 1e-3, "Js": 1e-5}) for k in range(3)]
    made.validate()
    result, rows = fly(made), np.array(reference("pinocchio_detumble")["results"]["rows"])
    when, rate = series(result, "sat-1.body_rate_omega_BN_B")
    ours, theirs = np.linalg.norm(at(when, rate, rows[:, 0]), axis=1), np.linalg.norm(rows[:, 5:8], axis=1)
    agrees("ATT-16 detumble", "size of the body's rate", np.degrees(np.max(np.abs(ours - theirs))), 0.05, "deg/s")


AXES = {"hillPoint": slice(1, 10), "velocityPoint": slice(10, 19)}


@pytest.mark.parametrize("name", ["hillPoint", "velocityPoint", "sun", "moon", "station"])
def test_the_pointing_modes_point_where_orekit_says(name, real_earth_orientation):
    """ATT-17: the orbit frames, the Sun, the Moon and a ground station, once the control has settled."""
    from spacemissionstudio.schema.scenario import GroundStationConfig

    rows = np.array(reference("orekit_guidance")["results"]["rows"])
    mode, settings = {"sun": ("sunSafePoint", {"sHatBdyCmd": [0.0, 0.0, 1.0]}),
                      "moon": ("locationPointing", {"pHat_B": [0.0, 0.0, 1.0], "target_body": "moon"}),
                      "station": ("locationPointing", {"pHat_B": [0.0, 0.0, 1.0], "target_ground_station": "berlin"}),
                      }.get(name, (name, {}))
    quick = name == "station"  # it turns fast at its highest point: a stiff control follows it
    case = {**GUIDANCE, "step_s": 0.1 if quick else 0.5, "mass_kg": 100.0, "inertia_kg_m2": (10.0, 0, 0, 0, 10.0, 0, 0, 0, 10.0)}
    made = attitude_scenario(case, **{"sat.fsw_mode": mode, "sat.fsw_params": settings,
                                      "sat.control_params": {"K": 100.0, "P": 50.0} if quick else {"K": 5.0, "P": 12.0}})
    made.gravity.third_body_perturbers = ["sun", "moon"]
    latitude, longitude, height = GUIDANCE["station"]
    made.ground_stations = [GroundStationConfig("berlin", latitude, longitude, altitude_m=height)]
    made.validate()
    result = fly(made)
    when, sigma = series(result, "sat-1.attitude_sigma_BN")
    off = []
    for row in rows:
        ours = from_mrp(sigma[np.argmin(np.abs(when - row[0]))])
        if name in AXES:
            r1, r2, r3 = row[AXES[name]].reshape(3, 3)
            theirs = np.column_stack([r1, r2, r3]) if name == "hillPoint" else np.column_stack([np.cross(r1, r3), r1, r3])
            off.append(turn_deg(ours, theirs))
        else:
            target = row[19:28].reshape(3, 3)[["sun", "moon", "station"].index(name)]
            off.append(math.degrees(math.atan2(np.linalg.norm(np.cross(ours[:, 2], target)), ours[:, 2] @ target)))
    agrees(f"ATT-17 pointing {name}", "direction", max(off), 0.05, "deg")


#: The force and the torques that are compared, by the names of their series.
PUSHES = {"srp_force": "force of the sunlight", "srp_torque": "torque of the sunlight", "aero_force": "force of the air",
          "aero_torque": "torque of the air", "magnetic_torque": "torque on the magnetic moment"}


def test_the_torques_of_the_air_the_sunlight_and_a_magnetic_moment(real_earth_orientation):
    """ATT-18 and ATT-19: the disturbance torques that a run records, for seven flat faces at a fixed attitude. The
    spacecraft is so heavy to turn that it keeps its attitude. Drag is compared per density (ENV-01 compares that)."""
    from spacemissionstudio.schema.model import ModelAnalysesConfig
    from spacemissionstudio.schema.scenario import FacetConfig

    rows = np.array(reference("orekit_faces")["results"]["rows"])
    case = {**FACES, "step_s": 10.0, "inertia_kg_m2": (1e9, 0, 0, 0, 1e9, 0, 0, 0, 1e9)}
    made = attitude_scenario(case, **{
        "sat.sigma_bn_init": list(FACES["sigma"]), "sat.enable_drag": True, "sat.enable_srp": True,
        "sat.center_of_mass_b_m": list(FACES["center_of_mass_b_m"]), "gravity.third_body_perturbers": ["sun"],
        "sat.facets": [FacetConfig(f"f{k}", face["area_m2"], list(face["normal_b"]), list(face["location_b"]),
                                   face["drag_coeff"], face["specular_coeff"], face["diffuse_coeff"])
                       for k, face in enumerate(FACES["faces"])],
        "sat.model_analyses": ModelAnalysesConfig(disturbance_torques=True,
                                                  residual_dipole_a_m2=list(FACES["dipole_a_m2"]))})
    made.validate()
    result = fly(made)
    when, light = series(result, "sat-1.eclipse.illumination_factor")
    lit = np.interp(rows[1:, 0], when, light[:, 0]) == 1.0
    assert lit.sum() >= 6
    for k, name in enumerate(PUSHES):
        when, ours = series(result, f"sat-1.disturbance.{name}")
        ours, theirs = at(when, ours, rows[1:, 0]), rows[1:, 1 + 3 * k:4 + 3 * k]
        if name.startswith("aero"):  # the density of the run, from the force
            ours = ours / np.sum(ours * theirs, axis=1, keepdims=True) * np.sum(theirs ** 2, axis=1, keepdims=True)
        if name.startswith("srp"):
            ours, theirs = ours[lit], theirs[lit]
        off = np.linalg.norm(ours - theirs, axis=1) / np.linalg.norm(theirs, axis=1)
        agrees("ATT-19 magnetic moment" if "magnetic" in name else "ATT-18 faces", f"{PUSHES[name]} (relative)", np.max(off),
               0.01, "-")
