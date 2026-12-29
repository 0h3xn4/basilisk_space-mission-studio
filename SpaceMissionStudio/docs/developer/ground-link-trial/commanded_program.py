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
"""A flight software program for the trial's SIL run: it holds the wheel
torques at zero, and takes one command that sets them. It is started as
the Python starter of an export, whose ``python`` folder must be in
``FSW_PYTHON``."""

import os
import sys

sys.path.insert(0, os.environ["FSW_PYTHON"])
import fsw_ports  # noqa: E402
import sms_sil  # noqa: E402


class FlightSoftware:
    COMMANDS = {"SET_WHEEL_TORQUE": 4}

    def reset(self, inputs, time_s):
        self.torque = [0.0] * 4

    def step(self, inputs, outputs, time_s):
        for wheel, torque in enumerate(self.torque):
            outputs["rwMotorTorque_rwMotorTorqueOutMsg"].motorTorque[wheel] = torque

    def command(self, name, arguments, time_s):
        self.torque = [float(a) for a in arguments]
        sms_sil.event("info", "torque_set", f"at {time_s:g} s")


if __name__ == "__main__":
    sms_sil.main(FlightSoftware, fsw_ports, name="trial")
