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

"""The parts of Home's Start column (home screen review 2026-12):

* :class:`StartCard`: the one primary start action. With a recent
  scenario it is **Continue** (the scenario opened or saved last, its
  folder, its last save and what it is); at first start it is **Start
  here** (the starter template and one instruction).
* :class:`RecoveredWorkCard`: after a crash, the unsaved work the autosave
  kept, with Restore and Discard. It replaced the modal box at start-up.
* :class:`RecentDelegate`: a recent scenario in three lines (name; folder
  and last save; what it is) and its pin.
* :class:`LearnSection`: the manual, the shortcuts and the palette, folded,
  with Hide.

They only show and ask; ``LoadScenarioWidget`` (Home) and ``MainWindow``
act on their signals.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QRect, QSize, Qt, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QStyle, QStyledItemDelegate, QVBoxLayout,
                               QWidget)

from . import theme
from .flow_layout import FlowLayout
from .theme import SPACE, icon, set_role, ui_font

# The data roles of a recent scenario's list item (the text stays "name\nfolder · saved").
PATH_ROLE = Qt.ItemDataRole.UserRole  # str: the file
MISSING_ROLE = Qt.ItemDataRole.UserRole + 1  # bool: the file is gone
SUMMARY_ROLE = Qt.ItemDataRole.UserRole + 2  # str: what the scenario is ("" until read)
PINNED_ROLE = Qt.ItemDataRole.UserRole + 3  # bool: pinned

STARTER_TEMPLATE = "22_starter_first_leo_satellite.json"  # the README's first step, and Start here's
STARTER_HINT = "Open it, then press Run (Ctrl+R). The Results area opens when the run ends."
CONTINUE_KEYS = "Ctrl+Shift+O"  # Continue, from any area (free in the registry)


def _label(text: str = "", role: str | None = None, tone: str | None = None) -> QLabel:
    label = set_role(QLabel(text), role=role, tone=tone)
    label.setWordWrap(True)
    return label


class StartCard(QFrame):
    """Continue the last scenario, or (no recent scenario) start with the
    starter template: the largest item on Home, its button the accent
    while no scenario is open."""

    open_requested = Signal(object)  # Path: the scenario (Continue) or the starter template (Start here)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        set_role(self, role="card")
        self.setObjectName("homeStartCard")
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["xs"])
        self.title_label = _label(role="section-title")
        self.name_label = _label(role="heading")
        self.name_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.where_label = _label(tone="secondary")
        self.summary_label = _label(tone="secondary")
        self.hint_label = _label(tone="secondary")
        for label in (self.title_label, self.name_label, self.where_label, self.summary_label, self.hint_label):
            layout.addWidget(label)
        layout.addSpacing(SPACE["xs"])
        self.button = QPushButton()
        self._icon, self._primary = "", True
        self.button.clicked.connect(self._on_clicked)
        self.button.installEventFilter(self)  # Enter clicks it (not autoDefault: that makes it a default button)
        layout.addWidget(self.button, 0, Qt.AlignmentFlag.AlignLeft)
        self.path: Path | None = None
        self.mode = ""  # "continue" or "start"

    def show_continue(self, path: Path, where: str, summary: str) -> None:
        """Continue with ``path``: its name, ``where`` (folder and last
        save) and ``summary`` (what it is; "" until read)."""
        self.mode, self.path = "continue", Path(path)
        self.title_label.setText("Continue")
        self.name_label.setText(self.path.name)
        self.where_label.setText(where)
        self.set_summary(summary)
        self.hint_label.setVisible(False)
        self.button.setText("Continue")
        self._show_icon("history")
        self.button.setToolTip(f"Open {self.path} again (Enter on Home, {CONTINUE_KEYS} anywhere)")
        self.button.setAccessibleName(f"Continue with {self.path.name}")

    def show_starter(self, path: Path, name: str, summary: str) -> None:
        """No recent scenario: Start here, with the starter template and the one instruction."""
        self.mode, self.path = "start", Path(path)
        self.title_label.setText("Start here")
        self.name_label.setText(name)
        self.where_label.setText("A ready-to-run template: its values work as shipped.")
        self.set_summary(summary)
        self.hint_label.setText(STARTER_HINT)
        self.hint_label.setVisible(True)
        self.button.setText("Open the starter mission")
        self._show_icon("rocket")
        self.button.setToolTip(f"Open '{name}' (Enter on Home)")
        self.button.setAccessibleName("Open the starter mission")

    def set_summary(self, summary: str) -> None:
        self.summary_label.setText(summary)
        self.summary_label.setVisible(bool(summary))

    def set_primary(self, primary: bool) -> None:
        self._primary = primary
        set_role(self.button, variant="primary" if primary else "secondary")
        self._show_icon(self._icon)

    def _show_icon(self, name: str) -> None:
        """The button's icon, in the colour of its text: white on white, it was not to be seen once a scenario was
        open (LK-9)."""
        self._icon = name
        if name:
            self.button.setIcon(icon(name, "text.on_accent" if self._primary else "text.primary"))

    def _on_clicked(self) -> None:
        if self.path is not None:
            self.open_requested.emit(self.path)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 -- Qt's name
        if (watched is self.button and event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)):
            self.button.click()
            return True
        return super().eventFilter(watched, event)


class RecoveredWorkCard(QFrame):
    """After a crash: the unsaved work the autosave kept (rule 5 of the
    review). Restore opens it as unsaved; Discard deletes the copy."""

    restore_requested = Signal()
    discard_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        set_role(self, role="card")
        self.setObjectName("homeRecoveredWork")
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["xs"])
        title_row = QHBoxLayout()
        title_row.setSpacing(SPACE["sm"])
        mark = QLabel()
        mark.setPixmap(icon("triangle-alert", "status.caution").pixmap(16, 16))  # [px]
        title_row.addWidget(mark)
        title_row.addWidget(_label("Recovered work", role="heading"), 1)
        layout.addLayout(title_row)
        self.text_label = _label(tone="secondary")
        layout.addWidget(self.text_label)
        layout.addSpacing(SPACE["xs"])
        buttons = QWidget()
        row = FlowLayout(buttons, spacing=SPACE["xs"])
        self.restore_button = QPushButton("Restore")
        self.restore_button.setToolTip("Open the recovered changes as an unsaved scenario; save them to keep them")
        self.restore_button.clicked.connect(self.restore_requested)
        self.discard_button = QPushButton("Discard")
        self.discard_button.setToolTip("Delete the recovered copy; the scenario file stays as it was last saved")
        self.discard_button.clicked.connect(self.discard_requested)
        row.addWidget(self.restore_button)
        row.addWidget(self.discard_button)
        layout.addWidget(buttons)
        self.setVisible(False)

    def show_recovery(self, label: str, saved_at_utc: str) -> None:
        self.text_label.setText(f"SpaceMissionStudio did not close cleanly. Unsaved changes to {label} were "
                                f"autosaved at {saved_at_utc}.")
        self.setVisible(True)

    def set_primary(self, primary: bool) -> None:
        set_role(self.restore_button, variant="primary" if primary else "secondary")


class RecentDelegate(QStyledItemDelegate):
    """A recent scenario: its name; its folder and last save; what it is;
    and at the right its pin (shown while pinned, or under the pointer).
    A click on the pin pins or unpins (:meth:`pin_rect`)."""

    PIN_SIZE = 16  # [px] Lucide in the UI
    _LINE = 1.4  # [-] line height over the font size

    def _lines(self, index) -> list[tuple[str, object, str]]:
        name, _sep, where = (index.data(Qt.ItemDataRole.DisplayRole) or "").partition("\n")
        lines = [(name, ui_font("body", "medium"), "text.primary"), (where, ui_font("small"), "text.secondary")]
        summary = index.data(SUMMARY_ROLE) or ""
        if summary:
            lines.append((summary, ui_font("small"), "text.secondary"))
        return lines

    def sizeHint(self, option, index) -> QSize:  # noqa: N802 -- Qt's name
        height = sum(round(font.pixelSize() * self._LINE) for _text, font, _token in self._lines(index))
        return QSize(option.rect.width(), height + 2 * SPACE["sm"])

    def pin_rect(self, rect: QRect) -> QRect:
        """Where the pin is in an item's ``rect``."""
        size = self.PIN_SIZE
        return QRect(rect.right() - SPACE["sm"] - size, rect.top() + SPACE["sm"], size, size)

    def paint(self, painter, option, index) -> None:
        self.initStyleOption(option, index)
        item_icon = QIcon(option.icon)  # a copy: the option's own is cleared below
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        option.text = ""
        option.icon = QIcon()
        style = option.widget.style() if option.widget is not None else None
        if style is not None:
            style.drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)
        rect = option.rect.adjusted(SPACE["sm"], SPACE["sm"], -SPACE["sm"], -SPACE["sm"])
        painter.save()
        icon_size = self.PIN_SIZE
        item_icon.paint(painter, QRect(rect.left(), rect.top(), icon_size, icon_size))
        pinned = bool(index.data(PINNED_ROLE))
        if pinned or hovered:
            pin = icon("pin-off" if pinned and hovered else "pin", "text.secondary" if pinned else "text.muted")
            pin.paint(painter, self.pin_rect(option.rect))
        left = rect.left() + icon_size + SPACE["sm"]
        width = rect.right() - left - icon_size - SPACE["sm"]
        top = rect.top()
        for text, font, token in self._lines(index):
            height = round(font.pixelSize() * self._LINE)  # [px]
            painter.setFont(font)
            painter.setPen(theme.colour(token))
            line = QRect(left, top, width, height)
            painter.drawText(line, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                             painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, line.width()))
            top += height
        painter.restore()


class LearnSection(QWidget):
    """Tutorials and help, out of the way (rule 3 of the review): folded
    under one line, with Hide. A command button per action given to
    :meth:`set_actions` (the manual, the shortcuts, the palette)."""

    hide_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("homeLearn")
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["xs"])
        header = QHBoxLayout()
        header.setSpacing(SPACE["sm"])
        from PySide6.QtWidgets import QToolButton

        self.toggle = QToolButton()
        self.toggle.setText("Learn")
        self.toggle.setCheckable(True)
        self.toggle.setAutoRaise(True)
        self.toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.toggle.setAccessibleName("Learn")
        self.toggle.setToolTip("The user manual, the keyboard shortcuts and the command palette")
        self.toggle.toggled.connect(self.set_open)
        header.addWidget(self.toggle)
        header.addStretch(1)
        self.hide_button = QPushButton("Hide")
        set_role(self.hide_button, variant="ghost")
        self.hide_button.setToolTip("Hide Learn on Home; Settings › Start and files shows it again")
        self.hide_button.clicked.connect(self.hide_requested)
        header.addWidget(self.hide_button)
        column.addLayout(header)
        self.body = QWidget()
        self._body_layout = QVBoxLayout(self.body)
        self._body_layout.setContentsMargins(SPACE["lg"], 0, 0, 0)
        self._body_layout.setSpacing(SPACE["xs"])
        column.addWidget(self.body)
        self.buttons: list[QPushButton] = []
        self.set_open(False)

    def set_actions(self, actions: list[QAction]) -> None:
        """A ghost button per action, its shortcut in its tooltip."""
        for action in actions:
            button = QPushButton(action.text().replace("&", "").rstrip("."))
            set_role(button, variant="ghost")
            keys = action.shortcut().toString(action.shortcut().SequenceFormat.NativeText)
            button.setToolTip(f"{action.toolTip() or action.text()}" + (f" ({keys})" if keys else ""))
            if not action.icon().isNull():
                button.setIcon(action.icon())
            button.clicked.connect(action.trigger)
            self._body_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
            self.buttons.append(button)

    def set_open(self, opened: bool) -> None:
        self.toggle.blockSignals(True)
        self.toggle.setChecked(opened)
        self.toggle.blockSignals(False)
        self.toggle.setArrowType(Qt.ArrowType.DownArrow if opened else Qt.ArrowType.RightArrow)
        self.body.setVisible(opened)

    def is_open(self) -> bool:
        return self.toggle.isChecked()


def is_pin_click(delegate: RecentDelegate, item_rect: QRect, event) -> bool:
    """Whether the mouse ``event`` fell on the pin of an item at ``item_rect``."""
    return (event.type() in (QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonPress)
            and delegate.pin_rect(item_rect).adjusted(-SPACE["xs"], -SPACE["xs"], SPACE["xs"], SPACE["xs"])
            .contains(event.position().toPoint()))
