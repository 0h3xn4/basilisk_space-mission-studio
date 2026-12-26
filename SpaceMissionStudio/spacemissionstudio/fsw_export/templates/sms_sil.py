# ISC License
#
# Copyright (c) 2026, Autonomous Vehicle Systems Lab, University of Colorado at Boulder
#
# Permission to use, copy, modify, and/or distribute this software for any
# purpose with or without fee is hereby granted, provided that the above
# copyright notice and this permission notice appear in all copies.
#
# THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
# WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
# MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
# ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
# WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
# ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
# OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

"""The SIL contract's flight-software side in Python (SIL_CONTRACT.md).

Your own flight software is the class in ``fsw_starter.py``; this file
runs it. It needs Python 3.9 or later and nothing else::

    python fsw_starter.py info
        the ports, their payload types, sizes and layout hashes
    python fsw_starter.py replay IN.trace OUT.trace [--expect FILE] [--rtol R] [--atol A]
        feeds a recorded input trace through the flight software and, with
        --expect, compares its answers with a recorded run (exit status 1
        when a value is out of tolerance)
    python fsw_starter.py sil ADDRESS
        runs it in the loop; SpaceMissionStudio starts it so

A port's payload is a :class:`Payload`: one attribute per field, as the
export's ``ICD.md`` lists them, a number or a list of numbers.
"""

from __future__ import annotations

import math
import os
import socket
import struct
import sys
import time
import zlib

HEADER = struct.Struct("<4sHHIIQI")
VERSION = 1
MAX_PAYLOAD = 16 * 1024 * 1024  # [byte]
HELLO, HELLO_ACK, RESET, RESET_ACK, STEP, OUTPUT, ERROR, BYE = range(1, 9)
SESSION_VARIABLE = "SMS_SIL_TOKEN"
#: Exit statuses, as fsw_host's: the run ended, refused, link lost, wrong frame.
DONE, REFUSED, LINK_FAILED, PROTOCOL_ERROR = 0, 3, 4, 5


class SilError(Exception):
    """The session cannot go on; ``status`` is the program's exit status."""

    def __init__(self, status, text):
        super().__init__(text)
        self.status = status


class Payload:
    """One message: an attribute per field, 0 until you set it."""

    __slots__ = ("_port", "_values")

    def __init__(self, port, values=None):
        object.__setattr__(self, "_port", port)
        object.__setattr__(self, "_values", values if values is not None else port.zeros())

    def __getattr__(self, name):
        try:
            return self._values[name]
        except KeyError:
            raise AttributeError(f"{self._port.message_type} has no field {name!r}; it has "
                                 f"{', '.join(self._values)}") from None

    def __setattr__(self, name, value):
        old = getattr(self, name)  # raises for a field the message does not have
        if isinstance(old, list):
            value = list(value)
            if len(value) > len(old):
                raise ValueError(f"{self._port.message_type}.{name} holds {len(old)} values, got {len(value)}")
            value += [0] * (len(old) - len(value))  # a shorter list fills the first elements
        self._values[name] = value

    def __repr__(self):
        return f"{self._port.message_type}({', '.join(f'{k}={v!r}' for k, v in self._values.items())})"


class Port:
    """One message crossing the boundary: ``fields`` are ``(name, struct
    code, byte offset, count)``, arrays flattened row by row."""

    def __init__(self, name, message_type, size, layout_hash, fields):
        self.name, self.message_type, self.size, self.layout_hash = name, message_type, size, layout_hash
        self.fields = [(n, struct.Struct(f"<{count}{code}"), offset, count, code) for n, code, offset, count in fields]

    def zeros(self):
        return {n: ([0] * count if count > 1 else 0) for n, _, _, count, _ in self.fields}

    def decode(self, data):
        values = {}
        for name, layout, offset, count, _ in self.fields:
            found = layout.unpack_from(data, offset)
            values[name] = list(found) if count > 1 else found[0]
        return Payload(self, values)

    def encode(self, payload):
        data = bytearray(self.size)
        for name, layout, offset, count, code in self.fields:
            value = payload._values[name]
            values = value if count > 1 else [value]
            convert = float if code in "df" else int
            layout.pack_into(data, offset, *(convert(v) for v in values))
        return bytes(data)

    def scalars(self, data):
        for name, layout, offset, count, code in self.fields:
            for i, value in enumerate(layout.unpack_from(data, offset)):
                yield (f"{name}[{i}]" if count > 1 else name), value, code in "df"


class Ports:
    """The inputs or the commands of a step: ``ports["<name>"]`` is the
    port's :class:`Payload`, None for an input not written yet. A command
    counts as written once you read or assign it by name."""

    def __init__(self, ports, writable):
        self._ports = {p.name: p for p in ports}
        self._writable = writable
        self._payloads = {}

    def names(self):
        return list(self._ports)

    def __contains__(self, name):
        return name in self._payloads

    def __getitem__(self, name):
        if name not in self._ports:
            raise KeyError(f"no port {name!r}; the ports are {', '.join(self._ports)}")
        if self._writable and name not in self._payloads:
            self._payloads[name] = Payload(self._ports[name])
        return self._payloads.get(name)

    def _write(self, blocks):
        for port, data in zip(self._ports.values(), blocks):
            if data is not None:
                self._payloads[port.name] = port.decode(data)

    def _read(self):
        return [port.encode(self._payloads[port.name]) if port.name in self._payloads else None
                for port in self._ports.values()]


_step_time_ns = 0


def debug(name, value):
    """Prints a value of your own for this step: SpaceMissionStudio plots
    each name with the run (ADAPTER_GUIDE.md, "Debug values")."""
    clean = "".join(c if c.isascii() and (c.isalnum() or c in "_.") else "_" for c in str(name))[:63] or "_"
    print(f"SMSDBG {_step_time_ns} {clean} {float(value):.17g}", flush=True)


class _Runner:
    """The flight software with its ports: one reset or step at a time, on
    lists of payload bytes (None: not written)."""

    def __init__(self, make, ports):
        self.make, self.ports = make, ports
        self.start()

    def start(self):
        self.software = self.make()
        self.inputs = Ports(self.ports.INPUTS, writable=False)
        self.outputs = Ports([*self.ports.OUTPUTS, *self.ports.TELEMETRY], writable=True)

    def reset(self, time_ns, blocks):
        global _step_time_ns
        _step_time_ns = time_ns
        self.inputs._write(blocks)
        self.software.reset(self.inputs, time_ns * 1e-9)

    def step(self, time_ns, blocks):
        global _step_time_ns
        _step_time_ns = time_ns
        self.inputs._write(blocks)
        started = time.perf_counter_ns()
        self.software.step(self.inputs, self.outputs, time_ns * 1e-9)
        elapsed = time.perf_counter_ns() - started  # [ns]
        return elapsed, self.outputs._read()


# ---------------------------------------------------------------- the link


class _SocketLink:
    def __init__(self, address):
        kind, _, rest = address.partition(":")
        if kind == "unix":
            self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.socket.connect(rest)
        else:
            host, _, port = rest.rpartition(":")
            self.socket = socket.create_connection((host, int(port)))
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def send(self, data):
        self.socket.sendall(data)

    def receive(self, size):
        data = bytearray()
        while len(data) < size:
            chunk = self.socket.recv(size - len(data))
            if not chunk:
                raise OSError("the simulation closed the link")
            data += chunk
        return bytes(data)

    def close(self):
        try:  # deliver what was sent before the end (SIL_CONTRACT.md section 2)
            self.socket.shutdown(socket.SHUT_WR)
            self.socket.settimeout(2.0)  # [s]
            while self.socket.recv(4096):
                pass
        except OSError:
            pass
        self.socket.close()


class _PipeLink:
    def __init__(self, address):
        read, write = (int(n) for n in address.partition(":")[2].split(","))
        if sys.platform == "win32":
            import msvcrt

            read, write = msvcrt.open_osfhandle(read, os.O_RDONLY), msvcrt.open_osfhandle(write, 0)
        self.reader, self.writer = os.fdopen(read, "rb"), os.fdopen(write, "wb", buffering=0)

    def send(self, data):
        view = memoryview(data)
        while view:
            view = view[self.writer.write(view):]

    def receive(self, size):
        data = self.reader.read(size)
        if len(data) < size:
            raise OSError("the simulation closed the link")
        return data

    def close(self):
        self.writer.close()
        self.reader.close()


def _connect(address):
    kind = address.partition(":")[0]
    if kind not in ("unix", "tcp", "pipe"):
        raise SilError(LINK_FAILED, f"cannot use the address {address!r}")
    try:
        return _PipeLink(address) if kind == "pipe" else _SocketLink(address)
    except (OSError, ValueError) as exc:
        raise SilError(LINK_FAILED, f"cannot connect to {address}: {exc}") from None


# ------------------------------------------------------------- the session


class _Session:
    def __init__(self, link):
        self.link = link
        self.sequence = 0

    def send(self, kind, seq, time_ns, payload=b""):
        try:
            self.link.send(HEADER.pack(b"SMSL", VERSION, kind, seq, len(payload), time_ns, zlib.crc32(payload))
                           + payload)
        except OSError as exc:
            raise SilError(LINK_FAILED, f"cannot send to the simulation: {exc}") from None

    def start(self, kind, payload=b""):
        self.send(kind, self.sequence, 0, payload)
        self.sequence += 1

    def receive(self):
        try:
            magic, version, kind, seq, length, time_ns, crc = HEADER.unpack(self.link.receive(HEADER.size))
            if magic != b"SMSL":
                raise SilError(PROTOCOL_ERROR, "received a frame without the SMSL magic")
            if version != VERSION:
                raise SilError(PROTOCOL_ERROR, f"the simulation speaks SIL contract version {version}, this flight "
                                               f"software {VERSION}")
            if length > MAX_PAYLOAD:
                raise SilError(PROTOCOL_ERROR, f"frame payload of {length} bytes is over the limit")
            payload = self.link.receive(length) if length else b""
        except OSError as exc:
            raise SilError(LINK_FAILED, str(exc)) from None
        if zlib.crc32(payload) != crc:
            raise SilError(PROTOCOL_ERROR, "frame payload fails its CRC-32")
        if kind == ERROR:
            raise SilError(REFUSED, f"the simulation stopped the run: {payload.decode('utf-8', 'replace')}")
        return kind, seq, time_ns, payload


def _short(text):
    data = text.encode("utf-8")
    return bytes([len(data)]) + data


def _hello(token, name, ports):
    title = name.encode("utf-8")
    groups = (ports.INPUTS, ports.OUTPUTS, ports.TELEMETRY)
    out = [token.encode("ascii"), struct.pack("<H", len(title)), title, ports.CONFIG_DIGEST.encode("ascii"),
           struct.pack("<QIII", ports.RATE_NS, *(len(g) for g in groups))]
    for group in groups:
        for port in group:
            out += [_short(port.name), _short(port.message_type), struct.pack("<I", port.size),
                    port.layout_hash.encode("ascii")]
    return b"".join(out)


def _split(ports, data):
    """An input block as one payload per port (None: not written)."""
    blocks, at = [], 0
    for port in ports:
        if at + 1 + port.size > len(data) or data[at] > 1:
            raise SilError(PROTOCOL_ERROR, "the payload does not match the input ports")
        blocks.append(data[at + 1:at + 1 + port.size] if data[at] else None)
        at += 1 + port.size
    if at != len(data):
        raise SilError(PROTOCOL_ERROR, "the payload does not match the input ports")
    return blocks


def _join(ports, blocks):
    return b"".join(b"\x00" + bytes(port.size) if data is None else b"\x01" + data
                    for port, data in zip(ports, blocks))


def _serve(link, token, name, make, ports):
    session = _Session(link)
    try:
        if len(token) != 32:
            raise SilError(PROTOCOL_ERROR, f"no 32-character session token in {SESSION_VARIABLE}")
        session.start(HELLO, _hello(token, name, ports))
        kind, *_ = session.receive()
        if kind != HELLO_ACK:
            raise SilError(PROTOCOL_ERROR, "expected HELLO_ACK after HELLO")
        runner, has_reset = _Runner(make, ports), False
        answered = [*ports.OUTPUTS, *ports.TELEMETRY]
        while True:
            kind, seq, time_ns, payload = session.receive()
            if kind == RESET:
                if has_reset:
                    runner.start()  # a second RESET starts the flight software over
                runner.reset(time_ns, _split(ports.INPUTS, payload))
                has_reset = True
                session.send(RESET_ACK, seq, time_ns)
            elif kind == STEP and has_reset:
                elapsed, blocks = runner.step(time_ns, _split(ports.INPUTS, payload))
                session.send(OUTPUT, seq, time_ns, struct.pack("<Q", elapsed) + _join(answered, blocks))
            elif kind == BYE:
                session.send(BYE, seq, time_ns)
                return DONE
            else:
                raise SilError(PROTOCOL_ERROR, f"unexpected frame type {kind}")
    except SilError as exc:
        if exc.status == PROTOCOL_ERROR:
            _tell(session, str(exc))
        raise
    except Exception as exc:  # an error in the flight software: the simulation shows it, Python prints where
        _tell(session, f"{type(exc).__name__}: {exc}")
        raise


def _tell(session, text):
    try:
        session.start(ERROR, text.encode("utf-8")[:4000])
    except SilError:
        pass


# --------------------------------------------------------- traces, offline

_MAGIC = b"SMSFTRC1"


def _read_trace(path, kind, ports):
    with open(path, "rb") as handle:
        data = handle.read()
    if data[:8] != _MAGIC:
        raise SystemExit(f"{path} is not a trace file (no SMSFTRC1 header)")
    found_kind, count, records = struct.unpack_from("<III", data, 8)
    table = [struct.unpack_from("<I16s", data, 20 + 20 * i) for i in range(count)]
    if found_kind != kind or [(s, h.decode()) for s, h in table] != [(p.size, p.layout_hash) for p in ports]:
        raise SystemExit(f"{path} was recorded with other ports than this flight software has")
    at, rows = 20 + 20 * count, []
    for _ in range(records):
        if at + 8 + count + sum(p.size for p in ports) > len(data):
            raise SystemExit(f"{path} is truncated")
        time_ns, written = struct.unpack_from("<Q", data, at)[0], data[at + 8:at + 8 + count]
        at += 8 + count
        blocks = []
        for port, flag in zip(ports, written):
            blocks.append(data[at:at + port.size] if flag else None)
            at += port.size
        rows.append((time_ns, blocks))
    return rows


def _write_trace(path, ports, rows):
    with open(path, "wb") as handle:
        handle.write(_MAGIC + struct.pack("<III", 2, len(ports), len(rows)))
        for port in ports:
            handle.write(struct.pack("<I", port.size) + port.layout_hash.encode("ascii"))
        for time_ns, blocks in rows:
            handle.write(struct.pack("<Q", time_ns) + bytes(int(b is not None) for b in blocks))
            for port, data in zip(ports, blocks):
                handle.write(bytes(port.size) if data is None else data)


def _difference(port, actual, expected, rtol, atol):
    """``(largest |error|, within tolerance)`` of two payloads."""
    worst, ok = 0.0, True
    for (_, a, is_float), (_, b, _) in zip(port.scalars(actual), port.scalars(expected)):
        if a == b or (is_float and math.isnan(a) and math.isnan(b)):
            continue
        error = abs(a - b) if math.isfinite(a) and math.isfinite(b) else math.inf
        worst = max(worst, error)
        ok = ok and is_float and error <= atol + rtol * abs(b)
    return worst, ok


def _replay(arguments, make, ports):
    if len(arguments) < 2 or len(arguments) % 2:
        raise SystemExit("usage: replay IN.trace OUT.trace [--expect FILE] [--rtol R] [--atol A]")
    options = {"--expect": None, "--rtol": "1e-9", "--atol": "1e-12"}
    for key, value in zip(arguments[2::2], arguments[3::2]):
        if key not in options:
            raise SystemExit(f"unknown option {key}")
        options[key] = value
    try:
        rtol, atol = float(options["--rtol"]), float(options["--atol"])
    except ValueError:
        raise SystemExit("--rtol and --atol must be numbers") from None
    answered = [*ports.OUTPUTS, *ports.TELEMETRY]
    rows = _read_trace(arguments[0], 1, ports.INPUTS)
    expected = _read_trace(options["--expect"], 2, answered) if options["--expect"] else None
    if not rows or (expected is not None and len(expected) < len(rows) - 1):
        raise SystemExit("the traces hold too few records")
    runner = _Runner(make, ports)
    runner.reset(*rows[0])
    answers = [(time_ns, runner.step(time_ns, blocks)[1]) for time_ns, blocks in rows[1:]]
    _write_trace(arguments[1], answered, answers)
    print(f"replayed {len(answers)} steps")
    if expected is None:
        return 0
    matches = True
    for k, port in enumerate(answered):
        worst, missing = 0.0, 0
        for (_, blocks), (_, wanted) in zip(answers, expected):
            if wanted[k] is None:
                continue
            if blocks[k] is None:
                missing += 1
                continue
            error, ok = _difference(port, blocks[k], wanted[k], rtol, atol)
            worst, matches = max(worst, error), matches and ok
        matches = matches and not missing
        print(f"  {port.name:<48} max |error| {worst:.3g}" + (f", not written at {missing} steps" if missing else ""))
    print("all outputs match" if matches else "MISMATCH")
    return 0 if matches else 1


def _info(name, ports):
    print(f"flight software of {name}, rate {ports.RATE_NS * 1e-9:.9g} s, configuration {ports.CONFIG_DIGEST}")
    for title, group in (("inputs", ports.INPUTS), ("outputs", ports.OUTPUTS), ("telemetry", ports.TELEMETRY)):
        print(f"{title} ({len(group)}):")
        for port in group:
            print(f"  {port.name:<40} {port.message_type:<18} {port.size:6d} bytes  layout {port.layout_hash}")
    return 0


def main(make, ports, name):
    """Runs the flight software that ``make()`` returns (your class) on
    ``ports`` (the module ``fsw_ports``) as the command line asks. ``name``
    is what SpaceMissionStudio shows."""
    arguments = sys.argv[1:]
    if arguments == ["info"]:
        sys.exit(_info(name, ports))
    if arguments[:1] == ["replay"]:
        sys.exit(_replay(arguments[1:], make, ports))
    if len(arguments) != 2 or arguments[0] != "sil":
        sys.exit("usage: info | replay IN.trace OUT.trace [--expect FILE] [--rtol R] [--atol A] | sil ADDRESS")
    try:
        link = _connect(arguments[1])
        try:
            status = _serve(link, os.environ.get(SESSION_VARIABLE, ""), name, make, ports)
        finally:
            link.close()
    except SilError as exc:
        print(exc, file=sys.stderr)
        status = exc.status
    sys.exit(status)
