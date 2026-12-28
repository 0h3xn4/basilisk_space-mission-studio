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
"""Step and inspect in a debug run (``docs/developer/transparency-design.md``
release R5; slices TR-R5-01 to TR-R5-03, TR-R5-05, TR-R5-06, TR-R5-11 and
TR-R5-12, decisions DR-1 to DR-12).

A debug run is a separate mode (decision TR-4): the same build as a normal
run, plus the debug parts that :meth:`DebugSession.attach` adds when
``SimulationService.debug`` is set:

* the watch probe (``engine.watch_probe``), last in the dynamics task. At
  each task step it gives the step to the session, which checks the
  breakpoints and pauses there when asked;
* a terminal Basilisk event, checked every :data:`CANCEL_CHECK_STEPS` task
  steps, that ends ``ExecuteSimulation`` soon after Cancel, so a cancel
  while paused does not wait for the end of the run's chunk.

A normal run builds neither (``SimulationService.debug`` is ``None``).
Neither changes a number of the run: the probe only reads linked messages,
and the event only stops the run on Cancel. A debug run that is not paused
or stepped gives the series of a normal run, bit for bit (the tests).

**Where the run pauses.** In the probe's ``UpdateState``, after every other
module of the task step has run, on the worker thread: the run's state and
messages are those of that time, as a run that ends there leaves them. The
session then waits for a request from another thread (:meth:`DebugSession.pause`,
:meth:`step`, :meth:`continue_`, :meth:`run_to_time`, :meth:`run_to_event`,
:meth:`run_to_command`, :meth:`cancel`, :meth:`submit`). A request to read
the run (:func:`messages`, :func:`read_message`, :func:`read_states`) is a
function that :meth:`submit` runs on the worker thread while the run is
paused: Basilisk is not thread-safe, so nothing reads it from another
thread. A Mission Sequence can also pause before each of its commands
(:meth:`DebugSession.at_command`, from ``MissionEngine``'s ``on_step``).

**Breakpoints** (:class:`Breakpoint`) stop the run at the first task step
where they hold: at a time, on an event of the run (:data:`EVENT_KINDS`:
a pass starts or ends, the spacecraft enters or leaves the eclipse, a burn
starts or ends, the attitude mode changes), or on a condition on a field
of a message (above, below or crossing a value). The probe checks them at
each step; :meth:`DebugSession.cost_per_step_us` gives what that costs.

This module is Basilisk-free except the functions that read a built run.
"""

from __future__ import annotations

import itertools
import logging
import math
import queue
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from . import decision_log, watch_probe
from .watch_probe import WatchError, WatchField, WatchSamples

_logger = logging.getLogger(__name__)

#: The Cancel event is checked every this many task steps (decision DR-3):
#: Basilisk's loop then runs about 1 % slower, and a cancel ends the run
#: within that many steps.
CANCEL_CHECK_STEPS = 64
CANCEL_EVENT = "debugRun_cancel"

# The events a breakpoint or Run to next event stops on (decision DR-6).
PASS_START, PASS_END = "pass_start", "pass_end"
ECLIPSE_ENTRY, ECLIPSE_EXIT = "eclipse_entry", "eclipse_exit"
BURN_START, BURN_END = "burn_start", "burn_end"
MODE_CHANGE = "mode_change"
EVENT_KINDS = (PASS_START, PASS_END, ECLIPSE_ENTRY, ECLIPSE_EXIT, BURN_START, BURN_END, MODE_CHANGE)
EVENT_NAMES = {PASS_START: "pass starts", PASS_END: "pass ends", ECLIPSE_ENTRY: "eclipse entry",
               ECLIPSE_EXIT: "eclipse exit", BURN_START: "burn starts", BURN_END: "burn ends",
               MODE_CHANGE: "attitude mode changes"}
ECLIPSE_SUNLIGHT_BELOW = 1.0  # [-] engine.events' rule: in eclipse below full sunlight

# The tests of a condition breakpoint.
ABOVE, BELOW, CROSSES = "above", "below", "crosses"
TESTS = (ABOVE, BELOW, CROSSES)

# Why the run stopped (Stop.reason).
START, PAUSE, STEP, TIME, EVENT, COMMAND, BREAKPOINT = "start", "pause", "step", "time", "event", "command", "breakpoint"

# Session states.
NOT_STARTED, RUNNING, PAUSED, ENDED = "not started", "running", "paused", "ended"


class DebugError(RuntimeError):
    """A request the debug run cannot do now (the run is not paused, or
    it ended); the text says why."""


# -- what a stop is ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Stop:
    """Where and why the run stopped. ``t_s`` is the mission time [s],
    ``utc`` its ISO 8601 UTC text, ``detail`` the reason in words,
    ``breakpoint`` the number of the breakpoint that stopped it (else 0),
    ``event`` the :class:`RunEvent` it stopped on (else None)."""

    reason: str
    t_s: float
    utc: str
    detail: str
    breakpoint: int = 0
    event: RunEvent | None = None
    step: int = 0  # the task steps run so far


@dataclass(frozen=True)
class RunEvent:
    """An event of the run seen by the probe: :data:`EVENT_KINDS`, the
    spacecraft, and what else names it (a station, an attitude entry)."""

    kind: str
    spacecraft: str
    detail: str = ""

    @property
    def text(self) -> str:
        where = f" ({self.detail})" if self.detail else ""
        return f"{self.spacecraft}: {EVENT_NAMES.get(self.kind, self.kind)}{where}"


# -- breakpoints ------------------------------------------------------------------------------------------
@dataclass
class Breakpoint:
    """One breakpoint. ``kind`` is ``"time"`` (``time_s``, mission time
    [s]), ``"event"`` (``event``, one of :data:`EVENT_KINDS` or ``""`` for
    any; ``spacecraft``, ``""`` for any) or ``"condition"`` (``field``, a
    :class:`WatchField`; ``test``, one of :data:`TESTS`; ``value``, in the
    field's unit). ``number`` is given by the session; ``enabled`` and
    ``hits`` change as the run goes."""

    kind: str
    time_s: float = 0.0  # [s]
    event: str = ""
    spacecraft: str = ""
    field: WatchField | None = None
    test: str = ABOVE
    value: float = 0.0
    enabled: bool = True
    number: int = 0
    hits: int = 0

    def validate(self) -> None:
        """Raise ``ValueError`` when the breakpoint is not complete."""
        if self.kind == "time":
            if not math.isfinite(self.time_s) or self.time_s < 0.0:
                raise ValueError("a time breakpoint needs a time of 0 s or later")
        elif self.kind == "event":
            if self.event and self.event not in EVENT_KINDS:
                raise ValueError(f"unknown event {self.event!r} (known: {', '.join(EVENT_KINDS)})")
        elif self.kind == "condition":
            if self.field is None:
                raise ValueError("a condition breakpoint needs a field")
            if self.test not in TESTS:
                raise ValueError(f"unknown test {self.test!r} (known: {', '.join(TESTS)})")
            if not math.isfinite(self.value):
                raise ValueError("a condition breakpoint needs a finite value")
        else:
            raise ValueError(f"unknown breakpoint kind {self.kind!r}")

    @property
    def text(self) -> str:
        """What the breakpoint stops on, in words."""
        if self.kind == "time":
            return f"at t = {self.time_s:,.3f} s"
        if self.kind == "event":
            what = EVENT_NAMES.get(self.event, "any event")
            return f"{what} of {self.spacecraft}" if self.spacecraft else f"{what}, any spacecraft"
        verb = {ABOVE: "rises above", BELOW: "falls below", CROSSES: "crosses"}[self.test]
        return f"{self.watched.label} {verb} {self.value:g}"

    def to_dict(self) -> dict:
        """Plain data, for the breakpoints kept with the debug session."""
        found = {"kind": self.kind, "enabled": bool(self.enabled)}
        if self.kind == "time":
            found["time_s"] = float(self.time_s)
        elif self.kind == "event":
            found.update(event=self.event, spacecraft=self.spacecraft)
        else:
            found.update(field=self.watched.key, test=self.test, value=float(self.value))
        return found

    @property
    def watched(self) -> WatchField:
        """The field of a condition breakpoint."""
        if self.field is None:
            raise ValueError("a condition breakpoint needs a field")
        return self.field

    @classmethod
    def from_dict(cls, data: dict) -> Breakpoint:
        """The breakpoint of :meth:`to_dict`; raises ``ValueError`` for
        data that is not one."""
        try:
            kind = str(data["kind"])
            found = cls(kind=kind, enabled=bool(data.get("enabled", True)))
            if kind == "time":
                found.time_s = float(data["time_s"])
            elif kind == "event":
                found.event, found.spacecraft = str(data.get("event", "")), str(data.get("spacecraft", ""))
            else:
                found.field = WatchField.from_key(str(data["field"]))
                found.test, found.value = str(data.get("test", ABOVE)), float(data["value"])
        except (KeyError, TypeError) as error:
            raise ValueError(f"not a breakpoint: {data!r} ({error})") from None
        found.validate()
        return found


def _condition_holds(test: str, threshold: float, before: float | None, now: float) -> bool:
    """A condition breakpoint holds at the step where it becomes true
    (decision DR-7): above, the value rises above the threshold (or is
    above it at the first step checked); below, the same downward;
    crosses, the value passes the threshold either way between two steps."""
    if not math.isfinite(now):
        return False
    if test == ABOVE:
        return now > threshold and (before is None or not before > threshold)
    if test == BELOW:
        return now < threshold and (before is None or not before < threshold)
    if before is None or not math.isfinite(before):
        return False
    return (before - threshold) * (now - threshold) < 0.0 or (before != threshold and now == threshold)


# -- the events the probe sees --------------------------------------------------------------------------
class _EventDetector:
    """The run's events, step by step (decision DR-6): each pass over a
    station (the access message's ``hasAccess``), the eclipse (the
    spacecraft's ``shadowFactor`` below full sunlight), burns (a
    thruster's ``thrustFactor`` above 0, a finite burn, and the Mission Sequence's
    impulsive burns) the attitude timeline's entry and the pointing mode. Only linked
    messages are read."""

    def __init__(self, service):
        self.service = service
        self._sources: list[tuple[str, str, str, Callable[[], object]]] = []  # (kind, spacecraft, detail, read)
        self._before: dict[int, object] = {}
        by_tag = {handle.sc_object.ModelTag: name for name, handle in service.spacecraft_handles.items()}
        for (station, tag), msg in getattr(service, "_access_out_msgs", {}).items():
            if _linked(msg):
                self._sources.append(("pass", by_tag.get(tag, tag), station,
                                      lambda msg=msg: bool(msg.read().hasAccess)))
        for name, handle in service.spacecraft_handles.items():
            eclipse = getattr(handle, "eclipse_out_msg", None)
            if _linked(eclipse):
                self._sources.append(("eclipse", name, "", lambda msg=eclipse:
                                      float(msg.read().shadowFactor) < ECLIPSE_SUNLIGHT_BELOW))
            thrusters = getattr(getattr(handle, "thruster_effector", None), "thrusterOutMsgs", None) or ()
            linked = [msg for msg in thrusters if _linked(msg)]
            if linked:
                self._sources.append(("burn", name, "thrusters",
                                      lambda msgs=linked: any(float(m.read().thrustFactor) > 0.0 for m in msgs)))
            finite = getattr(handle, "finite_burn_controller", None)
            if finite is not None:
                self._sources.append(("burn", name, "finite burn", lambda c=finite: c.burning))
            timeline = getattr(handle, "attitude_timeline", None)
            if timeline is not None:
                self._sources.append(("mode", name, "attitude timeline", lambda t=timeline: int(t.active)))
            manager = getattr(handle, "mode_manager", None)
            if manager is not None:
                self._sources.append(("pointing mode", name, "", lambda m=manager: m.names[m.active]))
            self._sources.append(("impulse", name, "impulsive", lambda name=name: len(
                getattr(service, "_impulsive_burns", {}).get(name, ()))))

    def events(self) -> list[RunEvent]:
        """The events since the last call (none at the first)."""
        found = []
        for index, (kind, spacecraft, detail, read) in enumerate(self._sources):
            try:
                now = read()
            except Exception:  # noqa: BLE001 - one source must not stop the run
                _logger.debug("Debug run: the %s source of %s was not read", kind, spacecraft, exc_info=True)
                continue
            before = self._before.get(index)
            self._before[index] = now
            if before is None or now == before:
                continue
            if kind == "pass":
                found.append(RunEvent(PASS_START if now else PASS_END, spacecraft, detail))
            elif kind == "eclipse":
                found.append(RunEvent(ECLIPSE_ENTRY if now else ECLIPSE_EXIT, spacecraft))
            elif kind == "burn":
                found.append(RunEvent(BURN_START if now else BURN_END, spacecraft, detail))
            elif kind == "impulse":
                found.append(RunEvent(BURN_START, spacecraft, detail))
            elif kind == "pointing mode":
                found.append(RunEvent(MODE_CHANGE, spacecraft, str(now)))
            else:
                entry = int(now)  # type: ignore[call-overload]  # the timeline's active entry, -1 for none
                found.append(RunEvent(MODE_CHANGE, spacecraft, f"entry {entry + 1}" if entry >= 0 else "no entry"))
        return found


def _linked(msg) -> bool:
    try:
        watch_probe.check_linked(msg, "")
    except WatchError:
        return False
    return True


# -- the session ------------------------------------------------------------------------------------------
@dataclass
class _Mode:
    """What the run does until its next stop."""

    kind: str = "continue"  # continue, step, time, event, command
    until_s: float = 0.0  # [s] for time


@dataclass
class _Request:
    resume: _Mode | None = None
    call: Callable | None = None
    future: Future | None = None
    meta: dict = field(default_factory=dict)


class DebugSession:
    """The controls of one debug run (module docstring).

    The run's thread (the worker) runs the scenario as usual with
    ``SimulationService.debug = session``; any other thread controls it.
    ``on_stop(stop)``, ``on_resume()`` and ``on_end()`` are called on the
    worker thread; a GUI sends them on as Qt signals. ``stop_at_start``:
    the run pauses at t = 0, before its first task step."""

    def __init__(self, *, stop_at_start: bool = True, on_stop: Callable[[Stop], None] | None = None,
                 on_resume: Callable[[], None] | None = None, on_end: Callable[[], None] | None = None,
                 breakpoints: list[Breakpoint] | None = None, watches: list[WatchField] | None = None):
        self.on_stop, self.on_resume, self.on_end = on_stop, on_resume, on_end
        self._lock = threading.Lock()
        self._requests: queue.Queue[_Request] = queue.Queue()
        self._mode = _Mode("step" if stop_at_start else "continue")
        self._pause_requested = False
        self._cancelled = False
        self.state = NOT_STARTED
        self.stop: Stop | None = None
        self.service: Any = None  # the SimulationService of the run (set by attach)
        self.probe: Any = None
        self.epoch: datetime | None = None
        self.samples = WatchSamples()
        self._numbers = itertools.count(1)
        self._breakpoints: list[Breakpoint] = []
        self._watches: list[WatchField] = []
        self.refused: dict[str, str] = {}  # field key -> why it is not watched
        self.decision_logs: list = []  # the controllers' engine.decision_log.DecisionLog, every segment's (R5-17)
        self.edits: list[dict] = []  # the values set by hand while paused (R5-19): the run's provenance keeps them
        self.fields_version = 0
        self._last_values: dict[str, float] = {}  # the fields at the step before
        self._fired_times: set[int] = set()
        self._events: _EventDetector | None = None
        self.steps = 0
        self._started_s = 0.0  # [s] the mission time the run resumed at
        self._stop_at_start = stop_at_start
        for breakpoint in breakpoints or ():
            self.add_breakpoint(breakpoint)
        for watch in watches or ():
            self.add_watch(watch)

    # -- the run's side (worker thread) ---------------------------------------------------------------
    def attach(self, service) -> None:
        """Add the debug parts to ``service`` (``SimulationService.initialize``
        calls this after the seeds are assigned, before
        ``InitializeSimulation``). A long run calls it once per segment."""
        from Basilisk.utilities import macros

        from ..schema.epochs import parse_epoch_utc

        self.service = service
        self.probe = watch_probe.attach(service, self)
        decision_log.attach(service, self.decision_logs)
        if self.epoch is None:  # the first segment's: a long run's later segments start later
            self.epoch = parse_epoch_utc(service.scenario.epoch_utc)
        self._events = None
        self._last_values = {}
        if self.state == NOT_STARTED:
            self.state = RUNNING
        period_ns = macros.sec2nano(service.scenario.sim_settings.dynamics_task_rate_s)
        service.scSim.createNewEvent(CANCEL_EVENT, max(1, period_ns) * CANCEL_CHECK_STEPS, True,
                                     conditionFunction=lambda _sim: self._cancelled, terminal=True)

    def should_cancel(self) -> bool:
        """True once :meth:`cancel` was asked (the worker's ``should_cancel``)."""
        return self._cancelled

    def record(self, t_s: float, values: dict[str, float]) -> None:
        """The probe read the fields ``values`` at ``t_s`` [s]."""
        for key in values:
            if key in self._watched_keys:
                self.samples.append(key, t_s, values[key])

    def watch_refused(self, watch: WatchField, why: str) -> None:
        """The probe cannot read ``watch``: kept, to say why."""
        self.refused[watch.key] = why
        _logger.info("Debug run: %s is not watched: %s", watch.label, why)

    def at_step(self, now_ns: int, t_s: float, values: dict[str, float] | None) -> int:
        """The probe's task step at ``t_s`` [s]: check the breakpoints and
        the mode, and pause when one asks. Returns the wall time waited
        [ns] (left out of the probe's cost)."""
        self.steps += 1
        if self._cancelled:
            return 0
        stop = self._stop_here(t_s, values)
        if values is not None:
            self._last_values = values
        if stop is None:
            return 0
        started = time.perf_counter_ns()
        self._wait(stop)
        return time.perf_counter_ns() - started

    def at_command(self, number: int, total: int, command) -> None:
        """A Mission Sequence's command ``number`` of ``total`` starts:
        pause here for Run to next command, Pause or Step (worker thread)."""
        if self._cancelled or self.service is None:
            return
        if self._mode.kind in ("command", "step") or self._pause_requested:
            self._pause_requested = False
            label = getattr(command, "label", None) or getattr(command, "kind", "command")
            self._wait(self._make_stop(COMMAND, self._now_s(),
                                       f"before Mission Sequence command {number} of {total} ({label})"))

    def ended(self) -> None:
        """The run ended (finished, failed or cancelled): no more stops."""
        self.state = ENDED
        self._fail_waiting("the debug run ended")
        if self.on_end is not None:
            self.on_end()

    def _now_s(self) -> float:
        sim = self.service.scSim
        return sim.TotalSim.CurrentNanos * 1.0e-9 + getattr(self.service, "mission_elapsed_offset_s", 0.0)  # [s]

    def _stop_here(self, t_s: float, values: dict[str, float] | None) -> Stop | None:
        """The stop at this step, or None (in order: Pause, the mode,
        then the breakpoints)."""
        events = self._run_events() if self._wants_events() else []
        stop = None
        if self._pause_requested:
            self._pause_requested = False
            stop = self._make_stop(PAUSE, t_s, "paused")
        mode = self._mode
        if stop is None and mode.kind == "step":
            first = self.stop is None and self._stop_at_start
            stop = self._make_stop(START if first else STEP, t_s, "the start of the run" if first
                                   else "one task step")
        if stop is None and mode.kind == "time" and t_s >= mode.until_s - 1.0e-9:
            stop = self._make_stop(TIME, t_s, f"ran to t = {mode.until_s:,.3f} s")
        if stop is None and mode.kind == "event" and events:
            stop = self._make_stop(EVENT, t_s, f"next event: {events[0].text}", event=events[0])
        breakpoint_stop = self._breakpoint_stop(t_s, values, events)
        return stop or breakpoint_stop

    def _wants_events(self) -> bool:
        return self._mode.kind == "event" or any(b.enabled and b.kind == "event" for b in self._breakpoints)

    def _run_events(self) -> list[RunEvent]:
        if self._events is None:
            self._events = _EventDetector(self.service)
        return self._events.events()

    def _breakpoint_stop(self, t_s: float, values, events) -> Stop | None:
        found = None
        for breakpoint in list(self._breakpoints):
            if not breakpoint.enabled:
                continue
            hit, event = False, None
            if breakpoint.kind == "time":
                if t_s >= breakpoint.time_s - 1.0e-9 and breakpoint.number not in self._fired_times:
                    self._fired_times.add(breakpoint.number)
                    hit = True
            elif breakpoint.kind == "event":
                event = next((e for e in events if (not breakpoint.event or e.kind == breakpoint.event)
                              and (not breakpoint.spacecraft or e.spacecraft == breakpoint.spacecraft)), None)
                hit = event is not None
            elif values is not None and breakpoint.watched.key in values:
                key = breakpoint.watched.key
                hit = _condition_holds(breakpoint.test, breakpoint.value, self._last_values.get(key), values[key])
            if hit:
                breakpoint.hits += 1
                if found is None:
                    what = f"breakpoint {breakpoint.number}: {breakpoint.text}"
                    if event is not None:
                        what += f" ({event.text})"
                    elif breakpoint.kind == "condition":
                        what += f" (now {values[breakpoint.watched.key]:g})"
                    found = self._make_stop(BREAKPOINT, t_s, what, breakpoint=breakpoint.number, event=event)
        return found

    def _make_stop(self, reason: str, t_s: float, detail: str, *, breakpoint: int = 0,
                   event: RunEvent | None = None) -> Stop:
        utc = ""
        if self.epoch is not None:
            from . import time_system

            when = time_system.elapsed_to_utc(self.epoch, [t_s])[0]  # the simulation counts TDB seconds
            when += timedelta(microseconds=500)  # to the nearest millisecond, not down to it
            utc = when.isoformat(timespec="milliseconds") + "Z"
        return Stop(reason, float(t_s), utc, detail, breakpoint, event, self.steps)

    def _wait(self, stop: Stop) -> None:
        """Pause at ``stop`` until a request resumes the run; run the
        read requests meanwhile (worker thread)."""
        self.stop, self.state = stop, PAUSED
        self._mode = _Mode("continue")
        if self.on_stop is not None:
            self.on_stop(stop)
        while True:
            request = self._requests.get()
            if request.call is not None:
                self._run(request)
                continue
            if request.resume is not None:
                if request.resume.kind == "cancel":
                    self._cancelled = True
                else:
                    self._mode = request.resume
                self._started_s = stop.t_s
                break
        self.state = RUNNING
        if self.on_resume is not None:
            self.on_resume()

    def _run(self, request: _Request) -> None:
        if request.future is None or request.call is None:
            return
        if not request.future.set_running_or_notify_cancel():
            return
        try:
            request.future.set_result(request.call(self))
        except BaseException as error:  # noqa: BLE001 - the caller gets it from the future
            request.future.set_exception(error)

    def _fail_waiting(self, why: str) -> None:
        while True:
            try:
                request = self._requests.get_nowait()
            except queue.Empty:
                return
            if request.future is not None and request.future.set_running_or_notify_cancel():
                request.future.set_exception(DebugError(why))

    # -- the controls (any thread) ---------------------------------------------------------------------
    def pause(self) -> None:
        """Pause at the next task step (or before the next command). Also
        right after a resume that the run has not taken up yet."""
        if self.state != ENDED and not self._cancelled:
            self._pause_requested = True

    def continue_(self) -> None:
        """Run on until a breakpoint, Pause or the end."""
        self._resume(_Mode("continue"))

    def step(self) -> None:
        """Run one task step."""
        self._resume(_Mode("step"))

    def run_to_time(self, t_s: float) -> None:
        """Run to the first task step at or after mission time ``t_s`` [s]."""
        if not math.isfinite(t_s):
            raise ValueError("Run to needs a time")
        if self.stop is not None and t_s <= self.stop.t_s:
            raise ValueError(f"t = {t_s:,.3f} s is not after the run's time, t = {self.stop.t_s:,.3f} s")
        self._resume(_Mode("time", float(t_s)))

    def run_to_event(self) -> None:
        """Run to the next event of the run (:data:`EVENT_KINDS`)."""
        self._resume(_Mode("event"))

    def run_to_command(self) -> None:
        """Run to the start of the next Mission Sequence command."""
        self._resume(_Mode("command"))

    def cancel(self) -> None:
        """End the run: at once when paused, else within
        :data:`CANCEL_CHECK_STEPS` task steps (the worker's
        ``should_cancel`` then ends it as a cancelled run)."""
        self._cancelled = True
        self._pause_requested = False
        if self.state == PAUSED:
            self._requests.put(_Request(resume=_Mode("cancel")))

    def _resume(self, mode: _Mode) -> None:
        if self.state != PAUSED:
            raise DebugError("the debug run is not paused")
        self._requests.put(_Request(resume=mode))

    def submit(self, call: Callable[[DebugSession], object]) -> Future:
        """Run ``call(session)`` on the worker thread while the run is
        paused; the result (or the error) comes in the future. Raises
        :class:`DebugError` when the run is not paused."""
        if self.state != PAUSED:
            raise DebugError("the run is not paused: pause it first")
        future: Future = Future()
        self._requests.put(_Request(call=call, future=future))
        return future

    # -- breakpoints and watches (any thread) ------------------------------------------------------------
    def add_breakpoint(self, breakpoint: Breakpoint) -> Breakpoint:
        """Add ``breakpoint`` (validated); it gets the next number."""
        breakpoint.validate()
        with self._lock:
            breakpoint = replace(breakpoint, number=next(self._numbers), hits=0)
            self._breakpoints = [*self._breakpoints, breakpoint]
            if breakpoint.kind == "condition":
                self.fields_version += 1
        return breakpoint

    def remove_breakpoint(self, number: int) -> None:
        with self._lock:
            self._breakpoints = [b for b in self._breakpoints if b.number != number]
            self._fired_times.discard(number)
            self.fields_version += 1

    def set_enabled(self, number: int, enabled: bool) -> None:
        with self._lock:
            for breakpoint in self._breakpoints:
                if breakpoint.number == number:
                    breakpoint.enabled = bool(enabled)

    def breakpoints(self) -> list[Breakpoint]:
        """The breakpoints, in the order added."""
        return list(self._breakpoints)

    def add_watch(self, watch: WatchField) -> None:
        """Watch ``watch``: its value is kept at each step from the next one."""
        with self._lock:
            if watch not in self._watches:
                self._watches = [*self._watches, watch]
                self.refused.pop(watch.key, None)
                self.fields_version += 1

    def remove_watch(self, watch: WatchField) -> None:
        with self._lock:
            self._watches = [w for w in self._watches if w != watch]
            self.fields_version += 1
        self.samples.clear(watch.key)

    def watches(self) -> list[WatchField]:
        return list(self._watches)

    @property
    def _watched_keys(self) -> set[str]:
        return {watch.key for watch in self._watches}

    def fields(self) -> list[WatchField]:
        """The fields the probe reads: the watches and the fields of the
        condition breakpoints."""
        found = list(self._watches)
        for breakpoint in self._breakpoints:
            if breakpoint.kind == "condition" and breakpoint.field is not None and breakpoint.field not in found:
                found.append(breakpoint.field)
        return found

    def cost_per_step_us(self) -> float:
        """The probe's mean wall time per task step [µs]: the watches and
        the breakpoints' checks (decision DR-8; waits left out)."""
        probe = self.probe
        if probe is None or not probe.steps:
            return 0.0
        return probe.busyNs / probe.steps / 1000.0  # [us]


# -- reading a paused run (worker thread, through DebugSession.submit) ----------------------------------------
def messages(session: DebugSession) -> list[dict]:
    """The output messages of the run, in execution order of their
    modules: ``key`` (``module/message``), ``module``, ``message``,
    ``payload`` (its type), ``spacecraft`` (``""`` for shared ones),
    ``linked`` (only a linked message can be read)."""
    from . import pipeline

    sim = session.service.scSim
    snapshot = pipeline.with_owners(pipeline.snapshot(sim), list(session.service.spacecraft_handles))
    outputs = watch_probe.output_messages(sim)
    found = []
    for module in pipeline.in_order(snapshot):
        if module["key"] == watch_probe.PROBE_TAG:
            continue
        for name in module["outputs"]:
            msg, payload = outputs.get((module["key"], name), (None, module["payloads"].get(name, "")))
            found.append({"key": f"{module['key']}/{name}", "module": module["key"], "message": name,
                          "payload": payload, "spacecraft": module.get("spacecraft", ""), "linked": _linked(msg)})
    return found


#: The units of the payloads a debug run reads most that have no vendored C
#: header (``engine.pipeline`` takes the units of the others from theirs),
#: as Basilisk 2.12's headers in ``architecture/msgPayloadDefC`` give them
#: (decision DR-10).
PAYLOAD_UNITS = {
    "SCStatesMsgPayload": {"r_BN_N": "m", "v_BN_N": "m/s", "r_CN_N": "m", "v_CN_N": "m/s", "sigma_BN": "-",
                           "omega_BN_B": "rad/s", "omegaDot_BN_B": "rad/s^2", "TotalAccumDVBdy": "m/s",
                           "TotalAccumDV_BN_B": "m/s", "TotalAccumDV_CN_N": "m/s",
                           "nonConservativeAccelpntB_B": "m/s^2", "MRPSwitchCount": "-"},
    "EclipseMsgPayload": {"shadowFactor": "-"},
    "AccessMsgPayload": {"hasAccess": "-", "slantRange": "m", "elevation": "rad", "azimuth": "rad",
                         "range_dot": "m/s", "el_dot": "rad/s", "az_dot": "rad/s", "r_BL_L": "m", "v_BL_L": "m/s",
                         "sunIncidenceAngle": "rad", "scViewAngle": "rad", "glareFactor": "-"},
    "SpicePlanetStateMsgPayload": {"J2000Current": "s", "PositionVector": "m", "VelocityVector": "m/s",
                                   "J20002Pfix": "-", "J20002Pfix_dot": "1/s", "computeOrient": "-"},
    "AtmoPropsMsgPayload": {"neutralDensity": "kg/m^3", "localTemp": "K"},
    "PowerStorageStatusMsgPayload": {"storageLevel": "W*s", "storageCapacity": "W*s", "currentNetPower": "W"},
    "SCMassPropsMsgPayload": {"massSC": "kg", "c_B": "m", "ISC_PntB_B": "kg*m^2"},
}


def read_message(session: DebugSession, module: str, message: str) -> dict:
    """The payload of one output message now: ``producer`` (the module),
    ``payload`` (its type), ``t_s`` [s] and ``utc`` (the time of the stop)
    and ``fields`` (``engine.pipeline.read_payload``'s entries: name,
    value, unit, C type, description). Raises :class:`WatchError` for a
    message that is not linked or not in the run."""
    from . import pipeline

    msg, payload = watch_probe.output_messages(session.service.scSim).get((module, message), (None, ""))
    watch_probe.check_linked(msg, f"{module}.{message}")
    stop = session.stop
    fields = pipeline.read_payload(msg)
    units = PAYLOAD_UNITS.get(payload, {})
    for entry in fields:
        if not entry.get("unit") and entry["name"] in units:
            entry["unit"] = units[entry["name"]]
    return {"producer": module, "message": message, "payload": payload,
            "t_s": stop.t_s if stop else 0.0, "utc": stop.utc if stop else "", "fields": fields}


#: The spacecraft states read from the dynamics manager: the state name's
#: attribute on the hub, the name shown, the unit (decision DR-9).
HUB_STATES = (("nameOfHubPosition", "position r_BN_N", "m"), ("nameOfHubVelocity", "velocity v_BN_N", "m/s"),
              ("nameOfHubSigma", "attitude sigma_BN", "-"), ("nameOfHubOmega", "body rate omega_BN_B", "rad/s"))


def read_states(session: DebugSession) -> dict[str, list[dict]]:
    """Each spacecraft's states from its dynamics manager now:
    ``{spacecraft: [{"name", "state", "value", "unit"}]}``, ``value`` a
    list of floats."""
    found = {}
    for name, handle in session.service.spacecraft_handles.items():
        sc = handle.sc_object
        rows = []
        for attribute, label, unit in HUB_STATES:
            state_name = getattr(sc.hub, attribute, "")
            state = sc.dynManager.getStateObject(state_name) if state_name else None
            if state is None:
                continue
            value = [float(row[0]) if isinstance(row, (list, tuple)) else float(row) for row in state.getState()]
            rows.append({"name": label, "state": state_name, "value": value, "unit": unit})
        found[name] = rows
    return found


def check_field(session: DebugSession, watch: WatchField) -> float:
    """The value of ``watch`` now; raises :class:`WatchError` when it
    cannot be watched (a check before it is added)."""
    msg, _payload = watch_probe.output_messages(session.service.scSim).get((watch.module, watch.message), (None, ""))
    watch_probe.check_linked(msg, f"{watch.module}.{watch.message}")
    return watch_probe.field_value(watch_probe.payload_of(msg), watch.field, watch.index)


def numeric_fields(entries: list[dict], prefix: str = "") -> list[tuple[str, int | None, str]]:
    """The fields of a payload (``read_message``'s ``fields``) that can be
    watched: ``(field, index, unit)`` for each number and each element of a
    list of numbers (nested objects are left out)."""
    found: list[tuple[str, int | None, str]] = []
    for entry in entries:
        value, unit = entry.get("value"), entry.get("unit", "")
        name = prefix + entry["name"]
        if isinstance(value, bool) or isinstance(value, (int, float)):
            found.append((name, None, unit))
        elif isinstance(value, list) and value and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                       for v in value):
            found.extend((name, index, unit) for index in range(len(value)))
    return found


# -- set a value while paused (slice TR-R5-19) -------------------------------------------------------------
def _edit(session: DebugSession, kind: str, target: str, field: str, index: int | None, old: float, new: float,
          unit: str) -> dict:
    """Keep the edit in ``session.edits`` (the run's provenance,
    ``RunProvenance.debug_edits``) and return it."""
    stop = session.stop
    record = {"t_s": stop.t_s if stop else 0.0, "utc": stop.utc if stop else "", "kind": kind, "target": target,
              "field": field, "index": index, "old": old, "new": new, "unit": unit}
    session.edits.append(record)
    return record


def _number(value) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise DebugError(f"{value!r} is not a number") from None
    if number != number or number in (float("inf"), float("-inf")):
        raise DebugError("the value must be a finite number")
    return number


def set_state(session: DebugSession, spacecraft: str, state: str, index: int, value: float) -> dict:
    """Set element ``index`` of a hub state (``state``: a name of
    :data:`HUB_STATES`, as shown or as the dynamics manager names it) of
    ``spacecraft`` to ``value``, in the units :data:`HUB_STATES` gives.
    The integrator starts the next task step from it. Returns the edit,
    kept in the run's provenance (decision DR-20)."""
    number = _number(value)
    handle = session.service.spacecraft_handles.get(spacecraft) if session.service is not None else None
    if handle is None:
        raise DebugError(f"{spacecraft!r} is not a spacecraft of this run")
    sc = handle.sc_object
    for attribute, label, unit in HUB_STATES:
        state_name = getattr(sc.hub, attribute, "")
        if state in (label, state_name, attribute):
            break
    else:
        raise DebugError(f"{state!r} is not a state that can be set: "
                         f"{', '.join(label for _a, label, _u in HUB_STATES)}")
    data = sc.dynManager.getStateObject(state_name)
    rows = [[float(row[0]) if isinstance(row, (list, tuple)) else float(row)] for row in data.getState()]
    if not 0 <= index < len(rows):
        raise DebugError(f"{label} has {len(rows)} elements, so element {index} does not exist")
    old = rows[index][0]
    rows[index] = [number]
    data.setState(rows)
    new = float(data.getState()[index][0])
    return _edit(session, "state", f"{spacecraft}: {label}", state_name, index, old, new, unit)


def set_message_field(session: DebugSession, module: str, message: str, field: str, index: int | None,
                      value: float) -> dict:
    """Set the number ``field`` (element ``index``) of the output message
    ``module.message`` to ``value``. The value holds until the producer
    writes the message again, in the next task step: the modules that
    read it before that read the value set. Only a linked message is set
    (as it is read, :func:`read_message`). Returns the edit, kept in the
    run's provenance (decision DR-20)."""
    number = _number(value)
    msg: Any
    msg, payload_type = watch_probe.output_messages(session.service.scSim).get((module, message), (None, ""))
    watch_probe.check_linked(msg, f"{module}.{message}")
    payload = watch_probe.payload_of(msg)
    old = watch_probe.field_value(payload, field, index)  # a number of the payload, or WatchError
    if index is None:
        setattr(payload, field, number)
    else:
        values = list(getattr(payload, field))
        values[index] = [number] if isinstance(values[index], (list, tuple)) else number
        setattr(payload, field, values)
    if not hasattr(msg, "payloadPointer"):  # a C++ message: read gave a copy, written back now
        msg.write(payload, session.service.scSim.TotalSim.CurrentNanos)
    new = watch_probe.field_value(watch_probe.payload_of(msg), field, index)
    unit = PAYLOAD_UNITS.get(payload_type, {}).get(field, "")
    return _edit(session, "message", f"{module}.{message}", field, index, old, new, unit)
