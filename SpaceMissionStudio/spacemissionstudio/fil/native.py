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
"""The firmware's loops in C++ (decision NP-1): ``FirmwareLink`` and the
models that use it, of the ground link's extension (``cpp/firmware``).

A step of a bench or of the closed loop then has no Python: the exchange
with the program, the faults, the plant and the record are in C++. Python
sets a run up before its first step and reads its record at the end:

* :class:`Flight` is one run of a started
  :class:`.device_bridge.DeviceLink`;
* :func:`fly` steps a bench's simulation;
* :func:`spans` gives the ranges of steps in which a fault acts.

An installation without the extension steps the same models in Python, with
the same results (``cpp/tests/test_native_firmware.py`` compares the two).
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from contextlib import contextmanager

import numpy as np

from ..ground_link import extension
from ..sil import native as sil_native
from .faults import INTEGER_INPUTS, SIGNED_INPUTS
from .frames import CAN_EFF_FLAG
from .guard import DeviceError
from .interfaces import CTYPES

_CHUNK = 1000  # [-] steps in one call of Basilisk: between two of them, Python sees Ctrl+C
#: What each step's record has after the firmware's signals.
TIMING = ("step_time_us", "round_trip_us", "dropped", "unwritten")


def there() -> bool:
    """Whether this installation has the part in C++."""
    return sil_native.there()


def module(name: str, tag: str):
    """The model ``name`` of the extension."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import sysModel

    made = getattr(extension.extension(), name)()
    made.moduleID = sysModel.SysModel().moduleID  # Basilisk's own count (decision STEP-4)
    made.ModelTag = tag
    return made


# -- the numbers of an interface ------------------------------------------------------------------------------------


def names(interface, group: str) -> list[str]:
    """Each number of a group, an array's as ``name[i]``."""
    return [name for s in interface.signals(group)
            for name in ([s.name] if s.count == 1 else [f"{s.name}[{i}]" for i in range(s.count)])]


def flat(interface, group: str, values: dict) -> list[float]:
    """The numbers of a group in their order; one that is not in ``values`` is 0."""
    found: list[float] = []
    for signal in interface.signals(group):
        value = values.get(signal.name, 0.0)
        found += [float(v) for v in value] if isinstance(value, (list, tuple)) else [float(value)] * signal.count
    return found


def places(all_names: Sequence[str], wanted: Iterable[str]) -> list[int]:
    """Where each of the ``wanted`` numbers is; of an array, its first one."""
    return [all_names.index(name if name in all_names else f"{name}[0]") for name in wanted]


def table(rows: Sequence[Sequence[float]]) -> np.ndarray:
    """Rows of numbers in one piece of memory."""
    return np.ascontiguousarray(np.asarray(rows, dtype=np.float64))


def address(numbers: np.ndarray) -> int:
    """Where C++ reads or writes ``numbers``, which must live until the call is over."""
    return int(numbers.ctypes.data)


def message_address(message, field: str) -> int:
    """Where the doubles of ``field`` of a message are. Read there, it is no connection of the run."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging

    kind = type(message).__name__.removesuffix("_C")
    place, offset = getattr(messaging, f"{kind}Payload").__dtype__.fields[field][:2]
    if place.base.str != "<f8":
        raise TypeError(f"{field} is {place.base.str}, not a double")
    if hasattr(message, "getPayloadAddress"):
        return int(message.getPayloadAddress()) + int(offset)
    # A C message: before its module is initialized it has no pointer yet, but it already is where the module writes.
    return int((message.payloadPointer or message.payload).this) + int(offset)


# -- the steps of a fault -------------------------------------------------------------------------------------------


def spans(active: np.ndarray) -> list[tuple[int, int]]:
    """The ranges of steps in which ``active`` is true: the first step, and the one after the last."""
    edges = np.flatnonzero(np.diff(np.concatenate(([False], active, [False]))))
    return [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2], strict=True)]


# -- one run --------------------------------------------------------------------------------------------------------


class Flight:
    """One run of the firmware of ``link``, a started :class:`.device_bridge.DeviceLink`, with the configuration
    ``config``. Until the program gives its first outputs, they are ``held`` (None: not a number)."""

    def __init__(self, link, config: dict, held: dict | None = None, keep: Sequence[str] = (), plant: Sequence[str] = ()):
        interface = link.interface
        self.device_link = link
        self.interface = interface
        self.inputs, self.outputs = names(interface, "inputs"), names(interface, "outputs")
        self.telemetry = names(interface, "telemetry")
        self.columns = [*self.inputs, *self.outputs, *self.telemetry, *TIMING, *plant]
        made = self.link = extension.extension().FirmwareLink()
        side = link.side
        made.setSession(side.transport.stream, side.version, side._seq, _limit(side.timeouts.step_s),
                        _limit(side.timeouts.deadline_s))
        for number, group in enumerate(("config", "inputs", "outputs", "telemetry")):
            for signal in interface.signals(group):
                made.addNumbers(number, sil_native.type_name(CTYPES[signal.ctype][0]), signal.count)
        self._bus = interface if hasattr(interface, "bus") else None  # a fil.frames.BusInterface
        if self._bus is not None:
            bus = interface.bus
            made.setBus(bus.kind, bus.can_id | (CAN_EFF_FLAG if bus.extended else 0), bus.apid, interface._sequence)
        made.setConfig(flat(interface, "config", config))
        if held is not None:
            made.setOutputs(flat(interface, "outputs", held))
        if keep:
            made.keep(places(self.columns, keep))
            self.columns = list(keep)

    def fault(self, what: str, signal: str, value: float, active: np.ndarray) -> None:
        """A fault on the input ``signal`` in the steps that ``active`` says: ``Off``, ``Stuck`` or ``Bias``."""
        number = places(self.inputs, [signal])[0]
        for first, end in spans(active):
            self.link.addFault(getattr(self.link, what), number, float(value), first, end)

    def flip(self, signal: str, bit: int, active: np.ndarray) -> None:
        """One bit of the input ``signal``, as :func:`.faults.flip_bit`."""
        base = signal.split("[")[0]
        what = "FlipUnsigned" if base in INTEGER_INPUTS else "FlipSigned" if base in SIGNED_INPUTS else "FlipFloat"
        self.fault(what, signal, bit, active)

    @contextmanager
    def failures(self):
        """What the program did wrong becomes a :class:`.guard.DeviceError`."""
        try:
            yield
        except Exception:
            problem = self.problem()
            if problem is None:
                raise
            raise problem from None
        finally:
            if self.device_link.side is not None:
                self.device_link.side._seq = self.link.sequence()
            if self._bus is not None:
                self._bus._sequence = self.link.busSequence()

    def problem(self):
        """Why the run failed, or None. The program is then stopped."""
        if not self.link.failure():
            return None
        found = sil_native.failure_of(self.link, self.device_link.side)
        return self.device_link.failed(found)

    def count(self, which: str) -> int:
        """A counter of the run, such as ``Dropped``."""
        return int(self.link.counter(getattr(self.link, which)))

    @property
    def steps(self) -> int:
        return self.count("Recorded")

    def record(self) -> dict[str, np.ndarray]:
        """Each column of the record, a value for each step."""
        steps, width = self.steps, len(self.columns)
        rows = np.empty((steps, width))
        if steps:
            if self.link.width() != width:
                raise RuntimeError(f"a step of the record has {self.link.width()} numbers, not {width}")
            self.link.copyRecord(address(rows))
        return {name: rows[:, i].copy() for i, name in enumerate(self.columns)}

    def group(self, group: str, record: dict[str, np.ndarray], step: int) -> dict:
        """The outputs or the telemetry of one step, as :meth:`.interfaces.Interface.unpack` gives them."""
        return {s.name: float(record[s.name][step]) if s.count == 1 else [float(record[f"{s.name}[{i}]"][step]) for i in range(s.count)]
                for s in self.interface.signals(group)}

    def series(self, record: dict[str, np.ndarray], period_ns: int, first: Iterable[str], plant: dict) -> dict[str, np.ndarray]:
        """The series of a bench: the time, the signals ``first``, those of the ``plant``, the timing, the telemetry. As
        in Python, a signal that no step had is not there."""
        dropped, told = self.count("Dropped"), self.count("WithTelemetry")
        found = {"time_s": times(self.steps, period_ns), **{name: record[name] for name in first}, **plant,
                 "dropped": record["dropped"], "unwritten": record["unwritten"]}
        if dropped < self.steps:
            found.update({name: record[name] for name in TIMING[:2]})
        if told:
            found.update({name: record[name] for name in self.telemetry})
        return found if self.steps else {}


def times(steps: int, period_ns: int) -> np.ndarray:
    """[s] The time of each step."""
    return np.arange(steps, dtype=np.int64) * period_ns * 1e-9


def _limit(limit_s: float | None) -> float:
    return -1.0 if limit_s is None else max(0.0, limit_s)


def fly(sim, flight: Flight, last: int, period_ns: int) -> str | None:
    """Runs the bench's simulation to its step ``last``: None, or why the program failed."""
    try:
        with flight.failures():
            sim.InitializeSimulation()
            for step in range(0, last, _CHUNK):
                sim.ConfigureStopTime(min(step + _CHUNK, last) * period_ns)
                sim.ExecuteSimulation()
    except DeviceError as exc:
        return str(exc)
    return None
