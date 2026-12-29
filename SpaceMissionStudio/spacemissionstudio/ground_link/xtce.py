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

"""``ground_link.xtce.xml``: the packets of a run's ground link
(:mod:`.description`) in XTCE 1.2, for any ground tool that reads it."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from ..fsw_export.packets import SCALARS
from ..fsw_export.xtce import PRIMARY_HEADER, XtceDocument, clean_text
from .model import VERSION, Description, Limits, Value

FILE_NAME = "ground_link.xtce.xml"
_SORTS = {"float": "float", "signed": "int", "unsigned": "uint"}


def xtce(description: Description) -> str:
    """The file's text."""
    name = re.sub(r"[^A-Za-z0-9_-]", "_", description.spacecraft) or "spacecraft"
    document = XtceDocument(name, clean_text(
        f"Ground link of {description.spacecraft}, layout {VERSION}, description {description.identifier:08X}"))
    _header(document)
    for packet in description.packets:
        written = f"{packet.name}__written"
        document.parameter(written, document.type_of("uint", 8), "1 once the simulation has written the values")
        names = [written]
        for value in packet.values:
            names.append(packet.parameter(value))
            document.parameter(names[-1], _type_of(document, packet.parameter(value), value), _text_of(value))
        container = document.container(packet.name, names, shortDescription=clean_text(packet.text))
        base = ET.SubElement(container, "BaseContainer", {"containerRef": "CCSDSPacket"})
        ET.SubElement(ET.SubElement(base, "RestrictionCriteria"), "Comparison",
                      {"parameterRef": "CCSDS_APID", "value": str(packet.apid)})
    return document.text()


def _header(document: XtceDocument) -> None:
    """The start of every packet: the primary header, the time as a CCSDS
    unsegmented time code with its preamble, and the simulation time."""
    for name, bits in PRIMARY_HEADER:
        document.parameter(name, document.type_of("uint", bits))
    time = ET.SubElement(document.types, "AbsoluteTimeParameterType", {"name": "time_code"})
    encoding = ET.SubElement(time, "Encoding", {"units": "seconds", "scale": repr(2.0**-24)})
    ET.SubElement(encoding, "IntegerDataEncoding", {"sizeInBits": "56", "encoding": "unsigned"})
    ET.SubElement(ET.SubElement(time, "ReferenceTime"), "Epoch").text = "TAI"
    document.parameter("TIME_CODE_PREAMBLE", document.type_of("uint", 8),
                       "31: seconds of TAI from 1958 in 4 bytes and their fraction in 3")
    document.parameter("PACKET_TIME", "time_code", "Time of the packet in the simulated mission")
    document.parameter("SIMULATION_TIME", document.type_of("uint", 64, "ns"), "Simulation time since the scenario's start")
    document.container("CCSDSPacket", [*(name for name, _ in PRIMARY_HEADER), "TIME_CODE_PREAMBLE", "PACKET_TIME",
                                       "SIMULATION_TIME"], abstract="true",
                       shortDescription="CCSDS primary header, the time and the simulation time")


def _type_of(document: XtceDocument, name: str, value: Value) -> str:
    """The value's type; one with limits or meanings has a type of its own."""
    if value.is_text:
        return document.text_type(value.octets)
    _, bits, sort = SCALARS[value.kind]
    if value.meanings:
        return document.enumeration(f"{name}_type", bits, value.meanings)
    if value.limits is None:
        return document.type_of(_SORTS[sort], bits, value.unit)
    own = document.new_type(f"{name}_type", _SORTS[sort], bits, value.unit)
    ranges = ET.SubElement(ET.SubElement(own, "DefaultAlarm"), "StaticAlarmRanges")
    for tag, bounds in (("WarningRange", value.limits.warning), ("CriticalRange", value.limits.critical)):
        attributes = {f"{side}{'Inclusive' if value.limits.inclusive else 'Exclusive'}": repr(bound)
                      for side, bound in zip(("min", "max"), bounds) if bound is not None}
        if attributes:
            ET.SubElement(ranges, tag, attributes)
    return f"{name}_type"


def _text_of(value: Value) -> str:
    return f"{value.text}. {_limit_text(value.limits)}" if value.limits is not None else value.text


def _limit_text(limits: Limits) -> str:
    return f"Limit: {limits.source}"
