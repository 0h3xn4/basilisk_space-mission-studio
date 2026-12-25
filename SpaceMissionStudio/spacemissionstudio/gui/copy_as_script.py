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
(:func:`engine.analysis_script.analysis_script`) and says so in a toast."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QPushButton, QWidget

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
