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
"""The magnetometer interface, version 1 (slice FIL-32, phase P2d of
design section 15.1). The firmware processes one three-axis
magnetometer: it turns the converter's raw counts into the calibrated
field in the body frame and says whether it is valid.

The configuration holds the calibration: each axis's tesla per count,
the offset (in the sensor frame) and the sensor-to-body rotation
``dcm_BS``, row by row. Status bits of ``status_flags``: see
:data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"saturated": 0, "implausible": 1, "stale": 2, "internal_fault": 5}
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_TAM_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items())

MAGNETOMETER_V1 = register(Interface(
    kind="magnetometer",
    version=1,
    title="Magnetometer, version 1",
    prefix="tam",
    description=("A three-axis magnetometer's processing: the converter's raw counts in; the calibrated field "
                 "in the body frame and its validity out."),
    default_rate_hz=10.0,  # [Hz]
    min_rate_hz=1.0,  # [Hz]
    max_rate_hz=1000.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "1 000 000 to 1 000 000 000"),
        Signal("lsb_T", "float", "[T]", "Each axis's field per count", "more than 0", count=3),
        Signal("offset_T", "float", "[T]", "The calibration's offset in the sensor frame: subtract it", count=3),
        Signal("dcm_BS", "float", "[-]", "The sensor-to-body rotation, row by row", count=9),
        Signal("field_min_T", "float", "[T]", "The weakest plausible field's magnitude", "0 or more"),
        Signal("field_max_T", "float", "[T]", "The strongest plausible field's magnitude", "more than field_min_T"),
        Signal("range_counts", "int32_t", "[-]", "The converter's full scale: a count at +/- it is saturated",
               "more than 0"),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("field_counts", "int32_t", "[-]", "Each axis's raw count in the sensor frame", count=3),
        Signal("sample_count", "uint32_t", "[-]", "The converter's sample counter: one more for each new sample"),
    ),
    outputs=(
        Signal("field_B_T", "float", "[T]", "The calibrated field in the body frame", count=3),
        Signal("valid", "uint32_t", "[-]", "1: field_B_T holds the field; 0: it does not", "0 or 1"),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 saturated, 1 implausible magnitude, 2 stale sample, "
               "5 internal fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: Basilisk's magnetometer samples the field at the step's time, with its "
        "noise, bias and limit; the bench turns its output into counts; the firmware calibrates them, and the "
        "bench compares the result with the truth of that time.",
        "A count is the sensor-frame field divided by lsb_T, rounded and held within +/- range_counts.",
        "Each output must be written in each step, or the step counts as not written.",
    ),
    constants=CONSTANTS,
))
