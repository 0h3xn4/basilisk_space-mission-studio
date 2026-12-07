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
"""One action on every computed number: **How was this computed?**
(``docs/developer/transparency-design.md`` section 5.4, slice TR-R1a-14,
decision TR-21).

:func:`install` gives a widget that shows a number:

- the context-menu item **How was this computed?**;
- a provider: a function that gives the number's
  :class:`gui.calculation_panel.Explanation`, or None;
- a show function: what opens the Trace panel with it (a page's
  ``calculation_requested.emit``).

The window's command **View › How Was This Computed?** (``Ctrl+Shift+I``)
asks the focused widget, or the nearest of its parents that has a
provider (:func:`explanation_for`).

A 16 px Lucide ``calculator`` icon shows in the widget's top right corner
while the pointer is over it or it has the focus, and hides otherwise
(the design's "calm by default", section 7); a click on it is the action.
It takes no focus, so the Tab order does not change. A table passes
``icon=False``: the icon of a whole table says nothing about a cell.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QAction, QPainter
from PySide6.QtWidgets import QWidget

from .theme import SPACE, icon

ACTION_TEXT = "How was this computed?"
SHORTCUT = "Ctrl+Shift+I"
CARD_TIP = "Click: how this was computed"  # a card's tooltip (design section 7)
ICON = "calculator"  # Lucide, bundled (design section 9.1, TR-R1a-14)
ICON_SIZE = 16  # [px]
_PROVIDER = "_sms_trace_provider"
_SHOW = "_sms_trace_show"
_ICON = "_sms_trace_icon"


class TraceIcon(QWidget):
    """The 16 px icon of the action, painted each time so that it takes the
    theme's colour at once (as ``value_sheet._Mark``); a click on it is the
    action. It takes no focus."""

    clicked = Signal()

    def __init__(self, text: str, parent: QWidget) -> None:
        super().__init__(parent)
        self._icon = icon(ICON, "text.secondary")
        self.setFixedSize(ICON_SIZE, ICON_SIZE)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the widget keeps the focus and the Tab order
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(f"{text} ({SHORTCUT})")
        self.setAccessibleName(text)

    def iconSize(self):  # noqa: N802 -- as a tool button names it
        return self.size()

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        self._icon.paint(painter, self.rect())
        painter.end()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
            event.accept()

    def click(self) -> None:
        self.clicked.emit()


class _Hint(QObject):
    """Shows the widget's icon on hover or focus, hides it otherwise, and
    keeps it in the top right corner."""

    def __init__(self, widget: QWidget, button: TraceIcon) -> None:
        super().__init__(widget)
        self._widget, self._button = widget, button
        widget.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 -- Qt's name
        kind = event.type()
        if kind in (QEvent.Type.Enter, QEvent.Type.FocusIn):
            self._place()
            self._button.show()
            self._button.raise_()
        elif kind in (QEvent.Type.Leave, QEvent.Type.FocusOut):
            widget = self._widget
            self._button.setVisible(widget.underMouse() if kind == QEvent.Type.FocusOut else widget.hasFocus())
        elif kind == QEvent.Type.Resize:
            self._place()
        return False

    def _place(self) -> None:
        self._button.move(self._widget.width() - self._button.width() - SPACE["xs"], SPACE["xs"])


def icon_of(widget: QWidget) -> TraceIcon | None:
    """The hover icon :func:`install` gave ``widget``, or None."""
    return getattr(widget, _ICON, None)


def install(widget: QWidget, provider: Callable[[], object], show: Callable[[object], None],
            text: str = ACTION_TEXT, tip: bool = True, icon_shown: bool = True) -> QAction:
    """Give ``widget`` the action (module docstring). ``provider()`` gives
    an ``Explanation`` or None; ``show(explanation)`` opens it. Returns the
    context-menu action (``text``, for example "Why this value?"). ``tip``
    False keeps the widget's own tooltip (one that already says it).
    ``icon_shown`` False gives no hover icon (a table)."""
    setattr(widget, _PROVIDER, provider)
    setattr(widget, _SHOW, show)
    action = QAction(text, widget)  # no shortcut of its own: the window's command has Ctrl+Shift+I
    action.setToolTip(f"{text} ({SHORTCUT})")
    action.triggered.connect(lambda _checked=False: request(widget))
    widget.addAction(action)
    if widget.contextMenuPolicy() in (Qt.ContextMenuPolicy.DefaultContextMenu, Qt.ContextMenuPolicy.NoContextMenu):
        widget.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
    own = widget.toolTip()
    if tip and SHORTCUT not in own:
        widget.setToolTip(f"{own}\n{text} ({SHORTCUT})" if own else f"{text} ({SHORTCUT})")
    if icon_shown and getattr(widget, _ICON, None) is None:
        button = TraceIcon(text, widget)
        button.clicked.connect(lambda: request(widget))
        button.hide()  # until the pointer is over the widget or it has the focus
        setattr(widget, _ICON, button)
        _Hint(widget, button)
    return action


def _owner(widget: QWidget | None) -> QWidget | None:
    while widget is not None and getattr(widget, _PROVIDER, None) is None:
        widget = widget.parentWidget()
    return widget


def owner_of(widget: QWidget | None) -> QWidget | None:
    """``widget``, or its nearest parent, that has the action; None when
    none has (the Inspector follows the number selected, TR-R1a-22)."""
    return _owner(widget)


def explanation_for(widget: QWidget | None):
    """The explanation of ``widget``'s number, or of its nearest parent's
    with a provider; None when there is none."""
    owner = _owner(widget)
    return None if owner is None else getattr(owner, _PROVIDER)()


def request(widget: QWidget | None) -> bool:
    """Open the explanation of ``widget``'s number; False when it has none."""
    owner = _owner(widget)
    explanation = None if owner is None else getattr(owner, _PROVIDER)()
    if explanation is None:
        return False
    getattr(owner, _SHOW)(explanation)
    return True


def has_action(widget: QWidget) -> bool:
    """True when ``widget`` has the action (for the coverage test)."""
    return getattr(widget, _PROVIDER, None) is not None
