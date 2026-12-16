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
"""Tooltips that wrap (visual sweep VS-04).

Qt wraps a tooltip only when its text looks like rich text; a long plain
sentence became one line up to the screen's width, while rich-text
tooltips wrapped at about 80 average characters. :meth:`AppStyle.polish
<theme.style.AppStyle.polish>` hands Qt's tooltip label to :func:`prepare`,
which shows a long plain text as escaped rich text, so every long tooltip
wraps at the same width. Only that one label is watched, never the whole
application.
"""

from __future__ import annotations

import html

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import Qt as GuiQt  # Qt.mightBeRichText is in QtGui
from PySide6.QtWidgets import QLabel

WRAP_CHARS = 80  # a plain tooltip longer than this wraps like a rich-text one
TIP_LABEL_CLASS = "QTipLabel"  # Qt's tooltip label (PySide shows it as a QLabel)


def wrapped(text: str) -> str:
    """``text`` as the tooltip shows it: a plain text longer than
    :data:`WRAP_CHARS` as escaped rich text with its line breaks kept;
    shorter or rich text as it is."""
    if len(text) <= WRAP_CHARS or GuiQt.mightBeRichText(text):
        return text
    return "<qt>" + html.escape(text, quote=False).replace("\n", "<br>") + "</qt>"


def _wrap(label: QLabel) -> None:
    """Show ``label``'s text wrapped, at its new size, still on its screen."""
    text = label.text()
    shown = wrapped(text)
    if shown == text:
        return
    label.setText(shown)
    label.setWordWrap(True)
    top_left = label.pos()
    label.resize(label.sizeHint())
    screen = label.screen()
    if screen is None:
        return
    area = screen.availableGeometry()
    x = max(area.left(), min(top_left.x(), area.right() + 1 - label.width()))
    y = max(area.top(), min(top_left.y(), area.bottom() + 1 - label.height()))
    label.move(x, y)


class _Wrap(QObject):
    """Wraps the tooltip label's text whenever Qt sizes it for a new text."""

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 (Qt's name)
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Show) and isinstance(watched, QLabel):
            _wrap(watched)
        return False


_FILTER: list[_Wrap] = []  # one filter for every tooltip label


def prepare(widget) -> None:
    """Watch ``widget`` if it is Qt's tooltip label."""
    if widget.metaObject().className() != TIP_LABEL_CLASS:
        return
    if not _FILTER:
        _FILTER.append(_Wrap())
    widget.installEventFilter(_FILTER[0])
