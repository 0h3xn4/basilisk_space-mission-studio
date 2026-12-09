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
"""The time a repeatable action takes, for the timing limits of the tests.

Design rule 6 (``CLAUDE.md``, "Never freeze") is the requirement: nothing
over about 50 ms on the GUI thread. A shared CI runner can hold the
processor for another job in the middle of a single measurement, so one
slow sample does not show that the action itself is slow. An action that
is slow in itself is slow every time. Thus a test times an action that
it can repeat with the same result several times and compares the best
(the shortest) time with the limit, which stays unchanged (decision
TEST-1)."""

from __future__ import annotations

import time
from collections.abc import Callable

RUNS = 3  # the timed calls per measurement


def best_of(action: Callable[[], object], runs: int = RUNS, before: Callable[[], object] | None = None,
            after: Callable[[], object] | None = None) -> float:
    """The shortest of ``runs`` timed calls of ``action``, in seconds.

    ``before`` and ``after``, when given, are called before and after each
    timed call and are not timed: ``before`` puts back the state the action
    starts from, ``after`` waits for the work that the action starts
    elsewhere (a worker thread, for example)."""
    if runs < 1:
        raise ValueError(f"runs must be 1 or more, not {runs}")
    best = float("inf")  # [s]
    for _ in range(runs):
        if before is not None:
            before()
        start = time.perf_counter()
        action()
        best = min(best, time.perf_counter() - start)
        if after is not None:
            after()
    return best
