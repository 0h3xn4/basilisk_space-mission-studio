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

"""The SIL comparison panel (Flight Software page): the last SIL run's
headline numbers, each signal's residual against the simulation's own
flight software, the residual plots and the program's output.
Results › 3D View shows the same run in 3D.

Signals read as words where the ICD knows them (``sil.names``), the raw
name in the tooltip and in Copy (review FSW-UX-11, slice SW-05). The
panel names where the run's program came from (FSW-UX-17, SW-02), and a
run refused before it started shows here with its reason (FSW-UX-09,
SW-01). A run that failed shows the step it stopped at, the inputs of
that step and where the program's whole output is (FSW-UX-08, SW-03).

The **Timing** tab (review FSW-UX-10, slice SW-04) gives the host round
trip and the program's own step time as p50, p99 and maximum, with a
histogram, and says they are times on this computer. Jitter is p99 - p50
there, as on the tile: a standard deviation is driven by a few host
stalls. The report's JSON keeps ``jitter_s`` (the standard deviation) as
it was.
"""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QPlainTextEdit, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from . import export_log
from .app_shell import ElidedLabel
from .scenario_explainer_widget import _stat_tile
from .sil_messages import SilMessagesPage
from .sil_replay import SilReplayPanel
from .feedback import report
from .theme import SPACE, set_role
from .value_sheet import NoteList, ValueSheet, ValueTable
from .widgets import TabWidget, connect_while_alive, set_table_look

# "Unit": the signal's, as Basilisk's payload header writes it (SignalStats.unit); the residual, RMS and
# reference columns are in it. Kept last so the columns before stay where they were.
_COLUMNS = ("Signal", "Kind", "Max |residual|", "RMS", "At t [s]", "Max |reference|", "Not written [steps]", "Unit")
_SIGNAL_NAME_MAX_PX = 280  # the worst signal's name under its value: one line, elided beyond this


class _NumberItem(QTableWidgetItem):
    def __init__(self, value: float, text: str | None = None):
        super().__init__(text if text is not None else ("" if math.isnan(value) else f"{value:.6g}"))
        self._value = value
        self.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def __lt__(self, other):  # noqa: D105 -- Qt sort hook
        if isinstance(other, _NumberItem):
            return self._value < other._value
        return super().__lt__(other)


def _duration(seconds: float) -> str:
    return f"{seconds * 1e6:.3g} \u00b5s" if seconds < 1e-3 else f"{seconds * 1e3:.3g} ms"


def jitter_s(timing: dict[str, float]) -> float:
    """Jitter as the page shows it: p99 - p50 [s] (review FSW-UX-10). The
    report's ``jitter_s`` is the standard deviation, which a few long host
    stalls make ten times the p99."""
    return max(0.0, timing.get("p99_s", 0.0) - timing.get("p50_s", 0.0))


_CRITERIA_HEADERS = ["Verdict", "Criterion", "Value", "Limit", "Margin", "At [s]"]
_VERDICT_WORDS = {"passed": "Passed", "failed": "Failed", "no value": "No value"}


def _number_text(value, unit: str = "") -> str:
    if value is None:
        return "\u2013"
    return f"{value:.6g}" + (f" {unit}" if unit else "")


def criteria_rows(criteria: dict) -> list[list[str]]:
    """The verdict table of a SIL report's ``criteria`` (FSW review slice
    SW-11): one row per criterion, its note after the criterion."""
    rows = []
    for row in criteria.get("rows", []):
        what = f"{row['metric'].replace('_', ' ')} of {row['signal']} {row['comparator']} {row['limit']:g}"
        what += f" {row['unit']}" if row["unit"] else ""
        if row.get("note"):
            what += f" ({row['note']})"
        rows.append([_VERDICT_WORDS.get(row["verdict"], row["verdict"]), what, _number_text(row["value"], row["unit"]),
                     _number_text(row["limit"], row["unit"]), _number_text(row["margin"]),
                     _number_text(row.get("at_s"))])
    return rows


def criteria_title(criteria: dict) -> str:
    """The heading of the verdict table: the overall verdict and the
    requirement it checks."""
    verdict = _VERDICT_WORDS.get(criteria.get("verdict", ""), "Not judged")
    requirement = criteria.get("requirement", "")
    return f"Requirement criteria: {verdict}" + (f" ({requirement})" if requirement else "")


_CHECK_HEADERS = ["Verdict", "Check", "File", "Message"]
_CHECK_WORDS = {"passed": "Passed", "failed": "Failed", "error": "Error"}


def checks_rows(checks: list) -> list[list[str]]:
    """The table of the user's checks on a SIL run (FSW review slice
    SW-13): one row per test function, its message's first line."""
    return [[_CHECK_WORDS.get(row["verdict"], row["verdict"]), row["name"], row["file"],
             (row["message"] or "").strip().splitlines()[0] if (row["message"] or "").strip() else ""]
            for row in checks]


def checks_title(checks: list) -> str:
    """The heading of the checks table: how many passed."""
    passed = sum(row["verdict"] == "passed" for row in checks)
    return f"Your checks: {passed} of {len(checks)} passed"


_TIMING_HEADERS = ["Time", "Mean [\u00b5s]", "p50 [\u00b5s]", "p99 [\u00b5s]", "Max [\u00b5s]",
                   "Jitter p99 - p50 [\u00b5s]"]
_TIMING_ROWS = (("round_trip", "Host round trip: step sent to answer received"),
                ("execution", "Flight-software step, by the program's own clock"))
_TIMING_NOTES = (
    "These are times on this computer, not on the flight computer.",
    "A maximum far above the p99 is mostly the host pausing (other programs, the app drawing), not the flight "
    "software.",
    "Jitter is p99 - p50 here. The saved report keeps jitter_s as the standard deviation.",
)


def _microseconds(seconds: float) -> str:
    """Three significant figures, never in exponent form (5000, not 5e+03)."""
    value = seconds * 1e6
    return f"{value:.0f}" if abs(value) >= 1000 else f"{value:.3g}"


def timing_rows(report) -> list[list[str]]:
    """The Timing tab's table: one row per time, values in microseconds."""
    rows = []
    for key, name in _TIMING_ROWS:
        timing = getattr(report, key) or {}
        rows.append([name] + [_microseconds(timing.get(k, 0.0)) for k in ("mean_s", "p50_s", "p99_s", "max_s")]
                    + [_microseconds(jitter_s(timing))])
    return rows


def timing_figure(histogram: dict, title: str, subtitle: str) -> dict:
    """The round trips' histogram as a step line on log axes (a few
    stalls lie decades above the median); empty bins are gaps."""
    from .monte_carlo_insight import _layout
    from .theme import SERIES_COLORS

    edges = [e * 1e6 for e in histogram.get("edges_s", [])]  # [us]
    counts = [c if c > 0 else None for c in histogram.get("counts", [])]
    trace = {"type": "scatter", "x": edges, "y": counts + counts[-1:], "mode": "lines", "name": "Steps",
             "line": {"shape": "hv", "width": 2, "color": SERIES_COLORS[0]}, "connectgaps": False,
             "hovertemplate": "from %{x:.3g} \u00b5s: %{y} steps<extra></extra>"}
    layout = _layout(title, subtitle, "Host round trip [\u00b5s]", "Steps [-]", type="log")
    layout["xaxis"]["type"] = "log"
    return {"data": [trace], "layout": layout}


def _worst_text(report) -> str:
    """The largest |residual| with its signal's unit: the signals have
    different units, so the number alone says nothing. The signal's name
    goes on a line of its own (:func:`_worst_tile`, review FSW-UX-12)."""
    worst = report.worst_signal
    if worst is None:
        return f"{report.max_abs_error:.3g}"
    unit = f" {worst.unit}" if worst.unit else ""
    return f"{worst.max_abs_error:.3g}{unit}"


def _worst_tile(report, readable: dict[str, str]):
    """The Max |residual| tile: value and unit, then the signal on one
    elided line (its raw name in the tooltip), then the caption."""
    worst = report.worst_signal
    missing = report.signals_missing
    tile = _stat_tile("Max |residual|", _worst_text(report))
    parts = [readable.get(worst.name, worst.name)] if worst is not None else []
    if missing:
        parts.append(f"{missing} not written")
    if parts:
        line = ElidedLabel()
        line.setText("; ".join(parts))
        line.setMaximumWidth(_SIGNAL_NAME_MAX_PX)
        set_role(line, tone="secondary")
        if worst is not None:
            line.setToolTip(f"{line.text()}\n{worst.name}")
        tile.layout().insertWidget(1, line)
    return tile


def _message_descriptions(message_types: dict[str, str]) -> dict[str, dict[str, str]]:
    """``{message type: {field: description}}`` from Basilisk's payload
    headers, for the names the table does not know."""
    from ..fsw_export.documents import payload_descriptions

    return {kind: payload_descriptions(kind) for kind in set(message_types.values())}


def _sentence(text: str) -> str:
    text = text.strip()
    return (text[0].upper() + text[1:] + ("" if text.endswith(".") else ".")) if text else ""


class SilComparisonWidget(QWidget):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.report = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["sm"], 0, 0)
        header = QHBoxLayout()
        self.title_label = QLabel("No SIL run yet")
        set_role(self.title_label, role="section-title")
        header.addWidget(self.title_label, 1)
        self.save_button = QPushButton("Save report...")
        self.save_button.setToolTip("The full report (JSON) and the sampled residuals (CSV).")
        self.save_button.clicked.connect(self._on_save)
        header.addWidget(self.save_button)
        layout.addLayout(header)
        # Where the program came from (review FSW-UX-17): the export card's badge is the export's, not the run's.
        self.origin_label = QLabel("")
        self.origin_label.setWordWrap(True)
        set_role(self.origin_label, tone="secondary")
        self.origin_label.setVisible(False)
        layout.addWidget(self.origin_label)
        self.status_label = QLabel("A run in SIL mode shows its comparison here.")
        self.status_label.setWordWrap(True)
        set_role(self.status_label, tone="secondary")
        layout.addWidget(self.status_label)
        self.tiles_row = QHBoxLayout()
        layout.addLayout(self.tiles_row)
        # The scenario's requirement criteria for this spacecraft and their verdicts, above the residuals
        # (FSW review slice SW-11); hidden when the scenario has none.
        self.criteria_table = ValueTable("", _CRITERIA_HEADERS, numeric=range(2, 6))
        self.criteria_table.setVisible(False)
        layout.addWidget(self.criteria_table)
        # The user's own test files run on the run (slice SW-13); hidden without them.
        self.checks_table = ValueTable("", _CHECK_HEADERS)
        self.checks_table.setVisible(False)
        layout.addWidget(self.checks_table)
        self.views = TabWidget()
        signals_page = QWidget()
        signals_layout = QVBoxLayout(signals_page)
        signals_layout.setContentsMargins(0, SPACE["xs"], 0, 0)
        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setTabKeyNavigation(False)  # read-only: Tab leaves the table; the arrows move in it (M9)
        self.table.setHorizontalHeaderLabels(list(_COLUMNS))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        # The DataTable look (UI audit B9): the headings of the number columns on the right, as their numbers.
        set_table_look(self.table, numeric=[i for i, name in enumerate(_COLUMNS) if name not in ("Signal", "Kind",
                                                                                                     "Unit")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        # Copy: the selected rows as TSV, each signal's raw name beside its readable one (review FSW-UX-11).
        self.copy_action = QAction("Copy", self.table)
        self.copy_action.setShortcut(QKeySequence.StandardKey.Copy)
        self.copy_action.setShortcutContext(Qt.ShortcutContext.WidgetShortcut)
        self.copy_action.setToolTip("Copy the selected rows, with each signal's raw name (Ctrl+C)")
        self.copy_action.triggered.connect(self.copy)
        self.table.addAction(self.copy_action)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)
        self._raw_names: list[str] = []
        signals_layout.addWidget(self.table, 1)
        self.views.addTab(signals_page, "Signals")
        # The plot view (a QWebEngineView) is built only when there is a
        # report to show, as in the Monte Carlo tab.
        self.plots = None
        self._plots_placeholder = QWidget()
        self.views.addTab(self._plots_placeholder, "Residuals")
        # A failed run (review FSW-UX-08, slice SW-03): the inputs the program was sent at the step it failed.
        self.inputs_sheet = ValueSheet("", empty="No inputs were sent: the run stopped before the first step.")
        self.inputs_sheet.layout().setContentsMargins(0, SPACE["xs"], 0, 0)  # as the Signals page
        inputs_scroll = QScrollArea()
        inputs_scroll.setWidgetResizable(True)
        inputs_scroll.setWidget(self.inputs_sheet)
        self._inputs_page = inputs_scroll
        self.views.addTab(inputs_scroll, "Last inputs")
        # The commands sent and the events reported (slice SW-19); hidden for a run without any.
        self.messages_page = SilMessagesPage()
        self.views.addTab(self.messages_page, "Commands and events")
        # Timing (review FSW-UX-10, slice SW-04): p50, p99, max and a histogram, said to be host times.
        timing_page = QWidget()
        timing_layout = QVBoxLayout(timing_page)
        timing_layout.setContentsMargins(0, SPACE["xs"], 0, 0)
        self.timing_table = ValueTable("Timing on this computer", _TIMING_HEADERS, numeric=range(1, 6))
        timing_layout.addWidget(self.timing_table)
        self.timing_notes = NoteList("note", _TIMING_NOTES)
        timing_layout.addWidget(self.timing_notes)
        self.timing_plot = None  # an InsightPlot (a web view), made the first time the tab is shown
        self._timing_layout = timing_layout
        self._timing_page = timing_page
        self.views.addTab(timing_page, "Timing")
        connect_while_alive(self.views.currentChanged, self._on_view_changed)  # sent when a page is deleted (K-44)
        output_page = QWidget()
        output_layout = QVBoxLayout(output_page)
        output_layout.setContentsMargins(0, SPACE["xs"], 0, 0)
        # Where the program's whole output is kept when the run failed (the tab shows its end only).
        self.output_path_label = QLabel("")
        self.output_path_label.setWordWrap(True)
        self.output_path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        set_role(self.output_path_label, tone="secondary")
        output_layout.addWidget(self.output_path_label)
        # Where the run was recorded, with Replay Offline (review FSW-UX-11, slice SW-08).
        self.replay_panel = SilReplayPanel()
        output_layout.addWidget(self.replay_panel)
        self.log_view = QPlainTextEdit()
        self.log_view.setTabChangesFocus(True)  # Tab leaves it (M9)
        self.log_view.setReadOnly(True)
        output_layout.addWidget(self.log_view, 1)
        self.views.addTab(output_page, "Program output")
        layout.addWidget(self.views, 1)
        layout.addStretch(0)  # keeps the empty state at the top
        self.show_report(None)

    def show_refusal(self, spacecraft: str, reason: str) -> None:
        """A SIL run that did not start: its spacecraft and the full reason,
        with what to do, as a failed state (review FSW-UX-09: the panel
        said "No SIL run yet" and only a toast, cut off, said why)."""
        self.show_report(None)
        self.title_label.setText(f"{spacecraft}: SIL run not started" if spacecraft else "SIL run not started")
        self.status_label.setText(_sentence(reason))
        set_role(self.status_label, tone="critical")

    def show_report(self, report, failure: str = "", origin: str = "",
                    message_types: dict[str, str] | None = None) -> None:
        """Shows ``report`` (a sil.report.SilReport, or None);
        ``failure`` is the reason when the run did not finish; ``origin``
        where its program came from (FSW-UX-17); ``message_types`` the
        export's ``{port: message type}``, for signal names from the
        payload headers (``sil.names.signal_names``)."""
        self.report = report
        has = report is not None
        self.views.setVisible(has)
        self.save_button.setEnabled(has)
        self.replay_panel.set_report(report)
        self._set_tiles([])
        self.origin_label.setText(origin if has else "")
        self.origin_label.setVisible(has and bool(origin))
        self._show_failure(report.failure if has else None)
        self.views.setTabVisible(self.views.indexOf(self.messages_page), self.messages_page.show_report(report))
        self._show_criteria(report.criteria if has else {})
        if not has:
            self.title_label.setText("No SIL run yet")
            self.status_label.setText("A run in SIL mode shows its comparison here.")
            set_role(self.status_label, tone="secondary")
            self.status_label.setToolTip("")
            self.table.setRowCount(0)
            self._raw_names = []
            if self.plots is not None:
                self.plots.set_result(None)
            self.timing_table.set_rows([])
            if self.timing_plot is not None:
                self.timing_plot.clear()
            self.log_view.setPlainText("")
            return
        self.title_label.setText(f"{report.spacecraft} in the loop with {Path(report.binary).name}")
        lines = []
        if failure:
            lines.append(_sentence(f"Stopped: {failure}"))
        elif report.completed:
            lines.append("Completed.")
        if report.fsw_name and report.fsw_name != report.spacecraft:
            lines.append(_sentence(f"Flight software \"{report.fsw_name}\""))
        lines += [_sentence(w) for w in report.warnings]
        self.status_label.setText(" ".join(lines))
        set_role(self.status_label, tone="critical" if failure else "secondary")
        self.status_label.setToolTip(f"{report.binary}\nSHA-256 {report.binary_sha256}")
        from ..sil.names import signal_names

        types = message_types or {}
        readable = signal_names([s.name for s in report.signals], types,
                                _message_descriptions(types) if types else None)
        stopped = report.failure
        self._set_tiles(([(f"Stopped at step {stopped.step}", f"{stopped.time_s:.9g}", "s")]
                         if stopped is not None and stopped.step is not None else []) + [
            ("Steps", f"{report.steps}"),
            ("Dropped steps", f"{report.dropped_steps}"),
            _worst_tile(report, readable),
            ("Round trip p99", _duration(report.round_trip.get("p99_s", 0.0))),
            ("Jitter (p99 - p50)", _duration(jitter_s(report.round_trip))),
            ("Flight-software step", _duration(report.execution.get("mean_s", 0.0))),
        ])
        self._show_criteria(report.criteria)
        self._show_checks(report.checks)
        self._fill_table(report, readable)
        result = report.to_result_set()
        self._ensure_plots().set_result(result if result.series else None)
        self.timing_table.set_rows(timing_rows(report))
        self._show_timing_plot()
        self.log_view.setPlainText(report.log_tail or "(the program wrote nothing)")

    def _show_criteria(self, criteria: dict) -> None:
        self.criteria_table.setVisible(bool(criteria))
        if not criteria:
            self.criteria_table.set_rows([])
            return
        self.criteria_table.title_label.setText(criteria_title(criteria))
        self.criteria_table.title_label.setVisible(True)
        self.criteria_table.note_label.setText(criteria.get("error", ""))
        self.criteria_table.note_label.setVisible(bool(criteria.get("error")))
        self.criteria_table.set_rows(criteria_rows(criteria))

    def _show_checks(self, checks: list) -> None:
        self.checks_table.setVisible(bool(checks))
        self.checks_table.set_rows(checks_rows(checks))
        if checks:
            self.checks_table.title_label.setText(checks_title(checks))
            self.checks_table.title_label.setVisible(True)

    def _on_view_changed(self, _index: int) -> None:
        self._show_timing_plot()

    def _show_timing_plot(self) -> None:
        """The round-trip histogram, drawn when the Timing tab is shown (a
        web view costs a Chromium renderer: made only then)."""
        if self.views.currentWidget() is not self._timing_page:
            return
        histogram = (self.report.histograms.get("round_trip") if self.report is not None else None) or {}
        if self.timing_plot is None:
            if not histogram.get("counts"):
                return
            from .monte_carlo_insight import InsightPlot

            self.timing_plot = InsightPlot("No step was answered, so there is no timing to show.")
            self._timing_layout.addWidget(self.timing_plot, 1)
        if not histogram.get("counts"):
            self.timing_plot.clear()
            return
        steps = sum(histogram["counts"])
        self.timing_plot.show_figure(lambda: timing_figure(histogram, "Host round trip",
                                                           f"{steps} answered steps, log scales"))

    def _show_failure(self, failure) -> None:
        """The Last inputs tab and the whole output's path of a failed run
        (a sil.report.SilFailure); hidden for a run that did not fail."""
        from ..sil.report import fold_repeats

        has_inputs = failure is not None and failure.phase in ("reset", "step")
        self.views.setTabVisible(self.views.indexOf(self._inputs_page), has_inputs)
        if has_inputs:
            self.inputs_sheet.title_label.setText("Inputs sent at the RESET" if failure.phase == "reset" else
                                                  f"Inputs sent at step {failure.step}, t = {failure.time_s:.9g} s")
            self.inputs_sheet.title_label.setVisible(True)
            self.inputs_sheet.set_rows([(name, "not written" if value is None else f"{value:.9g}", unit)
                                        for name, value, unit in fold_repeats(failure.last_inputs)])
        else:
            self.inputs_sheet.set_rows([])
        path = failure.log_path if failure is not None else ""
        self.output_path_label.setText(f"The program's whole output is kept in {path}" if path else "")
        self.output_path_label.setVisible(bool(path))

    def _set_tiles(self, tiles) -> None:
        while self.tiles_row.count():
            item = self.tiles_row.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        for tile in tiles:
            self.tiles_row.addWidget(_stat_tile(*tile) if isinstance(tile, tuple) else tile)
        if tiles:
            self.tiles_row.addStretch(1)

    def _fill_table(self, report, readable: dict[str, str] | None = None) -> None:
        readable = readable or {}
        self.table.setSortingEnabled(False)
        # Zero in the reference and no error: an unused array slot (motorTorque[4..35]).
        shown = [s for s in report.signals if s.max_abs_reference or s.max_abs_error]
        provided_steps = report.steps - report.dropped_steps
        self.table.setRowCount(len(shown))
        for row, s in enumerate(shown):
            never = provided_steps > 0 and s.steps_missing >= provided_steps
            name = QTableWidgetItem(readable.get(s.name, s.name))
            name.setData(Qt.ItemDataRole.UserRole, s.name)  # the raw name, for Copy
            name.setToolTip(s.name if name.text() == s.name else f"{name.text()}\n{s.name}")
            self.table.setItem(row, 0, name)
            self.table.setItem(row, 1, QTableWidgetItem(s.kind))
            self.table.setItem(row, 2, _NumberItem(math.inf, "not written") if never else _NumberItem(s.max_abs_error))
            self.table.setItem(row, 3, _NumberItem(s.rms_error))
            self.table.setItem(row, 4, _NumberItem(s.time_of_max_s))
            self.table.setItem(row, 5, _NumberItem(s.max_abs_reference))
            self.table.setItem(row, 6, _NumberItem(float(s.steps_missing), str(s.steps_missing)))
            unit = QTableWidgetItem(s.unit or "-")
            unit.setToolTip("As Basilisk's message header writes it" if s.unit else "The header gives no unit")
            self.table.setItem(row, 7, unit)
        self.table.setSortingEnabled(True)
        self.table.sortItems(2, Qt.SortOrder.DescendingOrder)

    def copy_text(self) -> str:
        """The selected rows (all rows when none is selected) as TSV, with
        a header; "Raw name" follows "Signal"."""
        rows = sorted({index.row() for index in self.table.selectedIndexes()}) or list(range(self.table.rowCount()))
        headers = [_COLUMNS[0], "Raw name", *_COLUMNS[1:]]
        lines = ["\t".join(headers)]
        for row in rows:
            cells = [self.table.item(row, column) for column in range(self.table.columnCount())]
            texts = [cell.text() if cell is not None else "" for cell in cells]
            raw = cells[0].data(Qt.ItemDataRole.UserRole) if cells[0] is not None else ""
            lines.append("\t".join([texts[0], str(raw or texts[0]), *texts[1:]]))
        return "\n".join(lines) + "\n"

    def copy(self) -> None:
        if self.table.rowCount():
            QGuiApplication.clipboard().setText(self.copy_text())

    def _ensure_plots(self):
        if self.plots is None:
            from .results_widget import ResultsWidget

            self.plots = ResultsWidget()
            index = self.views.indexOf(self._plots_placeholder)
            self.views.removeTab(index)
            self._plots_placeholder.deleteLater()
            self.views.insertTab(index, self.plots, "Residuals")
        return self.plots

    def choose_report_path(self) -> Path | None:
        """Asks where to save (tests replace this)."""
        name = f"sil_{self.report.spacecraft}.json" if self.report else "sil.json"
        chosen, _ = QFileDialog.getSaveFileName(self, "Save the SIL report", name, "JSON (*.json)")
        return Path(chosen) if chosen else None

    def _on_save(self) -> None:
        if self.report is None:
            return
        path = self.choose_report_path()
        if path is None:
            return
        try:
            path.write_text(self.report.to_json() + "\n", encoding="utf-8")
            self.report.write_residuals_csv(path.with_suffix(".residuals.csv"))
        except OSError as exc:
            report(self, f"Could not save the SIL report to {path}: {exc}")
            return
        export_log.record("sil_report", path)
