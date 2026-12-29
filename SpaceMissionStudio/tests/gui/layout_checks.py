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

"""Text that is cut off, and widgets that overlap, in a shown window.

The checks of the visual comfort audit's probe (audit 2026-12 VC-*,
``audit/visual-comfort-2026-12/probes/probe_layout.py``), for tests:

- :func:`cut_off_text`: a label whose lines need more room than it has
  (a word-wrapped label shorter than its height for its width, a
  one-line label narrower than its text), a button or check box narrower
  than its text, a choice field narrower than its current choice.
- :func:`overlaps`: two visible sibling widgets that overlap by more
  than a few pixels (a form row drawn over the next one).
- :func:`never_still`: widgets that keep moving or changing size while
  nobody touches the window (a layout that works against itself).

A widget scrolled out of view, or hidden by its ancestors, is not cut
off: only what the user can see counts. Each returns one line per
problem, empty when there is none.
"""

from __future__ import annotations

import re

SLACK = 3  # [px] rounding of font metrics and frames: less than this is not a cut


def _visible_rect(widget):
    """The part of ``widget`` that its ancestors do not clip, in window
    coordinates."""
    from PySide6.QtCore import QRect

    rect = QRect(widget.mapTo(widget.window(), widget.rect().topLeft()), widget.size())
    parent = widget.parentWidget()
    while parent is not None and not parent.isWindow():
        rect = rect.intersected(QRect(parent.mapTo(parent.window(), parent.rect().topLeft()), parent.size()))
        parent = parent.parentWidget()
    return rect


def _plain(text: str) -> str:
    from PySide6.QtGui import QTextDocument

    if re.search(r"<[a-zA-Z/!][^>]*>", text):
        document = QTextDocument()
        document.setHtml(text)
        return document.toPlainText()
    return text


def _name(widget) -> str:
    parts, current = [], widget
    for _ in range(4):
        if current is None:
            break
        name = current.objectName()
        parts.append(type(current).__name__ + (f"#{name}" if name and not name.startswith("qt_") else ""))
        current = current.parentWidget()
    return " < ".join(parts)


def _shown(widget, root) -> bool:
    return widget.isVisible() and widget.isVisibleTo(root) and widget.width() > 0 and not _visible_rect(widget).isEmpty()


def cut_off_text(root) -> list[str]:
    """Every visible label, button, check box and choice field in
    ``root`` that cuts off its text."""
    from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QPushButton, QRadioButton

    found = []
    for widget in [root, *root.findChildren(QLabel), *root.findChildren(QPushButton), *root.findChildren(QCheckBox),
                   *root.findChildren(QRadioButton), *root.findChildren(QComboBox)]:
        if widget is root or not _shown(widget, root):
            continue
        metrics = widget.fontMetrics()
        if isinstance(widget, QLabel):
            if not widget.pixmap().isNull() or not _plain(widget.text()).strip():
                continue
            text = _plain(widget.text())
            if widget.wordWrap():
                needed, has = widget.heightForWidth(widget.width()), widget.height()
                if needed > has + SLACK:
                    found.append(f"{_name(widget)} {text[:60]!r}: needs {needed} px tall, has {has}")
            else:
                room = widget.contentsRect().width() - 2 * max(widget.margin(), 0) - max(widget.indent(), 0)
                needed = max(metrics.horizontalAdvance(line) for line in text.splitlines() or [text])
                if needed > room + SLACK:
                    found.append(f"{_name(widget)} {text[:60]!r}: needs {needed} px wide, has {room}")
        elif isinstance(widget, QComboBox):
            text = widget.currentText()
            if not text:
                continue
            room = widget.width() - widget.iconSize().width() * (widget.itemIcon(widget.currentIndex()).isNull() is False)
            needed = metrics.horizontalAdvance(text) + 32  # [px] the frame, padding and arrow
            if needed > room + SLACK:
                found.append(f"{_name(widget)} {text[:60]!r}: needs {needed} px wide, has {room}")
        else:
            text = widget.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
            if not text:
                continue
            needed, has = widget.sizeHint().width(), widget.width()
            if needed > has + SLACK:
                found.append(f"{_name(widget)} {text[:60]!r}: needs {needed} px wide, has {has}")
    return found


def overlaps(root) -> list[str]:
    """Every pair of visible sibling widgets in ``root`` that overlap
    (not the pages of a stack, Qt's own scroll bars or a toast)."""
    from PySide6.QtWidgets import QDockWidget, QScrollBar, QSizeGrip, QStackedLayout, QWidget

    found = []
    for parent in [root, *root.findChildren(QWidget)]:
        if not parent.isVisible() or isinstance(parent.layout(), QStackedLayout) or isinstance(parent, QDockWidget):
            continue
        children = [child for child in parent.children()
                    if isinstance(child, QWidget) and child.isVisible() and not child.isWindow()
                    and child.property("role") != "toast" and child.width() > 2 and child.height() > 2
                    and not isinstance(child, (QScrollBar, QSizeGrip)) and not child.objectName().startswith("qt_")]
        for index, first in enumerate(children):
            for second in children[index + 1:]:
                common = first.geometry().intersected(second.geometry())
                if common.width() > SLACK and common.height() > SLACK:
                    found.append(f"{_name(first)} x {_name(second)}: {common.width()} x {common.height()} px")
    return found


def never_still(root, limit_s: float = 3.0, turns: int = 8) -> list[str]:
    """The visible widgets of ``root`` that keep moving or changing size
    without input: none as soon as nothing has moved in ``turns`` turns of
    the event loop in a row, so a layout may take its time to settle
    (at most ``limit_s`` [s]); the C++ pages' label column of 2.35.0 went
    35 px to the right every other turn, for ever."""
    import time

    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication, QWidget

    def places() -> dict:
        found = {}
        for widget in root.findChildren(QWidget):
            if widget.isVisible() and widget.window() is root.window():
                corner = widget.mapTo(root, QPoint(0, 0))
                found[widget] = (corner.x(), corner.y(), widget.width(), widget.height())
        return found

    until = time.monotonic() + limit_s
    while True:
        moved, before = {}, places()
        for _ in range(turns):
            QApplication.processEvents()
            time.sleep(0.001)  # [s] a timer of 1 ms is due too
            now = places()
            moved |= {widget: (before[widget], place) for widget, place in now.items()
                      if before.get(widget, place) != place}
            before = now
        if not moved or time.monotonic() > until:
            return [f"{_name(widget)}: (x, y, width, height) {old} -> {new} px" for widget, (old, new) in moved.items()]
