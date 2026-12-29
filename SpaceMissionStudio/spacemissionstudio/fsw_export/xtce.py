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

"""A file of XTCE 1.2 (the OMG's and CCSDS's XML Telemetric and Command
Exchange) as it is built: the part that the flight software export
(:mod:`.machine_icd`) and the ground link (``ground_link.xtce``) share."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

XTCE_NAMESPACE = "http://www.omg.org/spec/XTCE/20180204"
# XML 1.0 has no place for these, not even escaped.
_NOT_IN_XML = re.compile(r"[^\t\n\r -\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")

#: The CCSDS primary header: each field with its size [bit].
PRIMARY_HEADER = (("CCSDS_VERSION", 3), ("CCSDS_TYPE", 1), ("CCSDS_SECONDARY_HEADER_FLAG", 1), ("CCSDS_APID", 11),
                  ("CCSDS_SEQUENCE_FLAGS", 2), ("CCSDS_SEQUENCE_COUNT", 14), ("CCSDS_DATA_LENGTH", 16))


def clean_text(value) -> str:
    """``value`` on one line, with only characters that XML can hold."""
    return " ".join(_NOT_IN_XML.sub("?", str(value)).split())


class XtceDocument:
    """Collects the parameter types, parameters and containers of one file."""

    def __init__(self, name: str, description: str):
        self.root = ET.Element("SpaceSystem", {
            "xmlns": XTCE_NAMESPACE, "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
            "xsi:schemaLocation": f"{XTCE_NAMESPACE} https://www.omg.org/spec/XTCE/20180204/SpaceSystem.xsd",
            "name": name, "shortDescription": description})
        telemetry = ET.SubElement(self.root, "TelemetryMetaData")
        self.types = ET.SubElement(telemetry, "ParameterTypeSet")
        self.parameters = ET.SubElement(telemetry, "ParameterSet")
        self.containers = ET.SubElement(telemetry, "ContainerSet")
        self._type_names: dict[tuple, str] = {}

    def type_of(self, sort: str, bits: int, unit: str | None = None, little: bool = False) -> str:
        """The name of the parameter type of this encoding (``sort``: "float",
        "int" or "uint"; ``little``: its lowest octet is the first) and unit."""
        little = little and bits > 8
        key = (sort, bits, unit or "", little)
        if key in self._type_names:
            return self._type_names[key]
        name = f"{sort}{bits}" + ("le" if little else "") + (f"_unit{len(self._type_names)}" if unit else "")
        self.new_type(name, sort, bits, unit, little)
        self._type_names[key] = name
        return name

    def new_type(self, name: str, sort: str, bits: int, unit: str | None = None, little: bool = False) -> ET.Element:
        """A parameter type called ``name``."""
        tag = "FloatParameterType" if sort == "float" else "IntegerParameterType"
        attributes = {"name": name, "sizeInBits": str(bits)}
        if sort != "float":
            attributes["signed"] = "true" if sort == "int" else "false"
        element = ET.SubElement(self.types, tag, attributes)
        units = ET.SubElement(element, "UnitSet")
        if unit:
            ET.SubElement(units, "Unit").text = clean_text(unit)
        order = {"byteOrder": "leastSignificantByteFirst"} if little else {}
        if sort == "float":
            ET.SubElement(element, "FloatDataEncoding", {"sizeInBits": str(bits), "encoding": "IEEE754_1985", **order})
        else:
            ET.SubElement(element, "IntegerDataEncoding", {
                "sizeInBits": str(bits), "encoding": "twosComplement" if sort == "int" else "unsigned", **order})
        return element

    def text_type(self, octets: int) -> str:
        """The name of the type of a UTF-8 text in ``octets`` bytes, which
        ends at the first byte that is 0."""
        name = f"text{octets}"
        if name not in self._type_names.values():
            self._type_names[(name,)] = name
            element = ET.SubElement(self.types, "StringParameterType", {"name": name})
            ET.SubElement(element, "UnitSet")
            size = ET.SubElement(ET.SubElement(element, "StringDataEncoding", {"encoding": "UTF-8"}), "SizeInBits")
            ET.SubElement(ET.SubElement(size, "Fixed"), "FixedValue").text = str(8 * octets)
            ET.SubElement(size, "TerminationChar").text = "00"
        return name

    def enumeration(self, name: str, bits: int, labels: tuple[str, ...]) -> str:
        """A type called ``name`` that shows the numbers 0, 1, ... as ``labels``."""
        element = ET.SubElement(self.types, "EnumeratedParameterType", {"name": name})
        ET.SubElement(element, "UnitSet")
        ET.SubElement(element, "IntegerDataEncoding", {"sizeInBits": str(bits), "encoding": "unsigned"})
        listed = ET.SubElement(element, "EnumerationList")
        for number, label in enumerate(labels):
            ET.SubElement(listed, "Enumeration", {"value": str(number), "label": label})
        return name

    def parameter(self, name: str, type_name: str, description: str | None = None) -> None:
        attributes = {"name": name, "parameterTypeRef": type_name}
        if description:
            attributes["shortDescription"] = clean_text(description)
        ET.SubElement(self.parameters, "Parameter", attributes)

    def container(self, name: str, parameters: list[str], **attributes: str) -> ET.Element:
        element = ET.SubElement(self.containers, "SequenceContainer", {"name": name, **attributes})
        entries = ET.SubElement(element, "EntryList")
        for parameter in parameters:
            ET.SubElement(entries, "ParameterRefEntry", {"parameterRef": parameter})
        return element

    def text(self) -> str:
        """The file."""
        ET.indent(self.root)
        return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(self.root, encoding="unicode") + "\n"
