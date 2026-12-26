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
"""The thruster valve interface, version 1 (slice FIL-31, phase P2b of
design section 15.1). The firmware is the thrusters' valve driver: it
turns the on-time the attitude software asks of each thruster in a
control period into the times its valve opens and closes within the
step.

Up to :data:`THRUSTERS_MAX` thrusters, one array element each;
``num_thrusters`` in the configuration says how many are fitted. A
valve's driver is open from ``open_at_ns`` to ``close_at_ns`` of the
step, both counted from the step's start; a time at or past the step's
end (:data:`NEVER`) is no edge in this step. A valve open at the end of
one step and from 0 in the next stays open. Status bits of
``status_flags``: see :data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

THRUSTERS_MAX = 8  # [-] the array size of each per-thruster signal
NEVER = 0xFFFFFFFF  # open_at_ns or close_at_ns: no edge in this step
#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"saturation": 0, "below_minimum": 1, "command_timeout": 2, "valve_mismatch": 3, "undervoltage": 4,
               "internal_fault": 5}
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_THR_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + (
    ("FIL_THR_THRUSTERS_MAX", f"{THRUSTERS_MAX}u", "the array size of each per-thruster signal"),
    ("FIL_THR_NEVER", "0xFFFFFFFFu", "open_at_ns or close_at_ns: no edge in this step"))

THRUSTER_VALVE_V1 = register(Interface(
    kind="thruster_valve",
    version=1,
    title="Thruster valves, version 1",
    prefix="thr",
    description=("The thrusters' valve driver: the on-time command of each thruster, its valve's position "
                 "switch and the bus voltage in; the times each valve opens and closes within the step out."),
    default_rate_hz=10.0,  # [Hz]
    min_rate_hz=1.0,  # [Hz]
    max_rate_hz=1000.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "1 000 000 to 1 000 000 000"),
        Signal("num_thrusters", "uint32_t", "[-]", "How many thrusters are fitted; the arrays' first elements",
               "1 to 8"),
        Signal("tick_ns", "uint32_t", "[ns]", "The valve driver's timer tick: the plant rounds each edge to it",
               "more than 0; the period is a whole number of ticks"),
        Signal("max_thrust_N", "float", "[N]", "Each thruster's full thrust (the scenario's MaxThrust)",
               "more than 0", count=THRUSTERS_MAX),
        Signal("min_on_time_s", "float", "[s]", "The shortest on-time the valve's maker allows (the minimum "
               "impulse bit)", "0 or more"),
        Signal("open_delay_s", "float", "[s]", "From the driver's open edge to the valve open", "0 or more"),
        Signal("close_delay_s", "float", "[s]", "From the driver's close edge to the valve shut", "0 or more"),
        Signal("on_ramp_s", "float", "[s]", "The thrust's rise from 0 to full once the valve is open",
               "0 or more"),
        Signal("off_ramp_s", "float", "[s]", "The thrust's fall from full to 0 once the valve is shut",
               "0 or more"),
        Signal("pull_in_voltage_V", "float", "[V]", "The lowest bus voltage at which a valve opens", "0 or more"),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("cmd_seq", "uint32_t", "[-]", "Counts up by one at each new command; a frozen value means "
               "no new command"),
        Signal("on_time_cmd_s", "float", "[s]", "The on-time the attitude software asks of each thruster in "
               "this period (THRArrayOnTimeCmdMsgPayload)", "0 or more", count=THRUSTERS_MAX),
        Signal("valve_state", "uint32_t", "[-]", "Each valve's position switch at the step's start: 1 open, "
               "0 shut", "0 or 1", count=THRUSTERS_MAX),
        Signal("bus_voltage_V", "float", "[V]", "The bus voltage", "0 or more"),
    ),
    outputs=(
        Signal("open_at_ns", "uint32_t", "[ns]", "When each valve's driver opens, from the step's start; "
               "FIL_THR_NEVER or later than the step: not in this step", count=THRUSTERS_MAX),
        Signal("close_at_ns", "uint32_t", "[ns]", "When each valve's driver closes, from the step's start; "
               "FIL_THR_NEVER or later than the step: open to the step's end", count=THRUSTERS_MAX),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 saturation, 1 below the minimum on-time, 2 command "
               "timeout, 3 valve mismatch, 4 undervoltage, 5 internal fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("fired_on_time_s", "float", "[s]", "The on-time the firmware fired for each thruster in this "
               "step, after its own corrections", count=THRUSTERS_MAX),
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: the simulation writes the inputs (the state at the start of the step), the "
        "firmware computes its outputs, the valves follow them over the step.",
        "A valve's driver is open from open_at_ns to close_at_ns. Open at the end of one step and from 0 in "
        "the next, it stays open with no gap.",
        "The valve opens open_delay_s after the driver's open edge, if the driver is still open then and the bus "
        "is at least pull_in_voltage_V. It shuts close_delay_s after the close edge. Basilisk's "
        "thrusterDynamicEffector ramps the thrust.",
        "Each output must be written in each step, or the step counts as not written.",
        "Thrusters past num_thrusters are not fitted: their outputs are read but have no effect.",
    ),
    constants=CONSTANTS,
))
