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
"""The power control interface, version 1 (slice FIL-33, phase P2g of
design section 15.1). The firmware controls a battery-dominated bus: it
sets the battery's charge current and switches the solar array's
sections, from the cells' voltages, the currents and the battery's
temperature.

Up to :data:`CELLS_MAX` cells in series and :data:`SECTIONS_MAX` array
sections; ``num_cells`` and ``num_sections`` say how many are fitted.
``array_switch`` and ``sections_on`` hold one bit per section, section 0
in bit 0. Status bits of ``status_flags``: see :data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

CELLS_MAX = 8  # [-] the array size of the cells' voltages
SECTIONS_MAX = 8  # [-] the bits of the array's switch word
#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"overvoltage": 0, "undervoltage": 1, "temperature": 2, "imbalance": 3, "shunt_overload": 4,
               "internal_fault": 5, "sensor_fault": 6}
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_PCU_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + (
    ("FIL_PCU_CELLS_MAX", f"{CELLS_MAX}u", "the array size of the cells' voltages"),
    ("FIL_PCU_SECTIONS_MAX", f"{SECTIONS_MAX}u", "the bits of the array's switch word"))

POWER_V1 = register(Interface(
    kind="power",
    version=1,
    title="Power control, version 1",
    prefix="pcu",
    description=("A battery-dominated bus's charge control: the cells' voltages, the currents and the battery's "
                 "temperature in; the charge current set point and the solar array's switches out."),
    default_rate_hz=10.0,  # [Hz]
    min_rate_hz=1.0,  # [Hz]
    max_rate_hz=1000.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "1 000 000 to 1 000 000 000"),
        Signal("num_cells", "uint32_t", "[-]", "How many cells are in series; the voltages' first elements",
               "1 to 8"),
        Signal("num_sections", "uint32_t", "[-]", "How many array sections there are; the switch word's low bits",
               "1 to 8"),
        Signal("cell_v_max_V", "float", "[V]", "The highest voltage a cell may reach while charging"),
        Signal("cell_v_min_V", "float", "[V]", "The lowest voltage a cell may reach"),
        Signal("charge_current_max_A", "float", "[A]", "The largest charge current", "more than 0"),
        Signal("charge_temp_min_degC", "float", "[degC]", "Below it the battery must not charge"),
        Signal("charge_temp_max_degC", "float", "[degC]", "Above it the battery must not charge"),
        Signal("imbalance_max_V", "float", "[V]", "The largest spread of the cells' voltages", "more than 0"),
        Signal("shunt_power_max_W", "float", "[W]", "The most power the array's shunt may burn", "more than 0"),
        Signal("section_current_A", "float", "[A]", "One section's current in full Sun along the panel's normal",
               "more than 0"),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("cell_voltage_V", "float", "[V]", "Each cell's voltage", count=CELLS_MAX),
        Signal("battery_current_A", "float", "[A]", "The battery's current: more than 0 while it charges"),
        Signal("battery_temp_degC", "float", "[degC]", "The battery's temperature"),
        Signal("bus_voltage_V", "float", "[V]", "The bus voltage: the battery's"),
        Signal("array_current_A", "float", "[A]", "The connected sections' current before the charge limit"),
        Signal("load_current_A", "float", "[A]", "The loads' current"),
        Signal("sections_on", "uint32_t", "[-]", "The sections that are connected, one bit each"),
    ),
    outputs=(
        Signal("charge_current_set_A", "float", "[A]", "The charge current set point: the array gives the loads "
               "and at most this much to the battery", "0 or more"),
        Signal("array_switch", "uint32_t", "[-]", "The sections to connect, one bit each"),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 overvoltage, 1 undervoltage, 2 temperature (no "
               "charging), 3 imbalance, 4 shunt overload, 5 internal fault, 6 sensor fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: Basilisk's simpleSolarPanel gives the array's power at the step's time; the "
        "bench reads the cells and the currents; the firmware sets the charge current and the switches, and "
        "they hold until the next step, when Basilisk's simpleBattery has stored the battery's power.",
        "The array's current goes first to the loads; the battery gets at most charge_current_set_A of the rest, "
        "and the shunt burns what is left over. Without enough array current the battery gives the difference.",
        "Each output must be written in each step, or the step counts as not written.",
    ),
    constants=CONSTANTS,
))
