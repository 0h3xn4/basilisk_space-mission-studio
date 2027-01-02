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
"""The scenario's ``firmware`` section: the firmware projects that the
firmware-in-the-loop bench builds and tests
(docs/developer/firmware-in-the-loop-design.md, sections 9.1 and 13).

A project names a device interface (``fil.interfaces``) or the attitude
flight software, the spacecraft and the devices it runs on, the user's
source folder and how to build it, the plant's parameters that differ
from their defaults, the test cases with their criteria, and the last
build. Its ``sil`` list holds requirement criteria and boundary faults
for SIL runs (FSW review slices SW-11 and SW-14). The section has its own ``version`` and is written
only when the scenario has a project or SIL criteria, so a scenario
without either saves and hashes as before (schema 23, decisions FWS-1 to
FWS-9).

The compiler is not here: a path on one computer means nothing on
another, so it is an app setting. Build folders and runs are local data.
"""

from __future__ import annotations

import math
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath

from . import c_flags

FIRMWARE_VERSION = 1
#: The attitude flight software's own "interface": the SIL contract of the
#: exports (fsw_export), not a device interface; closed-loop cases only.
ATTITUDE_FSW = "attitude_fsw"
#: The spacecraft's flight software as the app makes it, with the control law from the user's ``control_law.c``
#: (decision CTL-9). It runs as :data:`ATTITUDE_FSW` does: on the spacecraft, in a SIL run.
CONTROL_LAW = "control_law"
ATTITUDE_FSW_RATE_HZ = (0.1, 1000.0)  # [Hz] the flight software's step rate
#: The magnetorquer interface (slice FIL-30): one firmware drives all the
#: spacecraft's torque rods, as the one device of this name.
MAGNETORQUER = "magnetorquer"
RODS_DEVICE = "torque_rods"
RODS_MAX = 3  # [-] fil.interfaces.magnetorquer.RODS_MAX
#: The thruster valve interface (slice FIL-31): one firmware drives all the
#: spacecraft's thrusters' valves, as the one device of this name.
THRUSTER_VALVE = "thruster_valve"
THRUSTERS_DEVICE = "thrusters"
THRUSTERS_MAX = 8  # [-] fil.interfaces.thruster_valve.THRUSTERS_MAX
#: The sensor processing interfaces (slice FIL-32): one firmware reads all
#: the spacecraft's sensors of one kind, as the one device of its name.
SUN_SENSOR = "sun_sensor"
SUN_SENSORS_DEVICE = "sun_sensors"
CELLS_MAX = 8  # [-] fil.interfaces.sun_sensor.CELLS_MAX
MAGNETOMETER = "magnetometer"
IMU = "imu"
STAR_TRACKER = "star_tracker"
#: The power control interface (slice FIL-33): one firmware controls the
#: spacecraft's battery and solar array (its ``power`` section).
POWER = "power"
POWER_CELLS_MAX = 8  # [-] fil.interfaces.power.CELLS_MAX
#: The heater control interface (slice FIL-34): one firmware drives the
#: heaters of the spacecraft's thermal model (its ``thermal`` section).
HEATER = "heater"
HEATERS_DEVICE = "heaters"
HEATERS_MAX = 8  # [-] fil.interfaces.heater.HEATERS_MAX
#: The data handling interface (slice FIL-35): one firmware runs the
#: spacecraft's onboard data store (its ``data_handling`` section).
DATA_HANDLING = "data_handling"
DATA_STORE_DEVICE = "data_store"
PARTITIONS_MAX = 8  # [-] fil.interfaces.data_handling.PARTITIONS_MAX
#: The truth a sensor case's profile sets, beside the interface's inputs
#: (fil.sensor_bench): the body rate, the acceleration at B, the Sun's and
#: the field's direction in the inertial frame, the light (1 lit, 0 in
#: shadow) and the star tracker's quaternion sign (-1 flips it).
SENSOR_TRUTH_SIGNALS = (*(f"rate_rad_s[{i}]" for i in range(3)), *(f"accel_m_s2[{i}]" for i in range(3)),
                        *(f"sun_N[{i}]" for i in range(3)), *(f"field_N_T[{i}]" for i in range(3)),
                        "illumination", "q_sign")
#: The truth a power case's profile sets (fil.plants.power_bus): the Sun's
#: angle from the panel's normal, the light, the body rate, the loads'
#: power beyond the spacecraft's idle load, the battery's temperature and
#: the battery's first state of charge (read at 0 s).
POWER_TRUTH_SIGNALS = ("sun_angle_deg", "illumination", *(f"rate_rad_s[{i}]" for i in range(3)), "load_W",
                       "battery_temp_degC", "initial_soc")
#: The truth a heater case's profile sets (fil.plants.thermal_bench): the
#: Sun's direction in the inertial frame, the body rate, the light, a
#: factor on the units' dissipation, every node's first temperature (read
#: at 0 s), the power the bus allows and the broken heaters (bit i: heater
#: i gives nothing).
HEATER_TRUTH_SIGNALS = (*(f"sun_N[{i}]" for i in range(3)), *(f"rate_rad_s[{i}]" for i in range(3)), "illumination",
                        "dissipation_scale", "start_degC", "power_available_W", "heater_open")
#: The truth a data handling case's profile sets (fil.plants.data_store):
#: the downlink's access (1 while it closes), a factor on every
#: instrument's data rate and each partition's first fill, a share of the
#: store (read at 0 s).
DATA_TRUTH_SIGNALS = ("access", "rate_scale", *(f"initial_fill[{i}]" for i in range(PARTITIONS_MAX)))
#: The source's C standards and warning profiles (decision FWS-10).
C_STANDARDS = c_flags.STANDARDS
WARNING_PROFILES = c_flags.PROFILES
CASE_KINDS = ("bench", "closed_loop")
BUS_KINDS = ("can", "uart", "space_packet")  # the bus frames a project's inputs can arrive in (slice FIL-43)
SEGMENT_KINDS = ("hold", "step", "ramp", "sine")
#: A profile value or a criterion's limit given as a fraction of the
#: wheel's own limit or the drive's current limit (design section 8.7:
#: "a command 10 % over Omega_max"); "" is absolute. ``dipole_max`` is
#: the torque rod's largest dipole (the magnetorquer, slice FIL-30);
#: ``thrust_max`` a thruster's full thrust and ``period`` the device period
#: (the thruster valves, slice FIL-31).
SCALES = ("", "torque_max", "speed_max", "current_max", "dipole_max", "thrust_max", "period")
COMPARATORS = ("<=", "<", ">=", ">")
#: The metric library of design section 9.2 (fil.metrics, slice FIL-16),
#: with three that the standard cases need (decision FWS-9): ``change``
#: (last minus first value, case RW-03's sign), ``mean`` and
#: ``longest_near_zero`` (the longest time inside a band about zero, case
#: RW-04's stiction). The step-time budget (slice FIL-41) adds
#: ``target_step_time_p99`` and ``budget_overruns``: the program's own step
#: time times the host-to-target ``scale`` of the criterion's options.
METRICS = ("rise_time", "overshoot", "settling_time", "steady_state_error", "max_abs", "min", "max",
           "rms_error", "flag_latency", "sign_changes_rate", "step_time_p99", "dropped_steps",
           "unwritten_steps", "max_residual", "ratio_to_reference", "change", "mean", "longest_near_zero",
           "target_step_time_p99", "budget_overruns")
#: The series a SIL run is judged on (FSW review slice SW-11,
#: fil.sil_checks): the pointing and rate error the flight software was
#: given, and the wheels' largest speed, its fraction of the wheel's limit
#: (saturation), the wheels' momentum and the commanded torque.
SIL_SIGNALS = ("pointing_error_deg", "rate_error_deg_s", "wheel_speed_rad_s", "wheel_speed_fraction",
               "wheel_momentum_Nms", "control_torque_Nm")
#: The metrics that need no command and no bench: those a SIL run can give.
SIL_METRICS = ("rise_time", "overshoot", "settling_time", "max_abs", "min", "max", "mean", "change",
               "longest_near_zero", "sign_changes_rate")
#: Faults at the SIL boundary (FSW review slice SW-14, sil.faults): an
#: input frozen at its value at the start, dropped (sent as not written),
#: biased, noisy or delayed by some steps; a step not sent; a command held
#: at its value at the start.
SIL_FAULT_KINDS = ("frozen", "dropped", "bias", "noise", "delay", "dropped_step", "stuck_command")
MAX_FAULT_DELAY_STEPS = 1000  # [-]
MAX_COMMAND_ARGUMENTS = 16  # [-] numbers one command to the flight software carries (sil.contract)
#: Faults of a bench case (slice FIL-42, fil.faults): the encoder off (the
#: speed reads 0, the count stops) or stuck (both keep their value at the
#: start), a bias on the current sensor, more friction on the wheel, a
#: seized wheel, and one bit of an input flipped for one step. The rods
#: (slice FIL-30) add the magnetometer off (it reads 0) or stuck, and an
#: open coil (no current, no dipole). The thrusters (slice FIL-31) add a
#: valve stuck shut or stuck open; the sensors (slice FIL-32) a sensor's
#: reading off (0) or stuck at its value at the start.
BENCH_FAULT_KINDS = ("encoder_off", "encoder_stuck", "current_bias", "friction", "seized", "bit_flip",
                     "magnetometer_off", "magnetometer_stuck", "coil_open", "valve_stuck_closed", "valve_stuck_open",
                     "sensor_off", "sensor_stuck")
WHEEL_FAULT_KINDS = BENCH_FAULT_KINDS[:6]
ROD_FAULT_KINDS = ("current_bias", "bit_flip", "magnetometer_off", "magnetometer_stuck", "coil_open")
THRUSTER_FAULT_KINDS = ("bit_flip", "valve_stuck_closed", "valve_stuck_open")
SENSOR_FAULT_KINDS = ("bit_flip", "sensor_off", "sensor_stuck")
#: The faults whose ``unit`` names one rod, thruster, Sun sensor cell or
#: sensor axis (None: each).
UNIT_FAULT_KINDS = ("current_bias", "coil_open", "valve_stuck_closed", "valve_stuck_open", "sensor_off",
                    "sensor_stuck")
#: The inputs a bit flip can hit: each but the time and the reserved word,
#: of the wheel, of the rods and of the thrusters.
BIT_FLIP_INPUTS = ("cmd_mode", "cmd_seq", "cmd_torque_Nm", "cmd_speed_rad_s", "speed_meas_rad_s", "encoder_count",
                   "current_meas_A", "bus_voltage_V", "temperature_degC",
                   *(f"{name}[{i}]" for name in ("dipole_cmd_Am2", "field_meas_T", "coil_current_meas_A")
                     for i in range(3)),
                   *(f"{name}[{i}]" for name in ("on_time_cmd_s", "valve_state") for i in range(THRUSTERS_MAX)),
                   *(f"cell_current_A[{i}]" for i in range(CELLS_MAX)),
                   *(f"field_counts[{i}]" for i in range(3)), "sample_count",
                   *(f"{name}[{i}]" for name in ("rate_counts", "accel_counts") for i in range(3)), "imu_status",
                   *(f"q_case[{i}]" for i in range(4)), "frame_count", "st_status",
                   *(f"cell_voltage_V[{i}]" for i in range(POWER_CELLS_MAX)), "battery_current_A",
                   "battery_temp_degC", "array_current_A", "load_current_A", "sections_on",
                   *(f"{name}[{i}]" for name in ("temperature_degC", "heater_current_A") for i in range(HEATERS_MAX)),
                   "power_available_W",
                   *(f"{name}[{i}]" for name in ("packets_in", "stored_Mbit") for i in range(PARTITIONS_MAX)),
                   "free_Mbit", "link_access", "downlinked_Mbit", "lost_packets")
DISPERSION_KINDS = ("normal", "uniform")
#: Plant values a bench case can spread, beyond the motor drive's own
#: parameters (design section 9.6).
EXTRA_DISPERSED = ("initial_speed_rad_s",)
BETWEEN_RUNS = ("new_process", "reset")
MAX_BUILD_COMMANDS = 20  # [-] commands of a project's own build system
MAX_CASE_DURATION_S = 86400.0  # [s] one bench case at most a day long
MAX_CASE_RUNS = 10000  # [-] runs of one dispersed case
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_C_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,62}")
_SIGNAL = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}(\[[0-9]{1,3}\])?")
#: A command as the program declares it: "set_mode", "gnc.set_gain".
_COMMAND_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.]{0,62}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
#: A port, a field of it, or one element: "simpleNav_attOutMsg.sigma_BN[0]".
_PORT_SIGNAL = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}(\.[A-Za-z_][A-Za-z0-9_]{0,63}(\[[0-9]{1,3}\])?)?")


def _fail(message: str) -> None:
    from .base import ScenarioValidationError

    raise ScenarioValidationError(message)


def _require(condition: bool, message: str) -> None:
    if not condition:
        _fail(message)


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _text(value, where: str, name: str, empty: bool = True) -> None:
    _require(isinstance(value, str) and "\n" not in value and "\x00" not in value,
             f"{where}: {name} must be text on one line")
    _require(empty or bool(value.strip()), f"{where}: {name} must not be empty")


def _texts(value, where: str, name: str) -> None:
    _require(isinstance(value, list), f"{where}: {name} must be a list of texts")
    for k, item in enumerate(value):
        _text(item, where, f"{name}[{k}]", empty=False)


def _readable(command: str) -> bool:
    """``command`` can be split into its words, as a shell does."""
    try:
        return bool(shlex.split(command))
    except ValueError:
        return False


def _relative(text: str, where: str, name: str) -> None:
    """``text`` is a path or a pattern inside the source folder."""
    pure = PureWindowsPath(text) if "\\" in text else PurePosixPath(text)
    _require(not (pure.is_absolute() or pure.anchor) and ".." not in pure.parts,
             f"{where}: {name} {text!r} must stay inside the source folder (relative, no '..')")


@dataclass(frozen=True)
class InterfaceFacts:
    """A device interface's rates and input names (see :data:`INTERFACE_FACTS`)."""

    min_rate_hz: float  # [Hz]
    max_rate_hz: float  # [Hz]
    default_rate_hz: float  # [Hz]
    inputs: tuple[str, ...]  # an array's elements as name[i]


#: What checking a project needs to know of each device interface
#: (``fil.interfaces``, keyed ``<kind>.v<version>``), copied so that
#: reading a scenario needs no interface code (decision FWS-10);
#: tests/test_fil_schema.py keeps it equal to the interfaces.
INTERFACE_FACTS = {
    "magnetorquer.v1": InterfaceFacts(
        min_rate_hz=1.0, max_rate_hz=10000.0, default_rate_hz=50.0,
        inputs=("time_ns", "cmd_seq", "dipole_cmd_Am2[0]", "dipole_cmd_Am2[1]", "dipole_cmd_Am2[2]",
                "field_meas_T[0]", "field_meas_T[1]", "field_meas_T[2]", "bus_voltage_V", "coil_current_meas_A[0]",
                "coil_current_meas_A[1]", "coil_current_meas_A[2]", "temperature_degC")),
    "thruster_valve.v1": InterfaceFacts(
        min_rate_hz=1.0, max_rate_hz=1000.0, default_rate_hz=10.0,
        inputs=("time_ns", "cmd_seq", *(f"on_time_cmd_s[{i}]" for i in range(THRUSTERS_MAX)),
                *(f"valve_state[{i}]" for i in range(THRUSTERS_MAX)), "bus_voltage_V")),
    "sun_sensor.v1": InterfaceFacts(
        min_rate_hz=0.1, max_rate_hz=100.0, default_rate_hz=5.0,
        inputs=("time_ns", *(f"cell_current_A[{i}]" for i in range(CELLS_MAX)))),
    "magnetometer.v1": InterfaceFacts(
        min_rate_hz=1.0, max_rate_hz=1000.0, default_rate_hz=10.0,
        inputs=("time_ns", *(f"field_counts[{i}]" for i in range(3)), "sample_count")),
    "imu.v1": InterfaceFacts(
        min_rate_hz=1.0, max_rate_hz=2000.0, default_rate_hz=100.0,
        inputs=("time_ns", *(f"{name}[{i}]" for name in ("rate_counts", "accel_counts") for i in range(3)),
                "sample_count", "imu_status")),
    "star_tracker.v1": InterfaceFacts(
        min_rate_hz=0.1, max_rate_hz=100.0, default_rate_hz=5.0,
        inputs=("time_ns", "frame_time_ns", *(f"q_case[{i}]" for i in range(4)), "frame_count", "st_status")),
    "power.v1": InterfaceFacts(
        min_rate_hz=1.0, max_rate_hz=1000.0, default_rate_hz=10.0,
        inputs=("time_ns", *(f"cell_voltage_V[{i}]" for i in range(POWER_CELLS_MAX)), "battery_current_A",
                "battery_temp_degC", "bus_voltage_V", "array_current_A", "load_current_A", "sections_on")),
    "heater.v1": InterfaceFacts(
        min_rate_hz=0.01, max_rate_hz=100.0, default_rate_hz=1.0,
        inputs=("time_ns", *(f"{name}[{i}]" for name in ("temperature_degC", "heater_current_A")
                             for i in range(HEATERS_MAX)), "bus_voltage_V", "power_available_W")),
    "data_handling.v1": InterfaceFacts(
        min_rate_hz=0.1, max_rate_hz=100.0, default_rate_hz=1.0,
        inputs=("time_ns", *(f"{name}[{i}]" for name in ("packets_in", "stored_Mbit") for i in range(PARTITIONS_MAX)),
                "free_Mbit", "link_access", "downlinked_Mbit", "lost_packets")),
    "reaction_wheel.v1": InterfaceFacts(
        min_rate_hz=10.0, max_rate_hz=10000.0, default_rate_hz=100.0,
        inputs=("time_ns", "cmd_mode", "cmd_seq", "cmd_torque_Nm", "cmd_speed_rad_s", "speed_meas_rad_s",
                "encoder_count", "current_meas_A", "bus_voltage_V", "temperature_degC", "reserved_0")),
}


@dataclass(frozen=True)
class DriveParameters:
    """The plant parameters of design section 8.4, with their defaults
    (a small wheel like the templates' custom wheel)."""

    kt_Nm_per_A: float = 0.02  # [N*m/A]
    ke_V_s_per_rad: float = 0.02  # [V*s/rad]
    winding_resistance_ohm: float = 2.0  # [ohm]
    winding_inductance_H: float = 0.0005  # [H]
    current_max_A: float = 2.5  # [A]
    duty_max: float = 0.95  # [-]
    current_lag_s: float = 0.0  # [s] the current loop's lag tau_i
    bus_voltage_V: float = 28.0  # [V]
    current_noise_A: float = 0.005  # [A] the current sensor's 1-sigma noise
    current_step_A: float = 0.001  # [A] the current sensor's step size (0: none)
    encoder_counts_per_rev: int = 1024  # [counts]
    temperature_degC: float = 20.0  # [degC]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = []
        for name in ("kt_Nm_per_A", "winding_resistance_ohm", "current_max_A"):
            if not getattr(self, name) > 0.0:
                problems.append(f"{name} must be more than 0")
        for name in ("ke_V_s_per_rad", "winding_inductance_H", "current_lag_s", "bus_voltage_V", "current_noise_A", "current_step_A"):
            if not getattr(self, name) >= 0.0:
                problems.append(f"{name} must be 0 or more")
        if not 0.0 < self.duty_max <= 1.0:
            problems.append("duty_max must be more than 0 and at most 1")
        if not 1 <= int(self.encoder_counts_per_rev) <= 2 ** 20:
            problems.append("encoder_counts_per_rev must be 1 to 2^20")
        return problems

    def notes(self, torque_max_Nm: float | None = None) -> list[str]:
        """Values that run but look wrong (design section 8.4)."""
        notes = []
        if abs(self.kt_Nm_per_A - self.ke_V_s_per_rad) > 0.05 * self.kt_Nm_per_A:
            notes.append("k_t and k_e differ by more than 5 %; in SI units they are equal for an ideal motor")
        if torque_max_Nm is not None and self.kt_Nm_per_A * self.current_max_A < torque_max_Nm:
            notes.append(f"k_t * current_max_A ({self.kt_Nm_per_A * self.current_max_A:.4g} N*m) is below the "
                         f"wheel's u_max ({torque_max_Nm:.4g} N*m): the drive cannot reach the wheel's torque limit")
        return notes


#: The fraction of the coil's current limit at which a rod reaches its
#: largest dipole, when the project sets no dipole per ampere.
FULL_DIPOLE_CURRENT = 0.8  # [-]


@dataclass(frozen=True)
class CoilParameters:
    """The torque rods' coil and driver values of the magnetorquer plant
    (slice FIL-30, ``fil.plants.mtb_drive``), with their defaults: a
    CubeSat rod's coil on a 5 V bus. Every fitted rod has the
    same coil; each rod's largest dipole is the scenario's. A dipole per
    ampere of 0 is each rod's own: its largest dipole at
    :data:`FULL_DIPOLE_CURRENT` of the current limit."""

    dipole_per_amp_Am2_per_A: float = 0.0  # [A*m^2/A] below saturation; 0: from each rod's largest dipole
    coil_resistance_ohm: float = 40.0  # [ohm] at 20 degC
    coil_inductance_H: float = 0.01  # [H]
    resistance_tempco_per_K: float = 0.00393  # [1/K] copper
    current_max_A: float = 0.12  # [A] the driver's limit
    duty_max: float = 1.0  # [-]
    current_lag_s: float = 0.0  # [s] the current loop's lag (drive mode 2)
    bus_voltage_V: float = 5.0  # [V]
    current_noise_A: float = 0.0002  # [A] the current sensor's 1-sigma noise
    current_step_A: float = 0.0001  # [A] the current sensor's step size (0: none)
    pwm_frequency_hz: float = 20000.0  # [Hz]
    temperature_degC: float = 20.0  # [degC]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = [f"{name} must be more than 0" for name in
                    ("coil_resistance_ohm", "current_max_A", "pwm_frequency_hz")
                    if not getattr(self, name) > 0.0]
        problems += [f"{name} must be 0 or more" for name in
                     ("dipole_per_amp_Am2_per_A", "coil_inductance_H", "resistance_tempco_per_K", "current_lag_s", "bus_voltage_V",
                      "current_noise_A", "current_step_A") if not getattr(self, name) >= 0.0]
        if not 0.0 < self.duty_max <= 1.0:
            problems.append("duty_max must be more than 0 and at most 1")
        if not -273.15 < self.temperature_degC < 1000.0:
            problems.append("temperature_degC must be above -273.15 and below 1000")
        return problems

    def dipole_per_amp(self, dipole_max_Am2: float) -> float:
        """[A*m^2/A] The rod's dipole per ampere: the set value, or the
        rod's largest dipole at :data:`FULL_DIPOLE_CURRENT` of the current
        limit when it is 0."""
        if self.dipole_per_amp_Am2_per_A > 0.0:
            return self.dipole_per_amp_Am2_per_A
        return float(dipole_max_Am2) / (FULL_DIPOLE_CURRENT * self.current_max_A)

    def resistance_ohm(self, temperature_degC: float | None = None) -> float:
        """The coil's resistance at ``temperature_degC`` (None: the
        default temperature): R_20 (1 + alpha (T - 20 degC))."""
        t = self.temperature_degC if temperature_degC is None else float(temperature_degC)
        return self.coil_resistance_ohm * max(1.0 + self.resistance_tempco_per_K * (t - 20.0), 1e-3)


@dataclass(frozen=True)
class ValveParameters:
    """The thrusters' valve and driver values of the thruster plant
    (slice FIL-31, ``fil.plants.valve``), with their defaults: a small
    thruster's solenoid valve on a 28 V bus. Every thruster has the same
    valve; each thruster's thrust, place and direction are the
    scenario's. ``tick_s`` is the valve driver's timer tick and the
    bench's dynamics step: the device period must be a whole number of
    ticks."""

    open_delay_s: float = 0.005  # [s] from the driver's open edge to the valve open
    close_delay_s: float = 0.002  # [s] from the driver's close edge to the valve shut
    on_ramp_s: float = 0.002  # [s] the thrust's rise once open (Basilisk's on ramp)
    off_ramp_s: float = 0.003  # [s] the thrust's fall once shut (Basilisk's off ramp)
    min_on_time_s: float = 0.010  # [s] the shortest on-time the valve's maker allows
    pull_in_voltage_V: float = 20.0  # [V] below it a valve does not open
    bus_voltage_V: float = 28.0  # [V]
    tick_s: float = 0.0005  # [s]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        delays = ("open_delay_s", "close_delay_s", "on_ramp_s", "off_ramp_s", "min_on_time_s")
        problems = [f"{name} must be 0 to 1 s" for name in delays if not 0.0 <= getattr(self, name) <= 1.0]
        problems += [f"{name} must be 0 or more" for name in ("pull_in_voltage_V", "bus_voltage_V")
                     if not getattr(self, name) >= 0.0]
        if not 1e-6 <= self.tick_s <= 0.01:
            problems.append("tick_s must be 1 us to 10 ms")
        return problems

    def ticks_per_step(self, rate_hz: float) -> int | None:
        """The ticks in one device period at ``rate_hz``; None when the
        period is not a whole number of ticks (to the nanosecond)."""
        period_ns, tick_ns = round(1e9 / rate_hz), round(self.tick_s * 1e9)
        if tick_ns <= 0 or period_ns % tick_ns:
            return None
        return period_ns // tick_ns


@dataclass(frozen=True)
class SunSensorParameters:
    """The Sun sensor cells' values of the sensor bench (slice FIL-32,
    ``fil.sensors.sun``): each cell's current in full Sun along its normal,
    and a factor on each cell's noise (the scenario's ``noise_std``, a
    fraction of full Sun). Each cell's normal, field of view and noise are
    the scenario's."""

    full_sun_current_A: float = 0.001  # [A]
    noise_scale: float = 1.0  # [-]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = ["full_sun_current_A must be more than 0"] if not self.full_sun_current_A > 0.0 else []
        return problems + (["noise_scale must be 0 or more"] if not self.noise_scale >= 0.0 else [])


@dataclass(frozen=True)
class MagnetometerParameters:
    """The magnetometer's converter and calibration on the sensor bench
    (slice FIL-32, ``fil.sensors.magnetometer``), with their defaults: a
    fluxgate with a +/-800 uT range. The offset is the sensor's own,
    which the calibration found: the bench adds it to the field, and the
    firmware's configuration gives it. The mount is the sensor frame's
    3-2-1 turn from the body frame. Each axis's noise and bias come from
    the scenario's sensor (``noise_std_tesla``, ``bias_tesla``), the
    noise times ``noise_scale``."""

    lsb_T: float = 5.0e-9  # [T] per count
    range_T: float = 8.0e-4  # [T] the converter's full scale
    offset_x_T: float = 2.0e-6  # [T] sensor frame
    offset_y_T: float = -1.5e-6  # [T]
    offset_z_T: float = 0.8e-6  # [T]
    mount_yaw_deg: float = 90.0  # [deg]
    mount_pitch_deg: float = 0.0  # [deg]
    mount_roll_deg: float = 180.0  # [deg]
    field_min_T: float = 1.5e-5  # [T] the weakest plausible field
    field_max_T: float = 7.0e-5  # [T] the strongest plausible field
    noise_scale: float = 1.0  # [-]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = ["lsb_T must be more than 0"] if not self.lsb_T > 0.0 else []
        if not self.range_T > 0.0 or (self.lsb_T > 0.0 and not self.range_T / self.lsb_T < 2.0**31 - 1):
            problems.append("range_T must be more than 0 and less than 2^31 counts")
        if not 0.0 <= self.field_min_T < self.field_max_T:
            problems.append("field_min_T must be 0 or more and less than field_max_T")
        return problems + (["noise_scale must be 0 or more"] if not self.noise_scale >= 0.0 else [])

    def offset_T(self) -> tuple[float, float, float]:
        return (self.offset_x_T, self.offset_y_T, self.offset_z_T)

    def range_counts(self) -> int:
        return int(round(self.range_T / self.lsb_T))


@dataclass(frozen=True)
class ImuParameters:
    """The IMU's converters and calibration on the sensor bench (slice
    FIL-32, ``fil.sensors.imu``), with their defaults: a small tactical
    IMU with a +/-400 deg/s gyro and a +/-10 g accelerometer. The biases
    are the IMU's own, which the calibration found: the bench adds them
    to the readings, and the firmware's configuration gives them. The
    mount is the platform frame's 3-2-1 turn from the body frame. The
    noise and any further bias come from the scenario's sensor
    (``gyro_noise_rad_s``, ``accel_noise_m_s2``, ``gyro_bias_rad_s``,
    ``accel_bias_m_s2``), the noise times ``noise_scale``."""

    rate_lsb_rad_s: float = 2.0e-6  # [rad/s] per count
    rate_range_rad_s: float = 7.0  # [rad/s] the gyros' full scale
    accel_lsb_m_s2: float = 1.0e-5  # [m/s^2] per count
    accel_range_m_s2: float = 100.0  # [m/s^2] the accelerometers' full scale
    rate_bias_x_rad_s: float = 1.0e-4  # [rad/s] platform frame
    rate_bias_y_rad_s: float = -5.0e-5  # [rad/s]
    rate_bias_z_rad_s: float = 2.0e-5  # [rad/s]
    accel_bias_x_m_s2: float = 1.0e-3  # [m/s^2] platform frame
    accel_bias_y_m_s2: float = -2.0e-3  # [m/s^2]
    accel_bias_z_m_s2: float = 5.0e-4  # [m/s^2]
    mount_yaw_deg: float = 0.0  # [deg]
    mount_pitch_deg: float = 90.0  # [deg]
    mount_roll_deg: float = 0.0  # [deg]
    stale_steps: float = 2.0  # [-] steps without a new sample before the data is stale
    noise_scale: float = 1.0  # [-]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = []
        for lsb, top in (("rate_lsb_rad_s", "rate_range_rad_s"), ("accel_lsb_m_s2", "accel_range_m_s2")):
            step, full = getattr(self, lsb), getattr(self, top)
            if not step > 0.0:
                problems.append(f"{lsb} must be more than 0")
            elif not 0.0 < full / step < 2.0**31 - 1:
                problems.append(f"{top} must be more than 0 and less than 2^31 counts")
        if not (self.stale_steps >= 1.0 and float(self.stale_steps).is_integer()):
            problems.append("stale_steps must be a whole number, 1 or more")
        return problems + (["noise_scale must be 0 or more"] if not self.noise_scale >= 0.0 else [])

    def rate_bias(self) -> tuple[float, float, float]:
        return (self.rate_bias_x_rad_s, self.rate_bias_y_rad_s, self.rate_bias_z_rad_s)

    def accel_bias(self) -> tuple[float, float, float]:
        return (self.accel_bias_x_m_s2, self.accel_bias_y_m_s2, self.accel_bias_z_m_s2)

    def rate_range_counts(self) -> int:
        return int(round(self.rate_range_rad_s / self.rate_lsb_rad_s))

    def accel_range_counts(self) -> int:
        return int(round(self.accel_range_m_s2 / self.accel_lsb_m_s2))


@dataclass(frozen=True)
class StarTrackerParameters:
    """The star tracker's mount and the firmware's checks on the sensor
    bench (slice FIL-32, ``fil.sensors.star_tracker``), with their
    defaults. The mount is the case frame's 3-2-1 turn from the body
    frame; the firmware's configuration gives it as ``q_BC``. The noise
    comes from the scenario's sensor (``noise_arcsec``), times
    ``noise_scale``."""

    mount_yaw_deg: float = 45.0  # [deg]
    mount_pitch_deg: float = 30.0  # [deg]
    mount_roll_deg: float = 0.0  # [deg]
    max_age_s: float = 0.5  # [s] the oldest frame the firmware may use
    norm_tolerance: float = 0.01  # [-] the largest |norm - 1| of a frame's quaternion
    max_jump_deg: float = 1.0  # [deg] the largest turn between two frames
    noise_scale: float = 1.0  # [-]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = [f"{name} must be more than 0" for name in ("max_age_s", "norm_tolerance", "max_jump_deg")
                    if not getattr(self, name) > 0.0]
        return problems + (["noise_scale must be 0 or more"] if not self.noise_scale >= 0.0 else [])


@dataclass(frozen=True)
class PowerParameters:
    """The battery, the array's sections and the firmware's limits on the
    power bench (slice FIL-33, ``fil.plants.power_bus``), with their
    defaults: seven lithium-ion cells in series, bottom-balanced, on a
    bus at the battery's voltage. The battery's capacity and first state
    of charge, the panel and the loads come from the spacecraft's
    ``power`` section. The cells' capacities spread evenly over
    ``capacity_spread`` about the mean."""

    cells: float = 7.0  # [-] in series, 1 to 8
    cell_resistance_ohm: float = 0.01  # [ohm] each
    capacity_spread: float = 0.04  # [-] the largest cell's capacity less the smallest's, of the mean
    sections: float = 4.0  # [-] the array's switched sections, 1 to 8
    section_voltage_V: float = 34.0  # [V] the array's working voltage: a section's current is its power over it
    charge_current_max_A: float = 3.0  # [A]
    cell_v_max_V: float = 4.15  # [V]
    cell_v_min_V: float = 3.0  # [V]
    charge_temp_min_degC: float = 0.0  # [degC]
    charge_temp_max_degC: float = 45.0  # [degC]
    imbalance_max_V: float = 0.1  # [V]
    shunt_power_max_W: float = 120.0  # [W] more than one section gives: the shunt burns up to that much

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = [f"{name} must be a whole number, 1 to 8" for name in ("cells", "sections")
                    if not (1.0 <= getattr(self, name) <= 8.0 and float(getattr(self, name)).is_integer())]
        problems += [f"{name} must be more than 0" for name in ("section_voltage_V", "charge_current_max_A",
                                                                  "imbalance_max_V", "shunt_power_max_W")
                     if not getattr(self, name) > 0.0]
        if not self.cell_resistance_ohm >= 0.0:
            problems.append("cell_resistance_ohm must be 0 or more")
        if not 0.0 <= self.capacity_spread < 1.0:
            problems.append("capacity_spread must be 0 or more and less than 1")
        if not self.cell_v_min_V < self.cell_v_max_V:
            problems.append("cell_v_min_V must be less than cell_v_max_V")
        if not self.charge_temp_min_degC < self.charge_temp_max_degC:
            problems.append("charge_temp_min_degC must be less than charge_temp_max_degC")
        return problems


@dataclass(frozen=True)
class HeaterParameters:
    """The thermistors, the heaters' supply and the firmware's limits on
    the heater bench (slice FIL-34, ``fil.plants.thermal_bench``), with
    their defaults. The heaters, their thermostats and the nodes come from
    the spacecraft's ``thermal`` section; the thermal model runs in steps
    of at most ``step_max_s``."""

    noise_degC: float = 0.05  # [degC] each thermistor's noise, one sigma
    bus_voltage_V: float = 28.0  # [V] the heaters' supply
    power_available_W: float = 40.0  # [W] what the bus allows all the heaters, unless the case sets it
    plausible_min_degC: float = -60.0  # [degC]
    plausible_max_degC: float = 90.0  # [degC]
    max_rate_degC_s: float = 0.5  # [degC/s] the thermal model's nodes change far slower
    fail_safe_duty: float = 0.5  # [-]
    current_fault_fraction: float = 0.5  # [-]
    duty_min: float = 0.01  # [-]
    stuck_steps: float = 60.0  # [-] 0: no check
    step_max_s: float = 10.0  # [s] the thermal model's longest step

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = [f"{name} must be more than 0" for name in ("bus_voltage_V", "max_rate_degC_s", "step_max_s")
                    if not getattr(self, name) > 0.0]
        problems += [f"{name} must be 0 or more" for name in ("noise_degC", "power_available_W")
                     if not getattr(self, name) >= 0.0]
        problems += [f"{name} must be 0 to 1" for name in ("fail_safe_duty", "current_fault_fraction", "duty_min")
                     if not 0.0 <= getattr(self, name) <= 1.0]
        if not (0.0 <= self.stuck_steps <= 1.0e6 and float(self.stuck_steps).is_integer()):
            problems.append("stuck_steps must be a whole number, 0 to 1000000")
        if not self.plausible_min_degC < self.plausible_max_degC:
            problems.append("plausible_min_degC must be less than plausible_max_degC")
        return problems


@dataclass(frozen=True)
class DataHandlingParameters:
    """The packets and the firmware's fill limits on the data handling
    bench (slice FIL-35, ``fil.plants.data_store``), with their defaults.
    The store's size, the instruments and their data rates come from the
    spacecraft's ``data_handling`` section, the link's rate from its
    ``rf_link``. The first instrument has the highest priority."""

    packet_size_bits: float = 8192.0  # [bit] 1 KiB
    high_fill_fraction: float = 0.9  # [-]
    low_fill_fraction: float = 0.8  # [-]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = []
        if not (1.0 <= self.packet_size_bits <= 1.0e9 and float(self.packet_size_bits).is_integer()):
            problems.append("packet_size_bits must be a whole number, 1 to 1000000000")
        if not 0.0 < self.low_fill_fraction < self.high_fill_fraction <= 1.0:
            problems.append("low_fill_fraction must be more than 0 and less than high_fill_fraction, at most 1")
        return problems


@dataclass(frozen=True)
class DeviceGroup:
    """A device interface whose one firmware drives a group of the
    spacecraft's actuators as one device: the magnetorquer (slice FIL-30)
    and the thruster valves (slice FIL-31)."""

    device: str  # the one device's name
    actuator: str  # the actuators' kind in the scenario
    unit: str  # one of them in words
    maximum: int  # [-] the interface's array size
    plant: type  # the plant's parameters
    fault_kinds: tuple[str, ...]
    collection: str = "actuators"  # "actuators", "sensors", "power", "thermal" or "data_handling"
    axes: int = 0  # [-] a fault's unit is one of this many axes; 0: one of the units themselves
    truth_signals: tuple[str, ...] = ()  # what a case's profile may set beside the interface's inputs
    fault_unit: str = ""  # a fault's unit in words; empty: ``unit``

    @property
    def verb(self) -> str:
        return "reads" if self.collection == "sensors" else "drives"

    def count(self, spacecraft) -> int:
        """How many of the group's units ``spacecraft`` has; its ``power``
        section counts as one, its thermal model's enabled heaters and its
        data store's partitions each."""
        if self.collection == "power":
            return 0 if spacecraft.power is None else 1
        if self.collection == "thermal":  # the thermal model's enabled heaters
            return 0 if spacecraft.thermal is None else sum(1 for h in spacecraft.thermal.heaters if h.enabled)
        if self.collection == "data_handling":  # one partition per instrument
            return 0 if spacecraft.data_handling is None else len(spacecraft.data_handling.instruments)
        return sum(1 for unit in getattr(spacecraft, self.collection) if unit.kind == self.actuator)

    def source(self, spacecraft):
        """What the group's units are made from: the spacecraft itself for
        the heaters and the data store, else its list or section."""
        return spacecraft if self.collection in ("thermal", "data_handling") else getattr(spacecraft, self.collection)

    def fault_units(self, spacecraft) -> int:
        """How many units (or axes) a fault's ``unit`` can name."""
        return self.axes or self.count(spacecraft)


DEVICE_GROUPS = {
    MAGNETORQUER: DeviceGroup(RODS_DEVICE, "magnetic_torque_rod", "torque rod", RODS_MAX, CoilParameters,
                              ROD_FAULT_KINDS),
    THRUSTER_VALVE: DeviceGroup(THRUSTERS_DEVICE, "thruster", "thruster", THRUSTERS_MAX, ValveParameters,
                                THRUSTER_FAULT_KINDS),
    SUN_SENSOR: DeviceGroup(SUN_SENSORS_DEVICE, "coarse_sun_sensor", "Sun sensor cell", CELLS_MAX,
                            SunSensorParameters, SENSOR_FAULT_KINDS, collection="sensors",
                            truth_signals=SENSOR_TRUTH_SIGNALS),
    MAGNETOMETER: DeviceGroup(MAGNETOMETER, "magnetometer", "magnetometer", 1, MagnetometerParameters,
                              SENSOR_FAULT_KINDS, collection="sensors", axes=3, truth_signals=SENSOR_TRUTH_SIGNALS,
                              fault_unit="magnetometer axis"),
    IMU: DeviceGroup(IMU, "imu", "IMU", 1, ImuParameters, SENSOR_FAULT_KINDS, collection="sensors", axes=3,
                     truth_signals=SENSOR_TRUTH_SIGNALS, fault_unit="IMU axis"),
    STAR_TRACKER: DeviceGroup(STAR_TRACKER, "star_tracker", "star tracker", 1, StarTrackerParameters,
                              SENSOR_FAULT_KINDS, collection="sensors", axes=4, truth_signals=SENSOR_TRUTH_SIGNALS,
                              fault_unit="quaternion element"),
    POWER: DeviceGroup(POWER, "power", "power section", 1, PowerParameters, SENSOR_FAULT_KINDS,
                       collection="power", axes=POWER_CELLS_MAX, truth_signals=POWER_TRUTH_SIGNALS,
                       fault_unit="battery cell"),
    HEATER: DeviceGroup(HEATERS_DEVICE, "heater", "heater", HEATERS_MAX, HeaterParameters, SENSOR_FAULT_KINDS,
                        collection="thermal", truth_signals=HEATER_TRUTH_SIGNALS, fault_unit="heater's thermistor"),
    DATA_HANDLING: DeviceGroup(DATA_STORE_DEVICE, "data_handling", "partition", PARTITIONS_MAX,
                               DataHandlingParameters, SENSOR_FAULT_KINDS, collection="data_handling",
                               truth_signals=DATA_TRUTH_SIGNALS),
}


def _fault_unit(group: DeviceGroup | None) -> str:
    """A fault's unit in words, with its article."""
    word = "rod or thruster" if group is None else group.fault_unit or group.unit
    return f"{'an' if word[0] in 'AEIOUaeiou' else 'a'} {word}"


@dataclass
class InterfaceRef:
    """The interface a project builds against: a device interface of
    ``fil.interfaces`` or ``attitude_fsw`` version 1."""

    kind: str
    version: int = 1


@dataclass
class EntryConfig:
    """The user's entry functions; "" is the interface's own name
    (``fil_rw_init`` and so on, design section 5.2)."""

    init: str = ""
    reset: str = ""
    step: str = ""
    parse: str = ""  # the bus frame parser; "": the generated decoder (slice FIL-43)


@dataclass
class BusConfig:
    """The bus whose frames carry the inputs to the firmware (slice FIL-43).
    ``can_id`` is used on a CAN bus, ``apid`` in a space packet."""

    kind: str  # one of BUS_KINDS
    can_id: int = 0x100  # the CAN identifier of the frames: 0 to 2047, or 0 to 536870911 when extended
    extended: bool = False  # a 29-bit CAN identifier
    apid: int = 0x100  # the space packets' application process identifier: 0 to 2046

    def validate(self, where: str) -> None:
        _require(self.kind in BUS_KINDS, f"{where}: bus.kind must be one of {', '.join(BUS_KINDS)}")
        _require(isinstance(self.extended, bool), f"{where}: bus.extended must be true or false")
        limit = 0x1FFF_FFFF if self.extended else 0x7FF
        _require(isinstance(self.can_id, int) and not isinstance(self.can_id, bool) and 0 <= self.can_id <= limit,
                 f"{where}: bus.can_id must be 0 to {limit} for a {'29' if self.extended else '11'}-bit identifier")
        _require(isinstance(self.apid, int) and not isinstance(self.apid, bool) and 0 <= self.apid <= 0x7FE,
                 f"{where}: bus.apid must be 0 to 2046 (2047 is the idle packet)")


@dataclass
class BuildCommands:
    """The project's own build system (FSW review slice SW-20): commands
    that make the program, in place of the app's own compile and link.
    They run on a copy of the source folder, without a shell, and only
    after the user has agreed to them on the computer they run on."""

    commands: list  # each a command line, such as "cmake --build out"; run in order in the source folder
    program: str  # the program they make, relative to the source folder

    def validate(self, where: str) -> None:
        _texts(self.commands, where, "commands")
        _require(1 <= len(self.commands) <= MAX_BUILD_COMMANDS,
                 f"{where}: give 1 to {MAX_BUILD_COMMANDS} commands")
        for command in self.commands:
            _require(_readable(command), f"{where}: command {command!r} cannot be read: check its quotes")
        _text(self.program, where, "program", empty=False)
        _relative(self.program, where, "program")


@dataclass
class SourceConfig:
    """The user's code and how to build it (design section 11)."""

    # Relative to the scenario file's folder, or absolute (design section
    # 13.2): a relative path lets the scenario and its code move together.
    folder: str
    include: list = field(default_factory=lambda: ["**/*.c", "**/*.h"])  # glob patterns in the folder
    exclude: list = field(default_factory=list)  # glob patterns in the folder
    entry: EntryConfig = field(default_factory=EntryConfig)
    include_dirs: list = field(default_factory=list)  # relative to the folder
    defines: dict = field(default_factory=dict)  # {NAME: value}; "" defines NAME alone
    c_standard: str = "c11"  # one of C_STANDARDS
    warnings: str = "embedded"  # one of WARNING_PROFILES
    warnings_as_errors: bool = False
    extra_flags: list = field(default_factory=list)  # each checked by c_flags.refusal
    build: BuildCommands | None = None  # the project's own build system; None: the app compiles and links

    def validate(self, where: str) -> None:

        _text(self.folder, where, "source.folder", empty=False)
        for name in ("include", "exclude", "include_dirs"):
            _texts(getattr(self, name), where, f"source.{name}")
            for item in getattr(self, name):
                _relative(item, where, f"source.{name}")
        _require(bool(self.include), f"{where}: source.include must name at least one pattern")
        _require(isinstance(self.entry, EntryConfig), f"{where}: source.entry must be an object")
        for which in ("init", "reset", "step", "parse"):
            value = getattr(self.entry, which)
            own = "the generated decoder" if which == "parse" else "the interface's own"
            _require(isinstance(value, str) and (value == "" or _C_NAME.fullmatch(value) is not None),
                     f"{where}: source.entry.{which} {value!r} must be a C function name, or empty for {own}")
        _require(isinstance(self.defines, dict), f"{where}: source.defines must be an object")
        for name, value in self.defines.items():
            _require(_C_NAME.fullmatch(str(name)) is not None, f"{where}: source.defines: {name!r} is not a C name")
            _text(value, where, f"source.defines[{name!r}]")
        _require(self.c_standard in C_STANDARDS,
                 f"{where}: source.c_standard {self.c_standard!r} must be one of {', '.join(C_STANDARDS)}")
        _require(self.warnings in WARNING_PROFILES,
                 f"{where}: source.warnings {self.warnings!r} must be one of {', '.join(WARNING_PROFILES)}")
        _require(isinstance(self.warnings_as_errors, bool), f"{where}: source.warnings_as_errors must be true or false")
        _texts(self.extra_flags, where, "source.extra_flags")
        for flag in self.extra_flags:
            why = c_flags.refusal(flag)
            _require(not why, f"{where}: source.extra_flags: {why}")
        if self.build is not None:
            _require(isinstance(self.build, BuildCommands), f"{where}: source.build must be an object")
            self.build.validate(f"{where}: source.build")


@dataclass
class SegmentConfig:
    """One piece of a test profile for one input signal (design section
    8.5): from ``start_s`` to ``end_s`` (None: to the case's end)."""

    signal: str  # an input signal of the interface, e.g. "cmd_torque_Nm"
    kind: str  # one of SEGMENT_KINDS
    start_s: float = 0.0  # [s] from the case's start
    end_s: float | None = None  # [s]
    value: float = 0.0  # hold and step: the value; ramp: the end value; sine: the offset
    start_value: float = 0.0  # ramp: the value at start_s
    amplitude: float = 0.0  # sine
    frequency_hz: float = 0.0  # [Hz] sine
    phase_deg: float = 0.0  # [deg] sine
    scale: str = ""  # one of SCALES: values are fractions of that limit

    def validate(self, where: str, duration_s: float, inputs: set[str] | None) -> None:
        _require(isinstance(self.signal, str) and _SIGNAL.fullmatch(self.signal) is not None,
                 f"{where}: signal {self.signal!r} is not a signal name")
        if inputs is not None:
            _require(self.signal in inputs, f"{where}: signal {self.signal!r} is not an input of the interface "
                                            f"({', '.join(sorted(inputs))})")
        _require(self.kind in SEGMENT_KINDS, f"{where}: kind {self.kind!r} must be one of {', '.join(SEGMENT_KINDS)}")
        _require(self.scale in SCALES, f"{where}: scale {self.scale!r} must be one of {', '.join(map(repr, SCALES))}")
        for name in ("start_s", "value", "start_value", "amplitude", "frequency_hz", "phase_deg"):
            _require(_number(getattr(self, name)), f"{where}: {name} must be a finite number")
        _require(0.0 <= self.start_s < duration_s, f"{where}: start_s must be in [0, the case's duration)")
        if self.end_s is not None:
            _require(_number(self.end_s) and self.start_s < self.end_s <= duration_s,
                     f"{where}: end_s must be after start_s and at most the case's duration")
        _require(self.kind != "ramp" or self.end_s is not None, f"{where}: a ramp needs end_s")
        _require(self.kind != "sine" or self.frequency_hz > 0.0, f"{where}: a sine needs frequency_hz above 0")


@dataclass
class DispersionSpec:
    """One plant value spread over the runs of a bench case (design
    section 9.6), about the project's value."""

    parameter: str  # a motor drive parameter or one of EXTRA_DISPERSED
    kind: str  # one of DISPERSION_KINDS
    std_deviation: float | None = None  # "normal": 1-sigma, in the parameter's unit
    bounds: list | None = None  # "uniform": [lo, hi] added to the value, in its unit

    def validate(self, where: str, parameters: set[str]) -> None:
        _require(self.parameter in parameters,
                 f"{where}: parameter {self.parameter!r} must be one of {', '.join(sorted(parameters))}")
        _require(self.kind in DISPERSION_KINDS,
                 f"{where}: kind {self.kind!r} must be one of {', '.join(DISPERSION_KINDS)}")
        if self.kind == "normal":
            sigma = self.std_deviation
            _require(sigma is not None and _number(sigma) and sigma > 0.0,
                     f"{where}: a normal spread needs std_deviation above 0")
            _require(self.bounds is None, f"{where}: a normal spread has no bounds")
        else:
            ok = (isinstance(self.bounds, list) and len(self.bounds) == 2 and all(map(_number, self.bounds))
                  and self.bounds[0] < self.bounds[1])
            _require(ok, f"{where}: a uniform spread needs bounds [lo, hi] with lo < hi")
            _require(self.std_deviation is None, f"{where}: a uniform spread has no std_deviation")


@dataclass
class CriterionConfig:
    """One pass or fail rule (design section 9.3): ``metric(signal)``
    ``comparator`` ``limit``, over ``window`` (None: the whole case)."""

    metric: str  # one of METRICS
    signal: str  # a recorded series, e.g. "motor_torque_Nm"; "" for the counts
    comparator: str  # one of COMPARATORS
    limit: float
    unit: str = ""  # the limit's unit, as the report shows it
    scale: str = ""  # one of SCALES: the limit is a fraction of that limit of the wheel or the drive
    window: list | None = None  # [start_s, end_s]
    options: dict = field(default_factory=dict)  # the metric's own numbers, e.g. {"band": 0.02}

    def validate(self, where: str, duration_s: float) -> None:
        _require(self.metric in METRICS, f"{where}: metric {self.metric!r} must be one of {', '.join(METRICS)}")
        _require(isinstance(self.signal, str) and (self.signal == "" or _SIGNAL.fullmatch(self.signal) is not None),
                 f"{where}: signal {self.signal!r} is not a signal name")
        _require(self.comparator in COMPARATORS,
                 f"{where}: comparator {self.comparator!r} must be one of {', '.join(COMPARATORS)}")
        _require(_number(self.limit), f"{where}: limit must be a finite number")
        _text(self.unit, where, "unit")
        _require(self.scale in SCALES, f"{where}: scale {self.scale!r} must be one of {', '.join(map(repr, SCALES))}")
        if self.window is not None:
            ok = (isinstance(self.window, list) and len(self.window) == 2 and all(map(_number, self.window))
                  and 0.0 <= self.window[0] < self.window[1] <= duration_s)
            _require(ok, f"{where}: window must be [start_s, end_s] inside the case")
        _require(isinstance(self.options, dict) and all(isinstance(k, str) and _number(v)
                                                        for k, v in self.options.items()),
                 f"{where}: options must map names to finite numbers")


@dataclass
class CaseConfig:
    """One test case (design section 9.1)."""

    id: str
    kind: str  # one of CASE_KINDS
    duration_s: float  # [s]
    criteria: list = field(default_factory=list)  # list[CriterionConfig], at least one
    title: str = ""
    requirement: str = ""  # the user's own requirement ID or text
    profile: list = field(default_factory=list)  # list[SegmentConfig]; bench cases
    dispersions: list = field(default_factory=list)  # list[DispersionSpec]; bench cases
    initial_speed: float = 0.0  # the wheel's speed at the start: [rad/s], or a fraction with the scale below
    initial_speed_scale: str = ""  # "" (absolute) or "speed_max" (a fraction of Omega_max)
    runs: int = 1  # [-] runs of a dispersed case
    seed: int | None = None  # the dispersed runs' seed; None draws one at the run
    between_runs: str = "new_process"  # one of BETWEEN_RUNS (design section 9.6)
    faults: list = field(default_factory=list)  # list[BenchFault]; bench cases (slice FIL-42)

    def validate(self, where: str, inputs: set[str] | None, parameters: set[str]) -> None:
        _require(isinstance(self.id, str) and _ID.fullmatch(self.id) is not None,
                 f"{where}: id {self.id!r} must be 1 to 64 letters, digits, '.', '_' or '-'")
        _require(self.kind in CASE_KINDS, f"{where}: kind {self.kind!r} must be one of {', '.join(CASE_KINDS)}")
        _require(_number(self.duration_s) and 0.0 < self.duration_s <= MAX_CASE_DURATION_S,
                 f"{where}: duration_s must be above 0 and at most {MAX_CASE_DURATION_S:g} s")
        _text(self.title, where, "title")
        _text(self.requirement, where, "requirement")
        _require(bool(self.criteria), f"{where}: a case needs at least one criterion (else it would always pass)")
        for k, criterion in enumerate(self.criteria):
            criterion.validate(f"{where}.criteria[{k}]", self.duration_s)
        if self.kind == "closed_loop":
            _require(not self.profile and not self.dispersions,
                     f"{where}: a closed-loop case takes its commands from the flight software: no profile, "
                     "no dispersions")
        for k, segment in enumerate(self.profile):
            segment.validate(f"{where}.profile[{k}]", self.duration_s, inputs)
        for k, spread in enumerate(self.dispersions):
            spread.validate(f"{where}.dispersions[{k}]", parameters)
        _require(_number(self.initial_speed), f"{where}: initial_speed must be a finite number")
        _require(self.initial_speed_scale in ("", "speed_max"),
                 f"{where}: initial_speed_scale {self.initial_speed_scale!r} must be '' or 'speed_max'")
        _require(self.kind == "bench" or (self.initial_speed == 0.0 and not self.initial_speed_scale),
                 f"{where}: a closed-loop case starts from the scenario's wheel speeds")
        spread_names = [d.parameter for d in self.dispersions]
        _require(len(spread_names) == len(set(spread_names)), f"{where}: a parameter is spread more than once")
        _require(isinstance(self.runs, int) and not isinstance(self.runs, bool) and 1 <= self.runs <= MAX_CASE_RUNS,
                 f"{where}: runs must be 1 to {MAX_CASE_RUNS}")
        _require(self.runs == 1 or bool(self.dispersions), f"{where}: more than one run needs a dispersion")
        _require(self.seed is None or (isinstance(self.seed, int) and not isinstance(self.seed, bool)
                                       and 0 <= self.seed < 2 ** 32), f"{where}: seed must be 0 to 2^32 - 1")
        _require(self.between_runs in BETWEEN_RUNS,
                 f"{where}: between_runs {self.between_runs!r} must be one of {', '.join(BETWEEN_RUNS)}")
        _require(self.kind == "bench" or not self.faults, f"{where}: faults act on the bench only")
        for k, fault in enumerate(self.faults):
            fault.validate(f"{where}.faults[{k}]", self.duration_s)


@dataclass
class BenchFault:
    """One fault of a bench case (slice FIL-42): ``kind`` from
    ``start_s`` to ``end_s`` (None: to the end). ``value``: the bias [A]
    of ``current_bias`` or the friction torque [N*m] of ``friction``. A
    ``bit_flip`` flips bit ``bit`` of ``signal`` for the one step at
    ``start_s``."""

    kind: str  # one of BENCH_FAULT_KINDS
    start_s: float = 0.0  # [s]
    end_s: float | None = None  # [s]
    value: float = 0.0  # [A] or [N*m]
    signal: str = ""  # bit_flip: one of BIT_FLIP_INPUTS
    bit: int = 0  # bit_flip: 0 to 31 of the input's 32-bit word
    unit: int | None = None  # UNIT_FAULT_KINDS of the rods or thrusters: the one, from 0; None: each

    def validate(self, where: str, duration_s: float) -> None:
        _require(self.kind in BENCH_FAULT_KINDS,
                 f"{where}: kind {self.kind!r} must be one of {', '.join(BENCH_FAULT_KINDS)}")
        _require(_number(self.start_s) and 0.0 <= self.start_s < duration_s,
                 f"{where}: start_s must be inside the case (0 to {duration_s:g} s)")
        _require(self.end_s is None or (_number(self.end_s) and self.start_s < self.end_s),
                 f"{where}: end_s must come after start_s")
        _require(_number(self.value), f"{where}: value must be a finite number")
        _require(self.kind != "friction" or self.value >= 0.0, f"{where}: a friction torque cannot be negative")
        if self.kind == "bit_flip":
            _require(self.signal in BIT_FLIP_INPUTS,
                     f"{where}: signal {self.signal!r} must be one of {', '.join(BIT_FLIP_INPUTS)}")
            _require(isinstance(self.bit, int) and not isinstance(self.bit, bool) and 0 <= self.bit <= 31,
                     f"{where}: bit must be 0 to 31")
            _require(self.end_s is None, f"{where}: a bit flip lasts one step: no end_s")
        else:
            _require(self.signal == "" and self.bit == 0, f"{where}: signal and bit are for a bit_flip only")
        largest = max(group.maximum for group in DEVICE_GROUPS.values())
        _require(self.unit is None or (isinstance(self.unit, int) and not isinstance(self.unit, bool)
                                       and 0 <= self.unit < largest), f"{where}: unit must be 0 to {largest - 1}")
        _require(self.unit is None or self.kind in UNIT_FAULT_KINDS,
                 f"{where}: unit is for {', '.join(UNIT_FAULT_KINDS)} only")

    def active(self, t: float) -> bool:
        """The fault acts at ``t`` [s]."""
        return self.start_s <= t and (self.end_s is None or t < self.end_s)


@dataclass
class LastBuild:
    """The project's last build (design section 13.1): the badge
    **Source changed** compares the source with it after a reopen."""

    key: str
    program_sha256: str
    time: str  # ISO 8601 UTC

    def validate(self, where: str) -> None:
        _text(self.key, where, "last_build.key", empty=False)
        _require(isinstance(self.program_sha256, str) and _SHA256.fullmatch(self.program_sha256) is not None,
                 f"{where}: last_build.program_sha256 must be 64 lower-case hex digits")
        _text(self.time, where, "last_build.time", empty=False)


@dataclass
class FirmwareProject:
    """One firmware project (design section 13.2)."""

    id: str
    name: str
    interface: InterfaceRef
    spacecraft: str
    source: SourceConfig
    devices: list = field(default_factory=list)  # the wheels' actuator names; empty: each wheel
    rate_hz: float | None = None  # [Hz] the device step; None: the interface's default
    plant: dict = field(default_factory=dict)  # plant values that differ from their defaults (drive or coil)
    cases: list = field(default_factory=list)  # list[CaseConfig]
    last_build: LastBuild | None = None  # written only when there is one
    bus: BusConfig | None = None  # the inputs arrive as frames of this bus (slice FIL-43); None: as a struct

    def is_attitude(self) -> bool:
        """Attitude flight software, the whole of it or its control law."""
        return self.interface.kind in (ATTITUDE_FSW, CONTROL_LAW)

    def is_control_law(self) -> bool:
        return self.interface.kind == CONTROL_LAW

    def interface_facts(self) -> InterfaceFacts | None:
        """The device interface's :class:`InterfaceFacts`, or None for the
        attitude flight software or an interface that is not known."""
        if self.is_attitude():
            return None
        return INTERFACE_FACTS.get(f"{self.interface.kind}.v{self.interface.version}")

    def rate(self) -> float:
        """[Hz] The step rate the project runs at."""
        if self.rate_hz is not None:
            return float(self.rate_hz)
        facts = self.interface_facts()
        return facts.default_rate_hz if facts is not None else 10.0

    def group(self) -> DeviceGroup | None:
        """The :class:`DeviceGroup` whose actuators the firmware drives as
        one device (the rods, the thrusters); None for a wheel's or the
        attitude flight software."""
        return DEVICE_GROUPS.get(self.interface.kind)

    def plant_type(self) -> type:
        """The group's plant parameters, :class:`DriveParameters` for a wheel."""
        group = self.group()
        return group.plant if group is not None else DriveParameters

    def drive_parameters(self):
        """The motor drive's parameters: the defaults with ``plant`` on top."""
        return DriveParameters(**self.plant)

    def plant_parameters(self):
        """The plant's parameters, the wheel's drive, the rods' coil or the
        thrusters' valve: the defaults with ``plant`` on top."""
        return self.plant_type()(**self.plant)

    def devices_on(self, spacecraft) -> list[str]:
        """The wheel names the project runs on (``devices``, or each), or
        the group's one device."""
        group = self.group()
        if group is not None:
            return [group.device]
        wheels = [a.name for a in spacecraft.actuators if a.kind == "reaction_wheel"]
        return list(self.devices) if self.devices else wheels

    def validate(self, where: str, spacecraft_by_name: dict) -> None:
        _require(isinstance(self.id, str) and _ID.fullmatch(self.id) is not None,
                 f"{where}: id {self.id!r} must be 1 to 64 letters, digits, '.', '_' or '-'")
        _text(self.name, where, "name", empty=False)
        _require(isinstance(self.interface, InterfaceRef), f"{where}: interface must be an object")
        _require(isinstance(self.source, SourceConfig), f"{where}: source must be an object")
        interface = self._check_interface(where)
        _require(self.spacecraft in spacecraft_by_name,
                 f"{where}: spacecraft {self.spacecraft!r} is not a spacecraft of this scenario")
        sc = spacecraft_by_name[self.spacecraft]
        self._check_devices(where, sc)
        low, high = (interface.min_rate_hz, interface.max_rate_hz) if interface is not None else ATTITUDE_FSW_RATE_HZ
        if self.rate_hz is not None:
            _require(_number(self.rate_hz) and low <= self.rate_hz <= high,
                     f"{where}: rate_hz must be {low:g} to {high:g} Hz for {self.interface.kind}")
        self.source.validate(where)
        self._check_bus(where)
        parameters = self._check_plant(where)
        inputs = set(interface.inputs) if interface is not None else None
        group = self.group()
        if inputs is not None and group is not None:
            inputs |= set(group.truth_signals)
        ids = []
        for k, case in enumerate(self.cases):
            _require(isinstance(case, CaseConfig), f"{where}.cases[{k}] must be an object")
            case.validate(f"{where}.cases[{k}]", inputs, parameters)
            _require(not self.is_attitude() or case.kind == "closed_loop",
                     f"{where}.cases[{k}]: the attitude flight software has closed-loop cases only")
            _require(self.group() is None or case.kind == "bench",
                     f"{where}.cases[{k}]: the {self.interface.kind.replace('_', ' ')} firmware has bench cases only")
            self._check_faults(f"{where}.cases[{k}]", case, inputs, sc)
            ids.append(case.id)
        _require(len(ids) == len(set(ids)), f"{where}: a case id is used more than once")
        if self.last_build is not None:
            self.last_build.validate(where)

    def _check_bus(self, where: str) -> None:
        if self.bus is None:
            _require(not self.source.entry.parse, f"{where}: source.entry.parse needs a bus")
            return
        _require(isinstance(self.bus, BusConfig), f"{where}: bus must be an object")
        _require(not self.is_attitude(), f"{where}: the attitude flight software has no bus")
        self.bus.validate(where)

    def _check_interface(self, where: str):
        if self.is_attitude():
            _require(self.interface.version == 1, f"{where}: {self.interface.kind} has version 1 only")
            return None
        facts = self.interface_facts()
        if facts is None:
            _fail(f"{where}: no interface {self.interface.kind} version {self.interface.version}; known: "
                  f"{', '.join(sorted(INTERFACE_FACTS))}")
        return facts

    def _check_devices(self, where: str, sc) -> None:
        _require(isinstance(self.devices, list) and all(isinstance(d, str) for d in self.devices),
                 f"{where}: devices must be a list of names")
        _require(len(self.devices) == len(set(self.devices)), f"{where}: devices names a wheel more than once")
        if self.is_attitude():
            _require(not self.devices, f"{where}: the attitude flight software runs on the spacecraft: no devices")
            return
        group = self.group()
        if group is not None:
            firmware = f"the {self.interface.kind.replace('_', ' ')} firmware"
            _require(not self.devices, f"{where}: {firmware} {group.verb} all the {group.unit}s: no devices")
            count = group.count(sc)
            wanted = f"1 to {group.maximum} {group.unit}s" if group.maximum > 1 else f"one {group.unit}"
            _require(1 <= count <= group.maximum, f"{where}: {firmware} {group.verb} {wanted}; "
                                                  f"spacecraft {sc.name!r} has {count}")
            return
        wheels = [a.name for a in sc.actuators if a.kind == "reaction_wheel"]
        _require(bool(wheels), f"{where}: spacecraft {sc.name!r} has no reaction wheel for the firmware")
        for name in self.devices:
            _require(name in wheels, f"{where}: device {name!r} is not a reaction wheel of {sc.name!r} "
                                     f"({', '.join(wheels)})")

    def _check_faults(self, where: str, case, inputs: set[str] | None, sc) -> None:
        """The case's faults suit the device: the kinds, the inputs a bit
        flip hits and the rod or thruster a fault names."""
        group = self.group()
        kinds = group.fault_kinds if group is not None else WHEEL_FAULT_KINDS
        count = group.fault_units(sc) if group is not None else 0
        for n, fault in enumerate(case.faults):
            here = f"{where}.faults[{n}]"
            _require(fault.kind in kinds, f"{here}: kind {fault.kind!r} is not a fault of {self.interface.kind} "
                                          f"({', '.join(kinds)})")
            _require(fault.kind != "bit_flip" or inputs is None or fault.signal in inputs,
                     f"{here}: signal {fault.signal!r} is not an input of {self.interface.kind}")
            _require(fault.unit is None or fault.unit < count,
                     f"{here}: unit {fault.unit} is not {_fault_unit(group)} of {sc.name!r}")

    def _check_plant(self, where: str) -> set[str]:
        """The plant's values; the names a dispersion may spread."""
        from dataclasses import fields as dataclass_fields

        _require(isinstance(self.plant, dict), f"{where}: plant must be an object")
        if self.is_attitude():
            _require(not self.plant, f"{where}: the attitude flight software has no plant")
            return set()
        kind = self.plant_type()
        names = {f.name for f in dataclass_fields(kind)}
        for name, value in self.plant.items():
            _require(name in names, f"{where}: plant.{name} is not a plant parameter ({', '.join(sorted(names))})")
            _require(_number(value), f"{where}: plant.{name} must be a finite number")
        parameters = kind(**self.plant)
        problems = parameters.check()
        _require(not problems, f"{where}: plant: {'; '.join(problems)}")
        if kind is ValveParameters:
            _require(parameters.ticks_per_step(self.rate()) is not None,
                     f"{where}: the device period (1 / {self.rate():g} Hz) must be a whole number of "
                     f"plant.tick_s ({parameters.tick_s:g} s)")
        return names if self.group() is not None else names | set(EXTRA_DISPERSED)


@dataclass
class SilFault:
    """One fault at the SIL boundary on a schedule (FSW review slice
    SW-14): ``kind`` on ``signal`` from ``start_s`` to ``end_s`` (None: to
    the end), in seconds from the scenario's start. ``signal`` names an
    input port, a field or one element of it (an output port for
    ``stuck_command``; "" for ``dropped_step``). ``value`` is the bias or
    the noise's 1-sigma, in the field's unit; ``steps`` the delay in
    program steps; ``seed`` the noise's."""

    kind: str  # one of SIL_FAULT_KINDS
    signal: str = ""
    start_s: float = 0.0  # [s]
    end_s: float | None = None  # [s]
    value: float = 0.0
    steps: int = 1  # [-] delay
    seed: int = 0

    def validate(self, where: str, duration_s: float) -> None:
        _require(self.kind in SIL_FAULT_KINDS, f"{where}: kind {self.kind!r} must be one of {', '.join(SIL_FAULT_KINDS)}")
        _require(isinstance(self.signal, str), f"{where}: signal must be text")
        if self.kind == "dropped_step":
            _require(self.signal == "", f"{where}: a dropped step names no signal")
        else:
            _require(_PORT_SIGNAL.fullmatch(self.signal) is not None,
                     f"{where}: signal {self.signal!r} must name a port, a field (port.field) or an element "
                     "(port.field[i])")
        if self.kind == "dropped":
            _require("." not in self.signal, f"{where}: a dropped input is a whole port (no field)")
        if self.kind in ("bias", "noise"):
            _require("." in self.signal, f"{where}: a {self.kind} acts on a field (port.field)")
        _require(_number(self.start_s) and 0.0 <= self.start_s < duration_s,
                 f"{where}: start_s must be inside the scenario (0 to {duration_s:g} s)")
        _require(self.end_s is None or (_number(self.end_s) and self.start_s < self.end_s),
                 f"{where}: end_s must be after start_s")
        _require(_number(self.value), f"{where}: value must be a finite number")
        if self.kind == "noise":
            _require(self.value > 0.0, f"{where}: noise needs a 1-sigma value above 0")
        _require(isinstance(self.steps, int) and not isinstance(self.steps, bool)
                 and 1 <= self.steps <= MAX_FAULT_DELAY_STEPS,
                 f"{where}: steps must be a whole number from 1 to {MAX_FAULT_DELAY_STEPS}")
        _require(isinstance(self.seed, int) and not isinstance(self.seed, bool) and self.seed >= 0,
                 f"{where}: seed must be a whole number of 0 or more")

    def active(self, time_s: float) -> bool:
        """The fault acts at ``time_s``."""
        return self.start_s <= time_s and (self.end_s is None or time_s < self.end_s)


@dataclass
class SilCommand:
    """One command to the program of a SIL run (FSW review slice SW-19):
    ``name`` with its ``arguments``, sent right before the first
    flight-software step at or after ``time_s``. The program declares the
    commands it takes; the run checks them before it starts."""

    time_s: float  # [s] from the scenario's start
    name: str
    arguments: list = field(default_factory=list)  # [-] numbers, in the units the program expects

    def validate(self, where: str, duration_s: float) -> None:
        _require(_number(self.time_s) and 0.0 <= self.time_s <= duration_s,
                 f"{where}: time_s must be inside the scenario (0 to {duration_s:g} s)")
        _require(isinstance(self.name, str) and _COMMAND_NAME.fullmatch(self.name) is not None,
                 f"{where}: name {self.name!r} must be letters, digits, '_' and '.', starting with a letter")
        _require(isinstance(self.arguments, list) and len(self.arguments) <= MAX_COMMAND_ARGUMENTS
                 and all(_number(a) for a in self.arguments),
                 f"{where}: arguments must be a list of at most {MAX_COMMAND_ARGUMENTS} finite numbers")


@dataclass
class SilSetup:
    """What a SIL run of one spacecraft is judged on, the faults it is
    run with and the commands its program gets (FSW review slices SW-11,
    SW-14 and SW-19). Each criterion is
    ``metric(signal) comparator limit`` on a series of
    :data:`SIL_SIGNALS`, its window in seconds from the scenario's start.
    Each fault is a :class:`SilFault`, each command a :class:`SilCommand`."""

    spacecraft: str
    criteria: list = field(default_factory=list)  # list[CriterionConfig]
    requirement: str = ""  # the user's own requirement ID or text
    faults: list = field(default_factory=list)  # list[SilFault]
    commands: list = field(default_factory=list)  # list[SilCommand]

    def validate(self, where: str, spacecraft_by_name: dict, duration_s: float) -> None:
        _require(self.spacecraft in spacecraft_by_name, f"{where}: no spacecraft {self.spacecraft!r}")
        _text(self.requirement, where, "requirement")
        _require(all(isinstance(items, list) for items in (self.criteria, self.faults, self.commands)),
                 f"{where}: criteria, faults and commands must be lists")
        _require(bool(self.criteria) or bool(self.faults) or bool(self.commands),
                 f"{where}: give at least one criterion, fault or command (else the entry does nothing)")
        for k, criterion in enumerate(self.criteria):
            here = f"{where}.criteria[{k}]"
            _require(isinstance(criterion, CriterionConfig), f"{here} must be an object")
            criterion.validate(here, duration_s)
            _require(criterion.signal in SIL_SIGNALS,
                     f"{here}: signal {criterion.signal!r} must be one of {', '.join(SIL_SIGNALS)}")
            _require(criterion.metric in SIL_METRICS,
                     f"{here}: metric {criterion.metric!r} needs a bench; a SIL run gives {', '.join(SIL_METRICS)}")
            _require(criterion.scale == "", f"{here}: a SIL criterion has no scale (use wheel_speed_fraction)")
        for k, fault in enumerate(self.faults):
            _require(isinstance(fault, SilFault), f"{where}.faults[{k}] must be an object")
            fault.validate(f"{where}.faults[{k}]", duration_s)
        for k, command in enumerate(self.commands):
            _require(isinstance(command, SilCommand), f"{where}.commands[{k}] must be an object")
            command.validate(f"{where}.commands[{k}]", duration_s)


@dataclass
class FirmwareConfig:
    """The section: its version, the projects and the SIL criteria."""

    version: int = FIRMWARE_VERSION
    projects: list = field(default_factory=list)  # list[FirmwareProject]
    sil: list = field(default_factory=list)  # list[SilSetup]; written only when there are some (SW-11, SW-14)

    def sil_setup(self, spacecraft: str) -> SilSetup | None:
        return next((c for c in self.sil if c.spacecraft == spacecraft), None)

    def project(self, project_id: str) -> FirmwareProject | None:
        return next((p for p in self.projects if p.id == project_id), None)

    def validate(self, scenario) -> None:
        _require(self.version == FIRMWARE_VERSION,
                 f"firmware.version {self.version!r}: this version reads version {FIRMWARE_VERSION}")
        by_name = {sc.name: sc for sc in scenario.spacecraft}
        ids = []
        for k, project in enumerate(self.projects):
            _require(isinstance(project, FirmwareProject), f"firmware.projects[{k}] must be an object")
            project.validate(f"firmware.projects[{k}] ({getattr(project, 'id', '?')})", by_name)
            ids.append(project.id)
        _require(len(ids) == len(set(ids)), "firmware: a project id is used more than once")
        attitude = [p.spacecraft for p in self.projects if p.is_attitude()]
        _require(len(attitude) == len(set(attitude)),
                 "firmware: a spacecraft has more than one attitude flight-software project")
        _require(isinstance(self.sil, list), "firmware.sil must be a list")
        duration_s = scenario.sim_settings.duration_days * 86400.0  # [s]
        for k, checks in enumerate(self.sil):
            _require(isinstance(checks, SilSetup), f"firmware.sil[{k}] must be an object")
            checks.validate(f"firmware.sil[{k}]", by_name, duration_s)
        names = [c.spacecraft for c in self.sil]
        _require(len(names) == len(set(names)), "firmware.sil: a spacecraft has more than one entry")


def source_folder(project: FirmwareProject, scenario_path: str | Path | None) -> Path:
    """The project's source folder on this computer: ``source.folder``
    relative to the scenario file's folder, or as written when absolute."""
    folder = Path(project.source.folder)
    if folder.is_absolute() or scenario_path is None:
        return folder
    return (Path(scenario_path).parent / folder).resolve()


def folder_text(folder: str | Path, scenario_path: str | Path | None) -> str:
    """What ``source.folder`` holds for ``folder``: relative (with "/")
    when it is inside the scenario's folder or a sibling of it, else
    absolute (design section 13.2)."""
    folder = Path(folder).resolve()
    if scenario_path is None:
        return folder.as_posix()
    home = Path(scenario_path).resolve().parent
    if folder.is_relative_to(home):
        return folder.relative_to(home).as_posix() or "."
    if home.parent != home and folder.is_relative_to(home.parent):  # a sibling of the scenario's folder
        return PurePosixPath("..", folder.relative_to(home.parent).as_posix()).as_posix()
    return folder.as_posix()


# -- reading and writing ---------------------------------------------------

_DEFAULT_SOURCE = SourceConfig(folder="")
_DEFAULT_CASE = CaseConfig(id="", kind="bench", duration_s=1.0)
_DEFAULT_SEGMENT = SegmentConfig(signal="", kind="hold")


def from_dict(data, where: str, record, records, fields_of) -> FirmwareConfig:
    """The section read from its JSON object, with the scenario loader's
    record builders (so every structural error reads the same)."""
    data = fields_of(data, where)
    projects = []
    items = data.pop("projects", [])
    if not isinstance(items, list):
        from .base import _StructureError

        raise _StructureError(f"{where}.projects must be a list ([...])")
    for k, item in enumerate(items):
        projects.append(_project(item, f"{where}.projects[{k}]", record, records, fields_of))
    data["projects"] = projects
    sil = data.pop("sil", [])
    if not isinstance(sil, list):
        from .base import _StructureError

        raise _StructureError(f"{where}.sil must be a list ([...])")
    entries = []
    for k, item in enumerate(sil):
        here = f"{where}.sil[{k}]"
        item = fields_of(item, here)
        item["criteria"] = records(CriterionConfig, item.pop("criteria", []), f"{here}.criteria")
        item["faults"] = records(SilFault, item.pop("faults", []), f"{here}.faults")
        item["commands"] = records(SilCommand, item.pop("commands", []), f"{here}.commands")
        entries.append(record(SilSetup, item, here))
    data["sil"] = entries
    return record(FirmwareConfig, data, where)


def _project(item, here: str, record, records, fields_of) -> FirmwareProject:
    from .base import _StructureError

    item = fields_of(item, here)
    for name in ("interface", "source"):
        if name not in item:
            raise _StructureError(f"{here}: missing field {name!r}")
    item["interface"] = record(InterfaceRef, item["interface"], f"{here}.interface")
    source = fields_of(item["source"], f"{here}.source")
    source["entry"] = record(EntryConfig, source.get("entry") or {}, f"{here}.source.entry")
    if source.get("build") is not None:
        source["build"] = record(BuildCommands, source["build"], f"{here}.source.build")
    item["source"] = record(SourceConfig, source, f"{here}.source")
    cases = []
    case_items = item.pop("cases", [])
    if not isinstance(case_items, list):
        raise _StructureError(f"{here}.cases must be a list ([...])")
    for c, case in enumerate(case_items):
        where = f"{here}.cases[{c}]"
        case = fields_of(case, where)
        case["criteria"] = records(CriterionConfig, case.pop("criteria", []), f"{where}.criteria")
        case["profile"] = records(SegmentConfig, case.pop("profile", []), f"{where}.profile")
        case["dispersions"] = records(DispersionSpec, case.pop("dispersions", []), f"{where}.dispersions")
        case["faults"] = records(BenchFault, case.pop("faults", []), f"{where}.faults")
        cases.append(record(CaseConfig, case, where))
    item["cases"] = cases
    if item.get("last_build") is not None:
        item["last_build"] = record(LastBuild, item["last_build"], f"{here}.last_build")
    if item.get("bus") is not None:
        item["bus"] = record(BusConfig, item["bus"], f"{here}.bus")
    return record(FirmwareProject, item, here)


def _drop_defaults(item: dict, defaults: dict, keep: tuple[str, ...] = ()) -> dict:
    return {k: v for k, v in item.items() if k in keep or k not in defaults or v != defaults[k]}


def compact(section: dict) -> dict:
    """The saved form of a section (``dataclasses.asdict``): values left at
    their defaults, plant values equal to the plant's defaults (the motor
    drive's, the rods' coil's or the thrusters' valve's), and an unset last build left out
    (design section 13.2)."""
    from dataclasses import asdict

    plant_defaults = {kind: asdict(group.plant()) for kind, group in DEVICE_GROUPS.items()}
    source_defaults = asdict(_DEFAULT_SOURCE)
    case_defaults = asdict(_DEFAULT_CASE)
    segment_defaults = asdict(_DEFAULT_SEGMENT)
    out_projects = []
    for project in section["projects"]:
        project = dict(project)
        source = dict(project["source"])
        entry = _drop_defaults(source.pop("entry"), {"init": "", "reset": "", "step": "", "parse": ""})
        source = _drop_defaults(source, source_defaults, keep=("folder",))
        if entry:
            source["entry"] = entry
        project["source"] = source
        defaults = plant_defaults.get(project["interface"]["kind"]) or asdict(DriveParameters())
        project["plant"] = {k: v for k, v in project["plant"].items() if defaults.get(k) != v}
        cases = []
        for case in project["cases"]:
            case = dict(case)
            case["criteria"] = [_criterion(c) for c in case["criteria"]]
            case["profile"] = [_drop_defaults(s, segment_defaults, keep=("signal", "kind")) for s in case["profile"]]
            case["dispersions"] = [_drop_defaults(d, {"std_deviation": None, "bounds": None})
                                   for d in case["dispersions"]]
            case["faults"] = [_drop_defaults(f, {"start_s": 0.0, "end_s": None, "value": 0.0, "signal": "", "bit": 0,
                                                 "unit": None}) for f in case["faults"]]
            cases.append(_drop_defaults(case, case_defaults, keep=("id", "kind", "duration_s", "criteria")))
        project["cases"] = cases
        if project.get("bus") is not None:
            project["bus"] = _drop_defaults(project["bus"], {"can_id": 0x100, "extended": False, "apid": 0x100})
        project = _drop_defaults(project, {"devices": [], "rate_hz": None, "plant": {}, "cases": [],
                                           "last_build": None, "bus": None})
        out_projects.append(project)
    out = {"version": section["version"], "projects": out_projects}
    fault_defaults = {"signal": "", "start_s": 0.0, "end_s": None, "value": 0.0, "steps": 1, "seed": 0}
    sil = [_drop_defaults(dict(entry, criteria=[_criterion(c) for c in entry["criteria"]],
                               faults=[_drop_defaults(f, fault_defaults) for f in entry["faults"]],
                               commands=[_drop_defaults(c, {"arguments": []}) for c in entry["commands"]]),
                          {"requirement": "", "criteria": [], "faults": [], "commands": []})
           for entry in section.get("sil", [])]
    if sil:
        out["sil"] = sil
    return out


def _criterion(criterion: dict) -> dict:
    return _drop_defaults(criterion, {"unit": "", "scale": "", "window": None, "options": {}})


# -- references (schema.references) -----------------------------------------

def references(section: FirmwareConfig | None, name: str) -> list[str]:
    """The paths in the section that name the spacecraft ``name``."""
    if section is None:
        return []
    return ([f"firmware.projects[{k}].spacecraft" for k, p in enumerate(section.projects) if p.spacecraft == name]
            + [f"firmware.sil[{k}].spacecraft" for k, c in enumerate(section.sil) if c.spacecraft == name])


def rename(section: FirmwareConfig | None, old_name: str, new_name: str) -> int:
    """Renames the spacecraft ``old_name`` in the section; the count."""
    if section is None:
        return 0
    count = 0
    for item in [*section.projects, *section.sil]:
        if item.spacecraft == old_name:
            item.spacecraft = new_name
            count += 1
    return count


# ---- the section in a scenario ---------------------------------------------------------------------------------

def validate_section(section, scenario) -> None:
    """Check the scenario's ``firmware`` section; None (no section) passes."""
    if section is None:
        return
    _require(isinstance(section, FirmwareConfig), "firmware must be an object")
    section.validate(scenario)


def cut_to_duration(scenario) -> None:
    """After a copy of a scenario got a shorter duration: its SIL commands,
    faults and criteria past the new end are left out, as they have no time
    to act in and the copy would not validate."""
    section = scenario.firmware
    if section is None:
        return
    end_s = scenario.sim_settings.duration_days * 86400.0  # [s]
    kept = [SilSetup(setup.spacecraft, [c for c in setup.criteria if c.window is None or c.window[1] <= end_s],
                     setup.requirement, [f for f in setup.faults if f.start_s < end_s],
                     [c for c in setup.commands if c.time_s <= end_s]) for setup in section.sil]
    scenario.firmware = FirmwareConfig(section.version, section.projects,
                                       [s for s in kept if s.criteria or s.faults or s.commands])


def compact_into(data: dict) -> None:
    """In a scenario's ``asdict`` data: leave out ``firmware`` when it is
    None, else write its compact form (:func:`compact`)."""
    if data.get("firmware") is None:
        data.pop("firmware", None)
    else:
        data["firmware"] = compact(data["firmware"])


def section_from_dict(data, record, records, fields_of):
    """The ``firmware`` section of a scenario file, or None without one."""
    return None if data is None else from_dict(data, "firmware", record, records, fields_of)
