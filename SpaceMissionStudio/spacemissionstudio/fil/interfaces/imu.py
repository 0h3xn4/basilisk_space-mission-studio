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
"""The IMU interface, version 1 (slice FIL-32, phase P2e of design
section 15.1). The firmware processes one inertial measurement unit: it
turns the gyros' and accelerometers' raw counts into the body rate and
the acceleration in the body frame and says whether they are valid.

The configuration holds the calibration: each sensor's step per count,
the biases (in the platform frame), the platform-to-body rotation
``dcm_BP``, row by row, and the converters' full scales. Status bits of
``status_flags``: see :data:`STATUS_BITS`.
"""

from __future__ import annotations

from .core import Interface, Signal, register

#: The bits of ``status_flags`` that the test criteria read; bits 8 to 31 are the user's own.
STATUS_BITS = {"saturated": 0, "stale": 1, "device_fault": 2, "internal_fault": 5}
#: The bits of the IMU's own ``imu_status`` word.
IMU_STATUS_BITS = {"gyro_fault": 0, "accel_fault": 1}
#: The header's constants (``fil.codegen.constants``).
CONSTANTS = tuple((f"FIL_IMU_STATUS_{name.upper()}", f"(1u << {bit})", f"status_flags bit {bit}")
                  for name, bit in STATUS_BITS.items()) + tuple(
    (f"FIL_IMU_DEVICE_{name.upper()}", f"(1u << {bit})", f"imu_status bit {bit}")
    for name, bit in IMU_STATUS_BITS.items())

IMU_V1 = register(Interface(
    kind="imu",
    version=1,
    title="IMU, version 1",
    prefix="imu",
    description=("An inertial measurement unit's processing: the gyros' and accelerometers' raw counts in; the "
                 "body rate, the acceleration and their validity out."),
    default_rate_hz=100.0,  # [Hz]
    min_rate_hz=1.0,  # [Hz]
    max_rate_hz=2000.0,  # [Hz]
    config=(
        Signal("rate_ns", "uint64_t", "[ns]", "The device period: the time between two steps",
               "500 000 to 1 000 000 000"),
        Signal("rate_lsb_rad_s", "float", "[rad/s]", "The gyros' rate per count", "more than 0"),
        Signal("accel_lsb_m_s2", "float", "[m/s^2]", "The accelerometers' acceleration per count", "more than 0"),
        Signal("rate_bias_rad_s", "float", "[rad/s]", "The calibration's gyro bias in the platform frame: "
               "subtract it", count=3),
        Signal("accel_bias_m_s2", "float", "[m/s^2]", "The calibration's accelerometer bias in the platform "
               "frame: subtract it", count=3),
        Signal("dcm_BP", "float", "[-]", "The platform-to-body rotation, row by row", count=9),
        Signal("rate_range_counts", "int32_t", "[-]", "The gyros' full scale: a count at +/- it is saturated",
               "more than 0"),
        Signal("accel_range_counts", "int32_t", "[-]", "The accelerometers' full scale", "more than 0"),
        Signal("stale_steps", "uint32_t", "[-]", "Steps without a new sample before the data is stale",
               "1 or more"),
    ),
    inputs=(
        Signal("time_ns", "uint64_t", "[ns]", "Simulation time since the reset"),
        Signal("rate_counts", "int32_t", "[-]", "Each gyro's raw count in the platform frame", count=3),
        Signal("accel_counts", "int32_t", "[-]", "Each accelerometer's raw count in the platform frame", count=3),
        Signal("sample_count", "uint32_t", "[-]", "The IMU's sample counter: one more for each new sample"),
        Signal("imu_status", "uint32_t", "[-]", "The IMU's own status word: bit 0 gyro fault, bit 1 "
               "accelerometer fault; 0 when healthy"),
    ),
    outputs=(
        Signal("rate_B_rad_s", "float", "[rad/s]", "The body rate in the body frame", count=3),
        Signal("accel_B_m_s2", "float", "[m/s^2]", "The acceleration at the IMU, not gravity, in the body frame",
               count=3),
        Signal("valid", "uint32_t", "[-]", "1: the rate and the acceleration hold the IMU's data; 0: they do not",
               "0 or 1"),
        Signal("status_flags", "uint32_t", "[-]", "Bits: 0 saturated, 1 stale sample, 2 the IMU reports a fault, "
               "5 internal fault, 8 to 31 your own"),
    ),
    telemetry=(
        Signal("debug", "float", "[-]", "Your own values: plotted, not judged", count=8),
    ),
    notes=(
        "The order inside a step: Basilisk's imuSensor samples the rate and the change of velocity at the step's "
        "time, with its noise and bias; the bench turns them into counts; the firmware calibrates them, and the "
        "bench compares the result with the truth of that time.",
        "The acceleration is the change of velocity over the last period divided by the period. The IMU's first "
        "sample after the reset reads 0.",
        "Each output must be written in each step, or the step counts as not written.",
    ),
    constants=CONSTANTS,
))
