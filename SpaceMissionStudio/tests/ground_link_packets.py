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

"""For the tests of the ground link: packets made from a run's memory by the
description (what the link in C++ must send), and a reader that knows only
the XTCE file."""

from __future__ import annotations

import ctypes
import struct
import xml.etree.ElementTree as ET

_XTCE = "{http://www.omg.org/spec/XTCE/20180204}"


def encode(packet, places, time_ns: int, tai_ns: int, count: int = 0) -> bytes:
    """``packet`` of layout 2 at ``time_ns`` of the simulation, which is
    ``tai_ns`` of TAI since 1958, from the memory of the run."""
    written = all(ctypes.c_int64.from_address(place.header + 8).value for place in places)  # MsgHeader.isWritten
    seconds, rest = divmod(tai_ns, 10**9)
    time_code = (seconds << 24) + (rest * 2**24 + 5 * 10**8) // 10**9  # rounded to the nearest 2^-24 s
    data = b"\x1f" + time_code.to_bytes(7, "big") + struct.pack(">QB", time_ns, written)
    for value, place in zip(packet.values, places, strict=True):
        raw = ctypes.string_at(place.address, value.octets) if written else bytes(value.octets)
        data += raw if value.is_text else raw[::-1]
    return struct.pack(">HHH", 0x0800 | packet.apid, 0xC000 | count & 0x3FFF, len(data) - 1) + data


class Reader:
    """Reads packets by an XTCE file alone."""

    def __init__(self, text: str):
        root = ET.fromstring(text)  # noqa: S314 -- the app's own file
        self.types = {element.get("name"): element for kind in ("Integer", "Float", "AbsoluteTime", "Enumerated", "String")
                      for element in root.iter(f"{_XTCE}{kind}ParameterType")}
        self.type_of = {p.get("name"): self.types[p.get("parameterTypeRef")] for p in root.iter(f"{_XTCE}Parameter")}
        self.containers = {c.get("name"): c for c in root.iter(f"{_XTCE}SequenceContainer")}

    def read(self, data: bytes) -> dict:
        """The container's name and every parameter."""
        found, at = self._entries(self.containers["CCSDSPacket"], data, 0)
        fits = [name for name, container in self.containers.items()
                if (rule := container.find(f".//{_XTCE}Comparison")) is not None
                and int(rule.get("value")) == found["CCSDS_APID"]]
        assert len(fits) == 1
        more, at = self._entries(self.containers[fits[0]], data, at)
        assert at == 8 * len(data) and found["CCSDS_DATA_LENGTH"] == len(data) - 7
        return {"container": fits[0], **found, **more}

    def _entries(self, container, data: bytes, at: int) -> tuple[dict, int]:
        found = {}
        for entry in container.iter(f"{_XTCE}ParameterRefEntry"):
            name = entry.get("parameterRef")
            assert name not in found
            element = self.type_of[name]
            encoding = next(e for e in element.iter() if e.tag.endswith("DataEncoding"))
            fixed = encoding.findtext(f".//{_XTCE}FixedValue")  # of a text
            size = int(fixed or encoding.get("sizeInBits"))
            raw = (int.from_bytes(data, "big") >> (8 * len(data) - at - size)) & ((1 << size) - 1)
            at += size
            if fixed:
                found[name] = raw.to_bytes(size // 8, "big").split(b"\0")[0].decode(encoding.get("encoding"))
            elif encoding.tag == f"{_XTCE}FloatDataEncoding":
                found[name] = struct.unpack({32: ">f", 64: ">d"}[size], raw.to_bytes(size // 8, "big"))[0]
            elif encoding.get("encoding") == "twosComplement" and raw >> (size - 1):
                found[name] = raw - (1 << size)
            else:
                found[name] = raw
            if element.tag == f"{_XTCE}EnumeratedParameterType":
                labels = {int(e.get("value")): e.get("label") for e in element.iter(f"{_XTCE}Enumeration")}
                found[name] = labels[raw]
            if element.tag == f"{_XTCE}AbsoluteTimeParameterType":
                assert element.findtext(f".//{_XTCE}Epoch") == "TAI"
                found[name] *= float(element.find(f"{_XTCE}Encoding").get("scale"))  # [s]
        return found, at
