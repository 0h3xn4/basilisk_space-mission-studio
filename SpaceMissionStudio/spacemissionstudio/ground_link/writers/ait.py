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

"""Files for AIT-Core (NASA's AMMOS Instrument Toolkit), tested with
version 3.1.2: the telemetry dictionary, the limits and the configuration of
its server. AIT has no XTCE and reads UDP only.

There are no commands (decision GL-15): AIT makes a command in a form of its
own, which is no space packet, and to change this needs code in AIT.
"""

from __future__ import annotations

import json
import math

from ...fsw_export.packets import SCALARS
from ..model import Limits, Packet, Value
from .interface import GroundToolWriter, RunLinks, SpacecraftLink

#: What is in front of the values of each packet: name, type, octets, text, unit.
_HEADER = (("TIME_CODE_PREAMBLE", "U8", 1, "A CCSDS unsegmented time code follows", None),
           ("PACKET_TIME_S", "MSB_U32", 4, "TAI from 1958", "s"),
           ("PACKET_TIME_FRACTION", "U8[3]", 3, "Its fraction, 24 bits", None),
           ("SIMULATION_TIME", "MSB_U64", 8, "Time from the start of the run", "ns"),
           ("written", "U8", 1, "1 when the simulation has written all values of the packet", None))


def write(run: RunLinks) -> dict[str, str]:
    """A folder for each spacecraft: the packets of two have the same names."""
    return {f"{craft.name}/{name}": text for craft in run.spacecraft for name, text in (
        ("tlm.yaml", _telemetry(craft)), ("limits.yaml", _limits(craft)), ("config.yaml", _configuration(craft)))}


def _type(value: Value) -> str:
    """AIT's name for the kind of the value, big-endian."""
    if value.is_text:
        return value.kind
    _, bits, sort = SCALARS[value.kind]
    if sort == "float":
        return "MSB_D64" if bits == 64 else "MSB_F32"
    letter = "U" if sort == "unsigned" else "I"
    return f"{letter}8" if bits == 8 else f"MSB_{letter}{bits}"


def _telemetry(craft: SpacecraftLink) -> str:
    lines = []
    for packet in craft.description.packets:
        lines += ["- !Packet", f"  name: {packet.name}", f"  desc: {_quoted(packet.text)}", "  fields:"]
        at = 0
        fields = [(name, kind, octets, text, unit, ()) for name, kind, octets, text, unit in _HEADER]
        fields += [(value.name, _type(value), value.octets, value.text, value.unit, value.meanings) for value in packet.values]
        for name, kind, octets, text, unit, meanings in fields:
            end = at + octets - 1
            lines += ["  - !Field", f"    name: {name}", f"    bytes: {at if at == end else [at, end]}", f"    type: {kind}",
                      f"    desc: {_quoted(text)}"]
            if unit:
                lines.append(f"    units: {_quoted(unit)}")
            if meanings:
                lines += ["    enum:", *(f"      {number}: {_quoted(meaning)}" for number, meaning in enumerate(meanings))]
            at = end + 1
    return "\n".join(lines) + "\n"


def _limits(craft: SpacecraftLink) -> str:
    lines = [line for packet in craft.description.packets for value in packet.values if value.limits is not None
             for line in _limit(packet, value, value.limits)]
    return "\n".join(lines or ["[]"]) + "\n"


def _limit(packet: Packet, value: Value, limits: Limits) -> list[str]:
    lines = ["- !Limit", f"  source: {packet.name}.{value.name}", f"  desc: {_quoted(limits.source)}"]
    for side, name, inward in ((0, "lower", math.inf), (1, "upper", -math.inf)):
        bounds = {word: bound if limits.inclusive else math.nextafter(bound, inward)  # AIT allows the bound itself
                  for word, bound in (("error", limits.critical[side]), ("warn", limits.warning[side])) if bound is not None}
        if bounds:
            lines.append(f"  {name}: {{{', '.join(f'{word}: {bound!r}' for word, bound in bounds.items())}}}")
    return lines


def _configuration(craft: SpacecraftLink) -> str:
    names = "\n".join(f"                        '{packet.apid:011b}': {packet.name}" for packet in craft.description.packets)
    return f"""# The packets come to the stream sms_telemetry. A plugin of AIT that shows or stores them
# takes it as its input (server, plugins).
default:
    tlmdict:
        filename: tlm.yaml
    limits:
        filename: limits.yaml
    server:
        inbound-streams:
            - stream:
                name: sms_telemetry
                input:
                    - {craft.port}
                handlers:
                    - name: ait.core.server.handlers.CCSDSPacketHandler
                      packet_types:
{names}
"""


def _quoted(text: str) -> str:
    """A text in YAML (a JSON text is one)."""
    return json.dumps(text, ensure_ascii=False)


def next_steps(run: RunLinks) -> str:
    lines = ["These files are for telemetry only: AIT cannot send the commands of a run.", ""]
    for craft in run.spacecraft:
        folder = run.folder / craft.name
        lines += [f"For {craft.description.spacecraft}:",
                  f'1. Set the environment variables AIT_ROOT to "{folder}"',
                  f'   and AIT_CONFIG to "{folder / "config.yaml"}".',
                  "2. Add the AIT plugins that you want to config.yaml, with sms_telemetry as their input.",
                  "3. Start ait-server, then the run with the ground link on (UDP).", ""]
    return "\n".join(lines).rstrip()


WRITER = GroundToolWriter("ait", "AIT-Core", ("udp",), False, write, next_steps)
