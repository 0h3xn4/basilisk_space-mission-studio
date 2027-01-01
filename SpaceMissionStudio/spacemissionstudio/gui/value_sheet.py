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

"""ValueSheet: values laid out to be read, not a line of text.

A run of "a 6928.000 km, e 0.000000, i 97.5900 deg, RAAN ..." reads as
noise. A value sheet gives each quantity its own row: the name on the
left in the secondary tone, the number right-aligned in tabular figures
so digits line up, and the unit beside it. A title says what the values
are; a note under it says what the reader should know (a frame, a
source). Values can be selected and copied.

Use it wherever the GUI shows several values of one thing: a dialog that
compares two states, a summary, a popover. ``rows`` are
``(name, value, unit)``; an empty unit leaves the cell blank.

A sheet can also say where each value comes from (the Trace panel's
inputs): ``set_rows(..., sources=...)`` gives each row a source, drawn on
its own line under the row, so that a 320 px dock shows it without a
sideways scroll; ``actions`` puts a widget (a link button) at the end of
the row.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .theme import SPACE, numeric_font, set_role
from .widgets import layout_item_widget

Row = tuple[str, str, str]


def _looks_numeric(value: str) -> bool:
    return bool(re.match(r"^[-+\u2212]?(\d|\.\d)", value.strip()))


class ValueSheet(QWidget):
    """A titled sheet of ``(name, value, unit)`` rows (module docstring)."""

    def __init__(self, title: str = "", rows: Iterable[Row] = (), note: str = "", empty: str = "",
                 parent: QWidget | None = None, wrap: bool = False) -> None:
        super().__init__(parent)
        self.wrap = wrap  # text values wrap, left-aligned, in the room left (a narrow dock)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["xs"])
        self.title_label = set_role(QLabel(title, self), role="heading")  # a parent first: shown, it is no window
        self.title_label.setVisible(bool(title))
        column.addWidget(self.title_label)
        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(SPACE["md"])
        self.grid.setVerticalSpacing(SPACE["xs"])
        column.addLayout(self.grid)
        self.empty_label = set_role(QLabel(empty), tone="secondary")
        column.addWidget(self.empty_label)
        self.note_label = set_role(QLabel(note, self), role="caption")
        self.note_label.setVisible(bool(note))
        column.addWidget(self.note_label)
        column.addStretch(1)
        self.rows: list[Row] = []
        self.set_rows(rows)

    def set_rows(self, rows: Iterable[Row], tips: Iterable[str] = (), sources: Iterable[str] = (),
                 actions: Iterable[QWidget | None] = ()) -> None:
        """``rows`` of (name, value, unit); ``tips``, when given, a tooltip
        per row (where a value comes from), "" for none. ``sources``, when
        given, the source of each row, on a line of its own under it ("" for
        none); ``actions`` a widget per row (None for none) at its end."""
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()  # not drawn under the new rows until it is deleted
                item.widget().deleteLater()
        self.rows = [tuple(row) for row in rows]
        tips, sources, actions = list(tips), list(sources), list(actions)
        self.sources = [sources[i] if i < len(sources) else "" for i in range(len(self.rows))]
        self.source_labels: list[QLabel] = []
        self.value_labels: list[QLabel] = []  # per row, the label of its value
        line = 0
        for index, (name, value, unit) in enumerate(self.rows):
            name_label = set_role(QLabel(name), tone="secondary")
            value_label = QLabel(value)
            if _looks_numeric(value):  # tabular figures for numbers; a name ("fits", an envelope) reads as text
                value_label.setFont(numeric_font("body"))
                value_label.setProperty("smsNumeric", True)
            value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if self.wrap and not _looks_numeric(value):
                value_label.setWordWrap(True)
                value_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.value_labels.append(value_label)
            unit_label = set_role(QLabel(unit), tone="secondary")
            if index < len(tips) and tips[index]:
                name_label.setToolTip(tips[index])
                value_label.setToolTip(tips[index])
            self.grid.addWidget(name_label, line, 0)
            self.grid.addWidget(value_label, line, 1)
            self.grid.addWidget(unit_label, line, 2)
            action = actions[index] if index < len(actions) else None
            if action is not None:
                self.grid.addWidget(action, line, 3)
            line += 1
            if self.sources[index]:
                source = set_role(QLabel(self.sources[index]), tone="secondary")
                source.setWordWrap(True)
                source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                source.setContentsMargins(SPACE["md"], 0, 0, SPACE["xs"])
                self.grid.addWidget(source, line, 0, 1, 5)
                self.source_labels.append(source)
                line += 1
        # The room is left over on the right, values stay by their names; a
        # sheet that wraps gives it to its values.
        self.grid.setColumnStretch(1, 1 if self.wrap else 0)
        self.grid.setHorizontalSpacing(SPACE["sm"] if self.wrap else SPACE["md"])
        self.grid.setColumnStretch(4, 0 if self.wrap else 1)
        self.empty_label.setVisible(not self.rows and bool(self.empty_label.text()))

    def update_values(self, rows: Iterable[Row]) -> None:
        """Show ``rows`` like :meth:`set_rows` without tips, sources or
        actions; when each row keeps its name, unit and kind of value
        (number or text), only the values' texts change, which costs no
        new labels (the Pipeline page's module inspector, per click)."""
        rows = [tuple(row) for row in rows]
        same = (len(rows) == len(self.rows) and not any(self.sources)
                and all(old[0] == new[0] and old[2] == new[2] and _looks_numeric(old[1]) == _looks_numeric(new[1])
                        for old, new in zip(self.rows, rows)))
        if not same:
            self.set_rows(rows)
            return
        for label, (_name, value, _unit) in zip(self.value_labels, rows):
            label.setText(value)
        self.rows = rows

    def value(self, name: str) -> str:
        """The value shown for ``name`` ("" when there is none)."""
        return next((value for row_name, value, _unit in self.rows if row_name == name), "")

    def value_label(self, name: str) -> QLabel | None:
        """The label that shows the value of ``name`` (None when there is no such row)."""
        return next((label for (row_name, _v, _u), label in zip(self.rows, self.value_labels) if row_name == name),
                    None)

    def source(self, name: str) -> str:
        """The source shown for ``name`` ("" when there is none)."""
        return next((source for (row_name, _v, _u), source in zip(self.rows, self.sources) if row_name == name), "")

    def text(self) -> str:
        """The sheet as plain lines, "name: value unit (source)" (for
        copying, tests and screen readers)."""
        lines = [self.title_label.text()] if self.title_label.text() else []
        lines += [f"{name}: {value} {unit}".rstrip() + (f" ({source})" if source else "")
                  for (name, value, unit), source in zip(self.rows, self.sources)]
        if not self.rows and self.empty_label.text():
            lines.append(self.empty_label.text())
        if self.note_label.text():
            lines.append(self.note_label.text())
        return "\n".join(lines)


class ValueTable(QWidget):
    """A small read-only table of values with a title: a header row in the
    caption style, numbers right-aligned in tabular figures, text left.
    For a matrix (an inertia tensor) or a handful of rows (principal
    axes); a long or sortable list is a :class:`gui.data_table.DataTable`.
    ``numeric`` names the columns (by index) that hold numbers."""

    def __init__(self, title: str, headers: list[str], rows: Iterable[Iterable[str]] = (),
                 numeric: Iterable[int] = (), note: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["xs"])
        self.title_label = set_role(QLabel(title, self), role="heading")  # a parent first: shown, it is no window
        self.title_label.setVisible(bool(title))
        column.addWidget(self.title_label)
        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(SPACE["lg"])
        self.grid.setVerticalSpacing(SPACE["xs"])
        column.addLayout(self.grid)
        self.note_label = set_role(QLabel(note, self), role="caption")
        self.note_label.setVisible(bool(note))
        column.addWidget(self.note_label)
        self.headers = list(headers)
        self.numeric = set(numeric)
        self.rows: list[list[str]] = []
        self.set_rows(rows)

    def _align(self, index: int) -> Qt.AlignmentFlag:
        horizontal = Qt.AlignmentFlag.AlignRight if index in self.numeric else Qt.AlignmentFlag.AlignLeft
        return horizontal | Qt.AlignmentFlag.AlignVCenter

    def set_rows(self, rows: Iterable[Iterable[str]]) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.rows = [list(row) for row in rows]
        for index, header in enumerate(self.headers):
            label = set_role(QLabel(header), role="caption")
            label.setAlignment(self._align(index))
            self.grid.addWidget(label, 0, index)
        for row_index, row in enumerate(self.rows, start=1):
            for index, value in enumerate(row):
                label = QLabel(value)
                if index in self.numeric:
                    label.setFont(numeric_font("body"))
                elif index == 0:
                    set_role(label, tone="secondary")
                label.setAlignment(self._align(index))
                label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                self.grid.addWidget(label, row_index, index)
        self.grid.setColumnStretch(len(self.headers), 1)

    def wrap_column(self, index: int) -> None:
        """Let the values of column ``index`` wrap onto more lines, so a
        long text (a model's description) does not widen a narrow pane. The
        column takes the width that the others leave."""
        self.grid.setColumnStretch(len(self.headers), 0)
        self.grid.setColumnStretch(index, 1)
        for row in range(1, self.grid.rowCount()):
            widget = layout_item_widget(self.grid, row, index)
            if isinstance(widget, QLabel):
                widget.setWordWrap(True)

    def text(self) -> str:
        """The table as tab-separated lines, with its title."""
        lines = [self.title_label.text()] if self.title_label.text() else []
        lines += ["\t".join(self.headers)] + ["\t".join(row) for row in self.rows]
        return "\n".join(lines)


class FoldSection(QWidget):
    """A titled part that starts folded: a disclosure button with the title,
    and the body under it once opened. For what a reader may want but need
    not see at first (a template's "What to look at", details of a
    finding): the screen shows the gist, the rest is one click away."""

    def __init__(self, title: str, body: QWidget, folded: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from PySide6.QtWidgets import QToolButton

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["xs"])
        self.button = QToolButton()
        self.button.setText(title)
        self.button.setCheckable(True)
        self.button.setChecked(not folded)
        self.button.setAutoRaise(True)
        self.button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.button.setAccessibleName(title)
        self.button.toggled.connect(self.set_open)
        column.addWidget(self.button)
        self.body = body
        column.addWidget(body)
        self.set_open(not folded)

    def set_open(self, opened: bool) -> None:
        self.button.blockSignals(True)
        self.button.setChecked(opened)
        self.button.blockSignals(False)
        self.button.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
        self.body.setVisible(opened)

    def is_open(self) -> bool:
        return self.button.isChecked()


# kind: (Lucide icon, its ink, the text tone, the mark in ``text()``)
NOTE_KINDS = {
    "note": ("info", "text.secondary", "secondary", "-"),
    "warning": ("triangle-alert", "status.caution", None, "⚠"),
    "finding": ("circle-alert", "status.caution", None, "-"),
}
FOLD_AFTER = 4  # notes shown before "Show n more"


class _Mark(QWidget):
    """A 16 px icon painted each time, so it takes the theme's colour at once
    (``theme.icon`` reads its token when it paints)."""

    SIZE = 16  # [px]

    def __init__(self, name: str, ink: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from .theme import icon

        self._icon = icon(name, ink)
        self.setFixedSize(self.SIZE, self.SIZE)

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        from PySide6.QtGui import QPainter

        painter = QPainter(self)
        self._icon.paint(painter, self.rect())
        painter.end()


class NoteList(QWidget):
    """Notes, warnings or findings one per row, each behind its icon, the
    text wrapped beside it; never a block of dash-led lines. After
    :data:`FOLD_AFTER` notes the rest wait behind "Show n more", so a long
    list does not push the page down. ``empty`` is shown when there are no
    notes ("No design finding."); with no ``empty`` the list takes no room.
    ``text()`` gives every note as a line behind its mark, for copying and
    tests."""

    def __init__(self, kind: str = "note", notes: Iterable[str] = (), empty: str = "",
                 fold_after: int = FOLD_AFTER, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from PySide6.QtWidgets import QPushButton

        self.kind = kind
        self.empty = empty
        self.fold_after = fold_after
        self.notes: list[str] = []
        self.rows: list[QWidget] = []
        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(0, 0, 0, 0)
        self._column.setSpacing(SPACE["xs"])
        self.empty_label = set_role(QLabel(empty), tone="secondary")
        self.empty_label.setWordWrap(True)
        self._column.addWidget(self.empty_label)
        self.more_button = set_role(QPushButton(), variant="ghost")  # quiet: text, no frame
        self.more_button.setCheckable(True)
        self.more_button.toggled.connect(self._show_rows)
        self._column.addWidget(self.more_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.set_notes(notes)

    def set_notes(self, notes: Iterable[str]) -> None:
        for row in self.rows:
            self._column.removeWidget(row)
            row.deleteLater()
        self.notes = [str(note) for note in notes if str(note).strip()]
        icon_name, ink, tone, _mark = NOTE_KINDS[self.kind]
        self.rows = []
        for index, note in enumerate(self.notes):
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(SPACE["sm"])
            line.addWidget(_Mark(icon_name, ink), 0, Qt.AlignmentFlag.AlignTop)
            label = set_role(QLabel(note), tone=tone)
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            line.addWidget(label, 1)
            self._column.insertWidget(1 + index, row)
            self.rows.append(row)
        self.empty_label.setVisible(not self.notes and bool(self.empty))
        self.more_button.blockSignals(True)
        self.more_button.setChecked(False)
        self.more_button.blockSignals(False)
        self._show_rows(False)

    def _show_rows(self, all_shown: bool) -> None:
        hidden = max(len(self.rows) - self.fold_after, 0)
        for index, row in enumerate(self.rows):
            row.setVisible(all_shown or index < self.fold_after)
        self.more_button.setVisible(hidden > 0)
        self.more_button.setText("Show fewer" if all_shown else f"Show {hidden} more")

    # Qt's guess at the height of wrapped text lays it out narrow (four
    # lines for one): the list answers for the width it has, and asks its
    # layout again when that width changes (Results at 1280 x 720).
    _LAYOUT_WIDTH = 360  # [px] the width assumed before the list is laid out

    def _width(self) -> int:
        laid_out = self.testAttribute(Qt.WidgetAttribute.WA_Resized) or self.isVisible()
        return self.width() if laid_out else max(self.minimumWidth(), self._LAYOUT_WIDTH)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 -- Qt's name
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 -- Qt's name
        return self.layout().totalHeightForWidth(width)

    def sizeHint(self):  # noqa: N802 -- Qt's name
        hint = super().sizeHint()
        hint.setHeight(self.heightForWidth(self._width()))
        return hint

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self.updateGeometry()

    def text(self) -> str:
        if not self.notes:
            return self.empty
        mark = NOTE_KINDS[self.kind][3]
        return "\n".join(f"{mark} {note}" for note in self.notes)
