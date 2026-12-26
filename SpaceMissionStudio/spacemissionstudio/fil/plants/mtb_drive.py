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
"""The torque rods' coils and their driver (slice FIL-30, design section
15.1 P2a). Basilisk's ``MtbEffector`` turns each rod's dipole into a
torque in the field, but it takes the dipole as given; the coil between
the firmware's PWM and that dipole is SpaceMissionStudio's own:

* **Off** (``drive_mode`` 0): the bridge is open, ``i = 0``.
* **PWM** (1): the coil sees the PWM's average, ``V = p * clamp(d, 0,
  d_max) * V_bus`` with the polarity ``p`` in {-1, 0, +1}, and ``L di/dt
  = V - R(T) i``, solved exactly over the step as in
  :mod:`.wheel_drive`. The PWM's ripple is left out: at 20 kHz and
  ``L/R`` of a quarter millisecond it is a few per cent of the current
  and averages to nothing over a step.
* **Current** (2): the driver's own current loop follows the set point,
  clamped to ``+-current_max``, with the lag ``tau_i`` (0: ideal), and
  the bus limits it: ``|R(T) i| <= d_max V_bus``.

The coil's resistance follows the rods' temperature: ``R(T) = R_20 (1 +
alpha (T - 20 degC))``, so a firmware that computes its duty from the
nominal resistance makes too little dipole when the rods are hot. The
current is clamped to ``+-current_max`` in each mode. The dipole is ``k_m``
times the step's mean current, clamped to the rod's largest dipole (the
core saturates; ``MtbEffector`` clamps it there too). ``k_m`` is the
project's, or the rod's largest dipole at 80 % of the current limit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ...schema.firmware import CoilParameters
from .wheel_drive import _exponential_step

DRIVE_OFF, DRIVE_PWM, DRIVE_CURRENT = 0, 1, 2
LIMIT_CODES = {"duty": 1, "current": 2, "bus headroom": 4, "saturation": 8, "open": 16}  # bits of "drive_limits"


@dataclass(frozen=True)
class CoilStep:
    """What one step of one rod's coil gave."""

    current_A: float  # [A] at the end of the step
    mean_current_A: float  # [A] over the step
    dipole_Am2: float  # [A*m^2] k_m times the mean current, within the rod's largest dipole
    voltage_V: float  # [V] the coil voltage the bridge applied (mean)
    power_W: float  # [W] V*i (mean)
    limits: tuple[str, ...] = field(default_factory=tuple)  # names of LIMIT_CODES


class CoilDrive:
    """One rod's coil: its state (the current) and its step."""

    def __init__(self, parameters: CoilParameters, dipole_max_Am2: float):
        problems = parameters.check()
        if problems:
            raise ValueError("; ".join(problems))
        if not dipole_max_Am2 > 0.0:
            raise ValueError("the rod's largest dipole must be more than 0")
        self.p = parameters
        self.dipole_max_Am2 = float(dipole_max_Am2)
        self.dipole_per_amp = parameters.dipole_per_amp(dipole_max_Am2)  # [A*m^2/A]
        self.current_A = 0.0  # [A]

    def step(self, mode: int, duty: float, polarity: int, current_cmd_A: float, period_s: float,
             bus_voltage_V: float, temperature_degC: float) -> CoilStep:
        """One step of ``period_s`` with the firmware's outputs, and the bus
        voltage and the temperature held over it."""
        p = self.p
        resistance = p.resistance_ohm(temperature_degC)
        v_max = p.duty_max * max(0.0, float(bus_voltage_V))  # [V]
        limits: list[str] = []
        if mode == DRIVE_PWM:
            applied_duty = min(max(float(duty), 0.0), p.duty_max)
            if applied_duty != duty:
                limits.append("duty")
            sign = (polarity > 0) - (polarity < 0)
            voltage = sign * applied_duty * max(0.0, float(bus_voltage_V))
            rate = math.inf if p.coil_inductance_H == 0.0 else resistance / p.coil_inductance_H
            end, mean = _exponential_step(self.current_A, voltage / resistance, rate, period_s)
            end, mean = _clamp(end, mean, p.current_max_A, "current", limits)
            applied = voltage
        elif mode == DRIVE_CURRENT:
            target = min(max(float(current_cmd_A), -p.current_max_A), p.current_max_A)
            if target != current_cmd_A:
                limits.append("current")
            rate = math.inf if p.current_lag_s == 0.0 else 1.0 / p.current_lag_s
            end, mean = _exponential_step(self.current_A, target, rate, period_s)
            end, mean = _clamp(end, mean, v_max / resistance, "bus headroom", limits)
            applied = resistance * mean
        else:
            end = mean = applied = 0.0
        self.current_A = end
        dipole = self.dipole_per_amp * mean
        if abs(dipole) > self.dipole_max_Am2:
            dipole = math.copysign(self.dipole_max_Am2, dipole)
            limits.append("saturation")
        return CoilStep(end, mean, dipole, applied, applied * mean, tuple(limits))

    def open_step(self) -> CoilStep:
        """A step with the coil open (the fault ``coil_open``): no current,
        no dipole."""
        self.current_A = 0.0
        return CoilStep(0.0, 0.0, 0.0, 0.0, 0.0, ("open",))

    def measured_current(self, normal: float) -> float:
        """The current sensor: the current plus ``normal`` (a standard
        normal sample) times the noise, rounded to the step size."""
        value = self.current_A + self.p.current_noise_A * normal
        step = self.p.current_step_A
        return round(value / step) * step if step > 0.0 else value


def _clamp(end: float, mean: float, bound: float, name: str, limits: list[str]) -> tuple[float, float]:
    clamped = (min(max(end, -bound), bound), min(max(mean, -bound), bound))
    if clamped != (end, mean) and name not in limits:
        limits.append(name)
    return clamped
