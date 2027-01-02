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
"""Settings › Keyboard: a shortcut of the user's own for any command, and
the list of every shortcut (:mod:`gui.settings_page`).

An own shortcut is one more: the app's keys keep working, so the manual
stays true (decision PREF-7). It needs Ctrl or a function key, and no other
command and no view may use it already; the note names what does.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import QCompleter, QKeySequenceEdit, QLineEdit, QPushButton

from . import preferences
from .actions import native_keys
from .data_table import DataTable, Row
from .theme import ROW_HEIGHT, set_role

_SHORTCUT_HEADERS = ("Category", "Command", "Shortcut")
_PORTABLE = QKeySequence.SequenceFormat.PortableText
# What the text fields of every page do with these keys.
_EDITING = (QKeySequence.StandardKey.Copy, QKeySequence.StandardKey.Cut, QKeySequence.StandardKey.Paste,
            QKeySequence.StandardKey.SelectAll)


def shortcut_problem(commands, window, command_id: str, sequence: QKeySequence) -> str:
    """Why ``sequence`` cannot be a user's shortcut of ``command_id``; "" when it can."""
    if sequence.isEmpty():
        return "Press the keys first."
    shown = sequence.toString(QKeySequence.SequenceFormat.NativeText)
    if sequence.count() > 1:
        return f"{shown} is more than one key combination."
    pressed = sequence[0]
    control = pressed.keyboardModifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier)
    if not control and not Qt.Key.Key_F1 <= pressed.key() <= Qt.Key.Key_F35:
        return f"{shown} alone would act while you type. Use Ctrl with a key, or a function key."
    if any(sequence in QKeySequence.keyBindings(key) for key in _EDITING):
        return f"{shown} edits text in every field."
    holder = commands.holder_of(sequence, command_id)
    if holder is not None:
        return f"{shown} already runs {holder.category} › {holder.label}."
    command = commands[command_id]
    if sequence in command.built_in:
        return f"{shown} already runs this command."
    for action in window.findChildren(QAction):
        if action is not command.action and sequence in action.shortcuts():
            return f"{shown} already does “{action.text().replace('&', '')}” in one of the views."
    if any(sequence in shortcut.keys() for shortcut in window.findChildren(QShortcut)):
        return f"{shown} already has a use in one of the views."
    return ""


class ShortcutSection:
    """The part of ``SettingsPage`` that builds and keeps the Keyboard section."""

    def _build_keyboard(self) -> None:
        form = self._form()
        self.command_edit = QLineEdit()
        self.command_edit.setPlaceholderText("Type part of its name")
        self.command_edit.setToolTip("The command that gets a shortcut of your own. Double-click a row of the list "
                                     "to choose it, or type part of any command's name.")
        self.command_edit.setAccessibleName("Command for your own shortcut")
        self.command_edit.textChanged.connect(self._on_shortcut_command)
        form.addRow("Command", self.command_edit)
        self.keys_edit = QKeySequenceEdit()
        self.keys_edit.setMaximumSequenceLength(1)
        self.keys_edit.setToolTip("Click here, then press the keys")
        self.keys_edit.setAccessibleName("Keys of your own shortcut")
        self.set_shortcut_button = QPushButton("Set")
        self.set_shortcut_button.setToolTip("Give the command this shortcut. The app's own shortcut keeps working.")
        self.set_shortcut_button.clicked.connect(self._set_shortcut)
        self.remove_shortcut_button = QPushButton("Remove")
        self.remove_shortcut_button.setToolTip("Take your own shortcut from this command")
        self.remove_shortcut_button.clicked.connect(self._remove_shortcut)
        form.addRow("Your shortcut", self._holder(self.keys_edit, self.set_shortcut_button,
                                                  self.remove_shortcut_button))
        self.shortcut_note = self._note(form)
        # A DataTable (UI-33): the columns fill the width, the last one the
        # rest; headings left; no grid lines; the keys in the monospace font.
        self.shortcuts_table = DataTable("No command has a shortcut.")
        self._layout.addWidget(self.shortcuts_table)
        self.shortcuts_table.view.doubleClicked.connect(self._on_shortcut_row)
        self._completing = 0  # how many commands the completer lists
        self.refresh_shortcuts()
        self._on_shortcut_command()

    def refresh_shortcuts(self) -> None:
        """The table, and the commands to choose from, again from the registry."""
        commands = self._commands()
        rows = commands.shortcut_rows() if commands is not None else []
        table = self.shortcuts_table
        table.set_table(_SHORTCUT_HEADERS, [Row(list(values)) for values in rows], stretch=len(_SHORTCUT_HEADERS) - 1,
                        code=(len(_SHORTCUT_HEADERS) - 1,))
        table.view.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        # Every row in view: the page scrolls, not the table.
        table.fit_rows()
        names = self._command_names()
        if len(names) != self._completing:
            self._completing = len(names)
            completer = QCompleter(sorted(names), self.command_edit)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            self.command_edit.setCompleter(completer)

    def _command_names(self) -> dict[str, str]:
        """ "File › Save" -> the command's id, of every command."""
        commands = self._commands()
        return {} if commands is None else {f"{c.category} › {c.label}": c.id for c in commands}

    def _shortcut_command(self) -> str:
        """The id of the command typed or chosen, "" for none."""
        typed = self.command_edit.text().strip().lower()
        return next((command_id for name, command_id in self._command_names().items() if name.lower() == typed), "")

    def choose_shortcut_command(self, command_id: str) -> None:
        """Put ``command_id`` into the Command field."""
        command = self._commands()[command_id]
        self.command_edit.setText(f"{command.category} › {command.label}")

    def _on_shortcut_row(self, index) -> None:
        table = self.shortcuts_table
        # The view can be sorted: its own model gives the row that is shown.
        texts = [str(index.sibling(index.row(), column).data() or "") for column in range(table.column_count())]
        self.command_edit.setText(f"{texts[0]} › {texts[1]}")
        self.keys_edit.setFocus()
        self.ensureWidgetVisible(self.command_edit)

    def _on_shortcut_command(self, _text: str = "") -> None:
        """Another command: its own shortcut, and what the buttons can do."""
        command_id = self._shortcut_command()
        command = self._commands()[command_id] if command_id else None
        self.keys_edit.setKeySequence(QKeySequence(command.own, _PORTABLE) if command else QKeySequence())
        for widget in (self.keys_edit, self.set_shortcut_button):
            widget.setEnabled(command is not None)
        self.remove_shortcut_button.setEnabled(command is not None and bool(command.own))
        set_role(self.shortcut_note, tone="secondary")
        built_in = native_keys(command.built_in[0].toString(_PORTABLE)) if command and command.built_in else ""
        self.shortcut_note.setText("" if command is None else
                                   f"The app's own shortcut is {built_in}. It keeps working." if built_in else
                                   "The app has no shortcut for this command.")

    def _set_shortcut(self) -> None:
        command_id, sequence = self._shortcut_command(), self.keys_edit.keySequence()
        problem = shortcut_problem(self._commands(), self.window(), command_id, sequence)
        if problem:
            set_role(self.shortcut_note, tone="critical")
            self.shortcut_note.setText(f"Not set: {problem}")
            return
        preferences.set_shortcut(command_id, sequence.toString(_PORTABLE))
        self._show_own_shortcut(command_id, f"{sequence.toString(QKeySequence.SequenceFormat.NativeText)} now runs "
                                            f"{self.command_edit.text()}.")

    def _remove_shortcut(self) -> None:
        command_id = self._shortcut_command()
        preferences.set_shortcut(command_id, "")
        self._show_own_shortcut(command_id, "Your shortcut is removed.")

    def _show_own_shortcut(self, command_id: str, said: str) -> None:
        self._use_own_shortcuts()
        self.refresh_shortcuts()
        self.choose_shortcut_command(command_id)
        self._on_shortcut_command()
        self.shortcut_note.setText(said)

    def _use_own_shortcuts(self) -> list[str]:
        """Give the registry the shortcuts kept. Returns the commands of
        this version whose shortcut it did not take."""
        commands = self._commands()
        if commands is None:
            return []
        own = preferences.shortcuts()
        commands.set_own_keys(own)
        return [commands[command_id].label for command_id in own
                if command_id in commands and not commands[command_id].own]
