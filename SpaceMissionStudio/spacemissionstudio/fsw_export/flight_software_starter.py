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
"""The start of a flight software in C that flies the spacecraft (decision
CFT-2): the files in ``templates/flight_software``, and two that are made for
the spacecraft. ``mission_config.h`` has the values that the user changes, and
``fsw_adapter.c`` connects the flight software to the simulation's ports.

The New Firmware Test wizard offers it (:mod:`..fil.starter`) for a spacecraft
with the hardware that it needs (:func:`missing`).
"""

from __future__ import annotations

import math

import numpy as np

from .generate import _TEMPLATES, _c_string, _comment
from .model import FswCapture, decode

FOLDER = _TEMPLATES / "flight_software"
#: The name of the program in a run, and the one command that it takes.
NAME = "flight software in C"
MAX_WHEELS, MAX_RODS, MAX_SUN_SENSORS = 12, 12, 32  # as in templates/flight_software/spacecraft.h
_MIN_WHEELS = 3
_FASTEST_SLEW_DEG_S = 0.3  # [deg/s]
_BANDWIDTH_RAD_S = 0.05  # [rad/s] at a step of 1 s or less
_ARCSEC = math.radians(1.0 / 3600.0)  # [rad]


def missing(spacecraft) -> list[str]:
    """The hardware that the flight software needs and ``spacecraft`` does
    not have; empty when it can fly."""
    sensors = {sensor.kind for sensor in spacecraft.sensors}
    wheels = [a for a in spacecraft.actuators if a.kind == "reaction_wheel"]
    found = []
    if "star_tracker" not in sensors:
        found.append("a star tracker")
    if "imu" not in sensors:
        found.append("an IMU")
    if len(wheels) < _MIN_WHEELS:
        found.append(f"{_MIN_WHEELS} reaction wheels or more")
    if len(wheels) > MAX_WHEELS:
        found.append(f"{MAX_WHEELS} reaction wheels or fewer")
    return found


def files(scenario, capture: FswCapture) -> dict[str, str]:
    """The files of the flight software of ``capture``'s spacecraft, by name."""
    spacecraft = next(sc for sc in scenario.spacecraft if sc.name == capture.spacecraft)
    lacking = missing(spacecraft)
    if lacking:
        raise ValueError(f"{spacecraft.name} needs {' and '.join(lacking)} for this flight software")
    ports = _Ports(capture)
    config = _config(scenario, spacecraft, capture)
    texts = {path.name: path.read_text(encoding="utf-8") for path in sorted(FOLDER.iterdir(), key=lambda each: each.name)
             if path.suffix in (".c", ".h", ".md")}
    for key, value in config.items():
        texts["mission_config.h"] = texts["mission_config.h"].replace(f"@{key}@", value)
    texts["README.md"] = texts["README.md"].replace("@SPACECRAFT@", _comment(capture.spacecraft))
    for key, value in {**ports.replacements(), "SPACECRAFT": _comment(capture.spacecraft),
                       "NAME": _c_string(f"{NAME} for {capture.spacecraft}"[:63]), "RATE": f"{capture.rate_ns}ULL",
                       "DIGEST": "0" * 64}.items():
        texts["fsw_adapter.c"] = texts["fsw_adapter.c"].replace(f"@{key}@", value)
    return texts


class _Ports:
    """The ports and constants that the flight software uses, by what they carry."""

    def __init__(self, capture: FswCapture):
        self.capture = capture

    def _input(self, message_type: str) -> str:
        """The first port with ``message_type``, a sensor before the others; "" without one."""
        ports = self.capture.sensors + self.capture.inputs
        return next((port.name for port in ports if port.message_type == message_type), "")

    def _output(self, message_type: str) -> str:
        return next((port.name for port in self.capture.outputs if port.message_type == message_type), "")

    def _constant(self, message_type: str) -> str:
        return next((c.name for c in self.capture.constants if c.message_type == message_type), "")

    def replacements(self) -> dict[str, str]:
        """The parts of ``fsw_adapter.c`` that depend on the ports."""
        sun_sensors = [port.name for port in self.capture.sensors if port.message_type == "CSSRawData"][:MAX_SUN_SENSORS]
        rods, rod_config = self._output("MTBCmd"), self._constant("MTBArrayConfig")
        return {
            "VEHICLE": f"fsw_adapter_constant_{self._constant('VehicleConfig')}",
            "WHEELS": f"fsw_adapter_constant_{self._constant('RWArrayConfig')}",
            "SETUP_RODS": _SETUP_RODS.replace("@CONFIG@", f"fsw_adapter_constant_{rod_config}") if rods and rod_config else
            "    /* This spacecraft has no torque rods that the flight software can command. */\n",
            "SETUP_SUN_SENSORS": "".join(f"    copy(fsw_adapter_{name}_nHat_B, data.sun_sensor_normal[{k}]);\n"
                                         for k, name in enumerate(sun_sensors))
            + (f"    data.sun_sensor_count = {len(sun_sensors)};\n" if sun_sensors else "")
            or "    /* This spacecraft has no Sun sensors. */\n",
            "GYRO": self._input("IMUSensor"),
            "STAR_TRACKER": self._input("STSensor"),
            "READ_FIELD": _read(_READ_FIELD, self._input("TAMSensor"), "magnetometer"),
            "READ_POSITION": _read(_READ_POSITION, self._input("NavTrans"), "position"),
            "READ_WHEELS": _read(_READ_WHEELS, self._input("RWSpeed"), "wheel speeds"),
            "READ_SUN_SENSORS": "".join(f"    sensors->sun_sensor_valid[{k}] = fsw_adapter_inputs_written.{name};\n"
                                        f"    sensors->sun_sensor[{k}] = fsw_adapter_inputs.{name}.OutputData;\n"
                                        for k, name in enumerate(sun_sensors))
            or "    /* This spacecraft has no Sun sensors. */\n",
            "WHEEL_COMMAND": self._output("ArrayMotorTorque"),
            "WRITE_RODS": _WRITE_RODS.replace("@PORT@", rods) if rods and rod_config else "",
        }


_SETUP_RODS = """    data.rod_count = smaller(@CONFIG@.numMTB, MAX_RODS);
    for (k = 0; k < data.rod_count; k++) {
        for (i = 0; i < 3; i++) { /* first the x of all rods, then the y, then the z */
            data.rod_axis[k][i] = @CONFIG@.GtMatrix_B[i * @CONFIG@.numMTB + k];
        }
        data.rod_dipole_max_a_m2[k] = @CONFIG@.maxMtbDipoles[k];
    }
"""
_READ_FIELD = """    sensors->magnetometer_valid = fsw_adapter_inputs_written.@PORT@;
    copy(fsw_adapter_inputs.@PORT@.tam_S, sensors->field_t);
"""
_READ_POSITION = """    sensors->position_valid = fsw_adapter_inputs_written.@PORT@;
    copy(fsw_adapter_inputs.@PORT@.r_BN_N, sensors->position_inertial_m);
    copy(fsw_adapter_inputs.@PORT@.v_BN_N, sensors->velocity_inertial_m_s);
"""
_READ_WHEELS = """    sensors->wheel_speed_valid = fsw_adapter_inputs_written.@PORT@;
    for (k = 0; k < software.spacecraft.wheel_count; k++) {
        sensors->wheel_speed_rad_s[k] = fsw_adapter_inputs.@PORT@.wheelSpeeds[k];
    }
"""
_WRITE_RODS = """    for (k = 0; k < software.spacecraft.rod_count; k++) {
        fsw_adapter_outputs.@PORT@.mtbDipoleCmds[k] = commands->rod_dipole_a_m2[k];
    }
    fsw_adapter_outputs_written.@PORT@ = 1;
"""


def _read(text: str, port: str, what: str) -> str:
    return text.replace("@PORT@", port) if port else f"    /* This spacecraft has no {what} for the flight software. */\n"


def _config(scenario, spacecraft, capture: FswCapture) -> dict[str, str]:
    """The values of ``mission_config.h`` that depend on the spacecraft."""
    vehicle = next(c for c in capture.constants if c.message_type == "VehicleConfig")
    inertia = decode(capture.message_types["VehicleConfig"].layout, bytes.fromhex(vehicle.value_hex))["ISCPntB_B"]
    largest = float(np.max(np.linalg.eigvalsh(np.reshape(inertia, (3, 3)))))  # [kg*m^2]
    step = capture.rate_ns * 1.0e-9  # [s]
    capacity = [float(a.params["maxMomentum"]) for a in spacecraft.actuators
                if a.kind == "reaction_wheel" and a.params.get("maxMomentum")]  # [N*m*s]
    slew = min([math.radians(_FASTEST_SLEW_DEG_S)] + [0.5 * min(capacity) / largest] * bool(capacity))  # [rad/s]
    axis, source = _sun_axis(spacecraft)
    tracker = next(s.params for s in spacecraft.sensors if s.kind == "star_tracker")
    gyro = next(s.params for s in spacecraft.sensors if s.kind == "imu")
    return {
        "SPACECRAFT": _comment(spacecraft.name),
        "SUN_AXIS": ", ".join(_number(v) for v in axis), "SUN_AXIS_FROM": source,
        "DETUMBLE_END": _number(math.radians(0.2)), "DETUMBLE_START": _number(max(math.radians(2.0), 4.0 * slew)),
        "BANDWIDTH": _number(min(_BANDWIDTH_RAD_S, _BANDWIDTH_RAD_S / step)), "DAMPING": "0.9", "SLEW": _number(slew),
        "DETUMBLE_GAIN": _number(_detumble_gain(scenario, spacecraft, inertia)), "UNLOAD": "1000.0",
        "TRACKER_NOISE": _number(max(1.0, float(tracker.get("noise_arcsec", 0.0))) * _ARCSEC),
        "TRACKER_RATE": _number(math.radians(1.0)),
        "GYRO_NOISE": _number(max(1.0e-7, float(gyro.get("gyro_noise_rad_s", 0.0)) * math.sqrt(step))),
    }


def _sun_axis(spacecraft) -> tuple[list[float], str]:
    """The body axis that the solar cells look along, and where it comes from."""
    if spacecraft.power is not None and any(spacecraft.power.panel_normal_b or ()):
        axis, source = spacecraft.power.panel_normal_b, "the normal of the solar cells"
    else:
        axis, source = (0.0, 0.0, 1.0), "the body's z axis, because the spacecraft has no solar cells"
    return list(np.asarray(axis, dtype=float) / np.linalg.norm(axis)), source


def _detumble_gain(scenario, spacecraft, inertia) -> float:
    """[N*m*s] The published gain for the orbit at the start (:mod:`..engine.detumble`)."""
    from ..constants import EARTH_GM_M3_S2
    from ..engine.detumble import start_gain
    from ..engine.initial_orbit import orbit_ic_to_rv

    r, v = orbit_ic_to_rv(EARTH_GM_M3_S2, spacecraft.orbit, scenario.epoch_utc, scenario.gravity.central_body)
    return start_gain(EARTH_GM_M3_S2, r, v, inertia)


def _number(value: float) -> str:
    """A number of C with four digits."""
    text = f"{float(value):.4g}"
    return text if any(mark in text for mark in ".en") else f"{text}.0"
