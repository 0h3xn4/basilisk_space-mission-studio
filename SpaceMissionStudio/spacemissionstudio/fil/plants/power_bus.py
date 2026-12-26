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
"""The power bench's plant (slice FIL-33, design section 15.1 P2g): a
battery-dominated bus, a bottom-balanced string of lithium-ion cells,
the solar array in switched sections, and the kit that runs them on the
sensor bench (:mod:`..sensor_bench`).

Each step, in this order:

1. :meth:`PowerKit.prepare` points the Sun at ``sun_angle_deg`` from the
   panel's normal; Basilisk's ``simpleSolarPanel`` gives the array's
   power, with the shadow;
2. :meth:`PowerKit.inputs` reads the cells, the bus and the currents of
   the period that ends now;
3. the firmware sets the charge current and the switches, and
   :meth:`PowerKit.record` works out the currents of the period that
   starts now and writes the battery's power for Basilisk's
   ``simpleBattery``, which stores it over the period.

The bus model (:class:`Bus`) is SpaceMissionStudio's: a connected
section gives its power over ``section_voltage_V`` as current. That
current goes to the loads first; the battery gets at most the set point
of the rest; the shunt burns what is left. Without enough current the
battery gives the difference. The bus voltage is the battery's: each
cell's open-circuit voltage at its own state of charge plus its
resistance times the current. Cell ``i`` holds ``k_i`` of the mean
capacity; empty together, the smaller cells fill first, so the highest
cell's voltage rises before the mean's.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ...schema.firmware import PowerParameters

#: A lithium-ion cell's open-circuit voltage [V] against its state of charge [-].
OCV_SOC = (0.0, 0.1, 0.2, 0.5, 0.8, 0.9, 1.0)
OCV_V = (3.0, 3.45, 3.55, 3.7, 3.95, 4.05, 4.2)
OVERCHARGE_V_PER_SOC = 2.0  # [V] the rise per state of charge above full: an overcharged cell climbs fast
SOLAR_FLUX_W_M2 = 1361.0  # [W/m^2] at 1 au, as simpleSolarPanel


def open_circuit_V(soc: float) -> float:
    """[V] A cell's open-circuit voltage at ``soc``; above 1 it climbs at
    :data:`OVERCHARGE_V_PER_SOC`."""
    if soc > 1.0:
        return OCV_V[-1] + OVERCHARGE_V_PER_SOC * (soc - 1.0)
    return float(np.interp(max(soc, 0.0), OCV_SOC, OCV_V))


def capacity_factors(cells: int, spread: float) -> list[float]:
    """Each cell's capacity over the mean, evenly over ``spread``."""
    if cells == 1:
        return [1.0]
    return [1.0 - spread / 2.0 + spread * i / (cells - 1) for i in range(cells)]


@dataclass
class BusState:
    """The currents of one period [A], the voltages [V] and the shunt's power [W]."""

    array_A: float = 0.0
    load_A: float = 0.0
    battery_A: float = 0.0
    shunt_W: float = 0.0
    bus_V: float = 0.0


class Bus:
    """The battery, the array's sections and the loads (see the module)."""

    def __init__(self, parameters: PowerParameters, capacity_Wh: float):
        self.parameters = parameters
        self.cells = int(parameters.cells)
        self.factors = capacity_factors(self.cells, parameters.capacity_spread)
        self.capacity_Wh = float(capacity_Wh)
        self.state = BusState()

    def cell_socs(self, soc: float) -> list[float]:
        """Each cell's state of charge at the string's mean ``soc``."""
        return [soc / k for k in self.factors]

    def cell_voltages(self, soc: float, battery_A: float) -> list[float]:
        r = self.parameters.cell_resistance_ohm
        return [open_circuit_V(s) + battery_A * r for s in self.cell_socs(soc)]

    def section_A(self, array_W: float) -> float:
        """[A] One section's current at the array's power ``array_W``."""
        p = self.parameters
        return max(array_W, 0.0) / int(p.sections) / p.section_voltage_V

    def period(self, soc: float, array_W: float, switches: int, set_A: float, load_W: float) -> BusState:
        """The currents of the period that starts now, at ``soc`` and with
        the firmware's ``switches`` and charge ``set_A``."""
        p = self.parameters
        on = sum(1 for i in range(int(p.sections)) if switches >> i & 1)
        array_A = on * self.section_A(array_W)
        ocv = sum(open_circuit_V(s) for s in self.cell_socs(soc))
        bus_V = max(ocv, 1e-3)
        load_A = max(load_W, 0.0) / bus_V
        into_bus = min(array_A, load_A + max(set_A, 0.0)) if math.isfinite(set_A) else min(array_A, load_A)
        battery_A = into_bus - load_A
        bus_V = ocv + battery_A * p.cell_resistance_ohm * self.cells
        self.state = BusState(array_A, load_A, battery_A, (array_A - into_bus) * bus_V, bus_V)
        return self.state


@dataclass(frozen=True)
class PowerSet:
    """The spacecraft's ``power`` section as the bench's one unit."""

    kind: str
    sensors: tuple

    @property
    def count(self) -> int:
        return 1


def power_of(power) -> PowerSet:
    """The spacecraft's power section; ``ValueError`` when it has none."""
    if power is None:
        raise ValueError("the spacecraft has no power section (a battery and a solar panel)")
    return PowerSet("power", (power,))


class PowerKit:
    fault_arrays = ("cell_voltage_V",)

    def __init__(self, sensors, parameters, seed: int):
        self.power = sensors.sensors[0]
        self.parameters = parameters or PowerParameters()
        self.bus = Bus(self.parameters, self.power.battery_capacity_wh)
        self.switches = 0  # the array is off until the firmware's first step
        self.set_A = 0.0

    def build(self, sim, task: str, links) -> None:
        from Basilisk.architecture import messaging
        from Basilisk.simulation import simpleBattery, simpleSolarPanel

        p = self.power
        panel = simpleSolarPanel.SimpleSolarPanel()
        panel.ModelTag = "filSolarPanel"
        panel.setPanelParameters([float(v) for v in p.panel_normal_b], p.panel_area_m2, p.panel_efficiency)
        self.sun_payload, self.sun = messaging.SpicePlanetStateMsgPayload(), messaging.SpicePlanetStateMsg()
        panel.stateInMsg.subscribeTo(links.state)
        panel.sunInMsg.subscribeTo(self.sun)
        panel.sunEclipseInMsg.subscribeTo(links.eclipse)
        sim.AddModelToTask(task, panel, None, 50)
        self.node_payload, self.node = messaging.PowerNodeUsageMsgPayload(), messaging.PowerNodeUsageMsg()
        self.node.write(self.node_payload, 0)
        battery = simpleBattery.SimpleBattery()
        battery.ModelTag = "filBattery"
        battery.storageCapacity = p.battery_capacity_wh * 3600.0  # [W*s]
        battery.storedCharge_Init = p.battery_initial_soc * battery.storageCapacity
        battery.addPowerNodeToModel(self.node)
        sim.AddModelToTask(task, battery, None, 40)
        self.panel, self.battery = panel, battery

    def prepare(self, truth, time_ns: int, first: bool) -> None:
        """The Sun at ``sun_angle_deg`` from the panel's normal, turned
        about a body axis square to it; at the start the battery's first
        state of charge (``initial_soc``)."""
        from ..sensors.geometry import ORBIT_RADIUS_M, SUN_DISTANCE_M

        if first and "initial_soc" in truth.wanted:
            self.battery.storedCharge_Init = (min(max(float(truth.wanted["initial_soc"]), 0.0), 1.0)
                                              * self.battery.storageCapacity)
        normal = np.asarray(self.power.panel_normal_b, dtype=float)
        normal = normal / np.linalg.norm(normal)
        side = np.cross(normal, [1.0, 0.0, 0.0] if abs(normal[0]) < 0.9 else [0.0, 1.0, 0.0])
        side = side / np.linalg.norm(side)
        angle = math.radians(float(truth.wanted.get("sun_angle_deg", 0.0)))
        sun_B = math.cos(angle) * normal + math.sin(angle) * side
        place = np.array([ORBIT_RADIUS_M, 0.0, 0.0])
        self.sun_payload.PositionVector = list(place + SUN_DISTANCE_M * (truth.dcm_BN.T @ sun_B))
        self.sun.write(self.sun_payload, time_ns)

    def soc(self) -> float:
        status = self.battery.batPowerOutMsg.read()
        return float(status.storageLevel) / float(status.storageCapacity) if status.storageCapacity > 0 else 0.0

    def config(self, rate_ns: int) -> dict:
        p, power = self.parameters, self.power
        section = power.panel_area_m2 * power.panel_efficiency * SOLAR_FLUX_W_M2 / int(p.sections)
        return {"rate_ns": rate_ns, "num_cells": int(p.cells), "num_sections": int(p.sections),
                "cell_v_max_V": p.cell_v_max_V, "cell_v_min_V": p.cell_v_min_V,
                "charge_current_max_A": p.charge_current_max_A, "charge_temp_min_degC": p.charge_temp_min_degC,
                "charge_temp_max_degC": p.charge_temp_max_degC, "imbalance_max_V": p.imbalance_max_V,
                "shunt_power_max_W": p.shunt_power_max_W, "section_current_A": section / p.section_voltage_V}

    def _load_W(self, truth) -> float:
        return self.power.bus_idle_power_w + float(truth.wanted.get("load_W", 0.0))

    def inputs(self, time_ns: int, truth) -> dict:
        soc, state = self.soc(), self.bus.state
        if time_ns == 0:  # nothing has flowed yet: the loads on the battery alone
            state = self.bus.period(soc, 0.0, 0, 0.0, self._load_W(truth))
        cells = self.bus.cell_voltages(soc, state.battery_A)
        self.array_W = float(self.panel.nodePowerOutMsg.read().netPower)
        return {"time_ns": time_ns, "cell_voltage_V": cells + [0.0] * (8 - len(cells)),
                "battery_current_A": state.battery_A, "battery_temp_degC": float(truth.wanted.get(
                    "battery_temp_degC", 20.0)), "bus_voltage_V": state.bus_V,
                "array_current_A": state.array_A, "load_current_A": state.load_A, "sections_on": self.switches}

    def record(self, truth, outputs: dict) -> dict:
        soc = self.soc()
        cells = self.bus.cell_voltages(soc, self.bus.state.battery_A)
        row = {"soc_mean": soc, "cell_v_max_V": max(cells), "cell_v_min_V": min(cells),
               "array_power_W": self.array_W, "shunt_power_W": self.bus.state.shunt_W,
               "battery_power_W": self.bus.state.battery_A * self.bus.state.bus_V}
        self.switches = int(outputs.get("array_switch", self.switches)) & ((1 << int(self.parameters.sections)) - 1)
        self.set_A = float(outputs.get("charge_current_set_A", 0.0))
        state = self.bus.period(soc, self.array_W, self.switches, self.set_A, self._load_W(truth))
        self.node_payload.netPower = state.battery_A * state.bus_V
        self.node.write(self.node_payload, 0)
        return row
