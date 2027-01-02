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

"""The main window's action registry, every command in one place (UI
overhaul plan §5.1).

A command is a :class:`QAction` with an id (``"file.save"``), a category
for the command palette ("File", "Run", ...), the area of the navigation
rail it belongs to, and old names the palette also finds it by. The
command palette, the menu bar (gui.menu_bar), the shortcut list and every
tooltip are generated from here, so they cannot disagree. The window owns
the actions, so their shortcuts work from every area, whether the menu bar
is shown or hidden.

A user can give any command one more shortcut of their own (Settings ›
Keyboard, :meth:`ActionRegistry.set_own_keys`). The command's own keys keep
working, so the manual and every text that names a key stay true.
"""

from __future__ import annotations

import weakref
from dataclasses import dataclass, field
from typing import Union
from collections.abc import Callable, Iterable, Iterator, Sequence

from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import QWidget

# The areas of the navigation rail (gui.shell.RAIL_AREAS, then Settings and
# Help), and "global" for commands that belong to the whole window (the
# palette, undo, the panels). The five subject workspaces (model to comms,
# workspaces review 2026-12) are areas already, so their commands have an
# area before their workspace is on the rail.
AREAS = ("home", "scenario", "run", "results", "model", "orbit", "attitude", "power", "comms", "thermal",
         "software", "timeline", "reports", "settings", "help", "global")

Keys = Union[str, QKeySequence, QKeySequence.StandardKey]


@dataclass
class Command:
    """One registered command."""

    id: str
    action: QAction
    category: str  # the palette's group: "File", "Run", "View", ...
    area: str  # one of AREAS
    tip: str = ""  # what it does, without the shortcut
    keywords: tuple[str, ...] = field(default_factory=tuple)  # older names the palette also matches
    unavailable: str = ""  # why it is disabled now (ActionRegistry.set_available); "" when it is not
    built_in: tuple[QKeySequence, ...] = ()  # the app's own shortcuts of the command
    own: str = ""  # the shortcut the user added, as Qt writes it in a file ("Ctrl+F9"); "" for none

    @property
    def label(self) -> str:
        """The action's text without its mnemonic ampersand."""
        return self.action.text().replace("&", "")

    @property
    def keys(self) -> str:
        """Its first shortcut as shown ("Ctrl+S"): a standard key binds
        several on some platforms, the first is the one to learn."""
        return self.action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)

    @property
    def all_keys(self) -> str:
        """Its first shortcut, then the user's own ("Ctrl+S, F9")."""
        own = native_keys(self.own)
        return ", ".join(keys for keys in (self.keys, own if own != self.keys else "") if keys)


def native_keys(keys: str) -> str:
    """``keys`` ("Ctrl+F9", as written in a file) as this system shows them."""
    portable = QKeySequence(keys, QKeySequence.SequenceFormat.PortableText)
    return portable.toString(QKeySequence.SequenceFormat.NativeText)


def tooltip_text(label: str, keys: str, tip: str, unavailable: str = "") -> str:
    """ "Save (Ctrl+S)", then why it is disabled now (``unavailable``),
    then what it does, each on a line of its own."""
    title = f"{label} ({keys})" if keys else label
    return "\n".join(line for line in (title, unavailable, tip) if line)


def _sequences(keys: Keys | Sequence[Keys] | None) -> list[QKeySequence]:
    if keys is None:
        return []
    if isinstance(keys, (str, QKeySequence, QKeySequence.StandardKey)):
        keys = [keys]
    sequences: list[QKeySequence] = []
    for key in keys:
        if isinstance(key, QKeySequence.StandardKey):
            sequences.extend(QKeySequence.keyBindings(key))
        else:
            sequences.append(QKeySequence(key))
    return sequences


class ActionRegistry:
    """The window's commands, in the order they were added."""

    def __init__(self, owner: QWidget) -> None:
        # Weakly: the window holds the registry, and a cycle through the
        # window leaves it to the garbage collector, which may run only
        # after Qt WebEngine has shut down (a segfault at exit).
        self._owner = weakref.ref(owner)
        self._commands: dict[str, Command] = {}
        self._reserved: dict[str, tuple] = {}  # command id -> (text, handler, options) until adopt()
        self._own: dict[str, str] = {}  # command id -> the user's own shortcut (set_own_keys)

    def add(self, command_id: str, text: str, handler: Callable[..., object] | None = None, *,
            category: str, area: str, tip: str = "", shortcut: Keys | Sequence[Keys] | None = None,
            qicon: QIcon | None = None, checkable: bool = False, checked: bool = False,
            keywords: Iterable[str] = (), action: QAction | None = None,
            on_window: bool = True) -> QAction:
        """Register a command and return its action: a new :class:`QAction`
        owned by the window, or ``action`` (for one Qt makes, such as a
        dock's toggle, or a view's own). ``handler`` is connected to
        ``triggered``, or to ``toggled`` for a checkable action.
        ``on_window`` False leaves a view's action where it is, so its
        shortcut keeps working only inside that view."""
        if command_id in self._commands:
            raise ValueError(f"command {command_id!r} is registered twice")
        if area not in AREAS:
            raise ValueError(f"unknown area {area!r}")
        owner = self._owner()
        if action is None:
            action = QAction(text, owner)
        else:
            action.setText(text)
        if qicon is not None:
            action.setIcon(qicon)
        if checkable:
            action.setCheckable(True)
            action.setChecked(checked)
        sequences = _sequences(shortcut)
        if sequences:
            action.setShortcuts(sequences)
        action.setObjectName(command_id)
        if handler is not None:
            (action.toggled if checkable else action.triggered).connect(handler)
        if on_window:
            # On the window, so the shortcut works in every area, the menu bar hidden too.
            owner.addAction(action)
        command = Command(command_id, action, category, area, tip, tuple(keywords),
                          built_in=tuple(action.shortcuts()))
        self._commands[command_id] = command
        for earlier in [c for c in self if c.own and c is not command]:
            if QKeySequence(earlier.own, QKeySequence.SequenceFormat.PortableText) in command.built_in:
                self._apply_own_key(earlier)  # the app's own shortcut wins
        self._apply_own_key(command)
        return action

    def reserve(self, command_id: str, text: str, handler: Callable[..., object] | None = None,
                **options) -> QAction:
        """Register a command whose action a view makes later: its place
        (in the registry's order and in the menus) and its text now, held by
        a disabled stand-in action; :meth:`adopt` puts the view's action in
        its place. The window shows Home before it builds the views (start-up
        review 2026-12, START-1). ``options`` are those of :meth:`add`."""
        stand_in = self.add(command_id, text, handler, **options)
        stand_in.setEnabled(False)
        self._reserved[command_id] = (text, handler, options)
        return stand_in

    def adopt(self, command_id: str, action: QAction, **changes) -> QAction:
        """Put ``action`` in the place :meth:`reserve` kept for
        ``command_id``: registered as :meth:`add` would have registered it,
        in the same place of the registry and of every menu that holds the
        stand-in, which goes. ``changes``: the text or options of
        :meth:`add` that only the view's action knows (its own text, its
        tooltip)."""
        text, handler, options = self._reserved.pop(command_id)
        text = changes.pop("text", text)
        options = {**options, **changes}
        position = list(self._commands).index(command_id)
        stand_in = self._commands.pop(command_id).action
        self.add(command_id, text, handler, action=action, **options)
        items = list(self._commands.items())
        items.insert(position, items.pop())  # back in the stand-in's place
        self._commands = dict(items)
        owner = self._owner()
        for holder in stand_in.associatedObjects():
            if isinstance(holder, QWidget) and holder is not owner:  # a menu: the action where the stand-in was
                holder.insertAction(stand_in, action)
                holder.removeAction(stand_in)
        if owner is not None:
            owner.removeAction(stand_in)
        stand_in.deleteLater()
        return action

    def reserved(self) -> list[str]:
        """The commands still waiting for their view's action (:meth:`adopt`)."""
        return list(self._reserved)

    # -- the user's own shortcuts --------------------------------------------------------------------
    def set_own_keys(self, own: dict[str, str]) -> None:
        """Give each command of ``own`` (its id -> the keys) that shortcut
        besides the app's, and take the earlier own ones away. A command
        added later gets its own when it is added."""
        self._own = {}
        for command in self:
            self._apply_own_key(command)  # every earlier one goes first: a key can move to another command
        self._own = dict(own)
        for command in self:
            self._apply_own_key(command)

    def _apply_own_key(self, command: Command) -> None:
        """``command`` with the app's shortcuts and the user's, unless
        another command has those keys: the app's shortcut wins (a later
        version can bind a key that a user took before)."""
        keys = self._own.get(command.id, "")
        if keys and self.holder_of(QKeySequence(keys, QKeySequence.SequenceFormat.PortableText), command.id):
            keys = ""
        if keys != command.own:
            command.own = keys
            own = [QKeySequence(keys, QKeySequence.SequenceFormat.PortableText)] if keys else []
            command.action.setShortcuts([*command.built_in, *own])
        self.refresh_tooltip(command.id)

    def holder_of(self, sequence: QKeySequence, except_id: str = "") -> Command | None:
        """The command that ``sequence`` runs, other than ``except_id``."""
        return next((command for command in self if command.id != except_id
                     and (sequence in command.built_in or sequence in command.action.shortcuts())), None)

    def refresh_tooltip(self, command_id: str, tip: str | None = None) -> None:
        """Write the tooltip again from the label, shortcut and ``tip`` (the
        stored one when None), e.g. after the text changed."""
        command = self._commands[command_id]
        if tip is not None:
            command.tip = tip
        command.action.setToolTip(tooltip_text(command.label, command.keys, command.tip, command.unavailable))

    def set_available(self, command_id: str, reason: str = "") -> None:
        """Enable the command (``reason`` empty) or disable it and say why:
        its tooltip and its palette entry give ``reason`` (UI audit UI-55)."""
        command = self._commands[command_id]
        command.action.setEnabled(not reason)
        if reason != command.unavailable:
            command.unavailable = reason
            self.refresh_tooltip(command_id)

    def __contains__(self, command_id: str) -> bool:
        return command_id in self._commands

    def __getitem__(self, command_id: str) -> Command:
        return self._commands[command_id]

    def __iter__(self) -> Iterator[Command]:
        return iter(self._commands.values())

    def action(self, command_id: str) -> QAction:
        return self._commands[command_id].action

    def command_of(self, action: QAction) -> Command | None:
        return next((command for command in self if command.action is action), None)

    def in_area(self, area: str) -> list[Command]:
        return [command for command in self if command.area == area]

    def shortcut_rows(self) -> list[tuple[str, str, str]]:
        """(category, command, shortcut) of every command with a shortcut,
        by category, each category's commands in the order they were added:
        the Keyboard list in Settings."""
        rows = [(command.category, command.label, command.all_keys) for command in self if command.keys]
        return sorted(rows, key=lambda row: row[0])
