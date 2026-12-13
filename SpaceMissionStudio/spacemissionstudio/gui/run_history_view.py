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

"""Run › History (UI overhaul M5a): every run, newest first, as a table.

The runs kept (``gui.run_history``: saved, or of this session) with their
status, mode, start (UTC) and duration, and where they are saved; the
session's failed runs and Monte Carlo batches, which the run store does
not keep, are listed for the session. The duration and the start come
from the run's provenance (``run_started_utc``) and its end: no field is
added to a saved run. A run's provenance opens in a popover; a
double-click shows the run in Results; Ctrl+C copies the selected rows.
Pin keeps a saved run whatever the store's limits (audit HF-07); its
Saved column says "Saved, pinned".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, UTC

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QObject, QPoint, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QHBoxLayout, QHeaderView, QLabel, QPushButton,
                               QTableView, QVBoxLayout, QWidget)

from ..engine.findings import results_affected
from .theme import TOKENS, icon, mono_font, set_role
from .widgets import EmptyState, set_table_look, show_window

HISTORY_COLUMNS = ("Status", "Run", "Scenario", "Mode", "Started (UTC)", "Duration", "Saved")
SORT_ROLE = Qt.ItemDataRole.UserRole + 1
ENTRY_ROLE = Qt.ItemDataRole.UserRole + 2

# status -> (word, icon, ink): an icon and a word, never colour alone (design rule 1).
_STATUS = {
    "done": ("Done", "circle-check", "status.normal.text"),
    "cancelled": ("Cancelled", "circle-minus", "status.standby.text"),
    "failed": ("Failed", "circle-x", "status.critical.text"),
    "partial": ("Done, some failed", "triangle-alert", "status.caution.text"),
    # A finding makes its results invalid or partial (audit 2026-12 HF-01: engine.findings.results_affected).
    "problems": ("Done with problems", "circle-alert", "status.serious.text"),
}


@dataclass
class HistoryEntry:
    """One row: a run kept, or a failed run or a batch of this session."""

    status: str  # a key of _STATUS
    scenario: str
    number: int | None = None  # "Run 3"; None for what the store does not keep
    mode: str = ""  # "Single", "SIL", "Monte Carlo"; "" when not recorded (a run of an earlier session)
    started_utc: str = ""  # ISO 8601 with Z; "" when not known
    duration_s: float | None = None  # [s]
    saved: str = ""  # "Saved", "Saving...", "This session only"
    provenance: dict | None = None
    detail: str = ""  # a failed run's message, a batch's folder
    record: object = None  # its gui.run_history.RunRecord, when it is one
    order: float = 0.0  # [s] epoch seconds of its end: newest first
    extra: dict[str, str] = field(default_factory=dict)


def utc_text(moment: datetime | None) -> str:
    """``moment`` as ISO 8601 UTC with Z, to the second ("" for None)."""
    if moment is None:
        return ""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(text: str) -> datetime | None:
    """An ISO 8601 time (naive taken as UTC), or None."""
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def duration_text(seconds: float | None) -> str:
    """ "4.2 s", "3 min 05 s", "1 h 02 min" ("" when not known)."""
    if seconds is None or seconds < 0:
        return ""
    if seconds < 60:  # [s]
        return f"{seconds:.1f} s"
    minutes, rest = divmod(int(round(seconds)), 60)
    if minutes < 60:
        return f"{minutes} min {rest:02d} s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes:02d} min"


def run_entry(record, saved: str, mode: str = "", seconds: float | None = None) -> HistoryEntry:
    """The row of a kept run (``gui.run_history.RunRecord``). ``mode`` and
    ``seconds`` when this session knows them; else the duration is its end
    less its provenance's start."""
    provenance = record.saved.provenance if record.saved is not None else None
    result = getattr(record, "_result", None)  # never read back from disk for a row
    if provenance is None and result is not None and getattr(result, "provenance", None) is not None:
        provenance = result.provenance.to_dict()
    started = parse_utc((provenance or {}).get("run_started_utc", ""))
    finished = record.finished.astimezone(UTC)  # naive: local time, as the run store writes it
    if seconds is None and started is not None:
        seconds = (finished - started).total_seconds()
    warnings = (result.warnings if result is not None
                else record.saved.warnings if record.saved is not None else [])
    status = "cancelled" if record.cancelled else "problems" if results_affected(warnings) else "done"
    return HistoryEntry(status=status,
                        scenario=str(record.scenario.get("name", "")), number=record.number, mode=mode,
                        started_utc=utc_text(started), duration_s=seconds, saved=saved, provenance=provenance,
                        record=record, order=finished.timestamp())


def provenance_text(provenance: dict | None) -> str:
    """The provenance, one "key: value" a line (data files by name)."""
    if not provenance:
        return "No provenance: this run did not record one."
    lines = []
    for key, value in provenance.items():
        if key == "data_files" and isinstance(value, dict):
            lines.append(f"{key}: {', '.join(sorted(value)) or '-'}")
        elif key == "dependency_versions" and isinstance(value, dict):
            lines.append(f"{key}: " + ", ".join(f"{name} {version}" for name, version in sorted(value.items())))
        elif isinstance(value, (dict, list)):
            lines.append(f"{key}: {len(value)} entries")
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)


class HistoryModel(QAbstractTableModel):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.entries: list[HistoryEntry] = []

    def set_entries(self, entries: list[HistoryEntry]) -> None:
        self.beginResetModel()
        self.entries = list(entries)
        self.endResetModel()

    def rowCount(self, parent: QModelIndex | None = None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(self.entries)

    def columnCount(self, parent: QModelIndex | None = None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(HISTORY_COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802 -- Qt API name
        if orientation == Qt.Orientation.Horizontal:
            if role == Qt.ItemDataRole.DisplayRole:
                return HISTORY_COLUMNS[section]
            if role == Qt.ItemDataRole.TextAlignmentRole and HISTORY_COLUMNS[section] == "Duration":
                return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return None

    def text(self, entry: HistoryEntry, column: int) -> str:
        word = _STATUS[entry.status][0]
        return (word, f"Run {entry.number}" if entry.number is not None else "", entry.scenario, entry.mode or "-",
                entry.started_utc, duration_text(entry.duration_s), entry.saved)[column]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        entry, column = self.entries[index.row()], index.column()
        _word, icon_name, ink = _STATUS[entry.status]
        name = HISTORY_COLUMNS[column]
        if role == Qt.ItemDataRole.DisplayRole:
            return self.text(entry, column)
        if role == Qt.ItemDataRole.DecorationRole and column == 0:
            return icon(icon_name, ink.rsplit(".", 1)[0])
        if role == Qt.ItemDataRole.ForegroundRole and column == 0:
            return QColor(TOKENS[ink])  # looked up when drawn: it follows a theme change
        if role == Qt.ItemDataRole.FontRole and name in ("Run", "Started (UTC)", "Duration"):
            return mono_font()
        if role == Qt.ItemDataRole.TextAlignmentRole and name == "Duration":
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.ToolTipRole:
            if entry.detail:
                return entry.detail
            if name == "Mode" and not entry.mode:
                return "Not recorded for a run of an earlier session"
            if name == "Scenario" and entry.record is not None and hasattr(entry.record, "file_text"):
                return f"From {entry.record.file_text}\nDouble-click to show this run in Results"  # audit HF-06
            return "Double-click to show this run in Results" if entry.record is not None else ""
        if role == ENTRY_ROLE:
            return entry
        if role == SORT_ROLE:
            if name == "Duration":
                return (entry.duration_s if entry.duration_s is not None else -1.0, entry.order)
            if name in ("Status", "Scenario", "Mode", "Saved"):
                return (self.text(entry, column).lower(), entry.order)
            return (entry.order, 0)  # Run, Started: by when it ended
        return None


class _SortProxy(QSortFilterProxyModel):
    def lessThan(self, left, right) -> bool:  # noqa: N802 -- Qt API name
        return left.data(SORT_ROLE) < right.data(SORT_ROLE)


class HistoryTable(QTableView):
    """The runs; Ctrl+C copies the selected rows as TSV, with the header."""

    def keyPressEvent(self, event):  # noqa: N802 -- Qt API name
        if event.matches(QKeySequence.StandardKey.Copy):
            QGuiApplication.clipboard().setText(self.selection_tsv())
            return
        super().keyPressEvent(event)

    def selection_tsv(self) -> str:
        model = self.model()
        rows = sorted({index.row() for index in self.selectionModel().selectedIndexes()})
        lines = ["\t".join(HISTORY_COLUMNS)]
        for row in rows:
            lines.append("\t".join(str(model.index(row, column).data() or "") for column in range(len(HISTORY_COLUMNS))))
        return "\n".join(lines)


class ProvenancePopover(QFrame):
    """A run's provenance, in a popup beside the History (design: shadows
    only on floating elements): a summary, and **Show everything
    recorded**, the full record in a :class:`gui.provenance_view.ProvenanceDialog`
    (transparency plan, Phase 4d)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        set_role(self, role="card")  # a raised surface with its border
        self._title, self._provenance = "", None
        self.dialog = None  # the last ProvenanceDialog opened
        layout = QVBoxLayout(self)
        self.title = set_role(QLabel(), role="section-title")
        layout.addWidget(self.title)
        self.body = QLabel()
        self.body.setFont(mono_font())
        self.body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body.setWordWrap(True)
        layout.addWidget(self.body)
        self.all_button = QPushButton("Show everything recorded")
        self.all_button.setToolTip("Every value of the record: hashes, frames, time scales, seeds, configuration")
        self.all_button.clicked.connect(self.show_all)
        layout.addWidget(self.all_button, 0, Qt.AlignmentFlag.AlignLeft)

    def show_for(self, entry: HistoryEntry, at: QPoint) -> None:
        self.show_text(f"Run {entry.number}" if entry.number is not None else entry.scenario,
                       provenance_text(entry.provenance), at, entry.provenance)

    def show_text(self, title: str, text: str, at: QPoint, provenance: dict | None = None) -> None:
        """``text`` under ``title``, at ``at`` (Results › Overview's too, M6a);
        ``provenance``: the record Show everything recorded opens."""
        self._title, self._provenance = title, provenance
        self.title.setText(title)
        self.body.setText(text)
        self.all_button.setVisible(bool(provenance))
        self.adjustSize()
        self.move(at)
        self.show()

    def show_all(self) -> None:
        """The whole record, in its own window."""
        from .provenance_view import ProvenanceDialog

        self.hide()
        self.dialog = ProvenanceDialog(self._title, self._provenance, self.parentWidget())
        self.dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        show_window(self.dialog)


class RunHistoryView(QWidget):
    """Run › History. ``run_requested``: the empty state's Run; ``show_requested``
    carries the RunRecord of a double-clicked row."""

    run_requested = Signal()
    show_requested = Signal(object)
    pin_requested = Signal(object, bool)  # a gui.run_history.RunRecord, pin (True) or unpin (False)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.provenance_button = QPushButton("Provenance")
        self.provenance_button.setToolTip("What produced the selected run: versions, settings, data files")
        self.provenance_button.setEnabled(False)
        self.provenance_button.clicked.connect(self._on_provenance)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip("Copy the selected runs, or all of them, as tab-separated text (Ctrl+C)")
        self.copy_button.clicked.connect(self.copy)
        self.pin_button = QPushButton("Pin")
        self.pin_button.setToolTip("Keep the selected run: a pinned run is never deleted to make room "
                                   "for newer runs")
        self.pin_button.setEnabled(False)
        self.pin_button.clicked.connect(self._on_pin)
        row.addStretch(1)
        row.addWidget(self.pin_button)
        row.addWidget(self.provenance_button)
        row.addWidget(self.copy_button)
        layout.addLayout(row)

        self.empty = EmptyState("No runs yet", "Each run is listed here: its status, how long it took and where it "
                                "is saved.", "Run")  # the one empty state (UI audit UI-15)
        # Secondary: the top bar's Run is the one accent (UI-03); the window enables it with Run (UI-55).
        self.empty_run_button = self.empty.button
        self.empty_run_button.clicked.connect(self.run_requested)
        layout.addWidget(self.empty, 1)

        self.model = HistoryModel(self)
        self.proxy = _SortProxy(self)
        self.proxy.setSourceModel(self.model)
        self.table = HistoryTable()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(HISTORY_COLUMNS.index("Started (UTC)"), Qt.SortOrder.DescendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        set_table_look(self.table)  # the DataTable look (UI audit B9); Duration's heading stays on the right
        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        for column, name in enumerate(HISTORY_COLUMNS):  # every column its text's width; Scenario takes the rest
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch if name == "Scenario"
                                        else QHeaderView.ResizeMode.ResizeToContents)
        self.table.doubleClicked.connect(self._on_double_clicked)
        self.table.selectionModel().selectionChanged.connect(self._on_selection)
        layout.addWidget(self.table, 1)
        self.popover = ProvenancePopover(self)
        self.set_entries([])

    def set_entries(self, entries: list[HistoryEntry]) -> None:
        self.model.set_entries(entries)
        self.table.setVisible(bool(entries))
        self.empty.setVisible(not entries)
        self.copy_button.setEnabled(bool(entries))
        self._on_selection()

    def entries(self) -> list[HistoryEntry]:
        """The rows as shown, top to bottom."""
        return [self.proxy.index(row, 0).data(ENTRY_ROLE) for row in range(self.proxy.rowCount())]

    def selected(self) -> HistoryEntry | None:
        rows = self.table.selectionModel().selectedRows()
        return rows[0].data(ENTRY_ROLE) if rows else None

    def _on_selection(self, *_args) -> None:
        entry = self.selected()
        self.provenance_button.setEnabled(entry is not None)
        record = entry.record if entry is not None else None
        pinned = bool(getattr(record, "pinned", False))
        self.pin_button.setText("Unpin" if pinned else "Pin")
        saved = record is not None and getattr(record, "saved", None) is not None
        self.pin_button.setEnabled(saved)
        if record is None:
            reason = "Select a run to pin it."
        elif not saved:
            reason = "Only a saved run can be pinned: this one is not saved (yet)."
        elif pinned:
            reason = "Unpin the selected run: the oldest runs past the limit are deleted again."
        else:
            reason = "Keep the selected run: a pinned run is never deleted to make room for newer runs."
        self.pin_button.setToolTip(reason)

    def _on_pin(self) -> None:
        entry = self.selected()
        if entry is not None and entry.record is not None:
            self.pin_requested.emit(entry.record, not bool(getattr(entry.record, "pinned", False)))

    def _on_provenance(self) -> None:
        entry = self.selected()
        if entry is not None:
            self.popover.show_for(entry, self.provenance_button.mapToGlobal(
                QPoint(0, self.provenance_button.height())))

    def _on_double_clicked(self, index) -> None:
        entry = index.data(ENTRY_ROLE)
        if entry is not None and entry.record is not None:
            self.show_requested.emit(entry.record)

    def copy(self) -> None:
        if not self.table.selectionModel().selectedRows():
            self.table.selectAll()
        QGuiApplication.clipboard().setText(self.table.selection_tsv())
