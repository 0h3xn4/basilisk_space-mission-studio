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
"""The trial's one description of the packets and commands: the XTCE file
and the tables of the C++ link both come from it (README.md, "How it
works"). It starts from the packets of the flight software export, and
adds what the design proposes: a CCSDS time code, a packet of the
spacecraft's state, the wheel speed limit, a command and its answer."""

from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import datetime, UTC

import erfa

from spacemissionstudio.fsw_export.machine_icd import icd_xtce
from spacemissionstudio.fsw_export.packets import SCALARS, packets
from spacemissionstudio.fsw_export.xtce import XTCE_NAMESPACE

VERSION = 2  # 1: the packets of the app today
STATE_APID, ANSWER_APID, COMMAND_APID = 0x200, 0x300, 0x400
STATE_FIELDS = (("r_BN_N", 3, "m", "Position of the spacecraft in the inertial frame"),
                ("v_BN_N", 3, "m/s", "Velocity of the spacecraft in the inertial frame"),
                ("sigma_BN", 3, None, "Attitude (MRPs) of the body relative to the inertial frame"),
                ("omega_BN_B", 3, "rad/s", "Angular velocity of the body in the body frame"))
REFUSALS = ("NONE", "UNKNOWN_COMMAND", "WRONG_LENGTH", "OUT_OF_RANGE", "OTHER_DESCRIPTION")


@dataclass(frozen=True)
class Argument:
    name: str
    lowest: float
    highest: float
    text: str


@dataclass(frozen=True)
class CommandType:
    code: int
    name: str
    arguments: tuple[Argument, ...]
    text: str


def wheel_command(wheels: int) -> CommandType:
    return CommandType(1, "SET_WHEEL_AVAILABLE", (
        Argument("WHEEL", 1.0, float(wheels), "Number of the wheel, from 1"),
        Argument("AVAILABLE", 0.0, 1.0, "1: the flight software may use it, 0: it may not")),
        "Tells the flight software whether it may use a reaction wheel")


def tai_ns(epoch_utc: str) -> int:
    """[ns] of TAI since 1958-01-01 at a scenario's epoch."""
    epoch = datetime.fromisoformat(epoch_utc)
    epoch = epoch.astimezone(UTC).replace(tzinfo=None) if epoch.tzinfo else epoch
    leap_s = erfa.dat(epoch.year, epoch.month, epoch.day, 0.0)  # [s] TAI - UTC
    since = epoch - datetime(1958, 1, 1)
    return (since.days * 86400 + since.seconds) * 10**9 + since.microseconds * 1000 + round(leap_s * 1e9)


class Description:
    def __init__(self, capture, commands: tuple[CommandType, ...] = (), wheel_limit_rad_s: float | None = None):
        self.capture, self.commands, self.wheel_limit_rad_s = capture, commands, wheel_limit_rad_s
        self.packets = packets(capture)
        self.identifier = int(hashlib.sha256(self._text().encode()).hexdigest()[:8], 16)

    def _text(self) -> str:
        """Everything that the bytes of a packet or a command depend on."""
        return json.dumps({"version": VERSION, "state": STATE_FIELDS, "commands": [asdict(c) for c in self.commands],
                           "ports": [[p.apid, p.port.name, [[f.name, f.kind, f.count] for f in p.fields]]
                                     for p in self.packets]}, sort_keys=True)

    # ------------------------------------------------------ the C++ tables

    def configure(self, telemetry, addresses: dict[str, tuple[int, int]], interval_ns: int) -> None:
        """Gives the packets to the C++ module. ``addresses``: per port, and
        for "state", the addresses of the message and of its written flag."""
        for packet in self.packets:
            telemetry.addPacket(packet.apid, *addresses[packet.port.name], interval_ns)
            for field in packet.fields:
                telemetry.addField(field.offset, field.count, SCALARS[field.kind][1] // 8)
        telemetry.addPacket(STATE_APID, *addresses["state"], interval_ns)
        for name, count, _, _ in STATE_FIELDS:
            telemetry.addField(addresses["state_fields"][name], count, 8)

    def configure_commands(self, commands, telemetry) -> None:
        commands.configure(telemetry, COMMAND_APID, ANSWER_APID, self.identifier)
        for command in self.commands:
            commands.addCommand(command.code, command.name, [a.lowest for a in command.arguments],
                                [a.highest for a in command.arguments])

    # ------------------------------------------------------- the XTCE file

    def xtce(self) -> str:
        """Today's file, changed: see the module's docstring."""
        root = ET.fromstring(icd_xtce(self.capture).split("\n", 1)[1])  # noqa: S314 -- made by the line before
        space = f"{{{XTCE_NAMESPACE}}}"
        ET.register_namespace("", XTCE_NAMESPACE)
        types = root.find(f".//{space}ParameterTypeSet")
        parameters = root.find(f".//{space}ParameterSet")
        containers = root.find(f".//{space}ContainerSet")
        assert types is not None and parameters is not None and containers is not None  # noqa: S101 -- a trial stops here

        def add(parent, text: str):
            element = ET.fromstring(f'<x xmlns="{XTCE_NAMESPACE}">{text}</x>')[0]  # noqa: S314 -- a literal
            parent.append(element)
            return element

        def parameter(name: str, type_name: str, text: str) -> None:
            add(parameters, f'<Parameter name="{name}" parameterTypeRef="{type_name}" shortDescription="{text}"/>')

        def container(name: str, names: list[str], text: str, apid: int) -> None:
            entries = "".join(f'<ParameterRefEntry parameterRef="{n}"/>' for n in names)
            add(containers, f'<SequenceContainer name="{name}" shortDescription="{text}"><EntryList>{entries}</EntryList>'
                            f'<BaseContainer containerRef="CCSDSPacket"><RestrictionCriteria><Comparison '
                            f'parameterRef="CCSDS_APID" value="{apid}"/></RestrictionCriteria></BaseContainer>'
                            "</SequenceContainer>")

        def integer(bits: int) -> str:
            add(types, f'<IntegerParameterType name="link_uint{bits}" signed="false"><UnitSet/>'
                       f'<IntegerDataEncoding sizeInBits="{bits}" encoding="unsigned"/></IntegerParameterType>')
            return f"link_uint{bits}"

        # The time: a CCSDS unsegmented time code with its preamble, before SIMULATION_TIME.
        add(types, '<AbsoluteTimeParameterType name="cuc_4_3"><Encoding units="seconds" scale="5.9604644775390625E-8">'
                   '<IntegerDataEncoding sizeInBits="56" encoding="unsigned"/></Encoding><ReferenceTime><Epoch>TAI</Epoch>'
                   "</ReferenceTime></AbsoluteTimeParameterType>")
        byte, half, word = integer(8), integer(16), integer(32)
        parameter("TIME_CODE_PREAMBLE", byte, "P-field of the time code: 0x1F, CUC from 1958 TAI, 4 + 3 octets")
        parameter("PACKET_TIME", "cuc_4_3", "Absolute time of the packet")
        entries = containers.find(f"{space}SequenceContainer/{space}EntryList")
        assert entries is not None  # noqa: S101 -- a trial stops here
        for name in ("TIME_CODE_PREAMBLE", "PACKET_TIME"):  # before the last entry, SIMULATION_TIME
            entries.insert(len(entries) - 1, ET.Element(f"{space}ParameterRefEntry", {"parameterRef": name}))

        # The state of the spacecraft.
        names = []
        for field, count, unit, text in STATE_FIELDS:
            units = f"<UnitSet><Unit>{unit}</Unit></UnitSet>" if unit else "<UnitSet/>"
            add(types, f'<FloatParameterType name="state_{field}" sizeInBits="64">{units}'
                       '<FloatDataEncoding sizeInBits="64" encoding="IEEE754_1985"/></FloatParameterType>')
            for i in range(count):
                names.append(f"STATE__{field}_{i}")
                parameter(names[-1], f"state_{field}", text)
        parameter("STATE__written", byte, "1 once the state has been written")
        container("SPACECRAFT_STATE", ["STATE__written", *names], "The state of the spacecraft", STATE_APID)

        # The answer to a command.
        labels = "".join(f'<Enumeration value="{i}" label="{label}"/>' for i, label in enumerate(REFUSALS))
        add(types, '<EnumeratedParameterType name="refusal"><IntegerDataEncoding sizeInBits="8" encoding="unsigned"/>'
                   f"<EnumerationList>{labels}</EnumerationList></EnumeratedParameterType>")
        for name, type_name, text in (
                ("ANSWER__written", byte, "Always 1"),
                ("ANSWER__CODE", half, "Code of the command"),
                ("ANSWER__SEQUENCE_COUNT", half, "Sequence count of the command packet"),
                ("ANSWER__REFUSED_BECAUSE", "refusal", "NONE: accepted, and in force in this step"),
                ("ANSWER__BAD_ARGUMENT", byte, "Number of the argument that is out of range, from 1"),
                ("ANSWER__ACCEPTED_COUNT", word, "Commands accepted in this run"),
                ("ANSWER__REFUSED_COUNT", word, "Commands refused in this run")):
            parameter(name, type_name, text)
        answer = ["ANSWER__written", "ANSWER__CODE", "ANSWER__SEQUENCE_COUNT", "ANSWER__REFUSED_BECAUSE",
                  "ANSWER__BAD_ARGUMENT", "ANSWER__ACCEPTED_COUNT", "ANSWER__REFUSED_COUNT"]
        container("COMMAND_ANSWER", answer, "The answer to a command", ANSWER_APID)
        for command in self.commands:
            for accepted in (True, False):
                name = f"{command.name}_{'ACCEPTED' if accepted else 'REFUSED'}"
                comparison = "==" if accepted else "!="
                add(containers, f'<SequenceContainer name="{name}"><EntryList/><BaseContainer containerRef="COMMAND_ANSWER">'
                                '<RestrictionCriteria><ComparisonList><Comparison parameterRef="ANSWER__CODE" '
                                f'value="{command.code}"/><Comparison parameterRef="ANSWER__REFUSED_BECAUSE" '
                                f'comparisonOperator="{comparison}" value="NONE"/></ComparisonList></RestrictionCriteria>'
                                "</BaseContainer></SequenceContainer>")
        if self.wheel_limit_rad_s is not None:
            self._wheel_limits(space, types, parameters)
        root.append(self._commands_element())
        ET.indent(root)
        return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"

    def _wheel_limits(self, space: str, types, parameters) -> None:
        """The wheel speeds get the wheel's largest speed as the critical
        limit and 90 % of it as the warning limit."""
        limit = self.wheel_limit_rad_s or 0.0
        types.append(ET.fromstring(  # noqa: S314 -- a literal
            f'<FloatParameterType xmlns="{XTCE_NAMESPACE}" name="wheel_speed" sizeInBits="64"><UnitSet><Unit>rad/s</Unit>'
            '</UnitSet><FloatDataEncoding sizeInBits="64" encoding="IEEE754_1985"/><DefaultAlarm><StaticAlarmRanges>'
            f'<WarningRange minInclusive="{-0.9 * limit!r}" maxInclusive="{0.9 * limit!r}"/>'
            f'<CriticalRange minInclusive="{-limit!r}" maxInclusive="{limit!r}"/>'
            "</StaticAlarmRanges></DefaultAlarm></FloatParameterType>"))
        for element in parameters.iter(f"{space}Parameter"):
            if "__wheelSpeeds_" in element.get("name", ""):
                element.set("parameterTypeRef", "wheel_speed")

    def _commands_element(self) -> ET.Element:
        """``CommandMetaData``: the abstract command has the packet's
        identification and sequence, each command its length, the identifier
        of the description, its code and its arguments."""
        types, commands = [], []
        for command in self.commands:
            arguments = "".join(f'<Argument name="{a.name}" argumentTypeRef="{command.name}_{a.name}" '
                                f'shortDescription="{a.text}"/>' for a in command.arguments)
            entries = "".join(f'<ArgumentRefEntry argumentRef="{a.name}"/>' for a in command.arguments)
            types += [f'<FloatArgumentType name="{command.name}_{a.name}" sizeInBits="64"><UnitSet/><FloatDataEncoding '
                      'sizeInBits="64" encoding="IEEE754_1985"/><ValidRangeSet><ValidRange '
                      f'minInclusive="{a.lowest!r}" maxInclusive="{a.highest!r}"/></ValidRangeSet></FloatArgumentType>'
                      for a in command.arguments]
            commands.append(
                f'<MetaCommand name="{command.name}" shortDescription="{command.text}">'
                '<BaseMetaCommand metaCommandRef="CCSDS_COMMAND"/>'
                f'<ArgumentList>{arguments}</ArgumentList><CommandContainer name="{command.name}"><EntryList>'
                f'<FixedValueEntry name="LENGTH" binaryValue="{5 + 8 * len(command.arguments):04X}" sizeInBits="16"/>'
                f'<FixedValueEntry name="DESCRIPTION" binaryValue="{self.identifier:08X}" sizeInBits="32"/>'
                f'<FixedValueEntry name="CODE" binaryValue="{command.code:04X}" sizeInBits="16"/>{entries}</EntryList>'
                '<BaseContainer containerRef="CCSDS_COMMAND"/></CommandContainer><VerifierSet>'
                f'<AcceptedVerifier><ContainerRef containerRef="{command.name}_ACCEPTED"/>'
                '<CheckWindow timeToStopChecking="PT10S" timeWindowIsRelativeTo="timeLastVerifierPassed"/></AcceptedVerifier>'
                "</VerifierSet></MetaCommand>")
        return ET.fromstring(  # noqa: S314 -- made here
            f'<CommandMetaData xmlns="{XTCE_NAMESPACE}"><ArgumentTypeSet>{"".join(types)}</ArgumentTypeSet><MetaCommandSet>'
            '<MetaCommand name="CCSDS_COMMAND" abstract="true"><CommandContainer name="CCSDS_COMMAND"><EntryList>'
            f'<FixedValueEntry name="PACKET_ID" binaryValue="{0x1000 | COMMAND_APID:04X}" sizeInBits="16"/>'
            '<FixedValueEntry name="SEQUENCE" binaryValue="C000" sizeInBits="16"/>'
            f'</EntryList></CommandContainer></MetaCommand>{"".join(commands)}</MetaCommandSet></CommandMetaData>')
