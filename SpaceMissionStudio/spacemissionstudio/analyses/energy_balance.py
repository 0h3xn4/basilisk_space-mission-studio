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
"""The energy balance of a spacecraft (workspaces review 2026-12, slice
P-3, WK-03): the simulated power of a run, orbit by orbit, set against
the static power budget of the spacecraft's equipment list, with the
differences said.

A spacecraft can have three descriptions of its power: the power system
the run simulates (``spacecraft.power``), the power budget of its
equipment list (:mod:`.power_budget`), and the run's recorded series.
Nothing compared them before. This module only reads; it computes
nothing new in the run.

=====================  =====================================================
Net power              ``battery_net_power`` as recorded [W]: the panels'
                       and arrays' power less every simulated load
Simulated load         ``power.bus_idle_power_w`` [W], the constant
                       housekeeping load of the run (a comms pointing load,
                       when the run has one, is not recorded apart, so it
                       stays inside the net power)
Generation             ``net + simulated load`` [W], averaged
Per orbit              the samples of each whole period from the start
                       (``period_s``; none: one row for the whole run);
                       a mean is the trapezoidal time average
Energy                 ``mean net * duration`` [W*h]
Budget                 each system mode's average source power with margins
                       and the duty-cycle average (:class:`.power_budget.Flow`)
=====================  =====================================================

The findings flag what does not agree: a run whose battery loses energy
over its whole orbits, a run whose generation does not cover the
budget's duty-cycle average or a mode's need, and a simulated load that
differs from the budget's load by more than :data:`LOAD_TOLERANCE`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

LOAD_TOLERANCE = 0.10  # [-] a simulated load this far from the budget's average load is flagged
_S_PER_H = 3600.0  # [s/h]


@dataclass(frozen=True)
class OrbitBalance:
    """One orbit (or the whole run) of the simulated power."""

    number: int  # 1 for the first orbit; 0 for the whole run when the period is unknown
    start_s: float  # [s]
    end_s: float  # [s]
    generation_w: float  # [W] mean
    load_w: float  # [W] the simulated load
    net_w: float  # [W] mean
    energy_wh: float  # [W*h] the net energy over the orbit
    lowest_charge_percent: float | None  # [%] of the capacity, None without a charge series


@dataclass(frozen=True)
class ModeBalance:
    """One system mode of the budget against the simulated generation."""

    mode: str
    duty_cycle: float | None  # [-]
    budget_w: float | None  # [W] the mode's average source power with margins; None: unknown (a TBD)
    generation_w: float | None  # [W] the mean simulated generation over the whole orbits
    balance_w: float | None  # [W] generation less budget; None when either is unknown


@dataclass
class EnergyBalance:
    """The comparison for one spacecraft (module docstring)."""

    spacecraft: str
    simulated: bool  # the run recorded a battery for it
    orbits: list = field(default_factory=list)  # list[OrbitBalance]
    modes: list = field(default_factory=list)  # list[ModeBalance]
    budget_average_w: float | None = None  # [W] the duty-cycle average source power with margins
    budget_load_w: float | None = None  # [W] the duty-cycle average load (no margins, no losses)
    findings: list = field(default_factory=list)  # list[str]: what does not agree
    notes: list = field(default_factory=list)  # list[str]: how it was read

    def whole_run(self) -> OrbitBalance | None:
        """The mean over the whole orbits (the whole run without a period)."""
        if not self.orbits:
            return None
        start, end = self.orbits[0].start_s, self.orbits[-1].end_s
        duration = sum(o.end_s - o.start_s for o in self.orbits)
        if duration <= 0.0:
            return None

        def mean(name: str) -> float:
            return math.fsum(getattr(o, name) * (o.end_s - o.start_s) for o in self.orbits) / duration

        charges = [o.lowest_charge_percent for o in self.orbits if o.lowest_charge_percent is not None]
        return OrbitBalance(0, start, end, mean("generation_w"), mean("load_w"), mean("net_w"),
                            math.fsum(o.energy_wh for o in self.orbits), min(charges) if charges else None)


def _mean(time_s: np.ndarray, values: np.ndarray) -> float:
    """The trapezoidal time average of ``values`` over ``time_s``."""
    span = float(time_s[-1] - time_s[0])
    if span <= 0.0:
        return float(values.mean())
    return float(np.trapezoid(values, time_s)) / span


def _windows(time_s: np.ndarray, period_s: float | None) -> list[tuple[int, float, float]]:
    """``(number, start, end)`` of each whole period from the first sample;
    one window for the whole run without a period or a whole one."""
    start, end = float(time_s[0]), float(time_s[-1])
    if period_s is None or not period_s > 0.0 or end - start < period_s:
        return [(0, start, end)]
    count = int((end - start) // period_s)
    return [(n + 1, start + n * period_s, start + (n + 1) * period_s) for n in range(count)]


def energy_balance(result, spacecraft, period_s: float | None = None) -> EnergyBalance:
    """The :class:`EnergyBalance` of ``spacecraft`` (a ``SpacecraftConfig``
    as run) in ``result`` (None: the budget alone), orbit by orbit when
    ``period_s`` [s] is given."""
    balance = EnergyBalance(spacecraft.name, simulated=False)
    _add_orbits(balance, result, spacecraft, period_s)
    whole = balance.whole_run()
    _add_modes(balance, spacecraft, whole)
    if whole is not None:
        _add_findings(balance, whole)
    return balance


def _add_orbits(balance: EnergyBalance, result, spacecraft, period_s: float | None) -> None:
    """The run's orbits (generation, load, net power, energy, lowest
    charge) and the notes on what the run recorded."""
    name = spacecraft.name
    net = result.series.get(f"{name}.battery_net_power") if result is not None else None
    charge = result.series.get(f"{name}.battery_charge") if result is not None else None
    power = spacecraft.power
    if net is None or net.time_s.size < 2 or power is None:
        if result is not None:
            balance.notes.append("The run simulates no power for this spacecraft (no power system)."
                                 if power is None else "The run recorded no battery for this spacecraft.")
        return
    balance.simulated = True
    time_s = np.asarray(net.time_s, dtype=float)  # [s]
    values = np.asarray(net.data[:, 0], dtype=float)  # [W]
    finite = np.isfinite(values)
    time_s, values = time_s[finite], values[finite]
    load = float(power.bus_idle_power_w)  # [W]
    for number, start, end in _windows(time_s, period_s):
        inside = (time_s >= start) & (time_s <= end)
        if np.count_nonzero(inside) < 2:
            continue
        mean_net = _mean(time_s[inside], values[inside])  # [W]
        balance.orbits.append(OrbitBalance(number, start, end, mean_net + load, load, mean_net,
                                           mean_net * (end - start) / _S_PER_H,
                                           _lowest_charge(charge, power.battery_capacity_wh, start, end)))
    balance.notes.append("Generation is the recorded net power plus the simulated housekeeping load "
                         f"({load:g} W, power.bus_idle_power_w).")
    if spacecraft.comms_pointing is not None:
        balance.notes.append("The comms pointing load is not recorded apart: it stays inside the net power, "
                             "so the generation shown is lower by it.")
    if balance.orbits and balance.orbits[0].number == 0:
        balance.notes.append("The run is shorter than one orbit, or the orbit has no period: one row for "
                             "the whole run.")


def _lowest_charge(charge, capacity, start: float, end: float) -> float | None:
    """The lowest battery charge between ``start`` and ``end`` [s], as a
    percentage of ``capacity`` [Wh]; None without a charge or a capacity."""
    if charge is None or not capacity:
        return None
    in_orbit = (charge.time_s >= start) & (charge.time_s <= end)
    stored = np.asarray(charge.data[in_orbit, 0], dtype=float)
    stored = stored[np.isfinite(stored)]
    return float(stored.min()) / capacity * 100.0 if stored.size else None  # [%]


def _add_modes(balance: EnergyBalance, spacecraft, whole) -> None:
    """Each system mode of the power budget against the run's mean
    generation (``whole``: the whole-run row, or None)."""
    from .power_budget import power_budget

    section = spacecraft.budgets
    budget = power_budget(spacecraft) if section is not None and section.modes else None
    if budget is None:
        balance.notes.append("The equipment list has no system modes: no power budget to compare with.")
        return
    average = budget.duty_cycle_average()
    balance.budget_average_w = average.source_margined_w if average is not None else None
    balance.budget_load_w = average.load_w if average is not None else None
    generation = whole.generation_w if whole is not None else None
    for mode in budget.modes:
        need = mode.average.source_margined_w
        balance.modes.append(ModeBalance(mode.mode, mode.duty_cycle, need, generation,
                                         generation - need if generation is not None and need is not None
                                         else None))


def _add_findings(balance: EnergyBalance, whole) -> None:
    """What does not agree: a battery that loses energy, a generation below
    the budget or a mode's need, a load far from the budget's."""
    if whole.net_w < 0.0:
        balance.findings.append(f"The battery loses {-whole.net_w:.2f} W on average over "
                                f"{_span(balance)}: the generation does not cover the simulated load.")
    if balance.budget_average_w is not None and whole.generation_w < balance.budget_average_w:
        balance.findings.append(f"The simulated generation ({whole.generation_w:.2f} W) is below the budget's "
                                f"duty-cycle average with margins ({balance.budget_average_w:.2f} W).")
    short = [m.mode for m in balance.modes if m.balance_w is not None and m.balance_w < 0.0]
    if short:
        balance.findings.append("The simulated generation is below the need of the system mode"
                                f"{'s' if len(short) > 1 else ''} {', '.join(short)}.")
    if balance.budget_load_w is not None and balance.budget_load_w > 0.0:
        difference = (whole.load_w - balance.budget_load_w) / balance.budget_load_w
        if abs(difference) > LOAD_TOLERANCE:
            balance.findings.append(
                f"The simulated load ({whole.load_w:.2f} W) differs from the budget's duty-cycle average load "
                f"({balance.budget_load_w:.2f} W) by {difference * 100:+.0f} %: the run and the budget describe "
                "different loads.")


def _span(balance: EnergyBalance) -> str:
    whole = [o for o in balance.orbits if o.number > 0]
    return f"{len(whole)} whole orbit{'s' if len(whole) != 1 else ''}" if whole else "the run"
