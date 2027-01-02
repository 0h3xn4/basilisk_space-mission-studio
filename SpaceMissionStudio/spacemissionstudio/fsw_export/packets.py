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

"""The messages of a flight software's boundary as CCSDS space packets
(133.0-B): one packet per port. The export's ``icd.xtce.xml`` describes
these packets to ground tools (:mod:`.machine_icd`).

A packet is the 6-byte primary header (telemetry, no segmentation), the
simulation time as a big-endian unsigned 64-bit count of nanoseconds (the
secondary header), one byte that is 1 once the port has been written, and
then every scalar of the payload in the order of :func:`.model.leaves`,
big-endian and without padding. The application process identifier is
:data:`FIRST_APID` plus the port's index over the inputs, the outputs and
the telemetry. The sensors that a program of the user's reads come after
them, so the identifiers of the others stay as they are.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass

from .model import FswCapture, Port, leaves

FIRST_APID = 0x100
PRIMARY_HEADER = struct.Struct(">HHH")
SECONDARY_HEADER = struct.Struct(">QB")  # [ns], written
#: ``numpy kind -> (struct code, size [bit], "float" | "signed" | "unsigned")``.
SCALARS = {"<f8": ("d", 64, "float"), "<f4": ("f", 32, "float"), "|i1": ("b", 8, "signed"), "|u1": ("B", 8, "unsigned"),
           "<i2": ("h", 16, "signed"), "<u2": ("H", 16, "unsigned"), "<i4": ("i", 32, "signed"),
           "<u4": ("I", 32, "unsigned"), "<i8": ("q", 64, "signed"), "<u8": ("Q", 64, "unsigned")}


def flat_name(name: str) -> str:
    """A leaf's name as an identifier: ``a[1].b`` -> ``a_1_b``."""
    return re.sub(r"\W+", "_", name).strip("_")


@dataclass(frozen=True)
class PacketField:
    name: str  # as model.leaves gives it, e.g. "sigma_BN"
    kind: str  # e.g. "<f8"
    count: int
    offset: int  # in the C payload [byte]

    @property
    def top_level(self) -> str:
        """The payload's field it belongs to: ``a[1].b`` -> ``a``."""
        return re.split(r"[\[.]", self.name, maxsplit=1)[0]

    @property
    def parameters(self) -> list[str]:
        """One identifier per scalar: ``sigma_BN_0`` ..., or the field's own."""
        base = flat_name(self.name)
        return [base] if self.count == 1 else [f"{base}_{i}" for i in range(self.count)]


@dataclass(frozen=True)
class Packet:
    apid: int
    group: str  # "inputs", "outputs" or "telemetry"
    port: Port
    fields: tuple[PacketField, ...]

    @property
    def data_size(self) -> int:
        """Bytes after the primary header."""
        return SECONDARY_HEADER.size + sum(f.count * SCALARS[f.kind][1] // 8 for f in self.fields)

    def encode(self, time_ns: int, payload: bytes | None, count: int) -> bytes:
        """The packet of ``payload`` (the C struct's bytes; None: not
        written, all zeros), ``count`` packets of this port after the first."""
        out = [PRIMARY_HEADER.pack(0x0800 | self.apid, 0xC000 | count & 0x3FFF, self.data_size - 1),
               SECONDARY_HEADER.pack(time_ns, payload is not None)]
        for f in self.fields:
            code, bits, _ = SCALARS[f.kind]
            out.append(bytes(f.count * bits // 8) if payload is None else
                       struct.pack(f">{f.count}{code}", *struct.unpack_from(f"<{f.count}{code}", payload, f.offset)))
        return b"".join(out)


def packets(cap: FswCapture) -> list[Packet]:
    """One packet per port of ``cap``: its inputs, outputs and telemetry, in
    that order."""
    ports = [(group, port) for group in ("inputs", "outputs", "telemetry") for port in getattr(cap, group)]
    sensors = {port.name for port in cap.sensors}
    numbered = sorted(ports, key=lambda one: one[1].name in sensors)
    apids = {port.name: FIRST_APID + k for k, (_group, port) in enumerate(numbered)}
    return [Packet(apids[port.name], group, port,
                   tuple(PacketField(name, kind, count, offset) for offset, count, kind, name in
                         leaves(cap.message_types[port.message_type].layout))) for group, port in ports]
