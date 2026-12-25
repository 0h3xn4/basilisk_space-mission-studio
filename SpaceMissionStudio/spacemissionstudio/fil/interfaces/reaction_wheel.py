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
"""The reaction-wheel interface, version 1 (slice FIL-13; design
section 8.2). The firmware sits where the wheel's own controller sits:
between the spacecraft's torque command and the motor's power stage.

Status bits of ``status_flags`` (design section 8.2): see :data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"overspeed": 0, "overcurrent": 1, "undervoltage": 2, "over_temperature": 3,
               "command_timeout": 4, "internal_fault": 5}
#: ``cmd_mode`` values.
CMD_IDLE, CMD_TORQUE, CMD_SPEED = 0, 1, 2
#: ``drive_mode`` values.
DRIVE_OFF, DRIVE_CURRENT, DRIVE_VOLTAGE = 0, 1, 2
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_RW_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + (
    ("FIL_RW_CMD_IDLE", f"{CMD_IDLE}u", "cmd_mode"), ("FIL_RW_CMD_TORQUE", f"{CMD_TORQUE}u", "cmd_mode"),
    ("FIL_RW_CMD_SPEED", f"{CMD_SPEED}u", "cmd_mode"), ("FIL_RW_DRIVE_OFF", f"{DRIVE_OFF}u", "drive_mode"),
    ("FIL_RW_DRIVE_CURRENT", f"{DRIVE_CURRENT}u", "drive_mode"),
    ("FIL_RW_DRIVE_VOLTAGE", f"{DRIVE_VOLTAGE}u", "drive_mode"))

REACTION_WHEEL_V1 = register(Interface(
    kind="reaction_wheel",
    version=1,
    title="Reaction wheel, version 1",
    prefix="rw",
    description=("The wheel's own controller: the spacecraft's torque or speed command, the measured speed, "
                 "count, current, bus voltage and temperature in; the motor drive's mode and its current or "
                 "voltage set point out."),
    default_rate_hz=100.0,  # [Hz]
    min_rate_hz=10.0,  # [Hz]
    max_rate_hz=10000.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps", "100 000 to 100 000 000"),
        Signal("kt_Nm_per_A", "float", "[N*m/A]", "Torque constant of the motor", "more than 0"),
        Signal("ke_V_s_per_rad", "float", "[V*s/rad]", "Back-EMF constant of the motor", "more than 0"),
        Signal("winding_resistance_ohm", "float", "[ohm]", "Winding resistance", "more than 0"),
        Signal("winding_inductance_H", "float", "[H]", "Winding inductance", "0 or more"),
        Signal("current_max_A", "float", "[A]", "The driver's current limit", "more than 0"),
        Signal("wheel_inertia_kg_m2", "float", "[kg*m^2]", "The wheel's spin inertia (the wheel's Js)",
               "more than 0"),
        Signal("speed_max_rad_s", "float", "[rad/s]", "The wheel's speed limit (Omega_max)", "more than 0"),
        Signal("torque_max_Nm", "float", "[N*m]", "The wheel's torque limit (u_max)", "more than 0"),
        Signal("encoder_counts_per_rev", "uint32_t", "[counts]", "Encoder counts per revolution", "1 to 2^20"),
        Signal("wheel_index", "uint32_t", "[-]", "The wheel's place in the spacecraft's list of wheels", "0 to 15"),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("cmd_mode", "uint32_t", "[-]", "The command: 0 idle, 1 torque, 2 speed", "0 to 2"),
        Signal("cmd_seq", "uint32_t", "[-]", "Counts up by one at each new command; a frozen value means "
               "no new command"),
        Signal("cmd_torque_Nm", "float", "[N*m]", "The torque command (mode 1)"),
        Signal("cmd_speed_rad_s", "float", "[rad/s]", "The speed command (mode 2)"),
        Signal("speed_meas_rad_s", "float", "[rad/s]", "The measured wheel speed (the encoder)"),
        Signal("encoder_count", "uint32_t", "[counts]", "The wheel angle in counts, modulo 2^32"),
        Signal("current_meas_A", "float", "[A]", "The measured motor current at the end of the last step"),
        Signal("bus_voltage_V", "float", "[V]", "The bus voltage", "0 or more"),
        Signal("temperature_degC", "float", "[degC]", "The motor temperature"),
        Signal("reserved_0", "uint32_t", "[-]", "Always 0; keeps the struct free of padding"),
    ),
    outputs=(
        Signal("drive_mode", "uint32_t", "[-]", "0 off (the bridge is open, the wheel coasts), 1 current "
               "control, 2 voltage control", "0 to 2"),
        Signal("current_cmd_A", "float", "[A]", "The current set point (mode 1)"),
        Signal("voltage_cmd_V", "float", "[V]", "The winding voltage (mode 2)"),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 overspeed, 1 overcurrent, 2 undervoltage, "
               "3 over-temperature, 4 command timeout, 5 internal fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("speed_est_rad_s", "float", "[rad/s]", "The firmware's own speed estimate"),
        Signal("torque_est_Nm", "float", "[N*m]", "The firmware's own torque estimate"),
        Signal("config_echo_kt_Nm_per_A", "float", "[N*m/A]", "The torque constant the firmware uses; the "
               "report notes a difference from the configuration"),
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: the simulation writes the inputs (the state at the start of the step), the "
        "firmware computes its outputs, the plant applies them over the step. That is one device step of "
        "latency from measurement to actuation, as on hardware with a sample-and-hold.",
        "Each output must be written in each step, or the step counts as not written.",
        "Physical signals are float (32 bits), the type of a Cortex-M4F or M7 FPU; time is uint64_t [ns].",
    ),
    constants=CONSTANTS,
))
