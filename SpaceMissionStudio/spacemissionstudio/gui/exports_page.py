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


"""Exports › All exports (UI overhaul M8, plan §5.3): every export the app
makes, in one table, with its format, where it is made, its default
destination, the provenance written with it and when this machine last
wrote one (:mod:`gui.export_log`). Enter or a double-click opens the view
that makes it; the exports themselves stay on their views' buttons.

One export is made here: **Calculation report...** writes the shown
run's figures with their traces and the series' lineage as Markdown and
HTML (``engine.trace_report``, slice TR-R1a-25), in a worker. The worker
is no child of the page: a page deleted while the worker ends (a test
that returns, a window that closes) must not destroy a running QThread,
which aborts the process (SRelD K-44). It is kept in :data:`_REPORTS`
until it ends, and the page waits it out before it lets go of it.

The table fits the page (UI audit UI-27): at 1280 px, with the Inspector
open or closed, it does not scroll sideways; the longest texts are elided
and whole on hover, and no heading is cut.
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import export_log
from .data_table import DataTable, Row
from .theme import SPACE, set_role


class Export(NamedTuple):
    key: str  # export_log's key
    name: str
    file_format: str
    made_in: str  # the view and its button
    destination: str  # the default destination
    provenance: str  # what is written with it, in short
    provenance_detail: str = ""  # the cell's tooltip


EXPORTS = (
    Export("plot_csv", "Plot data", "CSV, a file a series", "Results › Plots › Export... › Export CSV...", "Folder chosen",
           "provenance.json", "provenance.json in the folder"),
    Export("plot_png", "Plot image", "PNG", "Results › Plots › Export... › Save PNG...", "<series>.png", "In the file",
           "In the image, as a PNG text chunk"),
    Export("plot_svg", "Plot image", "SVG", "Results › Plots › Export... › Save SVG...", "<series>.svg", "In the file",
           "In the image, as SVG metadata"),
    Export("plots_all", "Every shown plot", "PNG or SVG, CSV", "Results › Plots › Export... › Export all", "Folder chosen",
           "In each image; provenance.json, trace.json", "In each image, and provenance.json in the folder, with "
           "trace.json: how the run's numbers were computed and what made each series"),
    Export("bundle", "Reproduction bundle", "CSV, JSON and the files referred to",
           "Results › Plots › Export... › Export all › Reproduction bundle...", "Empty folder chosen",
           "provenance.json, bundle.json, trace.json", "provenance.json, trace.json (how the run's numbers were "
           "computed), and bundle.json listing each file copied with its SHA-256"),
    Export("events_csv", "Events", "CSV", "Timeline › Export CSV...", "events.csv", "<file>.provenance.json",
           "<file>.provenance.json beside it"),
    Export("output_csv", "Mission output", "CSV", "Results › Output › Export CSV...", "File chosen",
           "<file>.provenance.json", "<file>.provenance.json beside it"),
    Export("comparison_json", "Run comparison", "JSON", "Results › Compare › Export JSON...", "File chosen",
           "In the file", "In the file: each run's provenance (the scenario's SHA-256, the versions and the data "
           "files), as 'compare --out' writes it"),
    Export("monte_carlo_csv", "Monte Carlo runs", "CSV", "Results › Monte Carlo › Export table CSV...",
           "monte_carlo_runs.csv", "<file>.provenance.json",
           "<file>.provenance.json beside it, with the batch's own (archive.provenance.json)"),
    Export("monte_carlo_report", "Monte Carlo report", "Markdown or JSON", "Results › Monte Carlo › Export report...",
           "monte_carlo_report.md", "In the file", "In the file: the batch's scenario SHA-256, data files' SHA-256 "
           "and versions, from its archive.provenance.json"),
    Export("lifetime_json", "Lifetime estimate", "JSON", "Orbit › Lifetime and disposal › Export JSON...", "lifetime.json",
           "In the file", "In the file: the inputs, rules, traces, decay curve, data files and the scenario's SHA-256"),
    Export("budget_csv", "Budget", "CSV text", "Orbit › Delta-V and propellant › Copy as CSV", "Clipboard", "Its last lines",
           "Its last lines: the versions, the scenario's SHA-256 and the time"),
    Export("budget_report", "Budget report", "PDF, Markdown or CSV", "File › Export budget report...", "budget_report.pdf",
           "Its last lines", "Its last lines: the versions, the scenario's SHA-256 and the time. It holds the mass, "
           "power, pointing and link budgets of every spacecraft"),
    Export("relative_motion_csv", "Relative motion", "CSV", "Results › Relative Motion › Save CSV...",
           "File chosen", "<file>.provenance.json", "<file>.provenance.json beside it; the frame and t0 in the "
           "file's first lines"),
    Export("design_checks", "Design checks", "JSON, a CSV a table", "Spacecraft model › Design checks › Save...",
           "Folder chosen",
           "In the record; <file>.provenance.json", "In design_checks.json, and <file>.provenance.json beside each "
           "table"),
    Export("model_analyses", "Model analyses", "JSON, a CSV a table", "Spacecraft model › Results › Save...",
           "Folder chosen", "In the record; <file>.provenance.json", "In model_analyses.json (with the run's own "
           "record), and <file>.provenance.json beside each table"),
    Export("thermal", "Thermal analysis", "JSON, CSV tables and series, SVG and PNG plots",
           "Thermal › Results › Save...", "Folder chosen", "In the record; <file>.provenance.json",
           "In thermal.json (with the run's own record), and <file>.provenance.json beside each table, series "
           "and plot"),
    Export("plan", "Operations plan", "JSON (spacemissionstudio-plan)", "Run › Plan › Save plan...", "plan.json",
           "In the file", "In the file: the tool version, the scenario's SHA-256, the geometry, seed and settings"),
    Export("operations", "Operations products", "CSV, iCalendar, JSON, CCSDS OEM and AEM, Markdown",
           "Run › Plan › Export...", "Folder chosen", "In each file; <file>.provenance.json",
           "In each file's header or COMMENT lines where its format has room, else <file>.provenance.json beside it; "
           "the plan's SHA-256 in each"),
    Export("operations_robustness", "Plan robustness batch", "Monte Carlo archive", "Run › Plan › Save batch...",
           "Folder chosen", "archive.provenance.json", "archive.provenance.json: the seed and the draw settings"),
    Export("reentry_json", "Re-entry estimate", "JSON",
           "Orbit › Lifetime and disposal › Re-entry casualty (preliminary) › Save...",
           "reentry.json", "In the file", "In the file: the rules in effect, each part's fate and the scenario's "
           "SHA-256"),
    Export("fsw_project", "Flight software", "C project (CMake)", "Software › Projects › Export...",
           "Folder chosen", "manifest.json", "manifest.json in the folder"),
    Export("sil_report", "SIL report", "JSON, residuals CSV", "Software › SIL runs › Save report...",
           "File chosen", "In the report", "In the report: the binary's and the configurations' SHA-256"),
    Export("ccsds_orbits", "Starting orbits", "CCSDS OPM, or OMM for a TLE", "File › Export orbits as CCSDS...",
           "Folder chosen", "In the file", "COMMENT lines: the scenario's name and hash"),
    Export("ccsds_oem", "Ephemeris", "CCSDS OEM, a file a spacecraft",
           "Results › Plots › Export... › Export all › CCSDS ephemeris (OEM)...", "Folder chosen", "In the file",
           "COMMENT lines: the run's provenance"),
    Export("calculation_report", "Calculation report", "Markdown and HTML",
           "Exports › All exports › Calculation report...", "Folder chosen", "In the report",
           "In the report: the run's versions, start time and scenario SHA-256; each figure's trace and the series' "
           "lineage, as in trace.json"),
    Export("model_obj", "3D model", "OBJ and MTL, or glTF", "Tools › 3D Model... › Export mesh...", "<spacecraft>.obj",
           "None"),
)
_HEADERS = ("Export", "Last written\n[UTC]", "Format", "Made in", "Default destination", "Provenance")
_LAST = 1  # the column of the time last written
_WRAPPED = (0, 2, 3, 4, 5)  # the columns of text, which wrap; the time stays on one line


class _ReportWorker(QThread):
    """The calculation report written off the GUI thread. It has no
    parent (see the module's docstring)."""

    finished_ok = Signal(str)  # the folder written
    failed = Signal(str)

    def __init__(self, folder: Path, result, title: str) -> None:
        super().__init__()
        self._folder, self._result, self._title = Path(folder), result, title

    def run(self) -> None:
        from ..engine import events, trace_report

        try:
            trace_report.write(self._folder, self._result, events.extract_events(self._result), title=self._title)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            self.failed.emit(str(exc))
            return
        self.finished_ok.emit(str(self._folder))


# The report threads running, kept until each ends. A worker emits its
# result from inside run(): when the page's slot runs, the thread can still
# be returning, and a QThread destroyed then -- the page's child deleted
# with the page, or its last reference dropped -- aborts the process
# ("QThread: Destroyed while thread '' is still running", SRelD K-44).
_REPORTS: set = set()


class ExportsPage(QWidget):
    """The table of exports; ``open_requested`` carries the key of the one
    whose view should open."""

    open_requested = Signal(str)
    report_written = Signal(str)  # the folder of a calculation report

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE["lg"], SPACE["lg"], SPACE["lg"], SPACE["lg"])
        layout.setSpacing(SPACE["sm"])
        note = set_role(QLabel("Every file the app writes, where it is made and what is written with it. Enter or "
                               "a double-click opens the view that makes one."), tone="secondary")
        note.setWordWrap(True)
        layout.addWidget(note)
        # A run older than the editor (audit HF-05 (b)): what is exported of it says so.
        self.stale_note = set_role(QLabel("The scenario in the editor was changed after the run shown. What you "
                                          "export of this run is marked: STALE in the footer of an image, "
                                          "\"scenario_matches_editor\": false in its provenance."), tone="caution")
        self.stale_note.setWordWrap(True)
        self.stale_note.setVisible(False)
        layout.addWidget(self.stale_note)
        row = QHBoxLayout()
        self.report_button = QPushButton("Calculation report...")
        self.report_button.setToolTip("The shown run's figures, how each was computed, and what made each series, "
                                      "as Markdown and HTML files in a folder you choose")
        self.report_button.clicked.connect(self._on_report)
        row.addWidget(self.report_button)
        row.addStretch(1)
        layout.addLayout(row)
        self._result, self._title, self._worker = None, "", None
        self.set_run(None)
        self.table = DataTable("No exports.")
        # No sideways scroll at 1280 px (UI-27); the text columns wrap, so every entry reads whole (UI audit B12).
        self.table.set_fit_width(wrap=_WRAPPED)
        self.table.view.activated.connect(self._on_activated)
        layout.addWidget(self.table, 1)
        export_log.signals.changed.connect(self._on_logged)
        self._stale = False
        self.refresh()

    def set_editor_differs(self, differs: bool) -> None:
        """Whether the editor's scenario differs from the shown run's (audit HF-05 (b))."""
        self.stale_note.setVisible(differs)

    def set_run(self, result, title: str = "") -> None:
        """The run whose calculation report the page writes (None: none)."""
        self._result, self._title = result, title
        self.report_button.setEnabled(result is not None)
        self.report_button.setStatusTip("" if result is not None else "Off: no run is shown. Run the scenario first.")

    def _on_report(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Calculation report: the folder")
        if folder:
            self.write_report(Path(folder))

    def write_report(self, folder: Path) -> bool:
        """Write the calculation report of the shown run into ``folder``, in
        a worker; False when no run is shown or one is being written."""
        if self._result is None or self._worker is not None:
            return False
        worker = _ReportWorker(folder, self._result, self._title)
        worker.finished_ok.connect(self._on_report_written)
        worker.failed.connect(self._on_report_failed)
        _REPORTS.add(worker)
        worker.finished.connect(lambda: _REPORTS.discard(worker))
        worker.finished.connect(self._on_worker_finished)
        self._worker = worker
        self.report_button.setEnabled(False)
        worker.start()
        return True

    def wait_for_report(self, timeout_ms: int = 30000) -> None:  # [ms]
        """Wait for a report being written (for tests and the window's close)."""
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def _end_report(self) -> None:
        """The worker's result came: wait for its thread to return (at most
        microseconds, it emitted from its last line), then let it go."""
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.wait()
        self.report_button.setEnabled(self._result is not None)

    def _on_worker_finished(self) -> None:
        # The thread ended without a result (an error it did not expect):
        # the page is free again. After a result this does nothing.
        if self.sender() is self._worker:
            self._end_report()

    def _on_report_written(self, folder: str) -> None:
        from .feedback import show_toast

        self._end_report()
        export_log.record("calculation_report", folder)
        show_toast(self.window(), f"Calculation report written to {folder}")
        self.report_written.emit(folder)

    def _on_report_failed(self, message: str) -> None:
        from .feedback import show_toast

        self._end_report()
        show_toast(self.window(), f"Calculation report not written: {message}", kind="error")

    def refresh(self) -> None:
        """The table again, with the times of the export log."""
        rows = []
        for export in EXPORTS:
            last = export_log.last(export.key)
            when, path = last if last is not None else ("never", "")
            tooltips = {5: export.provenance_detail} if export.provenance_detail else {}
            if path:
                tooltips[_LAST] = path
            rows.append(Row((export.name, when, export.file_format, export.made_in, export.destination,
                             export.provenance), tooltips=tooltips))
        self.table.set_table(_HEADERS, rows, stretch=-1)  # fitted to the page; the last column takes what is left
        self._stale = False

    def last_written(self, key: str) -> str:
        """The "Last written" cell of export ``key``."""
        return self.table.cell([export.key for export in EXPORTS].index(key), _LAST)

    def _on_logged(self, _key: str) -> None:
        if self.isVisible():
            self.refresh()
        else:
            self._stale = True  # refreshed when shown

    def showEvent(self, event) -> None:
        if self._stale:
            self.refresh()
        super().showEvent(event)

    def _on_activated(self, index) -> None:
        row = self.table.proxy.mapToSource(index).row()
        self.open_requested.emit(EXPORTS[row].key)
