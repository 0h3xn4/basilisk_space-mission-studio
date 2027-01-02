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
"""Run › Run, the section "Ground link" (docs/models/ground-link.md): whether
the next run has one, how the ground tool reaches it, and the files for it.

These belong to the run, not to the scenario file, so a scenario from another
person never opens a port (decision GL-8). The app remembers them for the
user, but not that the link is on.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QSettings, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QCheckBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..ground_link import extension
from ..ground_link.files import files_text
from ..ground_link.model import GroundLinkError
from ..ground_link.session import DEFAULT_PORT, NOT_INSTALLED, LinkSettings
from ..ground_link.writers import writers
from . import file_places
from .background_threads import start_detached
from .ground_link_process import LinkWorker, write_child
from .theme import SPACE, set_role
from .widgets import ComboBox, NumberField, SpinBox, connect_while_alive, set_off_reason

_GROUP = "ground_link"
_COMMAND_PORT = 10025
_WAIT_S = 60.0  # [s]
MODES = ("single", "sil")  # the kinds of run that have a ground link


@dataclass
class LinkRun:
    """What the files are for: the scenario as edited, and what flies in it."""

    scenario: object | None = None  # None while it does not validate
    base_dir: str | None = None
    programs: dict[str, str] = field(default_factory=dict)  # spacecraft -> its flight software program, in SIL mode
    key: str = ""  # the scenario's identity, for the folder of its files


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


class GroundLinkSection(QWidget):
    """The section (module docstring)."""

    how_to_requested = Signal()  # show the how-to of the manual
    switched = Signal()  # on or off, or commands to repeat

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._run_of: Callable[[], LinkRun] = LinkRun
        self._repeat: list[tuple[str, str]] = []  # (spacecraft, record)
        self._worker: LinkWorker | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["md"], 0, 0)  # as a section of the Run page (LK-15)
        layout.setSpacing(SPACE["sm"])
        layout.addWidget(set_role(QLabel("Ground link"), role="section-title"))
        note = set_role(QLabel("Sends the run's telemetry to a ground tool on this computer, such as Yamcs or AIT, and "
                               "takes its commands. The results stay the same until a command changes them."),
                        tone="secondary")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.on_check = QCheckBox("Connect the run to a ground tool")
        self.on_check.setToolTip("The next runs have a ground link until you turn it off. It is off when the app starts.")
        layout.addWidget(self.on_check)
        layout.addWidget(self._build_repeat())
        self.options = QWidget()
        self._form = QFormLayout(self.options)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        self._build_options()
        layout.addWidget(self.options)
        layout.addWidget(self._build_files())
        self._recall()
        set_off_reason(self.on_check, extension.installed(), NOT_INSTALLED)
        for signal in (self.on_check.toggled, self.transport_combo.currentIndexChanged, self.commands_check.toggled,
                       self.wait_check.toggled, self.port_spin.valueChanged, self.command_port_spin.valueChanged):
            signal.connect(lambda *_args: self._show())
        self.tool_combo.currentIndexChanged.connect(lambda _index: self.refresh())
        self.on_check.toggled.connect(lambda _on: self.switched.emit())
        self._show()

    # -- its parts ------------------------------------------------------------------------------
    def _build_options(self) -> None:
        self.transport_combo = ComboBox()
        self.transport_combo.addItem("TCP", "tcp")
        self.transport_combo.addItem("UDP", "udp")
        self.transport_combo.setToolTip("TCP: the ground tool connects to the run, and no packet is lost. The run waits when "
                                        "the ground tool is slower. UDP: the run sends the packets and cannot see whether "
                                        "they arrive.")
        self._form.addRow("Transport", self.transport_combo)
        self.port_spin = SpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(DEFAULT_PORT)
        self.port_spin.setToolTip("On this computer only (127.0.0.1). The first spacecraft has this port, the next ones the "
                                  "ports after it.")
        self._form.addRow("Port", self.port_spin)
        self.commands_check = QCheckBox("Take commands from the ground tool")
        self.commands_check.setToolTip("A command acts at the start of a step and changes the results. The run records each "
                                       "one, so you can repeat the run with them.")
        self._form.addRow("Commands", self.commands_check)
        self.command_port_spin = SpinBox()
        self.command_port_spin.setRange(1, 65535)
        self.command_port_spin.setValue(_COMMAND_PORT)
        self.command_port_spin.setToolTip("Over UDP the ground tool sends its commands to this port of the run.")
        self._form.addRow("Command port", self.command_port_spin)
        self.wait_row = QWidget()
        row = QHBoxLayout(self.wait_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.wait_check = QCheckBox("Wait for the ground tool, up to")
        self.wait_check.setChecked(True)
        self.wait_check.setToolTip("The first step waits until the ground tool is connected, so it gets every packet. When "
                                   "none comes in this time, the run does not start.")
        self.wait_spin = NumberField("s", 1.0, 3600.0, decimals=0, step=10.0)
        self.wait_spin.setValue(_WAIT_S)
        row.addWidget(self.wait_check)
        row.addWidget(self.wait_spin)
        row.addStretch(1)
        self._form.addRow("Start", self.wait_row)

    def _build_files(self) -> QWidget:
        part = QWidget()
        column = QVBoxLayout(part)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["xs"])
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        label = QLabel("Files for")
        self.tool_combo = ComboBox()
        for writer in writers():
            self.tool_combo.addItem(writer.label, writer.key)
        self.tool_combo.addItem("Another tool that reads XTCE", "")
        self.tool_combo.setToolTip("The ground tool reads these files, so that it shows each value with its name and unit. "
                                   "XTCE is the standard for this; a tool in the list gets its own files too.")
        label.setBuddy(self.tool_combo)
        self.write_button = QPushButton("Write files...")
        self.write_button.setToolTip("Choose a folder and write the files for the ground tool. Other files in the folder stay.")
        self.write_button.clicked.connect(self._on_write)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._on_cancel)
        self.folder_button = QPushButton("Open folder")
        self.folder_button.setToolTip("Open the folder with the files. next_steps.txt says what to do with them.")
        self.folder_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder))))
        self.how_to_button = QPushButton("How to see a run in a ground tool")
        self.how_to_button.clicked.connect(lambda: self.how_to_requested.emit())
        for widget in (label, self.tool_combo, self.write_button, self.cancel_button, self.folder_button, self.how_to_button):
            row.addWidget(widget)
        row.addStretch(1)
        column.addLayout(row)
        self.files_label = set_role(QLabel(), tone="secondary")
        self.files_label.setWordWrap(True)
        column.addWidget(self.files_label)
        self.cancel_button.setVisible(False)
        return part

    def _build_repeat(self) -> QWidget:
        part = QWidget()
        row = QHBoxLayout(part)
        row.setContentsMargins(0, 0, 0, 0)
        self.repeat_label = QLabel()
        self.repeat_label.setWordWrap(True)
        self.forget_button = QPushButton("Do not repeat them")
        self.forget_button.clicked.connect(lambda: self.set_repeat([], ""))
        row.addWidget(self.repeat_label, 1)
        row.addWidget(self.forget_button)
        self.repeat_part = part
        part.setVisible(False)
        return part

    # -- the run --------------------------------------------------------------------------------
    @property
    def wanted(self) -> bool:
        """The next run has a link, or commands to repeat."""
        return self.on_check.isChecked() or bool(self._repeat)

    def settings(self, record_dir: str | None = None) -> LinkSettings:
        """The link of the next run. ValueError when the ports do not fit."""
        on, udp = self.on_check.isChecked(), self.transport_combo.currentData() == "udp"
        commands = on and self.commands_check.isChecked() and not self._repeat
        return LinkSettings(
            self.port_spin.value() if on else None, self.transport_combo.currentData(),
            wait_s=self.wait_spin.value() if self.wait_check.isChecked() else 0.0, commands=commands,
            command_port=self.command_port_spin.value() if udp and commands else None,
            record_dir=record_dir if commands else None, repeat=tuple(self._repeat))

    def set_repeat(self, records: list[tuple[str, str]], run_name: str) -> None:
        """The next runs repeat the commands of ``run_name``: ``records`` has the spacecraft and the text of each."""
        self._repeat = list(records)
        count = sum(record.count("\n") for _, record in records)
        self.repeat_label.setText(f"The next run repeats {count} command{'s' * (count != 1)} of {run_name}, each at its step.")
        self.repeat_part.setVisible(bool(records))
        self._show()
        self.switched.emit()

    def remember(self) -> None:
        """Keep the choices for the user's next session, but not that the link is on."""
        settings = _settings()
        settings.beginGroup(_GROUP)
        for name, value in (("transport", self.transport_combo.currentData()), ("port", self.port_spin.value()),
                            ("command_port", self.command_port_spin.value()), ("commands", self.commands_check.isChecked()),
                            ("wait", self.wait_check.isChecked()), ("wait_s", self.wait_spin.value()),
                            ("tool", self.tool_combo.currentData())):
            settings.setValue(name, value)
        settings.endGroup()

    def _recall(self) -> None:
        settings = _settings()
        settings.beginGroup(_GROUP)
        for name, combo in (("transport", self.transport_combo), ("tool", self.tool_combo)):
            index = combo.findData(settings.value(name, combo.currentData()))
            combo.setCurrentIndex(max(0, index))
        for name, spin in (("port", self.port_spin), ("command_port", self.command_port_spin), ("wait_s", self.wait_spin)):
            try:
                spin.setValue(type(spin.value())(float(settings.value(name, spin.value()))))
            except (TypeError, ValueError):
                continue
        for name, check in (("commands", self.commands_check), ("wait", self.wait_check)):
            check.setChecked(str(settings.value(name, check.isChecked())).lower() == "true")
        settings.endGroup()

    def _show(self) -> None:
        """What the choices leave to choose."""
        on, udp = self.on_check.isChecked(), self.transport_combo.currentData() == "udp"
        self.options.setVisible(on)
        self._form.setRowVisible(self.command_port_spin, udp and self.commands_check.isChecked())
        self._form.setRowVisible(self.wait_row, not udp)
        self.wait_spin.setEnabled(self.wait_check.isChecked())
        set_off_reason(self.commands_check, not self._repeat, "Off: the run repeats the commands of another run, and takes "
                                                              "no others.")
        self.refresh()

    # -- the files ------------------------------------------------------------------------------
    def set_run_provider(self, run_of: Callable[[], LinkRun]) -> None:
        """``run_of()`` gives what the next run flies."""
        self._run_of = run_of

    def _folder_key(self, run: LinkRun) -> str:
        return f"{_GROUP}/folder_{hashlib.sha256(run.key.encode()).hexdigest()[:32]}"

    @property
    def folder(self) -> Path | None:
        """Where the files of this scenario were written last."""
        text = str(_settings().value(self._folder_key(self._run_of()), "") or "")
        return Path(text) if text and Path(text).is_dir() else None

    def _file_settings(self) -> LinkSettings:
        """The address in the files: with a port for commands over UDP even when this run takes none, for the tool can
        have it."""
        udp = self.transport_combo.currentData() == "udp"
        return LinkSettings(self.port_spin.value(), self.transport_combo.currentData(),
                            command_port=self.command_port_spin.value() if udp else None)

    def refresh(self) -> None:
        """Say again whether the files fit the scenario. Called when the page shows and after a change."""
        if self._worker is not None or not self.isVisible():
            return
        run, folder = self._run_of(), self.folder
        self.folder_button.setVisible(folder is not None)
        text = ""
        if folder is not None and run.scenario is not None:
            text = files_text(folder, run.scenario, self._file_settings(), run.programs, self.tool_combo.currentData() or None)
        self._say(text or "Not written yet for this scenario.")
        set_off_reason(self.write_button, run.scenario is not None, "The scenario has errors: the Problems panel lists them.")

    def _say(self, text: str, refused: bool = False) -> None:
        self.files_label.setText(text)
        set_role(self.files_label, tone="critical" if refused else "secondary")

    def _on_write(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Folder for the files of the ground tool",
                                                  str(self.folder or self._run_of().base_dir or file_places.home()))
        if chosen:
            self.write_files(chosen)

    def write_files(self, folder: str) -> None:
        """Write the files into ``folder``, in a process of their own."""
        run = self._run_of()
        if run.scenario is None or self._worker is not None:
            return
        tool = self.tool_combo.currentData() or None
        try:
            settings = self._file_settings()
        except (ValueError, GroundLinkError) as exc:
            self._say(f"Not written: {exc}.", refused=True)
            return
        self.remember()
        worker = self._worker = LinkWorker(write_child, (run.scenario.to_dict(), folder, settings, run.base_dir, run.programs,
                                                         tool))
        key = self._folder_key(run)
        connect_while_alive(worker.finished_ok, self._on_written)
        connect_while_alive(worker.failed, self._on_failed)
        self._writing = (key, folder)
        self.write_button.setEnabled(False)
        self.cancel_button.setVisible(True)
        self._say("Building the scenario and writing the files...")
        start_detached(worker)

    def _ended(self) -> None:
        self._worker = None
        self.cancel_button.setVisible(False)
        self.write_button.setEnabled(True)

    def _on_written(self, _count: int) -> None:
        if self._worker is None:
            return
        self._ended()
        _settings().setValue(*self._writing)
        self.refresh()

    def _on_failed(self, reason: str) -> None:
        if self._worker is None:
            return
        self._ended()
        self._say(f"Not written: {reason}", refused=True)

    def _on_cancel(self) -> None:
        if self._worker is not None:
            self._worker.request_cancel()
            self._ended()
            self.refresh()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self.refresh()
