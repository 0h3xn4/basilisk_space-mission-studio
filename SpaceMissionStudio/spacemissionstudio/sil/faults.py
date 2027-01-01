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
"""Faults at the SIL boundary on a schedule (FSW review slice SW-14): the
scenario's ``firmware.sil`` faults (``schema.firmware.SilFault``) applied
to what the simulation sends the program and to the commands it sends
back, with no plant model in between.

* ``frozen``: the input (port, field or element) keeps its value at the
  fault's start.
* ``dropped``: the input port is sent as not written.
* ``bias`` and ``noise``: ``value`` added to the field, or Gaussian noise
  of 1-sigma ``value`` (seeded, so a run repeats).
* ``delay``: the input as it was ``steps`` program steps before.
* ``dropped_step``: the step is not sent; the plant keeps the last
  commands, as for a step that missed its deadline.
* ``stuck_command``: the command (output port or field) the plant gets
  keeps its value at the fault's start. The comparison still sees the
  program's own answer.

The reference modules get the true inputs, so the residuals of a run
with faults show what the faults changed.
"""
from __future__ import annotations

from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from ..fsw_export.model import leaves
from .contract import SilError


@dataclass
class _Target:
    """Where a fault acts: a port's index and, for a field or an element,
    each scalar's byte offset with the field's dtype."""

    port: int
    offsets: list[int] = field(default_factory=list)  # empty: the whole port
    dtype: np.dtype | None = None


def _target(signal: str, ports: Sequence, layouts: dict, what: str) -> _Target:
    """The target of ``signal`` ("port", "port.field", "port.field[i]")."""
    port_name, _, rest = signal.partition(".")
    index = next((k for k, p in enumerate(ports) if p.name == port_name), None)
    if index is None:
        raise SilError(f"fault on {signal!r}: no {what} port {port_name!r}; the {what} ports are "
                       f"{', '.join(p.name for p in ports) or 'none'}")
    if not rest:
        return _Target(index)
    name, element = rest, None
    if rest.endswith("]"):
        name, element = rest[:-1].split("[")
        element = int(element)
    for offset, count, kind, leaf in leaves(layouts[ports[index].message_type]):
        if leaf == name:
            dtype = np.dtype(kind)
            if element is not None and element >= count:
                raise SilError(f"fault on {signal!r}: {name} has {count} elements")
            picked = range(count) if element is None else [element]
            return _Target(index, [offset + i * dtype.itemsize for i in picked], dtype)
    raise SilError(f"fault on {signal!r}: {port_name} has no field {name!r}")


def _read(payload: bytes, target: _Target) -> np.ndarray:
    return np.array([np.frombuffer(payload, dtype=target.dtype, count=1, offset=o)[0] for o in target.offsets],
                    dtype=float)


def _write(payload: bytes, target: _Target, values) -> bytes:
    data = bytearray(payload)
    for offset, value in zip(target.offsets, values):
        data[offset:offset + target.dtype.itemsize] = np.array([value]).astype(target.dtype).tobytes()
    return bytes(data)


class _Active:
    """One fault of the schedule with its state: the value it holds, its
    noise generator, the steps it waits through, the steps it acted."""

    def __init__(self, fault, target: _Target | None):
        self.fault, self.target = fault, target
        self.held = None  # frozen and stuck: the value at the start
        self.rng = np.random.default_rng(fault.seed)
        self.past: deque = deque(maxlen=fault.steps + 1)  # delay: the last values, oldest first
        self.steps = 0

    def value_of(self, payload):
        return payload if self.target.dtype is None or payload is None else _read(payload, self.target)

    def put(self, payload, value):
        if self.target.dtype is None or payload is None or value is None:
            return value if self.target.dtype is None else payload
        return _write(payload, self.target, value)

    def apply(self, payload, time_s: float):
        """``payload`` (bytes or None) with the fault applied at ``time_s``."""
        kind = self.fault.kind
        value = self.value_of(payload)
        if kind == "delay":
            self.past.append(value)
        if not self.fault.active(time_s):
            self.held = None
            return payload
        self.steps += 1
        if kind == "dropped":
            return None
        if kind in ("frozen", "stuck_command"):
            if self.held is None:
                self.held = value
            return self.put(payload, self.held)
        if kind == "delay":
            return self.put(payload, self.past[0])
        if payload is None:
            return None
        offset = (self.fault.value if kind == "bias"
                  else self.rng.normal(0.0, self.fault.value, len(self.target.offsets)))
        return _write(payload, self.target, value + offset)


class FaultSchedule:
    """The faults of one SIL run. ``inputs`` and ``outputs`` are the run's
    input and output ports, ``layouts`` their message layouts by type."""

    def __init__(self, faults: Sequence, inputs: Sequence, outputs: Sequence, layouts: dict):
        self.active: list[_Active] = []
        self._input_names = [port.name for port in inputs]
        for fault in faults:
            if fault.kind == "dropped_step":
                target = None
            elif fault.kind == "stuck_command":
                target = _target(fault.signal, outputs, layouts, "output")
            else:
                target = _target(fault.signal, inputs, layouts, "input")
            self.active.append(_Active(fault, target))
        self.dropped_steps = 0

    def __bool__(self) -> bool:
        return bool(self.active)

    def keep_inputs(self, inputs: Sequence) -> list[str]:
        """The program reads ``inputs`` only. The signals of the faults on
        the others, which are left out."""
        places = {port.name: k for k, port in enumerate(inputs)}
        kept, without = [], []
        for active in self.active:
            if active.target is not None and active.fault.kind != "stuck_command":
                name = self._input_names[active.target.port]
                if name not in places:
                    without.append(active.fault.signal)
                    continue
                active.target.port = places[name]
            kept.append(active)
        self.active, self._input_names = kept, list(places)
        return without

    def _of(self, kinds: tuple[str, ...]) -> list[_Active]:
        return [a for a in self.active if a.fault.kind in kinds]

    def inputs(self, time_ns: int, payloads: list) -> list:
        """The inputs of a step as the program gets them."""
        out = list(payloads)
        for fault in self._of(("frozen", "dropped", "bias", "noise", "delay")):
            out[fault.target.port] = fault.apply(out[fault.target.port], time_ns * 1e-9)
        return out

    def skip(self, time_ns: int) -> bool:
        """The step is not sent (a ``dropped_step`` fault acts)."""
        dropped = [f for f in self._of(("dropped_step",)) if f.fault.active(time_ns * 1e-9)]
        for fault in dropped:
            fault.steps += 1
        self.dropped_steps += bool(dropped)
        return bool(dropped)

    def outputs(self, time_ns: int, payloads: list) -> list:
        """The program's commands as the plant gets them."""
        out = list(payloads)
        for fault in self._of(("stuck_command",)):
            if out[fault.target.port] is not None or fault.held is not None:
                out[fault.target.port] = fault.apply(out[fault.target.port], time_ns * 1e-9)
        return out

    def rows(self) -> list[dict]:
        """Each fault and the steps it acted, for the SIL report."""
        return [{"kind": a.fault.kind, "signal": a.fault.signal, "start_s": a.fault.start_s, "end_s": a.fault.end_s,
                 "value": a.fault.value, "steps": a.fault.steps, "seed": a.fault.seed, "steps_applied": a.steps}
                for a in self.active]


def schedule_for(scenario, spacecraft: str, inputs: Sequence, outputs: Sequence, layouts: dict) -> FaultSchedule:
    """The fault schedule of the scenario's ``firmware.sil`` entry for
    ``spacecraft`` (empty without one)."""
    section = getattr(scenario, "firmware", None)
    setup = section.sil_setup(spacecraft) if section is not None else None
    return FaultSchedule(setup.faults if setup is not None else [], inputs, outputs, layouts)
