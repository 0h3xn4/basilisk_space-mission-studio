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

"""The simulation side of the SIL contract: handshake, reset, lock-step
steps, deadlines and timeouts (``SIL_CONTRACT.md`` sections 4 to 8).
Pure Python over a :class:`.transport.Transport`; no Basilisk."""

from __future__ import annotations

import hmac
import time
from dataclasses import dataclass, field
from collections.abc import Sequence

from .contract import (CONTRACT_VERSIONS, HEADER_SIZE, ContractError, Event, Frame, FrameType, Hello, PortSpec,
                       SilError, check_crc, decode_command_ack, decode_event, decode_header, decode_hello,
                       decode_output, encode_command, encode_frame, encode_payloads, error_text, frame_version,
                       needed_version, port_mismatches)
from .transport import SilLinkClosed, SilTimeout, Transport


@dataclass
class Timeouts:
    handshake_s: float | None = 30.0  # [s] to connect and send HELLO; None: no limit (debug mode)
    step_s: float | None = 10.0  # [s] without any answer: the run fails; None: no limit (debug mode)
    deadline_s: float | None = None  # [s] an OUTPUT later than this is a dropped step; None: no deadline
    bye_s: float = 5.0  # [s] for the BYE answer, then the program is stopped

    @classmethod
    def debug(cls) -> Timeouts:
        """Debug mode (FSW-UX-16): no handshake or step time limit and no
        deadline, so the program can sit at a breakpoint for as long as the
        engineer looks at it."""
        return cls(handshake_s=None, step_s=None, deadline_s=None)


MAX_EVENTS = 10_000  # events kept of one run; later ones are counted
_POLL_S = 0.25  # [s] how often a wait without a time limit asks whether to stop


@dataclass
class StepReply:
    execution_ns: int  # the flight software's own step time [ns]
    round_trip_ns: int  # STEP sent to OUTPUT received, on this side [ns]
    outputs: list[bytes | None] = field(default_factory=list)
    telemetry: list[bytes | None] = field(default_factory=list)


@dataclass
class Expected:
    """The flight software this simulation needs."""
    inputs: list[PortSpec]
    outputs: list[PortSpec]
    telemetry: list[PortSpec]
    rate_ns: int
    # Further inputs that a program can read: the spacecraft's sensors (decision CFT-1). The ones of the HELLO join
    # ``inputs``, after the others.
    offered: list[PortSpec] = field(default_factory=list)

    def take_offered(self, asked: Sequence[PortSpec]) -> None:
        """The program reads ``asked`` after :attr:`inputs`: the ones that the simulation offers join them."""
        offered = {port.name: port for port in self.offered}
        self.inputs += [offered.pop(port.name) for port in asked[len(self.inputs):] if port.name in offered]


class SimulationSide:
    """Drives one session. Every failure is a :class:`SilError` whose
    message says what happened; the caller then stops the program."""

    def __init__(self, transport: Transport, token: str, expected: Expected, timeouts: Timeouts,
                 describe_exit=lambda: "", should_stop=lambda: False):
        self.transport = transport
        self.token = token
        self.expected = expected
        self.timeouts = timeouts
        self.hello: Hello | None = None
        self.late_replies = 0  # OUTPUTs that arrived after their step's deadline
        self.events: list[Event] = []  # what the program reported (contract version 3, slice SW-19)
        self.events_left_out = 0
        self._seq = 0
        self._last_heard = time.perf_counter()
        self._header = None
        self.version: int | None = None  # the contract version of the program's HELLO (slice FIL-43)
        self._header_version = 0
        self._describe_exit = describe_exit  # e.g. "the program exited with status 70: <stderr>"
        # Asked while a wait without a time limit goes on (debug mode): True ends it with SilError, so a
        # program held at a breakpoint never holds a run that the user stopped.
        self._should_stop = should_stop

    # ------------------------------------------------------------------ frames

    def _send(self, kind: FrameType, time_ns: int, payload: bytes = b"", seq: int | None = None) -> int:
        if seq is None:
            seq, self._seq = self._seq, self._seq + 1
        try:
            frame = Frame(kind, seq, time_ns, payload, self.version or CONTRACT_VERSIONS[0])
            self.transport.send(encode_frame(frame), self.timeouts.step_s)
        except SilTimeout:
            raise SilError(f"the flight software took no {kind.name} for {self.timeouts.step_s:.3g} s") from None
        return seq

    def send_error(self, text: str) -> None:
        try:
            self._send(FrameType.ERROR, 0, text.encode("utf-8")[:4000])
        except SilError:
            pass

    def _closed(self, exc: SilLinkClosed) -> SilError:
        detail = self._describe_exit()
        return SilError(f"{exc}{': ' + detail if detail else ''}")

    def _receive(self, timeout_s: float | None) -> Frame:
        """One frame; a broken frame is answered with ERROR and raised.
        ``None``: no time limit, but ``should_stop`` is asked every
        :data:`_POLL_S`."""
        if timeout_s is None:
            while True:
                try:
                    return self._receive(_POLL_S)
                except SilTimeout:
                    if self._should_stop():
                        raise SilError("stopped while waiting for the flight software") from None
        start = time.perf_counter()
        try:
            if self._header is None:  # a header whose payload timed out is kept for the next call
                header = self.transport.receive(HEADER_SIZE, timeout_s)
                try:  # before HELLO either version; after it, the HELLO's
                    self._header = decode_header(header, (self.version,) if self.version else CONTRACT_VERSIONS)
                    self._header_version = frame_version(header)
                except ContractError as exc:
                    self.send_error(str(exc))
                    raise
            kind, seq, length, time_ns, crc = self._header
            remaining = None if timeout_s is None else max(0.0, timeout_s - (time.perf_counter() - start))
            payload = self.transport.receive(length, remaining) if length else b""
            self._header = None
            try:
                check_crc(payload, crc)
            except ContractError as exc:
                self.send_error(str(exc))
                raise
        except SilLinkClosed as exc:
            raise self._closed(exc) from None
        self._last_heard = time.perf_counter()
        if kind == FrameType.ERROR:
            raise SilError(f"the flight software reported an error: {error_text(payload)}")
        return Frame(kind, seq, time_ns, payload, self._header_version)

    def _receive_answer(self, end: float | None) -> Frame:
        """The next frame that is no EVENT, until ``end`` (a
        ``perf_counter`` time; None: no limit). Events are kept."""
        while True:
            frame = self._receive(None if end is None else max(0.0, end - time.perf_counter()))
            if frame.type != FrameType.EVENT:
                return frame
            try:
                event = decode_event(frame.time_ns, frame.payload)
            except ContractError as exc:
                self.send_error(str(exc))
                raise
            if len(self.events) < MAX_EVENTS:
                self.events.append(event)
            else:
                self.events_left_out += 1

    def _protocol_error(self, text: str) -> SilError:
        self.send_error(text)
        return ContractError(text)

    # ------------------------------------------------------------------ session

    def handshake(self) -> Hello:
        """Waits for HELLO and checks it; HELLO_ACK, or ERROR and raise."""
        try:
            frame = self._receive(self.timeouts.handshake_s)
        except SilTimeout:
            raise SilError(f"the flight software sent no HELLO within {self.timeouts.handshake_s:.3g} s") from None
        if frame.type != FrameType.HELLO:
            raise self._protocol_error(f"expected HELLO, received {frame.type.name}")
        self.version = frame.version  # every later frame, both ways, is of the HELLO's version
        try:
            hello = decode_hello(frame.payload, frame.version)
        except ContractError as exc:
            self.send_error(str(exc))
            raise
        if not hmac.compare_digest(hello.token.encode(), self.token.encode()):
            raise self._protocol_error("HELLO carries the wrong session token: this is not the program the "
                                       "simulation started")
        problems = []
        self.expected.take_offered(hello.inputs)
        if hello.rate_ns != self.expected.rate_ns:
            problems.append(f"the flight software runs every {hello.rate_ns * 1e-9:.9g} s, the simulation's flight "
                            f"software every {self.expected.rate_ns * 1e-9:.9g} s")
        needed = needed_version(self.expected.inputs + self.expected.outputs + self.expected.telemetry)
        if hello.version < needed:
            problems.append(f"the simulation's ports need SIL contract version {needed}, the flight software speaks "
                            f"version {hello.version}")
        known = {port.name for port in self.expected.inputs}
        for port in hello.inputs[len(self.expected.inputs):]:
            if port.name not in known:
                problems.append(f"it reads {port.name}, which this spacecraft does not have")
        problems += port_mismatches(self.expected.inputs, hello.inputs, "input")
        problems += port_mismatches(self.expected.outputs, hello.outputs, "output")
        problems += port_mismatches(self.expected.telemetry, hello.telemetry, "telemetry")
        if problems:
            text = "the flight software does not match this spacecraft: " + "; ".join(problems)
            self.send_error(text)
            raise ContractError(text)
        self._send(FrameType.HELLO_ACK, 0, seq=frame.seq)
        self.hello = hello
        return hello

    def _await_reply(self, kind: FrameType, seq: int, time_ns: int, timeout_s: float | None,
                     while_answering: bool = False) -> Frame:
        """The answer to frame ``seq``. ``while_answering``: ``timeout_s``
        counts from the last frame heard, so late answers to earlier steps
        keep the wait going (the step timeout is "no answer at all")."""
        end = None if timeout_s is None else time.perf_counter() + timeout_s
        while True:
            frame = self._receive_answer(end)
            if frame.type == FrameType.OUTPUT and frame.seq < seq:
                if while_answering and timeout_s is not None:
                    end = time.perf_counter() + timeout_s
                continue  # a step answered after its deadline: already counted as dropped
            if frame.type != kind or frame.seq != seq:
                raise self._protocol_error(f"expected {kind.name} for frame {seq}, received {frame.type.name} "
                                           f"for frame {frame.seq}")
            if frame.time_ns != time_ns:
                raise self._protocol_error(f"{kind.name} for frame {seq} carries time {frame.time_ns} ns, "
                                           f"expected {time_ns} ns")
            return frame

    def reset(self, time_ns: int, inputs: Sequence[bytes | None]) -> None:
        seq = self._send(FrameType.RESET, time_ns, encode_payloads(self.expected.inputs, inputs))
        try:
            self._await_reply(FrameType.RESET_ACK, seq, time_ns, self.timeouts.step_s)
        except SilTimeout:
            raise SilError(f"the flight software did not answer RESET within {self.timeouts.step_s:.3g} s") from None

    def command(self, time_ns: int, name: str, arguments: Sequence[float]) -> tuple[bool, str]:
        """Sends one command, to be followed by the step at ``time_ns``;
        ``(taken, the program's text)``."""
        seq = self._send(FrameType.COMMAND, time_ns, encode_command(name, arguments))
        try:
            frame = self._await_reply(FrameType.COMMAND_ACK, seq, time_ns, self.timeouts.step_s, while_answering=True)
        except SilTimeout:
            raise SilError(f"the flight software did not answer the command {name} within "
                           f"{self.timeouts.step_s:.3g} s") from None
        try:
            return decode_command_ack(frame.payload)
        except ContractError as exc:
            self.send_error(str(exc))
            raise

    def step(self, time_ns: int, inputs: Sequence[bytes | None]) -> StepReply | None:
        """The step's outputs, or ``None`` when they missed the deadline
        (a dropped step). Raises :class:`SilError` after ``step_s`` with no
        answer at all."""
        sent = time.perf_counter_ns()
        seq = self._send(FrameType.STEP, time_ns, encode_payloads(self.expected.inputs, inputs))
        wait = self.timeouts.deadline_s if self.timeouts.deadline_s is not None else self.timeouts.step_s
        try:
            frame = self._await_reply(FrameType.OUTPUT, seq, time_ns, wait,
                                      while_answering=self.timeouts.deadline_s is None)
        except SilTimeout:
            silent = time.perf_counter() - self._last_heard
            if self.timeouts.deadline_s is None or (self.timeouts.step_s is not None and silent >= self.timeouts.step_s):
                raise SilError(f"the flight software did not answer for {silent:.3g} s (step at "
                               f"t = {time_ns * 1e-9:.9g} s)") from None
            self.late_replies += 1
            return None
        round_trip = time.perf_counter_ns() - sent
        if self.timeouts.deadline_s is not None and round_trip > self.timeouts.deadline_s * 1e9:
            # Measured late although the wait did not run out: a wait is only
            # as fine as the system's timer (about 15.6 ms on Windows).
            self.late_replies += 1
            return None
        try:
            execution_ns, payloads = decode_output(self.expected.outputs + self.expected.telemetry, frame.payload)
        except ContractError as exc:
            self.send_error(str(exc))
            raise
        n = len(self.expected.outputs)
        return StepReply(execution_ns, round_trip, payloads[:n], payloads[n:])

    def bye(self) -> bool:
        """Ends the session; True when the flight software answered BYE."""
        try:
            seq = self._send(FrameType.BYE, 0)
            end = time.perf_counter() + self.timeouts.bye_s
            while True:
                frame = self._receive_answer(end)
                if frame.type == FrameType.BYE and frame.seq == seq:
                    return True
                if frame.type != FrameType.OUTPUT:
                    return False
        except SilError:
            return False
