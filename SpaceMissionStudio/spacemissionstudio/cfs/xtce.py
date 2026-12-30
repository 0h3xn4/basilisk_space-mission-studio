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

"""``sms_cfs.xtce.xml``: the messages of a run to cFS in XTCE 1.2, for a
ground tool that gets a copy of them. The commands are in ``commands.csv``:
XTCE has no name for the checksum of a cFS command."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from ..fsw_export.packets import SCALARS
from ..fsw_export.xtce import PRIMARY_HEADER, XtceDocument, clean_text
from . import messages
from .flight_software import FlightSoftware

FILE_NAME = "sms_cfs.xtce.xml"
_SORTS = {"float": "float", "signed": "int", "unsigned": "uint"}


def xtce(software: FlightSoftware) -> str:
    """The file's text. The numbers after the header are little-endian, as in the processor of the run."""
    name = re.sub(r"[^A-Za-z0-9_-]", "_", software.spacecraft) or "spacecraft"
    document = XtceDocument(name, clean_text(f"{software.spacecraft} on the Software Bus of cFS"))
    for field, bits in PRIMARY_HEADER:
        document.parameter(field, document.type_of("uint", bits))
    document.parameter("CFS_SECONDS", document.type_of("uint", 32, "s"), "Time of cFS, whole seconds since the epoch of the mission")
    document.parameter("CFS_SUBSECONDS", document.type_of("uint", 16), "Time of cFS, 1/65536 s")
    document.parameter("CFS_SPARE", document.type_of("uint", 32), "0")
    document.container("cFSTelemetry", [*(field for field, _ in PRIMARY_HEADER), "CFS_SECONDS", "CFS_SUBSECONDS", "CFS_SPARE"],
                       abstract="true", shortDescription="CCSDS primary header, the time of cFS, 4 octets without a meaning")
    for number, title, text, fields in messages.LINK_MESSAGES:
        names = []
        for field, kind, count, meaning in fields:
            names.append(f"{title}__{field}")
            document.parameter(names[-1], document.text_type(count) if kind == "text" else _type(document, kind, None), meaning)
        _container(document, title, software.telemetry_base + number, text, names)
    for port in software.ports:
        names, end = [], 0
        for each in port.fields:
            octets = SCALARS[each.field.kind][1] // 8
            names += _gap(document, port.name, end, each.field.offset)
            for parameter in each.field.parameters:
                names.append(f"{port.name}__{parameter}")
                document.parameter(names[-1], _type(document, each.field.kind, each.unit), each.description)
            end = each.field.offset + each.field.count * octets
        names += _gap(document, port.name, end, port.octets)
        _container(document, port.name, port.id, f"{port.message_type}, {port.direction}", names)
    return document.text()


def _type(document: XtceDocument, kind: str, unit: str | None) -> str:
    _, bits, sort = SCALARS[kind]
    return document.type_of(_SORTS[sort], bits, unit or None, little=True)


def _gap(document: XtceDocument, port: str, start: int, end: int) -> list[str]:
    """The octets that the C structure has between two fields."""
    names = [f"{port}__gap_{octet}" for octet in range(start, end)]
    for name in names:
        document.parameter(name, document.type_of("uint", 8), "No meaning")
    return names


def _container(document: XtceDocument, name: str, message_id: int, text: str, parameters: list[str]) -> None:
    container = document.container(name, parameters, shortDescription=clean_text(f"0x{message_id:04X}: {text}"))
    base = ET.SubElement(container, "BaseContainer", {"containerRef": "cFSTelemetry"})
    ET.SubElement(ET.SubElement(base, "RestrictionCriteria"), "Comparison",
                  {"parameterRef": "CCSDS_APID", "value": str(message_id & 0x07FF)})
