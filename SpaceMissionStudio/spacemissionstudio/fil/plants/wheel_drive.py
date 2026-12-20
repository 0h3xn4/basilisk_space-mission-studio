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
"""The reaction wheel's motor drive (slice FIL-14, decision FIL-10;
design section 8.4). Basilisk has no electrical motor model with back-EMF,
winding resistance and inductance or a bus voltage, so this is
SpaceMissionStudio's own: a brushless DC motor with ideal commutation,
modelled as one winding, and its current sensor.

:class:`MotorDrive` is pure Python and steps the drive over one device
period ``T``, with the wheel speed ``omega`` and the bus voltage held over
the step (the plant's zero-order hold, decision FIL-11):

* **Off** (``drive_mode`` 0): the bridge is open, ``i = 0``; the wheel
  coasts on friction.
* **Voltage control** (2): ``V = clamp(voltage_cmd, +-d_max*V_bus)``, and
  ``L di/dt = V - R*i - k_e*omega``, solved exactly over the step:
  ``i(t+T) = i_inf + (i(t) - i_inf)*exp(-T*R/L)``, ``i_inf = (V -
  k_e*omega)/R``. With ``L = 0`` the current is ``i_inf``.
* **Current control** (1): the drive's own current loop follows the set
  point, clamped to ``+-current_max``, with a first-order lag ``tau_i``
  (0: ideal), and the bus limits it: ``|R*i + k_e*omega| <= d_max*V_bus``.

The torque over the step is ``k_t`` times the step's **mean** current
(exact for the exponential), so a torque held over the step carries the
step's charge. The current at the end of the step is the state and what
the current sensor reads. Each step clamps the current to
``+-current_max`` (the driver's hardware limit) and says which limits
acted. The bench (slice FIL-15) runs it in a Basilisk ``SysModel``
between the firmware and the wheel.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

DRIVE_OFF, DRIVE_CURRENT, DRIVE_VOLTAGE = 0, 1, 2


@dataclass(frozen=True)
class DriveParameters:
    """The plant parameters of design section 8.4, with their defaults
    (a small wheel like the templates' custom wheel)."""

    kt_Nm_per_A: float = 0.02  # [N*m/A]
    ke_V_s_per_rad: float = 0.02  # [V*s/rad]
    winding_resistance_ohm: float = 2.0  # [ohm]
    winding_inductance_H: float = 0.0005  # [H]
    current_max_A: float = 2.5  # [A]
    duty_max: float = 0.95  # [-]
    current_lag_s: float = 0.0  # [s] the current loop's lag tau_i
    bus_voltage_V: float = 28.0  # [V]
    current_noise_A: float = 0.005  # [A] the current sensor's 1-sigma noise
    current_step_A: float = 0.001  # [A] the current sensor's step size (0: none)
    encoder_counts_per_rev: int = 1024  # [counts]
    temperature_degC: float = 20.0  # [degC]

    def check(self) -> list[str]:
        """The values that cannot run, in words; empty when all can."""
        problems = []
        for name in ("kt_Nm_per_A", "winding_resistance_ohm", "current_max_A"):
            if not getattr(self, name) > 0.0:
                problems.append(f"{name} must be more than 0")
        for name in ("ke_V_s_per_rad", "winding_inductance_H", "current_lag_s", "bus_voltage_V", "current_noise_A", "current_step_A"):
            if not getattr(self, name) >= 0.0:
                problems.append(f"{name} must be 0 or more")
        if not 0.0 < self.duty_max <= 1.0:
            problems.append("duty_max must be more than 0 and at most 1")
        if not 1 <= int(self.encoder_counts_per_rev) <= 2 ** 20:
            problems.append("encoder_counts_per_rev must be 1 to 2^20")
        return problems

    def notes(self, torque_max_Nm: float | None = None) -> list[str]:
        """Values that run but look wrong (design section 8.4)."""
        notes = []
        if abs(self.kt_Nm_per_A - self.ke_V_s_per_rad) > 0.05 * self.kt_Nm_per_A:
            notes.append("k_t and k_e differ by more than 5 %; in SI units they are equal for an ideal motor")
        if torque_max_Nm is not None and self.kt_Nm_per_A * self.current_max_A < torque_max_Nm:
            notes.append(f"k_t * current_max_A ({self.kt_Nm_per_A * self.current_max_A:.4g} N*m) is below the "
                         f"wheel's u_max ({torque_max_Nm:.4g} N*m): the drive cannot reach the wheel's torque limit")
        return notes


@dataclass(frozen=True)
class DriveStep:
    """What one step of the drive gave."""

    current_A: float  # [A] at the end of the step
    mean_current_A: float  # [A] over the step
    torque_Nm: float  # [N*m] k_t times the mean current
    voltage_V: float  # [V] the winding voltage the bridge applied (mean)
    power_W: float  # [W] electric power V*i (mean)
    bus_current_A: float  # [A] power over the bus voltage
    limits: tuple[str, ...] = field(default_factory=tuple)  # "duty", "current", "bus headroom"


def _exponential_step(i0: float, i_inf: float, rate: float, period: float) -> tuple[float, float]:
    """``(end, mean)`` of ``i`` over ``period`` for ``di/dt = rate*(i_inf -
    i)``; ``rate`` = inf: ``i = i_inf`` at once."""
    if math.isinf(rate) or rate * period > 700.0:
        return i_inf, i_inf if math.isinf(rate) else i_inf + (i0 - i_inf) / (rate * period)
    decay = math.exp(-rate * period)
    end = i_inf + (i0 - i_inf) * decay
    # The mean of the exponential over the step; -expm1 keeps it exact for small rate*period.
    mean = i_inf + (i0 - i_inf) * (-math.expm1(-rate * period)) / (rate * period) if rate > 0.0 else i0
    return end, mean


class MotorDrive:
    """The drive's state (the winding current) and its step."""

    def __init__(self, parameters: DriveParameters = DriveParameters()):
        problems = parameters.check()
        if problems:
            raise ValueError("; ".join(problems))
        self.p = parameters
        self.current_A = 0.0  # [A]

    def reset(self, current_A: float = 0.0) -> None:
        self.current_A = float(current_A)

    def step(self, mode: int, current_cmd_A: float, voltage_cmd_V: float, omega_rad_s: float, period_s: float,
             bus_voltage_V: float | None = None) -> DriveStep:
        """One step of ``period_s`` with the firmware's outputs, the wheel
        speed and the bus voltage held over it."""
        p = self.p
        v_bus = p.bus_voltage_V if bus_voltage_V is None else max(0.0, float(bus_voltage_V))
        v_max = p.duty_max * v_bus  # [V]
        back_emf = p.ke_V_s_per_rad * omega_rad_s  # [V]
        limits: list[str] = []
        if mode == DRIVE_VOLTAGE:
            voltage = min(max(float(voltage_cmd_V), -v_max), v_max)
            if voltage != voltage_cmd_V:
                limits.append("duty")
            i_inf = (voltage - back_emf) / p.winding_resistance_ohm
            rate = math.inf if p.winding_inductance_H == 0.0 else p.winding_resistance_ohm / p.winding_inductance_H
            end, mean = _exponential_step(self.current_A, i_inf, rate, period_s)
            end, mean = self._clamp(end, mean, -p.current_max_A, p.current_max_A, "current", limits)
            applied = voltage
        elif mode == DRIVE_CURRENT:
            target = min(max(float(current_cmd_A), -p.current_max_A), p.current_max_A)
            if target != current_cmd_A:
                limits.append("current")
            rate = math.inf if p.current_lag_s == 0.0 else 1.0 / p.current_lag_s
            end, mean = _exponential_step(self.current_A, target, rate, period_s)
            # The bus gives at most d_max*V_bus across the winding: |R*i + k_e*omega| <= v_max.
            low = (-v_max - back_emf) / p.winding_resistance_ohm
            high = (v_max - back_emf) / p.winding_resistance_ohm
            end, mean = self._clamp(end, mean, low, high, "bus headroom", limits)
            applied = p.winding_resistance_ohm * mean + back_emf
        else:
            end = mean = applied = 0.0
        self.current_A = end
        power = applied * mean
        return DriveStep(end, mean, p.kt_Nm_per_A * mean, applied, power, power / v_bus if v_bus > 0.0 else 0.0,
                         tuple(limits))

    @staticmethod
    def _clamp(end: float, mean: float, low: float, high: float, name: str, limits: list[str]) -> tuple[float, float]:
        clamped = (min(max(end, low), high), min(max(mean, low), high))
        if clamped != (end, mean) and name not in limits:
            limits.append(name)
        return clamped

    def measured_current(self, normal: float) -> float:
        """The current sensor: the current plus ``normal`` (a standard
        normal sample) times the noise, rounded to the step size."""
        value = self.current_A + self.p.current_noise_A * normal
        step = self.p.current_step_A
        return round(value / step) * step if step > 0.0 else value


def encoder_count(angle_rad: float, counts_per_rev: int) -> int:
    """The wheel angle in counts, modulo 2^32 (the input ``encoder_count``)."""
    return int(math.floor(angle_rad / (2.0 * math.pi) * counts_per_rev)) % (2 ** 32)
