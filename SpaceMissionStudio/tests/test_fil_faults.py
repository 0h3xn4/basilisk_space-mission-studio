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
"""Faults on the wheel bench (firmware-in-the-loop slice FIL-42): the
schema's checks and the fault logic, without a firmware."""

import math

import pytest

from spacemissionstudio.fil.faults import BenchFaults, flip_bit
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.firmware import BenchFault


def test_a_bit_flip_flips_the_word_the_firmware_reads():
    """An integer input flips as uint32, a float input in its float32 bits."""
    assert flip_bit("cmd_seq", 5, 1) == 7 and flip_bit("cmd_mode", 0, 31) == 2 ** 31
    assert flip_bit("cmd_torque_Nm", 1.0, 31) == -1.0  # the sign bit
    assert flip_bit("cmd_torque_Nm", 0.005, 30) > 1e30  # the top exponent bit


def test_encoder_faults_hold_or_zero_the_readings_and_count_their_steps():
    """Stuck keeps the values of its first step; off reads 0 speed and a
    stopped count. A bias adds to the measured current."""
    faults = BenchFaults([BenchFault("encoder_stuck", start_s=1.0, end_s=2.0),
                          BenchFault("current_bias", start_s=0.0, value=0.1)])
    values = {"speed_meas_rad_s": 3.0, "encoder_count": 10, "current_meas_A": 0.5}
    assert faults.inputs(0.5, values, 0.01) == {"speed_meas_rad_s": 3.0, "encoder_count": 10,
                                                "current_meas_A": pytest.approx(0.6)}
    assert faults.inputs(1.0, values, 0.01)["speed_meas_rad_s"] == 3.0
    later = faults.inputs(1.5, {"speed_meas_rad_s": 9.0, "encoder_count": 99, "current_meas_A": 0.5}, 0.01)
    assert later["speed_meas_rad_s"] == 3.0 and later["encoder_count"] == 10
    assert faults.inputs(2.0, {"speed_meas_rad_s": 9.0, "encoder_count": 99, "current_meas_A": 0.5},
                         0.01)["encoder_count"] == 99
    off = BenchFaults([BenchFault("encoder_off", start_s=0.0)])
    assert off.inputs(0.0, values, 0.01)["speed_meas_rad_s"] == 0.0
    assert [row["steps_applied"] for row in faults.rows()] == [2, 4]


def test_friction_never_reverses_the_wheel_and_a_seized_wheel_is_held():
    """Friction acts against the motion, at most what stops the wheel in
    the step; a seizing fault says when the bench holds the wheel."""
    friction = BenchFaults([BenchFault("friction", start_s=0.0, value=0.02)])
    assert friction.torque(0.0, 0.01, 5.0, 0.01, 0.01) == pytest.approx(0.01 - 0.02)
    assert friction.torque(0.0, 0.0, 0.001, 0.01, 0.01) == pytest.approx(-0.001)  # just stops it
    assert friction.torque(0.0, 0.01, 0.0, 0.01, 0.01) == 0.01  # at rest: no drag
    assert not math.isnan(friction.torque(0.0, 0.0, -0.001, 0.01, 0.01))
    seized = BenchFaults([BenchFault("seized", start_s=1.0)])
    assert not seized.seized(0.5) and seized.seized(1.0) and seized.seized(9.0)
    assert seized.torque(1.0, 0.03, 5.0, 0.01, 0.01) == 0.03  # the bench holds it, not a torque
    assert seized.rows()[0]["steps_applied"] == 2


@pytest.mark.parametrize("fault, message", [
    (BenchFault("melted"), "kind 'melted'"),
    (BenchFault("seized", start_s=9.0), "start_s must be inside"),
    (BenchFault("friction", value=-1.0), "cannot be negative"),
    (BenchFault("bit_flip", signal="time_ns"), "signal 'time_ns'"),
    (BenchFault("bit_flip", signal="cmd_seq", bit=32), "bit must be 0 to 31"),
    (BenchFault("bit_flip", signal="cmd_seq", end_s=2.0), "lasts one step"),
    (BenchFault("seized", signal="cmd_seq"), "for a bit_flip only"),
])
def test_the_schema_refuses_a_fault_it_cannot_run(fault, message):
    """Each bad fault is refused with its own reason."""
    with pytest.raises(ScenarioValidationError, match=message):
        fault.validate("case", 5.0)


def test_the_report_names_each_fault_and_its_steps():
    """The report and the terminal summary give each fault in words."""
    from spacemissionstudio.fil.report import fault_text

    rows = BenchFaults([BenchFault("seized", start_s=2.0), BenchFault("current_bias", start_s=0.0, end_s=1.0, value=0.05),
                        BenchFault("bit_flip", start_s=1.5, signal="cmd_torque_Nm", bit=30)]).rows()
    assert [fault_text(r) for r in rows] == ["seized from 2 s to the end (0 steps)",
                                             "current_bias 0.05 A from 0 s to 1 s (0 steps)",
                                             "bit 30 of cmd_torque_Nm flipped at 1.5 s (0 steps)"]
