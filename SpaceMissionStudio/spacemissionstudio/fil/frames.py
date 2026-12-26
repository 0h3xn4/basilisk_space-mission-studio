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
"""Bus frames: the device's inputs as the bytes of a bus frame (slice FIL-43).

A firmware project may name a ``bus``. The bench then packs each step's
inputs as before and wraps them in one frame of that bus. The firmware
gets the frame's bytes through a variable-length port (SIL contract
version 2), and a parser decodes them into its inputs struct: the
generated decoder of :func:`c_source`, or the user's own function. Three
buses are known (:data:`BUS_KINDS`):

* ``can``: ISO 15765-2 (ISO-TP) over classic CAN. A payload of up to 7
  bytes is one single frame. A longer one is a first frame and
  consecutive frames. Each CAN frame is a 16-byte SocketCAN
  ``struct can_frame``: ``can_id`` (bit 31 set for a 29-bit identifier),
  the data length, 3 bytes of padding and 8 data bytes. There is no flow
  control: the bench is the only sender.
* ``uart``: the sync bytes ``EB 90``, the payload length as a uint16, the
  payload, and a CRC-16/CCITT-FALSE over the length and the payload.
  Multi-byte fields are little-endian, the CRC's low byte first.
* ``space_packet``: a CCSDS space packet (CCSDS 133.0-B-2), a telecommand
  with the project's APID and no secondary header. Its data field is the
  payload and a CRC-16/CCITT-FALSE over the whole packet, big-endian,
  as the PUS packet error control.

:class:`BusInterface` wraps a device interface: its inputs port becomes
the variable-length port ``bus_in``, and every other port stays.
"""

from __future__ import annotations

import binascii
import struct
from dataclasses import dataclass

from ..fsw_export.model import layout_hash
from ..schema.firmware import BUS_KINDS

BUS_PORT = "bus_in"
CAN_EFF_FLAG = 0x8000_0000  # bit 31 of can_id: a 29-bit identifier
CAN_RECORD = struct.Struct("<IB3x8s")  # SocketCAN struct can_frame, 16 bytes
CAN_SINGLE_MAX = 7  # [B] payload of an ISO-TP single frame
CAN_FIRST_DATA = 6  # [B] payload in an ISO-TP first frame
CAN_NEXT_DATA = 7  # [B] payload in each consecutive frame
CAN_LENGTH_MAX = 4095  # [B] the 12-bit length of a first frame
UART_SYNC = b"\xeb\x90"
SPACE_PACKET_HEADER = 6  # [B]
SEQUENCE_MODULO = 16384  # a space packet's 14-bit sequence count


class FrameError(ValueError):
    """A frame that is not one of its bus, with the reason."""


@dataclass(frozen=True)
class Bus:
    """One bus: its kind and its address, the CAN identifier or the APID."""

    kind: str
    can_id: int = 0x100
    extended: bool = False  # a 29-bit CAN identifier
    apid: int = 0x100

    def check(self) -> None:
        """:class:`FrameError` when a value is out of its range."""
        if self.kind not in BUS_KINDS:
            raise FrameError(f"bus {self.kind!r} is not one of {', '.join(BUS_KINDS)}")
        limit = 0x1FFF_FFFF if self.extended else 0x7FF
        if not 0 <= self.can_id <= limit:
            raise FrameError(f"a {'29' if self.extended else '11'}-bit CAN identifier is 0 to {limit:#x}")
        if not 0 <= self.apid <= 0x7FE:
            raise FrameError("an APID is 0 to 0x7fe (0x7ff is the idle packet)")


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE: polynomial 0x1021, start 0xFFFF, not reflected."""
    return binascii.crc_hqx(data, 0xFFFF)


def max_frame_size(bus: Bus, payload_size: int) -> int:
    """[B] The bytes of the frame that carries ``payload_size`` bytes."""
    if bus.kind == "uart":
        return len(UART_SYNC) + 2 + payload_size + 2
    if bus.kind == "space_packet":
        return SPACE_PACKET_HEADER + payload_size + 2
    return CAN_RECORD.size * len(_can_chunks(payload_size))


def _can_chunks(size: int) -> list[tuple[int, int]]:
    """(start, length) of the payload in each ISO-TP frame."""
    if size <= CAN_SINGLE_MAX:
        return [(0, size)]
    if size > CAN_LENGTH_MAX:
        raise FrameError(f"ISO-TP carries at most {CAN_LENGTH_MAX} bytes, not {size}")
    chunks = [(0, CAN_FIRST_DATA)]
    start = CAN_FIRST_DATA
    while start < size:
        chunks.append((start, min(CAN_NEXT_DATA, size - start)))
        start += CAN_NEXT_DATA
    return chunks


# ---------------------------------------------------------------- encoding

def encode(bus: Bus, payload: bytes, sequence: int = 0) -> bytes:
    """The frame of ``bus`` that carries ``payload``; ``sequence`` is a
    space packet's count."""
    if bus.kind == "uart":
        if len(payload) > 0xFFFF:
            raise FrameError(f"a UART frame carries at most 65535 bytes, not {len(payload)}")
        body = struct.pack("<H", len(payload)) + payload
        return UART_SYNC + body + struct.pack("<H", crc16(body))
    if bus.kind == "space_packet":
        if len(payload) + 2 > 0x10000:
            raise FrameError(f"a space packet carries at most 65534 bytes, not {len(payload)}")
        header = struct.pack(">HHH", 0x1000 | bus.apid, 0xC000 | sequence % SEQUENCE_MODULO, len(payload) + 1)
        return header + payload + struct.pack(">H", crc16(header + payload))
    return b"".join(_can_frame(bus, payload, k, start, length)
                    for k, (start, length) in enumerate(_can_chunks(len(payload))))


def _can_frame(bus: Bus, payload: bytes, k: int, start: int, length: int) -> bytes:
    if len(payload) <= CAN_SINGLE_MAX:
        data = bytes([len(payload)]) + payload
    elif k == 0:
        data = bytes([0x10 | len(payload) >> 8, len(payload) & 0xFF]) + payload[:CAN_FIRST_DATA]
    else:
        data = bytes([0x20 | k % 16]) + payload[start:start + length]
    can_id = bus.can_id | (CAN_EFF_FLAG if bus.extended else 0)
    return CAN_RECORD.pack(can_id, len(data), data)


# ---------------------------------------------------------------- decoding

def decode(bus: Bus, frame: bytes) -> bytes:
    """The payload of ``frame``; :class:`FrameError` names what is wrong.
    The generated C decoder (:func:`c_source`) follows the same rules."""
    if bus.kind == "uart":
        return _decode_uart(frame)
    if bus.kind == "space_packet":
        return _decode_space_packet(bus, frame)
    return _decode_can(bus, frame)


def _decode_uart(frame: bytes) -> bytes:
    if len(frame) < 6 or frame[:2] != UART_SYNC:
        raise FrameError("no UART sync bytes EB 90")
    (length,) = struct.unpack_from("<H", frame, 2)
    if len(frame) != 6 + length:
        raise FrameError(f"the UART frame says {length} bytes and has {len(frame) - 6}")
    if struct.unpack_from("<H", frame, 4 + length)[0] != crc16(frame[2:4 + length]):
        raise FrameError("the UART frame's CRC is wrong")
    return frame[4:4 + length]


def _decode_space_packet(bus: Bus, frame: bytes) -> bytes:
    if len(frame) < SPACE_PACKET_HEADER + 2:
        raise FrameError("shorter than a space packet header and its CRC")
    first, second, length = struct.unpack_from(">HHH", frame)
    if first >> 11 != 0b00010 or first & 0x7FF != bus.apid:
        raise FrameError(f"not a version 0 telecommand without a secondary header for APID {bus.apid:#x}")
    if second >> 14 != 0b11:
        raise FrameError("not an unsegmented space packet (sequence flags 11)")
    if len(frame) != SPACE_PACKET_HEADER + length + 1:
        raise FrameError(f"the space packet says {length + 1} data bytes and has {len(frame) - SPACE_PACKET_HEADER}")
    if struct.unpack_from(">H", frame, len(frame) - 2)[0] != crc16(frame[:-2]):
        raise FrameError("the space packet's CRC is wrong")
    return frame[SPACE_PACKET_HEADER:-2]


def _decode_can(bus: Bus, frame: bytes) -> bytes:
    if not frame or len(frame) % CAN_RECORD.size:
        raise FrameError(f"CAN frames come in {CAN_RECORD.size}-byte records")
    want = bus.can_id | (CAN_EFF_FLAG if bus.extended else 0)
    records = [(n, d) for can_id, n, d in CAN_RECORD.iter_unpack(frame) if can_id == want]  # others: not ours
    if not records:
        raise FrameError(f"no CAN frame with identifier {bus.can_id:#x}")
    if any(not 1 <= n <= 8 for n, _ in records):
        raise FrameError("a CAN frame has a data length other than 1 to 8")
    data = [d[:n] for n, d in records]
    pci = data[0][0] >> 4
    if pci == 0:
        size = data[0][0] & 0xF
        if not 1 <= size <= CAN_SINGLE_MAX or len(data[0]) < 1 + size or len(data) != 1:
            raise FrameError("a broken ISO-TP single frame")
        return data[0][1:1 + size]
    if pci != 1 or len(data[0]) != 8:
        raise FrameError("the first CAN frame is neither an ISO-TP single nor a first frame")
    return _can_rest(data)


def _can_rest(data: list[bytes]) -> bytes:
    size = (data[0][0] & 0xF) << 8 | data[0][1]
    chunks = _can_chunks(size) if size > CAN_SINGLE_MAX else []
    if not chunks or len(data) != len(chunks):
        raise FrameError(f"an ISO-TP message of {size} bytes in {len(data)} CAN frames")
    out = bytearray(data[0][2:])
    for k, (_, length) in enumerate(chunks[1:], start=1):
        if data[k][0] != 0x20 | k % 16 or len(data[k]) < 1 + length:
            raise FrameError(f"ISO-TP consecutive frame {k} is out of order or short")
        out += data[k][1:1 + length]
    return bytes(out)


# ---------------------------------------------------------------- C

#: The decoder's answers (fil_frames.h).
C_RESULTS = (("OK", 0, "the payload is in `payload`"), ("BAD_HEADER", 1, "no frame of this bus"),
             ("BAD_LENGTH", 2, "a length that does not fit"), ("BAD_CRC", 3, "a wrong CRC"),
             ("BAD_ADDRESS", 4, "no CAN frame with the project's identifier"),
             ("BAD_SEQUENCE", 5, "an ISO-TP consecutive frame out of order"))


def c_header(bus: Bus) -> str:
    """``fil_frames.h``: the decoder of ``bus``."""
    address = {"can": f"#define FIL_FRAME_CAN_ID 0x{bus.can_id | (CAN_EFF_FLAG if bus.extended else 0):08X}u",
               "uart": "#define FIL_FRAME_UART_SYNC 0xEB90u",
               "space_packet": f"#define FIL_FRAME_APID 0x{bus.apid:03X}u"}[bus.kind]
    lines = ["/* fil_frames.h: the decoder of the project's bus frames (slice FIL-43).",
             " * Generated by SpaceMissionStudio; do not edit. */", "#ifndef FIL_FRAMES_H", "#define FIL_FRAMES_H",
             "", "#include <stdint.h>", "", f'#define FIL_FRAME_BUS "{bus.kind}"', address]
    lines += [f"#define FIL_FRAME_{name} {value} /* {text} */" for name, value, text in C_RESULTS]
    lines += ["", "/* The payload of the frame's `length` bytes, at most `capacity` of them: FIL_FRAME_OK and",
              " * the payload's length in `payloadLength`, or the reason it is not a frame of the bus. */",
              "int fil_frame_decode(const uint8_t *frame, uint32_t length, uint8_t *payload, uint32_t capacity,",
              "                     uint32_t *payloadLength);", "", "#endif", ""]
    return "\n".join(lines)


_C_CRC = """static uint16_t filCrc16(const uint8_t *data, uint32_t size)
{
    uint32_t crc = 0xFFFFu, i, bit;
    for (i = 0u; i < size; ++i) {
        crc ^= (uint32_t)data[i] << 8;
        for (bit = 0u; bit < 8u; ++bit) {
            crc = (crc & 0x8000u) != 0u ? ((crc << 1) ^ 0x1021u) : (crc << 1);
            crc &= 0xFFFFu;
        }
    }
    return (uint16_t)crc;
}

"""

_C_UART = """int fil_frame_decode(const uint8_t *frame, uint32_t length, uint8_t *payload, uint32_t capacity,
                     uint32_t *payloadLength)
{
    uint32_t size, i, crc;
    if (length < 6u || frame[0] != 0xEBu || frame[1] != 0x90u) {
        return FIL_FRAME_BAD_HEADER;
    }
    size = (uint32_t)frame[2] | ((uint32_t)frame[3] << 8);
    if (length != 6u + size || size > capacity) {
        return FIL_FRAME_BAD_LENGTH;
    }
    crc = (uint32_t)frame[4u + size] | ((uint32_t)frame[5u + size] << 8);
    if (filCrc16(frame + 2, 2u + size) != crc) {
        return FIL_FRAME_BAD_CRC;
    }
    for (i = 0u; i < size; ++i) {
        payload[i] = frame[4u + i];
    }
    *payloadLength = size;
    return FIL_FRAME_OK;
}
"""

_C_SPACE_PACKET = """static uint32_t filBig16(const uint8_t *bytes)
{
    return ((uint32_t)bytes[0] << 8) | (uint32_t)bytes[1];
}

int fil_frame_decode(const uint8_t *frame, uint32_t length, uint8_t *payload, uint32_t capacity,
                     uint32_t *payloadLength)
{
    uint32_t first, size, i;
    if (length < 8u) {
        return FIL_FRAME_BAD_HEADER;
    }
    first = filBig16(frame);
    if ((first >> 11) != 2u || (first & 0x7FFu) != FIL_FRAME_APID || (filBig16(frame + 2) >> 14) != 3u) {
        return FIL_FRAME_BAD_HEADER;
    }
    if (length != 7u + filBig16(frame + 4) || length - 8u > capacity) {
        return FIL_FRAME_BAD_LENGTH;
    }
    if (filCrc16(frame, length - 2u) != filBig16(frame + length - 2u)) {
        return FIL_FRAME_BAD_CRC;
    }
    size = length - 8u;
    for (i = 0u; i < size; ++i) {
        payload[i] = frame[6u + i];
    }
    *payloadLength = size;
    return FIL_FRAME_OK;
}
"""

_C_CAN = """#define FIL_FRAME_RECORD 16u /* SocketCAN struct can_frame */

static uint32_t filLittle32(const uint8_t *bytes)
{
    return (uint32_t)bytes[0] | ((uint32_t)bytes[1] << 8) | ((uint32_t)bytes[2] << 16) | ((uint32_t)bytes[3] << 24);
}

/* The first ISO-TP frame: its message size and where its payload starts, or 0 when it is neither kind. */
static uint32_t filFirst(const uint8_t *data, uint32_t n, uint32_t *size)
{
    if ((data[0] >> 4) == 0u) {
        *size = data[0] & 0xFu;
        return *size >= 1u && *size <= 7u && n >= 1u + *size ? 1u : 0u;
    }
    if ((data[0] >> 4) == 1u && n == 8u) {
        *size = ((uint32_t)(data[0] & 0xFu) << 8) | (uint32_t)data[1];
        return *size > 7u ? 2u : 0u;
    }
    return 0u;
}

int fil_frame_decode(const uint8_t *frame, uint32_t length, uint8_t *payload, uint32_t capacity,
                     uint32_t *payloadLength)
{
    uint32_t at, k = 0u, size = 0u, got = 0u;
    if (length == 0u || length % FIL_FRAME_RECORD != 0u) {
        return FIL_FRAME_BAD_LENGTH;
    }
    for (at = 0u; at < length; at += FIL_FRAME_RECORD) {
        const uint8_t *data = frame + at + 8u;
        uint32_t n = frame[at + 4u], start = 1u, take, i;
        if (filLittle32(frame + at) != FIL_FRAME_CAN_ID) {
            continue; /* another node's frame */
        }
        if (n < 1u || n > 8u) {
            return FIL_FRAME_BAD_HEADER;
        }
        if (k == 0u) {
            start = filFirst(data, n, &size);
            if (start == 0u) {
                return FIL_FRAME_BAD_HEADER;
            }
            if (size > capacity) {
                return FIL_FRAME_BAD_LENGTH;
            }
        } else if (got >= size || data[0] != (0x20u | (k & 0xFu))) {
            return FIL_FRAME_BAD_SEQUENCE;
        }
        take = size - got < 8u - start ? size - got : 8u - start;
        if (n < start + take) {
            return FIL_FRAME_BAD_LENGTH;
        }
        for (i = 0u; i < take; ++i) {
            payload[got + i] = data[start + i];
        }
        got += take;
        ++k;
    }
    if (k == 0u) {
        return FIL_FRAME_BAD_ADDRESS;
    }
    if (got != size) {
        return FIL_FRAME_BAD_LENGTH;
    }
    *payloadLength = size;
    return FIL_FRAME_OK;
}
"""


def c_source(bus: Bus) -> str:
    """``fil_frames.c``: :func:`decode` in C, for ``bus`` only."""
    head = ("/* fil_frames.c: the decoder of the project's " + bus.kind.replace("_", " ") + " frames (slice FIL-43).\n"
            " * Generated by SpaceMissionStudio; do not edit. */\n#include <stdint.h>\n\n#include \"fil_frames.h\"\n\n")
    body = {"uart": _C_CRC + _C_UART, "space_packet": _C_CRC + _C_SPACE_PACKET, "can": _C_CAN}[bus.kind]
    return head + body


# ---------------------------------------------------------------- the port

class BusInterface:
    """A device interface whose inputs arrive as bus frames: the inputs
    port becomes the variable-length port ``bus_in``. Everything else is
    the wrapped interface's."""

    def __init__(self, interface, bus: Bus):
        bus.check()
        self.base = interface
        self.bus = bus
        self.inputs_size = interface.size("inputs")
        self.frame_size = max_frame_size(bus, self.inputs_size)  # [B] the port's largest payload
        self._sequence = 0

    def __getattr__(self, name):
        if name.startswith("__") or name == "base":  # copy and pickle look these up before __init__ ran
            raise AttributeError(name)
        return getattr(self.base, name)

    def port_layout(self) -> dict:
        """The ``bus_in`` port's bytes as the glue keeps them: a length and
        the frame."""
        return {"itemsize": 4 + self.frame_size,
                "fields": [{"name": "length", "offset": 0, "shape": [], "kind": "<u4"},
                           {"name": "bytes", "offset": 4, "shape": [self.frame_size], "kind": "|u1"}]}

    def port_message_type(self) -> str:
        return f"fil.{self.base.kind}.v{self.base.version}.BusIn"

    def port_hash(self) -> str:
        return layout_hash(self.port_message_type(), {"bus": self.bus.kind, **self.port_layout()})

    def port_groups(self) -> dict[str, list[str]]:
        groups = self.base.port_groups()
        return dict(groups, inputs=[BUS_PORT if g == "inputs" else g for g in groups["inputs"]])

    def port_specs(self) -> dict[str, list]:
        from ..sil.contract import PortSpec

        specs = self.base.port_specs()
        specs["inputs"] = [PortSpec(BUS_PORT, self.port_message_type(), self.frame_size, self.port_hash(),
                                    variable=True) if p.name == "inputs" else p for p in specs["inputs"]]
        return specs

    def pack(self, group: str, values: dict) -> bytes:
        """``bus_in``: the inputs in one frame of the bus; any other group
        as the wrapped interface packs it."""
        if group != BUS_PORT:
            return self.base.pack(group, values)
        frame = encode(self.bus, self.base.pack("inputs", values), self._sequence)
        self._sequence = (self._sequence + 1) % SEQUENCE_MODULO
        return frame


def project_interface(project, interface):
    """``interface`` as ``project`` runs it: wrapped in a
    :class:`BusInterface` when the project names a bus."""
    config = getattr(project, "bus", None)
    if config is None:
        return interface
    return BusInterface(interface, Bus(config.kind, config.can_id, config.extended, config.apid))


__all__ = ["BUS_KINDS", "BUS_PORT", "Bus", "BusInterface", "FrameError", "c_header", "c_source", "crc16", "decode",
           "encode", "max_frame_size", "project_interface"]
