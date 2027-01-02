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

"""**Also fly** on the SIL form (FSW review slice SW-25): the programs of
the scenario's other exported spacecraft, flown in the same run. One line
per spacecraft: a tick, the program and its SHA-256. A program the app did
not build needs the user's trust, as the first one does. The form itself
is :mod:`.sil_dialog`."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from . import file_places
from .theme import SPACE, set_role


class _ProgramLine(QWidget):
    """One spacecraft: whether it flies too, and its program."""

    changed = Signal()

    def __init__(self, spacecraft: str, folder: Path | None, program: Path | None, parent: QWidget | None = None):
        super().__init__(parent)
        self.spacecraft, self.folder = spacecraft, folder
        self.sha256: str | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["xs"])
        row = QHBoxLayout()
        self.check = QCheckBox(spacecraft)
        self.check.setToolTip(f"Fly {spacecraft}'s flight software in the same run, from its own program.")
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Its program")
        self.path_edit.setAccessibleName(f"Program of {spacecraft}")
        self.browse = QPushButton("Browse...")
        self.browse.clicked.connect(self._on_browse)
        row.addWidget(self.check)
        row.addWidget(self.path_edit, 1)
        row.addWidget(self.browse)
        layout.addLayout(row)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.path_edit.setText(str(program) if program is not None else "")
        self.check.toggled.connect(self._on_changed)
        self.path_edit.textChanged.connect(self._on_changed)
        self._on_changed()

    def _on_browse(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, f"The flight-software program of {self.spacecraft}",
                                                self.path_edit.text().strip() or str(self.folder or file_places.home()))
        if chosen:
            self.path_edit.setText(chosen)

    def path(self) -> Path:
        return Path(self.path_edit.text().strip()).expanduser()

    def read(self) -> str:
        """Hashes the program again; the reason it cannot run, or ""."""
        from ..sil.contract import SilError
        from ..sil.runner import check_binary, file_sha256

        self.sha256 = None
        if not self.path_edit.text().strip():
            return f"No program for {self.spacecraft}: build its export, or choose one with Browse..."
        try:
            self.sha256 = file_sha256(check_binary(self.path()))
        except (SilError, OSError) as exc:
            return str(exc)
        return ""

    def _on_changed(self) -> None:
        on = self.check.isChecked()
        for widget in (self.path_edit, self.browse, self.note):
            widget.setVisible(on)
        problem = self.read() if on else ""
        self.note.setText(problem or (f"SHA-256 {self.sha256}" if on else ""))
        if problem:
            set_role(self.note, tone="critical")
        else:
            set_role(self.note, role="mono", tone="secondary")
        self.changed.emit()

    def needs_trust(self) -> bool:
        from ..fil.build import built_by_app

        return self.check.isChecked() and self.sha256 is not None and not built_by_app(self.path())


class OtherPrograms(QWidget):
    """The lines, and one tick for the programs the app did not build."""

    changed = Signal()

    def __init__(self, folders: dict[str, Path | None], program_of: Callable[[Path | None], Path | None],
                 parent: QWidget | None = None):
        """``folders``: each spacecraft's export folder; ``program_of``
        gives the program built from one."""
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.lines = [_ProgramLine(name, folder, program_of(folder)) for name, folder in folders.items()]
        self.trust = QCheckBox("I trust these programs: they run on this computer with my user's rights.")
        for line in self.lines:
            layout.addWidget(line)
            line.changed.connect(self._on_changed)
        layout.addWidget(self.trust)
        self.trust.toggled.connect(lambda _checked: self.changed.emit())
        self._on_changed()

    def _on_changed(self) -> None:
        self.trust.setChecked(False)  # another program needs a new agreement
        self.trust.setVisible(any(line.needs_trust() for line in self.lines))
        self.changed.emit()

    def refusal(self) -> str:
        """Why Run cannot start these programs now, or "". Hashes each
        again first: a rebuilt one needs a new tick."""
        for line in self.lines:
            if not line.check.isChecked():
                continue
            before = line.sha256
            problem = line.read()
            if problem or line.sha256 != before:
                line._on_changed()
            if problem:
                line.path_edit.setFocus()
                return problem
        if any(line.needs_trust() for line in self.lines) and not self.trust.isChecked():
            self.trust.setFocus()
            return "Tick \"I trust these programs\" under Also fly to run them."
        return ""

    def programs(self) -> tuple:
        """The ticked ones as :class:`..sil.runner.OtherProgram`."""
        from ..sil.runner import OtherProgram

        return tuple(OtherProgram(line.spacecraft, str(line.path().resolve()), line.sha256)
                     for line in self.lines if line.check.isChecked())

    def to_text(self) -> str:
        """The choices for the settings file (without the trust)."""
        return json.dumps({line.spacecraft: line.path_edit.text().strip() for line in self.lines
                           if line.check.isChecked()})

    def set_text(self, text: str) -> None:
        """The choices :meth:`to_text` kept; a program that is gone is not
        ticked again."""
        try:
            kept = json.loads(text or "{}")
        except ValueError:
            return
        for line in self.lines:
            program = kept.get(line.spacecraft) if isinstance(kept, dict) else None
            if isinstance(program, str) and Path(program).is_file():
                line.path_edit.setText(program)
                line.check.setChecked(True)
