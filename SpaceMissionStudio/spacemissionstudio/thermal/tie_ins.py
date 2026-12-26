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
"""Tie-ins between the thermal network and the run's own small thermal
models (thermal review R14, decisions TT-01 to TT-05), post-run.

* **A wheel motor feeds a node.** A dissipation whose ``source`` is
  ``wheel:<name>`` (``schema.thermal.WHEEL_SOURCE``) puts the heat that
  the wheel's motor-thermal model (Basilisk ``motorThermal``) gives its
  mount into the node, over time: ``(T_motor - T_ambient) / R`` with the
  run's recorded motor temperature and the wheel's
  ``motor_thermal_ambient_temp_c`` (Basilisk's default 0 °C) and
  ``motor_thermal_ambient_resistance_w_c``. In the long run this is the
  heat the motor makes (friction and the losses of its efficiency). It
  goes into ``Loads.internal_w`` by the dissipation's shares
  (``Network.profiles``) and is reported with the node's dissipation.
* **A thermal sensor reads a node.** A ``sensors`` entry names a thermal
  sensor (``kind`` "thermal", Basilisk ``sensorThermal``) and a node: the
  solve reports, over the case's last orbit, the node's temperature beside
  the sensor's own reading in the run (:class:`SensorReading`), so the
  single-plate sensor model can be checked against the network.

Post-run only: the network does not feed back into the run's models."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..schema import thermal as thermal_schema

_DEFAULT_AMBIENT_C = 0.0  # [degC] motorThermal's own default ambientTemperature (engine.fsw)


@dataclass
class SensorReading:
    """A thermal sensor beside the node it reads, over one window [degC].
    The sensor's values are None when the run did not record it."""

    sensor: str
    node: str
    node_min_c: float
    node_max_c: float
    node_mean_c: float
    sensor_min_c: float | None
    sensor_max_c: float | None
    sensor_mean_c: float | None

    @property
    def difference_k(self) -> float | None:
        """The node's mean minus the sensor's mean [K]."""
        return None if self.sensor_mean_c is None else self.node_mean_c - self.sensor_mean_c

    def row(self, case: str) -> dict:
        """The record table's row (``thermal_sensors``)."""
        return {"case": case, "sensor": self.sensor, "node": self.node, "node_min_c": self.node_min_c,
                "node_max_c": self.node_max_c, "node_mean_c": self.node_mean_c, "sensor_min_c": self.sensor_min_c,
                "sensor_max_c": self.sensor_max_c, "sensor_mean_c": self.sensor_mean_c,
                "difference_k": self.difference_k}


def wheel_heat(result, spacecraft, wheel: str) -> tuple[np.ndarray, np.ndarray] | None:
    """``(time [s], heat [W])`` the motor of reaction wheel ``wheel`` gives
    its mount over the run (module docstring), or None when the run has no
    motor temperature for it."""
    actuator = next((a for a in spacecraft.actuators if a.name == wheel and a.kind == "reaction_wheel"), None)
    if actuator is None or result is None:
        return None
    series = result.series.get(f"{spacecraft.name}.actuator.{wheel}.motor_temperature")
    if series is None or len(series.time_s) == 0:
        return None
    params = actuator.params
    ambient = float(params.get("motor_thermal_ambient_temp_c", _DEFAULT_AMBIENT_C))
    resistance = float(params["motor_thermal_ambient_resistance_w_c"])
    return series.time_s, (series.data[:, 0] - ambient) / resistance


def internal_loads(network, spacecraft, result, time_s: np.ndarray, own_pass: bool = False
                   ) -> tuple[np.ndarray | None, list[str]]:
    """``(internal heat (n, m) [W] on ``time_s``, notes)`` of the network's
    run-following dissipations (``Network.profiles``); None without any. On
    a case's own pass (R6) the run's times do not apply: the run's mean
    heat is used, and a note says so."""
    if not network.profiles:
        return None, []
    internal = np.zeros((len(time_s), len(network.names)))
    notes = []
    for source, share in network.profiles:
        wheel = source[len(thermal_schema.WHEEL_SOURCE):]
        found = wheel_heat(result, spacecraft, wheel)
        if found is None:
            notes.append(f"wheel {wheel}: the run has no motor temperature, so its motor heat is 0 W")
            continue
        times, heat = found
        if own_pass or len(times) < 2:
            mean = float(np.mean(heat))
            internal += mean * share[None, :]
            notes.append(f"wheel {wheel}: motor heat {mean:.3g} W, the run's mean (this case flies its own pass)"
                         if own_pass else f"wheel {wheel}: motor heat {mean:.3g} W")
        else:
            profile = np.interp(time_s, times, heat)
            internal += profile[:, None] * share[None, :]
            notes.append(f"wheel {wheel}: motor heat from the run, {float(np.min(profile)):.3g} to "
                         f"{float(np.max(profile)):.3g} W (mean {float(np.mean(profile)):.3g} W)")
    return internal, notes


def sensor_readings(case, thermal, spacecraft, result, window: slice, own_pass: bool = False
                    ) -> list[SensorReading]:
    """Each ``sensors`` entry of section ``thermal`` beside its node over
    ``window`` (the case's samples; its last orbit). The sensor's reading
    is the run's over the same span of time, or over the whole run when the
    case flies its own pass."""
    readings = []
    for item in thermal.sensors:
        if item.node not in case.network.names:
            continue
        times = case.time_s[window]
        node = case.temperature_c(item.node)[window]
        low = high = mean = None
        series = None if result is None else result.series.get(f"{spacecraft.name}.sensor.{item.name}")
        if series is not None and len(series.time_s):
            values = series.data[:, 0]
            if not own_pass and len(times):
                inside = (series.time_s >= times[0]) & (series.time_s <= times[-1])
                values = values[inside] if np.any(inside) else np.interp(times, series.time_s, series.data[:, 0])
            low, high, mean = float(np.min(values)), float(np.max(values)), float(np.mean(values))
        readings.append(SensorReading(item.name, item.node, float(np.min(node)), float(np.max(node)),
                                      float(np.mean(node)), low, high, mean))
    return readings
