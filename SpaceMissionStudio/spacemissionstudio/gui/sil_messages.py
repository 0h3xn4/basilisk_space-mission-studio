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

"""The **Commands and events** tab of the SIL comparison panel (FSW review
slice SW-19): what the run sent the flight software and what the program
reported, in the order of time. The rows come from
``sil.commands.message_rows``, which needs no interface."""

from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..sil.commands import MESSAGE_HEADERS, message_rows
from .data_table import DataTable, Row
from .theme import SPACE

_EMPTY = "The run sent no command and the program reported no event."


class SilMessagesPage(QWidget):
    """The table; Ctrl+C copies the selected rows."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["xs"], 0, 0)
        self.table = DataTable(_EMPTY)
        layout.addWidget(self.table)

    def show_report(self, report) -> bool:
        """The messages of ``report`` (a SilReport, or None); whether there
        are any (the tab is hidden without)."""
        rows = [] if report is None else message_rows(report.commands, report.events, report.events_left_out)
        if not rows:
            self.table.clear(_EMPTY)
            return False
        self.table.set_table(MESSAGE_HEADERS, [Row(cells=cells) for cells in rows], numeric=(0,), stretch=4)
        return True
