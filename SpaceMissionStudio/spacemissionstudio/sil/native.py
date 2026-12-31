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

"""The part of a SIL run that depends on the clock, in C++ (decision NP-1):
``SilExchange`` of the extension (``cpp/sil``). It has the exchange with the
program, its time limits, the pace and the timing. It also does the rest of
a step, so that a step has no Python: the faults, the comparison, the
traces, the commands and the packets.

Python sets it up before the first step, and reads it between two steps
(:meth:`NativeBridge.collect`). An installation without the extension has
:class:`.bridge.Bridge`, with the same results
(``cpp/tests/test_sil_exchange.py`` compares the two)."""

from __future__ import annotations

import os
import sys
import threading

import numpy as np

from ..fsw_export.model import leaves
from ..ground_link import extension
from .commands import CommandPlan
from .contract import ContractError, Event, SilError, error_text, SEVERITIES
from .report import over_the_limit
from .session import SimulationSide
from .trace import NoRecorder
from .transport import SilLinkClosed, SilTimeout, Transport

_LOOK_S = 0.25  # [s] how often a wait without a time limit looks whether the user stopped the run


def there() -> bool:
    """Whether this installation has the part in C++."""
    return extension.extension() is not None


class NativeTransport(Transport):
    """The link in C++, for the handshake and the end of the session. The
    exchange has it in between."""

    def __init__(self, stream):
        self.stream = stream

    @classmethod
    def of_socket(cls, sock) -> NativeTransport:
        """Takes over the connected ``sock``."""
        import socket

        if sock.family == socket.AF_INET:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        stream = extension.extension().SilStream()
        stream.openSocket(sock.detach())
        return cls(stream)

    @classmethod
    def of_pipes(cls, read_fd: int, write_fd: int) -> NativeTransport:
        """Takes over the two descriptors."""
        stream = extension.extension().SilStream()
        if sys.platform == "win32":
            stream.openPipes(_own_handle(read_fd), _own_handle(write_fd))
        else:
            stream.openPipes(read_fd, write_fd)
        return cls(stream)

    def send(self, data: bytes, timeout_s: float | None = None) -> None:
        self._check(self.stream.send(data.hex(), _limit(timeout_s)), "the flight software took nothing for", timeout_s)

    def receive(self, size: int, timeout_s: float | None) -> bytes:
        self._check(self.stream.waitFor(size, _limit(timeout_s)), "waited", timeout_s)
        return bytes.fromhex(self.stream.take(size))

    def close(self) -> None:
        self.stream.close()

    def _check(self, result: int, waited: str, timeout_s: float | None) -> None:
        if result == self.stream.TimedOut:
            raise SilTimeout(f"{waited} {timeout_s:.3g} s")
        if result == self.stream.Closed:
            raise SilLinkClosed(self.stream.problem())


def _limit(limit_s: float | None) -> float:
    """A limit for C++, where a number below 0 is none."""
    return -1.0 if limit_s is None else max(0.0, limit_s)


def _own_handle(fd: int) -> int:
    """A Windows handle of the pipe ``fd`` that the C++ part closes; ``fd`` is closed here."""
    import ctypes
    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.DuplicateHandle.argtypes = [wintypes.HANDLE, wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.HANDLE),
                                       wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    here, found, same_access = kernel.GetCurrentProcess(), wintypes.HANDLE(), 2
    if not kernel.DuplicateHandle(here, msvcrt.get_osfhandle(fd), here, ctypes.byref(found), 0, False, same_access):
        raise ctypes.WinError(ctypes.get_last_error())
    os.close(fd)
    return int(found.value or 0)


def type_name(kind) -> str:
    """The name of a number's type for C++, such as ``f8``."""
    name = np.dtype(kind).str[1:]
    return "u1" if name == "b1" else name


def _unseeded(module: type) -> type:
    class Unseeded(module):
        """Basilisk's Monte Carlo draws one seed for each module that has ``RNGSeed`` (see :mod:`.bridge`)."""

        @property
        def RNGSeed(self):  # noqa: N802 -- Basilisk's name
            raise AttributeError("a module of the SIL loop has no random seed")

    return Unseeded


class NativeResetTap:
    """Last in the task: the inputs once every model has reset."""

    def __init__(self, _graph):
        self.model = _unseeded(extension.extension().SilResetTap)()
        self.model.ModelTag = "silBridgeResetTap"


class NativeBridge:
    """The bridge of one spacecraft in a SIL run. It is not a module itself:
    :attr:`model` is the one of the task."""

    def __init__(self):
        self.model = _unseeded(extension.extension().SilExchange)()
        self.model.ModelTag = "silBridge"
        self.pending = True  # not yet in the task
        self.session: SimulationSide | None = None
        self.recorder = NoRecorder()
        self.faults = self.pacer = None
        self.commands = CommandPlan()
        self.declared: list = []  # the commands the program takes
        self.resets_again = 0  # by a command from cFS
        self.round_trips: list[int] = []
        self.executions: list[int] = []
        self._failure: SilError | None = None
        self._over = threading.Event()

    # -- the set-up, before the first step ------------------------------------

    def configure(self, graph, session, comparator, reset_tap, report, stop_above=None, recorder=None,
                  hold_steps: int = 1, faults=None, pacer=None, commands=None, expected_steps: int = 0):
        """As :meth:`.bridge.Bridge.configure`."""
        self.session, self.comparator, self.reset_tap, self.report = session, comparator, reset_tap, report
        self.faults, self.pacer, self.stop_above = faults, pacer, stop_above
        self.commands = commands or CommandPlan()
        self.recorder = recorder or NoRecorder()
        model, limits = self.model, session.timeouts
        self._stream = session.transport.stream
        model.setSession(self._stream, session.version, session._seq, _limit(limits.step_s), _limit(limits.deadline_s))
        model.setHoldSteps(int(hold_steps))
        self._add_ports(graph, comparator)
        if stop_above is not None:
            model.setStopAbove(float(stop_above))
        if pacer is not None:
            model.setPace(pacer.factor)
        for command in self.commands.waiting:
            model.addCommand(max(0, round(command.time_s * 1e9)), command.name, [float(a) for a in command.arguments])
        if faults:
            self._add_faults(faults, graph.rate_ns * int(hold_steps), expected_steps)
        self.recorder.join(model)
        reset_tap.model.setExchange(model)
        if limits.step_s is None:  # a program at a breakpoint: the user can still stop the run
            threading.Thread(target=self._watch, name="sil-stop", daemon=True).start()

    def _add_ports(self, graph, comparator) -> None:
        sizes, model = graph.message_types, self.model
        for port in graph.inputs:
            model.addInput(port.name, *graph.input_source[port.name])
            container, address, _size = graph.input_container[port.name]
            model.addResetInput(address, int(container.headerPointer.this))
        for number, port in enumerate(graph.outputs + graph.telemetry):
            address, size = graph.output_sizes[port.producer]
            if number < len(graph.outputs):
                container = graph.output_container[port.producer]
                writer = next(m for m in graph.fsw_models if graph.names[id(m)] == port.producer.split(".")[0])
                model.addOutput(port.name, address, size, int(container.header.this), int(writer.moduleID))
            else:
                model.addTelemetry(port.name, address, size)
            for offset, count, kind, _name in leaves(sizes[port.message_type].layout):
                model.addNumbers(offset, count, type_name(kind))
        model.setSamples(*comparator.sampling)

    def _add_faults(self, faults, rate_ns: int, steps: int) -> None:
        for active in faults.active:
            fault, target = active.fault, active.target
            end_s = float("inf") if fault.end_s is None else float(fault.end_s)
            self.model.addFault(fault.kind, float(fault.start_s), end_s, float(fault.value), int(fault.steps))
            if target is None:
                continue
            self.model.setFaultTarget(target.port, [int(o) for o in target.offsets],
                                      "" if target.dtype is None else type_name(target.dtype))
            if fault.kind == "noise":
                acts = sum(fault.active(k * rate_ns * 1e-9) for k in range(steps + 1))
                self.model.setFaultNoise(active.rng.normal(0.0, fault.value, acts * len(target.offsets)).tolist())

    def _watch(self) -> None:
        while not self._over.wait(_LOOK_S):
            if self.session._should_stop():
                self.model.stop()
                return

    def take_commands_from(self, link) -> None:
        """``link``: a module that has commands for the program, from a ground tool or from cFS."""
        self.model.setProgramLink(link)

    # -- between two steps, and at the end ------------------------------------

    def collect(self) -> None:
        """What the run has done so far, into the objects that the report is made from."""
        model, session = self.model, self.session
        if session is None:
            return
        session._seq = model.sequence()
        self.comparator.load(model)
        self.resets_again = model.counter(model.ResetsAgain)
        self.report.dropped_steps = model.counter(model.StepsDropped)
        self.report.first_dropped_times_s = list(model.series(model.DroppedTimes, 0))
        session.late_replies, session.events_left_out = model.counter(model.LateReplies), model.counter(model.EventsLeftOut)
        self.round_trips += [int(ns) for ns in model.series(model.RoundTrips, len(self.round_trips))]
        self.executions += [int(ns) for ns in model.series(model.Executions, len(self.executions))]
        for k in range(len(session.events), model.counter(model.EventCount)):
            session.events.append(Event(model.eventTime(k) / 1e9, SEVERITIES[model.eventSeverity(k)], _text(model.eventName(k)),
                                        _text(model.eventText(k))))
        for k in range(len(self.commands.rows), model.counter(model.CommandCount)):
            self.commands.note(model.commandTime(k), model.commandName(k), list(model.commandNumbers(k)), model.commandTaken(k),
                               _text(model.commandText(k)))
        if self.faults:
            for k, active in enumerate(self.faults.active):
                active.steps = model.faultSteps(k)
        if self.pacer is not None:
            self.pacer.steps, self.pacer.late_steps = model.counter(model.PaceSteps), model.counter(model.PaceLate)
            self.pacer.max_lag_s = model.paceLag()

    @property
    def last_sent(self) -> tuple[str, int, int, list] | None:
        """What was sent last, for the failure report: ("reset" or "step", step number, time [ns], inputs)."""
        model = self.model
        if model.lastSent() == 0:
            return None
        inputs = [None if (octets := model.lastInput(k)) == "-" else bytes.fromhex(octets)
                  for k in range(len(self.session.expected.inputs))]
        reset = model.lastSent() == 1
        return ("reset" if reset else "step", 0 if reset else model.counter(model.StepsSent), model.lastTime(), inputs)

    @property
    def failure(self) -> SilError | None:
        """Why the exchange stopped the run."""
        text = self.model.failure()
        if text and self._failure is None:
            if text == "over":
                self.comparator.load(self.model)
                self._failure = over_the_limit(self.stop_above, self.comparator.step_worst)
            else:
                self._failure = failure_of(self.model, self.session)
        return self._failure

    def close(self) -> None:
        self._over.set()


def failure_of(exchange, session: SimulationSide) -> SilError:
    """Why an exchange in C++ has failed, as ``session`` says it."""
    text = _text(exchange.failure())
    if exchange.linkClosed():
        return session._closed(SilLinkClosed(text))
    return ContractError(text) if exchange.contractBroken() else SilError(text)


def _text(text: str) -> str:
    """What the program said: SWIG keeps octets that are no UTF-8 in a way of its own."""
    return error_text(text.encode("utf-8", "surrogateescape"))
