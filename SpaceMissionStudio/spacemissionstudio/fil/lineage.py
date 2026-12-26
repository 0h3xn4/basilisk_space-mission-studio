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
"""What made each series of a firmware test (design section 14, slice
FIL-23): the lineage of the bench's and the closed loop's signals, in the
records of :mod:`..engine.lineage`.

* The firmware's outputs and telemetry: ``external_program``, with the
  program's SHA-256, the port group and the field.
* The inputs that the case's profile or the flight software sets: the
  device model (``sms_module``, ``fil.bench`` or ``fil.closed_loop``).
* The motor drive's series: ``sms_module``, ``fil.plants.wheel_drive``.
* The wheel's own speed and the encoder's: ``basilisk_message``.
* The host's timing: the bridge (``sms_module``, ``fil.device_bridge``).
"""

from __future__ import annotations

from ..engine.lineage import SeriesLineage

_DRIVE = ("motor_current_A", "motor_current_mean_A", "motor_torque_Nm", "motor_voltage_V", "electric_power_W",
          "bus_current_A", "drive_limits", "current_limited")
_TIMING = ("step_time_us", "round_trip_us", "dropped", "unwritten")
_DOCS = "docs/user-manual/firmware-in-the-loop.md"


def _base(name: str) -> str:
    """The signal without a closed loop's ``.<wheel>`` or a telemetry index."""
    return name.split(".", 1)[0].split("[", 1)[0]


def signal_lineage(name: str, interface, program_sha256: str, device: str, closed_loop: bool = False) -> SeriesLineage:
    """The lineage of one recorded signal ``name`` of ``device``'s run."""
    signal = _base(name)
    groups = {group: {s.name for s in interface.signals(group)} for group in ("inputs", "outputs", "telemetry")}
    model = "fil.closed_loop.WheelFirmware" if closed_loop else "fil.bench.Device"
    if signal in groups["outputs"] or signal in groups["telemetry"]:
        group = "outputs" if signal in groups["outputs"] else "telemetry"
        return SeriesLineage("external_program", f"{interface.kind} firmware", device, group, signal,
                             function="fil.device_bridge.DeviceLink.step", docs=_DOCS, program_sha256=program_sha256)
    if signal in _DRIVE:
        return SeriesLineage("sms_module", "fil.plants.wheel_drive.MotorDrive", device, field=signal,
                             function="fil.plants.wheel_drive.MotorDrive.step", docs=_DOCS)
    if signal == "wheel_speed_rad_s":
        return SeriesLineage("basilisk_message", "reactionWheelStateEffector.ReactionWheelStateEffector",
                             message="rwSpeedOutMsg", field="wheelSpeeds", units="rad/s", docs=_DOCS)
    if signal == "speed_meas_rad_s":
        return SeriesLineage("basilisk_message", "encoder.Encoder", message="rwSpeedOutMsg", field="wheelSpeeds",
                             units="rad/s", docs=_DOCS)
    if signal in _TIMING:
        return SeriesLineage("sms_module", "fil.device_bridge.DeviceLink", device, field=signal,
                             function="fil.device_bridge.DeviceLink.step", docs=_DOCS)
    if signal == "pointing_error_deg":
        return SeriesLineage("sms_module", model, field=signal, units="deg", function="fil.closed_loop."
                             "pointing_error_deg", note="4 atan |sigma_BR| of the guidance message", docs=_DOCS)
    return SeriesLineage("sms_module", model, device, "inputs", signal, docs=_DOCS,
                         note="the flight software's command" if closed_loop else "the case's profile")


def series_lineage(names, interface, program_sha256: str, device: str, closed_loop: bool = False) -> dict:
    """``{name: lineage dict}`` for each recorded signal but the time."""
    return {name: signal_lineage(name, interface, program_sha256, device, closed_loop).to_dict()
            for name in names if name != "time_s"}


__all__ = ["series_lineage", "signal_lineage"]
