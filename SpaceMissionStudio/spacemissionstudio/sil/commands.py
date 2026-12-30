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

"""Timed commands to the program of a SIL run, and what it reported (FSW
review slice SW-19, SIL contract version 3).

The scenario's ``firmware.sil[].commands`` name a time, a command and its
numbers. The bridge sends each one right before the first step at or
after its time. :class:`CommandPlan` keeps their order and what the
program answered, for ``SilReport.commands`` and for the record of the
run (``commands.txt``, which ``replay --commands`` reads).
"""

from __future__ import annotations

from pathlib import Path

from .contract import COMMAND_VERSION, UNKNOWN_DIGEST, Hello, SilError

FILE = "commands.txt"  # in the folder of a recorded run


class CommandPlan:
    """The commands of one run, in the order they are sent."""

    def __init__(self, commands=()):
        self.waiting = sorted(commands, key=lambda c: c.time_s)  # stable: equal times keep the scenario's order
        self.rows: list[dict] = []  # one per command sent, for the report
        self.lines: list[str] = []  # one per command sent, for commands.txt

    def check(self, hello: Hello) -> str | None:
        """Raises :class:`SilError` when the program of ``hello`` cannot
        take a command. For an export's own program, which takes none, the
        commands are left out and the text says so."""
        if not self.waiting:
            return None
        if hello.version < COMMAND_VERSION:
            if hello.config_digest != UNKNOWN_DIGEST:
                count, self.waiting = len(self.waiting), []
                return f"{count} command(s) of the scenario not sent: the export's own program takes none"
            raise SilError("the scenario sends commands, and the program takes none: it declares its commands with "
                           "fsw_set_commands (SIL contract version 3)")
        known = {c.name: c for c in hello.commands}
        for command in self.waiting:
            spec = known.get(command.name)
            if spec is None:
                raise SilError(f"the program does not take the command {command.name} (at {command.time_s:g} s); it "
                               f"takes {', '.join(sorted(known)) or 'none'}")
            if spec.arguments != len(command.arguments):
                raise SilError(f"the command {command.name} takes {spec.arguments} number(s), the scenario gives "
                               f"{len(command.arguments)} (at {command.time_s:g} s)")
        return None

    def send(self, session, time_ns: int) -> None:
        """Sends each command due at the step of ``time_ns``."""
        while self.waiting and round(self.waiting[0].time_s * 1e9) <= time_ns:
            command = self.waiting.pop(0)
            arguments = [float(a) for a in command.arguments]
            self.send_one(session, time_ns, command.name, arguments)

    def send_one(self, session, time_ns: int, name: str, arguments: list[float]) -> bool:
        """Sends one command now and keeps it for the report; whether the program takes it."""
        accepted, text = session.command(time_ns, name, arguments)
        self.note(time_ns, name, arguments, accepted, text)
        return accepted

    def note(self, time_ns: int, name: str, arguments: list[float], accepted: bool, text: str) -> None:
        """Keeps one command that was sent, for the report."""
        self.rows.append({"time_s": time_ns / 1e9, "name": name, "arguments": arguments, "accepted": accepted,
                          "text": text})
        self.lines.append(" ".join([str(time_ns), name, str(len(arguments)), *(f"{a:.17g}" for a in arguments)]))

    def write(self, folder: Path | None) -> None:
        """``commands.txt`` in a recorded run's folder, when any was sent."""
        if folder is not None and self.lines:
            (folder / FILE).write_text("\n".join(self.lines) + "\n", encoding="ascii")


def event_rows(events) -> list[dict]:
    """The events of a session as the report's rows."""
    return [{"time_s": e.time_s, "severity": e.severity, "name": e.name, "text": e.text} for e in events]


def report_lines(commands: list[dict], events: list[dict], left_out: int, shown: int = 20) -> list[str]:
    """What the CLI prints of the commands and events; [] without any."""
    lines = []
    for row in commands:
        numbers = " ".join(f"{a:g}" for a in row["arguments"])
        answer = "taken" if row["accepted"] else "REFUSED"
        text = f": {row['text']}" if row["text"] else ""
        lines.append(f"  command at {row['time_s']:g} s: {row['name']}{' ' + numbers if numbers else ''} {answer}{text}")
    for row in events[:shown]:
        lines.append(f"  event at {row['time_s']:g} s: {row['severity']} {row['name']}"
                     + (f": {row['text']}" if row["text"] else ""))
    more = max(0, len(events) - shown) + left_out
    if more:
        lines.append(f"  ... and {more} more event(s)")
    return lines


MESSAGE_HEADERS = ("Time [s]", "What", "Name", "Values", "Answer or text")


def message_rows(commands: list[dict], events: list[dict], left_out: int) -> list[tuple[str, ...]]:
    """The commands and events of a report as one table in the order of
    time; at the same time the command comes first (it caused the event)."""
    found = [(row["time_s"], 0, "Command", row["name"], ", ".join(f"{a:g}" for a in row["arguments"]),
              ("Taken" if row["accepted"] else "Refused") + (f": {row['text']}" if row["text"] else ""))
             for row in commands]
    found += [(row["time_s"], 1, f"Event, {row['severity']}", row["name"], "", row["text"]) for row in events]
    rows = [(f"{time_s:.9g}", *cells) for time_s, _, *cells in sorted(found, key=lambda r: r[:2])]
    if left_out:
        rows.append(("", "", "", "", f"{left_out} later event(s) not kept"))
    return rows
