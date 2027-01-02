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
"""**Create Starter Files** of a firmware project that is there already
(Software › Firmware › Source, decision CFT-3): a scenario from a template
or from another person has the project, and not its C files. The files are
those of the New Firmware Test wizard (:mod:`..fil.starter`); a file that
is there is never written over."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QPushButton, QWidget

from .background_threads import start_detached
from .firmware_wizard import PortsJob, starter_note
from .theme import set_role
from .widgets import set_off_reason

COMPLETE_TEXT, EMPTY_TEXT = "Complete Flight Software in C", "Empty, for Your Own Code"


class StarterRow(QWidget):
    """The button and what it did. ``written``: files were written."""

    written = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = self._project = self._choice = None
        self._folder: Path | None = None
        self._job: PortsJob | None = None
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.note = set_role(QLabel(""), tone="secondary")
        self.note.setWordWrap(True)
        row.addWidget(self.note, 1)
        self.button = QPushButton("Create Starter Files")
        self.button.setToolTip("Write files that build into the project's folder. A file that is there already is "
                               "kept as it is.")
        self.button.clicked.connect(self._on_button)
        self.menu = QMenu(self.button)
        row.addWidget(self.button)

    def set_project(self, scenario, project, folder: Path | None) -> None:
        """The project shown, and its source folder (None: the scenario is not saved yet)."""
        if project is None or self._project is None or project.id != self._project.id:
            self.note.setText("")
        self._scenario, self._project, self._folder = scenario, project, folder
        choices = self.choices()
        self.menu.clear()
        for choice in sorted(choices, key=lambda each: not each.starter):
            self.menu.addAction(COMPLETE_TEXT if choice.starter else EMPTY_TEXT, lambda c=choice: self.create(c))
        self.button.setMenu(self.menu if len(choices) > 1 else None)
        self._update()

    def choices(self) -> list:
        """The starters that fit the project."""
        from ..fil.starter import choices_of

        return choices_of(self._scenario, self._project) if self._project is not None and self._scenario is not None else []

    def _update(self) -> None:
        set_off_reason(self.button, self._folder is not None and self._job is None,
                       "Off: save the scenario first. The project's folder is next to it.")

    def _on_button(self) -> None:
        self.create(next(iter(self.choices()), None))

    def create(self, choice) -> None:
        """Write the files of ``choice``; those of the flight software need the spacecraft's ports first, in a worker."""
        if choice is None:
            self.note.setText("No starter files: the scenario does not have what the project tests.")
            return
        self._choice = choice
        if not choice.is_attitude:
            self._write(None)
            return
        self.note.setText("Reading the spacecraft's ports...")
        self._job = PortsJob(self._scenario, choice.spacecraft)
        self._job.done.connect(self._write)
        self._update()
        start_detached(self._job)

    def _write(self, capture) -> None:
        self._job = None
        self._update()
        self.note.setText(starter_note(self._scenario, self._choice, self._folder, capture))
        self.written.emit()

    def wait(self) -> None:
        """Until the worker ends (tests)."""
        if self._job is not None:
            self._job.wait()
