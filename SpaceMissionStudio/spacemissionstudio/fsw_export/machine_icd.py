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

"""The export's interfaces for other tools (FSW review slice SW-18).

* ``icd.json``: what ``ICD.md`` tells a reader, as data: the ports with
  every field's place in the C payload, unit and description, the
  configuration messages with their values, and the modules with their
  parameters.
* ``icd.xtce.xml``: the ports as CCSDS packets (:mod:`.packets`) in XTCE
  1.2 (the OMG's and CCSDS's XML Telemetric and Command Exchange), which
  ground software such as Yamcs reads.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from .documents import payload_descriptions, payload_units
from .model import FswCapture, Port, decode, leaves
from .packets import SCALARS, Packet, packets

JSON_FORMAT = "sms-fsw-icd/1"
XTCE_NAMESPACE = "http://www.omg.org/spec/XTCE/20180204"
# XML 1.0 has no place for these, not even escaped.
_NOT_IN_XML = re.compile(r"[^\t\n\r -\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def _scalar_name(kind: str) -> str:
    """``float64``, ``int32``, ``uint8``."""
    _, bits, sort = SCALARS[kind]
    return {"float": "float", "signed": "int", "unsigned": "uint"}[sort] + str(bits)


def _top_level(field_name: str) -> str:
    """The payload field a leaf belongs to: ``a[1].b`` -> ``a``."""
    return re.split(r"[\[.]", field_name, maxsplit=1)[0]


# ------------------------------------------------------------------ icd.json


def _message_type(cap: FswCapture, name: str) -> dict:
    mtype = cap.message_types[name]
    units, descriptions = payload_units(name), payload_descriptions(name)
    shapes = {f["name"]: f["shape"] for f in mtype.layout["fields"]}
    return {"c_type": f"{name}MsgPayload", "size_bytes": mtype.size, "layout_hash": mtype.hash,
            "fields": [{"name": field, "type": _scalar_name(kind), "offset_bytes": offset, "count": count,
                        "shape": shapes.get(field, [count] if count > 1 else []),
                        "unit": units.get(_top_level(field)), "description": descriptions.get(_top_level(field))}
                       for offset, count, kind, field in leaves(mtype.layout)]}


def _port(port: Port, packet: Packet) -> dict:
    return {"name": port.name, "message_type": port.message_type, "producer": port.producer,
            "consumers": port.consumers, "ccsds_apid": packet.apid}


def icd_json(cap: FswCapture) -> str:
    """``icd.json``'s text."""
    apids = packets(cap)
    used = sorted({p.port.message_type for p in apids} | {c.message_type for c in cap.constants})
    data = {
        "format": JSON_FORMAT,
        "spacecraft": cap.spacecraft, "scenario": cap.scenario_name, "config_digest": cap.config_digest,
        "basilisk_version": cap.basilisk_version, "basilisk_revision": cap.basilisk_revision,
        "rate_ns": cap.rate_ns, "byte_order": "little",
        "ports": {group: [_port(p.port, p) for p in apids if p.group == group]
                  for group in ("inputs", "outputs", "telemetry")},
        "message_types": {name: _message_type(cap, name) for name in used},
        "configuration_messages": [
            {"name": c.name, "message_type": c.message_type, "consumers": c.consumers, "scenario_path": c.scenario_path,
             "value": decode(cap.message_types[c.message_type].layout, bytes.fromhex(c.value_hex))}
            for c in cap.constants],
        "modules": [{"name": m.name, "basilisk_module": m.python_name,
                     "parameters": [{"name": p.name, "c_type": f"{p.c_type}{p.dims}", "unit": p.unit or None,
                                     "description": p.description or None, "value": p.value,
                                     "scenario_path": p.scenario_path} for p in m.params]} for m in cap.modules],
        "not_exported": cap.not_exported,
    }
    return json.dumps(_finite(data), indent=1, ensure_ascii=False, allow_nan=False) + "\n"


def _finite(value):
    """JSON has no NaN or infinity: such a number becomes its name as text."""
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(v) for v in value]
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        return repr(value)
    return value


# --------------------------------------------------------------- icd.xtce.xml


def _text(value) -> str:
    return " ".join(_NOT_IN_XML.sub("?", str(value)).split())


class _Xtce:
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

    def type_of(self, sort: str, bits: int, unit: str | None = None) -> str:
        """The name of the parameter type of this encoding and unit."""
        key = (sort, bits, unit or "")
        if key in self._type_names:
            return self._type_names[key]
        name = f"{sort}{bits}" + (f"_unit{len(self._type_names)}" if unit else "")
        tag = "FloatParameterType" if sort == "float" else "IntegerParameterType"
        attributes = {"name": name, "sizeInBits": str(bits)}
        if sort != "float":
            attributes["signed"] = "true" if sort == "int" else "false"
        element = ET.SubElement(self.types, tag, attributes)
        units = ET.SubElement(element, "UnitSet")
        if unit:
            ET.SubElement(units, "Unit").text = _text(unit)
        if sort == "float":
            ET.SubElement(element, "FloatDataEncoding", {"sizeInBits": str(bits), "encoding": "IEEE754_1985"})
        else:
            ET.SubElement(element, "IntegerDataEncoding", {
                "sizeInBits": str(bits), "encoding": "twosComplement" if sort == "int" else "unsigned"})
        self._type_names[key] = name
        return name

    def parameter(self, name: str, type_name: str, description: str | None = None) -> None:
        attributes = {"name": name, "parameterTypeRef": type_name}
        if description:
            attributes["shortDescription"] = _text(description)
        ET.SubElement(self.parameters, "Parameter", attributes)

    def container(self, name: str, parameters: list[str], **attributes: str) -> ET.Element:
        element = ET.SubElement(self.containers, "SequenceContainer", {"name": name, **attributes})
        entries = ET.SubElement(element, "EntryList")
        for parameter in parameters:
            ET.SubElement(entries, "ParameterRefEntry", {"parameterRef": parameter})
        return element


_PRIMARY_HEADER = (("CCSDS_VERSION", 3), ("CCSDS_TYPE", 1), ("CCSDS_SECONDARY_HEADER_FLAG", 1), ("CCSDS_APID", 11),
                   ("CCSDS_SEQUENCE_FLAGS", 2), ("CCSDS_SEQUENCE_COUNT", 14), ("CCSDS_DATA_LENGTH", 16))


def _packet_container(xtce: _Xtce, cap: FswCapture, packet: Packet) -> None:
    port = packet.port
    units, descriptions = payload_units(port.message_type), payload_descriptions(port.message_type)
    written = f"{port.name}__written"
    xtce.parameter(written, xtce.type_of("uint", 8), f"1 once {port.name} has been written")
    names = [written]
    for field in packet.fields:
        _, bits, sort = SCALARS[field.kind]
        top = _top_level(field.name)
        type_name = xtce.type_of({"signed": "int", "unsigned": "uint"}.get(sort, sort), bits, units.get(top))
        for parameter in field.parameters:
            names.append(f"{port.name}__{parameter}")
            xtce.parameter(names[-1], type_name, descriptions.get(top))
    element = xtce.container(port.name, names, shortDescription=f"{packet.group}: {port.message_type}, "
                                                                f"every {cap.rate_ns * 1e-9:g} s")
    base = ET.SubElement(element, "BaseContainer", {"containerRef": "CCSDSPacket"})
    criteria = ET.SubElement(base, "RestrictionCriteria")
    ET.SubElement(criteria, "Comparison", {"parameterRef": "CCSDS_APID", "value": str(packet.apid)})


def icd_xtce(cap: FswCapture) -> str:
    """``icd.xtce.xml``'s text: one container per port's packet."""
    name = re.sub(r"[^A-Za-z0-9_-]", "_", cap.spacecraft) or "spacecraft"
    xtce = _Xtce(name, _text(f"Flight software interfaces of {cap.spacecraft}, configuration {cap.config_digest[:12]}"))
    for parameter, bits in _PRIMARY_HEADER:
        xtce.parameter(parameter, xtce.type_of("uint", bits))
    xtce.parameter("SIMULATION_TIME", xtce.type_of("uint", 64, "ns"), "Simulation time since the scenario's start")
    xtce.container("CCSDSPacket", [p for p, _ in _PRIMARY_HEADER] + ["SIMULATION_TIME"], abstract="true",
                   shortDescription="CCSDS primary header, and the simulation time as the secondary header")
    for packet in packets(cap):
        _packet_container(xtce, cap, packet)
    ET.indent(xtce.root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(xtce.root, encoding="unicode") + "\n"
