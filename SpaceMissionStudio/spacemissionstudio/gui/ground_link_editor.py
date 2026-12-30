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
"""Scenario › Ground link: how often a spacecraft's packets go to a ground
tool, which do not go, and what the numbers of its flight software program's
commands are (``schema.ground_link``, decision GL-18). One spacecraft at a
time; Apply checks the values as Validate does and hands them on
(``section_changed``: the window gives them to the Scenario editor, one Undo
step).

Whether a run has a ground link belongs to the run, not to the scenario:
Run › Run has it (:mod:`.ground_link_section`).
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QPushButton, QVBoxLayout, QWidget

from ..schema.ground_link import CommandArgumentConfig, GroundLinkConfig, LinkPacketConfig, ProgramCommandConfig
from .background_threads import start_detached
from .firmware_editor import RecordList, WaitingBody, _ApplyBar, _note
from .ground_link_process import LinkWorker, packets_child
from .theme import SPACE
from .widgets import ComboBox, NumberField, connect_while_alive, finish_form

SECTION = "ground_link"  # a refused cell's place starts with it
PACKET_COLUMNS = [("packet", "Packet", "s"), ("interval_s", "Every [s]", "f"), ("sent", "Sent", "b")]
ARGUMENT_COLUMNS = [("command", "Command", "s"), ("name", "Number", "s"), ("unit", "Unit", "s"),
                    ("minimum", "Lowest", "f?"), ("maximum", "Highest", "f?")]


@dataclass
class ArgumentRow:
    """A row of the commands' table: one number of one command."""

    command: str
    name: str
    unit: str = ""
    minimum: float | None = None  # in the unit of the row
    maximum: float | None = None  # in the unit of the row


def argument_rows(commands: list[ProgramCommandConfig]) -> list[ArgumentRow]:
    return [ArgumentRow(command.command, argument.name, argument.unit, argument.minimum, argument.maximum)
            for command in commands for argument in command.arguments]


def commands_of(rows: list[ArgumentRow]) -> list[ProgramCommandConfig]:
    """The rows of one command are its numbers, in their order."""
    found: dict[str, ProgramCommandConfig] = {}
    for row in rows:
        command = found.setdefault(row.command, ProgramCommandConfig(row.command))
        command.arguments.append(CommandArgumentConfig(row.name, row.unit, row.minimum, row.maximum))
    return list(found.values())


class GroundLinkEditor(QWidget):
    """The page (module docstring). ``section_changed`` gives the
    spacecraft's name and its new values, None when they are the defaults."""

    section_changed = Signal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._base_dir_of: Callable[[], str | None] = lambda: None
        self._loaded: dict[str, GroundLinkConfig | None] = {}  # spacecraft -> its section as the scenario has it
        self._kept: dict[str, tuple] = {}  # spacecraft -> the interval and each table's cell texts as edited
        self._shown = ""
        self._names: dict[str, list] = {}  # spacecraft -> (APID, name, text) of its packets, once listed
        self._worker: LinkWorker | None = None
        self.body = WaitingBody(self)
        column = QVBoxLayout(self.body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["md"])
        column.addWidget(_note("What a run sends to a ground tool, such as Yamcs or AIT, and what the numbers of a "
                               "command mean. It changes no result. Run › Run connects a run to the ground tool."))
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        self.spacecraft = ComboBox()
        form.addRow("Spacecraft", self.spacecraft)
        self.interval = NumberField("s", 0.0, 1.0e7, decimals=3, step=1.0)
        self.interval.setToolTip("The time of the simulation between two packets of a kind. 0: one in each step.")
        form.addRow("Send each packet every", self.interval)
        column.addLayout(form)
        self.packets = RecordList("Packets with an interval of their own", LinkPacketConfig, PACKET_COLUMNS,
                                  self._new_packet, "packet", section=SECTION)
        self.packets.choices("packet", self._packet_names)
        self.list_button = QPushButton("List the packets")
        self.list_button.setToolTip("Build the scenario once to find its packets. The column Packet then offers them.")
        self.list_button.clicked.connect(self._list_packets)
        self.packets.buttons.insertWidget(2, self.list_button)
        column.addWidget(self.packets)
        self.packet_note = _note("")
        column.addWidget(self.packet_note)
        self.arguments = RecordList("Numbers of the flight software program's commands", ArgumentRow, ARGUMENT_COLUMNS,
                                    self._new_argument, "number", section=SECTION)
        self.arguments.choices("command", self._command_names)
        column.addWidget(self.arguments)
        column.addWidget(_note("For a SIL run: the program gives the name of each of its commands and how many numbers it "
                               "takes. A row here gives one of them a name, a unit and a range, in the order of the program. "
                               "The run refuses a command outside the range."))
        finish_form(self)
        self._tables = (self.packets.table, self.arguments.table)
        self.bar = _ApplyBar("Check the values and put them into the scenario (Undo takes them back).")
        self.bar.apply_button.clicked.connect(self.apply)
        self.bar.revert_button.clicked.connect(self.revert)
        column.addWidget(self.bar)
        self.spacecraft.currentTextChanged.connect(self._show_spacecraft)
        self.packets.table.selectionModel().currentRowChanged.connect(lambda *_: self._show_packet())
        self.packets.table.model_.edited.connect(self._show_packet)
        self.set_scenario(None)

    # -- rows ---------------------------------------------------------------------------------
    def _packet_names(self) -> list[str]:
        return [name for _, name, _ in self._names.get(self._shown, [])]

    def _new_packet(self) -> LinkPacketConfig:
        used = set(self.packets.table.column_texts("packet"))
        return LinkPacketConfig(next((name for name in self._packet_names() if name not in used), "WHEELS"),
                                self.interval.value())

    def _command_names(self) -> list[str]:
        return list(dict.fromkeys(name for name in self.arguments.table.column_texts("command") if name))

    def _new_argument(self) -> ArgumentRow:
        rows = self.arguments.table.column_texts("command")
        command = rows[-1] if rows else "COMMAND"
        return ArgumentRow(command, f"NUMBER_{rows.count(command) + 1}")

    def _show_packet(self) -> None:
        row, names = self.packets.table.current_row(), self.packets.table.column_texts("packet")
        chosen = names[row] if 0 <= row < len(names) else ""
        listed = self._names.get(self._shown, [])
        found = next((f"{name}, APID 0x{apid:03X}: {text}" for apid, name, text in listed if name == chosen), "")
        if not found and listed and chosen:
            found = f"This scenario has no packet {chosen}."
        self.packet_note.setText(found or ("A packet that is not in this table goes at the interval above."))

    # -- the packets of the scenario ----------------------------------------------------------
    def set_base_dir_provider(self, base_dir_of: Callable[[], str | None]) -> None:
        """``base_dir_of()`` is the folder of the scenario's file, for its 3D models."""
        self._base_dir_of = base_dir_of

    def _list_packets(self) -> None:
        if self._worker is not None:  # the button reads Cancel
            self._worker.request_cancel()
            self._listed("")
            return
        if self._scenario is None:
            return
        worker = self._worker = LinkWorker(packets_child, (self._scenario.to_dict(), self._base_dir_of()))
        connect_while_alive(worker.finished_ok, self._on_listed)
        connect_while_alive(worker.failed, self._on_list_failed)
        self.list_button.setText("Cancel")
        self.bar.say("Building the scenario to find its packets...")
        start_detached(worker)

    def _listed(self, message: str, refused: bool = False) -> None:
        self._worker = None
        self.list_button.setText("List the packets")
        self.bar.say(message, refused)

    def _on_listed(self, names: dict) -> None:
        if self._worker is None:
            return
        self._names = names
        count = len(names.get(self._shown, []))
        self._listed(f"{self._shown} has {count} packets that go at an interval. The column Packet offers them.")
        self._show_packet()

    def _on_list_failed(self, reason: str) -> None:
        if self._worker is not None:
            self._listed(f"The packets are not listed: {reason}", refused=True)

    # -- the scenario -------------------------------------------------------------------------
    def set_scenario(self, scenario) -> None:
        """The scenario as edited (None while it does not validate). The
        same values again keep the edits not applied."""
        self._scenario = scenario
        self.body.set_on(scenario is not None)
        if scenario is None:
            return
        loaded = {sc.name: copy.deepcopy(sc.ground_link) for sc in scenario.spacecraft}
        if loaded == self._loaded and self.spacecraft.count() == len(loaded):
            return
        self._loaded, shown = loaded, self._shown
        self._kept, self._shown = {}, ""
        self.spacecraft.blockSignals(True)
        self.spacecraft.clear()
        self.spacecraft.addItems(list(loaded))
        if shown in loaded:
            self.spacecraft.setCurrentText(shown)
        self.spacecraft.blockSignals(False)
        self._show_spacecraft(self.spacecraft.currentText())
        self.bar.say("")

    def show_problem(self, spacecraft: str, message: str) -> None:
        """The values of ``spacecraft``, with the problem ``message`` about them."""
        self.spacecraft.setCurrentText(spacecraft)
        if message:
            self.bar.say(message, refused=True)

    def revert(self) -> None:
        """Show the values as the scenario has them."""
        self._kept, self._shown = {}, ""
        self.bar.say("")
        self._show_spacecraft(self.spacecraft.currentText())

    def _show_spacecraft(self, name: str) -> None:
        if self._shown:
            self._kept[self._shown] = (self.interval.value(), [table.rows_texts() for table in self._tables])
        self._shown = name
        if name in self._kept:
            interval_s, texts = self._kept[name]
            self.interval.setValue(interval_s)
            for table, rows in zip(self._tables, texts):
                table.set_rows_texts(rows)
        else:
            section = self._loaded.get(name) or GroundLinkConfig()
            self.interval.setValue(section.interval_s)
            self.packets.table.set_records(section.packets)
            self.arguments.table.set_records(argument_rows(section.commands))
        self._show_packet()

    def edited_section(self) -> GroundLinkConfig | None:
        """The values of the spacecraft shown, as edited; None when they are the defaults."""
        rows = [self.arguments.table.record_of(texts, f"commands, row {k + 1}")
                for k, texts in enumerate(self.arguments.table.rows_texts())]
        section = GroundLinkConfig(self.interval.value(), self.packets.table.records("packets"), commands_of(rows))
        return None if section.empty else section

    def apply(self) -> bool:
        """Check the values of the spacecraft shown and hand them on; a
        refusal is shown and nothing changes."""
        if self._scenario is None or not self._shown:
            return False
        name = self._shown
        try:
            section = self.edited_section()
            if section is not None:
                section.validate(SECTION)
        except ValueError as exc:
            self.bar.say(f"Not applied: {exc}", refused=True)
            return False
        if section == self._loaded.get(name):
            self.bar.say("No change to apply.")
            return False
        self._loaded[name] = copy.deepcopy(section)
        self._kept.pop(name, None)
        self.bar.say("Applied.")
        self.section_changed.emit(name, section)
        return True
