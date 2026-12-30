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

"""Scenario › NASA cFS: how often the messages of a spacecraft's flight
software go to the Software Bus of cFS, with which message IDs, who decides
the mode changes, and how the user's cFS counts its time (``schema.cfs``,
decision CFS-19). One spacecraft
at a time; Apply checks the values as Validate does and hands them on
(``section_changed``: the window gives them to the Scenario editor, one Undo
step).

Whether a run has a cFS belongs to the run, not to the scenario: Run › Run
has it (:mod:`.cfs_section`).
"""

from __future__ import annotations

import copy
from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ..schema.cfs import (MOST_SEQUENCES, TIME_SCALES, CfsConfig, CfsLimitsConfig, CfsMessageConfig, CfsMissionConfig,
                          limits_problem)
from .background_threads import start_detached
from .firmware_editor import RecordList, WaitingBody, _ApplyBar, _heading, _note
from .ground_link_process import LinkWorker
from .theme import SPACE
from .widgets import ComboBox, NumberField, SpinBox, connect_while_alive, finish_form

SECTION = "cfs"  # a refused cell's place starts with it
MESSAGE_COLUMNS = [("message", "Message", "s"), ("id", "Message ID", "s"), ("interval_s", "Every [s]", "f?"),
                   ("sent", "Sent", "b")]


def ports_child(scenario_dict: dict, spacecraft: str, base_dir: str | None, results) -> None:
    """In a process of its own: put the ports of ``spacecraft`` that can be messages, ``[(message ID, name, text)]``,
    also those that the scenario does not send."""
    from ..cfs.describe import describe
    from ..cfs.errors import CfsError
    from ..schema.scenario import Scenario

    try:
        scenario = Scenario.from_dict(scenario_dict)
        for each in scenario.spacecraft:
            each.cfs = CfsConfig(telemetry_base=each.cfs.telemetry_base) if each.cfs is not None else None
        results.put(("ok", [(f"0x{port.id:04X}", port.name, f"{port.message_type}, {port.octets} octets, {port.direction}")
                            for port in describe(scenario, spacecraft, base_dir).ports]))
    except CfsError as exc:
        results.put(("error", str(exc)))
    except Exception as exc:  # noqa: BLE001 -- any failure of the build is said with its text, never raised
        results.put(("error", f"The scenario could not be built: {exc or type(exc).__name__}"))


class CfsEditor(QWidget):
    """The page (module docstring). ``section_changed`` gives the
    spacecraft's name and its new values, None when they are the defaults."""

    section_changed = Signal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._base_dir_of: Callable[[], str | None] = lambda: None
        self._loaded: dict[str, CfsConfig | None] = {}  # spacecraft -> its section as the scenario has it
        self._kept: dict[str, tuple] = {}  # spacecraft -> the texts of its fields and of the table's cells as edited
        self._shown = ""
        self._ports: dict[str, list] = {}  # spacecraft -> (message ID, name, text) of its ports, once listed
        self._listing = ""  # the spacecraft whose ports the child looks for
        self._worker: LinkWorker | None = None
        self.body = WaitingBody(self)
        column = QVBoxLayout(self.body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["md"])
        column.addWidget(_note("How the messages of the flight software go to the Software Bus of a cFS (core Flight System of "
                               "NASA). It changes no result, but for the mode changes when cFS decides them. Run › Run connects a run to cFS."))
        column.addLayout(self._build_form())
        self.messages = RecordList("Messages with values of their own", CfsMessageConfig, MESSAGE_COLUMNS, self._new_message,
                                   "message", section=SECTION)
        self.messages.choices("message", self._names)
        self.list_button = QPushButton("List the messages")
        self.list_button.setToolTip("Build the scenario once to find the messages of its flight software. The column Message then "
                                    "offers them.")
        self.list_button.clicked.connect(self._list_ports)
        self.messages.buttons.insertWidget(2, self.list_button)
        column.addWidget(self.messages)
        self.message_note = _note("")
        column.addWidget(self.message_note)
        column.addWidget(_heading("Mode changes"))
        column.addLayout(self._build_limits())
        self.limits_note = _note("")
        column.addWidget(self.limits_note)
        column.addWidget(_heading("Time of your cFS"))
        column.addLayout(self._build_time())
        column.addWidget(_note("The run sets the time of cFS to that of the scenario. These values are those of the sample "
                               "mission. Change them only when your mission configuration has others."))
        finish_form(self)
        self.bar = _ApplyBar("Check the values and put them into the scenario (Undo takes them back).")
        self.bar.apply_button.clicked.connect(self.apply)
        self.bar.revert_button.clicked.connect(self.revert)
        column.addWidget(self.bar)
        self.spacecraft.currentTextChanged.connect(self._show_spacecraft)
        self.scale.currentIndexChanged.connect(lambda _index: self._show_scale())
        self.messages.table.selectionModel().currentRowChanged.connect(lambda *_: self._show_message())
        self.messages.table.model_.edited.connect(self._show_message)
        self._show_spacecraft("")  # the defaults, until there is a scenario
        self.set_scenario(None)

    # -- its parts ----------------------------------------------------------------------------
    def _build_form(self) -> QFormLayout:
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        self.spacecraft = ComboBox()
        form.addRow("Spacecraft", self.spacecraft)
        self.interval = NumberField("s", 0.0, 1.0e7, decimals=3, step=1.0)
        self.interval.setToolTip("The time of the simulation between two messages of a kind. 0: one in each step.")
        form.addRow("Send each message every", self.interval)
        self.telemetry_base = _text("The first message ID of the messages to cFS, such as 0x0A00. The run uses it for its own "
                                    "messages, and those of the flight software start 0x10 after it.")
        form.addRow("First message ID", self.telemetry_base)
        self.command_base = _text("The message ID of the commands that the apps of cFS send to the flight software, such as 0x1A00.")
        form.addRow("Message ID of the commands", self.command_base)
        return form

    def _build_limits(self) -> QFormLayout:
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        self.decided_by = ComboBox()
        for name, value in (("The app", "app"), ("cFS", "cfs")):
            self.decided_by.addItem(name, value)
        self.decided_by.setToolTip("Who decides the mode changes of Software › Modules and modes. cFS: its apps LC (Limit Checker) "
                                   "and SC (Stored Command) do, with the tables of the files for cFS.")
        form.addRow("Decided by", self.decided_by)
        self.sample = NumberField("s", 0.001, 1.0e7, decimals=3, step=1.0)
        self.sample.setToolTip("The time of the simulation between two looks of LC at the limits. It must be a multiple of the step "
                               "of the run.")
        self.sample.setValue(CfsLimitsConfig().sample_s)  # a new field has 0, which is outside its range
        form.addRow("LC looks every", self.sample)
        self.sequences = SpinBox()
        self.sequences.setRange(1, MOST_SEQUENCES)
        self.sequences.setToolTip("How many relative sequences the app SC of your cFS has (SC_NUMBER_OF_RTS). A mode change needs one "
                                  "for each mode that it can start from.")
        form.addRow("Relative sequences of SC", self.sequences)
        self.decided_by.currentIndexChanged.connect(lambda _index: self._show_limits())
        return form

    def _show_limits(self) -> None:
        by_cfs = self.decided_by.currentData() == "cfs"
        self.limits_note.setText("Each run needs a cFS that was built with the files for this scenario. A run without one does not "
                                 "start." if by_cfs else "The files for cFS have the mode changes as limits of LC too. LC does not "
                                 "look at them.")

    def _build_time(self) -> QFormLayout:
        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        self.epoch = _text("The date and time at which the seconds of cFS are 0: CFE_MISSION_TIME_EPOCH_ in your configuration.")
        form.addRow("Epoch", self.epoch)
        self.scale = ComboBox()
        self.scale.addItems(TIME_SCALES)
        self.scale.setToolTip("TAI: the seconds count on through a leap second. CFE_MISSION_TIME_CFG_DEFAULT_TAI and "
                              "CFE_MISSION_TIME_CFG_DEFAULT_UTC in your configuration say which.")
        form.addRow("Time scale", self.scale)
        self.leaps = SpinBox()
        self.leaps.setRange(0, 100)
        self.leaps.setSuffix(" s")
        self.leaps.setToolTip("TAI minus UTC in your configuration (CFE_MISSION_TIME_DEF_LEAPS).")
        form.addRow("Leap seconds", self.leaps)
        return form

    def _show_scale(self) -> None:
        self.leaps.setEnabled(self.scale.currentText() == "TAI")

    # -- rows ---------------------------------------------------------------------------------
    def _names(self) -> list[str]:
        return [name for _, name, _ in self._ports.get(self._shown, [])]

    def _new_message(self) -> CfsMessageConfig:
        used = set(self.messages.table.column_texts("message"))
        return CfsMessageConfig(next((name for name in self._names() if name not in used), "module_messageOutMsg"),
                                id="", interval_s=self.interval.value())

    def _show_message(self) -> None:
        row, names = self.messages.table.current_row(), self.messages.table.column_texts("message")
        chosen = names[row] if 0 <= row < len(names) else ""
        listed = self._ports.get(self._shown, [])
        found = next((f"{name}, {number}: {text}" for number, name, text in listed if name == chosen), "")
        if not found and listed and chosen:
            found = f"This flight software has no message {chosen}."
        elif not found and chosen:
            found = "Click List the messages: the column Message then offers those of this flight software."
        self.message_note.setText(found or "A message that is not in this table goes at the interval above. An empty message ID "
                                           "is the next free one.")

    # -- the ports of the flight software -----------------------------------------------------
    def set_base_dir_provider(self, base_dir_of: Callable[[], str | None]) -> None:
        """``base_dir_of()`` is the folder of the scenario's file, for its 3D models."""
        self._base_dir_of = base_dir_of

    def _list_ports(self) -> None:
        if self._worker is not None:  # the button reads Cancel
            self._worker.request_cancel()
            self._listed("")
            return
        if self._scenario is None:
            return
        self._listing = self._shown
        worker = self._worker = LinkWorker(ports_child, (self._scenario.to_dict(), self._shown, self._base_dir_of()))
        connect_while_alive(worker.finished_ok, self._on_listed)
        connect_while_alive(worker.failed, self._on_list_failed)
        self.list_button.setText("Cancel")
        self.bar.say("Building the scenario to find its messages...")
        start_detached(worker)

    def _listed(self, message: str, refused: bool = False) -> None:
        self._worker = None
        self.list_button.setText("List the messages")
        self.bar.say(message, refused)

    def _on_listed(self, ports: list) -> None:
        if self._worker is None:
            return
        self._ports[self._listing] = ports
        self._listed(f"The flight software of {self._listing} has {len(ports)} messages for cFS. The column Message offers them.")
        self._show_message()

    def _on_list_failed(self, reason: str) -> None:
        if self._worker is not None:
            self._listed(f"The messages are not listed: {reason}", refused=True)

    # -- the scenario -------------------------------------------------------------------------
    def set_scenario(self, scenario) -> None:
        """The scenario as edited (None while it does not validate). The
        same values again keep the edits not applied."""
        self._scenario = scenario
        self.body.set_on(scenario is not None)
        if scenario is None:
            return
        loaded = {sc.name: copy.deepcopy(sc.cfs) for sc in scenario.spacecraft}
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

    def _values(self) -> CfsConfig:
        """The fields as edited, without the table."""
        return CfsConfig(self.interval.value(), self.telemetry_base.text().strip(), self.command_base.text().strip(),
                         CfsMissionConfig(self.epoch.text().strip(), self.scale.currentText(), self.leaps.value()),
                         limits=CfsLimitsConfig(self.decided_by.currentData(), self.sample.value(), self.sequences.value()))

    def _show_spacecraft(self, name: str) -> None:
        table = self.messages.table
        if self._shown:
            self._kept[self._shown] = (self._values(), table.rows_texts())
        self._shown = name
        section, texts = self._kept.get(name) or (self._loaded.get(name) or CfsConfig(), None)
        self.interval.setValue(section.interval_s)
        self.telemetry_base.setText(section.telemetry_base)
        self.command_base.setText(section.command_base)
        self.epoch.setText(section.mission.epoch)
        self.scale.setCurrentText(section.mission.time_scale)
        self.leaps.setValue(section.mission.leap_seconds)
        self.decided_by.setCurrentIndex(max(0, self.decided_by.findData(section.limits.decided_by)))
        self.sample.setValue(section.limits.sample_s)
        self.sequences.setValue(section.limits.sequences)
        self._show_scale()
        self._show_limits()
        if texts is None:
            table.set_records([_shown(message) for message in section.messages])
        else:
            table.set_rows_texts(texts)
        self._show_message()

    def edited_section(self) -> CfsConfig | None:
        """The values of the spacecraft shown, as edited; None when they are the defaults."""
        section = self._values()
        section.messages = self.messages.table.records("messages")
        for message in section.messages:
            message.id = message.id or None
        return None if section.empty else section

    def _check_limits(self, name: str, section: CfsConfig) -> None:
        craft = next(sc for sc in self._scenario.spacecraft if sc.name == name)
        problem = limits_problem(craft.flight_software, section.limits) if section.limits.decided_by == "cfs" else ""
        if problem:
            raise ValueError(f"cFS cannot decide the mode changes: {problem}")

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
                self._check_limits(name, section)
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


def _shown(message: CfsMessageConfig) -> CfsMessageConfig:
    """A row of the table: a message without an ID of its own has an empty cell."""
    return CfsMessageConfig(message.message, message.id or "", message.interval_s, message.sent)


def _text(tip: str) -> QLineEdit:
    field = QLineEdit()
    field.setMinimumWidth(field.fontMetrics().horizontalAdvance("0000-00-00T00:00:00.0") + 2 * SPACE["lg"])  # an epoch
    field.setToolTip(tip)
    return field
