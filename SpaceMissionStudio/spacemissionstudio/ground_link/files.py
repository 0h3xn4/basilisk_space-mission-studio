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

"""The files that a ground tool needs, for a run with the ground link: for
each spacecraft a folder with its XTCE file and a page of text with the
address and the packets. A tool that reads XTCE 1.2 needs nothing more."""

from __future__ import annotations

from pathlib import Path

from .description import descriptions_of
from .model import VERSION, Description, Limits, Packet
from .session import ADDRESS, LinkSettings
from .xtce import FILE_NAME, xtce

TEXT_NAME = "ground_link.txt"


def write_files(scenario, folder, settings: LinkSettings | None = None, model_base_dir: str | None = None) -> list[Path]:
    """Write the files of ``scenario``'s spacecraft into ``folder``, a folder
    for each, for a run with ``settings``; returns their paths. Files of an
    earlier call are replaced."""
    from ..sil.trace import folder_name

    settings, written = settings or LinkSettings(), []
    for index, description in enumerate(descriptions_of(scenario, model_base_dir)):
        own = Path(folder) / folder_name(description.spacecraft)
        own.mkdir(parents=True, exist_ok=True)
        for name, text in ((FILE_NAME, xtce(description)), (TEXT_NAME, page(description, settings, settings.port + index))):
            (own / name).write_text(text, encoding="utf-8", newline="\n")
            written.append(own / name)
    return written


def page(description: Description, settings: LinkSettings, port: int) -> str:
    """The page of text: how to reach the run, and what it sends."""
    if settings.transport == "tcp":
        how = [f"Transport:  TCP. The run listens on {ADDRESS}, port {port}.", "            The ground tool connects to it."]
    else:
        how = [f"Transport:  UDP. The run sends to {ADDRESS}, port {port}.", "            The ground tool listens there."]
    lines = [f"Ground link of {description.spacecraft} in the scenario {description.scenario}", "", *how,
             "Packets:    CCSDS space packets (CCSDS 133.0-B), one after the other.",
             "Time:       CCSDS unsegmented time code with its preamble, TAI from 1958.",
             f"File:       {FILE_NAME} (XTCE 1.2) describes each packet.",
             f"Layout:     {VERSION}. Description {description.identifier:08X}.", ""]
    if description.left_out:
        lines += [f"There are no packets of the flight software's ports: {description.left_out}", ""]
    lines += [line for packet in description.packets for line in (*packet_lines(packet), "")]
    return "\n".join(lines)


def packet_lines(packet: Packet) -> list[str]:
    """One packet as text: its values with their units and limits."""
    names = [packet.parameter(value) for value in packet.values]
    width = max(len(name) for name in names)
    lines = [f"0x{packet.apid:03X}  {packet.name}: {packet.text}"]
    for name, value in zip(names, packet.values):
        limits = f"; {limit_words(value.limits)}" if value.limits is not None else ""
        lines.append(f"  {name:<{width}}  {f'[{value.unit}]  ' if value.unit else ''}{value.text}{limits}")
    return lines


def limit_words(limits: Limits) -> str:
    words = []
    for kind, (low, high) in (("warning", limits.warning), ("critical", limits.critical)):
        sides = [f"below {low:g}"] if low is not None else []
        sides += [f"above {high:g}"] if high is not None else []
        if sides:
            words.append(f"{kind} {' or '.join(sides)}")
    return f"{', '.join(words)} ({limits.source})"
