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
"""The heater control interface, version 1 (slice FIL-34, phase P2h of
design section 15.1). The firmware drives the heaters of the
spacecraft's thermal model: a thermistor's temperature and the heater's
current in, each heater's duty out.

Up to :data:`HEATERS_MAX` heaters, in the order of the thermal model's
enabled heaters; ``num_heaters`` says how many there are. Heater ``i``
has its own thermistor on its node; heaters that share a node have the
same ``node_index``, so the firmware can read one thermistor for the
other. Status bits of ``status_flags``: see :data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

HEATERS_MAX = 8  # [-] the array size of the heaters' signals
#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"under_temperature": 0, "over_temperature": 1, "sensor_fault": 2, "power_limit": 3,
               "heater_fault": 4, "internal_fault": 5}
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_HTR_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + (
    ("FIL_HTR_HEATERS_MAX", f"{HEATERS_MAX}u", "the array size of the heaters' signals"),)

HEATER_V1 = register(Interface(
    kind="heater",
    version=1,
    title="Heater control, version 1",
    prefix="htr",
    description=("The thermal model's heaters: each heater's thermistor temperature and current, and the power "
                 "the bus allows, in; each heater's duty out."),
    default_rate_hz=1.0,  # [Hz]
    min_rate_hz=0.01,  # [Hz]
    max_rate_hz=100.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "10 000 000 to 100 000 000 000"),
        Signal("num_heaters", "uint32_t", "[-]", "How many heaters there are; the arrays' first elements", "1 to 8"),
        Signal("stuck_steps", "uint32_t", "[-]", "Steps of the same reading that make a thermistor stuck; 0: no check"),
        Signal("plausible_min_degC", "float", "[degC]", "A reading below it is a broken thermistor"),
        Signal("plausible_max_degC", "float", "[degC]", "A reading above it is a broken thermistor"),
        Signal("max_rate_degC_s", "float", "[degC/s]", "A reading that changes faster is a broken thermistor",
               "more than 0"),
        Signal("fail_safe_duty", "float", "[-]", "The duty of a heater with no thermistor left to read", "0 to 1"),
        Signal("current_fault_fraction", "float", "[-]", "A heater on whose current is below this share of "
               "its power over the bus voltage is broken", "0 to 1"),
        Signal("duty_min", "float", "[-]", "The switch's shortest pulse: a smaller duty is written as 0", "0 to 1"),
        Signal("on_degC", "float", "[degC]", "Each heater's thermostat turns it on below this",
               count=HEATERS_MAX),
        Signal("off_degC", "float", "[degC]", "Each heater's thermostat turns it off above this",
               count=HEATERS_MAX),
        Signal("power_W", "float", "[W]", "Each heater's power at duty 1", count=HEATERS_MAX),
        Signal("limit_low_degC", "float", "[degC]", "The lowest operating temperature of each heater's node",
               count=HEATERS_MAX),
        Signal("limit_high_degC", "float", "[degC]", "The highest operating temperature of each heater's node",
               count=HEATERS_MAX),
        Signal("node_index", "uint32_t", "[-]", "Each heater's node in the thermal model; equal on a shared node",
               count=HEATERS_MAX),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("temperature_degC", "float", "[degC]", "Each heater's thermistor", count=HEATERS_MAX),
        Signal("heater_current_A", "float", "[A]", "Each heater's mean current over the period that ends now",
               count=HEATERS_MAX),
        Signal("bus_voltage_V", "float", "[V]", "The heaters' supply voltage"),
        Signal("power_available_W", "float", "[W]", "The most power all the heaters together may draw"),
    ),
    outputs=(
        Signal("duty", "float", "[-]", "Each heater's duty over the period that starts now", "0 to 1",
               count=HEATERS_MAX),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 under temperature, 1 over temperature, 2 sensor fault, "
               "3 power limit, 4 heater fault, 5 internal fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: the bench reads each thermistor at the step's time and each heater's mean current "
        "over the period that ends now; the firmware sets the duties; the thermal model then runs over the period "
        "with each heater at its duty times its power.",
        "A duty is a mean over the period, as from a pulse-width switch: the heater's node is far slower than the "
        "period. A duty below 0 counts as 0 and above 1 as 1.",
        "Each output must be written in each step, or the step counts as not written.",
    ),
    constants=CONSTANTS,
))
