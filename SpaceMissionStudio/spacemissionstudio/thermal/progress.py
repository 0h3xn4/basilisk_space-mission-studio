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
"""What a thermal solve is doing, while it does it (thermal coherence
review TC-01, TC-02; slice S1): structured progress events and a
cooperative Cancel.

A caller that wants to follow a solve makes a :class:`Monitor` and runs
the solve inside :func:`watching`. The engine then reports, through
:func:`report`, each stage it enters (the geometry and fluxes, a case's
network, ray tracing, the periodic start, the transient, the half-step
check, heater sizing), each orbit of the periodic start with its
residual, and each step of a heater's sizing. Each report is also a
checkpoint: after :meth:`Monitor.cancel`, the next one raises
:class:`SolveCancelled`, which the caller catches.

Without a monitor (the command line, ``api.thermal``, sweeps, tests),
:func:`report` returns at once. A report only reads values the solver has
already computed, so the results are the same with or without a monitor.

The monitor lives in a context variable, so each thread (the GUI's
worker) sees only its own, and no solver signature changes. Nested
solves, such as the many solves of heater sizing, run inside
:func:`quiet`: their stages and orbits are not reported one by one (the
sizing reports its own steps), but they still check for Cancel.
"""

from __future__ import annotations

import contextvars
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

#: The kinds of :class:`Event`.
STAGE, ORBIT, SIZING, CASE_START, CASE_DONE, CASE_FAILED = (
    "stage", "orbit", "sizing", "case start", "case done", "case failed")


class SolveCancelled(Exception):  # noqa: N818 -- reads as what happened, like KeyboardInterrupt
    """Cancel was asked for: the solve stops at its next checkpoint."""


@dataclass(frozen=True)
class Event:
    """One thing a solve reports. ``case`` and its place (``case_index`` of
    ``case_count``, from 0) are the monitor's current case; ``elapsed_s``
    counts from the monitor's start. The other fields are set by kind:
    ``orbit`` (of ``max_orbits``) with its ``residual_k`` against
    ``tolerance_k`` for an orbit; ``heater``, ``power_w`` and ``margin_k``
    for a sizing step."""

    kind: str
    message: str
    case: str = ""
    case_index: int = -1
    case_count: int = 0
    elapsed_s: float = 0.0
    orbit: int | None = None
    max_orbits: int | None = None
    residual_k: float | None = None
    tolerance_k: float | None = None
    heater: str = ""
    power_w: float | None = None
    margin_k: float | None = None


class Monitor:
    """Follows one solve: passes each :class:`Event` to ``emit`` (from the
    solving thread) and holds the Cancel request (any thread)."""

    def __init__(self, emit: Callable[[Event], None] | None = None) -> None:
        self._emit = emit
        self._cancel = threading.Event()
        self._start = time.monotonic()
        self.case = ""
        self.case_index = -1
        self.case_count = 0
        self.events: list[Event] = []  # every event so far, oldest first

    def cancel(self) -> None:
        self._cancel.set()

    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def elapsed_s(self) -> float:
        return time.monotonic() - self._start

    def send(self, kind: str, message: str, **fields) -> Event:
        event = Event(kind, message, self.case, self.case_index, self.case_count, self.elapsed_s(), **fields)
        self.events.append(event)
        if self._emit is not None:
            self._emit(event)
        return event


_ACTIVE: contextvars.ContextVar[Monitor | None] = contextvars.ContextVar("thermal_monitor", default=None)
_QUIET: contextvars.ContextVar[int] = contextvars.ContextVar("thermal_monitor_quiet", default=0)


@contextmanager
def watching(monitor: Monitor) -> Iterator[Monitor]:
    """Report the solves run inside to ``monitor``."""
    token = _ACTIVE.set(monitor)
    try:
        yield monitor
    finally:
        _ACTIVE.reset(token)


@contextmanager
def quiet() -> Iterator[None]:
    """Inside: stages and orbits are not reported (Cancel still works)."""
    token = _QUIET.set(_QUIET.get() + 1)
    try:
        yield
    finally:
        _QUIET.reset(token)


def checkpoint() -> None:
    """Raise :class:`SolveCancelled` when the active monitor was cancelled."""
    monitor = _ACTIVE.get()
    if monitor is not None and monitor.cancelled():
        raise SolveCancelled("the thermal solve was cancelled")


def report(kind: str, message: str, **fields) -> None:
    """Tell the active monitor (if any) ``message``; a checkpoint too.
    Stages and orbits inside :func:`quiet` are only checkpoints."""
    monitor = _ACTIVE.get()
    if monitor is None:
        return
    checkpoint()
    if _QUIET.get() and kind in (STAGE, ORBIT):
        return
    monitor.send(kind, message, **fields)


def begin_case(name: str, index: int, count: int) -> None:
    """The active monitor's current case is ``name``, ``index`` of ``count``."""
    monitor = _ACTIVE.get()
    if monitor is None:
        return
    checkpoint()
    monitor.case, monitor.case_index, monitor.case_count = name, index, count
    monitor.send(CASE_START, f"case {index + 1} of {count}: {name}")


def end_case(message: str, failed: bool = False) -> None:
    """The active monitor's current case is done (or failed, ``message`` saying why)."""
    monitor = _ACTIVE.get()
    if monitor is not None:
        monitor.send(CASE_FAILED if failed else CASE_DONE, message)
