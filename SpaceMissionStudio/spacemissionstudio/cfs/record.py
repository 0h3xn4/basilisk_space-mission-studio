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
"""The record of a run with cFS, and what a run that repeats it checks.

A run writes two files into its folder. :data:`MESSAGES_NAME` has a line for
each message in both directions, with its step, its time on the clock of the
computer and its octets. C++ writes them during the run
(``cpp/cfs/cfsRecord.hpp``). :data:`COMMANDS_NAME` has a line for each command
that came to the run, for a person to read.

A run that repeats the first file needs no cFS and does not wait for real
time. Each message from cFS comes at its step again. So the same scenario
gives the same results, bit for bit.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from .control import CfsStatus
from .errors import CfsError

MESSAGES_NAME, COMMANDS_NAME = "cfs_messages.txt", "cfs_commands.txt"
_FIRST = "# Messages of a SpaceMissionStudio run with NASA cFS, version 1"
_COLUMNS = ("# Each line: time of the run [ns]; > to cFS, < from cFS before the models of the step, + after them, = the clock starts;\n"
            "# clock of the computer [ns]; octets\n")
#: What a command of cFS can name by a number. When one of them differs, the commands of the record have another meaning.
_WORDS = {"messages": "the messages", "parameters": "the parameters", "modes": "the attitude modes", "wheels": "the wheels",
          "devices": "the devices", "program": "the commands of the program"}


def is_record(path) -> bool:
    """Whether the file has the messages of a run with cFS."""
    try:
        with open(path, encoding="utf-8") as file:
            return file.readline().startswith(_FIRST)
    except (OSError, UnicodeDecodeError):
        return False


def _hash(what) -> str:
    return hashlib.sha256(json.dumps(what, sort_keys=True).encode("utf-8")).hexdigest()


def _table_of(software) -> dict[str, str]:
    """A hash of each thing in :data:`_WORDS`."""
    return {name: _hash(what) for name, what in {
        "messages": [software.telemetry_base, software.command_base,
                     *([port.id, port.name, port.message_type, port.octets] for port in software.ports)],
        "parameters": [each.name for each in software.parameters], "modes": list(software.modes), "wheels": software.wheels,
        "devices": list(software.devices), "program": [[each.name, each.arguments] for each in software.program]}.items()}


def start(folder, scenario, software, status: CfsStatus) -> Path:
    """The file for the messages of a run, with its first lines."""
    head = {"written": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "spacecraft": software.spacecraft,
            "scenario": _hash(scenario.to_dict()), "table": _table_of(software),
            "cfe": status.version, "apps": status.apps, "answer_s": status.answer_s, "problem": status.problem}
    path = Path(folder) / MESSAGES_NAME
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{_FIRST}\n# {json.dumps(head)}\n{_COLUMNS}", encoding="utf-8", newline="\n")
    except OSError as exc:
        raise CfsError(f"the record of the messages cannot be written: {exc}") from None
    return path


class Recorded:
    """What the first lines of a record say."""

    def __init__(self, path):
        """Raises :class:`CfsError` when it is no record."""
        self.path = Path(path)
        try:
            with open(self.path, encoding="utf-8") as file:
                first, second = file.readline(), file.readline()
            if not first.startswith(_FIRST):
                hint = f". The run wrote {MESSAGES_NAME} beside it" if self.path.name == COMMANDS_NAME else ""
                raise CfsError(f"{self.path} has no messages of a run with cFS{hint}")
            head = json.loads(second.removeprefix("#"))
            self.spacecraft, self.written, self._scenario = str(head["spacecraft"]), str(head["written"]), head["scenario"]
            self._table = dict(head["table"])
            self.status = CfsStatus(str(head["cfe"]), int(head["apps"]), float(head["answer_s"]), str(head["problem"]))
        except (OSError, UnicodeDecodeError) as exc:
            raise CfsError(f"the record {self.path} cannot be read: {exc}") from None
        except (ValueError, KeyError, TypeError):
            raise CfsError(f"the second line of {self.path} is not that of a record") from None

    def is_of(self, scenario) -> bool:
        """Whether the run had exactly this scenario."""
        return self._scenario == _hash(scenario.to_dict())

    def check(self, software) -> None:
        """Raises :class:`CfsError` when a command of the record would act on something else now."""
        now = _table_of(software)
        others = [words for name, words in _WORDS.items() if self._table.get(name) != now[name]]
        if others:
            raise CfsError(f"the record {self.path} does not fit this scenario: {', '.join(others)} changed. Its commands name "
                           "them by their numbers. Run the scenario with cFS again")
