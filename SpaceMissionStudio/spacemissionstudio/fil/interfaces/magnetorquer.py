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
"""The magnetorquer interface, version 1 (slice FIL-30, phase P2a of
design section 15.1). The firmware is the torque rods' driver: it turns
the dipole the attitude software asks of each rod into the PWM duty and
polarity of the rod's H-bridge, or into a coil current set point for a
driver with its own current loop.

Up to :data:`RODS_MAX` rods, one array element each; ``num_rods`` in the
configuration says how many are fitted. Status bits of ``status_flags``:
see :data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

RODS_MAX = 3  # [-] the array size of each per-rod signal
#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"saturation": 0, "overcurrent": 1, "undervoltage": 2, "over_temperature": 3,
               "command_timeout": 4, "internal_fault": 5}
#: ``drive_mode`` values.
DRIVE_OFF, DRIVE_PWM, DRIVE_CURRENT = 0, 1, 2
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_MTB_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + (
    ("FIL_MTB_RODS_MAX", f"{RODS_MAX}u", "the array size of each per-rod signal"),
    ("FIL_MTB_DRIVE_OFF", f"{DRIVE_OFF}u", "drive_mode"), ("FIL_MTB_DRIVE_PWM", f"{DRIVE_PWM}u", "drive_mode"),
    ("FIL_MTB_DRIVE_CURRENT", f"{DRIVE_CURRENT}u", "drive_mode"))

MAGNETORQUER_V1 = register(Interface(
    kind="magnetorquer",
    version=1,
    title="Magnetorquer, version 1",
    prefix="mtb",
    description=("The torque rods' driver: the dipole command of each rod, the measured magnetic field, the bus "
                 "voltage, the coil currents and the temperature in; the PWM duty and polarity or the coil "
                 "current set point of each rod out."),
    default_rate_hz=50.0,  # [Hz]
    min_rate_hz=1.0,  # [Hz]
    max_rate_hz=10000.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "100 000 to 1 000 000 000"),
        Signal("num_rods", "uint32_t", "[-]", "How many rods are fitted; the arrays' first elements", "1 to 3"),
        Signal("dipole_per_amp_Am2_per_A", "float", "[A*m^2/A]", "Each rod's dipole per ampere of coil current "
               "(below saturation)", "more than 0", count=RODS_MAX),
        Signal("coil_resistance_ohm", "float", "[ohm]", "The coil's resistance at 20 degC", "more than 0"),
        Signal("coil_inductance_H", "float", "[H]", "The coil's inductance", "0 or more"),
        Signal("resistance_tempco_per_K", "float", "[1/K]", "The resistance's change per kelvin (copper: "
               "0.00393)", "0 or more"),
        Signal("current_max_A", "float", "[A]", "The driver's current limit", "more than 0"),
        Signal("dipole_max_Am2", "float", "[A*m^2]", "Each rod's largest dipole (the scenario's "
               "max_dipole_a_m2)", "more than 0", count=RODS_MAX),
        Signal("pwm_frequency_hz", "float", "[Hz]", "The H-bridge's PWM frequency, for the firmware's timer",
               "more than 0"),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("cmd_seq", "uint32_t", "[-]", "Counts up by one at each new command; a frozen value means "
               "no new command"),
        Signal("dipole_cmd_Am2", "float", "[A*m^2]", "The dipole the attitude software asks of each rod",
               count=RODS_MAX),
        Signal("field_meas_T", "float", "[T]", "The magnetometer's field in the body frame", count=3),
        Signal("bus_voltage_V", "float", "[V]", "The bus voltage", "0 or more"),
        Signal("coil_current_meas_A", "float", "[A]", "Each coil's measured current at the end of the last step",
               count=RODS_MAX),
        Signal("temperature_degC", "float", "[degC]", "The rods' temperature"),
    ),
    outputs=(
        Signal("drive_mode", "uint32_t", "[-]", "0 off (the bridges are open), 1 PWM duty and polarity, "
               "2 coil current set point", "0 to 2"),
        Signal("duty", "float", "[-]", "The PWM duty of each rod (mode 1)", "0 to 1", count=RODS_MAX),
        Signal("polarity", "int32_t", "[-]", "The H-bridge's direction of each rod (mode 1): +1, -1 or 0 (off)",
               "-1 to 1", count=RODS_MAX),
        Signal("current_cmd_A", "float", "[A]", "The coil current set point of each rod (mode 2)",
               count=RODS_MAX),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 saturation, 1 overcurrent, 2 undervoltage, "
               "3 over-temperature, 4 command timeout, 5 internal fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("dipole_est_Am2", "float", "[A*m^2]", "The firmware's own estimate of each rod's dipole",
               count=RODS_MAX),
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: the simulation writes the inputs (the state at the start of the step), the "
        "firmware computes its outputs, the coils follow them over the step. That is one device step of "
        "latency from command to dipole.",
        "The plant averages the PWM: the coil sees polarity * duty * bus voltage. The coil's resistance "
        "follows the temperature.",
        "Each output must be written in each step, or the step counts as not written.",
        "Rods past num_rods are not fitted: their outputs are read but have no effect.",
    ),
    constants=CONSTANTS,
))
