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
address and the packets. A tool that reads XTCE 1.2 needs nothing more. For
some tools :mod:`.writers` makes their own files too."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from .description import descriptions_of
from .commands import COMMAND_APID
from .model import VERSION, Description, GroundLinkError, Limits, Packet
from .session import ADDRESS, LinkSettings
from .xtce import FILE_NAME, xtce

TEXT_NAME = "ground_link.txt"
STEPS_NAME = "next_steps.txt"  # of a tool
RECORD_NAME = "ground_link_files.json"


def write_files(scenario, folder, settings: LinkSettings | None = None, model_base_dir: str | None = None,
                programs: dict[str, str] | None = None, tool: str | None = None) -> list[Path]:
    """Write the files of ``scenario``'s spacecraft into ``folder``, a folder
    for each, for a run with ``settings``; returns their paths. ``tool`` also
    writes the files of a ground tool (:mod:`.writers`) into a folder with
    its name. ``programs``: as in :func:`~.description.descriptions_of`.

    A file that an earlier call wrote is replaced. Any other file that is in
    the way stops the call before it writes anything."""
    from ..sil.trace import folder_name
    from . import writers

    writer = writers.writer(tool) if tool is not None else None
    settings = settings or LinkSettings(transport=writer.transports[0] if writer is not None else "tcp")
    if writer is not None and settings.transport not in writer.transports:
        raise GroundLinkError(f"{writer.label} cannot use {settings.transport.upper()}, only "
                              f"{' and '.join(transport.upper() for transport in writer.transports)}")
    folder = Path(folder).resolve()
    links = tuple(
        writers.SpacecraftLink(description, xtce(description), folder_name(description.spacecraft), settings.port + index,
                               settings.command_port + index if settings.command_port is not None else None)
        for index, description in enumerate(descriptions_of(scenario, model_base_dir, programs)))
    texts = {}
    for link in links:
        texts[f"{link.name}/{FILE_NAME}"] = link.xtce
        texts[f"{link.name}/{TEXT_NAME}"] = page(link.description, settings, link.port)
    if writer is not None:
        run = writers.RunLinks(scenario.name, ADDRESS, settings.transport, links, folder / writer.key)
        texts |= {f"{writer.key}/{name}": text for name, text in _texts_of(writer, run).items()}
    return write_texts(folder, texts, _what_for(scenario, settings, programs or {}, tool))


def _texts_of(writer, run) -> dict[str, str]:
    """What ``writer`` gives, checked: it can be a plugin's."""
    try:
        texts = {str(name): str(text) for name, text in writer.write(run).items()}
        steps = str(writer.next_steps(run))
    except Exception as exc:  # noqa: BLE001 -- a plugin's code: named, and nothing is written
        raise GroundLinkError(f"the writer for {writer.label} failed: {type(exc).__name__}: {exc}") from exc
    for name in texts:
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name:
            raise GroundLinkError(f"the writer for {writer.label} wants to write {name!r}, which is not in its folder")
    return {**texts, STEPS_NAME: steps + "\n"}


def _what_for(scenario, settings: LinkSettings, programs, tool: str | None) -> dict:
    """What the files were written for: they fit a run while it is the same."""
    text = json.dumps(scenario.to_dict(), sort_keys=True)
    return {"scenario": hashlib.sha256(text.encode("utf-8")).hexdigest(), "transport": settings.transport,
            "port": settings.port, "command_port": settings.command_port, "programs": sorted(programs), "tool": tool}


def files_text(folder, scenario, settings: LinkSettings, programs=(), tool: str | None = None) -> str:
    """Whether the files in ``folder`` are for this run, in words; "" when the app wrote none there."""
    written, made_for = written_for(folder)
    if not written:
        return ""
    wanted = _what_for(scenario, settings, programs, tool)
    if made_for == wanted:
        return f"Written {written}. They fit this scenario."
    if made_for.get("scenario") != wanted["scenario"]:
        return f"Written {written} for an older version of the scenario. Write them again."
    return f"Written {written} for other settings of the link. Write them again."


def written_for(folder, record_name: str = RECORD_NAME) -> tuple[str, dict]:
    """When the app wrote the files in ``folder``, and for what; ("", {}) when it wrote none there."""
    try:
        record = json.loads((Path(folder) / record_name).read_text(encoding="utf-8"))
        return str(record["written"]), dict(record["for"])
    except (OSError, ValueError, KeyError, TypeError):
        return "", {}


def write_texts(folder: Path, texts: dict[str, str], what_for: dict, record_name: str = RECORD_NAME,
                error: type[Exception] = GroundLinkError, tidy: bool = False) -> list[Path]:
    """Write ``texts`` (path in the folder -> text), and which they are and
    ``what_for`` into ``record_name``, so that the next call knows its own
    files. Raises ``error`` before it writes anything when another file is
    in the way. ``tidy``: a file of an earlier call that ``texts`` does not
    have goes away, when it is still as the app wrote it."""
    record = folder / record_name
    try:
        ours = dict(json.loads(record.read_text(encoding="utf-8"))["files"])
    except FileNotFoundError:
        ours = {}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise error(f"{record} cannot be read ({exc}): choose another folder") from None
    in_the_way = [name for name in texts if (folder / name).exists() and _digest((folder / name).read_bytes()) != ours.get(name)]
    if in_the_way:
        raise error(f"{folder} has files that would be lost, because they are not as the app wrote them: "
                    f"{', '.join(in_the_way)}. Move them, or choose another folder")
    for name in [name for name in ours if tidy and name not in texts]:
        if (folder / name).is_file() and _digest((folder / name).read_bytes()) == ours[name]:
            (folder / name).unlink()
            del ours[name]
    for name, text in texts.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        ours[name] = _digest(text.encode("utf-8"))
    record.write_text(json.dumps({"about": "The files that SpaceMissionStudio wrote here, with their SHA-256.",
                                  "written": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "for": what_for,
                                  "files": dict(sorted(ours.items()))}, indent=1) + "\n", encoding="utf-8", newline="\n")
    return [folder / name for name in texts]


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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
    lines += ["Commands", "", *command_lines(description), ""]
    return "\n".join(lines)


def packet_lines(packet: Packet) -> list[str]:
    """One packet as text: its values with their units and limits."""
    names = [packet.parameter(value) for value in packet.values]
    width = max(len(name) for name in names)
    every = {None: "when there is one", 0.0: "in each step"}.get(packet.interval_s, f"every {packet.interval_s or 0.0:g} s")
    lines = [f"0x{packet.apid:03X}  {packet.name}, {every}: {packet.text}"]
    for name, value in zip(names, packet.values):
        limits = f"; {limit_words(value.limits)}" if value.limits is not None else ""
        lines.append(f"  {name:<{width}}  {f'[{value.unit}]  ' if value.unit else ''}{value.text}{limits}")
    return lines


def command_lines(description: Description) -> list[str]:
    """The commands as text, with their arguments."""
    lines = [f"A command is a CCSDS space packet of the type command with the APID 0x{COMMAND_APID:03X}: the identifier "
             f"{description.identifier:08X}", "of this description (4 bytes), the code (2 bytes), then the arguments. The run "
             "answers with COMMAND_ANSWER.", ""]
    for code, command in enumerate(description.commands, start=1):
        lines.append(f"{code}  {command.name}: {command.text}")
        for argument in command.arguments:
            if argument.choices:
                kind = "1 byte: " + ", ".join(f"{number} {choice}" for number, choice in enumerate(argument.choices))
            else:
                low, high = (f"{bound:g}" if abs(bound) < sys.float_info.max else "any" for bound in argument.bounds)
                kind = "64-bit float" + (f", {low} to {high}" if (low, high) != ("any", "any") else "")
                kind += f" [{argument.unit}]" if argument.unit else ""
            lines.append(f"  {argument.name}  {argument.text} ({kind})")
    return lines


def limit_words(limits: Limits) -> str:
    words = []
    for kind, (low, high) in (("warning", limits.warning), ("critical", limits.critical)):
        sides = [f"below {low:g}"] if low is not None else []
        sides += [f"above {high:g}"] if high is not None else []
        if sides:
            words.append(f"{kind} {' or '.join(sides)}")
    return f"{', '.join(words)} ({limits.source})"
