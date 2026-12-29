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
import sys
import xml.etree.ElementTree as ET

from ..fsw_export.packets import SCALARS
from ..fsw_export.xtce import PRIMARY_HEADER, XtceDocument, clean_text
from .commands import ANSWER_APID, COMMAND_APID, REASONS
from .model import VERSION, Argument, CommandType, Description, Limits, Packet, Value

FILE_NAME = "ground_link.xtce.xml"
_COMMAND_PACKET = "CCSDS_COMMAND"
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
        if packet.apid == ANSWER_APID:
            for command in description.commands:
                _answers_to(document, packet, command)
    if description.commands:
        _commands(document, description)
    return document.text()


def _answers_to(document: XtceDocument, packet: Packet, command: CommandType) -> None:
    """The answer to one command, accepted and refused: what a ground tool waits for after it sent the command."""
    for name, comparison in ((f"{command.name}_ACCEPTED", "=="), (f"{command.name}_REFUSED", "!=")):
        container = document.container(name, [])
        base = ET.SubElement(container, "BaseContainer", {"containerRef": packet.name})
        rules = ET.SubElement(ET.SubElement(base, "RestrictionCriteria"), "ComparisonList")
        ET.SubElement(rules, "Comparison", {"parameterRef": f"{packet.name}__command", "value": command.name})
        ET.SubElement(rules, "Comparison", {"parameterRef": f"{packet.name}__refused_because",
                                            "comparisonOperator": comparison, "value": REASONS[0]})


def _commands(document: XtceDocument, description: Description) -> None:
    """``CommandMetaData``: the abstract command has the packet's
    identification and sequence, each command its length, the identifier of
    the description, its code and its arguments."""
    part, types = ET.SubElement(document.root, "CommandMetaData"), ET.Element("ArgumentTypeSet")
    if any(command.arguments for command in description.commands):  # XTCE allows no empty set
        part.append(types)
    listed = ET.SubElement(part, "MetaCommandSet")
    base = ET.SubElement(listed, "MetaCommand", {"name": _COMMAND_PACKET, "abstract": "true"})
    entries = ET.SubElement(ET.SubElement(base, "CommandContainer", {"name": _COMMAND_PACKET}), "EntryList")
    _fixed(entries, "PACKET_ID", 0x1000 | COMMAND_APID, 2)
    _fixed(entries, "SEQUENCE", 0xC000, 2)
    for code, command in enumerate(description.commands, start=1):
        element = ET.SubElement(listed, "MetaCommand", {"name": command.name, "shortDescription": clean_text(command.text)})
        ET.SubElement(element, "BaseMetaCommand", {"metaCommandRef": _COMMAND_PACKET})
        if command.arguments:
            arguments = ET.SubElement(element, "ArgumentList")
            for argument in command.arguments:
                ET.SubElement(arguments, "Argument", {
                    "name": argument.name, "argumentTypeRef": _argument_type(types, command, argument),
                    "shortDescription": clean_text(argument.text)})
        container = ET.SubElement(element, "CommandContainer", {"name": command.name})
        entries = ET.SubElement(container, "EntryList")
        # The octets after the primary header, less one: identifier, code, arguments.
        _fixed(entries, "LENGTH", 5 + sum(argument.octets for argument in command.arguments), 2)
        _fixed(entries, "DESCRIPTION", description.identifier, 4)
        _fixed(entries, "CODE", code, 2)
        for argument in command.arguments:
            ET.SubElement(entries, "ArgumentRefEntry", {"argumentRef": argument.name})
        ET.SubElement(container, "BaseContainer", {"containerRef": _COMMAND_PACKET})
        accepted = ET.SubElement(ET.SubElement(element, "VerifierSet"), "AcceptedVerifier")
        ET.SubElement(accepted, "ContainerRef", {"containerRef": f"{command.name}_ACCEPTED"})
        ET.SubElement(accepted, "CheckWindow", {"timeToStopChecking": "PT10S",
                                                "timeWindowIsRelativeTo": "timeLastVerifierPassed"})


def _fixed(entries: ET.Element, name: str, number: int, octets: int) -> None:
    ET.SubElement(entries, "FixedValueEntry", {"name": name, "binaryValue": f"{number:0{2 * octets}X}",
                                               "sizeInBits": str(8 * octets)})


def _argument_type(types: ET.Element, command: CommandType, argument: Argument) -> str:
    """The type of one argument, which it has for itself."""
    name = f"{command.name}_{argument.name}"
    if argument.choices:
        element = ET.SubElement(types, "EnumeratedArgumentType", {"name": name})
        ET.SubElement(element, "UnitSet")
        ET.SubElement(element, "IntegerDataEncoding", {"sizeInBits": "8", "encoding": "unsigned"})
        listed = ET.SubElement(element, "EnumerationList")
        for number, choice in enumerate(argument.choices):
            ET.SubElement(listed, "Enumeration", {"value": str(number), "label": choice})
        return name
    element = ET.SubElement(types, "FloatArgumentType", {"name": name, "sizeInBits": "64"})
    units = ET.SubElement(element, "UnitSet")
    if argument.unit:
        ET.SubElement(units, "Unit").text = clean_text(argument.unit)
    ET.SubElement(element, "FloatDataEncoding", {"sizeInBits": "64", "encoding": "IEEE754_1985"})
    ranges = {side: repr(bound) for side, bound, open_end in (
        ("minInclusive", argument.lowest, -sys.float_info.max), ("maxInclusive", argument.highest, sys.float_info.max))
        if bound != open_end}
    if ranges:
        ET.SubElement(ET.SubElement(element, "ValidRangeSet"), "ValidRange", ranges)
    return name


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
