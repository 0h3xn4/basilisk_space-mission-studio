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

"""Undo and redo for the 3D model editor (model editor review ME-02).

The editor's state is small (a ``SpacecraftModelConfig`` and the mounts of
the spacecraft's devices: names, numbers and paths, no mesh data), so each
step keeps a whole copy of it, a snapshot. :class:`SnapshotHistory` holds
the snapshots: :meth:`~SnapshotHistory.record` after each edit, then
:meth:`~SnapshotHistory.undo` and :meth:`~SnapshotHistory.redo` give the
state to show again.

Typing in one field gives one step, not one per key: an edit with the
same ``key`` as the step before it joins that step, until
:meth:`~SnapshotHistory.close_group` (the editor calls it when the focus
moves) or an edit with another key. An edit that changes nothing is not
a step. The history keeps at most :data:`UNDO_LIMIT` steps.

No Qt here: the editor owns the shortcuts, the buttons and the toast.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any

UNDO_LIMIT = 200  # [-] steps kept; the oldest goes first


@dataclass
class Snapshot:
    """One state of the editor. ``state`` is compared to tell whether an
    edit changed anything; ``extra`` (the selected part, records of
    imports) goes with it but is not compared."""

    state: Any
    extra: Any = None


@dataclass
class _Step:
    label: str  # what the edit did, e.g. "Delete bus"
    before: Snapshot  # the state before the edit
    key: Any = None  # edits with the same key join one step (typing)


@dataclass
class SnapshotHistory:
    """The undo and redo steps of one editor. ``current`` is the state
    shown now; each step keeps the state before it."""

    current: Snapshot
    limit: int = UNDO_LIMIT
    _undo: list = field(default_factory=list)
    _redo: list = field(default_factory=list)
    _open_key: Any = None  # the key the newest step can still take edits for

    @classmethod
    def start(cls, state, extra=None, limit: int = UNDO_LIMIT) -> SnapshotHistory:
        """A history whose first state is ``state`` (copied)."""
        return cls(Snapshot(copy.deepcopy(state), extra), limit)

    def record(self, label: str, state, extra=None, key=None) -> bool:
        """``state`` (copied) after an edit called ``label``. Returns whether
        it is a new step: False when nothing changed, or when it joins the
        step before (same ``key``, not None, and the group still open)."""
        if state == self.current.state:
            self.current = Snapshot(self.current.state, extra)
            return False
        joins = key is not None and key == self._open_key and bool(self._undo)
        snapshot = Snapshot(copy.deepcopy(state), extra)
        if not joins:
            self._undo.append(_Step(label, self.current, key))
            del self._undo[:-self.limit]
        self._redo.clear()
        self.current = snapshot
        self._open_key = key
        return not joins

    def close_group(self) -> None:
        """The next edit starts a step of its own, whatever its key."""
        self._open_key = None

    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo_label(self) -> str:
        """What Undo would take back ('' when nothing)."""
        return self._undo[-1].label if self._undo else ""

    def redo_label(self) -> str:
        """What Redo would do again ('' when nothing)."""
        return self._redo[-1].label if self._redo else ""

    def undo(self) -> Snapshot | None:
        """The state before the newest step (a copy to show), or None."""
        if not self._undo:
            return None
        step = self._undo.pop()
        self._redo.append(_Step(step.label, self.current, step.key))
        self.current = step.before
        self._open_key = None
        return _copy(self.current)

    def redo(self) -> Snapshot | None:
        """The state after the step just undone (a copy to show), or None."""
        if not self._redo:
            return None
        step = self._redo.pop()
        self._undo.append(_Step(step.label, self.current, step.key))
        self.current = step.before
        self._open_key = None
        return _copy(self.current)

    def replace_current(self, state, extra=None) -> None:
        """The state shown now is ``state`` (copied), with no step: after
        the editor showed a restored state again, which can round a value."""
        self.current = Snapshot(copy.deepcopy(state), extra)


def _copy(snapshot: Snapshot) -> Snapshot:
    """A copy of ``snapshot`` the editor can change without changing the history."""
    return Snapshot(copy.deepcopy(snapshot.state), snapshot.extra)
