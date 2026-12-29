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
"""What the ground link of a run does (docs/models/ground-link.md): its state,
its counters, each kind of packet and each command.

:class:`GroundLinkView` shows ``ground_link.report.LinkReport``, one for each
spacecraft. Results › Ground Link has one for the run shown
(:class:`GroundLinkResults`), Run › Run one for the run that goes on
(:class:`GroundLinkLive`), which also shows the values of the packet chosen.
The live one asks the link four times each second; the run does not wait for
it, because the link in C++ gives a copy.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..ground_link.report import LinkReport
from .badges import ACCENT, MUTED, SUCCESS, WARNING, StatusBadge
from .data_table import DataTable, Row
from .theme import PAGE_INSET, SPACE, set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, EmptyState

_ADDRESS = "127.0.0.1"
_POLL_MS = 250  # [ms] between two looks at the link of the run that goes on
#: The state's badge and its word.
_STATES = {
    "waiting": (WARNING, "Waiting"),
    "connected": (SUCCESS, "Connected"),
    "sending": (ACCENT, "Sending"),
    "repeating": (ACCENT, "Repeating"),
    "closed": (MUTED, "Closed"),
}
_ACCEPTED = ("circle-check", "status.normal", "status.normal.text")
_REFUSED = ("circle-x", "status.critical", "status.critical.text")
_PACKET_HEADERS = ["APID", "Packet", "Every", "Sent", "Last at [s]"]
_COMMAND_HEADERS = ["Time [s]", "Command", "Arguments", "Result"]
_VALUE_HEADERS = ["Value", "Now", "Unit", "What it is"]


def state_text(report: LinkReport) -> str:
    """What is beside the state's word: where the link is."""
    if report.port is None:
        return "The run repeats the commands of another run, without a ground tool."
    where = f"{_ADDRESS}, port {report.port}, {report.transport.upper()}"
    return f"Start the ground tool. It connects to {where}." if report.state == "waiting" else where


def every_text(interval_s: float | None) -> str:
    """How often a packet goes out, in the time of the simulation."""
    return "when there is one" if interval_s is None else "each step" if interval_s == 0.0 else f"{interval_s:g} s"


def lost_text(before: LinkReport, now: LinkReport) -> str:
    """Why the ground tool that was connected ``before`` is not ``now``; "" while nothing changed."""
    if before.state != "connected" or now.state != "waiting":
        return ""
    at_s = max((packet.last_s for packet in now.packets if packet.last_s is not None), default=0.0)
    if now.closed_slow > before.closed_slow:
        return f"The ground tool read more slowly than the run sends. The link closed the connection at {at_s:g} s."
    if now.closed_invalid > before.closed_invalid:
        return f"The ground tool sent bytes that are no space packet. The link closed the connection at {at_s:g} s."
    return f"The ground tool closed the connection at {at_s:g} s. The run goes on, and it can connect again."


class GroundLinkView(QWidget):
    """The tables of one spacecraft's link, and a choice of the spacecraft."""

    start_now = Signal()  # do not wait any longer for a ground tool
    packet_chosen = Signal()

    def __init__(self, live: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.live = live
        self.reports: list[LinkReport] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        self.spacecraft_row = QWidget()
        form = QFormLayout(self.spacecraft_row)
        form.setContentsMargins(0, 0, 0, 0)
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("Each spacecraft has a link of its own, on a port of its own.")
        self.spacecraft_combo.currentIndexChanged.connect(lambda _index: self._show())
        form.addRow("Spacecraft shown", self.spacecraft_combo)
        layout.addWidget(self.spacecraft_row)
        state_row = QHBoxLayout()
        state_row.setSpacing(SPACE["sm"])
        self.state_badge = StatusBadge(MUTED, "")
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        self.start_button = QPushButton("Start without it")
        self.start_button.setToolTip("Start the run now. A ground tool can still connect while it goes on.")
        self.start_button.clicked.connect(self.start_now)
        state_row.addWidget(self.state_badge)
        state_row.addWidget(self.state_label, 1)
        state_row.addWidget(self.start_button)
        layout.addLayout(state_row)
        self.start_button.setVisible(False)
        self.counters = ValueSheet()
        layout.addWidget(self.counters)
        self.notes = NoteList("warning")
        layout.addWidget(self.notes)
        layout.addWidget(set_role(QLabel("Packets"), role="heading"))
        self.packets = DataTable("The first step makes the first packets.")
        self.packets.set_fit_width()
        self.packets.view.setAccessibleName("Packets")
        layout.addWidget(self.packets, 2)
        self.values_label = set_role(QLabel(), role="heading")
        self.values = DataTable("The run has not made this packet yet.")
        self.values.set_fit_width()
        self.values.view.setAccessibleName("Values of the packet")
        layout.addWidget(self.values_label)
        layout.addWidget(self.values, 2)
        self.values_label.setVisible(live)
        self.values.setVisible(live)
        if live:
            self.packets.set_single_pick()
            self.packets.row_chosen.connect(lambda _row: self.packet_chosen.emit())
        layout.addWidget(set_role(QLabel("Commands"), role="heading"))
        self.commands = DataTable("No command came." if not live else "No command has come yet.")
        self.commands.set_fit_width()
        self.commands.view.setAccessibleName("Commands")
        layout.addWidget(self.commands, 1)

    # -- what it shows ------------------------------------------------------------------------
    def show_reports(self, reports: list[LinkReport]) -> None:
        names = [report.spacecraft for report in reports]
        if names != [report.spacecraft for report in self.reports]:
            shown = self.spacecraft_combo.currentText()
            self.spacecraft_combo.blockSignals(True)
            self.spacecraft_combo.clear()
            self.spacecraft_combo.addItems(names)
            if shown in names:
                self.spacecraft_combo.setCurrentText(shown)
            self.spacecraft_combo.blockSignals(False)
        self.spacecraft_row.setVisible(len(names) > 1)
        self.reports = list(reports)
        self._show()

    @property
    def report(self) -> LinkReport | None:
        """The one of the spacecraft chosen."""
        index = self.spacecraft_combo.currentIndex()
        return self.reports[index] if 0 <= index < len(self.reports) else None

    def _show(self) -> None:
        report = self.report
        self._show_state()
        if report is None:
            for table in (self.packets, self.commands, self.values):
                table.clear()
            return
        self.counters.update_values([("Packets sent", f"{report.packets_sent:,}", ""),
                                     ("Packets not sent", f"{report.packets_not_sent:,}", ""),
                                     ("Commands accepted", f"{report.commands_accepted:,}", ""),
                                     ("Commands refused", f"{report.commands_refused:,}", "")])
        if not self.live:
            self.notes.set_notes(report.notes)
        self.packets.update_table(_PACKET_HEADERS, [
            Row([f"0x{packet.apid:03X}", packet.name, every_text(packet.interval_s), f"{packet.sent:,}",
                 "-" if packet.last_s is None else f"{packet.last_s:,.1f}"]) for packet in report.packets],
            numeric=(3, 4), stretch=1, code=(0,))
        more = len(report.commands) != self.commands.row_count()
        self.commands.update_table(_COMMAND_HEADERS, [
            Row([f"{command.time_s:,.1f}", command.name, ", ".join(command.arguments),
                 f"Refused: {command.refused}" if command.refused else "Accepted"],
                marks={3: _REFUSED if command.refused else _ACCEPTED}) for command in report.commands],
            numeric=(0,), stretch=3)
        if more:
            self.commands.view.scrollToBottom()
        if self.live and self.packets.chosen_row() is None and report.packets:
            self.packets.view.selectRow(0)

    def _show_state(self) -> None:
        report = self.report
        self.start_button.setVisible(self.live and report is not None and report.state == "waiting"
                                     and not any(packet.last_s is not None for packet in report.packets))
        if report is None:
            self.state_badge.set_status(MUTED, "Off")
            self.state_label.setText("The simulation is being built." if self.live else "")
            return
        if self.state_badge.text() != _STATES[report.state][1]:
            self.state_badge.set_status(*_STATES[report.state])
        self.state_label.setText(state_text(report))

    # -- the values of a packet ------------------------------------------------------------------
    @property
    def chosen_packet(self) -> tuple[str, int] | None:
        """The spacecraft and the APID of the packet chosen."""
        report, row = self.report, self.packets.chosen_row()
        return (report.spacecraft, report.packets[row].apid) if report is not None and row is not None else None

    def show_values(self, values: list) -> None:
        """The values of the packet chosen (``GroundLinkSession.values``)."""
        row = self.packets.chosen_row()
        if self.report is None or row is None:
            return
        packet = self.report.packets[row]
        self.values_label.setText(f"Last {packet.name}, APID 0x{packet.apid:03X}")
        if values:
            self.values.update_table(_VALUE_HEADERS, [Row([value.name, text, value.unit or "", value.text])
                                                      for value, text in values], numeric=(1,), stretch=3)
        else:
            self.values.clear()


class GroundLinkLive(QWidget):
    """The link of the run that goes on, on Run › Run."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session = None  # the GroundLinkSession of the run
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(set_role(QLabel("Ground link of this run"), role="section-title"))
        self.view = GroundLinkView(live=True)
        self.view.setMinimumHeight(560)  # [px] each table at a readable height
        self.view.start_now.connect(self._start_now)
        self.view.packet_chosen.connect(self._show_values)
        layout.addWidget(self.view)
        self._lost: dict[str, list[str]] = {}
        self._timer = QTimer(self)
        self._timer.setInterval(_POLL_MS)
        self._timer.timeout.connect(self.look)
        self.setVisible(False)

    def start(self, session) -> None:
        """``session`` is the link of the run that starts."""
        self.session, self._lost = session, {}
        self.view.show_reports([])
        self.view.notes.set_notes([])
        self.setVisible(True)
        self._timer.start()

    def look(self) -> None:
        """Show what the link has done by now."""
        if self.session is None:
            return
        before = {report.spacecraft: report for report in self.view.reports}
        reports = self.session.reports()
        for report in reports:
            text = lost_text(before.get(report.spacecraft, report), report)
            if text:
                self._lost.setdefault(report.spacecraft, []).append(text)
        self.view.show_reports(reports)
        if self.view.report is not None:
            self.view.notes.set_notes(self._lost.get(self.view.report.spacecraft, []))
        self._show_values()

    def _show_values(self) -> None:
        chosen = self.view.chosen_packet
        if self.session is not None and chosen is not None:
            self.view.show_values(self.session.values(*chosen))

    def _start_now(self) -> None:
        if self.session is not None:
            self.session.start_now()

    def stop(self) -> None:
        """The run has ended: Results › Ground Link has the tables from now on."""
        self._timer.stop()
        self.session = None
        self.setVisible(False)


class GroundLinkResults(QWidget):
    """Results › Ground Link: what the link of the run shown did, and the record of its commands."""

    repeat_requested = Signal(list, str)  # [(spacecraft, record)] and the run's name

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, PAGE_INSET)
        self._run_name, self._folder = "", None
        self.empty = EmptyState("No ground link in this run", "Turn on the ground link on Run › Run to send a run's "
                                "telemetry to a ground tool.")
        outer.addWidget(self.empty)
        self.body = QWidget()
        layout = QVBoxLayout(self.body)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.record_label = set_role(QLabel(), tone="secondary")
        self.record_label.setWordWrap(True)
        self.folder_button = QPushButton("Open folder")
        self.folder_button.setToolTip("Open the folder with the record of the commands, a text file for each spacecraft.")
        self.folder_button.clicked.connect(self._open_folder)
        self.repeat_button = QPushButton("Repeat with these commands")
        self.repeat_button.setToolTip("Set the next run to repeat the commands of this one, each at its step. The same "
                                      "scenario gives the same results, bit for bit.")
        self.repeat_button.clicked.connect(self._repeat)
        row.addWidget(self.record_label, 1)
        row.addWidget(self.folder_button)
        row.addWidget(self.repeat_button)
        layout.addLayout(row)
        self.view = GroundLinkView()
        layout.addWidget(self.view, 1)
        outer.addWidget(self.body, 1)
        self.set_run([], "")

    def set_run(self, reports: list[LinkReport], run_name: str, folder: str | None = None) -> None:
        """``folder`` has the files with the commands, if the run wrote them."""
        self._run_name, self._folder = run_name, folder if folder and Path(folder).is_dir() else None
        self.empty.setVisible(not reports)
        self.body.setVisible(bool(reports))
        self.view.show_reports(reports)
        count = sum(report.record.count("\n") for report in reports)
        self.record_label.setText(f"{count:,} command{'s' * (count != 1)} took part in {run_name or 'this run'}. The scenario alone gives "
                                  "other results."
                                  if count else "No command took part in this run: its results are those of the scenario alone.")
        self.folder_button.setVisible(self._folder is not None and count > 0)
        self.repeat_button.setVisible(count > 0)

    def _open_folder(self) -> None:
        if self._folder is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._folder))

    def _repeat(self) -> None:
        self.repeat_requested.emit([(report.spacecraft, report.record) for report in self.view.reports if report.record],
                                   self._run_name)
