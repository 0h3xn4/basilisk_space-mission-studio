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
"""Real-time pacing of a SIL run (idea I42-23 from the review of NASA's
42 simulator): with a factor, each step goes to the program no earlier
than its simulation time divided by the factor after the first step, on
the host's clock. 1 is real time, 2 twice as fast, 0.5 half as fast.
Without a factor the run goes as fast as the program answers (lockstep,
as before).

A run that cannot keep up does not skip steps: it falls behind, and the
summary says how far.
"""
from __future__ import annotations

import time
from collections.abc import Callable

LATE_S = 1e-3  # [s] a step that starts later than this after its time counts as late
MIN_FACTOR = 1e-3
MAX_FACTOR = 1e6


class Pacer:
    """Waits before each step until the host's clock reaches the step's
    time (:meth:`wait`), and counts the steps it could not hold."""

    def __init__(self, factor: float, clock: Callable[[], int] = time.perf_counter_ns,
                 sleep: Callable[[float], None] = time.sleep):
        if not MIN_FACTOR <= factor <= MAX_FACTOR:
            raise ValueError(f"a pace of {factor:g} is out of range ({MIN_FACTOR:g} to {MAX_FACTOR:g})")
        self.factor = float(factor)
        self._clock, self._sleep = clock, sleep
        self._origin: tuple[int, int] | None = None  # (simulation time [ns], host clock [ns]) of the first step
        self.steps = 0
        self.late_steps = 0
        self.max_lag_s = 0.0  # [s]

    def wait(self, time_ns: int) -> None:
        """Hold the step at ``time_ns`` [ns] until its time on the host's clock."""
        now = self._clock()
        self.steps += 1
        if self._origin is None:
            self._origin = (time_ns, now)
            return
        target = self._origin[1] + (time_ns - self._origin[0]) / self.factor
        if now < target:
            self._sleep((target - now) * 1e-9)
            return
        lag_s = (now - target) * 1e-9
        self.max_lag_s = max(self.max_lag_s, lag_s)
        if lag_s > LATE_S:
            self.late_steps += 1

    def summary(self) -> dict:
        """``factor``, ``steps``, ``late_steps`` and ``max_lag_s`` [s]: the report's ``pacing``."""
        return {"factor": self.factor, "steps": self.steps, "late_steps": self.late_steps,
                "max_lag_s": self.max_lag_s}
