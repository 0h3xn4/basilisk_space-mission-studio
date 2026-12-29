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
"""The Compare tab (docs/ux-audit.md U-33): tick two or more runs, of this
session or saved from earlier ones (decision 5), and compare them.

The oldest ticked run is the base; every other is compared with it
(old -> new):

- **Summary**: each run's headline figures (:mod:`engine.run_summary`)
  with a delta column per run;
- **Inputs**: every input that differs from the base
  (:mod:`engine.scenario_diff`), by its words and unit (audit UX-11);
- **Environment**: what else differs from the base: the versions, the
  reference data files, the configuration and the plugins
  (:func:`engine.run_comparison.environment`, audit HF-10);
- **Trajectory**: how far apart each spacecraft is
  (:mod:`gui.trajectory_compare`, GMAT review GM-08);
- **Events**: each kind of event counted, with its total time, and the
  difference;
- **Plots**: one series of every ticked run, overlaid, or a trajectory
  difference from the base.

After a run its run and the one before it are ticked. With exactly the
shown run and one other ticked, Results draws that other dashed (and
choosing a run under Results' "Compare with" ticks the pair here).
Delete removes a saved run from disk (not the run shown).

**Export JSON...** writes the comparison of exactly two ticked runs, the
older as ``a``, as the command line's ``compare --out`` writes it
(:func:`engine.run_comparison.json_text`, decision FA-11), in a worker
thread. A reproduced bundle (Exports › Reproduce a bundle..., FA-14)
lists the bundle's run as an extra run before the others: it is the base,
and it cannot be deleted (it stays in its folder).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from PySide6.QtCore import QThread, QTimer, QUrl, Qt, Signal

from . import webengine_setup  # sets the Chromium flags, before QtWebEngine is imported
from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: E402
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
                               QSplitter, QTabWidget, QVBoxLayout, QWidget)

from .. import temp_folders
from ..engine import events as event_model
from ..engine import run_comparison, run_summary, scenario_diff
from ..engine.series_names import device_column_labels
from ..schema.fields import readable
from ..plot_categories import column_order
from ..plot_categories import shown as _shown_in
from . import copy_as_script, export_log, native_plots, plot_page, trajectory_compare, units
from .background_threads import wait_for_pandas
from .data_table import DataTable, Row
from .feedback import report
from .model_worker import SerialWorker
from .theme import SERIES_COLORS, TOKENS, on_change, set_role
from .theme import plotly_template as pt
from .widgets import ComboBox, EmptyState, set_off_reason

_S_PER_H = 3600.0  # [s/h]


def _table() -> DataTable:
    """A comparison table (UI overhaul M6b: a DataTable)."""
    return DataTable("Tick two or more runs to compare them.")


def _home_relative(path: Path) -> str:
    """``~/.spacemissionstudio/runs`` rather than the full home path."""
    try:
        return str(Path("~") / path.relative_to(Path.home()))
    except ValueError:
        return str(path)


def _signed(value: float, decimals: int) -> str:
    text = f"{value:+.{decimals}f}"
    return "0" if float(text) == 0.0 else text


def _short(record) -> str:
    return getattr(record, "short_name", "") or f"Run {record.number}"


def comparison_label(record) -> str:
    """How the JSON names a run: "run 2", as ``compare 1 2 --out`` does."""
    return trajectory_compare.comparison_name(record)


def run_provenance(record) -> dict | None:
    """The run's provenance as the run store keeps it (``compare --out``
    writes the saved one); a run not saved yet gives its result's."""
    saved = getattr(record, "saved", None)
    if saved is not None:
        return saved.provenance
    provenance = getattr(record, "provenance_record", None)
    if provenance is not None:
        return provenance
    result = record.result
    return result.provenance.to_dict() if result is not None and result.provenance is not None else None


class _ExportWorker(QThread):
    """The comparison of two runs computed and written off the GUI thread."""

    finished_ok = Signal(str)  # the path written
    failed = Signal(str)

    def __init__(self, path: Path, a, b, parent=None) -> None:
        super().__init__(parent)
        # What the job reads, taken now on the GUI thread: the records' series are read back there.
        self._path = Path(path)
        self._inputs = (a.scenario, a.result, comparison_label(a), run_provenance(a),
                        b.scenario, b.result, comparison_label(b), run_provenance(b))

    def run(self) -> None:
        a_scenario, a_result, a_label, a_provenance, b_scenario, b_result, b_label, b_provenance = self._inputs
        try:
            found = run_comparison.compare(a_scenario, a_result, b_scenario, b_result, a_label, b_label)
            self._path.write_text(run_comparison.json_text(found, a_provenance, b_provenance), encoding="utf-8")
        except Exception as exc:  # noqa: BLE001 -- said in a toast, never a crashed thread
            self.failed.emit(str(exc))
            return
        self.finished_ok.emit(str(self._path))


ADD_EPHEMERIS = "Add ephemeris..."
_EXPORTS: set = set()  # the export threads running, kept until each ends (not a widget's child)


def _shown(name: str, series):
    """How ``series`` is plotted, in the units Settings > Appearance > Plot
    units chooses, as on the Plots page."""
    return _shown_in(name, series, recorded=units.plot_units() == "recorded")


class CompareWidget(QWidget):
    """The Compare view of Results."""

    compare_chosen = Signal(object)  # the run Results draws dashed, or None
    delete_requested = Signal(object)  # a gui.run_history.RunRecord
    run_requested = Signal()  # the empty state's Run (FA-6)
    export_changed = Signal()  # Export JSON... turned on or off (File › Export run comparison... follows it)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        self.empty_label = EmptyState("No runs to compare", "Run the scenario twice (or two versions of it) to compare "
                                      "the runs here. Runs are saved, so the runs of earlier sessions show here too.",
                                      "Run")
        self.empty_run_button = self.empty_label.button  # secondary: the top bar's Run is the one accent (UI-03)
        self.empty_run_button.clicked.connect(self.run_requested)
        self.empty_ephemeris_button = self.empty_label.add_action(ADD_EPHEMERIS)
        layout.addWidget(self.empty_label, 1)
        self.content = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(self.content, 1)

        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.addWidget(QLabel("Runs (tick two or more):"))
        self.run_list = QListWidget()
        self.run_list.setAccessibleName("Runs to compare")
        self.run_list.setWordWrap(True)
        self.run_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.run_list.itemChanged.connect(self._on_item_changed)
        self.run_list.currentItemChanged.connect(self._update_delete_button)
        side_layout.addWidget(self.run_list, 1)
        buttons = QHBoxLayout()
        self.delete_button = QPushButton("Delete run...")
        self.delete_button.setToolTip("Remove the selected run from disk.")
        self.delete_button.clicked.connect(self._on_delete)
        buttons.addWidget(self.delete_button)
        self.ephemeris_button = QPushButton(ADD_EPHEMERIS)
        for button in (self.ephemeris_button, self.empty_ephemeris_button):
            button.setToolTip("Compare the run with an ephemeris of another tool or of real data: a CCSDS OEM file")
            button.clicked.connect(self._on_add_ephemeris)
        self._ephemeris_worker = SerialWorker(self)
        self._ephemeris_worker.finished.connect(self._on_ephemeris_read)
        self._ephemeris_count = 0
        buttons.addWidget(self.ephemeris_button)
        buttons.addStretch(1)
        side_layout.addLayout(buttons)
        self.store_label = QLabel("")
        self.store_label.setWordWrap(True)
        set_role(self.store_label, tone="secondary")
        side_layout.addWidget(self.store_label)
        self.content.addWidget(side)

        main = QWidget()
        main_layout = QVBoxLayout(main)
        main_layout.setContentsMargins(0, 0, 0, 0)
        self._build_reproduction_panel(main_layout)
        status_row = QHBoxLayout()
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        status_row.addWidget(self.status_label, 1)
        # As compare --out writes it (FA-11); secondary: the top bar's Run is the one accent (UI-03).
        self.export_button = QPushButton("Export JSON...")
        self.export_button.setToolTip("Write the comparison of the two ticked runs as JSON: the scenario "
                                      "and environment differences, the figures with b - a, the events and both provenances, "
                                      "as 'spacemissionstudio compare --out' writes it.")
        self.export_button.clicked.connect(self.on_export)
        status_row.addWidget(self.export_button, 0, Qt.AlignmentFlag.AlignTop)
        # The ticked runs run again and compared through the API (decision TR-135); below the row when narrow.
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        main_layout.addLayout(copy_as_script.row(status_row, self.copy_script_button))
        self._export_worker: _ExportWorker | None = None
        self.views = QTabWidget()
        self.summary_table = _table()
        self.summary_table.setAccessibleName("Summary")
        self.inputs_table = _table()
        self.inputs_table.setAccessibleName("Inputs that differ")
        self.environment_table = _table()
        self.environment_table.setAccessibleName("Environment differences")
        self.events_table = _table()
        self.events_table.setAccessibleName("Events")
        self.views.addTab(self.summary_table, "Summary")
        self.views.addTab(self.inputs_table, "Inputs")
        self.views.addTab(self.environment_table, "Environment")
        self.views.addTab(self.events_table, "Events")
        self.trajectory_tab = trajectory_compare.TrajectoryTab()
        self.trajectory_tab.plot_requested.connect(self.show_plot_of)
        self.views.addTab(self.trajectory_tab, "Trajectory")
        plots = QWidget()
        plots_layout = QVBoxLayout(plots)
        plots_layout.setContentsMargins(0, 0, 0, 0)
        picks = QHBoxLayout()
        picks.addWidget(QLabel("Series:"))
        self.series_combo = ComboBox()
        self.series_combo.setAccessibleName("Series to overlay")
        self.series_combo.currentIndexChanged.connect(self._on_series_changed)
        picks.addWidget(self.series_combo, 3)
        self.column_combo = ComboBox()
        self.column_combo.setAccessibleName("Column")
        self.column_combo.currentIndexChanged.connect(self._draw_plot)
        picks.addWidget(self.column_combo, 1)
        plots_layout.addLayout(picks)
        # The C++ plot where the installation has it (decision CPP-8), else a web page.
        self.native_plot = native_plots.NativePlots(self) if native_plots.library() else None
        self.web_view = None
        if self.native_plot is None:
            webengine_setup.guard_profile()  # the app's own pages only (network.md)
            self.web_view = QWebEngineView()
        self.plot_view = self.web_view or self.native_plot.widget
        plots_layout.addWidget(self.plot_view, 1)
        on_change(self._on_theme_changed)
        self.plots_page = plots
        self.views.addTab(plots, "Plots")
        main_layout.addWidget(self.views, 1)
        self.content.addWidget(main)
        self.content.setStretchFactor(0, 0)
        self.content.setStretchFactor(1, 1)
        self.content.setSizes([300, 900])  # [px]

        self._page_dir = temp_folders.temporary_directory(temp_folders.COMPARE_PAGE)
        self._extra_runs: list = []  # a reproduced bundle's run, listed before the others (FA-14)
        self._runs: list = []
        self._current = None
        self._checked: set = set()
        self._seen_current: int | None = None
        self._updating = False
        self._summaries: dict[int, dict] = {}
        self._event_tables: dict[int, dict] = {}
        self.figure: go.Figure | None = None
        self.set_runs([], None)

    # -- a reproduced bundle (FA-14) -----------------------------------------

    def _build_reproduction_panel(self, layout) -> None:
        """The answer of Exports › Reproduce a bundle...: its verdict as a
        status, then the lines 'reproduce' prints, one note each (the series
        that differ and DIFFERS: lines as warnings)."""
        from .badges import MUTED, StatusBadge
        from .theme import SPACE
        from .value_sheet import NoteList

        self.reproduction_panel = QWidget()
        self.reproduction_panel.setObjectName("reproductionPanel")
        column = QVBoxLayout(self.reproduction_panel)
        column.setContentsMargins(0, 0, 0, SPACE["sm"])
        column.setSpacing(SPACE["xs"])
        head = QHBoxLayout()
        self.reproduction_verdict = StatusBadge(MUTED, "")
        head.addWidget(self.reproduction_verdict)
        self.reproduction_title = set_role(QLabel(""), tone="secondary")
        self.reproduction_title.setWordWrap(True)
        head.addWidget(self.reproduction_title, 1)
        self.reproduction_close = set_role(QPushButton("Close"), variant="ghost")
        self.reproduction_close.setToolTip("Hide the reproduction's report; the bundle's run stays in the list.")
        self.reproduction_close.clicked.connect(self.reproduction_panel.hide)
        head.addWidget(self.reproduction_close, 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(head)
        self.reproduction_warnings = NoteList("warning")
        column.addWidget(self.reproduction_warnings)
        self.reproduction_notes = NoteList("note")
        column.addWidget(self.reproduction_notes)
        self.reproduction_panel.hide()
        layout.addWidget(self.reproduction_panel)

    def show_reproduction(self, bundle: Path, lines: list[str], reproduced: bool) -> None:
        """Show the report of a reproduction of ``bundle``: ``lines`` as
        'reproduce' prints them (the verdict first)."""
        from .badges import DANGER, SUCCESS

        verdict, rest = (lines[0], [line.strip() for line in lines[1:]]) if lines else ("", [])
        self.reproduction_verdict.set_status(SUCCESS if reproduced else DANGER, verdict.partition(":")[0])
        self.reproduction_title.setText(f"{verdict.partition(':')[2].strip()}. The bundle: {bundle}")
        self.reproduction_title.setToolTip(str(bundle))
        warned = [line for line in rest if line.startswith("DIFFERS:") or not
                  (line.startswith("USED:") or line.startswith("largest difference:"))]
        self.reproduction_warnings.set_notes(warned if not reproduced else
                                             [line for line in warned if line.startswith("DIFFERS:")])
        self.reproduction_notes.set_notes([line for line in rest if line not in self.reproduction_warnings.notes])
        self.reproduction_panel.show()

    def reproduction_text(self) -> str:
        """The report shown, as lines (for tests and copying)."""
        if self.reproduction_panel.isHidden():
            return ""
        head = f"{self.reproduction_verdict.text()}: {self.reproduction_title.text()}"
        return "\n".join(part for part in (head, self.reproduction_warnings.text(), self.reproduction_notes.text())
                         if part)

    # -- the run list -------------------------------------------------------

    def set_runs(self, runs: list, current, chosen_number=None, store_root: Path | None = None) -> None:
        """``runs``: ``gui.run_history.RunRecord`` objects, oldest first;
        ``current``: the one the run views show; ``chosen_number``: the run
        Results compares with it, if any. The extra runs
        (:meth:`set_extra_runs`) come first."""
        self._runs, self._current = list(self._extra_runs) + list(runs), current
        numbers = {r.number for r in self._runs}
        self._summaries = {n: s for n, s in self._summaries.items() if n in numbers}
        self._event_tables = {n: t for n, t in self._event_tables.items() if n in numbers}
        if current is not None and current.number != self._seen_current:
            # a new run: compare it with the run before it (or the one Results compares with)
            self._seen_current = current.number
            earlier = [r.number for r in self._runs if r.number < current.number]
            other = chosen_number if chosen_number in numbers else (earlier[-1] if earlier else None)
            self._checked = {current.number} | ({other} if other is not None else set())
        self._checked &= numbers
        self._updating = True
        self.run_list.clear()
        for record in reversed(self._runs):
            shown = current is not None and record.number == current.number
            # two lines, so a narrow column holds them: "Run 2, 09:09 (shown)" over the scenario's name
            # The file too (audit HF-06): two studies made from one template have one scenario name.
            path = getattr(record, "scenario_path", None)
            text = (f"{record.name}{', cancelled' if record.cancelled else ''}{' (shown)' if shown else ''}\n"
                    f"{record.scenario.get('name', '')}" + (f" · {Path(path).name}" if path else ""))
            item = QListWidgetItem(text)
            item.setData(Qt.ItemDataRole.UserRole, record.number)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if record.number in self._checked else Qt.CheckState.Unchecked)
            saved = getattr(record, "saved", None)
            item.setToolTip(record.label + (f"\nFrom {record.file_text}" if hasattr(record, "file_text") else "")
                            + "\n" + (f"Saved as {saved.run_id}" if saved is not None
                                      else "Not saved: kept for this session only")
                            + ("\nPinned: never deleted to make room" if getattr(record, "pinned", False) else ""))
            self.run_list.addItem(item)
        self._updating = False
        self.empty_label.setVisible(len(self._runs) < 2)
        self.empty_ephemeris_button.setVisible(current is not None)
        self.content.setVisible(len(self._runs) >= 2)
        if store_root is not None:
            self.store_label.setText(f"Saved in {_home_relative(Path(store_root))}")
        self._update_delete_button()
        self._refresh()

    def set_extra_runs(self, records: list) -> None:
        """Runs listed before the session's, not from the run store: a
        reproduced bundle's own run (FA-14). Each has a number of its own
        (below 1, so no saved run has it). The ephemeris files added stay.
        Call :meth:`set_runs` after."""
        self._extra_runs = list(records) + self._ephemerides()

    # -- ephemeris files (decision TD-6) ------------------------------------

    def _ephemerides(self) -> list:
        return [r for r in self._extra_runs if isinstance(r, trajectory_compare.EphemerisRecord)]

    def _on_add_ephemeris(self) -> None:
        """Add ephemeris...: ask for the file, then :meth:`add_ephemeris`."""
        from PySide6.QtWidgets import QFileDialog

        path, _filter = QFileDialog.getOpenFileName(self, "Compare with an ephemeris", "",
                                                    "CCSDS OEM (*.oem *.txt *.kvn);;All files (*)")
        if path:
            self.add_ephemeris(Path(path))

    def add_ephemeris(self, path: Path) -> None:
        """Read the OEM at ``path`` in a worker, list it and compare the
        run shown with it, on the Trajectory tab."""
        self._ephemeris_count += 1
        number = -self._ephemeris_count
        self._ephemeris_path = Path(path)
        self._ephemeris_worker.request(lambda: trajectory_compare.read_ephemeris(number, Path(path)))

    def _on_ephemeris_read(self, record, error: str) -> None:
        if record is None:
            report(self, f"Could not open {self._ephemeris_path.name}: {error.partition(': ')[2] or error}")
            return
        self._extra_runs = [r for r in self._extra_runs if getattr(r, "path", None) != record.path] + [record]
        self._list_again()
        self.views.setCurrentWidget(self.trajectory_tab)
        self.set_checked([record.number] + ([self._current.number] if self._current is not None else []))

    def _list_again(self) -> None:
        """The same runs, after a change of the extra ones."""
        self.set_runs([r for r in self._runs if r.number > 0], self._current)

    def follow_results_choice(self, number) -> None:
        """Results' "Compare with" changed: tick the shown run and ``number``
        (or, for "(no comparison)", untick the run it was paired with)."""
        if self._current is None:
            return
        if number is not None:
            self.set_checked([self._current.number, number])
        elif self.chosen_number() is not None and self.chosen_number() > 0:  # an extra run is not in Results' list
            self.set_checked([self._current.number])

    def chosen_number(self):
        """The run Results draws dashed: with exactly the shown run and one
        other ticked, that other; otherwise None."""
        if self._current is None or len(self._checked) != 2 or self._current.number not in self._checked:
            return None
        return next(n for n in self._checked if n != self._current.number)

    def checked_runs(self) -> list:
        """The ticked runs, oldest (the base) first."""
        return [r for r in self._runs if r.number in self._checked]

    def set_checked(self, numbers) -> None:
        """Tick exactly ``numbers`` (for the keyboard-free paths and tests)."""
        self._updating = True
        for index in range(self.run_list.count()):
            item = self.run_list.item(index)
            item.setCheckState(Qt.CheckState.Checked if item.data(Qt.ItemDataRole.UserRole) in set(numbers)
                               else Qt.CheckState.Unchecked)
        self._updating = False
        self._on_item_changed()

    def _on_item_changed(self, *_args) -> None:
        if self._updating:
            return
        self._checked = {self.run_list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.run_list.count())
                         if self.run_list.item(i).checkState() == Qt.CheckState.Checked}
        self._refresh()
        self.compare_chosen.emit(self.chosen_number())

    def _selected_record(self):
        item = self.run_list.currentItem()
        number = item.data(Qt.ItemDataRole.UserRole) if item is not None else None
        return next((r for r in self._runs if r.number == number), None)

    def _update_delete_button(self, *_args) -> None:
        record = self._selected_record()
        shown = record is not None and self._current is not None and record.number == self._current.number
        ephemeris = isinstance(record, trajectory_compare.EphemerisRecord)
        extra = record is not None and record in self._extra_runs and not ephemeris
        self.delete_button.setEnabled(record is not None and not shown and not extra)
        self.delete_button.setToolTip("The run shown cannot be deleted." if shown
                                      else "The bundle's run stays in its folder: it is not in the run store."
                                      if extra else "Take the ephemeris off the list. Its file stays."
                                      if ephemeris else "Remove the selected run from disk.")

    # -- Export JSON... (FA-11) ---------------------------------------------

    def export_pair(self):
        """(a, b): the two ticked runs, the older first, when exactly two
        are ticked, both can be read and no export goes; else None."""
        runs = self.checked_runs()
        if len(runs) != 2 or self._export_worker is not None or any(r.result is None for r in runs):
            return None
        return runs[0], runs[1]

    def export_unavailable(self) -> str:
        """Why Export JSON... is off now ("" when it is on)."""
        if self._export_worker is not None:
            return "Off: an export of the comparison goes. Wait for it to end."
        runs = self.checked_runs()
        if len(runs) != 2:
            return (f"Off: {len(runs)} run(s) are ticked. Tick exactly two runs in Results › Compare: the file "
                    "compares a pair, as 'compare A B --out' does.")
        if any(r.result is None for r in runs):
            return "Off: a ticked run could not be read back (see the Log)."
        return ""

    def _update_export_button(self) -> None:
        reason = self.export_unavailable()
        set_off_reason(self.export_button, not reason, reason)
        self.export_changed.emit()

    # -- Copy as script (decision TR-135) -------------------------------------

    def script_unavailable(self) -> str:
        """Why Copy as script is off now ("" when it is on)."""
        runs = self.checked_runs()
        if len(runs) < 2:
            return f"Off: {len(runs)} run(s) are ticked. Tick two or more runs to compare them first."
        if any(r.result is None for r in runs):
            return "Off: a ticked run could not be read back (see the Log)."
        if any(isinstance(r, trajectory_compare.EphemerisRecord) for r in runs):
            return "Off: an ephemeris file is ticked. The script runs the scenarios again, and a file has none."
        return ""

    def script_text(self) -> str | None:
        """The comparison shown as a Python program (Copy as script): the
        ticked runs' scenarios run again, as they ran, and ``api.compare``
        of the oldest with each other one."""
        from ..engine.analysis_script import ComparedRun, comparison_script

        if self.script_unavailable():
            return None
        found = []
        for record in self.checked_runs():
            provenance = run_provenance(record) or {}
            configuration = provenance.get("configuration") if isinstance(provenance, dict) else None
            overrides = (configuration or {}).get("overrides") or {}
            parameters = {name: entry.get("value") if isinstance(entry, dict) else entry
                          for name, entry in sorted(overrides.items())}
            folder = str(Path(record.scenario_path).parent) if record.scenario_path else None
            found.append(ComparedRun(_short(record), record.scenario, parameters, folder))
        return comparison_script(found)

    def on_export(self) -> None:
        """Export JSON...: ask for the file, then :meth:`export_comparison`."""
        from PySide6.QtWidgets import QFileDialog

        pair = self.export_pair()
        if pair is None:
            reason = self.export_unavailable()
            if reason:
                report(self, reason.removeprefix("Off: "), kind="info")
            return
        a, b = pair
        name = f"comparison_{comparison_label(a)}_{comparison_label(b)}.json".replace(" ", "_")
        path, _filter = QFileDialog.getSaveFileName(self, "Export the run comparison as JSON", name, "JSON (*.json)")
        if path:
            self.export_comparison(Path(path))

    def export_comparison(self, path: Path) -> bool:
        """Write the comparison of the two ticked runs to ``path`` in a
        worker; a toast says when it is written. False when it cannot start."""
        pair = self.export_pair()
        if pair is None:
            return False
        worker = self._export_worker = _ExportWorker(Path(path), *pair)
        worker.finished_ok.connect(self._on_exported)
        worker.failed.connect(self._on_export_failed)
        _EXPORTS.add(worker)
        worker.finished.connect(lambda: _EXPORTS.discard(worker))
        self._update_export_button()
        worker.start()
        return True

    def wait_for_export(self, timeout_ms: int = 30000) -> None:
        """Wait for an export that goes (for tests and the window's close)."""
        worker = self._export_worker
        if worker is not None:
            worker.wait(timeout_ms)
            from PySide6.QtCore import QCoreApplication

            QCoreApplication.processEvents()

    def _end_export(self) -> None:
        worker, self._export_worker = self._export_worker, None
        if worker is not None:
            worker.wait()
        self._update_export_button()

    def _on_exported(self, path: str) -> None:
        self._end_export()
        export_log.record("comparison_json", path)
        report(self, f"Exported the run comparison to {path}", kind="success")

    def _on_export_failed(self, message: str) -> None:
        self._end_export()
        report(self, f"Could not export the run comparison: {message}")

    def _on_delete(self) -> None:
        record = self._selected_record()
        if record is None:
            return
        if isinstance(record, trajectory_compare.EphemerisRecord):
            self._extra_runs = [r for r in self._extra_runs if r is not record]
            self._list_again()
            return
        answer = QMessageBox.question(
            self, "Delete run", f"Delete {record.name}? Its saved series are removed from disk.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.delete_requested.emit(record)

    # -- the views ----------------------------------------------------------

    def _summary(self, record) -> dict:
        if record.number not in self._summaries:
            result = record.result
            found = event_model.extract_events(result)
            self._summaries[record.number] = run_summary.by_key(run_summary.summarize(result, found))
            self._event_tables[record.number] = run_summary.event_table(found)
        return self._summaries[record.number]

    def _on_theme_changed(self, _mode: str) -> None:
        """Rebuild the tables' muted cells and the plot in the new theme,
        after the switch itself has returned."""
        QTimer.singleShot(0, self, self._refresh)

    def _refresh(self) -> None:
        self._update_export_button()
        reason = self.script_unavailable()
        copy_as_script.turn(self.copy_script_button, not reason, reason or copy_as_script.NO_NUMBERS)
        runs = self.checked_runs()
        for table in (self.summary_table, self.inputs_table, self.environment_table, self.events_table):
            table.clear()
        if len(runs) < 2:
            self.status_label.setText("Tick two or more runs to compare them; the oldest ticked is the base.")
            self._fill_series([])
            self.trajectory_tab.set_runs(None, [])
            return
        unreadable = [r for r in runs if r.result is None]
        runs = [r for r in runs if r.result is not None]
        base, others = runs[0], runs[1:]
        self.status_label.setText(
            f"Comparing with {base.name} (the oldest ticked): " + ", ".join(r.name for r in others) + "."
            + ("".join(f" {r.name} could not be read back (see the Log)." for r in unreadable)))
        self.trajectory_tab.set_runs(base, others)
        if not others:
            self._fill_series([])
            return
        self._fill_summary(base, others)
        self._fill_inputs(base, others)
        self._fill_environment(base, others)
        self._fill_events(base, others)
        self._fill_series(runs)

    def _fill_summary(self, base, others) -> None:
        figures = [self._summary(r) for r in [base] + others]
        keys = list(dict.fromkeys(key for run in figures for key in run))
        headings = ["Figure", "Unit", f"{_short(base)} (base)"]
        for other in others:
            headings += [_short(other), f"Δ {_short(other)}"]
        rows = []
        for key in keys:
            sample = next(run[key] for run in figures if key in run)
            base_figure = figures[0].get(key)
            cells = [base_figure.text() if base_figure else "-"]
            for run in figures[1:]:
                figure = run.get(key)
                cells.append(figure.text() if figure else "-")
                cells.append(_signed(figure.value - base_figure.value, figure.decimals)
                             if figure and base_figure else "-")
            rows.append(Row([sample.label, sample.unit, *cells]))
        self.summary_table.set_table(headings, rows, numeric=range(2, len(headings)), stretch=-1)

    def _fill_inputs(self, base, others) -> None:
        diffs = [{path: (mine, theirs) for path, mine, theirs in scenario_diff.diff(base.scenario, other.scenario)}
                 for other in others]
        paths = list(dict.fromkeys(path for diff in diffs for path in diff))
        # Each input by its words and unit, the file's path in its tooltip (audit UX-11).
        headings = ["Input", "Unit", f"{_short(base)} (base)"] + [_short(other) for other in others]
        rows = []
        for path in paths:
            base_value = next(diff[path][0] for diff in diffs if path in diff)
            label, unit = readable(path)
            cells = [label, unit, scenario_diff.short(base_value)]
            tooltips, muted = {0: path, 2: str(base_value)}, set()
            for column, diff in enumerate(diffs, start=3):
                if path in diff:
                    cells.append(scenario_diff.short(diff[path][1]))
                    tooltips[column] = str(diff[path][1])
                else:
                    cells.append("(same)")
                    muted.add(column)
            rows.append(Row(cells, tooltips=tooltips, muted=frozenset(muted)))
        if not paths:
            headings, rows = ["Input"], [Row(["The inputs are the same."])]
        self.inputs_table.set_table(headings, rows, stretch=-1)

    def _fill_environment(self, base, others) -> None:
        """What differs outside the scenario (audit HF-10): one row per item
        that differs between the base and any other run."""
        base_record = run_provenance(base)
        diffs = [{item: (mine, theirs) for item, mine, theirs in
                  run_comparison.environment(base_record, run_provenance(other))} for other in others]
        items = list(dict.fromkeys(item for diff in diffs for item in diff))
        headings = ["Item", f"{_short(base)} (base)"] + [_short(other) for other in others]
        rows = []
        for item in items:
            base_value = next(diff[item][0] for diff in diffs if item in diff)
            cells, tooltips, muted = [item, base_value], {1: base_value}, set()
            for column, diff in enumerate(diffs, start=2):
                if item in diff:
                    cells.append(diff[item][1])
                    tooltips[column] = diff[item][1]
                else:
                    cells.append("(same)")
                    muted.add(column)
            rows.append(Row(cells, tooltips=tooltips, muted=frozenset(muted)))
        if not items:
            recorded = base_record is not None or any(run_provenance(other) is not None for other in others)
            headings = ["Item"]
            rows = [Row(["The same versions, data files and configuration." if recorded else
                         "Not recorded: these runs have no provenance."])]
        self.environment_table.set_table(headings, rows, stretch=-1)
        index = self.views.indexOf(self.environment_table)
        self.views.setTabText(index, f"Environment ({len(items)})" if items else "Environment")

    def _fill_events(self, base, others) -> None:
        for record in [base] + others:
            self._summary(record)  # fills the event tables too
        tables = [self._event_tables[r.number] for r in [base] + others]
        labels = list(dict.fromkeys(label for run in tables for label in run))
        headings = ["Event", f"{_short(base)} (base)"]
        for other in others:
            headings += [_short(other), f"Δ {_short(other)}"]
        rows = []
        for label in labels:
            base_count, base_total = tables[0].get(label, (0, 0.0))
            cells = [f"{base_count} × {base_total:.1f} min"]
            for run in tables[1:]:
                count, total = run.get(label, (0, 0.0))
                cells.append(f"{count} × {total:.1f} min")
                cells.append(f"{count - base_count:+d} × {_signed(total - base_total, 1)} min")
            rows.append(Row([label, *cells]))
        self.events_table.set_table(headings, rows, numeric=range(1, len(headings)), stretch=-1)

    # -- overlaid plots -----------------------------------------------------

    def _fill_series(self, runs: list) -> None:
        from .results_widget import _series_label

        current = self.series_combo.currentData()
        names: dict[str, str] = {}
        for record in runs:
            for name, series in record.result.series.items():
                names.setdefault(name, _series_label(name, series))
        self.series_combo.blockSignals(True)
        self.series_combo.clear()
        if len(runs) >= 2:
            for name, label in trajectory_compare.plot_choices(runs[0], runs[1:]).items():
                self.series_combo.addItem(label, name)
        first_series = self.series_combo.count()  # shown at first: a series, not a difference
        for name in sorted(names, key=lambda n: names[n].lower()):
            self.series_combo.addItem(names[name], name)
            self.series_combo.setItemData(self.series_combo.count() - 1, name, Qt.ItemDataRole.ToolTipRole)
        index = self.series_combo.findData(current) if current is not None else -1
        self.series_combo.setCurrentIndex(index if index >= 0 else (first_series if names else -1))
        self.series_combo.blockSignals(False)
        self._on_series_changed()

    def show_plot_of(self, name: str) -> None:
        """The Plots tab with the series (or the trajectory difference) ``name``."""
        self.series_combo.setCurrentIndex(self.series_combo.findData(name))
        self.views.setCurrentWidget(self.plots_page)

    def _on_series_changed(self, *_args) -> None:
        name = self.series_combo.currentData()
        run = next((r for r in self.checked_runs() if r.result is not None and name in r.result.series),
                   None) if name else None
        series = run.result.series[name] if run is not None else None
        current = self.column_combo.currentData()
        self.column_combo.blockSignals(True)
        self.column_combo.clear()
        if name and name.startswith(trajectory_compare.PLOT_PREFIX):
            for index, label in enumerate(trajectory_compare.columns(name)):
                self.column_combo.addItem(label, index)
            self.column_combo.setCurrentIndex(max(self.column_combo.findData(current), 0))
        if series is not None:
            display = _shown(name, series)
            # a wheel's name, not wheel_0 (SRelD K-46)
            labels = {**(display.columns or {}), **device_column_labels(run.scenario).get(name, {})}
            for index in column_order(series, display):
                column = series.columns[index]
                self.column_combo.addItem(str(labels.get(column, column)), index)
            found = self.column_combo.findData(current) if current is not None else -1
            self.column_combo.setCurrentIndex(max(found, 0))
        self.column_combo.setVisible(self.column_combo.count() > 1)
        self.column_combo.blockSignals(False)
        self._draw_plot()

    def _plot_lines(self, name: str, column: int) -> tuple[str, list[tuple]]:
        """``(axis title, [(place among the ticked runs, legend, time_s, values)])``
        of the series ``name``, or of the difference it names (the base has no line then)."""
        checked = [r for r in self.checked_runs() if r.result is not None]
        if len(checked) < 2:
            return "", []
        if name.startswith(trajectory_compare.PLOT_PREFIX):
            label, unit, found = trajectory_compare.plot_lines(checked[0], checked[1:], name, column)
            return units.axis_title(label, unit), [(checked.index(record), f"{record.name} from {checked[0].name}",
                                                    time_s, values) for record, time_s, values in found]
        runs = [r for r in checked if name in r.result.series]
        if len(runs) < 2:
            return "", []
        display = _shown(name, runs[0].result.series[name])
        lines = []
        for index, record in enumerate(runs):
            series = record.result.series[name]
            if column < series.data.shape[1]:
                lines.append((index, record.name + (" (base)" if index == 0 else ""), series.time_s,
                              series.data[:, column] * display.factor))
        return units.axis_title(display.y_label, display.unit), lines

    def _draw_plot(self, *_args) -> None:
        from .results_widget import _display_indices, _page_style, _plotlyjs_path, _template_layout

        name, column = self.series_combo.currentData(), self.column_combo.currentData()
        y_title, lines = self._plot_lines(name, column) if name and column is not None else ("", [])
        if not lines:
            self.figure = None
            empty = "Tick two or more runs to overlay a series."
            if self.native_plot is not None:
                self.native_plot.show([native_plots.text_figure(empty)])
                return
            self.web_view.setHtml(f"<html><head><style>{pt.page_css(TOKENS)}</style></head><body>"
                                  f"<div class='empty'>{empty}</div></body></html>", QUrl())
            return
        recorded = units.plot_units() == "recorded"  # elapsed seconds, as the plots and the exports
        x_scale = 1.0 if recorded else _S_PER_H
        x_title = "Elapsed time since t0, TDB [s]" if recorded else "Elapsed time since t0, TDB [h]"
        wait_for_pandas()  # plotly reads pandas; a batch's worker may be importing it (SRelD K-44)
        fig = go.Figure()
        for index, label, time_s, values in lines:
            keep = _display_indices(values)
            fig.add_trace(go.Scatter(
                x=np.asarray(time_s)[keep] / x_scale, y=values[keep], mode="lines", name=label,
                # the base solid, the others dashed: where runs agree, both still show
                line=dict(color=SERIES_COLORS[index % len(SERIES_COLORS)], width=2,
                          dash="solid" if index == 0 or name.startswith(trajectory_compare.PLOT_PREFIX) else "dash")))
        axis = dict(pt.axis(TOKENS), exponentformat="none", separatethousands=True)
        fig.update_layout(
            **_template_layout(),
            title=pt.title(TOKENS, self.series_combo.currentText()),
            xaxis=dict(axis, title_text=x_title), yaxis=dict(axis, title_text=y_title),
            showlegend=True, legend=dict(orientation="h", y=-0.18, font=dict(color=TOKENS["text.secondary"])),
            margin=dict(l=70, r=30, t=60, b=80))
        self.figure = fig
        if self.native_plot is not None:
            self.native_plot.show([fig])
            return
        html = plot_page.build_page([fig.to_json()], "1x1", 0, [True],
                                    QUrl.fromLocalFile(str(_plotlyjs_path())).toString(), _page_style())
        page = Path(self._page_dir.name) / "compare.html"
        if not page.parent.is_dir():
            return
        page.write_text(html, encoding="utf-8")
        self.web_view.load(QUrl.fromLocalFile(str(page)))
