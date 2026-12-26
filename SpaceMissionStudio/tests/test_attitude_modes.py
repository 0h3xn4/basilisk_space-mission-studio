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

"""Schema 19 (42 review I42-09 and I42-11, decisions ATM-1 to ATM-8): the
spin-stabilised and momentum-bias attitude modes and control moment gyros.
The control laws and CMG geometry without Basilisk, the schema's refusals,
round trip and migration, and, with Basilisk, runs of template 32 flown
each way."""

import copy
import json
import math
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.engine import attitude_modes as am
from spacemissionstudio.engine import cmg
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.scenario import (ActuatorConfig, ScenarioValidationError, parse_scenario_text,
                                                scenario_text)

_TEMPLATES = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
_BETA = math.radians(54.73)  # [rad] the pyramid's gimbal tilt
_BIAS_WHEEL = {"gsHat_B": [0.0, 1.0, 0.0], "rw_type": "custom", "Omega_max": 6000.0, "u_max": 0.05, "Js": 9.56e-3,
               "Omega": 3000.0}


def _template(prefix):
    return load_scenario(next(_TEMPLATES.glob(f"{prefix}_*.json")))


def _pyramid(wheel_inertia=0.002, gimbal_inertia=0.002):
    """Four CMGs in a pyramid at 54.73 deg."""
    out = []
    for k in range(4):
        az = k * math.pi / 2.0
        out.append(ActuatorConfig("control_moment_gyro", f"cmg{k}", {
            "gimbal_axis_b": [math.cos(az) * math.sin(_BETA), math.sin(az) * math.sin(_BETA), math.cos(_BETA)],
            "spin_axis_b": [-math.sin(az), math.cos(az), 0.0], "wheel_inertia_kg_m2": wheel_inertia,
            "gimbal_inertia_kg_m2": gimbal_inertia, "wheel_speed_rpm": 6000.0}))
    return out


def _spinner():
    scenario = _template("32")
    sc = scenario.spacecraft[0]
    sc.fsw_mode, sc.actuators, sc.control_params = "spinStabilised", [], {}
    sc.fsw_params = {"spin_axis_b": [1.0, 0.0, 0.0], "spin_rate_rpm": 5.0, "spin_axis_target_n": [0.0, 0.0, 1.0],
                     "precession_time_constant_s": 300.0}
    sc.omega_bn_b_init_rad_s = [0.4, 0.02, 0.0]
    return scenario


def _momentum_bias(rods=True):
    scenario = _template("32")
    sc = scenario.spacecraft[0]
    sc.fsw_mode, sc.fsw_params = "momentumBias", {"nadir_axis_b": [0.0, 0.0, 1.0]}
    sc.actuators = [ActuatorConfig("reaction_wheel", "bias", dict(_BIAS_WHEEL))]
    if rods:
        sc.actuators += [ActuatorConfig("magnetic_torque_rod", f"m{axis}", {"gtHat_B": vector, "max_dipole_a_m2": 5.0})
                         for axis, vector in (("x", [1, 0, 0]), ("y", [0, 1, 0]), ("z", [0, 0, 1]))]
    sc.magnetic_momentum_management = sc.momentum_dumping = None
    return scenario


def _cmg_scenario(step_s=0.2):
    scenario = _template("32")
    sc = scenario.spacecraft[0]
    sc.fsw_mode, sc.fsw_params = "inertial3D", {"sigma_R0N": [0.0, 0.1, 0.0]}
    sc.actuators = _pyramid()
    sc.magnetic_momentum_management = sc.momentum_dumping = None
    scenario.sim_settings.dynamics_task_rate_s = step_s
    scenario.sim_settings.duration_days = 600.0 / 86400.0
    return scenario


# -- the control laws and the CMG geometry, without Basilisk ---------------------------------------------------


def test_the_spin_law_spins_up_damps_nutation_and_precesses_across_the_momentum():
    """The spin law's torque spins the body up to its rate, damps nutation and turns the momentum
    towards the target axis (ATM-2)."""
    inertia = np.diag([30.0, 10.0, 12.0])
    s = am.settings(am.SPIN_DEFAULTS, {})
    axis = [1.0, 0.0, 0.0]
    slow = am.spin_torque([0.1, 0.0, 0.0], inertia, axis, 0.5, None, s)
    assert slow[0] > 0.0 and abs(slow[1]) < 1e-12  # spins up about the spin axis only
    wobble = am.spin_torque([0.5, 0.02, 0.0], inertia, axis, 0.5, None, s)
    assert wobble[1] < 0.0  # damps the transverse rate
    turn = am.spin_torque([0.5, 0.0, 0.0], inertia, axis, 0.5, [0.0, 0.0, 1.0], s)
    assert turn[2] > 0.0 and abs(turn[0]) < 1e-12  # pushes the momentum toward the target, across it
    limited = am.spin_torque([0.0, 0.0, 0.0], inertia, axis, 50.0, None, {**s, "max_torque_nm": 0.1})
    assert math.isclose(float(np.linalg.norm(limited)), 0.1)


def test_the_momentum_bias_reference_is_nadir_with_the_wheel_on_the_negative_orbit_normal():
    """The momentum-bias reference points the nadir axis at the central body and the pitch axis
    along the negative orbit normal (ATM-3)."""
    r, v = np.array([7.0e6, 0.0, 0.0]), np.array([0.0, 7.5e3, 0.0])
    pitch, nadir = [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]
    c_ref = am.body_frame_dcm(pitch, nadir).T @ am.orbit_frame_dcm(r, v)
    assert np.allclose(c_ref @ (-r / np.linalg.norm(r)), nadir)  # nadir axis at the central body
    assert np.allclose(c_ref @ [0.0, 0.0, -1.0], pitch)  # pitch axis on the negative orbit normal
    _, theta, omega_br, _ = am.bias_errors(c_ref, c_ref @ [0.0, 0.0, 7.5e3 / 7.0e6], r, v, pitch, nadir)
    assert np.allclose(theta, 0.0) and np.allclose(omega_br, 0.0, atol=1e-12)


def test_the_pitch_loop_and_the_rods_push_the_body_back():
    """The pitch wheel loop and the roll/yaw rods each give a torque that turns the body back
    towards the reference."""
    inertia = np.diag([20.0, 15.0, 10.0])
    s = am.settings(am.BIAS_DEFAULTS, {})
    pitch = np.array([0.0, 1.0, 0.0])
    u = am.pitch_wheel_torque([0.0, 0.01, 0.0], [0.0, 0.0, 0.0], inertia, pitch, 1.0, s)
    assert u > 0.0  # the body gets -u about the pitch axis: back toward 0
    tilt = np.array([0.02, 0.0, 0.0])  # tilted about x: the momentum moved toward +z by tilt x pitch
    wanted = am.roll_yaw_torque(tilt, [0.0, 0.0, 0.0], inertia, pitch, 3.0, 0.0, s)
    assert wanted[2] < 0.0 and abs(wanted[1]) < 1e-12
    field = np.array([2e-5, 1e-5, -3e-5])  # [T]
    dipoles = am.rod_dipoles(wanted, field, [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [5.0, 5.0, 5.0])
    made = np.cross(dipoles, field)
    assert abs(float(made @ field)) < 1e-15  # magnetic torque is across the field
    assert float(made @ wanted) > 0.0
    big = am.rod_dipoles(wanted * 1e6, field, [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [5.0, 5.0, 5.0])
    assert math.isclose(float(np.max(np.abs(big))), 5.0)


def test_the_cmg_singularity_measure_and_largest_step():
    """The CMG singularity measure is large for a pyramid at rest and zero when every transverse
    axis lies in one plane, and the largest step is 0.5/omega."""
    params = [a.params for a in _pyramid()]
    assert cmg.singularity_measure(params, [0.0] * 4) > 0.5
    # Every transverse axis in one plane (all gimbals at the same skew-symmetric set): singular.
    flat = [{"gimbal_axis_b": [0, 0, 1], "spin_axis_b": [1, 0, 0], "wheel_inertia_kg_m2": 0.01,
             "gimbal_inertia_kg_m2": 0.01, "wheel_speed_rpm": 6000.0}] * 3
    assert abs(cmg.singularity_measure(flat, [0.0, 0.5, 1.0])) < 1e-12
    inertia = np.diag([100.0, 80.0, 60.0])
    h = 0.002 * 6000.0 * cmg.RPM
    expected = cmg.STEP_RADIANS / (h / math.sqrt((0.002 + 0.001) * 60.0))
    assert math.isclose(cmg.largest_step(params, inertia), expected)


# -- the schema --------------------------------------------------------------------------------------------


def test_the_new_modes_and_kind_round_trip_and_validate():
    """Scenarios with a spinner, a momentum-bias spacecraft and CMGs validate and come back
    unchanged from their saved text."""
    for scenario in (_spinner(), _momentum_bias(), _cmg_scenario()):
        scenario.validate()
        again = parse_scenario_text(scenario_text(scenario), "test")
        assert again.spacecraft[0].fsw_mode == scenario.spacecraft[0].fsw_mode
        assert [a.kind for a in again.spacecraft[0].actuators] == [a.kind for a in scenario.spacecraft[0].actuators]


@pytest.mark.parametrize("change, match", [
    (lambda sc: sc.actuators.append(ActuatorConfig("reaction_wheel", "rw", dict(_BIAS_WHEEL))), "drives thrusters"),
    (lambda sc: sc.fsw_params.update(spin_rate_rpm=1000.0), "spin_rate_rpm"),
    (lambda sc: sc.fsw_params.update(precession_time_constant_s=0.0), "precession_time_constant_s"),
])
def test_the_spin_mode_refuses(change, match):
    """The spin mode refuses each bad setting with a message that names it."""
    scenario = _spinner()
    change(scenario.spacecraft[0])
    with pytest.raises(ScenarioValidationError, match=match):
        scenario.validate()


@pytest.mark.parametrize("change, match", [
    (lambda sc: sc.actuators.append(ActuatorConfig("reaction_wheel", "rw2", dict(_BIAS_WHEEL))), "exactly one"),
    (lambda sc: sc.actuators[0].params.pop("Omega"), "bias speed"),
    (lambda sc: sc.fsw_params.update(nadir_axis_b=[0.0, 1.0, 0.0]), "right angles"),
])
def test_the_momentum_bias_mode_refuses(change, match):
    """The momentum-bias mode refuses each bad setting with a message that names it."""
    scenario = _momentum_bias()
    change(scenario.spacecraft[0])
    with pytest.raises(ScenarioValidationError, match=match):
        scenario.validate()


@pytest.mark.parametrize("change, match", [
    (lambda sc: sc.actuators.__delitem__(slice(1, None)), "at least in pairs"),
    (lambda sc: sc.actuators.append(ActuatorConfig("reaction_wheel", "rw", dict(_BIAS_WHEEL))), "only control"),
    (lambda sc: sc.actuators[0].params.update(spin_axis_b=sc.actuators[0].params["gimbal_axis_b"]), "right angles"),
    (lambda sc: sc.actuators[0].params.update(wheel_speed_rpm=0.0), "wheel_speed_rpm"),
])
def test_control_moment_gyros_refuse(change, match):
    """A control moment gyro refuses each bad parameter with a message that names it."""
    scenario = _cmg_scenario()
    change(scenario.spacecraft[0])
    with pytest.raises(ScenarioValidationError, match=match):
        scenario.validate()


def test_a_cmg_step_too_long_is_a_finding():
    """A dynamics step longer than the CMGs allow is a scenario finding, and a short step is not."""
    from spacemissionstudio.engine.scenario_checks import scenario_warnings

    def found(scenario):
        return [w for w in scenario_warnings(scenario) if getattr(w, "rule_id", "") == "attitude.cmg_step_too_large"]

    assert not found(_cmg_scenario(0.2))
    assert found(_cmg_scenario(1.0))


def test_the_step_to_18_only_sets_the_version():
    """The migration to schema 19 changes only the version number."""
    from spacemissionstudio.schema import migrations

    data = json.loads((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))
    data["schema_version"] = 18
    assert migrations.MIGRATIONS[18](copy.deepcopy(data)) == {**data, "schema_version": 19}


def test_the_catalog_cmgs_validate():
    """The device catalog has at least two control moment gyros, and each one validates as an
    actuator."""
    from spacemissionstudio.engine.device_catalog import catalog_entries_for_kind

    entries = catalog_entries_for_kind("control_moment_gyro")
    assert len(entries) >= 2
    for entry in entries:
        scenario = _cmg_scenario()
        scenario.spacecraft[0].actuators = [ActuatorConfig("control_moment_gyro", f"c{k}", dict(entry.params))
                                            for k in range(2)]
        scenario.validate()


def test_the_new_series_have_a_lineage():
    """Each series the new modes and CMGs record has a lineage entry naming its module."""
    from spacemissionstudio.engine.lineage import lineage_of

    scenario = _cmg_scenario()
    sc = scenario.spacecraft[0].name
    for name, producer in ((f"{sc}.spin.rate", "sms_module"), (f"{sc}.momentum_bias.roll_yaw_error", "sms_module"),
                           (f"{sc}.cmg_gimbal_angles", "basilisk_message"), (f"{sc}.cmg_singularity", "python_post")):
        found = lineage_of(name, scenario)
        assert found is not None and found.producer == producer, name


# -- runs (Basilisk) ------------------------------------------------------------------------------------------


def _run(scenario):
    pytest.importorskip("Basilisk")
    from spacemissionstudio.engine.series_names import expected_series_names
    from spacemissionstudio.engine.service import SimulationService

    scenario.validate()
    result = SimulationService(scenario).run()
    assert set(expected_series_names(scenario)) <= set(result.series)
    return result


def test_a_spinner_reaches_its_rate_and_turns_its_axis_to_the_target():
    """A run of the spinner reaches its spin rate and turns its spin axis to the target
    direction."""
    scenario = _spinner()
    result = _run(scenario)
    sc = scenario.spacecraft[0].name
    rate = result.series[f"{sc}.spin.rate"].data[:, 0]
    error = result.series[f"{sc}.spin.axis_error"].data[:, 0]
    assert rate[0] < 4.0 and abs(rate[-1] - 5.0) < 0.1  # [rpm]
    assert error[0] > 80.0 and error[-1] < 5.0  # [deg]


def test_a_momentum_bias_spacecraft_settles_on_nadir_and_holds_its_wheel():
    """A run of the momentum-bias spacecraft settles on nadir and holds its wheel's speed near the
    bias."""
    from Basilisk.utilities import RigidBodyKinematics as rbk

    from spacemissionstudio.engine.service import SimulationService

    scenario = _momentum_bias()
    sc = scenario.spacecraft[0]
    first = copy.deepcopy(scenario)  # the initial orbit, for an attitude 10 deg from the reference
    first.sim_settings.duration_days = 30.0 / 86400.0
    start = SimulationService(first).run()
    r0, v0 = start.series[f"{sc.name}.position_N"].data[0], start.series[f"{sc.name}.velocity_N"].data[0]
    c_ref = am.body_frame_dcm([0.0, 1.0, 0.0], [0.0, 0.0, 1.0]).T @ am.orbit_frame_dcm(r0, v0)
    sc.sigma_bn_init = list(rbk.C2MRP(rbk.PRV2C(np.radians([10.0, 0.0, 0.0])) @ c_ref))
    result = _run(scenario)
    roll_yaw = result.series[f"{sc.name}.momentum_bias.roll_yaw_error"].data[:, 0]
    pitch = result.series[f"{sc.name}.momentum_bias.pitch_error"].data[:, 0]
    speed = result.series[f"{sc.name}.rw_speeds"].data[:, 0]
    assert math.isclose(roll_yaw[0], 10.0, abs_tol=0.1) and roll_yaw[-1] < 1.0  # [deg]
    assert abs(pitch[-1]) < 0.5  # [deg]
    assert abs(speed[-1] - 3000.0 * 2.0 * math.pi / 60.0) < 10.0  # [rad/s] held near the bias


def test_cmgs_slew_the_spacecraft_and_a_long_step_is_refused():
    """CMGs slew the spacecraft to its target, and a run with a step longer than they allow is
    refused."""
    from spacemissionstudio.engine.service import SimulationService
    from spacemissionstudio.engine.service_errors import SimulationServiceError

    scenario = _cmg_scenario(0.2)
    result = _run(scenario)
    sc = scenario.spacecraft[0].name
    sigma = result.series[f"{sc}.attitude_sigma_BN"].data
    assert np.linalg.norm(sigma[-1] - [0.0, 0.1, 0.0]) < 1e-3  # reached the commanded attitude
    gimbals = result.series[f"{sc}.cmg_gimbal_angles"].data
    assert np.max(np.abs(gimbals)) > 5.0  # [deg] the gimbals did the work
    assert np.all(result.series[f"{sc}.cmg_singularity"].data > 0.0)
    with pytest.raises(SimulationServiceError, match="dynamics step of at most"):
        SimulationService(_cmg_scenario(1.0)).run()
