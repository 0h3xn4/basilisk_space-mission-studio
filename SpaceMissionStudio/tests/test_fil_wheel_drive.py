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
"""The reaction wheel's motor drive (slice FIL-14, decision FIL-10,
design section 8.4): the step response against the analytic solution,
back-EMF, the duty and current limits, the current loop with its bus
headroom, the mean current behind the torque, the current sensor, and
the ideal linear case against Basilisk's ``motorVoltageInterface``."""

import math

import pytest

from spacemissionstudio.fil.plants.wheel_drive import (DRIVE_CURRENT, DRIVE_OFF, DRIVE_VOLTAGE, DriveParameters,
                                                       MotorDrive, encoder_count)

_T = 1e-4  # [s] the device period of these tests


def _ideal(**changes) -> DriveParameters:
    base = dict(current_max_A=1e9, duty_max=1.0, bus_voltage_V=1e6)  # no limit acts
    base.update(changes)
    return DriveParameters(**base)


@pytest.mark.parametrize("omega", [0.0, 150.0])  # [rad/s]
def test_the_voltage_step_follows_the_analytic_solution(omega):
    """A voltage step on the RL winding, with the wheel at rest and with
    back-EMF: the current after each step equals i_inf*(1 - exp(-t R/L))
    within 1e-12 relative, and the torque carries the step's mean current."""
    p = _ideal()
    drive = MotorDrive(p)
    voltage = 12.0  # [V]
    i_inf = (voltage - p.ke_V_s_per_rad * omega) / p.winding_resistance_ohm  # [A]
    tau = p.winding_inductance_H / p.winding_resistance_ohm  # [s]
    for k in range(1, 201):
        step = drive.step(DRIVE_VOLTAGE, 0.0, voltage, omega, _T)
        exact = i_inf * (1.0 - math.exp(-k * _T / tau))
        assert step.current_A == pytest.approx(exact, rel=1e-12, abs=1e-15)
        mean = i_inf - (i_inf - i_inf * (1.0 - math.exp(-(k - 1) * _T / tau))) * tau / _T * \
            (1.0 - math.exp(-_T / tau))
        assert step.torque_Nm == pytest.approx(p.kt_Nm_per_A * mean, rel=1e-12)
        assert step.voltage_V == voltage and step.limits == ()


def test_the_static_ideal_drive_is_a_linear_gain_of_k_t_over_r():
    """With L = 0, k_e = 0 and no limit the torque is (k_t/R)*V at once,
    the gain of motorVoltageInterface."""
    p = _ideal(winding_inductance_H=0.0, ke_V_s_per_rad=0.0)
    drive = MotorDrive(p)
    for voltage in (-7.5, 0.0, 3.25, 24.0):  # [V]
        step = drive.step(DRIVE_VOLTAGE, 0.0, voltage, 300.0, _T)
        assert step.torque_Nm == pytest.approx(p.kt_Nm_per_A / p.winding_resistance_ohm * voltage, rel=1e-12, abs=0.0)


@pytest.mark.requires_basilisk
def test_the_ideal_drive_equals_basilisk_motor_voltage_interface():
    """Basilisk's motorVoltageInterface with the gain k_t/R gives the same
    torque as the drive with L = 0, k_e = 0 and no limits."""
    from Basilisk.architecture import messaging
    from Basilisk.simulation import motorVoltageInterface
    from Basilisk.utilities import SimulationBaseClass, macros

    p = _ideal(winding_inductance_H=0.0, ke_V_s_per_rad=0.0)
    voltages = [-7.5, 0.0, 3.25, 24.0]  # [V]
    sim = SimulationBaseClass.SimBaseClass()
    process = sim.CreateNewProcess("p")
    process.addTask(sim.CreateNewTask("t", macros.sec2nano(0.1)))
    module = motorVoltageInterface.MotorVoltageInterface()
    module.setGains([p.kt_Nm_per_A / p.winding_resistance_ohm] * 4)
    payload = messaging.ArrayMotorVoltageMsgPayload()
    payload.voltage = voltages
    voltage_msg = messaging.ArrayMotorVoltageMsg().write(payload)
    module.motorVoltageInMsg.subscribeTo(voltage_msg)
    sim.AddModelToTask("t", module)
    recorder = module.motorTorqueOutMsg.recorder()
    sim.AddModelToTask("t", recorder)
    sim.InitializeSimulation()
    sim.ConfigureStopTime(macros.sec2nano(0.1))
    sim.ExecuteSimulation()
    basilisk = list(recorder.motorTorque[-1][:4])
    drive = MotorDrive(p)
    ours = [drive.step(DRIVE_VOLTAGE, 0.0, v, 0.0, _T).torque_Nm for v in voltages]
    assert ours == pytest.approx(basilisk, rel=1e-12, abs=0.0)


def test_the_bridge_limits_the_voltage_and_the_driver_limits_the_current():
    """A command over d_max*V_bus is cut to it; a current over the driver's
    limit is cut to it; each step names the limit that acted."""
    p = DriveParameters(winding_inductance_H=0.0)
    drive = MotorDrive(p)
    step = drive.step(DRIVE_VOLTAGE, 0.0, 100.0, 0.0, _T)
    assert step.voltage_V == pytest.approx(0.95 * 28.0) and "duty" in step.limits
    assert step.current_A == pytest.approx(p.current_max_A) and "current" in step.limits
    step = drive.step(DRIVE_VOLTAGE, 0.0, -100.0, 0.0, _T, bus_voltage_V=20.0)
    assert step.voltage_V == pytest.approx(-0.95 * 20.0) and step.current_A == pytest.approx(-p.current_max_A)


def test_current_control_follows_the_set_point_until_the_bus_runs_out():
    """At rest the ideal loop gives the set point (clamped to the driver's
    limit). Near top speed the back-EMF leaves too little bus voltage, and
    the current falls to what R*i + k_e*omega <= d_max*V_bus allows."""
    p = DriveParameters()
    drive = MotorDrive(p)
    assert drive.step(DRIVE_CURRENT, 1.2, 0.0, 0.0, _T).current_A == pytest.approx(1.2)
    step = drive.step(DRIVE_CURRENT, 9.0, 0.0, 0.0, _T)
    assert step.current_A == pytest.approx(p.current_max_A) and step.limits == ("current",)
    omega = 1200.0  # [rad/s]: back-EMF 24 V of 26.6 V available
    step = drive.step(DRIVE_CURRENT, 2.0, 0.0, omega, _T)
    allowed = (0.95 * 28.0 - p.ke_V_s_per_rad * omega) / p.winding_resistance_ohm
    assert step.current_A == pytest.approx(allowed) and step.limits == ("bus headroom",)
    assert step.voltage_V == pytest.approx(0.95 * 28.0)
    assert step.power_W == pytest.approx(step.voltage_V * step.current_A)
    assert step.bus_current_A == pytest.approx(step.power_W / 28.0)


def test_the_current_loop_lag_is_first_order():
    """tau_i > 0: the current reaches 1 - 1/e of the set point after tau_i."""
    drive = MotorDrive(DriveParameters(current_lag_s=0.01))
    for _ in range(100):  # 100 steps of 0.1 ms = tau
        step = drive.step(DRIVE_CURRENT, 1.0, 0.0, 0.0, _T)
    assert step.current_A == pytest.approx(1.0 - math.exp(-1.0), rel=1e-12)


def test_off_opens_the_bridge():
    """With the drive off, the bridge is open: no current, torque or power."""
    drive = MotorDrive()
    drive.step(DRIVE_CURRENT, 1.0, 0.0, 0.0, _T)
    step = drive.step(DRIVE_OFF, 1.0, 5.0, 400.0, _T)
    assert (step.current_A, step.torque_Nm, step.power_W) == (0.0, 0.0, 0.0)


def test_the_current_sensor_adds_noise_and_rounds_to_its_step():
    """The current sensor adds its noise and rounds to its step size."""
    drive = MotorDrive(DriveParameters(current_noise_A=0.005, current_step_A=0.001))
    drive.reset(0.5)
    assert drive.measured_current(0.0) == pytest.approx(0.5)
    assert drive.measured_current(1.0) == pytest.approx(0.505)
    assert drive.measured_current(0.4) == pytest.approx(0.502)  # 0.502 exactly on its step


def test_wrong_parameters_are_refused_and_odd_ones_noted():
    """Drive values that cannot run are refused, and odd ones give notes."""
    with pytest.raises(ValueError, match="winding_resistance_ohm must be more than 0"):
        MotorDrive(DriveParameters(winding_resistance_ohm=0.0))
    notes = DriveParameters(ke_V_s_per_rad=0.03).notes(torque_max_Nm=0.2)
    assert any("differ by more than 5 %" in n for n in notes) and any("below the wheel's u_max" in n for n in notes)
    assert DriveParameters().notes(torque_max_Nm=0.01) == []


def test_the_encoder_count_wraps_at_2_to_the_32():
    """The encoder count wraps at 2^32."""
    assert encoder_count(math.pi, 1024) == 512
    assert encoder_count(-2.0 * math.pi / 1024, 1024) == 2 ** 32 - 1
    assert encoder_count(2.0 * math.pi * 2 ** 22, 1024) == 0
