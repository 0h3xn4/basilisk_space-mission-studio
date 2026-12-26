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

"""The SIL transport contract, versions 1 and 2 (SRS-F-19, SIL_CONTRACT.md),
without Basilisk: the frames, HELLO and the payload blocks, and the
simulation side of a session over real sockets against a scripted flight
software (handshake, lock-step steps, a deadline, timeouts, a closed link,
an error from the flight software, wrong tokens, ports and versions)."""

import os
import socket
import stat
import struct
import sys
import threading
import time
import traceback
import zlib
from collections import deque
from pathlib import Path

import pytest

from spacemissionstudio.sil import contract as c
from spacemissionstudio.sil.session import Expected, SimulationSide, Timeouts
from spacemissionstudio.sil.transport import Listener, SilTimeout, SocketTransport

TOKEN = "0123456789abcdef0123456789abcdef"
IN = [c.PortSpec("nav_attOutMsg", "NavAtt", 8, "a" * 16), c.PortSpec("wheels_rwSpeedOutMsg", "RWSpeed", 4, "b" * 16)]
OUT = [c.PortSpec("rw_torqueOutMsg", "ArrayMotorTorque", 8, "c" * 16)]
TLM = [c.PortSpec("guid_attGuidOutMsg", "AttGuid", 8, "d" * 16)]
RATE_NS = 1_000_000_000  # [ns]
KINDS = ["unix", "tcp"] if sys.platform != "win32" else ["tcp"]


def _hello(**changes):
    fields = {"token": TOKEN, "name": "fake", "config_digest": c.UNKNOWN_DIGEST, "rate_ns": RATE_NS,
              "inputs": list(IN), "outputs": list(OUT), "telemetry": list(TLM)}
    fields.update(changes)
    return c.Hello(**fields)


def test_frames_round_trip_and_broken_headers_are_named():
    """A frame encodes to the 28-byte header of section 3 and back; a wrong
    magic, a later version, an unknown type, an oversized length and a
    corrupted payload are each refused with the reason."""
    data = c.encode_frame(c.Frame(c.FrameType.STEP, 7, 123456789, b"abc"))
    assert len(data) == c.HEADER_SIZE + 3 and data[:4] == b"SMSL"
    kind, seq, length, time_ns, crc = c.decode_header(data[:c.HEADER_SIZE])
    assert (kind, seq, length, time_ns, crc) == (c.FrameType.STEP, 7, 3, 123456789, zlib.crc32(b"abc"))
    c.check_crc(b"abc", crc)
    with pytest.raises(c.ContractError, match="CRC"):
        c.check_crc(b"abd", crc)
    header = bytearray(data[:c.HEADER_SIZE])
    for offset, value, reason in ((0, b"XXXX", "magic"), (4, struct.pack("<H", 3), "version 3"),
                                  (6, struct.pack("<H", 99), "unknown frame type"),
                                  (12, struct.pack("<I", c.MAX_PAYLOAD + 1), "limit")):
        broken = bytearray(header)
        broken[offset:offset + len(value)] = value
        with pytest.raises(c.ContractError, match=reason):
            c.decode_header(bytes(broken))
    assert c.decode_header(c.encode_frame(c.Frame(c.FrameType.BYE, 0, 0))[:c.HEADER_SIZE])[4] == 0  # empty: CRC 0


def test_hello_and_payload_blocks_round_trip_and_mismatches_are_listed():
    """HELLO carries the token, name, digest, step and every port; a
    truncated one is refused. Port checks name each difference. Payload
    blocks carry a written flag per port and refuse a wrong size."""
    hello = _hello(name="flight software é")
    assert c.decode_hello(c.encode_hello(hello)) == hello
    with pytest.raises(c.ContractError, match="truncated"):
        c.decode_hello(c.encode_hello(hello)[:-3])
    changed = [IN[0], c.PortSpec("wheels_rwSpeedOutMsg", "RWSpeed", 4, "e" * 16)]
    problems = c.port_mismatches(IN, changed, "input")
    assert len(problems) == 1 and "wheels_rwSpeedOutMsg" in problems[0] and "eeee" in problems[0]
    assert "has 1 ports" in c.port_mismatches(IN, IN[:1], "input")[0]
    assert "named 'x'" in c.port_mismatches(OUT, [c.PortSpec("x", "ArrayMotorTorque", 8, "c" * 16)], "output")[0]
    block = c.encode_payloads(IN, [b"\x01" * 8, None])
    assert block == b"\x01" + b"\x01" * 8 + b"\x00" + bytes(4)
    assert c.decode_payloads(IN, block, "STEP") == [b"\x01" * 8, None]
    with pytest.raises(c.ContractError, match="12 bytes"):
        c.decode_payloads(IN, block[:12], "STEP")
    with pytest.raises(c.ContractError, match="payload of 3 bytes"):
        c.encode_payloads(IN, [b"abc", None])
    execution, payloads = c.decode_output(OUT + TLM, c.encode_output(42, OUT + TLM, [b"\x02" * 8, None]))
    assert execution == 42 and payloads == [b"\x02" * 8, None]


BUS_IN = c.PortSpec("bus_in", "fil.power.v1.BusIn", 64, "e" * 16, variable=True)
IN_V2 = [IN[0], BUS_IN]


def test_version_2_carries_variable_length_ports_and_version_1_is_unchanged():
    """Version 2 (slice FIL-43): HELLO gains a flags byte per port, and a
    written variable port carries its length and bytes. A version 1 HELLO
    and block encode as before, and cannot hold a variable port."""
    hello = _hello(inputs=list(IN_V2), version=c.VARIABLE_VERSION)
    data = c.encode_hello(hello)
    assert c.decode_hello(data, c.VARIABLE_VERSION) == hello
    as_fixed = _hello(inputs=[IN[0], c.PortSpec("bus_in", BUS_IN.message_type, 64, "e" * 16)])
    assert len(data) == len(c.encode_hello(as_fixed)) + len(IN_V2 + OUT + TLM)  # one flags byte per port
    with pytest.raises(c.ContractError, match="needs SIL contract version 2"):
        c.encode_hello(_hello(inputs=list(IN_V2)))
    assert c.needed_version(IN) == 1 and c.needed_version(IN_V2) == 2
    block = c.encode_payloads(IN_V2, [b"\x01" * 8, b"abc"])
    assert block == b"\x01" + b"\x01" * 8 + b"\x01" + struct.pack("<I", 3) + b"abc"
    assert c.decode_payloads(IN_V2, block, "STEP") == [b"\x01" * 8, b"abc"]
    assert c.decode_payloads(IN_V2, c.encode_payloads(IN_V2, [None, None]), "STEP") == [None, None]
    assert c.decode_payloads(IN_V2, c.encode_payloads(IN_V2, [None, b""]), "STEP") == [None, b""]
    with pytest.raises(c.ContractError, match="at most 64"):
        c.encode_payloads(IN_V2, [None, bytes(65)])
    for broken in (block[:-1], block + b"\x00", block[:10] + struct.pack("<I", 65) + bytes(65)):
        with pytest.raises(c.ContractError):
            c.decode_payloads(IN_V2, broken, "STEP")
    frame = c.encode_frame(c.Frame(c.FrameType.STEP, 1, 2, b"x", c.VARIABLE_VERSION))
    assert c.frame_version(frame) == 2 and c.decode_header(frame[:c.HEADER_SIZE])[2] == 1
    with pytest.raises(c.ContractError, match="speaks version 1"):
        c.decode_header(frame[:c.HEADER_SIZE], (1,))
    fixed = c.PortSpec("bus_in", BUS_IN.message_type, 64, "e" * 16)
    assert "a fixed-length port" in c.port_mismatches(IN_V2, [IN[0], fixed], "input")[0]


class _FakeFlightSoftware(threading.Thread):
    """A scripted flight software: connects, says HELLO, then answers each
    frame (outputs = the first input's bytes), with optional faults."""

    def __init__(self, address, hello=None, delay_s=0.0, silent_after=None, close_after=None, error_after=None,
                 version=c.CONTRACT_VERSION):
        super().__init__(daemon=True)
        self.address, self.hello = address, hello or _hello()
        self.delay_s, self.silent_after, self.close_after, self.error_after = delay_s, silent_after, close_after, error_after
        self.version = version
        self.received = []
        self.steps = 0
        self.doing = ("connecting", time.perf_counter())  # what it was last doing and since when

    def _connect(self):
        if self.address.startswith("unix:"):
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.connect(self.address[5:])
        else:
            host, port = self.address[4:].rsplit(":", 1)
            sock = socket.create_connection((host, int(port)))
        return sock

    def _read(self, sock):
        self.doing = ("reading", time.perf_counter())
        header = b""
        while len(header) < c.HEADER_SIZE:
            chunk = sock.recv(c.HEADER_SIZE - len(header))
            if not chunk:
                return None
            header += chunk
        kind, seq, length, time_ns, _ = c.decode_header(header)
        payload = b""
        while len(payload) < length:
            payload += sock.recv(length - len(payload))
        self.received.append(kind)
        self.doing = (f"read {kind.name} {seq}", time.perf_counter())
        return kind, seq, time_ns, payload

    def _send(self, sock, kind, seq, time_ns, payload=b""):
        data = bytearray(c.encode_frame(c.Frame(kind, seq, time_ns, payload)))
        data[4:6] = struct.pack("<H", self.version)
        self.doing = (f"writing {kind.name} {seq}", time.perf_counter())
        sock.sendall(bytes(data))
        self.doing = (f"wrote {kind.name} {seq}", time.perf_counter())

    def run(self):
        sock = self._connect()
        try:
            self._send(sock, c.FrameType.HELLO, 0, 0, c.encode_hello(self.hello))
            while True:
                frame = self._read(sock)
                if frame is None:
                    return
                kind, seq, time_ns, payload = frame
                if kind in (c.FrameType.ERROR,):
                    return
                if kind == c.FrameType.RESET:
                    self._send(sock, c.FrameType.RESET_ACK, seq, time_ns)
                elif kind == c.FrameType.STEP:
                    self.steps += 1
                    if self.close_after is not None and self.steps > self.close_after:
                        return
                    if self.error_after is not None and self.steps > self.error_after:
                        self._send(sock, c.FrameType.ERROR, 99, 0, b"BSK_ERROR: wheel model diverged")
                        return
                    if self.silent_after is not None and self.steps > self.silent_after:
                        continue
                    time.sleep(self.delay_s)
                    inputs = c.decode_payloads(self.hello.inputs, payload, "STEP")
                    out = inputs[0] if inputs[0] is not None else bytes(8)
                    self._send(sock, c.FrameType.OUTPUT, seq, time_ns, c.encode_output(1000, OUT + TLM, [out, out]))
                elif kind == c.FrameType.BYE:
                    self._send(sock, c.FrameType.BYE, seq, time_ns)
                    return
        finally:
            sock.close()


def _session(kind, fake_kwargs=None, timeouts=None, inputs=IN):
    listener = Listener(kind)
    fake = _FakeFlightSoftware(listener.address, **(fake_kwargs or {}))
    fake.start()
    transport = listener.accept(5.0)
    side = SimulationSide(transport, TOKEN, Expected(list(inputs), list(OUT), list(TLM), RATE_NS),
                          timeouts or Timeouts(handshake_s=5.0, step_s=2.0))
    return listener, fake, side


@pytest.mark.parametrize("kind", KINDS)
def test_a_session_runs_lock_step_and_ends_with_bye(kind):
    """Handshake, RESET, three STEPs each answered with that step's outputs
    (the fake echoes its first input), then BYE answered with BYE."""
    listener, fake, side = _session(kind)
    try:
        assert side.handshake().name == "fake"
        side.reset(0, [None, None])
        for step in range(3):
            payload = struct.pack("<d", float(step))
            reply = side.step(step * RATE_NS, [payload, b"\x00" * 4])
            assert reply.outputs == [payload] and reply.telemetry == [payload]
            assert reply.execution_ns == 1000 and reply.round_trip_ns > 0
        assert side.bye()
    finally:
        side.transport.close()
        listener.close()
    fake.join(5.0)
    assert fake.received == [c.FrameType.HELLO_ACK, c.FrameType.RESET] + [c.FrameType.STEP] * 3 + [c.FrameType.BYE]


@pytest.mark.parametrize("hello, reason", [
    (_hello(token="f" * 32), "wrong session token"),
    (_hello(rate_ns=2 * RATE_NS), "runs every 2 s"),
    (_hello(outputs=[c.PortSpec("rw_torqueOutMsg", "ArrayMotorTorque", 16, "9" * 16)]), "16 bytes, layout 9999"),
    (_hello(telemetry=[]), "telemetry: the flight software has 0 ports"),
])
def test_a_flight_software_that_does_not_match_is_refused_with_error(hello, reason):
    """The simulation answers ERROR (the fake receives it) and raises,
    naming the difference: token, step, payload layout, port count."""
    listener, fake, side = _session(KINDS[0], {"hello": hello})
    try:
        with pytest.raises(c.ContractError, match=reason):
            side.handshake()
    finally:
        side.transport.close()
        listener.close()
    fake.join(5.0)
    assert fake.received == [c.FrameType.ERROR]


def test_a_flight_software_speaking_another_contract_version_is_refused():
    """A HELLO whose header says version 3 is refused at the first frame."""
    listener, fake, side = _session(KINDS[0], {"version": 3})
    try:
        with pytest.raises(c.ContractError, match="version 3"):
            side.handshake()
    finally:
        side.transport.close()
        listener.close()


@pytest.mark.parametrize("kind", KINDS)
def test_a_version_2_session_answers_in_version_2_and_passes_variable_inputs(kind):
    """A program whose HELLO is version 2 gets every frame in version 2,
    and its variable input arrives with the length the simulation wrote."""
    hello = _hello(inputs=list(IN_V2), version=c.VARIABLE_VERSION)
    listener, fake, side = _session(kind, {"hello": hello, "version": c.VARIABLE_VERSION}, inputs=IN_V2)
    try:
        side.handshake()
        assert side.version == c.VARIABLE_VERSION
        side.reset(0, [None, None])
        payload = struct.pack("<d", 3.0)
        reply = side.step(RATE_NS, [payload, b"\xeb\x90\x01"])
        assert reply.outputs == [payload]
        assert side.bye()
    finally:
        side.transport.close()
        listener.close()
    fake.join(5.0)
    assert fake.received[-1] == c.FrameType.BYE


def test_a_version_1_program_is_refused_when_the_simulation_needs_a_variable_port():
    """A program that speaks version 1 cannot carry the bus port the
    project's framing needs, so the handshake names both versions."""
    listener, fake, side = _session(KINDS[0], inputs=IN_V2)
    try:
        with pytest.raises(c.ContractError, match="need SIL contract version 2"):
            side.handshake()
    finally:
        side.transport.close()
        listener.close()
    fake.join(5.0)
    assert fake.received == [c.FrameType.ERROR]


def test_a_late_answer_is_a_dropped_step_and_is_discarded_when_it_arrives():
    """With a 50 ms deadline and a 200 ms flight software, a step returns
    None (dropped); the late OUTPUT is recognised by its sequence number and
    skipped, and the next step gets its own answer."""
    listener, fake, side = _session(KINDS[0], {"delay_s": 0.2},
                                    Timeouts(handshake_s=5.0, step_s=2.0, deadline_s=0.05))
    try:
        side.handshake()
        side.reset(0, [None, None])
        assert side.step(0, [struct.pack("<d", 1.0), bytes(4)]) is None
        assert side.late_replies == 1
        side.timeouts.deadline_s = None
        reply = side.step(RATE_NS, [struct.pack("<d", 2.0), bytes(4)])
        assert reply.outputs == [struct.pack("<d", 2.0)]
    finally:
        side.transport.close()
        listener.close()


def _finishes(work, within_s=60.0):
    """Runs ``work`` in a thread: a hang fails the test instead of the run."""
    outcome = {}

    def run():
        try:
            outcome["value"] = work()
        except BaseException as exc:  # noqa: BLE001 - handed back to the test
            outcome["error"] = exc

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(within_s)
    assert not thread.is_alive(), f"still blocked after {within_s:.0f} s"
    if "error" in outcome:
        raise outcome["error"]
    return outcome.get("value")


def test_a_send_never_waits_for_a_peer_that_is_itself_sending():
    """Both sides send more than the socket buffers hold before reading:
    send() keeps what arrives meanwhile for receive(), so neither waits for
    the other for ever. A peer that takes nothing at all is a SilTimeout
    once its buffers are full and the send's timeout has passed."""
    ours, theirs = socket.socketpair()
    transport = SocketTransport(ours)
    mine, their_data = bytes(range(256)) * 16384, bytes(reversed(range(256))) * 16384  # 4 MiB each way
    received = bytearray()

    def peer():
        theirs.sendall(their_data)
        while len(received) < len(mine):
            received.extend(theirs.recv(65536))

    thread = threading.Thread(target=peer, daemon=True)
    thread.start()
    try:
        _finishes(lambda: transport.send(mine, 30.0))
        assert _finishes(lambda: transport.receive(len(their_data), 30.0)) == their_data
        thread.join(30.0)
        assert bytes(received) == mine
        with pytest.raises(SilTimeout, match="took nothing for"):
            for _ in range(64):  # until the peer's buffers are full (Windows loopback holds several MiB)
                _finishes(lambda: transport.send(mine, 0.3))
    finally:
        transport.close()
        theirs.close()


def test_a_stall_of_this_process_is_not_the_peers_silence(monkeypatch):
    """The send's clock jumps 60 s just after the send starts, as when this
    process is stalled (a loaded machine, a debugger) while the flight
    software keeps reading: the socket is tried once more before the send
    gives up, so the frame goes out. A peer that takes nothing still times
    out (test above)."""
    import spacemissionstudio.sil.transport as transport_module

    ours, theirs = socket.socketpair()
    transport = SocketTransport(ours)
    calls = []

    class _StalledClock:
        @staticmethod
        def perf_counter():
            calls.append(None)
            return time.perf_counter() + (60.0 if len(calls) > 1 else 0.0)  # [s] the stall

    monkeypatch.setattr(transport_module, "time", _StalledClock)
    frame = c.encode_frame(c.Frame(c.FrameType.STEP, 7, 0, b""))
    try:
        transport.send(frame, 10.0)
        assert theirs.recv(len(frame)) == frame and len(calls) > 1
    finally:
        transport.close()
        theirs.close()



def test_a_peer_that_keeps_answering_is_not_silent():
    """The Windows stall (SRelD K-14): with both buffers full, the socket took
    nothing for more than the step timeout while the flight software was
    reading its backlog and sending OUTPUTs, and the send gave up ("the
    flight software took no STEP for 10 s"). Bytes the peer sends count as
    much as bytes it takes: here it takes nothing for three times the
    timeout but keeps sending, then reads, and the send completes."""
    ours, theirs = socket.socketpair()
    transport = SocketTransport(ours)
    mine = bytes(range(256)) * 16384  # 4 MiB: more than both buffers hold
    sent_by_peer, received = bytearray(), bytearray()
    timeout_s = 0.5  # [s]

    def peer():
        until = time.perf_counter() + 3 * timeout_s  # [s] taking nothing, answering all the while
        while time.perf_counter() < until:
            chunk = bytes(64)
            theirs.sendall(chunk)
            sent_by_peer.extend(chunk)
            time.sleep(0.05)  # [s]
        while len(received) < len(mine):
            received.extend(theirs.recv(65536))

    thread = threading.Thread(target=peer, daemon=True)
    thread.start()
    try:
        _finishes(lambda: transport.send(mine, timeout_s))
        thread.join(30.0)
        assert bytes(received) == mine
        assert _finishes(lambda: transport.receive(len(sent_by_peer), 1.0)) == bytes(sent_by_peer)
    finally:
        transport.close()
        theirs.close()

class _SelectLog:
    """Stands in for the transport's ``select`` module and keeps its last
    calls: how long each one waited, for how long, and what was ready."""

    def __init__(self, real):
        self._real = real
        self.calls = deque(maxlen=12)

    def select(self, readers, writers, errors, timeout=None):
        start = time.perf_counter()
        ready = self._real.select(readers, writers, errors, timeout)
        self.calls.append((start, timeout, len(readers), len(ready[0]), len(ready[1]), time.perf_counter() - start))
        return ready


def _link_state(side, fake, selects):
    """Where both ends of a stalled link were: kept with a failure that has
    not been reproduced off Windows (SRelD K-14)."""
    now = time.perf_counter()
    sock = side.transport._sock
    lines = [f"simulation: {side._seq} frames sent, {side.late_replies} dropped steps, "
             f"{len(side.transport._pending)} bytes received and not yet read, peer closed: {side.transport._eof}",
             f"socket buffers: send {sock.getsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF)} B, "
             f"receive {sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)} B",
             f"fake flight software: {fake.steps} STEPs, \"{fake.doing[0]}\" {now - fake.doing[1]:.3f} s ago, "
             f"alive: {fake.is_alive()}"]
    frame = sys._current_frames().get(fake.ident)
    if frame is not None:
        lines.append("fake flight software stack:\n" + "".join(traceback.format_stack(frame)[-4:]))
    for start, timeout, readers, readable, writable, took in selects.calls:
        lines.append(f"select {now - start:.3f} s ago: timeout {timeout}, read {readers}, readable {readable}, "
                     f"writable {writable}, took {took:.3f} s")
    return "\n".join(lines)


@pytest.mark.parametrize("kind", KINDS)
def test_thousands_of_dropped_steps_never_block_the_link(kind, monkeypatch):
    """With a deadline no answer can meet, every step is dropped and no
    OUTPUT is waited for; the late OUTPUTs (more than the socket buffers
    hold) are still read and skipped, the flight software never blocks
    writing them, and the run ends with BYE. A stalled link fails with the
    state of both ends (SRelD K-14)."""
    import spacemissionstudio.sil.transport as transport_module

    selects = _SelectLog(transport_module.select)
    monkeypatch.setattr(transport_module, "select", selects)
    listener, fake, side = _session(kind, timeouts=Timeouts(handshake_s=5.0, step_s=10.0, deadline_s=1e-9))
    steps = 20000

    def run():
        side.handshake()
        side.reset(0, [None, None])
        dropped = sum(side.step(step * RATE_NS, [bytes(8), bytes(4)]) is None for step in range(1, steps + 1))
        side.timeouts.deadline_s = None
        reply = side.step((steps + 1) * RATE_NS, [struct.pack("<d", 3.0), bytes(4)])
        return dropped, reply, side.bye()

    try:
        dropped, reply, said_bye = _finishes(run, 120.0)
    except c.SilError as exc:
        pytest.fail(f"{exc}\n{_link_state(side, fake, selects)}")
    finally:
        side.transport.close()
        listener.close()
    fake.join(5.0)
    assert dropped == steps == side.late_replies and fake.steps == steps + 1
    assert reply.outputs == [struct.pack("<d", 3.0)] and said_bye


def test_a_step_without_deadline_waits_while_earlier_steps_are_still_answered():
    """The step timeout is "no answer at all" for that long: a step with no
    deadline keeps waiting while the program works through late answers to
    earlier steps (100 dropped steps at 30 ms each, 3 s of backlog, against
    a 1 s step timeout), and gets its own answer. The timeout leaves each
    30 ms answer a second: with 0.3 s, one answer 0.302 s late on a loaded
    Windows runner failed the run (SRelD K-14)."""
    listener, fake, side = _session(KINDS[0], {"delay_s": 0.03},
                                    Timeouts(handshake_s=5.0, step_s=1.0, deadline_s=1e-9))

    def run():
        side.handshake()
        side.reset(0, [None, None])
        dropped = sum(side.step(step * RATE_NS, [bytes(8), bytes(4)]) is None for step in range(1, 101))
        side.timeouts.deadline_s = None
        return dropped, side.step(101 * RATE_NS, [struct.pack("<d", 4.0), bytes(4)])

    try:
        dropped, reply = _finishes(run, 60.0)
    finally:
        side.transport.close()
        listener.close()
    assert dropped == 100 and reply.outputs == [struct.pack("<d", 4.0)]


@pytest.mark.parametrize("fake_kwargs, timeouts, reason", [
    ({"silent_after": 1}, Timeouts(handshake_s=5.0, step_s=0.3), "did not answer for"),
    ({"silent_after": 1}, Timeouts(handshake_s=5.0, step_s=0.6, deadline_s=0.2), None),
    ({"close_after": 1}, Timeouts(handshake_s=5.0, step_s=2.0), "closed the link"),
    ({"error_after": 1}, Timeouts(handshake_s=5.0, step_s=2.0), "reported an error: BSK_ERROR: wheel model diverged"),
])
def test_timeouts_closed_links_and_flight_software_errors_end_the_run_loudly(fake_kwargs, timeouts, reason):
    """No answer for step_s, a closed link and an ERROR from the flight
    software each raise SilError with the reason. With a deadline, missed
    deadlines are dropped steps until nothing at all has been heard for
    step_s; then it fails too. The deadline (0.2 s) leaves the first,
    answered step room on a loaded runner: at 0.05 s, a Windows runner
    answered late and the step was dropped (2026-10-30, #172)."""
    listener, fake, side = _session(KINDS[0], fake_kwargs, timeouts)
    try:
        side.handshake()
        side.reset(0, [None, None])
        assert side.step(0, [bytes(8), bytes(4)]) is not None
        with pytest.raises(c.SilError, match=reason or "did not answer for"):
            for step in range(1, 100):
                side.step(step * RATE_NS, [bytes(8), bytes(4)])
        if timeouts.deadline_s is not None:
            assert side.late_replies >= 1  # missed deadlines were dropped steps before the run failed
    finally:
        side.transport.close()
        listener.close()


@pytest.mark.skipif(sys.platform == "win32", reason="Unix-domain sockets")
def test_the_unix_socket_is_private_and_removed_afterwards():
    """The socket's folder is 0700 and the socket 0600 (only this user can
    connect); both are gone after close."""
    listener = Listener("unix")
    path = listener.address[len("unix:"):]
    folder = os.path.dirname(path)
    assert stat.S_IMODE(os.stat(folder).st_mode) == 0o700
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    listener.close()
    assert not os.path.exists(folder)


def test_a_program_that_never_connects_or_exits_first_is_reported():
    """accept() gives up after its timeout, and at once when the program
    has already exited."""
    listener = Listener("tcp")
    try:
        with pytest.raises(SilTimeout, match="did not connect within"):
            listener.accept(0.2)
        with pytest.raises(c.SilError, match="exited with status 1"):
            listener.accept(5.0, lambda: "the program exited with status 1")
    finally:
        listener.close()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX executable bit")
def test_a_program_changed_after_consent_is_refused(tmp_path):
    """The runner hashes the program again just before starting it: one
    replaced after the user confirmed its SHA-256 is never started, and a
    file that is not executable is refused (security analysis S-15)."""
    from spacemissionstudio.sil.runner import SilOptions, file_sha256, run_sil

    program = tmp_path / "fsw_host"
    marker = tmp_path / "started"
    program.write_text(f"#!/bin/sh\ntouch {marker}\n")
    program.chmod(0o755)
    confirmed = file_sha256(program)
    program.write_text(f"#!/bin/sh\ntouch {marker}\necho swapped\n")
    with pytest.raises(c.SilError, match="changed after you confirmed it"):
        run_sil(None, "sat-1", SilOptions(str(program), expected_sha256=confirmed))
    program.chmod(0o644)
    with pytest.raises(c.SilError, match="not executable"):
        run_sil(None, "sat-1", SilOptions(str(program)))
    assert not marker.exists()


@pytest.mark.requires_basilisk
@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in program is a shell script")
def test_a_program_swapped_while_the_simulation_is_built_is_refused(tmp_path, monkeypatch):
    """The hash is checked again right before the program starts, after
    the seconds the simulation takes to build: a program replaced in that
    window is refused and never started (security analysis S-15)."""
    from spacemissionstudio.schema import load_scenario
    from spacemissionstudio.sil import runner

    program = tmp_path / "fsw_host"
    marker = tmp_path / "started"
    program.write_text(f"#!/bin/sh\ntouch {marker}\n")
    program.chmod(0o755)
    confirmed = runner.file_sha256(program)
    real_listener = runner.Listener

    def swap_then_listen(kind):  # the last step before the start
        program.write_text(f"#!/bin/sh\ntouch {marker}\necho swapped\n")
        return real_listener(kind)

    monkeypatch.setattr(runner, "Listener", swap_then_listen)
    templates = Path(__file__).resolve().parent.parent / "spacemissionstudio" / "scenarios" / "templates"
    scenario = load_scenario(next(templates.glob("07_*.json")))
    scenario.sim_settings.duration_days = 1 / 1440.0  # [day]
    with pytest.raises(c.SilError, match="changed after you confirmed it"):
        runner.run_sil(scenario, "sat-1", runner.SilOptions(str(program), expected_sha256=confirmed))
    assert not marker.exists()


def test_debug_mode_waits_for_a_slow_answer_until_told_to_stop():
    """FSW-UX-16: a program held at a breakpoint lost its session after the
    10 s step timeout. Without time limits (Timeouts.debug) a step waits
    for a slow answer longer than the 0.25 s between should_stop calls, a
    silent program is waited for until should_stop says so, and accept()
    without a limit still ends when the program exits."""
    assert Timeouts.debug() == Timeouts(handshake_s=None, step_s=None, deadline_s=None)
    listener, fake, side = _session(KINDS[0], {"delay_s": 0.5}, Timeouts.debug())
    try:
        side.handshake()
        side.reset(0, [None, None])
        assert side.step(0, [struct.pack("<d", 1.0), bytes(4)]).outputs == [struct.pack("<d", 1.0)]
        assert side.bye()
    finally:
        side.transport.close()
        listener.close()

    asked = []
    listener, fake, side = _session(KINDS[0], {"silent_after": 0}, Timeouts.debug())
    side._should_stop = lambda: asked.append(1) or len(asked) >= 3
    try:
        side.handshake()
        side.reset(0, [None, None])
        start = time.perf_counter()
        with pytest.raises(c.SilError, match="stopped while waiting for the flight software"):
            side.step(0, [bytes(8), bytes(4)])
        assert len(asked) == 3 and time.perf_counter() - start >= 0.5  # asked every 0.25 s, not given up
    finally:
        side.transport.close()
        listener.close()

    listener = Listener("tcp")
    try:
        with pytest.raises(c.SilError, match="exited with status 1"):
            listener.accept(None, lambda: "the program exited with status 1")
    finally:
        listener.close()


@pytest.mark.parametrize("code, platform, text", [
    (3, "linux", "status 3"),
    (-11, "linux", "segmentation fault (SIGSEGV, signal 11)"),
    (-6, "linux", "abort (a failed assert or abort()) (SIGABRT, signal 6)"),
    (-8, "darwin", "arithmetic exception (SIGFPE, signal 8)"),
    (139, "linux", "status 139 (how a shell reports segmentation fault, SIGSEGV, in a program it ran)"),
    (3221225477, "win32", "access violation (0xC0000005)"),
    (-1073741819, "win32", "access violation (0xC0000005)"),
    (3221225725, "win32", "stack overflow (0xC00000FD)"),
    (0xC0000044, "win32", "processor time limit exceeded (the Job Object's limit) (0xC0000044)"),
    (3, "win32", "status 3"),
    (None, "linux", ""),
])
def test_a_crash_is_named_by_its_signal_or_exception_not_a_bare_number(code, platform, text):
    """FSW-UX-08: a crash said "status -11" and nothing else."""
    from spacemissionstudio.sil.runner import describe_exit_status

    assert describe_exit_status(code, platform) == text


def test_debug_mode_tells_how_to_attach_a_debugger():
    """FSW-UX-16: the process id and the attach command of the platform;
    root when Linux lets only root attach; the wrapper when there is one."""
    from spacemissionstudio.sil.runner import attach_hint

    assert "attach with: gdb -p 42." in attach_hint(42, platform="linux", ptrace_scope="0")
    assert "sudo gdb -p 42 (this system lets only root attach" in attach_hint(42, platform="linux", ptrace_scope="1")
    assert "lldb -p 42" in attach_hint(42, platform="darwin")
    assert "windbg -p 42" in attach_hint(42, platform="win32")
    assert attach_hint(42, ["gdb", "--args"]).startswith("debug mode: the flight software runs through gdb --args as "
                                                         "process 42")


def test_debug_lines_become_series_with_limits_and_leave_the_program_output():
    """Slice SW-12: the program's ``SMSDBG <timeNs> <name> <value>`` lines
    become one series per name. Other output is not read. Broken lines
    are counted, not guessed at. Names and values over the limits are
    left out and counted."""
    from spacemissionstudio.sil import debug

    lines = ["hello\n", "SMSDBG 1000000000 a.b 1.5\n", "SMSDBG 2000000000 a.b nan\n", "SMSDBG 2000000000 c -inf\n",
             "SMSDBG x a 1\n", "SMSDBG 3000000000 a.b one\n", "SMSDBG 3000000000 bad-name 1\n"]
    parsed = debug.parse(lines)
    assert parsed["series"]["a.b"]["time_s"] == [1.0, 2.0]
    assert parsed["series"]["a.b"]["values"][0] == 1.5 and parsed["series"]["a.b"]["values"][1] != 1.5
    assert parsed["series"]["c"]["values"] == [float("-inf")]
    assert parsed["unreadable"] == 3 and parsed["left_out"] == 0
    assert debug.parse(["no debug here\n"]) == {}
    assert debug.without_debug("one\nSMSDBG 1 a 2\ntwo\n") == "one\ntwo\n"

    many = [f"SMSDBG 1 n{i} 1\n" for i in range(debug.MAX_NAMES + 3)]
    assert len(debug.parse(many)["series"]) == debug.MAX_NAMES and debug.parse(many)["left_out"] == 3
    assert debug.read_log(None) == {} and debug.read_log("/no/such/file.log") == {}


def test_the_pacer_holds_each_step_to_the_clock_and_counts_the_late_ones():
    """Idea I42-23: with a pace, a step waits until its simulation time,
    divided by the factor, has passed on the host's clock since the first
    step. A step that comes too late is counted, not skipped."""
    from spacemissionstudio.sil.pacing import Pacer

    now = [0]
    slept = []
    pacer = Pacer(2.0, clock=lambda: now[0], sleep=slept.append)
    pacer.wait(10_000_000_000)  # the first step sets the origin
    now[0] = 100_000_000  # 0.1 s later on the host
    pacer.wait(11_000_000_000)  # 1 s of simulation at 2x: due 0.5 s after the first
    assert slept == [pytest.approx(0.4)]
    now[0] = 1_600_000_000  # 1.6 s: the next step, due at 1.0 s, is 0.6 s late
    pacer.wait(12_000_000_000)
    assert pacer.summary() == {"factor": 2.0, "steps": 3, "late_steps": 1, "max_lag_s": pytest.approx(0.6)}
    with pytest.raises(ValueError, match="out of range"):
        Pacer(0.0)
