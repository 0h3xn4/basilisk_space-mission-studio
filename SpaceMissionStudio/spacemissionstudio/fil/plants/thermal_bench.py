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
"""The heater bench's plant (slice FIL-34, design section 15.1 P2h): the
spacecraft's own thermal model (``thermal.network``) with its heaters
driven by the firmware, and the kit that runs it on the sensor bench
(:mod:`..sensor_bench`).

Each step, in this order:

1. :meth:`HeaterKit.inputs` reads each heater's thermistor (the
   temperature its thermostat would read, with noise) at the step's time
   and each heater's mean current over the period that ends now;
2. the firmware sets the duties, and :meth:`HeaterKit.record` runs the
   thermal model over the period that starts now (``thermal.solver.
   integrate``, in steps of at most ``step_max_s``) with each heater at
   its duty times its power; a broken heater (``heater_open``) gives
   nothing.

The surroundings are the bench's own, not an orbit's: the Sun on every
facet that faces it, at the case's direction and light, with no shadow
of one part on another and no planet (no albedo, no planet infrared).
The bench is therefore colder than an orbit; the dissipation of the units
follows ``dissipation_scale``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ...schema.firmware import HEATERS_MAX, HeaterParameters

SOLAR_FLUX_W_M2 = 1361.0  # [W/m^2] at 1 au, when the thermal section gives none
ZERO_C_K = 273.15  # [K]
START_DEGC = 20.0  # [degC] a node's first temperature when neither the case nor the model gives one


@dataclass(frozen=True)
class HeaterSet:
    """The thermal model's enabled heaters (``ThermalHeaterConfig``) as
    the bench's units, the spacecraft, and the scenario's folder (an
    imported mesh's files)."""

    kind: str
    sensors: tuple
    spacecraft: object
    base_dir: str | None = None

    @property
    def count(self) -> int:
        return len(self.sensors)


def heaters_of(spacecraft) -> HeaterSet:
    """The spacecraft's heaters; ``ValueError`` when it has none, more than
    :data:`HEATERS_MAX` or no 3D model to build the thermal model on."""
    thermal = spacecraft.thermal
    heaters = tuple(h for h in thermal.heaters if h.enabled) if thermal is not None else ()
    if not heaters:
        raise ValueError("the spacecraft's thermal model has no heater (Spacecraft › Thermal)")
    if len(heaters) > HEATERS_MAX:
        raise ValueError(f"the interface drives 1 to {HEATERS_MAX} heaters, not {len(heaters)}")
    if spacecraft.model is None:
        raise ValueError("the spacecraft has no 3D model: the thermal model is built on it")
    return HeaterSet("heater", heaters, spacecraft)


def build_network(spacecraft, base_dir=None):
    """The thermal model's network and geometry, meshed or lumped, as the
    thermal analysis builds them (``ValueError`` when it cannot)."""
    from ...thermal import geometry, meshed, network

    thermal = spacecraft.thermal
    if meshed.is_meshed(thermal):
        geom = meshed.build_geometry(spacecraft, thermal, base_dir)
        net, _ = meshed.build_network(spacecraft, thermal, geom)
    else:
        geom = geometry.build(spacecraft.model, base_dir, arrays=spacecraft.solar_arrays)
        net = network.build(spacecraft, thermal, geom)
    return net, geom


class ThermalPlant:
    """The network stepped period by period with the heaters' powers."""

    def __init__(self, spacecraft, base_dir, step_max_s: float):
        from ...thermal import solver

        self.solver = solver
        self.net, geom = build_network(spacecraft, base_dir)
        self.step_max_s = float(step_max_s)
        facets = self.net.facets
        self.facet = np.array([f.facet for f in facets], dtype=np.int64)
        self.node = np.array([f.node for f in facets], dtype=np.int64)
        self.vis = np.array([f.absorptance * f.area_m2 for f in facets])
        m = len(self.net.names)
        self.emission = np.bincount(self.node, np.array([solver.SIGMA * f.emission_m2 for f in facets]),
                                    minlength=m) if len(facets) else np.zeros(m)
        self.normals = np.array([f.normal_b for f in geom.facets], dtype=float).reshape(-1, 3)
        flux = spacecraft.thermal.environment.solar_flux_w_m2
        self.flux = float(flux) if flux is not None else SOLAR_FLUX_W_M2
        self.dissipation = self.net.dissipation_w.copy()
        self.temperature_k = np.where(np.isnan(self.net.initial_k), START_DEGC + ZERO_C_K, self.net.initial_k)
        self.before: tuple | None = None

    def start(self, degC: float) -> None:
        self.temperature_k = np.full(len(self.net.names), float(degC) + ZERO_C_K)
        self.before = None

    def solar_w(self, sun_B: np.ndarray, illumination: float) -> np.ndarray:
        """[W] Each node's absorbed sunlight."""
        lit = self.flux * max(float(illumination), 0.0) * np.clip(self.normals @ sun_B, 0.0, None)
        return np.bincount(self.node, lit[self.facet] * self.vis, minlength=len(self.net.names))

    def step(self, period_s: float, solar_w: np.ndarray, powers_W: dict, dissipation_scale: float) -> None:
        """Run the network over ``period_s`` with ``powers_W`` {heater: W}."""
        solver, m = self.solver, len(self.net.names)
        loads = solver.Loads(np.array([0.0, period_s]), np.vstack([solar_w, solar_w]), np.zeros((2, m)),
                             np.zeros((2, m)), self.emission)
        self.net.dissipation_w = self.dissipation * float(dissipation_scale)
        times = solver.grid(0.0, period_s, min(self.step_max_s, period_s))
        run = solver.integrate(self.net, loads, times, self.temperature_k, fixed_heaters=powers_W,
                               before=self.before)
        self.before = (run.temperature_k[-2], float(times[-1] - times[-2]))
        self.temperature_k = run.temperature_k[-1]


def _bits(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


class HeaterKit:
    fault_arrays = ("temperature_degC",)

    def __init__(self, heaters: HeaterSet, parameters, seed: int):
        self.parameters = parameters or HeaterParameters()
        self.plant = ThermalPlant(heaters.spacecraft, heaters.base_dir, self.parameters.step_max_s)
        self.heaters = [self.plant.net.heaters[[h.name for h in self.plant.net.heaters].index(c.name)]
                        for c in heaters.sensors]
        self.configs = heaters.sensors
        self.nodes = {n.name: n for n in heaters.spacecraft.thermal.nodes}
        self.rng = np.random.default_rng(seed)
        self.applied_W = [0.0] * len(self.heaters)  # the period that ends now
        self.energy_Wh = 0.0
        self.period_s = 0.0

    def build(self, sim, task: str, links) -> None:
        """No Basilisk module: the thermal model is SpaceMissionStudio's."""

    def prepare(self, truth, time_ns: int, first: bool) -> None:
        """Every node at ``start_degC`` at the start, when the case gives it."""
        if first and "start_degC" in truth.wanted:
            self.plant.start(float(truth.wanted["start_degC"]))

    def _limits(self, config) -> tuple[float, float]:
        node = self.nodes.get(config.node)
        p = self.parameters
        if node is None or not node.operating_c:
            return p.plausible_min_degC, p.plausible_max_degC
        return float(node.operating_c[0]), float(node.operating_c[1])

    def config(self, rate_ns: int) -> dict:
        p, n = self.parameters, len(self.heaters)
        self.period_s = rate_ns * 1e-9
        pad = [0.0] * (HEATERS_MAX - n)
        limits = [self._limits(c) for c in self.configs]
        return {"rate_ns": rate_ns, "num_heaters": n, "stuck_steps": int(p.stuck_steps),
                "plausible_min_degC": p.plausible_min_degC, "plausible_max_degC": p.plausible_max_degC,
                "max_rate_degC_s": p.max_rate_degC_s, "fail_safe_duty": p.fail_safe_duty,
                "current_fault_fraction": p.current_fault_fraction, "duty_min": p.duty_min,
                "on_degC": [float(c.on_c) for c in self.configs] + pad,
                "off_degC": [float(c.off_c) for c in self.configs] + pad,
                "power_W": [float(c.power_w) for c in self.configs] + pad,
                "limit_low_degC": [lo for lo, _ in limits] + pad, "limit_high_degC": [hi for _, hi in limits] + pad,
                "node_index": [int(h.node) for h in self.heaters] + [0] * (HEATERS_MAX - n)}

    def _true_degC(self) -> list[float]:
        return [float(h.sense(self.plant.temperature_k)) - ZERO_C_K for h in self.heaters]

    def _available_W(self, truth) -> float:
        return float(truth.wanted.get("power_available_W", self.parameters.power_available_W))

    def inputs(self, time_ns: int, truth) -> dict:
        n, p = len(self.heaters), self.parameters
        pad = [0.0] * (HEATERS_MAX - n)
        noise = self.rng.normal(0.0, p.noise_degC, n) if p.noise_degC > 0.0 else np.zeros(n)
        readings = [t + float(e) for t, e in zip(self._true_degC(), noise, strict=True)]
        return {"time_ns": time_ns, "temperature_degC": readings + pad,
                "heater_current_A": [w / p.bus_voltage_V for w in self.applied_W] + pad,
                "bus_voltage_V": p.bus_voltage_V, "power_available_W": self._available_W(truth)}

    def record(self, truth, outputs: dict) -> dict:
        duties = list(outputs.get("duty", [0.0] * HEATERS_MAX))
        broken = _bits(truth.wanted.get("heater_open", 0))
        applied = []
        for i, config in enumerate(self.configs):
            duty = float(duties[i]) if i < len(duties) else 0.0
            duty = min(max(duty, 0.0), 1.0) if np.isfinite(duty) else 0.0
            applied.append(0.0 if broken >> i & 1 else duty * float(config.power_w))
        total = sum(applied)
        row = {"true_temp_degC": self._true_degC(), "heater_power_W": applied, "total_heater_power_W": total,
               "power_over_W": max(total - self._available_W(truth), 0.0), "heater_energy_Wh": self.energy_Wh}
        solar = self.plant.solar_w(truth.sun_B, truth.illumination)
        self.plant.step(self.period_s, solar, {h.name: w for h, w in zip(self.heaters, applied, strict=True)},
                        float(truth.wanted.get("dissipation_scale", 1.0)))
        self.applied_W = applied
        self.energy_Wh += total * self.period_s / 3600.0
        return row
