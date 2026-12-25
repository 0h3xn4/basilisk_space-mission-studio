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
"""The watch probe of a debug run (``docs/developer/transparency-design.md``
release R5; slices TR-R5-08 and TR-R5-09, decisions DR-1 to DR-4).

* :class:`WatchField`: one number of one message: the module that writes
  the message, the message's name as the pipeline gives it
  (``engine.pipeline.snapshot``), the payload field and, for an array
  field, the index of the element.
* :class:`WatchSamples`: the values of the watched fields, one per task
  step, kept on the worker thread and copied out on the GUI thread
  (thread-safe).
* The probe (:func:`attach`): a Basilisk ``sysModel.SysModel`` added to the
  dynamics task, last in it, in a debug run only (``SimulationService.debug``;
  a normal run builds none, decision TR-4). At each task step it reads the
  watched fields, then gives the step to its debug session
  (``engine.run_control.DebugSession``), which checks the breakpoints and
  pauses the run there when asked. Without watches and breakpoints it reads
  nothing. It only reads messages that are linked (a read of an unlinked
  output links it and can change the run, ``engine.pipeline.read_payload``),
  so no number that the run computes changes. It is added after the run's
  random seeds are assigned, so it has none and is not in the provenance.

This module is Basilisk-free except :func:`attach` and the probe's class.
"""

from __future__ import annotations

import logging
import math
import re
import threading
import time
from dataclasses import dataclass

import numpy as np

_logger = logging.getLogger(__name__)

PROBE_TAG = "debugRunProbe"
#: The most samples kept per watched field; past it every second sample is
#: dropped and the stride doubles, so a long run keeps its whole span.
MAX_SAMPLES = 100_000

_FIELD = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(?:\[(\d+)\])?$")


class WatchError(ValueError):
    """A field that cannot be watched: the message is unknown or not
    linked, the field is not in its payload, or it is not a number."""


@dataclass(frozen=True)
class WatchField:
    """One number of one message.

    ``module`` is the key of the module that writes the message (as
    ``engine.pipeline.snapshot`` gives it), ``message`` its output name
    (``scStateOutMsg``, ``planetStateOutMsgs[0]``), ``field`` the payload
    field and ``index`` the element of an array field (``None`` for a
    number)."""

    module: str
    message: str
    field: str
    index: int | None = None

    @property
    def key(self) -> str:
        """``module/message/field[index]``: one text per field, also its
        name in the saved breakpoints."""
        return f"{self.module}/{self.message}/{self.label_field}"

    @property
    def label_field(self) -> str:
        return self.field if self.index is None else f"{self.field}[{self.index}]"

    @property
    def label(self) -> str:
        """``module.message.field[index]``: the name shown."""
        return f"{self.module}.{self.message}.{self.label_field}"

    @classmethod
    def from_key(cls, key: str) -> WatchField:
        """The field of :attr:`key`; raises :class:`WatchError` for a text
        that is not one."""
        parts = str(key).split("/")
        if len(parts) != 3 or not all(parts):
            raise WatchError(f"{key!r} is not module/message/field")
        match = _FIELD.match(parts[2])
        if match is None:
            raise WatchError(f"{parts[2]!r} is not a payload field (a name, or a name and an index)")
        index = None if match.group(2) is None else int(match.group(2))
        return cls(parts[0], parts[1], match.group(1), index)


def payload_of(msg):
    """The payload of an output message: a C message through its payload
    pointer, a C++ message through its ``read``. The caller has checked
    that it is linked (:func:`check_linked`)."""
    if hasattr(msg, "payloadPointer"):
        return msg.payloadPointer
    return msg.read()


def check_linked(msg, name: str) -> None:
    """Raise :class:`WatchError` when ``msg`` cannot be read without a
    change to the run (``engine.pipeline.read_payload``'s rule)."""
    if msg is None:
        raise WatchError(f"{name} is not a message of this run")
    if hasattr(msg, "payloadPointer"):
        if msg.payloadPointer is None:
            raise WatchError(f"{name} is not linked: it has no payload")
        return
    is_linked = getattr(msg, "isLinked", None)
    if not callable(is_linked) or not is_linked():
        raise WatchError(f"{name} is not linked: a read would link it and change the run")


def field_value(payload, field: str, index: int | None) -> float:
    """The number ``field`` (element ``index``) of ``payload`` as a float;
    raises :class:`WatchError` when it is not one. A column vector (SWIG
    gives an Eigen vector as rows of one) counts as a list."""
    try:
        value = getattr(payload, field)
    except AttributeError:
        raise WatchError(f"the payload has no field {field!r}") from None
    if index is not None:
        try:
            value = value[index]
        except (IndexError, TypeError, KeyError):
            raise WatchError(f"{field}[{index}] is not an element of the payload") from None
        if isinstance(value, (list, tuple)) and len(value) == 1:
            value = value[0]
    if isinstance(value, bool):
        return 1.0 if value else 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        raise WatchError(f"{field if index is None else f'{field}[{index}]'} is not a number "
                         "(choose one element of an array)") from None


class WatchSamples:
    """The values of the watched fields, step by step (thread-safe: the
    worker thread appends, the GUI thread copies)."""

    def __init__(self, max_samples: int = MAX_SAMPLES):
        self._lock = threading.Lock()
        self._max = max(2, int(max_samples))
        self._series: dict[str, tuple[list[float], list[float], list[int]]] = {}  # key -> (t, value, [stride, n])

    def clear(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._series.clear()
            else:
                self._series.pop(key, None)

    def append(self, key: str, t_s: float, value: float) -> None:
        """Keep ``value`` at ``t_s`` [s] for the field ``key``: each step
        until :data:`MAX_SAMPLES`, then every second one (the stride doubles)."""
        with self._lock:
            times, values, counter = self._series.setdefault(key, ([], [], [1, 0]))
            counter[1] += 1
            if (counter[1] - 1) % counter[0]:
                return
            times.append(float(t_s))
            values.append(float(value))
            if len(times) > self._max:
                del times[1::2], values[1::2]
                counter[0] *= 2

    def keys(self) -> list[str]:
        with self._lock:
            return list(self._series)

    def get(self, key: str) -> tuple[np.ndarray, np.ndarray]:
        """``(t [s], value)`` of ``key`` as arrays (copies); empty when none."""
        with self._lock:
            times, values, _ = self._series.get(key, ([], [], None))
            return np.array(times, dtype=float), np.array(values, dtype=float)

    def last(self, key: str) -> float:
        """The newest value of ``key``, or NaN."""
        with self._lock:
            series = self._series.get(key)
            return series[1][-1] if series and series[1] else math.nan


def output_messages(sim) -> dict[tuple[str, str], tuple[object, str]]:
    """``(module key, output name) -> (message, payload type)`` of the
    built simulation, the keys as ``engine.pipeline.snapshot`` gives them
    (a second module with one tag is ``tag#2``)."""
    graph = sim.GetMessageConnectionGraph(includeRecorders=False)
    found, keys = {}, set()
    for record in graph.get("modules", ()):
        key, n = record["tag"], 1
        while key in keys:
            n += 1
            key = f"{record['tag']}#{n}"
        keys.add(key)
        for endpoint in record.get("outputs", ()):
            found[(key, endpoint.get("name", ""))] = (endpoint.get("message"), endpoint.get("payloadType", ""))
    return found


_PROBE_CLASS = None


def _probe_class():
    """The probe's class, made on first use (it needs Basilisk)."""
    global _PROBE_CLASS
    if _PROBE_CLASS is not None:
        return _PROBE_CLASS
    from Basilisk.architecture import sysModel

    class DebugProbe(sysModel.SysModel):
        """Reads the watched fields at each task step and gives the step
        to the debug session (module docstring)."""

        def __init__(self, session, offset_s: float):
            super().__init__()
            self.ModelTag = PROBE_TAG
            self.session = session
            self.offsetS = float(offset_s)  # [s] mission time before this simulation (a long run's segments)
            self.outputs: dict = {}
            self.readers: list = []  # (key, msg, field, index)
            self.readersVersion = -1
            self.steps = 0
            self.busyNs = 0  # [ns] wall time in this probe, waits left out

        def Reset(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            self.readersVersion = -1

        def resolve(self, fields) -> list:
            """``[(key, msg, field, index)]`` of ``fields``; a field that
            cannot be read is left out, with its reason in the session."""
            readers = []
            for watch in fields:
                msg, _payload_type = self.outputs.get((watch.module, watch.message), (None, ""))
                try:
                    check_linked(msg, f"{watch.module}.{watch.message}")
                    field_value(payload_of(msg), watch.field, watch.index)
                except WatchError as error:
                    self.session.watch_refused(watch, str(error))
                    continue
                readers.append((watch.key, msg, watch.field, watch.index))
            return readers

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            started = time.perf_counter_ns()
            session = self.session
            values = None
            if session.fields_version != self.readersVersion:
                if not self.outputs:
                    self.outputs = output_messages(session.service.scSim)
                self.readersVersion = session.fields_version
                self.readers = self.resolve(session.fields())
            t_s = CurrentSimNanos * 1.0e-9 + self.offsetS  # [s] as the run's series (macros.NANO2SEC)
            if self.readers:
                values = {}
                for key, msg, field, index in self.readers:
                    try:
                        values[key] = field_value(payload_of(msg), field, index)
                    except WatchError:
                        values[key] = math.nan
                session.record(t_s, values)
            waited = session.at_step(CurrentSimNanos, t_s, values)
            self.steps += 1
            self.busyNs += time.perf_counter_ns() - started - waited

    _PROBE_CLASS = DebugProbe
    return DebugProbe


def attach(service, session):
    """Add the probe to ``service``'s dynamics task, last in it
    (``SimulationService.initialize`` calls this, through
    ``DebugSession.attach``, after the seeds are assigned and before
    ``InitializeSimulation``). Returns the probe."""
    probe = _probe_class()(session, getattr(service, "mission_elapsed_offset_s", 0.0))
    service.scSim.AddModelToTask(service.dyn_task_name, probe)  # default priority: after every other model
    return probe
