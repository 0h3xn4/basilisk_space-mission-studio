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

"""What the link of a run to cFS does (docs/models/cfs.md): the state, the
messages, the commands and the events.

:class:`CfsView` shows a ``cfs.report.CfsReport``. Results › cFS has one for
the run shown (:class:`CfsResults`), Run › Run one for the run that goes on
(:class:`CfsLive`), which also shows the values of the message chosen and
sends commands. The run is in a process of its own, and sends its report four
times each second.
"""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTabWidget, QVBoxLayout, QWidget

from ..cfs.describe import values
from ..cfs.report import CfsReport
from .background_threads import FIRST_IMPORTS, start_detached
from .badges import MUTED, SUCCESS, WARNING, StatusBadge
from .data_table import DataTable, Row
from .theme import PAGE_INSET, SPACE, set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, EmptyState, connect_while_alive

_ACCEPTED = ("circle-check", "status.normal", "status.normal.text")
_REFUSED = ("circle-x", "status.critical", "status.critical.text")
_MESSAGE_HEADERS = ["ID", "Message", "Way", "Count", "Octets"]
_COMMAND_HEADERS = ["Time [s]", "Command", "Result"]
_CHANGE_HEADERS = ["Mode change", "The app [s]", "LC of cFS [s]", "Command [s]"]
_EVENT_HEADERS = ["Time [s]", "App", "Kind", "Text"]
_VALUE_HEADERS = ["Value", "Now", "Unit", "What it is"]
_NO_ANSWER_MS = 5000  # [ms] for a command to go through cFS and come back
#: Why the live view sends nothing now.
_NOT_YET = "Commands can go out when cFS is connected and the run has started."
_NOT_CONNECTED = "cFS is not connected in this run, so no command can come from it."
_REPEATS = "This run repeats the messages of a record, so no command can come from cFS."
_ALL_APPS = "All apps"


def state_of(report: CfsReport) -> tuple:
    """The kind of the badge, its word, and what is beside it."""
    if report.repeats:
        return SUCCESS, "Repeated", f"The messages of cFE {report.version} come from the record of a run of {report.repeats_run_of}"
    if report.problem:
        return WARNING, "Not connected", report.problem
    where = f"cFE {report.version}, port {report.command_port}, answer in {report.answer_s * 1e3:.1f} ms"
    if report.silent_since_s is not None:
        return WARNING, "No answer", f"No message from cFS for {report.silent_since_s:.0f} s. The run goes on. {where}"
    return SUCCESS, "Connected", where


def message_rows(report: CfsReport) -> list[tuple[int, Row]]:
    """(ID, row) of each kind of message, those to cFS first."""
    return [(each.id, Row([f"0x{each.id:04X}", each.name or "Another app", way, f"{each.count:,}", f"{each.octets:,}"]))
            for way, seen in (("To cFS", report.sent), ("From cFS", report.received)) for each in seen]


class CfsView(QWidget):
    """The tabs of one link."""

    message_chosen = Signal(object)  # the message ID, None for none

    def __init__(self, live: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.live = live
        self.report: CfsReport | None = None
        self._ids: list[int] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        state = QHBoxLayout()
        state.setSpacing(SPACE["sm"])
        self.state_badge = StatusBadge(MUTED, "")
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        state.addWidget(self.state_badge)
        state.addWidget(self.state_label, 1)
        layout.addLayout(state)
        self.notes = NoteList("warning")
        layout.addWidget(self.notes)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self.status = ValueSheet()
        self.tabs.addTab(_page(self.status, stretch=True), "Status")
        self.messages = _table("Messages", "No message yet.")
        self.values = _table("Values of the message", "Choose a message of the run.")
        self.values_label = set_role(QLabel(), role="heading")
        self.tabs.addTab(_page(self.messages, *((self.values_label, self.values) if live else ())), "Messages")
        self.commands = _table("Commands", "No command has come from cFS yet." if live else "No command came from cFS.")
        self.command_row = QWidget()
        self.tabs.addTab(_page(self.command_row, self.commands), "Commands")
        self.app_combo = ComboBox()
        self.app_combo.setToolTip("Show the events of one app of cFS.")
        self.app_combo.setAccessibleName("App")
        self.app_combo.addItem(_ALL_APPS)
        self.app_combo.currentIndexChanged.connect(lambda _index: self._show_events())
        self.events = _table("Events", "No event yet." if live else "No event came from cFS.")
        self.tabs.addTab(_page(self.app_combo, self.events), "Events")
        self.changes = _table("Mode changes", "No mode change yet.")
        self.tabs.addTab(_page(self.changes), "Mode changes")
        self.tabs.setTabVisible(self.tabs.count() - 1, False)
        self.command_row.setVisible(live)
        if live:
            self.messages.set_single_pick()
            self.messages.row_chosen.connect(lambda _row: self.message_chosen.emit(self.chosen_message))

    def clear(self, text: str) -> None:
        """No report yet; ``text`` says why."""
        self.report = None
        self.state_badge.set_status(MUTED, "Off")
        self.state_label.setText(text)
        self.notes.set_notes([])
        self.status.set_rows([])
        for table in (self.messages, self.values, self.commands, self.events, self.changes):
            table.clear()
        self.tabs.setTabVisible(self.tabs.count() - 1, False)

    def show_report(self, report: CfsReport) -> None:
        self.report = report
        kind, word, text = state_of(report)
        if self.state_badge.text() != word:
            self.state_badge.set_status(kind, word)
        self.state_label.setText(text)
        self.notes.set_notes([note for note in report.notes if _is_warning(note, report)])
        self.status.update_values(status_rows(report))
        rows = message_rows(report)
        self._ids = [number for number, _ in rows]
        self.messages.update_table(_MESSAGE_HEADERS, [row for _, row in rows], numeric=(3, 4), stretch=1, code=(0,))
        _fill(self.commands, _COMMAND_HEADERS, [
            Row([f"{each.time_s:,.1f}", each.meaning or each.text, each.result],
                marks={2: _ACCEPTED if each.result == "accepted" else _REFUSED}) for each in report.commands], stretch=1)
        self.changes.update_table(_CHANGE_HEADERS, [Row([each.text, *(
            "-" if at is None else f"{at:,.1f}" for at in (each.app_s, each.cfs_s, each.done_s))]) for each in report.changes],
            numeric=(1, 2, 3), stretch=0)
        self.tabs.setTabVisible(self.tabs.count() - 1, bool(report.changes))
        self._show_events()

    def _show_events(self) -> None:
        if self.report is None:
            return
        apps = [_ALL_APPS, *sorted({event.app for event in self.report.events})]
        if apps != [self.app_combo.itemText(k) for k in range(self.app_combo.count())]:
            shown = self.app_combo.currentText()
            self.app_combo.blockSignals(True)
            self.app_combo.clear()
            self.app_combo.addItems(apps)
            self.app_combo.setCurrentIndex(max(0, self.app_combo.findText(shown)))
            self.app_combo.blockSignals(False)
        app = self.app_combo.currentText()
        _fill(self.events, _EVENT_HEADERS, [Row([f"{each.time_s:,.1f}", each.app, each.kind, each.text])
                                            for each in self.report.events if app in (_ALL_APPS, each.app)], stretch=3)

    @property
    def chosen_message(self) -> int | None:
        row = self.messages.chosen_row()
        return self._ids[row] if row is not None and row < len(self._ids) else None

    def show_values(self, software, octets: str) -> None:
        """What the last message of the kind chosen has: ``octets`` as hexadecimal digits."""
        number = self.chosen_message
        if number is None:
            return
        found = values(software, number, bytes.fromhex(octets)) if octets else []
        self.values_label.setText(f"Last message 0x{number:04X}")
        self.values.set_empty_text("The app knows the values of its own messages only." if octets else "No message yet.")
        self.values.update_table(_VALUE_HEADERS, [Row([each.name, each.text, each.unit, each.description]) for each in found],
                                 numeric=(1,), stretch=3)


def _is_warning(note: str, report: CfsReport) -> bool:
    """Not what the badge says, nor what the user asked for in the scenario."""
    return note != report.problem and not note.startswith("No message from cFS in") and not note.endswith("the scenario says so.")


def status_rows(report: CfsReport) -> list[tuple]:
    """Name, value and unit of what the tab Status shows."""
    rows = [("Spacecraft", report.spacecraft, "")]
    if not report.problem:
        rows += [("Version of cFE", report.version, ""), ("Apps of cFS", f"{report.apps}", ""),
                 ("Time of cFS", "that of the scenario" if report.time_is_set else "its own", "")]
    rows += [("Messages to cFS", f"{sum(each.count for each in report.sent):,}", ""),
             ("Messages from cFS", f"{sum(each.count for each in report.received):,}", ""),
             ("Commands accepted", f"{report.accepted:,}", ""), ("Commands refused", f"{report.refused:,}", "")]
    if report.clock_ms:
        rows.append(("cFS minus run, at the last look", f"{report.clock_ms[-1][1]:+.2f}", "ms"))
    if report.paced and report.step_late.count:
        rows += [("Start of a step after its time, median", f"{report.step_late.median_ms:.2f}", "ms"),
                 ("Steps more than 1 ms late", f"{report.steps_late:,} of {report.step_late.count:,}", "")]
    return rows


class _Sender(QThread):
    """Sends one command, off the GUI thread: the first one loads Basilisk."""

    sent = Signal(str)  # why it was not sent, "" when it was

    def __init__(self, command: str, arguments: list, link, command_base: int) -> None:
        super().__init__()  # no parent: background_threads.start_detached
        self._what = (command, arguments, link, command_base)

    def _send(self, describe) -> None:
        describe.send(*self._what)

    def run(self) -> None:
        from ..cfs.errors import CfsError

        try:
            with FIRST_IMPORTS:
                from ..cfs import describe
            self._send(describe)
        except (CfsError, ImportError) as exc:
            self.sent.emit(str(exc))
            return
        self.sent.emit("")


class _PlanStarter(_Sender):
    """Starts the commands of the plan. This takes some seconds."""

    def __init__(self, link) -> None:
        super().__init__("", [], link, 0)

    def _send(self, describe) -> None:
        describe.start_plan(self._what[2])


class CfsLive(QWidget):
    """The link of the run that goes on, on Run › Run."""

    message_wanted = Signal(object)  # the message ID whose values are shown, None for none

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.software = None  # cfs.flight_software.FlightSoftware of the run, once it is built
        self.link = None  # its cfs.session.CfsLink
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(set_role(QLabel("cFS in this run"), role="section-title"))
        self.view = CfsView(live=True)
        self.view.setMinimumHeight(520)  # [px] each table at a readable height
        self.view.message_chosen.connect(self.message_wanted)
        layout.addWidget(self.view)
        row = QHBoxLayout(self.view.command_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.send_button = QPushButton("Send a command...")
        self.send_button.clicked.connect(self._choose)
        self.plan_button = QPushButton("Start the plan")
        self.plan_button.clicked.connect(self.start_plan)
        self.send_label = set_role(QLabel(), tone="secondary")
        self.send_label.setWordWrap(True)
        row.addWidget(self.send_button)
        row.addWidget(self.plan_button)
        row.addWidget(self.send_label, 1)
        self._waiting: tuple[str, int] | None = None  # the command sent, and how many had acted or not before it
        self._dialog = None  # where the user chooses a command
        self._off = ""  # why no command can go out; "" when it can
        self._set_off(_NOT_YET)
        self._no_answer = QTimer(self)
        self._no_answer.setSingleShot(True)
        self._no_answer.setInterval(_NO_ANSWER_MS)
        self._no_answer.timeout.connect(self._on_no_answer)
        self.setVisible(False)

    def start(self, link) -> None:
        """A run with ``link`` starts."""
        self.link, self.software, self._waiting = link, None, None
        self.view.clear("The simulation is being built.")
        self._set_off(_NOT_YET if link.repeat is None else _REPEATS)
        self.setVisible(True)

    def set_software(self, software) -> None:
        self.software = software

    def _set_off(self, why: str) -> None:
        """Both buttons are off because of ``why``, which stands beside them; "": they are on. A command that goes out
        before cFS sends on what the run needs is lost."""
        self._off = why
        self.send_button.setEnabled(not why)
        self.plan_button.setEnabled(not why)
        self.send_button.setToolTip(why or "Choose a command of the flight software and send it through cFS, as an app of cFS does.")
        self.plan_button.setToolTip(why or "The app SC of cFS loads the commands of the plan and starts them now. It leaves out those "
                                           "whose time is past. Your cFS must have the files for the plan.")
        self.send_label.setText(why)

    def show_seen(self, report: CfsReport, octets: str) -> None:
        """What the link has done by now."""
        self.view.show_report(report)
        if self._off == _NOT_YET and report.has_started:
            self._set_off(_NOT_CONNECTED if report.problem else "")
        if self.software is not None:
            self.view.show_values(self.software, octets)
        if self._waiting is not None and report.accepted + report.refused > self._waiting[1]:
            self._no_answer.stop()
            last = report.commands[-1] if report.commands else None
            self.send_label.setText(f"{self._waiting[0]}: {last.result}." if last is not None else "")
            self._waiting = None

    def stop(self) -> None:
        """The run has ended: Results › cFS has the tables from now on."""
        self._no_answer.stop()
        if self._dialog is not None:
            self._dialog.reject()  # nothing can take its command any more
        self.software = self._waiting = None
        self.setVisible(False)

    # -- one command ------------------------------------------------------------------------------
    def _choose(self) -> None:
        from .cfs_command_dialog import CfsCommandDialog

        if self.software is None:
            return
        self._dialog = dialog = CfsCommandDialog(self.software, self)
        chosen = dialog.exec()
        self._dialog = None
        if chosen:
            self.send(*dialog.choice())

    def send(self, command: str, arguments: list) -> None:
        """Send ``command`` through cFS. Its result comes with the next reports."""
        if self.software is None:
            return
        report = self.view.report
        self._waiting = (command, report.accepted + report.refused if report is not None else 0)
        sender = _Sender(command, arguments, self.link, self.software.command_base)
        connect_while_alive(sender.sent, self._on_sent)
        self.send_label.setText(f"{command}: sent at {time.strftime('%H:%M:%S')}.")
        self._no_answer.start()
        start_detached(sender)

    def start_plan(self) -> None:
        """SC starts the commands of the plan. Its events tell how it went."""
        if self.software is None:
            return
        starter = _PlanStarter(self.link)
        connect_while_alive(starter.sent, self._on_plan_started)
        self.plan_button.setEnabled(False)
        self.send_label.setText("cFS loads the commands of the plan...")
        start_detached(starter)

    def _on_plan_started(self, problem: str) -> None:
        self.plan_button.setEnabled(not self._off)
        self.send_label.setText(f"Not started: {problem}" if problem else "The plan is sent. The events of SC say whether it started.")

    def _on_sent(self, problem: str) -> None:
        if problem:
            self._waiting = None
            self._no_answer.stop()
            self.send_label.setText(f"Not sent: {problem}")

    def _on_no_answer(self) -> None:
        if self._waiting is not None:
            self.send_label.setText(f"{self._waiting[0]}: no answer in {_NO_ANSWER_MS // 1000} s. cFS may have lost it: look at "
                                    "its events.")
            self._waiting = None


class CfsResults(QWidget):
    """Results › cFS: what the link of the run shown did, and its record."""

    repeat_requested = Signal(str, str)  # the file with the messages, and the run's name

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, PAGE_INSET)
        self.empty = EmptyState("No cFS in this run", "Turn on NASA cFS on Run › Run to put the flight software of a run on "
                                "the Software Bus of a cFS.")
        outer.addWidget(self.empty)
        self.body = QWidget()
        layout = QVBoxLayout(self.body)
        layout.setContentsMargins(0, 0, 0, 0)
        self.record_label = set_role(QLabel(), tone="secondary")
        self.record_label.setWordWrap(True)
        self.folder_button = QPushButton("Open folder")
        self.folder_button.setToolTip("Open the folder with the record: cfs_messages.txt has each message, cfs_commands.txt the "
                                      "commands of cFS.")
        self.folder_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._record.parent))))
        self.repeat_button = QPushButton("Repeat without cFS")
        self.repeat_button.setToolTip("Set the next run to repeat the messages of cFS from the record, each at its step. The same "
                                      "scenario gives the same results, bit for bit, and quicker than real time.")
        self.repeat_button.clicked.connect(lambda: self.repeat_requested.emit(str(self._record), self._run_name))
        row = QHBoxLayout()
        row.addWidget(self.record_label, 1)
        row.addWidget(self.folder_button)
        row.addWidget(self.repeat_button)
        layout.addLayout(row)
        self._record, self._run_name = Path(), ""
        self.view = CfsView()
        layout.addWidget(self.view, 1)
        outer.addWidget(self.body, 1)
        self.set_run(None, "")

    def set_run(self, report: CfsReport | None, run_name: str) -> None:
        self.empty.setVisible(report is None)
        self.body.setVisible(report is not None)
        if report is None:
            self.view.clear("")
            return
        self.view.show_report(report)
        self._record, self._run_name = Path(report.record or report.repeats), run_name or "this run"
        there = self._record.is_file()
        self.folder_button.setVisible(there)
        self.repeat_button.setVisible(there and not report.problem)
        count = report.accepted
        gone = "" if there or not count else " Its record is not there any more, so the run cannot be repeated without cFS."
        self.record_label.setText(
            f"{count:,} command{'s' * (count != 1)} from cFS took part in {self._run_name}. The scenario alone gives other results.{gone}"
            if count else "No command from cFS took part in this run: its results are those of the scenario alone.")


def _table(name: str, empty: str) -> DataTable:
    table = DataTable(empty)
    table.set_fit_width()
    table.view.setAccessibleName(name)
    return table


def _page(*widgets: QWidget, stretch: bool = False) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, SPACE["sm"], 0, 0)
    layout.setSpacing(SPACE["sm"])
    for widget in widgets:
        layout.addWidget(widget, 1 if isinstance(widget, DataTable) else 0)
    if stretch:
        layout.addStretch(1)
    return page


def _fill(table: DataTable, headers: list[str], rows: list[Row], stretch: int) -> None:
    """The rows, with the newest in view when there are more than before."""
    more = len(rows) != table.row_count()
    table.update_table(headers, rows, numeric=(0,), stretch=stretch)
    if more:
        table.view.scrollToBottom()
