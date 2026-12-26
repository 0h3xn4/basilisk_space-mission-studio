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
"""One thruster's solenoid valve and its driver (slice FIL-31, design
section 15.1 P2b), stepped in the driver's timer ticks.

The driver is open or shut in each tick, as the firmware's
``open_at_ns`` and ``close_at_ns`` say. On the driver's open edge the
valve starts to open, if the bus is at least the pull-in voltage; it is
open ``open_delay`` ticks later, if the driver is still open then (a
shorter pulse moves the armature too little and the valve stays shut).
On the close edge it starts to close and is shut ``close_delay`` ticks
later; an open edge before then keeps it open. Each open edge of the
driver is one cycle, whether the valve opens or not.

A valve stuck shut shuts at once and stays shut; a valve stuck open
opens at once and stays open. Freed of its fault, a valve follows the
driver again with its delays. The thrust itself, with its ramps, is
Basilisk's ``thrusterDynamicEffector`` (:mod:`..thr_bench`).
"""

from __future__ import annotations

from dataclasses import dataclass

STUCK_CLOSED, STUCK_OPEN = "closed", "open"


@dataclass
class ValveDrive:
    """One valve; times in ticks of the driver's timer."""

    open_delay: int  # [ticks]
    close_delay: int  # [ticks]
    drive: bool = False  # the driver, in the last tick
    open: bool = False  # the valve's position: open from opened to shut
    opens_at: int | None = None  # [tick] the valve will be open then
    shuts_at: int | None = None  # [tick] the valve will be shut then
    cycles: int = 0  # the driver's open edges so far

    @classmethod
    def of(cls, parameters, tick_s: float) -> ValveDrive:
        """The valve of ``parameters`` (schema.firmware.ValveParameters)
        with its delays in ticks of ``tick_s``."""
        return cls(round(parameters.open_delay_s / tick_s), round(parameters.close_delay_s / tick_s))

    def tick(self, k: int, drive: bool, pull_in: bool, stuck: str | None = None) -> bool:
        """The valve in tick ``k`` with the driver ``drive`` and the bus at
        the pull-in voltage or above (``pull_in``); True when the valve's
        future changed, so the thrust's on-time must be written again."""
        before = (self.open, self.opens_at, self.shuts_at)
        if drive and not self.drive:
            self.cycles += 1
            self.shuts_at = None
            if not self.open and pull_in:
                self.opens_at = k + self.open_delay
        elif self.drive and not drive:
            self.opens_at = None  # a pulse shorter than the open delay: the valve never opens
            if self.open:
                self.shuts_at = k + self.close_delay
        self.drive = drive
        if self.opens_at is not None and k >= self.opens_at:
            self.open, self.opens_at = True, None
        if self.shuts_at is not None and k >= self.shuts_at:
            self.open, self.shuts_at = False, None
        if stuck == STUCK_CLOSED:
            self.open, self.opens_at, self.shuts_at = False, None, None
        elif stuck == STUCK_OPEN:
            self.open, self.opens_at, self.shuts_at = True, None, None
        else:  # a valve freed of its fault follows the driver again
            self._follow(k, drive, pull_in)
        return (self.open, self.opens_at, self.shuts_at) != before

    def _follow(self, k: int, drive: bool, pull_in: bool) -> None:
        if self.open and not drive and self.shuts_at is None:
            self.shuts_at = k + self.close_delay
        elif not self.open and drive and self.opens_at is None and pull_in:
            self.opens_at = k + self.open_delay

    def on_ticks(self, k: int, horizon: int) -> int:
        """[ticks] From tick ``k``, how long the valve stays open as far as
        is known: to its close, or to ``horizon`` while the driver is open
        (the next step decides); 0 when it is shut."""
        if not self.open:
            return 0
        if self.shuts_at is not None:
            return self.shuts_at - k
        return max(horizon - k, 1)


def schedule(open_at_ns: int, close_at_ns: int, period_ns: int, tick_ns: int) -> tuple[int, int]:
    """(first, end) tick of the driver's open time in a step, each edge
    rounded to the nearest tick: open in ticks ``first <= j < end``; an
    open time at or past the step's end is none."""
    ticks = period_ns // tick_ns
    if open_at_ns >= period_ns or close_at_ns <= open_at_ns:
        return ticks, ticks
    first = min(round(open_at_ns / tick_ns), ticks)
    end = ticks if close_at_ns >= period_ns else min(round(close_at_ns / tick_ns), ticks)
    return first, max(first, end)
