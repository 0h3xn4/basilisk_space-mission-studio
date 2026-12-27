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
"""Pieces of a wrapping row of fields (``widgets.flow_row``): a field
with its label, and fields that a line break must not part."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from .theme import SPACE


def labelled(text: str, field: QWidget) -> QWidget:
    """``field`` after its label, as one piece of a wrapping row."""
    label = QLabel(text)
    label.setBuddy(field)
    return together(label, field)


def together(*widgets: QWidget) -> QWidget:
    """``widgets`` side by side, never parted by a line break."""
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(SPACE["sm"])
    for widget in widgets:
        row.addWidget(widget)
    return holder
