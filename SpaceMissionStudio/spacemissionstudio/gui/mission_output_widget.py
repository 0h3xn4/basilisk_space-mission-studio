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

"""MissionOutputWidget: the results of a ``mission_sequence`` run's
``report`` commands -- one table row per reported quantity and one column
per report (e.g. "Before burn" / "After burn"), plus a "Change" column
when there are exactly two, so a before/after comparison reads across a
row. Values use the same names and display units as the Results tab's
plots (``plot_categories``), e.g. semi-major axis in km and angles in
degrees, instead of raw SI code-named values. Populated once per run by
``MainWindow._on_run_finished()``.

The filter is view-only: matching a report's label shows just that
report's column; otherwise it keeps the rows whose name, code name or
values match. "Export CSV..." always writes every report
(``CommandSummary.export_csv()``, raw SI units), filtered or not.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from . import export_log
from .. import output_provenance
from ..durations import duration_text
from ..engine.results import CommandSummary, ResultSet, TimeSeries
from ..plot_categories import categorize, column_order, legacy_display
from . import feedback
from .data_table import DataTable, Row
from .theme import set_role
from .widgets import EmptyState

_FILE_FILTER = "CSV files (*.csv)"
_MISSING = "–"


def _format_time(t_s: float) -> str:
    """Mission time as every page shows a length (durations.duration_text)."""
    return duration_text(t_s)


def _format_value(value: float) -> str:
    if np.isnan(value):
        return _MISSING  # the run has no value for it
    if np.isinf(value):
        return str(value)
    if abs(value) >= 1.0e4:
        return f"{value:,.1f}"
    return f"{value:.6g}"


def _format_change(change: float, shown: list) -> str:
    """``after - before`` to the precision the two values are shown at,
    so a change below that precision reads "0", not "+1.7e-05"."""
    if not np.isfinite(change):
        return _MISSING
    decimals = [len(text.split(".", 1)[1]) if "." in text else 0 for text in shown if "e" not in text]
    if len(decimals) != len(shown):
        return f"{change:+.3g}"
    text = f"{change:+,.{max(decimals)}f}"
    return "0" if float(text.replace(",", "")) == 0.0 else text


# Orbit-element families get a group header row, so each row's own label
# stays short ("Inclination [deg]" under "Mean elements (first-order J2)").
_GROUPS = (("Osculating ", "Osculating elements"), ("Mean (first-order J2) ", "Mean elements (first-order J2)"))


def _group_and_title(title: str):
    for prefix, group in _GROUPS:
        if title.startswith(prefix):
            return group, title[len(prefix):]
    return "", title


def _series_rows(name: str, values: np.ndarray, result: ResultSet | None, multi_spacecraft: bool):
    """(group, row label, unit, display factor, index in the reported value)
    for each component of one reported series, named and ordered like its
    Results-tab plot."""
    values = np.atleast_1d(values)
    series = result.series.get(name) if result is not None else None
    if series is None or len(series.columns) != len(values):
        columns = ("x", "y", "z") if len(values) == 3 else tuple(str(i) for i in range(len(values)))
        series = TimeSeries(name, np.zeros(1), columns, np.zeros((1, len(values))), units="")
    display = categorize(name, series) or legacy_display(name, series)
    group, title = _group_and_title(display.title)
    if not display.standalone_title and multi_spacecraft:
        spacecraft = name.split(".", 1)[0]
        if group:
            group = f"{spacecraft}: {group}"
        else:
            title = f"{spacecraft}: {title}"
    unit = "" if display.unit in ("", "-") else f" [{display.unit}]"
    if len(values) == 1:
        return [(group, f"{title}{unit}", display.unit, display.factor, 0)]
    labels = display.columns or {}
    return [(group, f"{title} {labels.get(series.columns[i], series.columns[i])}{unit}", display.unit,
             display.factor, i) for i in column_order(series, display)]


_EMPTY_TEXT = "No reports yet: add a Report step under Mission sequence, then Run."
_NO_REPORTS = ("No reports yet", "Add a Report step under Mission sequence, then Run.")


class MissionOutputWidget(QWidget):
    """Results › Output. ``sequence_requested``: the empty state's Go to
    Mission Sequence, where a Report step is added (FA-6)."""

    sequence_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._summary: CommandSummary | None = None
        self._result: ResultSet | None = None
        self._time_cursor = None  # gui.time_cursor.TimeCursor, set by set_time_cursor()
        self.cursor_report_index: int | None = None  # the report shown as "at the cursor"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Filter:"))
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Report, quantity or value...")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self._refresh_table)
        top_row.addWidget(self.filter_edit, stretch=1)
        self.export_button = QPushButton("Export CSV...")
        self.export_button.setToolTip(
            "Write every report's values to one CSV file (SI units, one row per value) – always every "
            "report, whatever the filter shows."
        )
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self._on_export)
        top_row.addWidget(self.export_button)
        layout.addLayout(top_row)

        self.summary_label = QLabel(_EMPTY_TEXT)
        self.summary_label.setWordWrap(True)
        set_role(self.summary_label, tone="secondary")
        self.summary_label.setVisible(False)  # the empty state says it until a run reports
        layout.addWidget(self.summary_label)
        # No report: the one empty state (UI audit UI-15), not a line of text over a blank page.
        self.empty_state = EmptyState(*_NO_REPORTS, "Go to Mission Sequence")
        self.empty_state.button.clicked.connect(self.sequence_requested)
        layout.addWidget(self.empty_state, 1)

        # A DataTable (UI overhaul M6b): the reports' values, a row a quantity.
        self.table = DataTable(_EMPTY_TEXT)
        self.table.view.horizontalHeader().sectionClicked.connect(self._on_header_clicked)
        self.table.setVisible(False)
        self._rows: list = []  # (label, code name or None for a group heading, unit, per-report values)
        layout.addWidget(self.table, stretch=1)
        layout.addStretch(0)

    # -- public API ------------------------------------------------------
    def clear(self) -> None:
        self._summary = None
        self._result = None
        self.export_button.setEnabled(False)
        self.filter_edit.clear()
        self._rows = []
        self.table.clear()
        self.table.setVisible(False)
        self.summary_label.setText(_EMPTY_TEXT)  # say why the view is empty, as before a first run
        self.summary_label.setVisible(False)
        self.empty_state.set_text(*_NO_REPORTS, "Go to Mission Sequence")
        self.empty_state.setVisible(True)

    def set_command_summary(self, summary: CommandSummary | None, result: ResultSet | None = None) -> None:
        """``result`` (the same run's ResultSet) supplies each series'
        units and component names; without it values are shown unconverted."""
        if summary is None:
            self.clear()
            return
        self._summary = summary
        self._result = result
        self.export_button.setEnabled(bool(summary.reports))
        self._refresh_table()

    def summary_of(self, result: ResultSet | None) -> CommandSummary | None:
        """The command summary shown, when it is the one of ``result``'s
        run (the same object as :meth:`set_command_summary` was given); else
        None."""
        return self._summary if result is not None and self._result is result else None

    def set_time_cursor(self, cursor) -> None:
        """Mark the last report at or before ``cursor`` (a
        :class:`gui.time_cursor.TimeCursor`); a click on a report's header sets it."""
        self._time_cursor = cursor
        cursor.changed.connect(lambda _t: self._mark_cursor_report())
        self._mark_cursor_report()

    def _on_header_clicked(self, column: int) -> None:
        reports = self._summary.reports if self._summary is not None else []
        if self._time_cursor is not None and 1 <= column <= len(reports):
            self._time_cursor.set_time(reports[column - 1].t_s)

    def _mark_cursor_report(self) -> None:
        reports = self._summary.reports if self._summary is not None else []
        time_s = None if self._time_cursor is None else self._time_cursor.time_s
        at = [i for i, report in enumerate(reports) if time_s is not None and report.t_s <= time_s + 1e-9]
        self.cursor_report_index = max(at, key=lambda i: reports[i].t_s) if at else None
        if self.table.model.columnCount() <= len(reports):
            return  # the table is not filled with these reports (yet)
        self.table.set_header_marks(
            [] if self.cursor_report_index is None else [self.cursor_report_index + 1],
            {index + 1: ("The last report at or before the time cursor." if index == self.cursor_report_index
                         else "Click to move the time cursor to this report.") for index in range(len(reports))})

    def table_text(self) -> str:
        """The visible table as tab-separated text (headers first) -- what
        a user would copy; also what the tests read."""
        return self.table.text()

    # -- internals ---------------------------------------------------------
    def _refresh_table(self) -> None:
        summary = self._summary
        if summary is None:
            return
        reports = summary.reports
        commands = f"{summary.commands_executed} command{'s' if summary.commands_executed != 1 else ''} run"
        if not reports:
            self.summary_label.setText(f"{commands} · no report commands ran")
            self.summary_label.setVisible(True)
            self.table.setVisible(False)
            self.empty_state.set_text("No reports in this run", "The run ran no Report step. Add one under Mission "
                                      "sequence, then run again.", "Go to Mission Sequence")
            self.empty_state.setVisible(True)
            return

        names: list = []
        for report in reports:
            names += [name for name in report.values if name not in names]
        spacecraft = {name.split(".", 1)[0] for name in names} - {"ephemeris"}
        show_change = len(reports) == 2

        grouped: dict = {}  # group -> [(label, code name, unit, [raw value or None per report])]
        for name in names:
            sample = next(report.values[name] for report in reports if name in report.values)
            for group, label, unit, factor, component in _series_rows(name, sample, self._result,
                                                                      len(spacecraft) > 1):
                per_report = []
                for report in reports:
                    values = np.atleast_1d(report.values[name]) if name in report.values else None
                    per_report.append(None if values is None or component >= len(values)
                                      else float(values[component]) * factor)
                grouped.setdefault(group, []).append((label, name, unit, per_report))
        # Ungrouped rows (state vector, controllers, ...) first, then each
        # element family under its header. A header row is (group, None, ...).
        rows = list(grouped.pop("", []))
        for group, members in grouped.items():
            rows.append((group, None, "", []))
            rows.extend(members)

        headers = ["Quantity"] + [f"{report.label or f'Report {i + 1}'}\n{_format_time(report.t_s)}"
                                  for i, report in enumerate(reports)]
        if show_change:
            headers.append("Change")
        table_rows = []
        for label, name, unit, per_report in rows:
            if name is None:  # a group heading, across the table
                table_rows.append(Row([label], group=True))
                continue
            cells = [_MISSING if v is None else _format_value(v) for v in per_report]
            if show_change:
                before, after = per_report
                if before is None or after is None:
                    cells.append(_MISSING)
                else:
                    change = after - before
                    if unit == "deg":
                        change = (change + 180.0) % 360.0 - 180.0  # the short way round
                    cells.append(_format_change(change, cells))
            table_rows.append(Row([label, *cells], tooltips={0: name}))
        self._rows = rows
        self.table.set_table(headers, table_rows, numeric=range(1, len(headers)), stretch=0)
        self.table.setVisible(True)
        self.summary_label.setVisible(True)
        self.empty_state.setVisible(False)
        self._apply_filter(rows, reports, commands)
        self._mark_cursor_report()

    def _apply_filter(self, rows, reports, commands: str) -> None:
        table = self.table
        needle = self.filter_edit.text().strip().lower()
        report_text = f"{len(reports)} report{'s' if len(reports) != 1 else ''}"
        matching_reports = [i for i, report in enumerate(reports) if needle and needle in (report.label or "").lower()]
        table.set_hidden_columns([column for column in range(1, table.model.columnCount())
                                  if matching_reports and column - 1 not in matching_reports])
        visible = []
        for row, (label, name, _unit, per_report) in enumerate(rows):
            if name is None:
                visible.append(False)  # a heading: shown when any of its rows is, below
            elif matching_reports:
                visible.append(any(per_report[i] is not None for i in matching_reports))
            elif needle:
                raw = [repr(v) for v in per_report if v is not None]
                cells = table.model.rows[row].cells[1:]
                visible.append(any(needle in text.lower() for text in [label, name, *cells, *raw]))
            else:
                visible.append(True)
        heading = None
        for row, (_label, name, _unit, _values) in enumerate(rows):
            if name is None:
                heading = row
            elif visible[row] and heading is not None:
                visible[heading] = True
        table.set_row_filter(None if all(visible) else visible.__getitem__)
        quantity_rows = sum(1 for _label, name, _unit, _values in rows if name is not None)
        shown_rows = sum(1 for row, (_label, name, _unit, _values) in enumerate(rows) if name is not None and visible[row])
        if matching_reports:
            status = f"{len(matching_reports)} of {report_text} match"
        elif needle:
            status = f"{shown_rows} of {quantity_rows} rows match"
        else:
            status = report_text
        self.summary_label.setText(f"{commands} · {status}")

    def _on_export(self) -> None:
        if self._summary is None:
            return
        path_str, _selected_filter = QFileDialog.getSaveFileName(self, "Export mission output to CSV", "",
                                                                   _FILE_FILTER)
        if not path_str:
            return
        path = Path(path_str)
        if path.suffix != ".csv":
            path = path.with_suffix(".csv")
        try:
            self._summary.export_csv(path)
            if getattr(self._result, "provenance", None) is not None:  # provenance on every output (UX/UI guidelines)
                output_provenance.write_sidecar(path, self._result.provenance_record())
        except OSError as exc:
            feedback.report(self, f"Could not export the mission output to {path}: {exc}")
            return
        export_log.record("output_csv", path)
        feedback.report(self, f"Exported the mission output to {path}", kind="success")
