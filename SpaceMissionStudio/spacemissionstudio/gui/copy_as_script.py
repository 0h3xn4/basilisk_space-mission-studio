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
"""The **Copy as script** button of the analysis pages (release R3,
slices TR-R3-19 and TR-R3-20, decision TR-133): it puts the page's
analysis on the clipboard as a Python program
(:func:`engine.analysis_script.analysis_script`) and says so in a toast.
:func:`row` puts it at the end of a page's row without making the page
any wider: where the row has no room for it, it goes onto a line of its
own (decision TR-134)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QBoxLayout, QLayout, QPushButton, QWidget, QWidgetItem

from .feedback import report
from .widgets import set_off_reason

TEXT = "Copy as script"
NO_NUMBERS = "Off: there are no numbers to copy yet. Compute them on this page first."
TOOLTIP = ("Copy a Python program that gives these numbers again from the scenario's values and this page's "
           "options, with the Python API")


def turn(found: QPushButton, on: bool, reason: str = NO_NUMBERS) -> None:
    """Turn a **Copy as script** button on or off; off, its tooltip says
    why (``reason``) and what turns it on."""
    set_off_reason(found, on, reason)


def button(owner: QWidget, script: Callable[[], str | None]) -> QPushButton:
    """A **Copy as script** button for ``owner``: off until the page has
    numbers (the caller turns it on); a click copies ``script()`` (None:
    nothing to copy)."""
    found = QPushButton(TEXT)
    found.setToolTip(TOOLTIP)
    set_off_reason(found, False, NO_NUMBERS)

    def copy() -> None:
        text = script()
        if text is None:
            return
        QGuiApplication.clipboard().setText(text)
        report(owner, "Copied the script of this analysis: run it with the Python that has SpaceMissionStudio",
               kind="success")

    found.clicked.connect(copy)
    return found


class _TrailingRow(QLayout):
    """A row (``main``) and one widget after it: on the row's line where
    there is room, on a line of its own below it where there is not, so
    the widget adds nothing to the page's least width."""

    def __init__(self, main: QBoxLayout, trailing: QWidget) -> None:
        super().__init__()
        self.setContentsMargins(0, 0, 0, 0)
        self._main = main
        self.addChildLayout(main)
        self.addChildWidget(trailing)
        self._trailing = QWidgetItem(trailing)

    def _gap(self) -> int:  # [px]
        return max(self._main.spacing(), 0)

    def _shown(self) -> bool:
        return not self._trailing.isEmpty()

    def _fits(self, width: int) -> bool:  # width [px]
        if not self._shown():
            return True
        return width >= self._main.minimumSize().width() + self._gap() + self._trailing.sizeHint().width()

    def _main_height(self, width: int) -> int:  # width, height [px]
        if self._main.hasHeightForWidth():
            return self._main.heightForWidth(width)
        return self._main.sizeHint().height()

    def addItem(self, item) -> None:  # noqa: N802 -- Qt API name
        raise TypeError("the row and its widget are given when the layout is made")

    def count(self) -> int:
        return 2

    def itemAt(self, index: int):  # noqa: N802 -- Qt API name
        return (self._main, self._trailing)[index] if 0 <= index < 2 else None

    def takeAt(self, index: int):  # noqa: N802 -- Qt API name
        return None

    def expandingDirections(self):  # noqa: N802 -- Qt API name
        return Qt.Orientation.Horizontal

    def hasHeightForWidth(self) -> bool:  # noqa: N802 -- Qt API name
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 -- Qt API name
        trailing = self._trailing.sizeHint().height() if self._shown() else 0
        if self._fits(width):
            return max(self._main_height(width - self._gap() - self._trailing.sizeHint().width()
                                         if self._shown() else width), trailing)
        return self._main_height(width) + self._gap() + trailing

    def minimumSize(self) -> QSize:  # noqa: N802 -- Qt API name
        main = self._main.minimumSize()
        if not self._shown():
            return main
        trailing = self._trailing.minimumSize()
        return QSize(max(main.width(), trailing.width()), max(main.height(), trailing.height()))

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        main = self._main.sizeHint()
        if not self._shown():
            return main
        trailing = self._trailing.sizeHint()
        return QSize(main.width() + self._gap() + trailing.width(), max(main.height(), trailing.height()))

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802 -- Qt API name
        super().setGeometry(rect)
        if not self._shown():
            self._main.setGeometry(rect)
            return
        hint = self._trailing.sizeHint()
        if self._fits(rect.width()):
            self._main.setGeometry(QRect(rect.x(), rect.y(), rect.width() - self._gap() - hint.width(),
                                         rect.height()))
            self._trailing.setGeometry(QRect(rect.right() + 1 - hint.width(),
                                             rect.y() + (rect.height() - hint.height()) // 2,
                                             hint.width(), hint.height()))
            return
        height = self._main_height(rect.width())
        self._main.setGeometry(QRect(rect.x(), rect.y(), rect.width(), height))
        self._trailing.setGeometry(QRect(rect.right() + 1 - hint.width(), rect.y() + height + self._gap(),
                                         hint.width(), hint.height()))


def row(main: QBoxLayout, found: QPushButton) -> QLayout:
    """``main`` with the **Copy as script** button ``found`` at its end:
    the layout to add to the page in place of ``main``. Where the page
    is too narrow for both on one line, the button goes below the row,
    so it makes no page wider (decision TR-134)."""
    return _TrailingRow(main, found)
