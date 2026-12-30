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

"""An independent reader and the XTCE file of the ground link:
``space_packet_parser`` (LASP, BSD licence) checks the file of every template
against the XTCE 1.2 schema, and reads each packet with the file alone.

It is a tool of this test only, in no package. The workflow
"SpaceMissionStudio C++" installs it and sets SMS_SECOND_READER, so a missing
reader fails there."""

from __future__ import annotations

import ctypes
import os
import struct
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / "tests"))

from ground_link_packets import encode  # noqa: E402 -- the folder is on the path only now

from spacemissionstudio.cfs.describe import describe  # noqa: E402
from spacemissionstudio.cfs.xtce import xtce as cfs_xtce  # noqa: E402
from spacemissionstudio.fsw_export.packets import SCALARS  # noqa: E402
from spacemissionstudio.ground_link.description import Place, description_of  # noqa: E402
from spacemissionstudio.ground_link.xtce import xtce  # noqa: E402
from spacemissionstudio.schema import load_scenario  # noqa: E402

if not os.environ.get("SMS_SECOND_READER"):
    pytest.importorskip("space_packet_parser")
import space_packet_parser as spp  # noqa: E402
from space_packet_parser.xtce import validation  # noqa: E402

_TEMPLATES = sorted((_ROOT / "spacemissionstudio" / "scenarios" / "templates").glob("*.json"))
_TAI_NS = 2_177_452_837_123_456_789  # [ns]


@pytest.mark.parametrize("path", _TEMPLATES, ids=lambda path: path.name[:2])
def test_an_independent_reader_reads_every_packet(path, tmp_path):
    scenario = load_scenario(path)
    for spacecraft in scenario.spacecraft[:3]:  # a constellation repeats them
        description = description_of(scenario, spacecraft.name, model_base_dir=str(path.parent))
        file = tmp_path / "ground_link.xtce.xml"
        file.write_text(xtce(description), encoding="utf-8")
        checked = validation.validate_xtce(file, level="schema", allow_schema_download=False, print_results=False,
                                           raise_on_error=False)
        assert checked.valid, checked.errors[:3]
        definition = spp.load_xtce(file)
        for packet in description.packets:
            memory, header, wanted = _memory(packet)
            places = [Place(ctypes.addressof(memory) + 8 * k, ctypes.addressof(header)) for k in range(len(wanted))]
            read = definition.parse_bytes(encode(packet, places, 1234, _TAI_NS, 5))
            assert [read[packet.parameter(value)] for value in packet.values] == wanted, packet.name


def test_an_independent_reader_reads_the_messages_for_cfs(tmp_path):
    """``sms_cfs.xtce.xml`` of template 07: little-endian numbers after the header of cFS."""
    software = describe(load_scenario(next(path for path in _TEMPLATES if path.name.startswith("07"))), None, None)
    file = tmp_path / "sms_cfs.xtce.xml"
    file.write_text(cfs_xtce(software), encoding="utf-8")
    checked = validation.validate_xtce(file, level="schema", allow_schema_download=False, print_results=False, raise_on_error=False)
    assert checked.valid, checked.errors[:3]
    definition = spp.load_xtce(file)
    for port in software.ports:
        data, wanted = bytearray(port.octets), {}
        for each in port.fields:
            code, bits, encoding = SCALARS[each.field.kind]
            for k, name in enumerate(each.field.parameters):
                number = (len(wanted) + 1.5) * (-1) ** k if encoding == "float" else len(wanted) % 100 + 1
                struct.pack_into("<" + code, data, each.field.offset + k * bits // 8, number)
                wanted[f"{port.name}__{name}"] = number
        read = definition.parse_bytes(struct.pack(">HHHIHI", port.id, 0xC007, len(data) + 9, 1577923237, 0x8000, 0) + data,
                                      root_container_name="cFSTelemetry")
        assert {name: read[name] for name in wanted} == wanted, port.name
        assert (read["CFS_SECONDS"], read["CFS_SUBSECONDS"], read["CCSDS_SEQUENCE_COUNT"]) == (1577923237, 0x8000, 7)
    text = struct.pack(">HHHIHI", 0x0A02, 0xC000, 121, 0, 0, 0) + struct.pack("<2I104s", 3, 2, b"NOOP: accepted")
    assert definition.parse_bytes(text, root_container_name="cFSTelemetry")["SMS_EVENT__text"] == "NOOP: accepted"


def _memory(packet):
    """A different number for each value, in memory of the test."""
    memory, header, wanted = ctypes.create_string_buffer(8 * len(packet.values) + 512), (ctypes.c_int64 * 2)(0, 1), []
    for k, value in enumerate(packet.values):
        if value.is_text:  # the last value of its packet, so it has the room after it
            struct.pack_into(f"{value.octets}s", memory, 8 * k, "Größe: 1 µm".encode())
            wanted.append("Größe: 1 µm")
            continue
        code, bits, encoding = SCALARS[value.kind]
        number = (k + 1.5) * (-1) ** k if encoding == "float" else -(k % 100) - 1 if encoding == "signed" else k % 200 + 1
        number = k % len(value.meanings) if value.meanings else number
        struct.pack_into("<" + code, memory, 8 * k, number)
        assert bits <= 64
        wanted.append(value.meanings[number] if value.meanings else number)
    return memory, header, wanted
