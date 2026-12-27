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
"""The question before a firmware project's own build commands run (FSW
review slice SW-20). The commands come from the scenario file, so the
user sees each of them and the folder first; Cancel is the default. The
agreement is kept on this computer (:mod:`..fil.recipe`), for exactly
these commands and this folder.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from .theme import set_role


class BuildCommandsDialog(QDialog):
    """Shows ``recipe`` (``fil.recipe.Recipe``) and ``folder``; accepted:
    the user lets the commands run."""

    def __init__(self, project_name: str, recipe, folder: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Build {project_name} with its own commands")
        layout = QVBoxLayout(self)
        note = QLabel("The project does not use the app's build. It runs these commands on this computer, with your "
                      "user's rights. The scenario file holds them: run them only if you trust where it comes from.")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.commands = QPlainTextEdit("\n".join(recipe.commands))
        self.commands.setReadOnly(True)
        self.commands.setAccessibleName("Build commands")
        layout.addWidget(self.commands)
        self.place = QLabel(f"They run in a copy of {folder} and make {recipe.program}.")
        self.place.setWordWrap(True)
        set_role(self.place, tone="secondary")
        layout.addWidget(self.place)
        self.remember = QCheckBox("Do not ask again for these commands and this folder on this computer")
        self.remember.setChecked(True)
        layout.addWidget(self.remember)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.run_button = buttons.addButton("Run the commands", QDialogButtonBox.ButtonRole.AcceptRole)
        self.run_button.setAutoDefault(False)
        cancel = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setDefault(True)
        cancel.setFocus()
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


def may_build(project, folder: Path, parent: QWidget | None = None) -> bool:
    """Whether ``project`` can be built: at once with the app's own build
    or an agreement kept, else the user's answer (kept with its tick)."""
    from ..fil import recipe as own_build

    recipe = own_build.Recipe.of(project.source)
    if recipe is None or own_build.agreed(recipe, folder):
        return True
    dialog = BuildCommandsDialog(project.name or project.id, recipe, folder, parent)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return False
    if dialog.remember.isChecked():
        own_build.agree(recipe, folder)
    return True
