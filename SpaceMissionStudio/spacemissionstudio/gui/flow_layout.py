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

"""FlowLayout: lays widgets out left to right and wraps onto new lines,
like text -- for rows of chips that must fit a narrow pane (Qt has no
built-in one; this follows Qt's own "Flow Layout" example)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QVBoxLayout, QWidgetItem


class CappedColumn(QVBoxLayout):
    """A column no wider than ``width`` [px] inside its margins, at the
    left of a wider page. A widget with a maximum width in a plain
    ``QVBoxLayout`` is not the same: Qt asks for its height at the page's
    width, where its texts wrap onto fewer lines, and then cuts their last
    lines off (LK-13)."""

    def __init__(self, width: int, parent=None):
        super().__init__(parent)
        self._width = width

    def _inside(self, width: int) -> int:
        margins = self.contentsMargins()
        return min(width, self._width + margins.left() + margins.right())

    def heightForWidth(self, width: int) -> int:  # noqa: N802 -- Qt API name
        return super().heightForWidth(self._inside(width))

    def minimumHeightForWidth(self, width: int) -> int:  # noqa: N802 -- Qt API name
        return super().minimumHeightForWidth(self._inside(width))

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802 -- Qt API name
        super().setGeometry(QRect(rect.x(), rect.y(), self._inside(rect.width()), rect.height()))


class FlowLayout(QLayout):
    """The widgets of a line stand at its middle, so that a label reads at
    the level of the button beside it (LK-2). ``level``: every widget of a
    line as tall as the tallest one in it (a row of cards)."""

    def __init__(self, parent=None, spacing: int = 6, level: bool = False):
        super().__init__(parent)
        self._level = level
        self._items: list = []
        self._spacing = spacing  # [px]
        # width -> height [px]: Qt asks again and again while it lays out a
        # page (300 times as a run's results were shown, M6a); kept until
        # the layout is invalidated (an item added, shown, hidden or resized).
        self._heights: dict = {}
        self.setContentsMargins(0, 0, 0, 0)

    def invalidate(self) -> None:
        self._heights.clear()
        super().invalidate()

    def addItem(self, item) -> None:  # noqa: N802 -- Qt API name
        self._heights.clear()
        self._items.append(item)

    def addWidget(self, widget) -> None:  # noqa: N802 -- Qt API name
        self.addChildWidget(widget)
        self.addItem(QWidgetItem(widget))

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802 -- Qt API name
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802 -- Qt API name
        self._heights.clear()
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):  # noqa: N802 -- Qt API name
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 -- Qt API name
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 -- Qt API name
        height = self._heights.get(width)
        if height is None:
            height = self._heights[width] = self._do_layout(QRect(0, 0, width, 0), apply=False)
        return height

    def setGeometry(self, rect) -> None:  # noqa: N802 -- Qt API name
        super().setGeometry(rect)
        self._do_layout(rect, apply=True)

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802 -- Qt API name
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def _do_layout(self, rect, apply: bool) -> int:
        margins = self.contentsMargins()
        area = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x, y, line_height = area.x(), area.y(), 0
        line: list = []  # (item, its place) of the line being filled

        def place() -> None:
            for item, rect in line if apply else ():
                if self._level:
                    item.setGeometry(QRect(rect.topLeft(), QSize(rect.width(), line_height)))
                else:
                    item.setGeometry(rect.translated(0, (line_height - rect.height()) // 2))
            line.clear()

        for item in self._items:
            if item.widget() is not None and not item.widget().isVisible() and item.widget().isHidden():
                continue
            hint = item.sizeHint()
            if x > area.x() and x + hint.width() > area.right() + 1:
                place()
                x, y = area.x(), y + line_height + self._spacing
                line_height = 0
            line.append((item, QRect(QPoint(x, y), hint)))
            x += hint.width() + self._spacing
            line_height = max(line_height, hint.height())
        place()
        return y + line_height - rect.y() + margins.bottom()
