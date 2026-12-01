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
provider (:func:`explanation_for`). Nothing is drawn on the number until
the user asks: the design's "calm by default".
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QWidget

ACTION_TEXT = "How was this computed?"
SHORTCUT = "Ctrl+Shift+I"
_PROVIDER = "_sms_trace_provider"
_SHOW = "_sms_trace_show"


def install(widget: QWidget, provider: Callable[[], object], show: Callable[[object], None],
            text: str = ACTION_TEXT, tip: bool = True) -> QAction:
    """Give ``widget`` the action (module docstring). ``provider()`` gives
    an ``Explanation`` or None; ``show(explanation)`` opens it. Returns the
    context-menu action (``text``, for example "Why this value?"). ``tip``
    False keeps the widget's own tooltip (one that already says it)."""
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
    return action


def _owner(widget: QWidget | None) -> QWidget | None:
    while widget is not None and getattr(widget, _PROVIDER, None) is None:
        widget = widget.parentWidget()
    return widget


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
