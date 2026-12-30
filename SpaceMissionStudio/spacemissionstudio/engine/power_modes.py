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
"""The run's bus load from the power budget (System Budget Studio merge,
phases 2 and 4; decisions B-27 to B-33 of
``docs/developer/system-budget-decisions.md``).

A spacecraft whose ``budgets.run`` is set draws the load of the system mode
it is in, in place of the constant ``power.bus_idle_power_w``:

=================  ==========================================================
System mode        the mode's average source power of the static power budget
                   (``analyses.power_budget``: each item's average times its
                   duty cycle, through its bus's converter and the
                   distribution loss); with ``margins``, the source power
                   with the unit and system margins
Hold power         ``budgets.run.pointing_loads``: the power of the attitude
                   mode the spacecraft holds, through the same chain; with
                   ``margins``, with the system margin (it is no equipment
                   item, so it has no unit margin)
Bus load           their sum, the draw of Basilisk's ``simplePowerSink``
                   ``<spacecraft>BusPowerSink`` on the battery
=================  ==========================================================

The run starts in ``initial_mode``; a Mission Sequence step
(``schema.power_modes``) changes it. The attitude mode is the ``fsw_mode``,
an operations plan's pointing mode, or "sun" and "station" with comms
pointing. An attitude mode without an entry adds nothing, and a finding
says so.

A placeholder never becomes zero: a run that needs an unknown load does not
start (:class:`PowerModeError`), and the check before it says why.

Everything above :func:`make_driver` is Basilisk-free (the planner, the
thermal model, the checks, the tests).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..analyses.power_budget import power_budget, source_power_w, system_margined_w
from ..schema.power_modes import modes_used
from .findings import Finding

DRIVER_PRIORITY = 55  # after an operations plan's writer (60), before the power sinks (50) and the battery (40)
COMMS_ATTITUDE_MODES = ("sun", "station")


class PowerModeError(ValueError):
    """The run needs the load of a system mode or an attitude mode that the
    power budget does not know."""


@dataclass(frozen=True)
class RunLoads:
    """The loads of a run that follows the power budget."""

    initial_mode: str
    margins: bool
    modes: dict = field(default_factory=dict)  # {system mode: [W] or None (unknown)}, in the budget's order
    holds: dict = field(default_factory=dict)  # {attitude mode: [W] or None (unknown)}

    def load_w(self, mode: str, attitude_mode: str | None = None) -> float:
        """The bus load in ``mode`` while ``attitude_mode`` is held [W]."""
        return known(self.modes[mode], f"system mode {mode!r}") + self.hold_w(attitude_mode)

    def hold_w(self, attitude_mode: str | None) -> float:
        """The hold power of ``attitude_mode`` at the source [W]; 0 for one
        without an entry."""
        if attitude_mode not in self.holds:
            return 0.0
        return known(self.holds[attitude_mode], f"attitude mode {attitude_mode!r}")


def known(load_w: float | None, what: str) -> float:
    if load_w is None:
        raise PowerModeError(f"the load of {what} is unknown: a number the power budget needs for it is missing or "
                             "TBD (Power › Power budget says which)")
    return load_w


def follows_budget(spacecraft) -> bool:
    """Whether the run's bus load follows the spacecraft's power budget."""
    section = getattr(spacecraft, "budgets", None)
    return section is not None and section.run is not None and spacecraft.power is not None


def run_loads(spacecraft) -> RunLoads:
    """The loads of every system mode and attitude mode of ``spacecraft``,
    whose run follows its budget (:func:`follows_budget`)."""
    section = spacecraft.budgets
    run = section.run
    modes = {}
    for mode in power_budget(spacecraft).modes:
        flow = mode.average
        modes[mode.mode] = flow.source_margined_w if run.margins else flow.source_w
    loss = section.distribution_loss.known if section.distribution_loss is not None else None
    margin = section.system_power_margin_percent.known if section.system_power_margin_percent is not None else None
    efficiency = {bus.name: bus.converter_efficiency.known if bus.converter_efficiency is not None else None
                  for bus in section.buses}
    holds = {}
    for item in run.pointing_loads:
        load = item.power_w.known
        if run.margins:
            load = system_margined_w(load, margin)
        holds[item.attitude_mode] = source_power_w(load, efficiency.get(item.bus), loss)
    return RunLoads(run.initial_mode, run.margins, modes, holds)


def first_attitude_mode(spacecraft) -> str | None:
    """The attitude mode ``spacecraft`` holds until something changes it:
    its ``fsw_mode``, "sun" with comms pointing (no pass yet), None without
    attitude control."""
    return COMMS_ATTITUDE_MODES[0] if spacecraft.comms_pointing is not None else spacecraft.fsw_mode


def check_known(scenario, spacecraft, loads: RunLoads) -> None:
    """Raise :class:`PowerModeError` when the run of ``spacecraft`` can need
    a load that is unknown."""
    for mode in modes_used(scenario, spacecraft):
        known(loads.modes[mode], f"system mode {mode!r}")
    for mode in attitude_modes_used(scenario, spacecraft):
        if mode in loads.holds:
            known(loads.holds[mode], f"attitude mode {mode!r}")


def attitude_modes_used(scenario, spacecraft) -> list[str]:
    """The attitude modes the run of ``spacecraft`` can hold: its
    ``fsw_mode``, comms pointing's two, and with an operations section that
    plans it the plan's (its default mode, its activity types', the
    contingency's Sun pointing)."""
    if spacecraft.comms_pointing is not None:
        return list(COMMS_ATTITUDE_MODES)
    names = [spacecraft.fsw_mode] if spacecraft.fsw_mode is not None else []
    section = getattr(scenario, "operations", None)
    if section is not None:
        planned = next((p for p in section.spacecraft if p.spacecraft == spacecraft.name), None)
        if planned is not None:
            names += [planned.default_pointing, *(kind.pointing for kind in section.activity_types)]
            if planned.contingency.safe_mode_soc is not None:
                names.append("sun")  # the contingency's safe pointing
    return list(dict.fromkeys(name for name in names if name))


def constant_load_w(spacecraft) -> float:
    """The bus load of ``spacecraft`` (it has a power system) for a tool
    that takes one number for the run (the thermal model's "bus" heat, the
    firmware bench): ``bus_idle_power_w``, or when the run follows the
    budget the load it starts with. Raises :class:`PowerModeError` when that
    is unknown."""
    if not follows_budget(spacecraft):
        return float(spacecraft.power.bus_idle_power_w)
    loads = run_loads(spacecraft)
    return loads.load_w(loads.initial_mode, first_attitude_mode(spacecraft))


# -- the checks before a run ---------------------------------------------------------------------------------------

def _drawn_apart(scenario, spacecraft) -> list[str]:
    """The loads the run draws from the battery on top of the bus load."""
    found = []
    handling = spacecraft.data_handling
    if handling is not None:
        found += [f"instrument {item.name} ({item.power_w:g} W, data_handling.instruments)"
                  for item in handling.instruments if item.power_w > 0.0]
        if handling.transmitter_power_w > 0.0:
            found.append(f"the transmitter ({handling.transmitter_power_w:g} W, data_handling.transmitter_power_w)")
    if spacecraft.comms_pointing is not None and spacecraft.comms_pointing.comms_power_w > 0.0:
        found.append(f"comms pointing ({spacecraft.comms_pointing.comms_power_w:g} W, comms_pointing.comms_power_w)")
    found += [f"the drive of array {array.name} ({array.drive_power_w:g} W, solar_arrays.drive_power_w)"
              for array in spacecraft.solar_arrays if array.drive_power_w]
    section = getattr(scenario, "operations", None)
    if section is not None and any(p.spacecraft == spacecraft.name for p in section.spacecraft):
        found += [f"activity type {kind.name} ({kind.power_w:g} W, operations.activity_types)"
                  for kind in section.activity_types if kind.power_w > 0.0]
    return found


def findings(scenario) -> list:
    """The findings of the spacecraft whose run follows its power budget:
    loads the run needs that are unknown (it will not start), loads it draws
    twice unless the budget leaves them out, attitude modes without a hold
    power when others have one."""
    found = []
    for sc in scenario.spacecraft:
        if not follows_budget(sc):
            continue
        loads = run_loads(sc)
        unknown = [f"system mode {name}" for name in modes_used(scenario, sc) if loads.modes.get(name) is None]
        attitudes = attitude_modes_used(scenario, sc)
        unknown += [f"attitude mode {name}" for name in attitudes if name in loads.holds and loads.holds[name] is None]
        if unknown:
            found.append(Finding(f"{sc.name}: budgets.run: the load of {', '.join(unknown)} is unknown, so the run will "
                                 "not start: a number the power budget needs for it is missing or TBD",
                                 "budget.run_unknown_load", actual=f"{len(unknown)} unknown load(s)",
                                 limit="every load the run uses known"))
        apart = _drawn_apart(scenario, sc)
        if apart:
            found.append(Finding(f"{sc.name}: budgets.run: the run also draws {', '.join(apart)} from the battery: the "
                                 "system modes must leave them out, or they count twice", "budget.run_counted_twice",
                                 actual=f"{len(apart)} load(s) on top of the system mode's",
                                 limit="each load in one place"))
        without = [name for name in attitudes if name not in loads.holds]
        if loads.holds and without:
            found.append(Finding(f"{sc.name}: budgets.run.pointing_loads has no hold power for {', '.join(without)}: it "
                                 "adds nothing to the bus load there", "budget.run_no_hold_power",
                                 actual=f"{len(without)} attitude mode(s) without a hold power",
                                 limit="a hold power for each attitude mode the run holds"))
    return found


# -- the run -------------------------------------------------------------------------------------------------------

class RunPower:
    """The bus load of one spacecraft in the run: the system mode and the
    attitude mode it is in now, and its power sink, which it sets."""

    def __init__(self, loads: RunLoads, sink, attitude_mode: str | None = None):
        self.loads = loads
        self.sink = sink  # simplePowerSink.SimplePowerSink
        self.mode = loads.initial_mode
        self.attitude_mode = attitude_mode
        self.switches = [(0.0, self.mode)]  # (t [s], system mode) from then on
        self.apply()

    def apply(self) -> None:
        self.sink.nodePowerOut = -self.loads.load_w(self.mode, self.attitude_mode)  # [W] a load: negative

    def set_mode(self, mode: str, t_s: float) -> None:
        """The spacecraft is in system mode ``mode`` from ``t_s`` on."""
        if mode not in self.loads.modes:
            raise PowerModeError(f"{mode!r} is not a system mode ({', '.join(self.loads.modes)})")
        self.mode = mode
        self.switches.append((float(t_s), mode))
        self.apply()

    def mode_index(self, time_s) -> np.ndarray:
        """The system mode in force at each of ``time_s``, as its place in
        ``budgets.modes`` (0 the first)."""
        order = list(self.loads.modes)
        starts = np.array([t for t, _mode in self.switches])  # [s]
        index = np.array([order.index(mode) for _t, mode in self.switches], dtype=float)
        at = np.searchsorted(starts, np.asarray(time_s, dtype=float) + 1.0e-6, side="right") - 1  # [s] rounding
        return index[np.clip(at, 0, len(index) - 1)]


def make_driver(name: str, run_power: RunPower, source):
    """The module that keeps ``run_power``'s sink at the hold power of the
    attitude mode the spacecraft is in, for a run that changes it (comms
    pointing, an operations plan). ``source`` is the module that chooses
    the mode: its ``attitudeMode``, one of its ``attitudeModes``."""
    from Basilisk.architecture import sysModel

    from . import native_modules

    class BusLoadDriver(sysModel.SysModel):
        def __init__(self):
            super().__init__()
            self.ModelTag = name
            self.runPower, self.source, self.names = run_power, source, list(source.attitudeModes)

        def follow(self, mode: str) -> None:
            """The bus load of the attitude mode ``mode``."""
            if mode != self.runPower.attitude_mode:
                self.runPower.attitude_mode = mode
                self.runPower.apply()

        def Reset(self, CurrentSimNanos):
            self.UpdateState(CurrentSimNanos)

        def UpdateState(self, CurrentSimNanos):
            self.follow(self.source.attitudeMode)

    return native_modules.of(BusLoadDriver)()
