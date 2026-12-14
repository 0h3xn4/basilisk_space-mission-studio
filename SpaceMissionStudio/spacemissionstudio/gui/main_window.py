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

"""MainWindow: the top-level PySide6 window. Wires
:class:`ScenarioEditorWidget`, :class:`ResultsWidget`, and
:class:`KernelStatusWidget` together via File/Run menu actions.

No scenario or simulation logic lives here -- everything goes through
``ScenarioEditorWidget.to_scenario()``/``from_scenario()``,
``schema.load_scenario()``/``Scenario.save()``, and :class:`RunWorker`,
which is the "decoupled from the sim engine via a clean API/service
layer" requirement in practice: this class could be deleted and replaced
with a different UI toolkit entirely without touching
``schema``/``engine``.
"""

from __future__ import annotations

import dataclasses
import functools
import hashlib
import logging
import re
from datetime import datetime, UTC
import time
import weakref
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QEvent, Qt, QTimer
from PySide6.QtGui import QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QToolButton,
    QDialog,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QScrollArea,
    QDockWidget,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import history, output_provenance, scenario_files
from ..engine import monte_carlo_results, run_store
from ..engine.findings import level as warning_level, not_flyable, results_affected
from ..engine.series_names import device_column_labels, featured_series
from ..logging_setup import get_log_file_path
from ..schema.command import runs_sequence, script_blocks
from ..schema.scenario import Scenario, ScenarioValidationError, load_scenario, new_scenario_id
from . import autosave
from . import export_log
from .actions import ActionRegistry
from .menu_bar import build_menu_bar
from .background_threads import start_detached
from .breakout import BACK_TEXT, OPEN_TEXT, SHORTCUT as BREAKOUT_SHORTCUT, Breakouts
from .app_shell import (DockTitleBar, NoScenarioState, RunProgressStrip, StatusBarItems, StatusChip,
                        SteadyToolButton, TopBar, source_of)
from .feedback import RunProblemsBanner, StaleResultsBanner, bring_into_view, report, show_status, show_toast
from .icons import toolbar_icon
from .data_panel_widget import NOT_READ, DataPanelWidget
from .event_timeline_widget import EventTimelineWidget
from .exports_page import ExportsPage
from . import recent_files
from .load_scenario_widget import TEMPLATES_DIR, LoadScenarioWidget
from . import trace_affordance
from .calculation_panel import CalculationPanel
from .mission_dashboard_widget import MissionDashboardWidget
from .mission_output_widget import MissionOutputWidget
from .monte_carlo_results_widget import RUN_CASE_TIP, MonteCarloResultsWidget
from .results_widget import ResultsWidget
from .problem_location import (GROUND_STATION, JSON_VIEW, MISSION_SEQUENCE, OPERATIONS, PROPAGATION, SCENARIO,
                               SPACECRAFT, locate, locate_field)
from .run_worker import MonteCarloWorker, RunWorker
from .scenario_editor import ScenarioEditorWidget
from .budget_widget import BudgetWidget
from .budgets_area import BudgetsViews
from .design_checks_widget import DesignChecksWidget
from .model_analyses_widget import ModelAnalysesWidget
from .fsw_workbench_widget import FlightSoftwareWidget
from .lifetime_widget import LifetimeWidget
from .thermal_widget import ThermalWidget
from .pipeline_view import PipelineView
from .plan_widget import PlanWidget
from .scenario_explainer_widget import ScenarioExplainerWidget
from .settings_page import SettingsPage
from .shell import AreaPage, AreaStack, Shell
from .spacecraft_editor import prepare_labels
from .time_cursor import TimeCursor, describe as describe_time
from .undo_history import ScenarioHistory
from .run_history import RunHistory, belongs_to, same_file
from .run_history_view import HistoryEntry, RunHistoryView, run_entry, utc_text
from .results_overview import ResultsOverview
from ..engine.live_view import LiveFeed
from .mission_view_widget import LAYOUTS as MAP_LAYOUTS, MissionViewWidget
from .run_page import RunPage
from .widgets import TabWidget, connect_while_alive, make_window, show_window
from .theme import (CONTENT_MAX_WIDTH_PX, INSPECTOR_MIN_WINDOW_PX, INSPECTOR_WIDTH, apply_theme, current_theme,
                    follow_system, icon, resolve_theme, set_theme_setting, theme_setting)
from .compare_widget import CompareWidget
from .link_budget_window import LinkBudgetWindow
from .workspace_panels import InspectorWidget, LogViewWidget, ProblemsWidget, install_log_view

_FILE_FILTER = "SpaceMissionStudio scenario (*.json)"


def _in_budgets(path: str) -> bool:
    """Whether a spacecraft field's path is in its ``budgets`` section."""
    return path == "budgets" or path.startswith(("budgets.", "budgets["))


def _is_template(path: Path | None) -> bool:
    """Whether ``path`` is in the built-in templates folder."""
    try:
        return path is not None and Path(path).resolve().parent == TEMPLATES_DIR.resolve()
    except OSError:
        return False
_HISTORY_SETTLE_MS = 400  # [ms] an edit is recorded for undo once typing pauses this long

# [ms] Design-philosophy roadmap item M4 (docs/ux_roadmap.md) -- how
# often _on_autosave_tick() writes a crash-recovery copy of the
# scenario currently being edited, while it's dirty. Not tuned to any
# specific benchmark: frequent enough that a crash loses at most half a
# minute of edits, infrequent enough that the per-tick
# to_scenario()+validate()+JSON-write cost (cheap, but not free) never
# has a chance to matter.
_AUTOSAVE_INTERVAL_MS = 30_000

_logger = logging.getLogger(__name__)
# The Log's record of each run (M5a): start, end, warnings, where it is saved.
_run_logger = logging.getLogger("spacemissionstudio.run")
_RUN_END_STEP_MS = 4  # [ms] between the steps that show a run's end (M6b)
# Why a command is off: its tooltip and its palette entry say it (UI audit UI-40, UI-55).
_NO_SCENARIO_OPEN = "No scenario is open. Open one on Home."
_RUN_GOING = "A run is going. Wait for it to end, or cancel it (Esc)."
_NO_RUN_GOING = "No run is going."
_NO_RUN_SHOWN = "No run is shown: run the scenario, or show a run from Run › History."
_RUN_CANCELLING = "The run is being cancelled: it stops at its next checkpoint."
_NO_OWN_WINDOW = "The view shown has no window of its own: show Results › 3D View, Run › Thermal or Budgets."
# [-] saveState() version: bump when the docks change, so an old layout is ignored. 6: the docks' own title
# bars and the Inspector's width (UI audit B8); a layout of version 5 opens the default layout.
_LAYOUT_VERSION = 6
# A new window narrower than this, or on a narrower screen, starts with the
# Inspector hidden (G8; UI audit UI-06: from 1440 px, theme.INSPECTOR_MIN_WINDOW_PX):
# beside a 1280 px window's content it took a quarter of the width.
_INSPECTOR_MIN_SCREEN_PX = INSPECTOR_MIN_WINDOW_PX  # [px]


def _duration_text(seconds: float) -> str:
    """A run's length for the top bar: "6 s", "2 min 05 s", "1 h 03 min"."""
    seconds = int(round(seconds))
    if seconds < 60:
        return f"{seconds} s"
    if seconds < 3600:
        return f"{seconds // 60} min {seconds % 60:02d} s"
    return f"{seconds // 3600} h {seconds % 3600 // 60:02d} min"


def _with_log_file_hint(message: str) -> str:
    """Appends where the FULL traceback for ``message`` was just logged
    (see ``logging_setup``'s own module docstring) -- direct user
    feedback that a bare error message with nothing else to go on
    (e.g. a raw C++ exception's ``str()``) left no way to actually
    diagnose an unexpected failure. Falls back to ``message`` unchanged
    if logging was never configured (e.g. a test constructing
    MainWindow directly without going through a real entry point).
    """
    log_file = get_log_file_path()
    if log_file is None:
        return message
    return f"{message}\n\nFull details logged to:\n{log_file}"


_EVENT_WORDS = {"pass": ("pass", "passes"), "eclipse": ("eclipse", "eclipses"), "burn": ("burn", "burns"),
                "thruster firing": ("thruster firing", "thruster firings"), "mode": ("mode change", "mode changes"),
                "downlink": ("downlink", "downlinks"), "blinding": ("blinding", "blindings"),
                "obstruction": ("antenna obstruction", "antenna obstructions"),
                "visible": ("visible pass", "visible passes")}


def events_summary(result) -> str:
    """ "4 passes, 15 eclipses" for a run's events, "no events" when it had
    none (the post-run toast, docs/ux-audit.md U-21)."""
    from ..engine.events import KINDS, extract_events

    try:
        events = extract_events(result)
    except Exception:  # noqa: BLE001 -- a summary must never turn a finished run into a failure
        _logger.exception("Counting the run's events failed")
        return ""
    counts = {kind: sum(1 for event in events if event.kind == kind) for kind in KINDS}
    parts = [f"{count} {_EVENT_WORDS.get(kind, (kind, kind + 's'))[count != 1]}"
             for kind, count in counts.items() if count]
    return ", ".join(parts) if parts else "no events"


def _join_finished_worker(worker) -> None:
    """Waits out a previous run's QThread that has emitted its terminal
    signal (see :func:`_retire_worker`); closing the window uses it for the
    retired workers. Here the thread is at most microseconds from done, so
    this never blocks noticeably."""
    if worker is not None and worker.isRunning():
        worker.wait()


def _retire_worker(window, worker) -> None:
    """Keep a previous run's QThread alive until it has returned, without
    waiting for it on the GUI thread (audit 2026-12 UX-01).

    A worker emits its terminal signal (finished_ok/failed/cancelled) from
    INSIDE its own ``run()``, so the slot that re-enables Run can execute
    while that thread is still returning. Dropping the last Python
    reference to a still-running QThread makes Qt abort the whole process
    ("QThread: Destroyed while thread is still running") -- found by
    looping the test suite, where exactly that race aborted ~1 run in 3.
    Until 2.24 this called ``QThread.wait()``: when a second run started
    while the first was still going (the stale banner's Re-run), the GUI
    thread then waited for the whole first run. Now the window keeps the
    reference in ``_retired_workers`` and drops it when the thread's own
    ``finished`` signal comes.
    """
    if worker is None or not worker.isRunning():
        return
    retired = window._retired_workers
    retired.append(worker)

    def drop() -> None:
        if worker in retired:
            retired.remove(worker)

    worker.finished.connect(drop)
    if not worker.isRunning():  # it returned between the check and the connection
        drop()


class MainWindow(QMainWindow):
    def __init__(self, prompt_startup_fetch: bool = True, check_autosave_recovery: bool = True):
        super().__init__()
        # Wider default than before: the scenario form's own natural
        # content width (~576px, e.g. the "Full attitude (sensors,
        # actuators, FSW, power)" mode combo) needs a genuinely wide left
        # pane, and giving the left pane a smaller SHARE of the window
        # (see the splitter setup below) without also growing the window
        # itself would starve that content back down to where it needed
        # its own horizontal scrollbar.
        self.resize(1400, 850)

        self._current_path: Path | None = None
        # A customized template has no file yet: its own files are in the templates' folder (decision SAF-1).
        self._customized_from: Path | None = None
        self._dirty = False
        # The views that can open in a window of their own (gui.breakout), registered below.
        self.breakouts = Breakouts(self, actions=self._breakout_actions)
        # The landing page (owner's decision of 2026-11-10): the window starts
        # with no scenario open, on Home; the editor keeps its blank default
        # inside, but every area, command and run list behaves as if nothing
        # were open until New, Open, a recent file, a template or a restored
        # autosave opens one (_set_scenario_open).
        self._scenario_open = False
        # Which kept runs are listed (Results, Run > History, Compare): those
        # of the open scenario (docs/DECISIONS.md, "earlier runs only with
        # their scenario"), by its scenario ID and file (audit HF-06,
        # gui.run_history.belongs_to), and the runs made since it was opened.
        self._runs_scenario_name: str | None = None  # a run of 2.25.0 or earlier is matched by name; None: none
        self._runs_ids: set[str] = set()  # the open scenario's ID (the file's, or the one given it)
        self._runs_path: Path | None = None  # its file (None: a new scenario)
        self._runs_file_has_id = False  # the file holds the ID (else runs of the same file are its too)
        self._opened_name = ""  # the scenario's name as opened: Save As from a template names it after its file
        self._last_run_path: Path | None = None  # the file the last run started from (audit HF-06)
        self._open_serial = 0  # [-] counts the scenarios opened in this session
        self._run_open_serial = 0  # [-] _open_serial when the last run started
        self._runs_since_open: set[int] = set()  # numbers of the runs kept since the scenario was opened
        self._extras_since_open: set[int] = set()  # id() of History's extra entries since then
        self._run_worker: RunWorker | None = None
        self._retired_workers: list = []  # earlier runs' threads still returning (_retire_worker)
        self._header_before_run: str | None = None  # the top bar's run text before a run (_show_run_going)
        self._live_feed: LiveFeed | None = None  # the run shown live in Results › 3D View (engine.live_view)
        self._mc_worker: MonteCarloWorker | None = None
        self._mc_archive_dir: Path | None = None  # where the running or last batch saves (on_run_monte_carlo)
        self._progress_error_shown = False  # see _on_run_progress's own comment
        self._last_run_epoch_utc: str | None = None  # set in on_run(); see its own comment
        # the runs kept for comparison, saved in ~/.spacemissionstudio/runs (U-33, decision 5)
        # Read and saved in a worker thread (M5a): the end of a run does not wait for the disk.
        self.run_history = RunHistory(store_root=run_store.default_root(), background=True, parent=self)
        self.run_history.loaded.connect(self._on_runs_loaded)
        self.run_history.saved.connect(self._on_run_saved)
        self.run_history.pruned.connect(self._on_runs_pruned)
        self._compare_stale = False  # Compare is refreshed when next shown (M5a)
        self._last_run_scenario: Scenario | None = None  # set in on_run(); fed to mission_dashboard_widget
        self._last_run_file: dict | None = None  # the unchanged file run (output_provenance.scenario_file_record)

        self.scenario_editor = ScenarioEditorWidget()
        # Through a weak reference: a lambda holding the window would make a
        # cycle (window -> editor -> lambda -> window) that keeps the window
        # and its web views alive until interpreter exit, after Qt WebEngine
        # has shut down -- a segfault on exit, seen in CI's GUI tests.
        window = weakref.ref(self)
        self.scenario_editor.set_base_dir_provider(lambda: window()._scenario_dir() if window() else None)
        self.scenario_editor.reset_to_default()
        self.scenario_editor.changed.connect(self._mark_dirty)
        self.scenario_editor.changed.connect(self._refresh_scenario_explainer)
        # Undo and redo (gui.undo_history): one snapshot per settled edit.
        self._history = ScenarioHistory()
        self._restoring_history = False
        self._history_timer = QTimer(self)
        self._history_timer.setSingleShot(True)
        self._history_timer.setInterval(_HISTORY_SETTLE_MS)
        self._history_timer.timeout.connect(self._record_history)
        self.scenario_editor.changed.connect(self._schedule_history)
        self._history.reset(self._editor_state())

        self.load_scenario_widget = LoadScenarioWidget()
        self.load_scenario_widget.path_chosen.connect(self._on_load_scenario_path_chosen)
        self.load_scenario_widget.scenario_customized.connect(self._on_load_scenario_customized)
        self.load_scenario_widget.blank_requested.connect(self.on_new)

        self.results_widget = ResultsWidget()
        self.mission_dashboard_widget = MissionDashboardWidget()
        self.mission_output_widget = MissionOutputWidget()
        # A reproduction bundle holds the shown run's Mission Sequence summary too (audit 2026-12 CQ-05).
        self.results_widget.command_summary_of = self.mission_output_widget.summary_of
        self.data_panel_widget = DataPanelWidget(load=False)  # read in a worker below (M9)
        self.event_timeline_widget = EventTimelineWidget()
        # One time cursor for every view of a run (UX/UI guidelines).
        self.time_cursor = TimeCursor(self)
        self.event_timeline_widget.set_time_cursor(self.time_cursor)
        self.results_widget.set_time_cursor(self.time_cursor)
        self.mission_dashboard_widget.set_time_cursor(self.time_cursor)
        self.mission_output_widget.set_time_cursor(self.time_cursor)
        self.scenario_explainer_widget = ScenarioExplainerWidget()
        self.scenario_explainer_widget.model_requested.connect(self.open_3d_model_of)
        self.lifetime_widget = LifetimeWidget()
        self.budget_widget = BudgetWidget()
        self.design_checks_widget = DesignChecksWidget()  # the 3D model's design checks (model analyses)
        self.thermal_widget = ThermalWidget()  # the thermal analysis of the last run (SRS-F-29)
        self.plan_widget = PlanWidget()  # the operations plan of the scenario (SRS-F-30)
        self.flight_software_widget = FlightSoftwareWidget()
        self.flight_software_widget.exports_changed.connect(self.scenario_editor.set_fsw_exports)
        # Exports (M8; the area was "Reports" until audit 2026-12 UX-12): every export in one table, then the
        # flight software.
        self.exports_page = ExportsPage()
        self.exports_page.open_requested.connect(self._on_export_open_requested)
        self.reports_views = TabWidget()
        self.reports_views.setObjectName("reportsViews")
        self.reports_views.addTab(self.exports_page, "All exports")
        self.reports_views.addTab(self.flight_software_widget, "Flight Software")

        # Above every run view: says when the results shown are from an
        # earlier version of the scenario (docs/ux-audit.md U-20).
        self.stale_results_banner = StaleResultsBanner()
        self.stale_results_banner.rerun_requested.connect(self.on_run)
        # Under it: says when the run shown has a finding that makes its results invalid or partial (HF-01).
        self.run_problems_banner = RunProblemsBanner()
        self.run_problems_banner.problems_requested.connect(self._show_problems_panel)
        self._shown_run_sha256: str | None = None  # the scenario hash of the run the views show

        # The workspace (UI overhaul plan §5.1): a navigation rail of areas
        # (gui.shell), the top bar above them, the inspector on the right, Problems below,
        # and the reference data in a dialog opened from the status bar.
        # The Scenario area is the scenario tree with the editor's own
        # nodes; Templates is Home, the analyses are in Run and Exports.
        # In scroll areas: the End of Life form and its results need about
        # 560 px, which kept the window from fitting 720 px (U-03); the
        # budget, launch-delay and altitude tables together outgrow short
        # windows too.
        lifetime_scroll = QScrollArea()
        lifetime_scroll.setWidgetResizable(True)
        lifetime_scroll.setWidget(self.lifetime_widget)
        budget_scroll = QScrollArea()
        budget_scroll.setWidgetResizable(True)
        budget_scroll.setWidget(self.budget_widget)
        design_scroll = QScrollArea()
        design_scroll.setWidgetResizable(True)
        design_scroll.setWidget(self.design_checks_widget)
        # Run › Thermal's tabs fit the window: no scroll area around it (T-41).
        self.thermal_widget.events_changed.connect(self.event_timeline_widget.set_extra_events)
        self.thermal_widget.monte_carlo_saved.connect(self._show_thermal_monte_carlo)
        self.thermal_widget.problems_changed.connect(self._on_plan_problems_changed)
        self.thermal_widget.problems_requested.connect(self.show_problems)
        self.plan_scroll = QScrollArea()
        self.plan_scroll.setWidgetResizable(True)
        self.plan_scroll.setWidget(self.plan_widget)
        # partial of the Timeline's method, not a lambda holding the window (test_a_closed_window_is_freed)
        self.plan_widget.events_changed.connect(functools.partial(self.event_timeline_widget.set_extra_events,
                                                                  source="plan"))
        self.plan_widget.operations_changed.connect(self.scenario_editor.set_operations)
        self.plan_widget.problems_changed.connect(self._on_plan_problems_changed)
        self.results_widget.run_warnings_changed.connect(self._on_plan_problems_changed)  # UI-37
        self.results_widget.run_warnings_changed.connect(self._apply_stale_banner)  # the run problems banner (HF-01)
        self.plan_widget.monte_carlo_saved.connect(self._show_thermal_monte_carlo)
        self.plan_widget.set_scenario_provider(self.scenario_editor.to_scenario)
        self.plan_widget.template_requested.connect(self._open_template_named)  # its empty state (UI-22)
        self.plan_widget.add_section_requested.connect(self._on_add_operations_section)  # its empty state (FA-18)
        self.plan_widget.set_time_cursor(self.time_cursor)
        self.scenario_editor.navigate_requested.connect(self._on_guide_navigate)

        # Results: the run's overview, the plots, the dashboard, the mission
        # output and, when there is something to show, the Monte Carlo statistics.
        self.results_views = TabWidget()
        self.results_views.setObjectName("resultsViews")
        self.results_overview = ResultsOverview()  # M6a: the run's headline figures, its provenance
        self.results_overview.run_requested.connect(self.on_run)
        self.results_views.addTab(self.results_overview, "Overview")
        self.results_views.addTab(self.results_widget, "Plots")
        # The run in 3D, inside the app (the web view is made when first shown).
        self.mission_view_widget = MissionViewWidget()
        self.mission_view_widget.set_time_cursor(self.time_cursor)
        self.results_views.addTab(self.mission_view_widget, "3D View")
        # The thermal result of the run shown colours the spacecraft on the 3D View (T-42).
        self.thermal_widget.analysis_changed.connect(self.mission_view_widget.set_thermal)
        self.thermal_widget.show_in_3d_view.connect(self._show_thermal_in_3d_view)
        self.results_views.addTab(self.mission_dashboard_widget, "Dashboard")
        self.results_views.addTab(self.mission_output_widget, "Output")
        # Added and removed as needed (_update_monte_carlo_tab), never kept
        # as a hidden tab: selecting a hidden tab crashed a CI test run.
        self.monte_carlo_results_widget = MonteCarloResultsWidget(self)
        self.monte_carlo_results_widget.hide()
        # The Requirements tab's empty state opens Scenario › Monte Carlo, where requirements are added
        # (a bound method: a lambda that holds the window would keep a closed window alive).
        self.monte_carlo_results_widget.edit_requirements_requested.connect(self._show_monte_carlo_settings)
        # Run This Case (plan A3): the case runs in the run worker and opens like any run.
        self.monte_carlo_results_widget.case_requested.connect(self.on_run_monte_carlo_case)
        self.monte_carlo_results_widget.case_changed.connect(self._refresh_run_case_command)
        self.monte_carlo_results_widget.problems_changed.connect(self._on_plan_problems_changed)
        # Added after a run whose spacecraft set model analyses, removed otherwise (as Monte Carlo).
        self.model_analyses_widget = ModelAnalysesWidget(self)
        self.model_analyses_widget.hide()
        self.model_analyses_scroll = QScrollArea()
        self.model_analyses_scroll.setWidgetResizable(True)
        self.model_analyses_scroll.setWidget(self.model_analyses_widget)
        self.model_analyses_scroll.hide()

        # Compare is a view of the results (§5.2), after them.
        self.compare_widget = CompareWidget()
        self.compare_widget.installEventFilter(self)  # refreshed when shown, if stale (M5a)
        self.compare_widget.compare_chosen.connect(self._on_compare_chosen)
        self.compare_widget.delete_requested.connect(self._on_delete_run)
        # a bound method, not a lambda holding the window (test_a_closed_window_is_freed)
        self.results_widget.compare_combo.currentIndexChanged.connect(self._on_results_compare_changed)
        self.results_views.addTab(self.compare_widget, "Compare")
        # Weakly, as every view tab's signal here: a tab's page deleted before its tabs sends it (K-44).
        connect_while_alive(self.results_views.currentChanged, self._apply_stale_banner)
        self.log_widget = LogViewWidget()
        # Run > History (M5a): every run kept, and this session's failed runs and batches.
        self.history_view = RunHistoryView()
        self.history_view.run_requested.connect(self.on_run)
        # Run > Pipeline (TR-R2-13): the last run's modules, from its pipeline.json record (decision TR-100).
        self.pipeline_view = PipelineView()
        self.pipeline_view.run_requested.connect(self.on_run)
        self.pipeline_view.model_page_requested.connect(self.open_model_page)  # its module inspector (TR-R2-16)
        # The run views' empty states lead to what fills them (FA-6): Run, the Mission Sequence, a template.
        for view in (self.results_widget, self.mission_view_widget, self.mission_view_widget.ground_map,
                     self.event_timeline_widget, self.compare_widget, self.mission_dashboard_widget):
            view.run_requested.connect(self.on_run)
        self.mission_output_widget.sequence_requested.connect(self._show_mission_sequence)
        self.mission_dashboard_widget.template_requested.connect(self._open_template_named)
        self.history_view.show_requested.connect(self._show_history_run)
        self.history_view.pin_requested.connect(self._pin_run)
        self._run_modes: dict = {}  # run number -> "Single" or "SIL" (this session's runs)
        self._run_seconds: dict = {}  # run number -> [s] how long it took (this session's runs)
        self._history_extra: list = []  # HistoryEntry: failed runs and batches, this session only
        self._run_started_at = None  # datetime (UTC) the current run started
        install_log_view(self.log_widget)

        # The Run area: the analyses that run on the scenario, each on its
        # one page of inputs and results (decision of M2a), and the log.
        self.run_views = TabWidget()
        self.run_views.setObjectName("runViews")
        # Run > Run (M5b): what the next run uses, for the mode chosen.
        self.run_page = RunPage()
        self.run_page.archive_changed.connect(self._remember_archive_dir)
        self.run_page.pacing_changed.connect(self._on_pacing_changed)
        # The Run page says Monte Carlo is off before Run is pressed (audit G5).
        monte_carlo_enabled = self.scenario_editor.monte_carlo_group.enabled_check
        monte_carlo_enabled.toggled.connect(self.run_page.set_monte_carlo_enabled)
        self.run_page.set_monte_carlo_enabled(monte_carlo_enabled.isChecked())
        self.run_page.enable_monte_carlo.connect(self._enable_monte_carlo)
        self.run_views.addTab(self.run_page, "Run")
        self.run_views.addTab(lifetime_scroll, "End of Life")
        self.run_views.addTab(design_scroll, "Design Checks")
        self.run_views.addTab(self.thermal_widget, "Thermal")
        self.run_views.addTab(self.plan_scroll, "Plan")
        self.run_views.addTab(self.pipeline_view, "Pipeline")
        self.run_views.addTab(self.history_view, "History")
        self.run_views.addTab(self.log_widget, "Log")
        # The Budgets area (System Budget Studio merge, phase 1): the equipment list,
        # the power and mass budgets, and the propellant budget, moved from Run › Budget (Q3).
        self.budgets_views = BudgetsViews()
        self.budgets_views.add_propellant(budget_scroll, self.budget_widget)
        self.budgets_views.budgets_edited.connect(self._on_budgets_edited)
        self.budgets_views.spacecraft_changed.connect(self._on_budgets_spacecraft_changed)
        # Views that can open in a window of their own (gui.breakout; 2.12.0, decision "Breakout windows"):
        # the same widget moves, so nothing is built twice. They open docked ("Calm by default").
        # The 2D map sits in the 3D View, beside the globe, and opens in its own window on its own (Q3).
        for view_id, widget, title in (("3d_view", self.mission_view_widget, "3D View"),
                                       ("thermal", self.thermal_widget, "Thermal"),
                                       ("budgets", self.budgets_views, "Budgets"),
                                       ("map", self.mission_view_widget.ground_map, "Map")):
            self.breakouts.register(view_id, widget, title)
            widget.add_tool_button(self.breakouts.button(view_id))
        # The views of a run carry the stale-results and run-problems banners into their own window (audit
        # 2026-12 HF-05): the main window's pair is above its work area, which that window is not in. Hidden
        # while the view is docked; _apply_stale_banner shows them.
        self.window_banners: dict[str, tuple[StaleResultsBanner, RunProblemsBanner]] = {}
        for view_id in self._RUN_VIEW_WINDOWS:
            stale, problems = StaleResultsBanner(), RunProblemsBanner()
            stale.rerun_requested.connect(self.on_run)
            problems.problems_requested.connect(self._show_problems_from_window)
            layout = self.breakouts.widget(view_id).layout()
            layout.insertWidget(0, problems)
            layout.insertWidget(0, stale)
            self.window_banners[view_id] = (stale, problems)
        self.breakouts.changed.connect(self._on_breakout_changed)
        # No run is listed until a scenario is open; then its own (U-33, landing page).
        self.results_widget.set_runs(self._listed_runs(), None)
        self._refresh_compare_tab()

        # The inspector on the right (UI overhaul plan §5.1, M2b): the
        # focused field. Explain (what the scenario does) is the Scenario
        # tree's first node, Overview (M4b).
        self.inspector_widget = InspectorWidget()
        window = weakref.ref(self)  # not the window itself: a closed window must not stay alive through its panel
        self.inspector_widget.source_provider = lambda: (window()._inspector_sources() if window() is not None
                                                         else (None, []))
        self.side_dock = self._make_dock("Inspector", "inspectorDock", self.inspector_widget)
        # How a computed number was reached (transparency plan, Phase 4b): a
        # tab beside the Inspector, hidden until a page's Show calculation.
        self.calculation_panel = CalculationPanel()
        self._trace_panel_used = False  # the first "How was this computed?" shows the Inspector too
        # The Trace panel (decision TR-22, slice TR-R1a-26): the Calculation panel's new name; its object name stays,
        # so a saved layout still places it.
        self.calculation_dock = self._make_dock("Trace", "calculationDock", self.calculation_panel)
        self.tabifyDockWidget(self.side_dock, self.calculation_dock)
        for page in (self.budget_widget, self.lifetime_widget, self.mission_dashboard_widget, self.results_overview,
                     self.event_timeline_widget, self.results_widget, self.budgets_views, self.thermal_widget):
            page.calculation_requested.connect(self.show_calculation)
        self.monte_carlo_results_widget.calculation_requested.connect(self.show_calculation)
        self.scenario_explainer_widget.calculation_requested.connect(self.show_calculation)
        self.calculation_panel.source_requested.connect(self.open_source)
        self.calculation_panel.model_page_requested.connect(self.open_model_page)
        self.scenario_explainer_widget.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
        # The analysis pages of R1b (TR-R1b-07 to TR-R1b-10): their figures open their traces too.
        for page in (self.design_checks_widget, self.model_analyses_widget, self.lifetime_widget.reentry_section,
                     self.plan_widget):
            page.calculation_requested.connect(self.show_calculation)
        self.overview_item = self.scenario_editor.page_tree.add_page("Overview", self.scenario_explainer_widget,
                                                                     index=0)
        self.scenario_explainer_widget.explained.connect(self._on_explained)
        # The Problems panel, at the bottom (M2b): what does not validate or
        # looks implausible, as a table; Enter or a double-click goes to the field.
        self._error_count: int | None = None  # the errors last counted: None until the first count
        self.problems_widget = ProblemsWidget()
        self.problems_widget.activated.connect(self._on_problem_activated)
        self.problems_widget.counts_changed.connect(self._on_problem_counts)
        self.problems_dock = self._make_dock("Problems", "problemsDock", self.problems_widget,
                                             area=Qt.DockWidgetArea.BottomDockWidgetArea)
        self.scenario_editor.problems_changed.connect(self._on_problems_changed)
        app = QApplication.instance()
        if app is not None:
            app.focusChanged.connect(self._on_focus_changed)
        self.scenario_editor.changed.connect(self.inspector_widget.refresh)

        # The reference data files, with their downloads, imports and
        # rollbacks: a window of its own the status bar's entry opens.
        self.data_dialog = make_window(QDialog(self))
        self._manual_dialog = None  # Help > User Manual's window, once opened
        self._model_dialog = None  # the Calculation panel's Open model page: Help's window of a model page
        self._licences_dialog = None  # Help > Third-Party Licences' window, once opened
        self._about_dialog = None  # Help > About's window, once opened
        self._history_window = None  # File > Change History's window, once opened
        self._link_budget_window = None  # Tools > Link Budget at a Geometry's window, once opened (FA-13)
        self._reproduction = None  # Exports > Reproduce a Bundle...: the one going (gui.reproduce_bundle, FA-14)
        self._project_job = None  # File > Export Project... or Import Project...: the one going (PROJ-04)
        self._project_report = None  # the last import's report window
        self.mission_dashboard_widget.what_if_requested.connect(self.on_link_budget_what_if)
        self.compare_widget.export_changed.connect(self._refresh_comparison_command)
        self.data_dialog.setWindowTitle("Reference data")
        self.data_dialog.resize(1120, 480)  # [px] every column without a sideways scroll on a 1280 x 720 screen (UI-49)
        data_layout = QVBoxLayout(self.data_dialog)
        data_layout.addWidget(self.data_panel_widget)
        self._refresh_scenario_explainer()  # initial paint for the default scenario reset_to_default() just set up

        # The top bar: the scenario's name, its state, the last run and the
        # problem count, always visible (gui.app_shell; docs/ux-audit.md U-04).
        self.top_bar = TopBar()
        # The job in the status bar (U-19, M2b): phase, bar, elapsed time,
        # time left, Cancel. Its bar and time label are the busy indicator
        # every run updates; the chip beside it says the run's state.
        self.run_progress = RunProgressStrip()
        self.run_progress.cancel_requested.connect(self.on_abort_run)
        self._busy_label = self.run_progress.time_label
        self._busy_progress = self.run_progress.bar
        self.run_chip = StatusChip()
        # The rail and the areas (gui.shell). Above the run views, the
        # stale-results banner (U-20) sits over the area shown.
        self.shell = Shell()
        self.areas = self.shell.stack
        self.shell.work_layout.insertWidget(0, self.stale_results_banner)
        self.shell.work_layout.insertWidget(1, self.run_problems_banner)
        self.setCentralWidget(self.shell)
        # The menu bar and the top bar span the window above the panels
        # (UI audit UI-06): the window's menu widget holds both, so the
        # Inspector starts under the top bar, not beside it.
        # Made in the window, so the menu bar watches this window for Alt from the start.
        self.window_header = QWidget(self)
        self.window_header.setObjectName("windowHeader")
        self._menu_bar = QMenuBar(self.window_header)
        header_layout = QVBoxLayout(self.window_header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(0)
        header_layout.addWidget(self._menu_bar)
        header_layout.addWidget(self.top_bar)
        self.setMenuWidget(self.window_header)
        self._run_started_s: float | None = None  # time.monotonic() when the current run started

        self._build_actions()
        for dock, command in ((self.side_dock, "view.inspector"), (self.problems_dock, "view.problems")):
            dock.titleBarWidget().set_keys(self.commands[command].keys)  # Close's tooltip names its shortcut
        self._build_areas()
        self._set_scenario_open(False)  # the landing page: Home, with nothing open
        self.resizeDocks([self.side_dock], [INSPECTOR_WIDTH], Qt.Orientation.Horizontal)  # [px] UI-56
        self.resizeDocks([self.problems_dock], [140], Qt.Orientation.Vertical)  # [px] about four rows
        self._hide_default_panels()
        self._default_layout = self.saveState(_LAYOUT_VERSION)
        self._restore_layout()
        self._docks_away_for_home: list = []  # the panels Home put aside, shown again when it is left
        self._quiet_home()

        # Run-in-progress feedback: the progress strip (self.run_progress)
        # and the status chip, both in the status bar. A run reports its phase
        # and fraction (RunWorker.phase/fraction: chunks of the propagation,
        # or the Mission Sequence's steps); a Monte Carlo batch is counted
        # by its finished cases' files (_poll_monte_carlo), since Basilisk's
        # Controller has no progress hook.
        self._busy_elapsed = QElapsedTimer()
        self._busy_timer = QTimer(self)
        self._busy_timer.setInterval(200)
        self._busy_timer.timeout.connect(self._update_busy_elapsed)
        self.run_problems: list[str] = []  # what _report_run_problem said, newest last
        self.last_run_seconds = None  # the last run's length [s]
        self._mc_poll = QTimer(self)
        self._mc_poll.setInterval(1000)  # [ms] a Monte Carlo case takes seconds at least
        self._mc_poll.timeout.connect(self._poll_monte_carlo)
        # Always shown (gui.app_shell; docs/ux-audit.md U-06): the Basilisk
        # version, checked at start-up (ECSS-Q-ST-80C 6.2.7, decision D5), the
        # reference data (a click opens the Reference data window), Earth orientation and
        # the frames. Local files only.
        self.status_items = StatusBarItems(self)
        self.basilisk_version_label = self.status_items.basilisk_label
        for widget in (self.run_progress, self.run_chip, *self.status_items.widgets):
            self.statusBar().addPermanentWidget(widget)
        self.status_items.set_details(self.status_details_action.isChecked())
        self._refresh_status_chips()
        # A bound method, not a lambda: a lambda holding self on a child's
        # signal keeps the window alive until the interpreter exits, and its
        # web views are then torn down too late (exit segfault, as in #48).
        self.status_items.data_clicked.connect(self._show_data_panel)
        self.data_panel_widget.refreshed.connect(self._on_reference_data_read)
        self.data_panel_widget.read_failed.connect(self.status_items.show_data_read_failure)
        # A fetch from Home's card: the status bar shows the job, then the files read again (audit 2026-12 UX-07).
        self.load_scenario_widget.reference_card.fetch_started.connect(self.status_items.show_fetching)
        self.load_scenario_widget.reference_card.fetched.connect(self.data_panel_widget.refresh_in_background)
        # The files are read in a worker once the window is up (M9: 1.5 s
        # of start-up); the status bar fills in when they are.
        QTimer.singleShot(0, self.data_panel_widget, self.data_panel_widget.read_at_start_up)  # not once closed
        self.status_items.problems_clicked.connect(self.show_problems)
        self.top_bar.problems_button.clicked.connect(self.show_problems)
        self._on_problems_changed(self.scenario_editor.problem_rows())
        self.time_cursor_label = QLabel()
        self.time_cursor_label.setToolTip("The shared time cursor. Click a plot or the Timeline to move it; "
                                          "Clear Time Cursor (Alt+Backspace) clears it.")
        self.time_cursor_label.setVisible(False)
        self.statusBar().addPermanentWidget(self.time_cursor_label)
        self.time_cursor.changed.connect(self._on_time_cursor_changed)

        # Design-philosophy roadmap item M4 (docs/ux_roadmap.md):
        # autosave/crash-recovery for scenario edits -- see
        # gui.autosave's own module docstring. The timer runs
        # unconditionally (not just when check_autosave_recovery is
        # True -- that flag only controls the STARTUP offer to restore
        # a previous crash's leftovers, which is unrelated to whether
        # THIS session's own edits should be protected going forward);
        # _on_autosave_tick() itself no-ops whenever there's nothing
        # dirty to save, which is the common case.
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(_AUTOSAVE_INTERVAL_MS)
        self._autosave_timer.timeout.connect(self._on_autosave_tick)
        self._autosave_timer.start()

        # A file's message names the file; its path is the bar's tooltip
        # while the message shows (UI audit UI-09, _show_file_message).
        self.statusBar().showMessage("Ready.")
        self._update_window_title()

        if check_autosave_recovery:
            # Fired via singleShot(0, ...) for the same reason
            # prompt_startup_fetch below is -- the window must already be
            # rendered before a blocking modal dialog appears on top of
            # it. check_autosave_recovery=False is how tests (and
            # anything else constructing MainWindow headlessly) opt out,
            # the same convention prompt_startup_fetch already
            # established -- see tests/gui/test_main_window.py's own
            # `window` fixture. Checked before the kernel-fetch prompt
            # below so a recovered scenario (which may need different
            # kernels than whatever reset_to_default() left in place) is
            # in the editor first, though the two don't otherwise
            # interact.
            QTimer.singleShot(0, self._check_autosave_recovery)

        if prompt_startup_fetch:
            # Fired via singleShot(0, ...), not called directly here, so
            # the main window has already rendered (show() has happened,
            # back in gui.app.main()) before the consent dialog appears
            # on top of it -- real user requirement: "a one time fetch
            # during each startup... the user always should be asked".
            # prompt_startup_fetch=False is how tests (and anything else
            # constructing MainWindow headlessly) opt out of it -- see
            # tests/gui/test_main_window.py's own `window` fixture. Since
            # M3 the question is a card on Home, not a modal dialog.
            QTimer.singleShot(0, self.load_scenario_widget.reference_card.ask)

    def apply_network_policy(self) -> None:
        """After Settings > Network changed: the downloads follow the policy."""
        self.data_panel_widget.apply_network_policy()
        from .. import network

        if network.policy().offline:
            self.load_scenario_widget.reference_card.setVisible(False)

    # -- commands: the action registry (gui.actions) ----------------------------
    def _build_actions(self) -> None:
        """Every command of the window, in one registry: the command
        palette, the area headers, the top bar, the shortcut list and the
        tooltips all come from it, and so does the menu bar
        (gui.menu_bar). The window owns the actions, so their shortcuts work
        in every area, with the menu bar shown or hidden."""
        self.commands = registry = ActionRegistry(self)
        add = registry.add

        self.new_action = add(
            "file.new", "&New Scenario", self.on_new, category="File", area="home",
            shortcut=QKeySequence.StandardKey.New, qicon=toolbar_icon("new"),
            tip="Discards the scenario open (asking to save first if it has unsaved changes) and starts an "
                "empty one.", keywords=("blank", "from scratch"))
        self.open_action = add(
            "file.open", "&Open...", self.on_open, category="File", area="home",
            shortcut=QKeySequence.StandardKey.Open, qicon=toolbar_icon("open"),
            tip="Loads a saved .json scenario, replacing the one open (asking to save first if it has unsaved "
                "changes).")
        self.save_action = add(
            "file.save", "&Save", self.on_save, category="File", area="global",
            shortcut=QKeySequence.StandardKey.Save, qicon=toolbar_icon("save"),
            tip="Writes the scenario to its file; a scenario never saved asks where, as Save As does.")
        self.save_as_action = add(
            "file.save_as", "Save &As...", self.on_save_as, category="File", area="global",
            shortcut=QKeySequence.StandardKey.SaveAs,
            tip="Saves the scenario to a file you choose; later saves go there. Use it to branch off a variant.")
        self.change_history_action = add(
            "file.change_history", "Change &History...", self.on_change_history, category="File", area="scenario",
            qicon=toolbar_icon("change-history"),
            tip="Every change the saves of this scenario recorded, newest first, with the time, the author and the "
                "reason; filter by spacecraft or field. Read from the history file beside the scenario.",
            keywords=("history", "audit trail", "changes"))
        # The project file (.smsproj) of the command line's project export and import (PROJ-04).
        add("file.export_project", "Export &Project...", self.on_export_project, category="File", area="home",
            keywords=("project export", "smsproj", "share", "archive", "send the scenarios"),
            tip="Writes every scenario of a folder, the files they name and their change histories to one "
                ".smsproj file; a check box adds each scenario's last run.")
        add("file.import_project", "&Import Project...", self.on_import_project, category="File", area="home",
            keywords=("project import", "smsproj", "unpack", "receive"),
            tip="Reads a .smsproj file into a folder you choose, after it checks every file in it; then it shows "
                "what needs a look. It runs nothing.")
        add("file.quit", "&Quit", self.close, category="File", area="global",
            shortcut=QKeySequence.StandardKey.Quit,
            tip="Closes SpaceMissionStudio, asking to save first if the scenario has unsaved changes.")

        # The platform's Undo keys, but Alt+Backspace (in them on Linux): it is
        # Clear Time Cursor's, and a key bound twice fires neither.
        undo_keys = [keys for keys in QKeySequence.keyBindings(QKeySequence.StandardKey.Undo)
                     if keys != QKeySequence("Alt+Backspace")]
        self.undo_action = add("edit.undo", "&Undo", self.on_undo, category="Edit", area="global",
                               shortcut=undo_keys,
                               tip="Undo the last scenario edit. A field being typed in undoes its own text first.")
        self.redo_action = add("edit.redo", "&Redo", self.on_redo, category="Edit", area="global",
                               shortcut=QKeySequence.StandardKey.Redo, tip="Redo the scenario edit just undone.")
        self._update_undo_actions()
        add("edit.settings", "Se&ttings...", self._go_settings, category="Edit", area="settings",
            shortcut="Ctrl+,", keywords=("preferences", "options"),
            tip="Appearance, reference data, network, layout and keyboard: the Settings area.")

        # One Run (docs/ux-audit.md U-18, decision 3): Run starts the run
        # mode picked beside it -- a single run, a Monte Carlo batch, or a
        # run with a spacecraft's flight software in the loop (SIL).
        self.run_action = add("run.run", "&Run", self.on_run, category="Run", area="run", shortcut="Ctrl+R",
                              qicon=toolbar_icon("run"))
        self.run_mode_group = QActionGroup(self)
        self.run_mode_group.setExclusive(True)
        self.run_mode_menu = QMenu("Run mode", self)
        for mode, command_id, label, qicon, tip in (
                ("single", "run.mode.single", "&Single run", None,
                 "Build the scenario in Basilisk and run it once (the Mission Sequence, when it has one, or the "
                 "set duration)."),
                ("monte_carlo", "run.mode.monte_carlo", "&Monte Carlo", toolbar_icon("monte-carlo"),
                 "Run the scenario's Monte Carlo batch (Scenario › Monte Carlo): many runs with dispersed inputs, "
                 "saved to a folder you choose."),
                ("sil", "run.mode.sil", "S&IL (flight software in the loop)", None,
                 "Run with a spacecraft's exported flight software as an external program in the loop "
                 "(Exports › Flight Software).")):
            action = add(command_id, label, None, category="Run mode", area="run", qicon=qicon, checkable=True,
                         tip=tip)
            action.setData(mode)
            self.run_mode_group.addAction(action)
            self.run_mode_menu.addAction(action)
        self.single_run_action = registry.action("run.mode.single")
        self.monte_carlo_action = registry.action("run.mode.monte_carlo")
        self.sil_run_action = registry.action("run.mode.sil")
        self.single_run_action.setChecked(True)
        self.run_mode_group.triggered.connect(self._on_run_mode_changed)

        # "Abort a running simulation, if needed, without breaking the
        # tool" -- direct user feedback. Only ever enabled while a single
        # (non-Monte-Carlo) run is actually in flight -- see on_run()/
        # _stop_busy() for where it's toggled -- since RunWorker is the
        # only worker with a request_cancel() to call (see its module
        # docstring for the cooperative-cancellation design; Monte Carlo
        # batches have no equivalent hook and are out of scope here).
        self.abort_action = add("run.cancel", "&Cancel Run", self.on_abort_run, category="Run", area="run",
                                shortcut=QKeySequence(Qt.Key.Key_Escape), qicon=toolbar_icon("abort"),
                                tip="It stops at the next checkpoint, keeping what was computed.")
        self.commands.set_available("run.cancel", _NO_RUN_GOING)  # enabled only while a run can be cancelled
        # A labelled toggle (U-46): it says its state, rather than looking
        # like a pressed tab.
        self.live_plot_action = add(
            "run.live_plot", "Live plot: on", self._on_live_plot_toggled, category="Run", area="run",
            qicon=toolbar_icon("live-plot"), checkable=True, checked=True,
            tip="Update the Results plot as the simulation runs, instead of only once it finishes.")
        self.check_kernels_action = add(
            "run.check_data", "&Check Reference Data", self._show_data_panel, category="Run", area="settings",
            qicon=toolbar_icon("check-kernels"),
            tip="Shows every reference data file (SPICE kernels, gravity field, magnetic model, space weather, "
                "Earth orientation) with its source, dates and checksum. No network: downloads start only from "
                "the Download... button of the Reference data window, after asking.")
        self.open_monte_carlo_results_action = add(
            "run.open_monte_carlo", "Open Monte Carlo &Results...", self.on_open_monte_carlo_results,
            category="Run", area="run", qicon=toolbar_icon("open-monte-carlo"),
            tip="Show the batch an earlier Monte Carlo run saved in a folder.")
        # The Monte Carlo view's own action (its button and right-click menu); its shortcut is the window's.
        self.run_case_action = add(
            "run.monte_carlo_case", "Run This Case", None, category="Run", area="results",
            action=self.monte_carlo_results_widget.run_case_action, tip=RUN_CASE_TIP,
            keywords=("Monte Carlo case", "replay", "reproduce a case", "rerun"))
        self.clear_cursor_action = add(
            "run.clear_cursor", "Clear &Time Cursor", self.time_cursor.clear, category="Run", area="results",
            shortcut="Alt+Backspace", qicon=toolbar_icon("clear-cursor"), tip="Clears the shared time cursor; the views show the end of the run again.")

        # The analyses and tools, by their old menu names too (§5.2).
        self.model_3d_action = add(
            "tools.model_3d", "3D &Model...", self.on_open_3d_model, category="Tools", area="scenario",
            qicon=toolbar_icon("model-3d"),
            tip="Build or edit a spacecraft's 3D model: its look in the 3D views, its mass, center of mass and "
                "inertia, and its drag and solar pressure surfaces.")
        # CCSDS orbit data messages (CCSDS 502.0-B-3), as the command line's ccsds-export and ccsds-validate.
        self.ccsds_export_action = add(
            "tools.ccsds_export", "Export Orbits as &CCSDS...", self.on_export_ccsds_orbits, category="Tools",
            area="scenario", keywords=("OPM", "OMM", "orbit file"),
            tip="Write each spacecraft's starting orbit as a CCSDS OPM (an OMM for a TLE spacecraft), for another "
                "flight-dynamics tool.")
        self.ccsds_check_action = add(
            "tools.ccsds_check", "Check a CCSDS &File...", self.on_check_ccsds_file, category="Tools",
            area="reports", keywords=("OPM", "OMM", "OEM", "validate"),
            tip="Check an OPM, OMM or OEM against CCSDS 502.0-B-3: each issue with its line and clause.")
        for command_id, category, label, widget, area, tip in (
                ("analyses.end_of_life", "Analyses", "&End of Life", self.lifetime_widget, "run",
                 "Re-entry and deorbit estimates."),
                ("analyses.budget", "Analyses", "&Budget", self.budget_widget, "budgets",
                 "Delta-V and propellant budgets: Budgets › Propellant."),
                ("analyses.design_checks", "Analyses", "&Design Checks", self.design_checks_widget, "run",
                 "The 3D model's fields of view, thrusters, mass budget and launcher envelope."),
                ("analyses.thermal", "Analyses", "&Thermal", self.thermal_widget, "run",
                 "Solve the spacecraft's thermal model on the last run: temperatures, heat flows, heaters."),
                ("analyses.plan", "Analyses", "&Plan", self.plan_widget, "run",
                 "Plan the scenario's operations: activities, passes, resources; fly, verify and export the plan."),
                ("tools.flight_software", "Tools", "&Flight Software", self.flight_software_widget, "reports",
                 "Export the flight software, run SIL."),
                ("tools.reference_data", "Tools", "&Reference Data...", self.data_panel_widget, "settings",
                 "The data files, downloads and imports.")):
            # A bound method, not a lambda holding the window (see the status bar's).
            add(command_id, label, self._on_page_action, category=category, area=area, tip=tip).setData(widget)
        # The Budgets area's commands: the Equipment page's and the area's own actions. Their
        # shortcuts are the window's; Remove and Copy act on the page shown, else show it.
        equipment = self.budgets_views.equipment_page
        for command_id, action, tip in (
                ("budgets.add_item", equipment.add_item_action,
                 "Add an item to the equipment list of the spacecraft shown (Budgets › Equipment)."),
                ("budgets.remove_item", equipment.remove_item_action,
                 "Remove the item picked from the equipment list (Undo brings it back)."),
                ("budgets.copy_csv", self.budgets_views.copy_action,
                 "Copy the table of the Budgets page shown as CSV, with the scenario's provenance.")):
            add(command_id, action.text(), self._on_budgets_command, category="Budgets", area="budgets",
                action=action, tip=tip, keywords=("equipment list", "power budget", "mass budget"))
        # The Pointing page's commands (decision FA-2): window actions that show the page first (it is filled
        # from the scenario when shown), then do the page's own action. The page's buttons show the keys too.
        pointing = self.budgets_views.pointing_page
        for command_id, label, page_action, keys, tip in (
                ("budgets.pointing.add_budget", "Add Pointing Budget", pointing.add_pointing_action, None,
                 "Give the spacecraft shown an empty pointing error budget (Budgets › Pointing)."),
                ("budgets.pointing.add_requirement", "Add Pointing Requirement", pointing.add_requirement_action,
                 "Ctrl+Shift+E", "Add a requirement to the pointing budget: its index, axis, limit and probability."),
                ("budgets.pointing.remove_requirement", "Remove Pointing Requirement",
                 pointing.remove_requirement_action, None,
                 "Remove the requirement picked in Budgets › Pointing (Undo brings it back)."),
                ("budgets.pointing.add_contributor", "Add Pointing Contributor", pointing.add_contributor_action,
                 "Ctrl+Shift+T", "Add a source of pointing error to the budget, with its behaviour and spread."),
                ("budgets.pointing.remove_contributor", "Remove Pointing Contributor",
                 pointing.remove_contributor_action, None,
                 "Remove the contributor picked in Budgets › Pointing (Undo brings it back)."),
                ("budgets.pointing.add_sensors", "Add Scenario Sensors to Pointing Budget", pointing.add_sensors_action,
                 None, "Add the spacecraft's star trackers, gyroscopes and sun sensors as knowledge contributors, "
                       "with their noise and its source.")):
            add(command_id, label, self._on_pointing_command, category="Budgets", area="budgets", shortcut=keys,
                qicon=page_action.icon(), tip=tip,
                keywords=("pointing error budget", "pointing budget")).setData(page_action)
            if keys:
                page_action.setToolTip(f"{page_action.text()} ({keys})")
        # The Spacecraft and Ground stations pages' buttons as commands (decision FA-3): the page shows,
        # then its button is clicked, so the command does what the button does, with its rules.
        spacecraft = self.scenario_editor.spacecraft_list
        for command_id, label, button, tip in (
                ("scenario.add_spacecraft", "Add Spacecraft", spacecraft.add_button,
                 "Add a spacecraft built from scratch (Scenario › Spacecraft › Add)."),
                ("scenario.spacecraft_from_template", "New Spacecraft from Template...",
                 spacecraft.new_from_template_button, "Add a spacecraft from a ready-made one: a CubeSat, a smallsat, "
                                                      "an Earth observation satellite, ..."),
                ("scenario.generate_constellation", "Generate Walker Constellation...",
                 spacecraft.generate_constellation_button,
                 "Add a Walker delta or star constellation of copies of a spacecraft."),
                ("scenario.generate_phasing_formation", "Generate Phasing Formation...",
                 spacecraft.generate_phasing_formation_button,
                 "Add a follower that flies at a set along-track distance behind a chosen spacecraft."),
                ("scenario.generate_roe_formation", "Generate ROE Formation...",
                 spacecraft.generate_roe_formation_button,
                 "Add a follower set by relative orbital elements, for example a passively safe helix."),
                ("scenario.add_ground_station", "Add Ground Station", self.scenario_editor.ground_station_list.add_button,
                 "Add a ground station and open its page (Scenario › Ground stations › Add).")):
            add(command_id, label, self._on_scenario_button_command, category="Scenario", area="scenario", tip=tip,
                keywords=("spacecraft", "constellation", "formation", "ground station")).setData(button)
        # Scenario › Operations (decision FA-21): the section, and a record of its lists, each shown on its page.
        for command_id, label, page, tip in (
                ("scenario.add_operations", "Add Operations Section", "",
                 "Add an operations section, the input of Run › Plan, and open Scenario › Operations."),
                ("scenario.add_activity_type", "Add Activity Type", "activity_types",
                 "Add an activity type of the operations section and open its form."),
                ("scenario.add_target", "Add Target", "targets",
                 "Add a target to image to the operations section and open its form."),
                ("scenario.add_request", "Add Request", "requests",
                 "Add a request (a calibration, a maneuver, ...) to the operations section and open its form."),
                ("scenario.add_what_if", "Add What-if Event", "what_if",
                 "Add a what-if event (a lost pass, an outage, ...) that Replan applies, and open its form.")):
            add(command_id, label, self._on_operations_command, category="Scenario", area="scenario", tip=tip,
                keywords=("operations", "plan", "activity", "target", "request", "what-if")).setData(page)
        self.scenario_editor.operations_presence_changed.connect(self._refresh_operations_commands)
        # Results › Plots › Export all...'s run exports, also in File (decision FA-4): window actions that do the
        # view's own actions, on whenever the view's Export all... is.
        for command_id, label, view_action, tip in (
                ("file.export_bundle", "Export Reproduction Bundle...", self.results_widget.export_bundle_action,
                 "The run shown as a folder that 'spacemissionstudio reproduce' runs again and compares: every "
                 "series as CSV, the provenance, the scenario as run and copies of the files it refers to."),
                ("file.export_oem", "Export Ephemeris as CCSDS OEM...", self.results_widget.export_oem_action,
                 "Each spacecraft's recorded states in the run shown as a CCSDS OEM, for another flight-dynamics "
                 "tool.")):
            add(command_id, label, self._on_view_action_command, category="File", area="results", tip=tip,
                keywords=("export", "run --bundle", "run --oem")).setData(view_action)
            self.commands.set_available(command_id, _NO_RUN_SHOWN)
        self.results_widget.run_exports_changed.connect(self._refresh_run_export_commands)
        # The command line's compare --out, reproduce, link-budget and spaceweather-resolve in the app (FA-11 to
        # FA-14). None is frequent enough for keys of its own.
        add("file.export_comparison", "Export Run Comparison...", self.on_export_comparison, category="File",
            area="results", keywords=("compare --out", "comparison JSON", "export"),
            tip="The comparison of the two runs ticked in Results › Compare as JSON, as 'spacemissionstudio compare "
                "--out' writes it: the scenario differences, the figures, the events and both provenances.")
        self.reproduce_bundle_action = add(
            "file.reproduce_bundle", "Reproduce a Bundle...", self.on_reproduce_bundle, category="File",
            area="reports", qicon=icon("repeat"), keywords=("reproduce", "reproduction bundle", "run again"),
            tip="Run a reproduction bundle again and compare every series with the bundle's, as "
                "'spacemissionstudio reproduce' does; then the two runs side by side in Results › Compare.")
        add("tools.link_budget", "Link Budget at a Geometry...", self.on_link_budget, category="Tools",
            area="results", keywords=("link-budget", "what if", "link margin", "slant range", "downlink"),
            tip="The downlink's budget at a range, elevation and pointing error you choose, as "
                "'spacemissionstudio link-budget' gives it, with Show calculation.")
        add("tools.space_weather_file", "Space-Weather File of the Run", self.on_space_weather_file,
            category="Tools", area="scenario", keywords=("spaceweather-resolve", "space weather", "F10.7", "Ap"),
            tip="Scenario › Environment: the space-weather file the run will read and its days, as "
                "'spacemissionstudio spaceweather-resolve' finds it.")

        # The inspector on the right, the Problems panel at the bottom, and
        # the layout back (U-05, M2b). Showing a panel from the keyboard
        # puts the focus in it.
        add("view.inspector", "&Inspector", None, category="View", area="global",
            action=self.side_dock.toggleViewAction(), shortcut="Ctrl+I", keywords=("side panel",),
            tip="Show or hide the inspector: the focused field.").triggered.connect(
                self._on_dock_toggled)
        add("view.explain", "E&xplain", self._on_page_action, category="View", area="global",
            tip="What the scenario does: Scenario › Overview.").setData(self.scenario_explainer_widget)
        add("view.calculation", "&Trace", None, category="View", area="global",
            action=self.calculation_dock.toggleViewAction(),
            keywords=("how computed", "calculation", "why", "equation", "source", "provenance"),
            tip="Show or hide the Trace panel: how a computed number was reached.").triggered.connect(
                self._on_dock_toggled)
        add("view.how_computed", "How Was This &Computed?", self.explain_focused, category="View", area="global",
            shortcut=trace_affordance.SHORTCUT,
            keywords=("why", "trace", "how computed", "equation", "source", "provenance", "calculation"),
            tip="How the focused number was computed: its trace in the Trace panel.")
        add("view.problems", "&Problems", None, category="View", area="global",
            action=self.problems_dock.toggleViewAction(), shortcut="Ctrl+J",
            tip="Show or hide the Problems panel: what does not validate.").triggered.connect(
                self._on_dock_toggled)
        # A view in a window of its own (gui.breakout): the view shown, and each view by name. Their
        # category is their submenu's name, View > Own Windows (as Tools > Budgets and Go > Time Cursor).
        self.breakout_action = add(
            "view.breakout", OPEN_TEXT, self._on_breakout_command, category="Own Windows", area="global",
            shortcut=BREAKOUT_SHORTCUT, qicon=icon("external-link"), keywords=("separate window", "detach", "dock"),
            tip=self._BREAKOUT_TIP)
        for view_id in self.breakouts.ids():
            title = self.breakouts.title(view_id)
            add(f"view.window.{view_id}", self._breakout_text(view_id), self._on_window_command, category="Own Windows",
                area="global", keywords=("separate window", "detach", "dock", title),
                tip=f"{title} in a window of its own, beside the main window, or back in the main window. "
                    f"{BREAKOUT_SHORTCUT} does it for the view shown.").setData(view_id)
        # Results › 3D View: the globe, the 2D map or both (G, M and B in the view; its segmented control).
        for key, label, keys in MAP_LAYOUTS:
            add(f"view.3d_view.{key}", {"globe": "Show Globe", "map": "Show Map", "both": "Show Globe and Map"}[key],
                self._on_3d_layout_command, category="3D View", area="results",
                keywords=("ground track", "2D map", "globe", label.lower()),
                tip={"globe": "Results › 3D View shows the globe only.",
                     "map": "Results › 3D View shows the 2D map of the ground tracks only.",
                     "both": "Results › 3D View shows the globe and the 2D map side by side."}[key]
                    + f" Key in the 3D View: {keys}.").setData(key)
        self.menu_bar_action = add(
            "view.menu_bar", "&Menu Bar", self._on_menu_bar_toggled, category="View", area="global",
            checkable=True, checked=True, keywords=("menus", "File Edit View"),
            tip="Show or hide the menu bar (File, Edit, View, Go, Run, Tools, Help). Hidden, every command "
                "keeps its shortcut and stays in the command palette (Ctrl+K).")
        self.status_details_action = add(
            "view.status_details", "Status Bar: All Details", self._on_status_details_toggled, category="View",
            area="global", checkable=True, keywords=("Basilisk version", "reference data", "Earth orientation"),
            tip="Show every status-bar entry (the Basilisk version, reference data, Earth orientation), or only "
                "those that need attention. The frames always show.")
        self.reset_layout_action = add("view.reset_layout", "&Reset Layout", self.reset_layout, category="View",
                                       area="settings", tip="Put the panels back where they start.")
        self.rail_collapse_action = add(
            "view.rail_icons", "Navigation: Icons Only", self._on_rail_icons_toggled, category="View",
            area="global", checkable=True, tip="Show the navigation rail's areas as icons only, or with names.")
        # The theme: a choice applies at once, to every open view (gui/theme/).
        self.theme_group = QActionGroup(self)
        self.theme_actions = {}
        chosen = theme_setting()
        for value, label in (("system", "&System"), ("light", "&Light"), ("dark", "&Dark")):
            action = add(f"view.theme.{value}", f"Theme: {label}", None, category="View", area="settings",
                         checkable=True, checked=value == chosen,
                         tip="Follow the system's light or dark setting." if value == "system"
                         else f"The {value} theme.")
            action.setData(value)
            action.triggered.connect(self._on_theme_chosen)
            self.theme_group.addAction(action)
            self.theme_actions[value] = action
        # The Results time cursor from the keyboard: the views' own actions,
        # whose shortcuts work while Results has the focus.
        for action in self.results_widget.cursor_actions:
            add(f"cursor.{action.text().lower().replace(' ', '_')}", action.text(), None, category="Time Cursor",
                area="results", action=action, on_window=False, tip=action.toolTip())

        self.manual_action = add(
            "help.manual", "&User Manual", self.on_user_manual, category="Help", area="help",
            # F1 on every platform, plus the platform's own key
            shortcut=[QKeySequence("F1")] + [k for k in QKeySequence.keyBindings(
                QKeySequence.StandardKey.HelpContents) if k.toString() != "F1"],
            tip="Opens the user manual shipped with the app (works offline).")
        add("help.how_computes", "How SpaceMissionStudio &Computes", self.on_how_computes, category="Help",
            area="help", keywords=("why", "trace", "how computed", "equation", "source", "provenance", "model"),
            tip="The way from a scenario to a number: the scenario, the build, the run, the results (a help page).")
        # The PDF editions the installers carry (decision PDF-29); off where none are installed.
        add("help.pdf_documents", "&PDF Documents", self.on_pdf_documents, category="Help", area="help",
            keywords=("PDF", "print", "manual", "ECSS", "documents folder"),
            tip="Opens the folder of the PDF editions the installer put on this computer: the User Manual, the "
                "guides and the ECSS documents.")
        self._refresh_pdf_documents()
        self.shortcuts_action = add("help.shortcuts", "&Keyboard Shortcuts", self.on_keyboard_shortcuts,
                                    category="Help", area="settings", shortcut="Ctrl+/",
                                    tip="Lists the keyboard shortcuts (Settings › Keyboard).")
        self.palette_action = add("help.palette", "&Command Palette...", self.on_command_palette, category="Help",
                                  area="global", shortcut="Ctrl+K",
                                  tip="Find any command, area, page or object by typing part of its name.")
        self.about_action = add("help.about", "&About SpaceMissionStudio", self.on_about, category="Help",
                                area="settings", tip="Shows the installed version and licensing information.")
        self.licences_action = add("help.licences", "Third-Party &Licences...", self.on_licences, category="Help",
                                   area="settings",
                                   tip="Shows the app's licence (EUPL-1.2) and the licences of everything it bundles.")

        # The run mode beside Run, in the top bar and the Run area: its
        # menu holds the three modes.
        self.run_mode_button = self._run_mode_button()
        self.top_bar.add_commands(self.undo_action, self.redo_action, self.save_action, self.run_action,
                                  self.run_mode_button, self.palette_action)
        self._on_run_mode_changed()

    def _run_mode_button(self) -> QToolButton:
        # As wide as its longest mode: Run and the search beside it never move (UI audit UI-36).
        button = SteadyToolButton([label for label, _doing in self._RUN_MODE_TEXT.values()])
        button.setObjectName("runModeButton")
        button.setAccessibleName("Run mode")
        button.setMenu(self.run_mode_menu)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        button.setToolTip("What Run starts: a single run, the Monte Carlo batch, or SIL")
        return button

    # -- areas: the navigation rail (gui.shell) ----------------------------------
    _AREAS = (("home", "house", "Home"), ("scenario", "file-text", "Scenario"), ("run", "play", "Run"),
              ("results", "chart-line", "Results"), ("budgets", "calculator", "Budgets"),
              ("timeline", "chart-gantt", "Timeline"), ("reports", "file-output", "Exports"))
    # "Exports", not "Reports": the area lists where each export is made (audit 2026-12 UX-12). Its id stays.
    # The palette's other words for an area (Go to > ...).
    _AREA_KEYWORDS = {"timeline": ("events",), "budgets": ("equipment list", "power budget", "mass budget",
                                                           "propellant")}

    def _build_areas(self) -> None:
        """The rail's areas, each hosting its screens unchanged (decision of
        M2a), with the area's commands in its header; Ctrl+1 to Ctrl+7
        open the seven of the top (Budgets is Ctrl+5: decision B-11)."""
        contents = {"home": self.load_scenario_widget, "scenario": self.scenario_editor, "run": self.run_views,
                    "results": self.results_views, "budgets": self.budgets_views,
                    "timeline": self.event_timeline_widget, "reports": self.reports_views}
        for order, (area_id, icon_name, label) in enumerate(self._AREAS):
            keys = f"Ctrl+{order + 1}"
            self.shell.register(area_id, icon_name, label, contents[area_id], order, keys=keys)
            action = self.commands.add(f"go.{area_id}", f"Go to {label}", None, category="Go", area=area_id,
                                       shortcut=keys, tip=f"Show the {label} area.",
                                       keywords=self._AREA_KEYWORDS.get(area_id, ()))
            action.setData(area_id)
            action.triggered.connect(self._on_go_to_area)
        # While no scenario is open, the work areas say so, with the actions that open one.
        self.no_scenario_states = {}
        for area_id in self._SCENARIO_AREAS:
            state = NoScenarioState(self.shell.areas[area_id].label)
            state.new_requested.connect(self.on_new)
            state.open_requested.connect(self.on_open)
            state.home_requested.connect(self._go_home)
            self.shell.page(area_id).set_empty_state(state)
            self.no_scenario_states[area_id] = state
        self.settings_page = SettingsPage(self.commands)
        self.shell.register("settings", "settings", "Settings", self.settings_page, len(self._AREAS), bottom=True)
        self.shell.register("help", "circle-help", "Help", None, len(self._AREAS) + 1, bottom=True,
                            action=self.manual_action, keys="F1")

        # Home's own page has New blank scenario and Browse for a file.
        # The Scenario area's Form · JSON toggle (M4b), then its 3D model and change-history commands.
        self.shell.page("scenario").add_widget(self.scenario_editor.mode_toggle)
        self.shell.page("scenario").add_command(self.model_3d_action)
        self.shell.page("scenario").add_command(self.change_history_action)
        run = self.shell.page("run")
        # The Run area's own Run is secondary: the one accent is the top bar's Run (UI audit UI-03).
        self.run_area_run_button = run.add_command(self.run_action)
        # The mode is chosen in one place, beside the top bar's Run (audit 2026-12 UX-12; it was also a
        # segmented control here, M5b); the Run page shows the options of the mode chosen.
        for action in (self.abort_action, self.open_monte_carlo_results_action, self.check_kernels_action):
            run.add_command(action)
        self.run_page.live_plot_check.setChecked(self.live_plot_action.isChecked())
        self.run_page.live_plot_check.toggled.connect(self.live_plot_action.setChecked)
        self.live_plot_action.toggled.connect(self.run_page.live_plot_check.setChecked)
        connect_while_alive(self.run_views.currentChanged, self._refresh_run_page)
        self.shell.area_changed.connect(self._refresh_run_page)
        for area_id in ("results", "timeline"):
            self.shell.page(area_id).add_command(self.clear_cursor_action)
        # Budgets: the spacecraft picker (shown when there are several) in the header.
        self.shell.page("budgets").add_widget(self.budgets_views.selector)
        # Exports: Reproduce a Bundle... (FA-14), the command line's reproduce.
        self.shell.page("reports").add_command(self.reproduce_bundle_action)

        self.shell.area_changed.connect(self._on_area_changed)
        self.shell.area_changed.connect(self.budgets_views.refresh_if_stale)  # computed when shown
        # View > Own Windows > Open in Own Window follows the view shown.
        self.shell.area_changed.connect(self._refresh_breakout_commands)
        for tabs in (self.results_views, self.run_views):
            connect_while_alive(tabs.currentChanged, self._refresh_breakout_commands)
        # Compare, refreshed when shown (M5a): its tab, or the Results area, chosen.
        self.shell.area_changed.connect(self._refresh_compare_if_shown)
        connect_while_alive(self.results_views.currentChanged, self._refresh_compare_if_shown)
        self.shell.rail.collapsed_changed.connect(self.rail_collapse_action.setChecked)
        self.scenario_editor.page_tree.tree.currentItemChanged.connect(self._refresh_breadcrumbs)
        self.scenario_editor.mode_changed.connect(self._refresh_breadcrumbs)
        for tabs in (self.results_views, self.run_views, self.budgets_views, self.reports_views):
            connect_while_alive(tabs.currentChanged, self._refresh_breadcrumbs)
        # The menu bar: the same commands, by menu (gui.menu_bar).
        self.menus = build_menu_bar(self.menuBar(), self.commands, self._on_recent_menu)
        self.shell.show_area("home")  # a new user's first move is picking a template or a file
        self._refresh_breadcrumbs()
        self._on_run_mode_changed()  # the Run area's mode button has its text too

    # The areas that work on an open scenario: an empty state while none is.
    _SCENARIO_AREAS = ("scenario", "run", "results", "budgets", "timeline", "reports")
    # The commands that need an open scenario: disabled while none is (Settings, Help, New and Open stay).
    # Run and Clear Time Cursor have their own rules too (_refresh_run_command, _refresh_clear_cursor).
    _SCENARIO_COMMANDS = ("file.save", "file.save_as", "file.change_history", "run.run", "run.mode.single",
                          "run.mode.monte_carlo", "run.mode.sil", "run.live_plot", "run.open_monte_carlo",
                          "tools.model_3d", "tools.ccsds_export",
                          "analyses.end_of_life", "analyses.budget", "analyses.design_checks",
                          "tools.flight_software", "view.explain", "budgets.add_item", "budgets.remove_item",
                          "budgets.copy_csv", "view.window.3d_view", "view.window.thermal", "view.window.budgets",
                          "view.window.map", "view.3d_view.globe", "view.3d_view.map", "view.3d_view.both",
                          "budgets.pointing.add_budget", "budgets.pointing.add_requirement",
                          "budgets.pointing.remove_requirement", "budgets.pointing.add_contributor",
                          "budgets.pointing.remove_contributor", "budgets.pointing.add_sensors",
                          "scenario.add_spacecraft", "scenario.spacecraft_from_template",
                          "scenario.generate_constellation", "scenario.generate_phasing_formation",
                          "scenario.generate_roe_formation", "scenario.add_ground_station")

    def _on_go_to_area(self) -> None:
        self.shell.show_area(self.sender().data())

    def _go_home(self) -> None:
        self.shell.show_area("home")

    def _go_settings(self) -> None:
        self.shell.show_area("settings")

    def _on_menu_bar_toggled(self, shown: bool) -> None:
        self.menuBar().setVisible(shown)

    def _on_status_details_toggled(self, shown: bool) -> None:
        if hasattr(self, "status_items"):
            self.status_items.set_details(shown)

    def _on_recent_menu(self, action) -> None:
        """File > Open Recent: a file picked (its path is the action's
        data), with the same unsaved-changes question as Open."""
        path = action.data()
        if not path:
            return  # Clear the List, or the empty list's note
        path = Path(path)
        if not path.is_file():
            report(self, f"{path} is missing: it was moved or deleted.", kind="warning")
            return
        if not self._confirm_discard_unsaved():
            return
        self.open_path(path)

    @property
    def scenario_open(self) -> bool:
        """Whether a scenario is open: False from start-up until New, Open, a
        recent file, a template or a restored autosave opens one."""
        return self._scenario_open

    def _set_scenario_open(self, is_open: bool) -> None:
        """The one switch of the "scenario open" state: the work areas show
        their content or their empty state, the scenario's commands are
        enabled or not, and the title, top bar and Problems follow."""
        was_open, self._scenario_open = self._scenario_open, is_open
        if not is_open:
            self.breakouts.attach_all()  # their areas show the empty state; no window stays open for nothing
        for area_id in self._SCENARIO_AREAS:
            self.shell.page(area_id).show_empty(not is_open)
        for command_id in self._SCENARIO_COMMANDS:  # off with the reason, in the palette too (UI audit UI-40)
            self.commands.set_available(command_id, "" if is_open else _NO_SCENARIO_OPEN)
        self._refresh_operations_commands()
        self._set_running(self._run_going())  # the run commands: not while a run goes either
        self._refresh_clear_cursor()
        # Home's own primary (Open template) while Run cannot start for want of a scenario (UI-03).
        self.load_scenario_widget.set_primary(not is_open)
        self._update_undo_actions()
        if is_open and not was_open:
            self._error_count = None  # the problems of a scenario just opened only count (G8)
        self._on_problems_changed(self.scenario_editor.problem_rows())
        self._update_window_title()
        self._refresh_breadcrumbs()
        self._refresh_breakout_commands()
        self._refresh_status_chips()

    def _refresh_status_chips(self) -> None:
        """The status bar's run state and problem count only while a
        scenario is open (UI audit B8): "No run yet" and "No problems" say
        nothing about no scenario."""
        if not hasattr(self, "status_items"):
            return  # the status bar is built after the first switch
        self.status_items.set_scenario_open(self._scenario_open)
        self.run_chip.setVisible(self._scenario_open and self.run_progress.isHidden())

    def _run_going(self) -> bool:
        """A single run or a Monte Carlo batch is going."""
        return any(worker is not None and worker.isRunning() for worker in (self._run_worker, self._mc_worker))

    def _begin_scenario(self, scenario: Scenario | None, path: Path | None = None,
                        file_has_id: bool | None = None) -> None:
        """A scenario is being opened (None: New): the runs listed from now
        on are its earlier runs and the runs made from now on
        (docs/DECISIONS.md, "earlier runs only with their scenario"). Its
        earlier runs are found by its scenario ID and file (audit HF-06,
        :func:`gui.run_history.belongs_to`); a scenario without an ID is
        given one now when it has no file of its own (New, a template, a
        customized template): its first save writes it, so the runs made
        before go with the file. A file without an ID gets one when it is
        next saved; until then its runs are found by the file.
        ``file_has_id``: whether the file holds the ID (default: whether
        ``scenario`` has one)."""
        self._open_serial += 1
        if not self._run_going():  # a run still going belongs to the scenario it started with
            self._run_open_serial = self._open_serial
        scenario_id = scenario.scenario_id if scenario is not None else ""
        if file_has_id is None:
            file_has_id = bool(scenario_id)
        if not scenario_id and (path is None or _is_template(Path(path))):
            scenario_id = new_scenario_id()
            self.scenario_editor.set_scenario_id(scenario_id)  # not an edit: the scenario stays clean
        self._runs_ids = {scenario_id} if scenario_id else set()
        self._runs_file_has_id = file_has_id
        self._runs_path = Path(path) if path is not None else None
        self._runs_scenario_name = (scenario.name.strip() or None) if scenario is not None else None
        self._opened_name = scenario.name if scenario is not None else self.scenario_editor.name_edit.text()
        self._runs_since_open = set()
        self._extras_since_open = set()

    def _of_open_scenario(self, record) -> bool:
        """Whether the kept run ``record`` (a gui.run_history.RunRecord) is one
        of the open scenario's (audit HF-06)."""
        return belongs_to(record, self._runs_ids, self._runs_path, self._runs_file_has_id, self._runs_scenario_name)

    def _listed_runs(self) -> list:
        """The kept runs Results, Run › History and Compare list: the open
        scenario's earlier runs and the runs made since it was opened."""
        return [record for record in self.run_history.runs
                if record.number in self._runs_since_open or self._of_open_scenario(record)]

    def _on_area_changed(self, _area_id: str) -> None:
        self._apply_stale_banner()
        self._refresh_breadcrumbs()
        self._quiet_home()

    def _quiet_home(self) -> None:
        """Home shows Home only (the owner, 2026-11-12: too much at once): the
        Inspector, Calculation and Problems panels step aside there, and come
        back as they were when another area is shown. A panel asked for on
        Home (View > Problems) shows."""
        if not hasattr(self, "_docks_away_for_home"):
            return  # still being built
        if self.shell.current_area() == "home":
            for dock in self._docks():
                if dock.isVisibleTo(self) and dock not in self._docks_away_for_home:
                    self._docks_away_for_home.append(dock)
                    dock.hide()
        elif self._docks_away_for_home:
            docks, self._docks_away_for_home = self._docks_away_for_home, []
            for dock in docks:
                dock.show()

    def _on_rail_icons_toggled(self, checked: bool) -> None:
        self.shell.rail.set_collapsed(checked)

    def _refresh_breadcrumbs(self, *_args) -> None:
        """The top bar's "Area › page": the Scenario tree's path, or the tab
        of the area shown."""
        area_id = self.shell.current_area()
        if area_id is None:
            return
        parts = [self.shell.areas[area_id].label]
        if not self._scenario_open and area_id in self._SCENARIO_AREAS:
            pass  # its empty state: nothing below the area
        elif area_id == "scenario" and self.scenario_editor.json_mode:
            parts.append("JSON")
        elif area_id == "scenario":
            item = self.scenario_editor.page_tree.tree.currentItem()
            names = []
            while item is not None:
                names.insert(0, item.text(0))
                item = item.parent()
            parts += names
        elif area_id in ("results", "run", "budgets", "reports"):
            tabs = {"results": self.results_views, "run": self.run_views, "budgets": self.budgets_views,
                    "reports": self.reports_views}[area_id]
            parts.append(tabs.tabText(tabs.currentIndex()).replace("&", ""))
        self.top_bar.set_breadcrumbs(parts)

    def _show_data_panel(self) -> None:
        self.data_panel_widget.refresh_in_background()  # the dialog shows at once, the table follows
        self.show_view(self.data_panel_widget)

    def _on_reference_data_read(self) -> None:
        """The reference data panel read the files: the status bar's summary, from the same list."""
        panel = self.data_panel_widget
        version = None if panel.basilisk_version is NOT_READ else panel.basilisk_version
        self.status_items.refresh(panel.files, version)
        prepare_labels(self)  # start-up has settled: the messages' titles, a section per turn (once per process)

    # -- workspace: tabs, docks and their layout ---------------------------------
    def menuBar(self) -> QMenuBar:  # noqa: N802 -- Qt API name
        """The menu bar, in the window header above the top bar (UI audit
        UI-06). QMainWindow's own ``menuBar()`` would put a new, empty menu
        bar in place of the header."""
        return self._menu_bar

    def _make_dock(self, title: str, name: str, widget: QWidget,
                   area: Qt.DockWidgetArea = Qt.DockWidgetArea.RightDockWidgetArea) -> QDockWidget:
        dock = QDockWidget(title, self)
        dock.setObjectName(name)  # saveState()/restoreState() find docks by name
        dock.setWidget(widget)
        dock.setTitleBarWidget(DockTitleBar(dock, title))  # theme-sized Float and Close, with tooltips (UI-39)
        if area == Qt.DockWidgetArea.BottomDockWidgetArea:
            dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea | Qt.DockWidgetArea.TopDockWidgetArea)
        else:
            dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.addDockWidget(area, dock)
        return dock

    def _docks(self) -> tuple:
        return (self.side_dock, self.problems_dock, self.calculation_dock)

    def explain_focused(self) -> None:
        """How Was This Computed? (Ctrl+Shift+I): the trace of the focused
        number (gui.trace_affordance), else the Calculation panel as it is."""
        if not trace_affordance.request(QApplication.focusWidget()):
            self._show_trace_panel()
            self.statusBar().showMessage("Focus a number with a trace first: a card of Results › Overview or a "
                                         "row of the readout. Then press Ctrl+Shift+I.")

    def open_source(self, ref) -> None:
        """Go to what a trace's input names (gui.calculation_panel's Go to,
        slice TR-R1a-12): a parameter's row on Scenario › Assumptions, a
        series' plot with the time cursor on the sample, a field's widget in
        the Scenario area (else its page), a constant's table on its model
        page, a data file's row in the Reference data window, a Monte Carlo
        run's row in Results › Monte Carlo › Runs (its drawn values, with Run
        This Case; slice TR-R1b-12). A trace opens in the panel itself."""
        if ref.kind == "parameter":
            page = self.scenario_editor.assumptions_page
            self.show_view(page)
            page.select(ref.name)
        elif ref.kind == "series":
            self.show_view(self.results_widget)
            self.results_widget.show_series(ref.name)
            series = self.results_widget.result.series.get(ref.name) if self.results_widget.result else None
            if series is not None and ref.index is not None and 0 <= ref.index < len(series.time_s):
                self.time_cursor.set_time(float(series.time_s[ref.index]))
        elif ref.kind == "field":
            self._open_field(ref.name)
        elif ref.kind == "constant":
            from ..engine.equations import CONSTANTS_DOCS

            if self.open_model_page(CONSTANTS_DOCS):
                self.statusBar().showMessage(f"Constant: {ref.name}, in the table of the constants page")
        elif ref.kind == "data_file":
            self._show_data_panel()
            if not self.data_panel_widget.select_file(ref.name):
                self.statusBar().showMessage(f"Reference data file: {ref.name}")
        elif ref.kind == "run_input":
            widget = self.monte_carlo_results_widget
            if ref.index is not None and widget.show_run(ref.index):
                self._set_monte_carlo_tab(True)
                self.show_view(widget)
                folder = f" in {widget.folder}" if widget.folder is not None else ""
                self.statusBar().showMessage(f"Monte Carlo run {ref.index}: its row holds its drawn values; "
                                             f"{ref.name}{folder} holds them with its seeds. Run This Case "
                                             "(Ctrl+Shift+R) runs it again.")
            else:
                self.statusBar().showMessage(f"Monte Carlo run {ref.index}: the batch shown has no such run. Open "
                                             "the batch of this trace with Open results...")

    def _offer_trace_tip(self) -> bool:
        """After a run, the tip on traces: once per user (Settings ›
        Appearance › Tips brings it back; slice TR-R1a-27)."""
        from .settings_page import TRACE_TIP, set_trace_tip_shown, trace_tip_shown

        if trace_tip_shown():
            return False
        set_trace_tip_shown(True)
        show_toast(self, TRACE_TIP, kind="info", duration_ms=6000)
        return True

    def _inspector_sources(self) -> tuple:
        """The Inspector's source chain needs (TR-R1a-21): the scenario as
        edited, and the change history of its file (none for a new one)."""
        from .. import history

        scenario = self.scenario_editor.draft_scenario()
        entries = history.read(self._current_path)[0] if self._current_path else []
        return scenario, entries

    def _open_field(self, path: str) -> None:
        """A trace's field: its page in the Scenario area, its widget shown
        and focused. A field that a trace names from its spacecraft
        ("dry_mass_kg") is of the spacecraft that the trace is about; a
        field of a spacecraft's budgets opens the Budgets area. The status
        bar names a field without a widget of its own."""
        editor = self.scenario_editor
        spacecraft = [c.name for c in editor.spacecraft_list.to_list()]
        stations = [g.name for g in editor.ground_station_list.to_list()]
        location = locate_field(path, spacecraft, stations, self._trace_spacecraft(spacecraft))
        if location.area == SPACECRAFT and _in_budgets(location.path):
            self.show_budgets(location.name)
            return
        self._show_scenario_editor()
        if editor.json_mode and not editor.set_json_mode(False):
            return  # the JSON text does not apply: its banner says why
        if not editor.show_field(location):
            self.statusBar().showMessage(f"Scenario field: {path}")

    def _trace_spacecraft(self, spacecraft: list[str]) -> str:
        """The spacecraft that the Calculation panel's explanation is about:
        the first of ``spacecraft`` that its title or its trace names
        ("Budget: sat-1", "Mean orbital elements (sat)"); "" for none."""
        explanation = self.calculation_panel.explanation
        if explanation is None:
            return ""
        trace = self.calculation_panel.trace
        text = " ".join([explanation.title] + ([trace.quantity, trace.id] if trace is not None else []))
        return next((name for name in spacecraft
                     if re.search(rf"(?<![\w.-]){re.escape(name)}(?![\w-])", text)), "")

    def on_how_computes(self) -> bool:
        """Help › How SpaceMissionStudio Computes (slice TR-R1a-26): the help
        page from scenario to number, in a Help window."""
        from ..engine.equations import HOW_COMPUTES_DOCS

        shown = self.open_model_page(HOW_COMPUTES_DOCS)
        if shown:
            self._model_dialog.setWindowTitle("How SpaceMissionStudio computes")
        return shown

    def open_model_page(self, docs: str) -> bool:
        """Open model page (gui.calculation_panel): the bundled model page
        of a catalogue entry ("docs/models/<page>.md#<anchor>") in a Help
        window, at the anchor; False, with a status message, when this
        installation lacks the page."""
        from .help_dialog import ManualDialog, model_page

        found = model_page(docs)
        if found is None:
            self.statusBar().showMessage("This installation has no copy of that model page. Installing "
                                         "SpaceMissionStudio again restores it.")
            return False
        path, anchor = found
        if self._model_dialog is None:
            self._model_dialog = ManualDialog(self, path)
        else:
            self._model_dialog.load(path)
        self._model_dialog.setWindowTitle(f"Model page: {path.stem}")
        show_window(self._model_dialog)
        if anchor:
            self._model_dialog.show_section(anchor)
        return True

    def show_calculation(self, explanation) -> None:
        """A page's Show calculation: the Calculation panel, shown, with
        ``explanation`` (gui.calculation_panel)."""
        self.calculation_panel.explain(explanation)
        self._show_trace_panel()

    def _show_trace_panel(self) -> None:
        """The Calculation panel, shown and focused. The first time, the
        Inspector shows too, beside it: a window narrower than 1440 px
        starts without it (UI-06), and the first "How was this computed?"
        shows it (design section 7, slice TR-R1a-14)."""
        if not self._trace_panel_used:
            self._trace_panel_used = True
            self.side_dock.show()
        self.show_panel(self.calculation_dock)

    def _on_dock_toggled(self, shown: bool) -> None:
        """A panel shown by its command takes the focus, so the keyboard can
        work in it at once; Escape or the command again hides it."""
        dock = next(d for d in self._docks() if d.toggleViewAction() is self.sender())
        if shown:
            dock.raise_()
            dock.widget().setFocus(Qt.FocusReason.ShortcutFocusReason)

    def show_panel(self, dock: QDockWidget) -> None:
        """A panel, shown and focused."""
        dock.show()
        dock.raise_()
        dock.widget().setFocus(Qt.FocusReason.OtherFocusReason)

    def show_problems(self) -> None:
        """The Problems panel, shown and focused (the status bar's and the
        top bar's problem count, Run › Thermal's Show in Problems). Asked
        from a view in its own window, the main window comes to the front
        with it (UI audit B11)."""
        if self._active_breakout_window() is not None:
            self.raise_()
            self.activateWindow()
        self.show_panel(self.problems_dock)

    # -- views in a window of their own (gui.breakout) ------------------------------------------
    _BREAKOUT_TIP = ("Open the view shown (Results › 3D View, Run › Thermal or Budgets) in a window of its own, "
                     "or bring it back to the main window. Closing its window brings it back too. The 3D View's "
                     "2D map has its own command.")
    # The area whose commands a view's window carries besides the global ones (Ctrl+K, Ctrl+S, Ctrl+R, ...).
    _BREAKOUT_AREAS = {"3d_view": "results", "thermal": "run", "budgets": "budgets", "map": "results"}

    def _breakout_text(self, view_id: str) -> str:
        title = self.breakouts.title(view_id)
        return f"Bring Back {title}" if self.breakouts.is_detached(view_id) else f"Open {title} in Own Window"

    def _breakout_actions(self, view_id: str) -> list:
        """The commands a view's window carries, so their shortcuts work there
        too: the global ones, Run and Cancel Run, and those of the view's
        area (not Go to: they show an area of this window)."""
        area = self._BREAKOUT_AREAS.get(view_id)
        own = set(self.actions())
        return [command.action for command in self.commands
                if command.action in own and command.category != "Go"
                and (command.area in ("global", area) or command.id in ("run.run", "run.cancel"))]

    def _active_breakout_window(self) -> QWidget | None:
        """The view's own window that is active (or owns the active dialog), or None."""
        view_id = self.breakouts.detached_at(QApplication.activeWindow())
        return self.breakouts.window(view_id) if view_id is not None else None

    def _breakout_target(self) -> str | None:
        """The view Ctrl+Shift+D moves: that of the active window of its own,
        else the view (or its placeholder) shown in this window."""
        view_id = self.breakouts.detached_at(QApplication.activeWindow())
        if view_id is not None:
            return view_id
        if not self._scenario_open or not hasattr(self, "shell"):
            return None
        return self.breakouts.view_at(self.current_view())

    def _on_breakout_command(self) -> None:
        """View > Own Windows > Open in Own Window, or Bring Back (Ctrl+Shift+D)."""
        view_id = self._breakout_target()
        if view_id is not None:
            self.breakouts.toggle(view_id)

    def _on_window_command(self) -> None:
        """View > Own Windows > Open <view> in Own Window, or Bring Back <view>."""
        self.breakouts.toggle(self.sender().data())

    def _on_3d_layout_command(self) -> None:
        """View > 3D View > Show Globe, Show Map or Show Globe and Map."""
        self.mission_view_widget.set_layout(self.sender().data())
        self.show_view(self.mission_view_widget)

    #: The views of a run that can open in their own window, each with its own pair of banners there (HF-05).
    _RUN_VIEW_WINDOWS = ("3d_view", "map", "thermal")

    def _on_breakout_changed(self, view_id: str, detached: bool) -> None:
        """A view moved: the commands say what they do now; Budgets takes its
        spacecraft picker along (the area's header stays here)."""
        if view_id == "map" and not detached and self.mission_view_widget.layout_mode() == "globe":
            self.mission_view_widget.set_layout("both")  # the map brought back is shown, beside the globe
        if view_id == "budgets":
            selector = self.budgets_views.selector
            if detached:
                self.budgets_views.corner_layout.insertWidget(0, selector)
            else:
                self.shell.page("budgets").add_widget(selector)
            selector.setVisible(self.budgets_views.spacecraft_combo.count() > 1)
        self._refresh_breakout_commands()
        self._apply_stale_banner()  # a view of a run in its own window carries the banners (HF-05)

    def _refresh_breakout_commands(self, *_args) -> None:
        if not hasattr(self, "commands") or "view.breakout" not in self.commands:
            return  # still being built
        for view_id in self.breakouts.ids():
            command_id = f"view.window.{view_id}"
            text = self._breakout_text(view_id)
            if self.commands.action(command_id).text() != text:
                self.commands.action(command_id).setText(text)
                self.commands.refresh_tooltip(command_id)
        target = self._breakout_target()
        text = BACK_TEXT if target is not None and self.breakouts.is_detached(target) else OPEN_TEXT
        if self.breakout_action.text() != text:
            self.breakout_action.setText(text)
            self.breakout_action.setIcon(icon("square-arrow-down-left" if text == BACK_TEXT else "external-link"))
            self.commands.refresh_tooltip("view.breakout")
        self.commands.set_available("view.breakout", "" if target is not None else _NO_OWN_WINDOW)

    def _on_guide_navigate(self, target: str) -> None:
        """The Scenario page's guide pointing at a page this window owns:
        the templates (Home) or the first analysis (Run > End of Life)."""
        from .mission_guide import ANALYSES, TEMPLATES

        widget = {TEMPLATES: self.load_scenario_widget, ANALYSES: self.lifetime_widget}.get(target)
        if widget is not None:
            self.show_view(widget)

    def show_view(self, widget: QWidget) -> None:
        """Bring ``widget`` into view: show its area, select the tabs that
        hold it at every level, raise the dock that holds it, or open the
        reference data dialog."""
        if widget is self.data_panel_widget:
            show_window(self.data_dialog)
            return
        widget = self.breakouts.resolve(widget)  # a view's placeholder: the view, in its own window
        detached = self.breakouts.detached_at(widget)
        stop = self.breakouts.window(detached) if detached is not None else self  # not past a view's own window
        for dock in self._docks():
            if dock.isAncestorOf(widget):
                dock.show()
                dock.raise_()
        current = self.scenario_editor.page_tree.current_page()
        if widget is self.scenario_editor and current is not self.scenario_explainer_widget and \
                not self.scenario_editor.is_editor_page(current):
            self.scenario_editor.show_scenario_page()
        node = widget
        while node is not None and node is not self and node is not stop:
            stack = node.parentWidget()
            if isinstance(stack, AreaStack):
                stack.setCurrentWidget(node)  # an area's page: the rail follows
            elif isinstance(stack, QStackedWidget) and isinstance(stack.parentWidget(), QTabWidget):
                stack.parentWidget().setCurrentWidget(node)
            elif isinstance(stack, QStackedWidget) and getattr(stack, "page_tree", None) is not None:
                stack.page_tree.show_page(node)  # a node of the scenario tree
            elif stack is self.scenario_editor.mode_stack:
                self.scenario_editor.set_json_mode(node is self.scenario_editor.json_page)  # Form or JSON
            node = stack
        if detached is not None:  # a view in its own window: that window comes to the front (a live run too)
            self.breakouts.show_window(detached)

    def current_view(self) -> QWidget:
        """The innermost page the area shown holds (a scroll area's
        content): in the Scenario area the Scenario Editor on any of its
        own nodes, in Results and Run the tab shown."""
        page = self.areas.currentWidget()
        widget = page.content if isinstance(page, AreaPage) else page
        while True:
            if isinstance(widget, QTabWidget):
                widget = widget.currentWidget()
            elif widget is self.scenario_editor:
                page = widget.page_tree.current_page()
                if widget.is_editor_page(page):
                    return widget
                widget = page
            else:
                break
        return widget.widget() if isinstance(widget, QScrollArea) else widget

    def _show_tree_item(self, item) -> None:
        """The scenario tree's node ``item``: its page, then the node (a
        section of the page, too)."""
        tree = self.scenario_editor.page_tree
        self.show_view(tree.page_of(item))
        tree.tree.setCurrentItem(item)

    def _on_page_action(self) -> None:
        self._show_page(self.sender().data())

    def on_export_ccsds_orbits(self) -> None:
        """Export Orbits as CCSDS... (Tools; ``ccsds-export``): each
        spacecraft's starting orbit as an OPM, or an OMM for a TLE, in a
        folder the user chooses."""
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._open_problem(f"Cannot export the orbits: {self.scenario_editor.problem_display(str(exc))}",
                               str(exc))
            return
        if not scenario.spacecraft:
            self.show_view(self.scenario_editor)
            show_toast(self, "Add a spacecraft first: there is no orbit to export", kind="info")
            return
        folder = QFileDialog.getExistingDirectory(self, "Export the starting orbits as CCSDS OPM/OMM (choose a folder)")
        if folder:
            self.export_ccsds_orbits(scenario, Path(folder))

    def export_ccsds_orbits(self, scenario, folder: Path) -> list:
        """Write ``scenario``'s starting orbits into ``folder``; returns the
        files (none when it failed, which is reported)."""
        from .ccsds_dialogs import write_initial_states

        try:
            written = write_initial_states(scenario, folder)
        except ImportError as exc:
            report(self, f"Could not export the orbits: Basilisk, which computes the starting states, could not be "
                         f"loaded ({exc})")
            return []
        except (OSError, ValueError) as exc:
            report(self, f"Could not export the orbits to {folder}: {exc}")
            return []
        export_log.record("ccsds_orbits", folder)
        report(self, f"Wrote {len(written)} CCSDS file(s) to {folder}: {', '.join(p.name for p in written)}",
               kind="success")
        return written

    def on_check_ccsds_file(self) -> None:
        """Check a CCSDS File... (Tools; ``ccsds-validate``)."""
        from .ccsds_dialogs import FILE_FILTER

        path, _ = QFileDialog.getOpenFileName(self, "Check a CCSDS file (OPM, OMM or OEM)", "", FILE_FILTER)
        if path:
            dialog = self.check_ccsds_file(path)
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            show_window(dialog)  # one window per file checked, each of its own

    def check_ccsds_file(self, path):
        """The check dialog of the file at ``path``, not yet shown."""
        from .ccsds_dialogs import CcsdsCheckDialog

        return CcsdsCheckDialog(path, self)

    def _on_export_open_requested(self, key: str) -> None:
        """Exports › All exports: the view that makes export ``key``."""
        if key == "model_obj":
            self.on_open_3d_model()
            return
        if key == "ccsds_orbits":
            self.on_export_ccsds_orbits()
            return
        if key == "calculation_report":  # made on the Exports page itself
            self.exports_page.report_button.setFocus()
            return
        if key in ("monte_carlo_csv", "monte_carlo_report") and \
                self.results_views.indexOf(self.monte_carlo_results_widget) < 0:
            self.show_view(self.results_views)
            show_toast(self, "No Monte Carlo batch is shown: run one, or Open Monte Carlo Results...", kind="info")
            return
        views = {"events_csv": self.event_timeline_widget, "output_csv": self.mission_output_widget,
                 "monte_carlo_csv": self.monte_carlo_results_widget,
                 "monte_carlo_report": self.monte_carlo_results_widget, "budget_csv": self.budget_widget,
                 "design_checks": self.design_checks_widget, "reentry_json": self.lifetime_widget,
                 "model_analyses": self.model_analyses_scroll, "thermal": self.thermal_widget,
                 "plan": self.plan_scroll, "operations": self.plan_scroll, "operations_robustness": self.plan_scroll,
                 "fsw_project": self.flight_software_widget, "sil_report": self.flight_software_widget,
                 "comparison_json": self.compare_widget}
        self.show_view(views.get(key, self.results_widget))  # the plot exports: Results › Plots

    def on_open_3d_model(self) -> None:
        """3D Model... (the Scenario area's header, Tools > 3D Model... in the
        palette): the 3D model editor for one of the
        scenario's spacecraft, chosen from a list when there are several."""
        spacecraft_list = self.scenario_editor.spacecraft_list
        names = [config.name for config in spacecraft_list.to_list()]
        if not names:
            self.show_view(self.scenario_editor)
            show_toast(self, "Add a spacecraft first (the Spacecraft page, Add), then build its 3D model",
                       kind="info")
            return
        row = 0
        if len(names) > 1:
            current = max(spacecraft_list.list_widget.currentRow(), 0)
            name, ok = QInputDialog.getItem(self, "3D model", "Spacecraft:", names, current, False)
            if not ok:
                return
            row = names.index(name)
        spacecraft_list.open_model_editor(row)

    def open_3d_model_of(self, name: str) -> None:
        """The 3D model editor for the spacecraft named ``name`` (a Problems
        entry or the Explain badge about its model)."""
        spacecraft_list = self.scenario_editor.spacecraft_list
        names = [config.name for config in spacecraft_list.to_list()]
        if name in names:
            spacecraft_list.open_model_editor(names.index(name))

    def _on_problem_activated(self, text: str) -> None:
        """A double-clicked problem opens where it is fixed (U-12): the
        Scenario Editor at the scenario's own field; the propagation setup,
        a spacecraft's or a ground station's editor at the field; a 3D
        model's problem that spacecraft's model editor; a run's warning
        the run's plots."""
        if self.results_widget.has_run_warning(text):
            self.show_view(self.results_widget)
            return
        editor = self.scenario_editor
        location = locate(text, [c.name for c in editor.spacecraft_list.to_list()],
                          [g.name for g in editor.ground_station_list.to_list()])
        if location is not None and location.area == SPACECRAFT and _in_budgets(location.path):
            self.show_budgets(location.name)  # the section's place is the Budgets area (B-15, PR B)
            return
        self._show_scenario_editor()
        if editor.json_mode and (location is None or location.area != JSON_VIEW) and not editor.set_json_mode(False):
            return  # a field of the form, but the JSON text does not apply: its banner says why (M4b)
        if editor.show_range_problem(text):
            return
        if location is None:
            return
        if location.area == SCENARIO:
            editor.focus_field(location.path)
        elif location.area == PROPAGATION:
            editor.edit_propagation_setup(location.path, text)
        elif location.area == SPACECRAFT and location.field == "model":
            self.open_3d_model_of(location.name)
        elif location.area == SPACECRAFT:
            editor.show_spacecraft_problem(location.name, location.path, text)
        elif location.area == GROUND_STATION:
            editor.show_station_problem(location.name, location.path, text)
        elif location.area == MISSION_SEQUENCE:
            editor.show_step(location.path)
        elif location.area == JSON_VIEW:
            editor.show_json()
        elif location.area == OPERATIONS:
            editor.show_operations_problem(location.path, text)

    def _show_page(self, widget: QWidget) -> None:
        if widget is self.data_panel_widget:
            self._show_data_panel()
        else:
            self.show_view(widget)

    def show_budgets(self, spacecraft: str = "") -> None:
        """Budgets › Equipment, of the spacecraft named ``spacecraft`` when given."""
        self.show_view(self.budgets_views.equipment_page)
        if spacecraft:
            self.budgets_views.show_spacecraft(spacecraft)

    def _on_budgets_edited(self, spacecraft: str, section) -> None:
        """An edit on Budgets › Equipment: into the scenario, as any edit
        (saved, undone, checked: its problems are in the Problems panel)."""
        self.scenario_editor.set_budgets(spacecraft, section)

    def _on_budgets_spacecraft_changed(self, name: str) -> None:
        """The Budgets header's spacecraft is Propellant's too."""
        combo = self.budget_widget.spacecraft_combo
        if combo.findText(name) >= 0:
            combo.setCurrentText(name)

    def _on_budgets_command(self) -> None:
        """A Budgets command from the menu or the palette: its page in view
        (Copy as CSV copies the page shown, so it keeps it)."""
        if self.breakouts.is_detached("budgets"):
            # In its own window, the area is shown (B-21, Q2 of the windows design): its window comes to the front.
            self.show_view(self.budgets_views.equipment_page if self.sender() is not self.budgets_views.copy_action
                           else self.budgets_views)
        elif self.sender() is self.budgets_views.copy_action:
            self.shell.show_area("budgets")
        else:
            self.show_view(self.budgets_views.equipment_page)

    def _on_pointing_command(self) -> None:
        """A Budgets › Pointing command from the menu, the palette or its
        keys: the Pointing page in view (filled from the scenario), then the
        page's own action; when it cannot act, a note says why."""
        page = self.budgets_views.pointing_page
        page_action = self.sender().data()
        self.show_view(page)
        if not page.spacecraft_name:
            show_toast(self, "No spacecraft: add one in Scenario › Spacecraft first.", kind="info")
        elif page_action is not page.add_pointing_action and page.pointing is None:
            show_toast(self, f"{page.spacecraft_name} has no pointing budget yet: Add Pointing Budget first.",
                       kind="info")
        elif page_action is page.add_pointing_action and page.pointing is not None:
            show_toast(self, f"{page.spacecraft_name} has a pointing budget already.", kind="info")
        else:
            page_action.trigger()

    def _on_scenario_button_command(self) -> None:
        """A Tools › Scenario command: its page in view, then its button
        clicked (off: the button's reason as a note)."""
        button = self.sender().data()
        page = (self.scenario_editor.ground_station_page if button is self.scenario_editor.ground_station_list.add_button
                else self.scenario_editor.spacecraft_page)
        self.show_view(page)
        if button.isEnabled():
            button.click()
        else:
            show_toast(self, button.toolTip().split("\n")[0] or "Not available now.", kind="info")

    _OPERATIONS_COMMANDS = ("scenario.add_operations", "scenario.add_activity_type", "scenario.add_target",
                            "scenario.add_request", "scenario.add_what_if")

    def _refresh_operations_commands(self, *_args) -> None:
        """Add Operations Section while the scenario has none; the commands
        that add to it while it has one (each says why it is off)."""
        has = self.scenario_editor.has_operations()
        for command_id in self._OPERATIONS_COMMANDS:
            if not self._scenario_open:
                reason = _NO_SCENARIO_OPEN
            elif command_id == "scenario.add_operations":
                reason = "The scenario has an operations section already: Scenario › Operations edits it." if has \
                    else ""
            else:
                reason = "" if has else ("The scenario has no operations section: Tools › Scenario › Add "
                                         "Operations Section adds one.")
            self.commands.set_available(command_id, reason)

    def _on_add_operations_section(self) -> None:
        self.show_view(self.scenario_editor)
        self.scenario_editor.add_operations_section()

    def _on_operations_command(self) -> None:
        """A Tools › Scenario command of the operations section: its page,
        then the page's Add (off: its reason as a note)."""
        page = self.sender().data()
        if not page:
            self._on_add_operations_section()
            return
        editor = self.scenario_editor
        self.show_view(editor)
        if not editor.show_operations(page):
            show_toast(self, "The scenario has no operations section: Add Operations Section adds one.", kind="info")
            return
        button = editor.operations_editor.list_pages[page].add_button
        if button.isEnabled():
            button.click()
        else:
            show_toast(self, button.toolTip().split("\n")[0] or "Not available now.", kind="info")

    def _on_view_action_command(self) -> None:
        """A File export of the run shown: the view's own action."""
        self.sender().data().trigger()

    def _refresh_run_export_commands(self, available: bool) -> None:
        for command_id in ("file.export_bundle", "file.export_oem"):
            self.commands.set_available(command_id, "" if available else _NO_RUN_SHOWN)

    # -- the command line's features in the app (FA-11 to FA-14) ------------------------------
    def on_export_comparison(self) -> None:
        """File › Export Run Comparison... (``compare --out``): Results ›
        Compare in view, then its Export JSON..., or why not (FA-11)."""
        self.show_view(self.compare_widget)
        self._refresh_compare_if_shown()
        self.compare_widget.on_export()

    def _refresh_comparison_command(self) -> None:
        """The command says what Export JSON... says while Compare is shown
        (a hidden Compare is refreshed when shown: the command shows it)."""
        if "file.export_comparison" not in self.commands:
            return
        reason = self.compare_widget.export_unavailable() if self.compare_widget.isVisibleTo(self) else ""
        tip = reason.removeprefix("Off: ") if "an export" in reason else ""
        self.commands.set_available("file.export_comparison", tip)

    def on_link_budget(self) -> LinkBudgetWindow:
        """Tools › Link Budget at a Geometry... (``link-budget``, FA-13): its
        window, with the scenario open."""
        window = self._link_budget_window
        if window is None:
            window = self._link_budget_window = LinkBudgetWindow(self)
            window.calculation_requested.connect(self.show_calculation)
            self.scenario_editor.changed.connect(self._refresh_link_budget_window)
        self._refresh_link_budget_window()
        show_window(window)
        return window

    def on_link_budget_what_if(self, geometry: dict) -> None:
        """Results › Dashboard's What if...: the window at the time cursor's geometry."""
        self.on_link_budget().set_geometry(**geometry)

    def _refresh_link_budget_window(self) -> None:
        window = self._link_budget_window
        if window is None or not window.isVisible() and window.budget is not None:
            return
        try:
            scenario = self.scenario_editor.to_scenario() if self._scenario_open else None
        except ScenarioValidationError:
            scenario = None
        window.set_scenario(scenario)

    def on_space_weather_file(self) -> None:
        """Tools › Space-Weather File of the Run (``spaceweather-resolve``,
        FA-12): Scenario › Environment, at the file the run reads."""
        editor = self.scenario_editor
        self.show_view(editor)
        editor.page_tree.show_page(editor.environment_page)
        form = editor._environment_form
        if form is not None:
            form.space_weather_file.refresh()
            QTimer.singleShot(0, self, lambda: bring_into_view(form.space_weather_file))

    def on_reproduce_bundle(self) -> None:
        """Exports › Reproduce a Bundle... (``reproduce``, FA-14): choose the
        bundle's folder, then :meth:`reproduce_bundle`."""
        blocker = _RUN_GOING if getattr(self, "_running", False) else ""
        if blocker:
            report(self, blocker, kind="info")
            return
        folder = QFileDialog.getExistingDirectory(self, "Reproduce a bundle (choose the bundle's folder)")
        if folder:
            self.reproduce_bundle(Path(folder))

    def reproduce_bundle(self, folder: Path) -> bool:
        """Check the bundle in ``folder``, ask before its script blocks run,
        run it again and compare, in workers with the progress strip and
        Cancel (Esc). False when it cannot start (a run goes)."""
        from .reproduce_bundle import BundleReproduction

        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return False
        job = self._reproduction = BundleReproduction(Path(folder), self._confirm_bundle_scripts, self)
        job.phase.connect(self.run_progress.set_phase)
        job.fraction.connect(self.run_progress.set_fraction)
        job.finished_ok.connect(self._on_reproduced)
        job.failed.connect(self._on_reproduction_failed)
        job.cancelled.connect(self._on_reproduction_cancelled)
        job.refused.connect(self._on_reproduction_refused)
        self._start_busy(f"Reproducing the bundle {Path(folder).name}...")
        self.commands.set_available("run.cancel")
        self.commands.set_available("file.reproduce_bundle", _RUN_GOING)
        _run_logger.info("Reproducing the bundle %s", folder)
        job.start()
        return True

    def _confirm_bundle_scripts(self, blocks) -> bool:
        return self._confirm_script_blocks(blocks, bundle=True)

    def _end_reproduction(self, message: str, state: str, text: str) -> None:
        self._stop_busy(message, state, text)
        self.commands.set_available("file.reproduce_bundle", "")

    def _on_reproduced(self, outcome) -> None:
        """The bundle ran again: its new run kept (Run › History), both runs
        in Results › Compare with the report, and a toast with the verdict."""
        job, self._reproduction = self._reproduction, None
        report_ = outcome.report
        verdict = report_.lines()[0]
        self._end_reproduction(f"{verdict}.", "done" if report_.reproduced else "failed",
                               "Reproduced" if report_.reproduced else "Not reproduced")
        record = self.run_history.add(report_.scenario.to_dict(), report_.result, report_.scenario.epoch_utc)
        self._runs_since_open.add(record.number)
        self._run_modes[record.number], self._run_seconds[record.number] = "Reproduction", self.last_run_seconds
        for line in report_.lines():
            _run_logger.info("Reproduction of %s: %s", report_.bundle, line)
        if job is not None:
            job.clean_up()  # the new run's files: the run is kept in the run store
        self.compare_widget.set_extra_runs([outcome.bundle_run])
        self.show_view(self.compare_widget)
        self._compare_stale = True
        self._refresh_compare_if_shown()
        self.compare_widget.set_checked([outcome.bundle_run.number, record.number])
        self.compare_widget.show_reproduction(report_.bundle, report_.lines(), report_.reproduced)
        self.results_widget.set_runs(self._listed_runs(), self.results_widget._current_run)
        self._refresh_history()
        report(self, f"Bundle {report_.bundle.name}: {verdict}", kind="success" if report_.reproduced else "warning")

    def _on_reproduction_failed(self, message: str) -> None:
        self._reproduction = None
        self._end_reproduction("Reproduction failed.", "failed", "Failed")
        self._report_run_problem(f"Reproduction failed: {message}")

    def _on_reproduction_cancelled(self) -> None:
        self._reproduction = None
        self._end_reproduction("Reproduction cancelled.", "cancelled", "Cancelled")
        show_toast(self, "Reproduction cancelled: nothing was kept", kind="info")

    def _on_reproduction_refused(self, message: str) -> None:
        self._reproduction = None
        self._end_reproduction("Reproduction not run.", "idle", "Ready")
        report(self, message, kind="info")

    # -- the project file (.smsproj; PROJ-04, decisions PROJ-14 to PROJ-17) ----------------------------------------

    def _project_folder(self) -> Path:
        """Where the project dialogs start: the open scenario's folder, else the home folder."""
        return Path(self._current_path).parent if self._current_path is not None else Path.home()

    def on_export_project(self) -> None:
        """File › Export Project... (``project export``): the folder, the
        file and the results check box, then :meth:`export_project`."""
        from .project_file_dialogs import ProjectExportDialog

        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return
        dialog = ProjectExportDialog(self._project_folder(), self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            folder, out, results = dialog.choices()
            self.export_project(folder, out, include_results=results)
        dialog.deleteLater()

    def on_import_project(self) -> None:
        """File › Import Project... (``project import``): the file, then the
        folder it goes into, then :meth:`import_project`."""
        from .. import project_file

        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return
        name, _ = QFileDialog.getOpenFileName(self, "Import a project", str(self._project_folder()),
                                              f"Project file (*{project_file.SUFFIX})")
        if not name:
            return
        folder = QFileDialog.getExistingDirectory(self, "Import the project into this folder (best an empty one)",
                                                  str(Path(name).parent))
        if folder:
            self.import_project(Path(name), Path(folder))

    def export_project(self, folder: Path, out: Path, include_results: bool = False) -> bool:
        """Write the project file ``out`` from the scenarios of ``folder``
        in a worker, with the progress strip and Cancel (Esc). False when it
        cannot start (a run or another project job goes)."""
        from .project_file_dialogs import ProjectJob

        job = ProjectJob("export", folder=Path(folder), out_path=Path(out), include_results=include_results,
                         runs_root=self.run_history.store_root)
        return self._start_project_job(job, f"Exporting the project {Path(out).name}...")

    def import_project(self, path: Path, folder: Path) -> bool:
        """Read the project file ``path`` into ``folder`` in a worker; the
        report opens when it is done. False when it cannot start."""
        from .project_file_dialogs import ProjectJob

        job = ProjectJob("import", path=Path(path), folder=Path(folder))
        return self._start_project_job(job, f"Importing the project {Path(path).name}...")

    def _start_project_job(self, job, message: str) -> bool:
        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return False  # the job never started and has no parent: dropping it is enough
        self._project_job = job
        job.progress.connect(self._on_project_progress)
        job.finished_ok.connect(self._on_project_done)
        job.failed.connect(self._on_project_failed)
        job.cancelled.connect(self._on_project_cancelled)
        self._start_busy(message, determinate=job.cancellable, cancellable=job.cancellable,
                         cancel_note="" if job.cancellable else "An import checks every file first, then moves "
                                                                 "them in one step: it is not cancelled.")
        if job.cancellable:
            self.commands.set_available("run.cancel")
        for command_id in ("file.export_project", "file.import_project"):
            self.commands.set_available(command_id, _RUN_GOING)
        _run_logger.info(message.rstrip("."))
        start_detached(job)  # no parent: the job outlives a window that goes while it runs (K-44)
        return True

    def _on_project_progress(self, done: int, total: int) -> None:
        if self._project_job is not None:
            self.run_progress.set_phase(f"Exporting the project: scenario {done} of {total}")
            self.run_progress.set_fraction(done / total if total else 1.0)

    def _end_project_job(self, message: str, state: str, text: str) -> None:
        job, self._project_job = self._project_job, None
        if job is not None:
            job.wait()  # it emitted from its last lines; start_detached lets it go after its finished
        self._stop_busy(message, state, text)
        for command_id in ("file.export_project", "file.import_project"):
            self.commands.set_available(command_id, "")

    def _on_project_done(self, result) -> None:
        from .. import project_file

        if isinstance(result, project_file.ExportReport):
            self._end_project_job("Project exported.", "idle", "Ready")
            left_out = [f"not a scenario, left out: {line}" for line in result.skipped]
            left_out += [f"not found, left out: {line}" for line in result.missing]
            for line in left_out:
                _run_logger.warning("Export Project: %s", line)
            runs = f", the last run of {len(result.results)}" if result.results else ""
            report(self, f"Wrote {result.path.name}: {len(result.scenarios)} scenarios, {result.files} files{runs}"
                   + (f"; {len(left_out)} left out (see the Log)" if left_out else ""),
                   kind="warning" if left_out else "success")
            return
        source = self._project_job.source if self._project_job is not None else None
        self._end_project_job("Project imported.", "idle", "Ready")
        self.show_project_report(result, source)
        report(self, f"Imported {len(result.scenarios)} scenarios into {result.folder}",
               kind="warning" if result.notes() else "success")

    def show_project_report(self, result, source: Path | None = None) -> None:
        """The import's report, in a window of its own (not modal)."""
        from .project_file_dialogs import ProjectImportReport

        if self._project_report is not None:
            self._project_report.close()
            self._project_report.deleteLater()
        dialog = self._project_report = ProjectImportReport(result, source, self)
        dialog.open_requested.connect(self._open_from_project_folder)
        dialog.show()

    def _open_from_project_folder(self, folder) -> None:
        if not self._confirm_discard_unsaved():
            return
        name, _ = QFileDialog.getOpenFileName(self, "Open scenario", str(folder), _FILE_FILTER)
        if name:
            self.open_path(Path(name))

    def _on_project_failed(self, message: str) -> None:
        kind = self._project_job.kind if self._project_job is not None else "export"
        self._end_project_job(f"Project {kind} failed.", "failed", "Failed")
        report(self, f"Could not {kind} the project: {message}. Nothing was written.")

    def _on_project_cancelled(self) -> None:
        self._end_project_job("Export cancelled.", "cancelled", "Cancelled")
        show_toast(self, "Export cancelled: no project file was written", kind="info")

    def _show_scenario_editor(self) -> None:
        self.show_view(self.scenario_editor)

    def _on_problems_changed(self, rows: list) -> None:
        """The editor's problems, with the names a message can be about
        (none while no scenario is open)."""
        if not self._scenario_open:
            rows = []
        else:
            plan = getattr(self, "plan_widget", None)  # made after the editor, which reports at once
            rows = list(rows) + (plan.problem_rows() if plan is not None else [])  # its unplaced requests, flags
            thermal = getattr(self, "thermal_widget", None)
            shown = {row[1] for row in rows}  # the scenario checks can name a finding already (shading)
            rows += [row for row in (thermal.problem_rows() if thermal is not None else []) if row[1] not in shown]
            # The shown run's warnings: Problems is where a warning lives (UI audit UI-37).
            results = getattr(self, "results_widget", None)
            rows += results.run_warning_rows() if results is not None else []
            # A Monte Carlo case that was not run again, and why (plan A3).
            monte_carlo = getattr(self, "monte_carlo_results_widget", None)
            rows += monte_carlo.problem_rows() if monte_carlo is not None else []
        editor = self.scenario_editor
        self._refresh_run_command()  # an error in the scenario: Run cannot start (UI-55)
        self.problems_widget.set_scenario_open(self._scenario_open)  # no "valid" without a scenario (UI-24)
        self.problems_widget.set_problems(rows, [c.name for c in editor.spacecraft_list.to_list()],
                                          [g.name for g in editor.ground_station_list.to_list()])

    def _on_plan_problems_changed(self) -> None:
        """Run › Plan's warnings, Run › Thermal's findings or the shown run's
        warnings changed: the Problems panel lists them with the editor's."""
        self._on_problems_changed(self.scenario_editor.problem_rows())

    def _on_problem_counts(self, errors: int, warnings: int) -> None:
        """The counts on the panel's title, in the status bar and the top
        bar. An edit that makes a valid scenario invalid opens the Problems
        panel (G8); warnings, and the problems of a scenario just opened,
        only count."""
        if errors and self._error_count == 0 and not self.scenario_editor.opening:
            self.problems_dock.show()
        self._error_count = errors
        count = errors + warnings
        self.problems_dock.setWindowTitle(f"Problems ({count})" if count else "Problems")
        if "view.problems" in getattr(self, "commands", ()):
            # Qt names a dock's toggle after its title: the command keeps its name.
            self.problems_dock.toggleViewAction().setText("&Problems")
            self.commands.refresh_tooltip("view.problems")
        if hasattr(self, "status_items"):
            self.status_items.set_problem_counts(errors, warnings)
        self.top_bar.set_problem_counts(errors, warnings)

    def _on_focus_changed(self, _old, new) -> None:
        """The Inspector follows the focused field in this window."""
        self._refresh_breakout_commands()  # the window with the focus decides what Ctrl+Shift+D moves
        if new is None or not self.isAncestorOf(new) or self.inspector_widget.isAncestorOf(new):
            return
        self.inspector_widget.inspect(new)

    def _on_compare_chosen(self, number) -> None:
        combo = self.results_widget.compare_combo
        combo.setCurrentIndex(max(combo.findData(number), 0) if number is not None else 0)

    def _on_results_compare_changed(self, _index: int) -> None:
        """Results' Compare with changed: the Compare view ticks the pair (U-33)."""
        self.compare_widget.follow_results_choice(self.results_widget.compare_combo.currentData())

    def _refresh_compare_tab(self, *_args) -> None:
        """Compare's runs; while it is hidden, refreshed when next shown (its
        plot took 58-113 ms at the end of every run, M5a)."""
        if not self.compare_widget.isVisibleTo(self):
            self._compare_stale = True
            return
        self._compare_stale = False
        self.compare_widget.set_runs(self._listed_runs(), self.results_widget._current_run,
                                     self.results_widget.compare_combo.currentData(), self.run_history.store_root)

    def _refresh_compare_if_shown(self, *_args) -> None:
        if self._compare_stale and self.compare_widget.isVisibleTo(self):
            self._refresh_compare_tab()

    def eventFilter(self, watched, event):  # noqa: N802 -- Qt API name
        if watched is self.compare_widget and event.type() == QEvent.Type.Show and self._compare_stale:
            QTimer.singleShot(0, self, self._refresh_compare_if_shown)
        return super().eventFilter(watched, event)

    def _on_delete_run(self, record) -> None:
        """Compare's Delete: forget the run and remove it from disk."""
        try:
            self.run_history.delete(record)
        except OSError as exc:
            show_toast(self, f"Could not delete {record.name}: {exc}", kind="error")
            return
        self.results_widget.set_runs(self._listed_runs(), self.results_widget._current_run)
        self._refresh_compare_tab()
        self._refresh_history()
        show_toast(self, f"Deleted {record.name}")

    def _layout_settings(self):
        from PySide6.QtCore import QSettings

        return QSettings(str(Path.home() / ".spacemissionstudio" / "layout.ini"), QSettings.Format.IniFormat)

    def _layout_splitters(self) -> dict:
        """The splitters a layout keeps, by name."""
        return {"scenario": self.scenario_editor.page_tree.splitter,
                "sequence": self.scenario_editor.mission_sequence_editor.splitter,
                "results": self.results_widget.splitter, "results_side": self.results_widget.side_splitter,
                "timeline": self.event_timeline_widget.splitter, "compare": self.compare_widget.content}

    def _layout_group(self) -> str | None:
        """The settings group of the open scenario's layout (M2b: the layout
        is kept per project), or None for a scenario not saved yet."""
        if self._current_path is None:
            return None
        key = hashlib.sha256(str(Path(self._current_path).resolve()).encode("utf-8")).hexdigest()[:16]
        return f"project-{key}"

    def _write_layout(self, settings, group: str) -> None:
        settings.beginGroup(group)
        away = getattr(self, "_docks_away_for_home", [])
        for dock in away:  # kept as they are outside Home, not as Home shows them
            dock.show()
        settings.setValue("state", self.saveState(_LAYOUT_VERSION))
        for dock in away:
            dock.hide()
        settings.setValue("rail_collapsed", self.shell.rail.collapsed)
        settings.setValue("menu_bar", self.menu_bar_action.isChecked())
        settings.setValue("status_details", self.status_details_action.isChecked())
        for name, splitter in self._layout_splitters().items():
            settings.setValue(f"splitter_{name}", splitter.saveState())
        if group.startswith("project-"):
            settings.setValue("path", str(self._current_path))  # for whoever reads the file
        settings.endGroup()

    def _read_layout(self, settings, group: str) -> bool:
        """Apply the layout kept under ``group``; False when there is none."""
        settings.beginGroup(group)
        try:
            state = settings.value("state")
            if state is None:
                return False
            self.restoreState(state, _LAYOUT_VERSION)
            self.rail_collapse_action.setChecked(settings.value("rail_collapsed", False, type=bool))
            self.menu_bar_action.setChecked(settings.value("menu_bar", True, type=bool))
            self.status_details_action.setChecked(settings.value("status_details", False, type=bool))
            for name, splitter in self._layout_splitters().items():
                saved = settings.value(f"splitter_{name}")
                if saved is not None:
                    splitter.restoreState(saved)
            return True
        finally:
            settings.endGroup()

    def _restore_layout(self) -> None:
        settings = self._layout_settings()
        geometry = settings.value("window/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        self._read_layout(settings, "window")
        self.breakouts.read_geometry(settings)  # the views' own windows, used when one opens

    def _save_layout(self) -> None:
        """The window's layout, and the open project's (M2b)."""
        settings = self._layout_settings()
        settings.setValue("window/geometry", self.saveGeometry())
        self._write_layout(settings, "window")
        self.breakouts.write_geometry(settings)
        self._save_project_layout(settings)
        settings.sync()

    def _save_project_layout(self, settings=None) -> None:
        group = self._layout_group()
        if group is None:
            return
        settings = settings or self._layout_settings()
        self._write_layout(settings, group)
        settings.sync()

    def _restore_project_layout(self) -> None:
        """The open project's layout, when it has one; otherwise the layout
        stays as it is."""
        group = self._layout_group()
        if group is not None:
            self._read_layout(self._layout_settings(), group)

    def _on_theme_chosen(self) -> None:
        """A theme command (Settings > Appearance): remember the choice and apply it now."""
        value = self.sender().data()
        set_theme_setting(value)
        app = QApplication.instance()
        mode = resolve_theme(value, app)
        if mode != current_theme():
            apply_theme(app, mode)
        follow_system(app)
        report(self, f"Theme: {value}. It is the theme shown now.", kind="info")

    def reset_layout(self) -> None:
        """Reset Layout: the panels and the rail as a new window has them."""
        self.restoreState(self._default_layout, _LAYOUT_VERSION)
        for dock in self._docks():
            dock.show()
        self._hide_default_panels()
        self.rail_collapse_action.setChecked(False)
        self.menu_bar_action.setChecked(True)

    def _hide_default_panels(self) -> None:
        """The panels a new window starts without (G8): Problems, which a
        new error opens, the Calculation panel, which Show calculation
        opens, and the Inspector in a window, or on a screen, narrower than
        _INSPECTOR_MIN_SCREEN_PX (UI audit UI-06). Ctrl+J and Ctrl+I show them."""
        self.problems_dock.hide()
        self.calculation_dock.hide()  # until a page's Show calculation
        screen = self.screen() or QApplication.primaryScreen()
        room = self.width() if screen is None else min(self.width(), screen.availableGeometry().width())  # [px]
        if room < _INSPECTOR_MIN_SCREEN_PX:
            self.side_dock.hide()

    def on_user_manual(self) -> None:
        from .help_dialog import ManualDialog

        if self._manual_dialog is None:
            self._manual_dialog = ManualDialog(self)  # one window, kept (with where it was read) when closed
        show_window(self._manual_dialog)

    def palette_entries(self):
        """For the command palette: every command of the registry (by its
        category and, as keywords, its old names), every area and page,
        the scenario's objects (its tree), the templates and every series
        of the result shown."""
        from .command_palette import PaletteEntry, command_entries

        entries = [e for e in command_entries(self.commands) if e.label != "Help > Command Palette..."]
        for area in self.shell.page_areas():
            if area.id == "scenario":
                continue  # its tree's paths below
            entries.append(PaletteEntry(f"Go to > {area.label}", lambda area_id=area.id: self.shell.show_area(area_id),
                                        keywords=" ".join(self._AREA_KEYWORDS.get(area.id, ()))))
        # With no scenario open, its pages and the run views are not offered: their areas show the empty state.
        scenario_pages = self.scenario_editor.page_tree.paths() if self._scenario_open else []
        for path, item in scenario_pages:
            entries.append(PaletteEntry(f"Go to > Scenario > {path}", lambda item=item: self._show_tree_item(item)))
        if self._scenario_open:
            entries.append(PaletteEntry("Go to > Scenario > JSON",
                                        lambda: self.show_view(self.scenario_editor.json_page), keywords="form text"))
        view_tabs = (("Results", self.results_views), ("Run", self.run_views), ("Budgets", self.budgets_views),
                     ("Exports", self.reports_views)) if self._scenario_open else ()
        for area_label, tabs in view_tabs:
            for index in range(tabs.count()):
                page = tabs.widget(index)
                entries.append(PaletteEntry(f"Go to > {area_label} > {tabs.tabText(index).replace('&', '')}",
                                            lambda page=page: self.show_view(page)))
        if self._scenario_open:
            # Every export of Exports › All exports by name: the view that makes it, as a double-click there (FA-5).
            from .exports_page import EXPORTS

            names = [export.name for export in EXPORTS]
            for export in EXPORTS:  # a name two exports share says its format: "Plot image (PNG)"
                label = export.name if names.count(export.name) == 1 else f"{export.name} ({export.file_format})"
                entries.append(PaletteEntry(f"Export > {label}",
                                            lambda key=export.key: self._on_export_open_requested(key),
                                            keywords=f"save write {export.file_format} {export.made_in}"))
        for dock in self._docks():
            entries.append(PaletteEntry(f"Go to panel > {dock.windowTitle().split(' (')[0]}",
                                        lambda dock=dock: self.show_panel(dock)))
        for section, label in self.settings_page.sections():
            entries.append(PaletteEntry(f"Settings > {label}",
                                        lambda section=section: self.show_settings(section)))
        from ..scenarios import catalog
        from .load_scenario_widget import TEMPLATES_DIR

        # In catalog order, each with its category, as Home shows them (decision TC-3).
        for path in catalog.ordered(catalog.template_files(TEMPLATES_DIR)):
            category = catalog.category_of(path.name).title
            entries.append(PaletteEntry(f"Open template > {path.stem.replace('_', ' ')} ({category})",
                                        lambda path=path: self._on_load_scenario_path_chosen(path)))
        result = self.results_widget._result if self._scenario_open else None
        for name in sorted(result.series) if result is not None else []:
            entries.append(PaletteEntry(f"Show series > {name}", lambda name=name: self._show_series(name)))
        return entries

    def show_settings(self, section: str = "") -> None:
        """The Settings area, at ``section`` ("keyboard", "appearance", ...)."""
        self.shell.show_area("settings")
        if section:
            self.settings_page.show_section(section)

    def _show_series(self, name: str) -> None:
        self.results_widget.show_series(name)
        self.show_view(self.results_widget)

    def on_command_palette(self) -> None:
        from .command_palette import CommandPalette

        # Over the window it was asked from: a view's own window, or this one.
        parent = self._active_breakout_window() or self
        CommandPalette(self.palette_entries(), parent).exec()

    def on_keyboard_shortcuts(self) -> None:
        """The shortcut list: Settings > Keyboard, generated from the registry."""
        self.show_settings("keyboard")

    def on_about(self) -> None:
        """Help › About: a small window in the app's theme (UI audit UI-48),
        one window, kept when closed."""
        from .about_dialog import AboutDialog

        if self._about_dialog is None:
            self._about_dialog = AboutDialog(self, self.licences_action, self.manual_action)
            self._about_dialog.adjustSize()  # as tall as its lines at its width
        show_window(self._about_dialog)

    def _refresh_pdf_documents(self):
        """Enable Help › PDF Documents when the installed folder exists (a
        few file-system checks, no worker needed); its folder or None."""
        from ..pdf_documents import NOT_INSTALLED, installed_folder

        folder = installed_folder()
        self.commands.set_available("help.pdf_documents", "" if folder is not None else NOT_INSTALLED)
        return folder

    def on_pdf_documents(self) -> bool:
        """Help › PDF Documents: the installed folder of the PDF editions in
        the system's file manager; False, with a status message, when it is
        gone."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        folder = self._refresh_pdf_documents()
        if folder is None:
            self.statusBar().showMessage("This installation has no PDF documents.")
            return False
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def on_licences(self) -> None:
        """Help > Third-Party Licences: one window, kept when closed."""
        from .licences_dialog import LicencesDialog

        if self._licences_dialog is None:
            self._licences_dialog = LicencesDialog(self)
        show_window(self._licences_dialog)

    def _update_window_title(self) -> None:
        if not self._scenario_open:
            self.setWindowTitle("SpaceMissionStudio – no scenario open")
            self.breakouts.set_document("")
            self._refresh_top_bar()
            return
        name = self._current_path.name if self._current_path else "untitled"
        star = "*" if self._dirty else ""
        self.setWindowTitle(f"SpaceMissionStudio – {name}{star}")
        self.breakouts.set_document(f"{name}{star}")
        self._refresh_top_bar()

    def _refresh_top_bar(self) -> None:
        if not hasattr(self, "top_bar"):  # the editor emits changes while the window is still being built
            return
        if not self._scenario_open:
            self.top_bar.set_nothing_open()
        else:
            self.top_bar.set_scenario(self.scenario_editor.name_edit.text().strip(), self._dirty,
                                      source_of(self._current_path, TEMPLATES_DIR))

    def _scenario_dir(self) -> Path | None:
        """The open scenario file's folder (a 3D model's mesh paths are relative to it)."""
        return self._current_path.parent if self._current_path is not None else None

    def _mark_dirty(self) -> None:
        if not self._scenario_open:
            return  # nothing open has nothing unsaved (the editor's blank default is not the user's)
        if not self._dirty:
            self._dirty = True
            self._update_window_title()

    def _refresh_scenario_explainer(self) -> None:
        # Same "silently skip a tick where the in-memory scenario doesn't
        # currently validate" tolerance as _on_autosave_tick -- this runs
        # on every keystroke (via ScenarioEditorWidget.changed), so a
        # momentarily-invalid mid-edit state (e.g. a required field
        # briefly blank) must never raise an error dialog the user didn't
        # directly trigger. ScenarioExplainerWidget.set_scenario(None)
        # shows its own short placeholder instead of crashing.
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError:
            scenario = None
        self.scenario_explainer_widget.request(scenario)  # 250 ms after the last edit, in a worker (M4b)
        self._refresh_stale_banner(scenario)
        self._refresh_top_bar()
        self.lifetime_widget.set_scenario(scenario)
        self.plan_widget.set_scenario(scenario)
        self.budget_widget.set_scenario(scenario)
        # The Budgets area edits the section of a scenario that does not validate too.
        self.budgets_views.set_scenario(scenario, scenario if scenario is not None
                                        else self.scenario_editor.draft_scenario())
        self.design_checks_widget.set_scenario(scenario, self._current_path.parent if self._current_path else None)
        self.lifetime_widget.reentry_section.set_scenario(
            scenario, self._current_path.parent if self._current_path else None)
        self.flight_software_widget.set_base_dir(self._current_path.parent if self._current_path else None)
        self.flight_software_widget.set_scenario(scenario)
        # Run > Pipeline builds it without a run when the page shows (TR-R2-17).
        self.pipeline_view.set_scenario(scenario, str(self._current_path.parent) if self._current_path else None)
        self._update_monte_carlo_tab(scenario)

    def _on_explained(self) -> None:
        # The Overview node's title says when there's something to check, so
        # it's seen even by someone who never reads it before pressing Run.
        count = self.scenario_explainer_widget.warning_count
        self.scenario_editor.page_tree.set_title(self.overview_item,
                                                 f"Overview ({count} to check)" if count else "Overview")

    def _update_monte_carlo_tab(self, scenario=None) -> None:
        """The Monte Carlo tab is shown while it has something to show or
        the scenario has Monte Carlo on: nine tabs no longer fit a
        typical window, and most scenarios never use it."""
        wanted = (self.monte_carlo_results_widget.batch is not None
                  or (scenario is not None and scenario.monte_carlo.enabled))
        self._set_monte_carlo_tab(wanted)

    def _set_monte_carlo_tab(self, wanted: bool) -> None:
        widget = self.monte_carlo_results_widget
        index = self.results_views.indexOf(widget)
        if wanted and index < 0:
            self.results_views.addTab(widget, "Monte Carlo")
        elif not wanted and index >= 0:
            self.results_views.removeTab(index)  # the widget stays, hidden, as the tab stack's child

    def _set_model_analyses_tab(self, scenario, result) -> None:
        """Results › Model Analyses, while the run shown asked for some."""
        wanted = ModelAnalysesWidget.has_analyses(scenario) and result is not None
        index = self.results_views.indexOf(self.model_analyses_scroll)
        if wanted:
            self.model_analyses_widget.set_run(scenario, result, self._scenario_dir())
            if index < 0:
                self.results_views.addTab(self.model_analyses_scroll, "Model Analyses")
        elif index >= 0:
            self.results_views.removeTab(index)

    def _show_thermal_in_3d_view(self, case: str) -> None:
        """Run › Thermal's "Show on 3D View": the 3D View, coloured by ``case``."""
        self.mission_view_widget.show_temperatures(case)
        self.show_view(self.mission_view_widget)

    def _show_thermal_monte_carlo(self, folder: str) -> None:
        """A thermal Monte Carlo saved from Run › Thermal: shown in the Monte Carlo view."""
        if self.monte_carlo_results_widget.load_folder(folder):
            self._show_monte_carlo_tab()

    def _show_monte_carlo_tab(self) -> None:
        """A batch was just loaded into the Monte Carlo view: shown, and
        compared with the open scenario (plan B6: a batch of another
        scenario says so)."""
        self._set_monte_carlo_tab(True)
        self.monte_carlo_results_widget.compare_with_scenario(self._scenario_to_compare())
        self.show_view(self.monte_carlo_results_widget)

    def _scenario_to_compare(self):
        """The scenario open in the editor, or None: none is open, or it does
        not validate (then it cannot be compared with a batch's)."""
        if not self._scenario_open:
            return None
        try:
            return self.scenario_editor.to_scenario()
        except ScenarioValidationError:
            return None

    def on_open_monte_carlo_results(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Open Monte Carlo results")
        if not folder:
            return
        if self.monte_carlo_results_widget.load_folder(folder):
            self._show_monte_carlo_tab()
        else:
            report(self, f"No Monte Carlo results in {folder}: {self.monte_carlo_results_widget.hint_label.text()}",
                   kind="warning")

    def _mark_clean(self) -> None:
        self._dirty = False
        # What Undo and Redo compare with: back at it, nothing is unsaved (audit 2026-12 UX-10).
        self._clean_state = self._editor_state()
        self._update_window_title()
        # Every path that reaches a clean state -- a real Save, New,
        # Open, or an explicit discard via _confirm_discard_unsaved --
        # funnels through here, so this is the one place that needs to
        # clear a pending autosave recovery file: see gui.autosave's own
        # module docstring for why a stale one left behind would be
        # worse than not having this feature at all.
        autosave.clear_recovery_file()

    def _on_autosave_tick(self) -> None:
        """Runs every ``_AUTOSAVE_INTERVAL_MS`` -- see that constant's
        own comment. No-ops unless the editor is actually dirty (the
        common case between edits), and SILENTLY skips a tick where the
        in-memory scenario doesn't currently validate (e.g. mid-edit
        with a required field momentarily blank) rather than surfacing
        an error dialog on a timer the user didn't directly trigger --
        the next tick simply tries again once the edit settles, same
        tolerance a real Save already has via
        ``ScenarioEditorWidget.to_scenario()`` itself.
        """
        if not self._dirty:
            return
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError:
            return
        autosave.write_recovery_file(scenario, self._current_path)

    def _check_autosave_recovery(self) -> None:
        """Startup offer to restore a previous session's crash-recovery
        file -- see ``gui.autosave``'s own module docstring. Declining
        is treated the same as an explicit discard (the recovery copy
        is cleared immediately, not left to prompt again next launch);
        accepting loads it into the editor and marks the window DIRTY,
        not clean -- the recovered content is exactly the UNSAVED state
        from before the crash, so it still needs an explicit Save (to
        ``original_path``, or Save As if there wasn't one yet) before
        it's actually safe on disk again.
        """
        info = autosave.read_recovery_file()
        if info is None:
            return
        label = str(info.original_path) if info.original_path is not None else "a new, never-yet-saved scenario"
        response = QMessageBox.question(
            self, "Restore unsaved changes?",
            f"SpaceMissionStudio did not close cleanly last time. Unsaved changes to {label} were "
            f"autosaved at {info.saved_at_utc} (UTC). Restore them?",
            QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Discard,
            QMessageBox.StandardButton.Discard,
        )
        if response != QMessageBox.StandardButton.Open:
            autosave.clear_recovery_file()
            return
        self.scenario_editor.from_scenario(info.scenario)
        self._reset_history()
        self._refresh_scenario_explainer()
        self._current_path = info.original_path
        self._customized_from = None
        if hasattr(self, "run_page"):
            self._recall_archive_dir()  # this scenario's Monte Carlo archive folder (M5b)
        # Restoring opens it, with its runs; whether its file holds the ID is not known, so its file counts too.
        self._begin_scenario(info.scenario, info.original_path, file_has_id=False)
        self._clear_run_views()
        self.plan_widget.clear()  # another scenario: its plan goes too
        self._set_scenario_open(True)
        self._refresh_history()
        self._mark_dirty()
        self.statusBar().showMessage("Restored autosaved changes.")
        show_toast(self, "Restored autosaved changes")
        self.show_view(self.scenario_editor)

    def on_change_history(self) -> None:
        """File > Change History: the history beside the scenario's file."""
        from .change_history_dialog import ChangeHistoryDialog

        if self._current_path is None:
            report(self, "This scenario has not been saved yet: its change history starts with its first save.",
                   kind="info")
            return
        window = self._history_window
        if window is not None and window.scenario_path != Path(self._current_path):
            window.close()
            window.deleteLater()
            window = None
        if window is None:
            window = self._history_window = ChangeHistoryDialog(self._current_path, self)
        else:
            window.reload()  # a save since may have added to it
        show_window(window)

    # -- undo and redo ----------------------------------------------------

    def _editor_state(self):
        """The edited scenario as a dict, valid or not (a scenario being built
        from scratch is invalid until it has a spacecraft); None if the form
        cannot be read at all."""
        try:
            state = self.scenario_editor.draft_scenario().to_dict()
            state.pop("scenario_id", None)  # which file it is, not an edit (audit HF-06): Undo never changes it
            return state
        except Exception:  # noqa: BLE001 -- a half-edited form must never break undo
            _logger.debug("Undo: the edited scenario could not be read", exc_info=True)
            return None

    def _reset_history(self) -> None:
        self._history_timer.stop()
        self._history.reset(self._editor_state())
        self._update_undo_actions()

    def _schedule_history(self) -> None:
        if not self._restoring_history:
            self._history_timer.start()

    def _record_history(self) -> None:
        state = self._editor_state()
        if state is not None and self._history.record(state):
            self._update_undo_actions()

    def _update_undo_actions(self) -> None:
        """Enable Undo and Redo, labelled with the edit each changes back."""
        if not hasattr(self, "undo_action"):
            return
        typing = " A field being typed in undoes its own text first."
        for command_id, action, label, verb, does, plain, extra in (
                ("edit.undo", self.undo_action, self._history.undo_label(), "Undo", "Changes back",
                 "Undo the last scenario edit.", typing),
                ("edit.redo", self.redo_action, self._history.redo_label(), "Redo", "Makes again",
                 "Redo the scenario edit just undone.", "")):
            self.commands.set_available(command_id, "" if label is not None and self._scenario_open else
                                        _NO_SCENARIO_OPEN if not self._scenario_open else
                                        f"Nothing to {verb.lower()}.")
            action.setText(f"&{verb} {label[0]}" if label else f"&{verb}")
            self.commands.refresh_tooltip(command_id, (f"{does} {label[1]}." if label else plain) + extra)

    def on_undo(self) -> None:
        if self._history_timer.isActive():  # the edit just made counts first
            self._history_timer.stop()
            self._record_history()
        label = self._history.undo_label()
        self._restore_history(self._history.undo(), f"Undone: {label[1]}." if label else "Undone.")

    def on_redo(self) -> None:
        label = self._history.redo_label()
        self._restore_history(self._history.redo(), f"Redone: {label[1]}." if label else "Redone.")

    def _restore_history(self, state, message: str) -> None:
        if state is None:
            return
        self._restoring_history = True
        kept_id = self.scenario_editor.scenario_id  # the states leave it out (_editor_state)
        try:
            self.scenario_editor.from_scenario(Scenario.from_dict(state))
            self.scenario_editor.set_scenario_id(kept_id)
        finally:
            self._restoring_history = False
        self._history_timer.stop()
        current = self._editor_state()
        if current is not None:
            self._history.replace_current(current)
        self._refresh_scenario_explainer()
        if current is not None and current == getattr(self, "_clean_state", None):
            self._mark_clean()  # undone back to the state saved or opened (audit 2026-12 UX-10)
        else:
            self._mark_dirty()
        self._update_undo_actions()
        self.statusBar().showMessage(message)

    def _refresh_stale_banner(self, scenario: Scenario | None) -> None:
        """Show the stale-results banner when the run the views show was
        made from a different scenario than the editor's (``scenario`` is
        the editor's, or ``None`` while it does not validate). The hashes
        are the run provenance's (output_provenance.scenario_sha256), so
        undoing back to the run's scenario hides the banner again."""
        if self._shown_run_sha256 is None:
            self._stale_state = None
        elif scenario is None:
            self._stale_state = "invalid"
        elif output_provenance.scenario_sha256(scenario) != self._shown_run_sha256:
            self._stale_state = "valid"
        else:
            self._stale_state = None
        self._mark_shown_run_exports()
        self._apply_stale_banner()

    def _mark_shown_run_exports(self) -> None:
        """What is exported of the shown run says whether the editor holds its
        scenario (audit HF-05 (b)): ``scenario_matches_editor`` in its
        provenance, STALE in an image's footer, a line on Exports › All exports."""
        differs = self._shown_run_sha256 is not None and bool(getattr(self, "_stale_state", None))
        result = getattr(self.results_widget, "_result", None) if hasattr(self, "results_widget") else None
        if result is not None and self._shown_run_sha256 is not None:
            result.scenario_matches_editor = not differs
        if hasattr(self, "exports_page"):
            self.exports_page.set_editor_differs(differs)

    def _apply_stale_banner(self, *_args) -> None:
        """The stale-results banner (U-20) and the run-problems banner
        (audit 2026-12 HF-01) show over every view of a run: the Results,
        Timeline and Exports areas (audit 2026-12 HF-05; until 2.24 not over
        Results › Overview, the 3D View, Model Analyses or Exports), not
        above the editor the change is being made in. Neither shows while a
        run goes: its views fill live from the scenario as it is now, and
        Re-run would start a second run under it (UX-01, UX-05)."""
        if not hasattr(self, "run_problems_banner"):
            return  # still being built
        showing = hasattr(self, "shell") and self._showing_run_views()
        running = getattr(self, "_running", False)
        if getattr(self, "_stale_state", None) and showing and not running:
            self.stale_results_banner.show_stale(scenario_valid=self._stale_state == "valid")
        else:
            self.stale_results_banner.hide()
        if hasattr(self, "top_bar"):
            self.top_bar.set_run_stale(bool(getattr(self, "_stale_state", None)) and not running)
        name, affected = self._shown_run_problems() if showing and not running else ("", [])
        if affected:
            self.run_problems_banner.show_problems(name, affected)
        else:
            self.run_problems_banner.hide()
        self._apply_window_banners(running)

    def _apply_window_banners(self, running: bool) -> None:
        """The banners in the own windows of the views of a run (3D View,
        Map, Thermal; audit 2026-12 HF-05): the same state as the main
        window's pair, in every such window that is open, whichever area
        the main window shows. Hidden while the view is docked."""
        banners = getattr(self, "window_banners", None)
        if not banners:
            return
        detached = [view_id for view_id in banners if self.breakouts.is_detached(view_id)]
        name, affected = self._shown_run_problems() if detached and not running else ("", [])
        stale = getattr(self, "_stale_state", None)
        for view_id, (stale_banner, problems_banner) in banners.items():
            if view_id in detached and stale and not running:
                stale_banner.show_stale(scenario_valid=stale == "valid")
            else:
                stale_banner.hide()
            if view_id in detached and affected:
                problems_banner.show_problems(name, affected)
            else:
                problems_banner.hide()

    def _show_problems_from_window(self) -> None:
        """Show problems on a view's own window: the main window in front,
        with its Problems panel."""
        self.raise_()
        self.activateWindow()
        self._show_problems_panel()

    def _showing_run_views(self) -> bool:
        """An area that shows a run is on screen: Results, Timeline or
        Exports (or one of their views), or Run › Thermal."""
        page = self.areas.currentWidget()
        content = page.content if isinstance(page, AreaPage) else page
        if content in (self.results_views, self.event_timeline_widget, self.reports_views):
            return True
        return self.current_view() in (self.results_widget, self.results_overview, self.mission_view_widget,
                                       self.mission_dashboard_widget, self.mission_output_widget,
                                       self.monte_carlo_results_widget, self.model_analyses_widget,
                                       self.event_timeline_widget, self.compare_widget, self.exports_page,
                                       self.thermal_widget)  # Run › Thermal is solved on the last run (HF-02)

    def _shown_run_problems(self) -> tuple[str, list]:
        """The run shown ("Run 4") and its findings that make its results
        invalid or partial (engine.findings.results_affected)."""
        rows = self.results_widget.run_warning_rows()  # (severity, text, shown, tip, the run's name)
        affected = results_affected([row[1] for row in rows])
        return (rows[0][4] if rows else ""), affected

    def _show_problems_panel(self) -> None:
        """The run-problems banner's Show problems: the Problems panel."""
        self.problems_dock.show()
        self.problems_dock.raise_()
        self.problems_widget.setFocus()

    def _last_run_sha256(self) -> str | None:
        """The hash of the last run's scenario (output_provenance.scenario_sha256)."""
        if self._last_run_scenario is None:
            return None
        return output_provenance.scenario_sha256(self._last_run_scenario)

    def _set_shown_run(self) -> None:
        """The views now show the last run: remember its scenario's hash."""
        if self._last_run_scenario is not None:
            self._shown_run_sha256 = output_provenance.scenario_sha256(self._last_run_scenario)
        self._refresh_scenario_explainer()

    def _clear_run_views(self) -> None:
        """Clear every view of the previous run, and the time cursor."""
        self.finish_run_end()
        self._shown_run_sha256 = None
        self._stale_state = None  # else the next change of view showed the banner again (audit 2026-12 UX-05)
        if hasattr(self, "exports_page"):
            self.exports_page.set_editor_differs(False)
        self.stale_results_banner.hide()
        self._apply_window_banners(running=False)  # the views' own windows: no run, no banner
        self.results_widget.set_result(None)
        self.results_overview.set_run(None)
        self.exports_page.set_run(None)
        self.mission_dashboard_widget.set_result(None)
        self.mission_output_widget.clear()
        self.event_timeline_widget.set_result(None)
        self.pipeline_view.set_record(None)
        self.results_widget.set_runs(self._listed_runs(), None)
        self._refresh_compare_tab()
        self.time_cursor.clear()

    def _keep_run(self, result, cancelled: bool) -> None:
        """Keep the run for comparison (gui.run_history) and offer the earlier ones."""
        if self._last_run_scenario is None:
            return
        run_path = self._last_run_path
        record = self.run_history.add(self._last_run_scenario.to_dict(), result, self._last_run_epoch_utc or "",
                                      cancelled=cancelled,  # saved in a worker: _on_run_saved
                                      scenario_path=str(Path(run_path).resolve()) if run_path is not None else "")
        if self._run_open_serial == self._open_serial:  # not when another scenario was opened since it started
            self._runs_since_open.add(record.number)
        listed = self._listed_runs()
        self.results_widget.set_runs(listed, record if record in listed else self.results_widget._current_run)
        self.results_overview.set_run(result, record.name,
                                      result.provenance.to_dict() if result.provenance is not None else None,
                                      record.scenario)
        self.exports_page.set_run(result, record.name)  # its calculation report (TR-R1a-25)
        self._offer_trace_tip()
        self._refresh_compare_tab()
        case = getattr(self, "_last_run_case", None)
        mode = ("SIL" if getattr(self, "_last_run_sil", False) else f"Monte Carlo case {case[1]}" if case is not None
                else "Single")
        self._run_modes[record.number], self._run_seconds[record.number] = mode, self.last_run_seconds
        took = f" in {_duration_text(self.last_run_seconds)}" if self.last_run_seconds is not None else ""
        _run_logger.info("Run %d %s%s: %s, %d series", record.number, "cancelled" if cancelled else "done", took,
                         record.scenario.get("name", ""), len(result.series))
        for warning in getattr(result, "warnings", []) or []:  # a note is a known approximation (HF-12)
            _run_logger.log(logging.INFO if warning_level(warning) == "note" else logging.WARNING,
                            "Run %d: %s", record.number, warning)
        self._refresh_history()

    def _on_runs_loaded(self) -> None:
        """The earlier sessions' runs are read (in a worker, M5a): the open
        scenario's are listed."""
        self.results_widget.set_runs(self._listed_runs(), self.results_widget._current_run)
        self._refresh_compare_tab()
        self._refresh_history()

    def _pin_run(self, record, pinned: bool) -> None:
        """Run › History's Pin: the run is kept whatever the limits (audit HF-07)."""
        try:
            self.run_history.set_pinned(record, pinned)
        except (ValueError, run_store.RunStoreError) as exc:
            show_toast(self, f"Could not {'pin' if pinned else 'unpin'} {record.name}: {exc}", kind="warning")
            return
        _run_logger.info("Run %d %s", record.number, "pinned: never deleted to make room" if pinned else "unpinned")
        show_toast(self, f"{record.name} {'is pinned: it is never deleted to make room' if pinned else 'is unpinned'}",
                   kind="info")
        self._refresh_history()
        self._refresh_compare_tab()

    def _on_runs_pruned(self, names: list) -> None:
        """The run store's limits deleted saved runs: say which, in a toast
        and the Log, never silently (audit HF-07)."""
        limits = (f"{run_store.MAX_SAVED_RUNS} runs and {run_store.MAX_STORE_BYTES / 1024 ** 3:.0f} GB")
        _run_logger.warning("Deleted %d saved run(s) to stay within %s (a pinned run is never deleted): %s",
                            len(names), limits, "; ".join(names))
        first = (names[0].split("): ", 1)[0] + ")" if "): " in names[0] else names[0]) if names else ""
        more = f" and {len(names) - 1} more" if len(names) > 1 else ""
        show_toast(self, f"Deleted the oldest saved run, {first}{more}, to stay within {limits}. "
                   "Pin a run in Run › History to keep it; the Log names each one.", kind="info")

    def _on_run_saved(self, record) -> None:
        """A run's save ended: a run that could not be saved stays for this
        session only, and says so."""
        if self.run_history.last_save_error:
            show_toast(self, f"{record.name} is not saved for later sessions: see the Log", kind="warning")
            _run_logger.warning("Run %d is not saved: %s", record.number, self.run_history.last_save_error)
        elif record.saved is not None:
            _run_logger.info("Run %d saved to %s", record.number, self.run_history.store_root / record.saved.run_id)
        self._refresh_compare_tab()
        self._refresh_history()

    # -- Run > History (M5a) ---------------------------------------------------------
    def _saved_text(self, record) -> str:
        if getattr(record, "pinned", False):
            return "Saved, pinned"
        if record.saved is not None or record.earlier_session:
            return "Saved"
        return "Saving..." if self.run_history.is_saving(record) else "This session only"

    def _refresh_history(self) -> None:
        entries = [run_entry(record, self._saved_text(record), self._run_modes.get(record.number, ""),
                             self._run_seconds.get(record.number)) for record in self._listed_runs()]
        extras = [entry for entry in self._history_extra
                  if id(entry) in self._extras_since_open or entry.extra.get("scenario_id") in self._runs_ids]
        self.history_view.set_entries(entries + extras)

    def _add_history_extra(self, status: str, mode: str, detail: str) -> None:
        """A failed run or a batch: listed for this session (the run store keeps neither)."""
        now = datetime.now(UTC)
        scenario = self._last_run_scenario.name if self._last_run_scenario is not None else ""
        entry = HistoryEntry(
            status=status, scenario=scenario, mode=mode, started_utc=utc_text(self._run_started_at),
            duration_s=self.last_run_seconds, saved="Not kept" if status == "failed" else "",
            detail=detail, order=now.timestamp())
        if self._last_run_scenario is not None:  # listed again with its scenario, by its ID (audit HF-06)
            entry.extra["scenario_id"] = self._last_run_scenario.scenario_id
        self._history_extra.append(entry)
        if self._run_open_serial == self._open_serial:
            self._extras_since_open.add(id(entry))
        self._refresh_history()

    def _show_history_run(self, record) -> None:
        """A double-clicked run of History: drawn dashed beside the shown run
        in Results (or Results, when it is the run shown)."""
        if self.results_widget._current_run is None or record.number != self.results_widget._current_run.number:
            self._on_compare_chosen(record.number)
        self.show_view(self.results_widget)

    def _on_time_cursor_changed(self, time_s) -> None:
        self._refresh_clear_cursor()
        self.time_cursor_label.setVisible(time_s is not None)
        if time_s is not None:
            self.time_cursor_label.setText("Cursor " + describe_time(time_s, self._last_run_epoch_utc))

    def _refresh_clear_cursor(self) -> None:
        """Clear Time Cursor only while a cursor is set (UI audit UI-41), in
        the menu, the palette and the Results and Timeline headers."""
        if not hasattr(self, "commands"):
            return  # still being built
        reason = ("" if self._scenario_open and self.time_cursor.time_s is not None
                  else "No time cursor is set. Click a plot or the Timeline to set one.")
        self.commands.set_available("run.clear_cursor", reason)

    def _confirm_discard_unsaved(self) -> bool:
        """Returns True if it's OK to proceed (no unsaved changes, the user
        saved them, or the user explicitly said to discard them) -- never
        silently discards. Save, Discard or Cancel (audit G6): Save is
        File > Save (Save As for a scenario with no file), and goes ahead
        only once the file is written. An open 3D model editor (a window of
        its own) asks first: its edits are not in the scenario until its OK.
        """
        if not self._confirm_close_model_editors():
            return False
        if not self._dirty:
            return True
        response = QMessageBox.question(
            self, "Unsaved changes",
            f"Save the changes to {self.scenario_editor.name_edit.text() or 'this scenario'} first? "
            "Changes not saved cannot be recovered.",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if response == QMessageBox.StandardButton.Save:
            self.on_save()
            return not self._dirty  # a cancelled Save As, or a save that failed, leaves it unsaved
        return response == QMessageBox.StandardButton.Discard

    def _confirm_close_model_editors(self) -> bool:
        """Whether the open 3D model editors may close without applying
        their edits (none open, or the user said so); brings them to the
        front otherwise."""
        editors = self.scenario_editor.spacecraft_list.model_editors()
        changed = [editor for editor in editors if editor.has_changes()]
        if not changed:
            return True
        names = ", ".join(editor.spacecraft_name for editor in changed)
        response = QMessageBox.question(
            self, "3D model editor open",
            f"The 3D model editor of {names} has changes not applied to the scenario. Close it without "
            "applying them? (Cancel, then OK in the editor, applies them.)",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if response == QMessageBox.StandardButton.Discard:
            return True
        changed[0].show_window()
        return False

    # -- File actions ---------------------------------------------------------
    def on_new(self) -> None:
        if not self._confirm_discard_unsaved():
            return
        self.scenario_editor.spacecraft_list.close_model_editors()
        self._save_project_layout()
        self.scenario_editor.reset_to_default()
        self._reset_history()
        self._refresh_scenario_explainer()
        self._current_path = None
        self._customized_from = None
        if hasattr(self, "run_page"):
            self._recall_archive_dir()  # this scenario's Monte Carlo archive folder (M5b)
        self._begin_scenario(None)  # a new scenario has no earlier runs; it gets its ID
        self._clear_run_views()
        self._forget_shown_run()
        self.plan_widget.clear()  # another scenario: its plan goes too
        self._mark_clean()
        self._set_scenario_open(True)
        self._refresh_history()
        self.statusBar().showMessage("New blank scenario, in Orbit only: the Scenario page guides the next steps.")
        self.scenario_editor.show_scenario_page()
        self.show_view(self.scenario_editor)
        show_toast(self, "New blank scenario")  # once the page it must not cover is shown (UI-54)

    def on_open(self) -> None:
        if not self._confirm_discard_unsaved():
            return
        path_str, _selected_filter = QFileDialog.getOpenFileName(self, "Open scenario", "", _FILE_FILTER)
        if not path_str:
            return
        self.open_path(Path(path_str))

    def _on_load_scenario_path_chosen(self, path) -> None:
        """Handles LoadScenarioWidget.path_chosen -- a template picked
        from its built-in list, or a file picked via its own "Browse for
        a file..." button. Gated by the same unsaved-changes confirmation
        as File > New/Open, since it replaces the scenario currently
        being edited exactly like those do.
        """
        if not self._confirm_discard_unsaved():
            return
        self.open_path(Path(path))

    def _open_template_named(self, name: str) -> None:
        """Open the bundled template ``name`` (a file name), as Home does:
        Run › Plan's empty state opens template 35 so."""
        self._on_load_scenario_path_chosen(TEMPLATES_DIR / name)

    def _on_load_scenario_customized(self, scenario: Scenario) -> None:
        """Handles LoadScenarioWidget.scenario_customized -- a template
        run through gui.template_wizard.TemplateCustomizeWizard, with its
        curated fields already applied to an in-memory Scenario copy (see
        that module's own docstring). Same unsaved-changes gate as
        _on_load_scenario_path_chosen; unlike that path there is no file
        yet, so this validates the wizard's result here (the one thing
        load_scenario() would otherwise have done for a file-backed open)
        before handing off to _open_scenario with no path -- the user
        must File > Save As before this can overwrite anything, so the
        original template file on disk is never at risk.
        """
        if not self._confirm_discard_unsaved():
            return
        try:
            scenario.validate()
        except ScenarioValidationError as exc:
            report(self, f"Could not open the customized scenario: {exc}")
            return
        self._open_scenario(scenario, current_path=None, verb="Customized", files_from=TEMPLATES_DIR)

    def open_path(self, path: Path) -> bool:
        try:
            scenario = load_scenario(path)
        except ScenarioValidationError as exc:
            report(self, f"Could not open {path}: {exc}")
            return False
        self._open_scenario(scenario, current_path=path, verb="Opened")
        self._remember_recent(path)
        return True

    def _remember_recent(self, path: Path) -> None:
        """Home's recent scenarios: a file opened or saved, except the
        built-in templates (Home shows them as cards)."""
        try:
            if Path(path).resolve().parent == TEMPLATES_DIR:
                return
            recent_files.remember(path)
        except OSError:  # the settings file could not be written: the list is a convenience
            _logger.exception("Could not remember %s as a recent scenario", path)
            return
        self.load_scenario_widget.refresh_recent()

    def _open_scenario(self, scenario: Scenario, current_path: Path | None, verb: str,
                       files_from: Path | None = None) -> None:
        """Shared tail end of open_path()/_on_load_scenario_customized():
        loads ``scenario`` into the editor and resets every piece of
        per-scenario state (results, mission output, dirty flag, current
        -path) the same way regardless of where the Scenario came from.
        ``current_path=None`` (the wizard path) leaves on_save() routing
        through on_save_as() -- see that method -- rather than silently
        picking a path to write to. ``files_from`` is the folder its own
        files are in when it has no file (a customized template's).
        """
        self.scenario_editor.spacecraft_list.close_model_editors()  # they edit the scenario being replaced
        self._save_project_layout()
        self.scenario_editor.from_scenario(scenario)
        # The guide opens for a scenario still without spacecraft; an
        # opened mission keeps its description in view, the guide folded.
        self.scenario_editor.mission_guide.set_expanded(not scenario.spacecraft)
        self._reset_history()
        self._refresh_scenario_explainer()
        self._current_path = current_path
        self._customized_from = files_from
        if hasattr(self, "run_page"):
            self._recall_archive_dir()  # this scenario's Monte Carlo archive folder (M5b)
        self._restore_project_layout()
        self._begin_scenario(scenario, current_path)  # its earlier runs are listed, and only its
        self._clear_run_views()
        self._forget_shown_run()
        self.plan_widget.clear()  # another scenario: its plan goes too
        self._mark_clean()
        self._set_scenario_open(True)
        self._refresh_history()
        if current_path is not None:
            self._show_file_message(verb, current_path)
        else:
            self.statusBar().showMessage(f"{verb} {scenario.name}")
        show_toast(self, f"{verb} {current_path.name if current_path is not None else scenario.name}")
        self.show_view(self.scenario_editor)

    def on_save(self) -> None:
        # A built-in template is where the scenario came from, not a file
        # to save over: Save goes to Save As (audit of 2026-10-27, G1).
        if self._current_path is None or _is_template(self._current_path):
            self.on_save_as()
            return
        self._save_to(self._current_path)

    def on_save_as(self) -> None:
        # From a template, the dialog starts in the home folder under the
        # template's file name; otherwise where the dialog last was.
        start = str(Path.home() / self._current_path.name) if _is_template(self._current_path) else ""
        path_str, _selected_filter = QFileDialog.getSaveFileName(self, "Save scenario as", start, _FILE_FILTER)
        if not path_str:
            return
        path = Path(path_str)
        if path.suffix != ".json":
            path = path.with_suffix(".json")
        if _is_template(path):
            report(self, f"{path.name} is in the built-in templates folder, which the app keeps as shipped. "
                         "Save the scenario in another folder.", kind="warning")
            return
        self._save_to(path)

    def _save_to(self, path: Path) -> None:
        first_save = self._current_path is None or _is_template(self._current_path)
        named_after_file = ""
        if first_save and self.scenario_editor.name_edit.text().strip() == self._opened_name.strip():
            # From a template or New, the name is still the template's: the file's name tells studies
            # apart in Compare and Run › History (audit HF-06). An edit, so Undo takes it back.
            named_after_file = path.stem
            self.scenario_editor.name_edit.setText(named_after_file)
        try:
            scenario: Scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._open_problem(f"Cannot save: {self.scenario_editor.problem_display(str(exc))}", str(exc))
            return
        # Which study the file is (audit HF-06): a copy of a file that holds an ID (Save As to another file)
        # is a study of its own, with a new ID; otherwise the file keeps, or now gets, the scenario's ID.
        copy_of_study = (not first_save and self._runs_file_has_id and self._current_path is not None
                         and not same_file(self._current_path, path))
        scenario_id = new_scenario_id() if copy_of_study or not scenario.scenario_id else scenario.scenario_id
        scenario.scenario_id = scenario_id
        # Into another folder, the scenario's own files go with it (decision SAF-1).
        files_from = self._current_path.parent if self._current_path is not None else self._customized_from
        plan = scenario_files.plan_copy(scenario, files_from, path.parent) if files_from is not None else None
        overwrite = False
        if plan is not None and plan.conflicts:
            answer = self.ask_file_conflicts(plan)
            if answer == "cancel":
                show_status(self, f"Not saved: {path.name}")
                return
            overwrite = answer == "overwrite"
        copied = []
        if plan is not None:
            try:
                copied = scenario_files.copy_files(plan, overwrite=overwrite)
            except OSError as exc:
                report(self, f"Could not copy the scenario's files to {path.parent}: {exc}\n"
                             "The scenario was not saved.")
                return
            if plan.moved:  # a template's files are under their new place: the saved file names them there
                scenario = Scenario.from_dict(scenario.to_dict())
                scenario_files.retarget(scenario, plan)
        try:  # and record what changed in its change history (Phase 7, spacemissionstudio.history)
            _entries, history_problem = history.save(scenario, path, author=history.current_author(), source="app")
        except OSError as exc:  # unwritable folder, a file in the path, a full disk (audit M9)
            report(self, f"Could not save the scenario to {path}: {exc}\n"
                         "The previous file, if there was one, is unchanged.")
            return
        if history_problem:
            report(self, f"Saved {path.name}, but {history_problem}.", kind="warning")
        self.scenario_editor.set_scenario_id(scenario_id)
        if copy_of_study:  # a study of its own: the runs made from now on are its, those before stay listed
            self._runs_ids = {scenario_id}
        else:
            self._runs_ids.add(scenario_id)
        # The file holds the ID now; its runs from before (no ID, this file) stay its by the file.
        self._runs_file_has_id = True
        self._runs_path = path
        self._current_path = path
        self._customized_from = None
        if plan is not None and plan.moved:
            self.scenario_editor.spacecraft_list.close_model_editors()  # they hold the paths before the save
            self.scenario_editor.from_scenario(scenario)
            self._reset_history()
            self._refresh_scenario_explainer()
        if hasattr(self, "run_page"):
            self._recall_archive_dir()  # this scenario's Monte Carlo archive folder (M5b)
        self._save_project_layout()
        self._mark_clean()
        self._remember_recent(path)
        self._show_file_message("Saved", path)
        if named_after_file:  # a toast: the status bar keeps "Saved <file>" with its path
            show_toast(self, f"The scenario is named {named_after_file!r} after its file, so two studies made from "
                             "one template do not look the same in Compare and Run › History. Undo takes it back.",
                       kind="info")
        if copied:
            names = "\n".join(str(item.target) for item in copied)
            show_status(self, f"Saved {path.name}; copied {len(copied)} of its files with it",
                        tooltip=f"Copied into {path.parent}:\n{names}")
        if plan is not None and plan.refused:
            report(self, f"Saved {path.name}, but {len(plan.refused)} of its files could not go with it.\n"
                   + "\n".join(plan.problems()), kind="warning")
        show_toast(self, f"Saved {path.name}")

    def ask_file_conflicts(self, plan: scenario_files.CopyPlan) -> str:
        """Save As into a folder that holds other files under the names of
        the scenario's own files: "overwrite", "keep" (the files there) or
        "cancel" (tests replace this)."""
        names = "\n".join(str(item.target) for item in plan.conflicts)
        box = QMessageBox(QMessageBox.Icon.Warning, "Replace the files in the folder?",
                          f"The scenario names files that {plan.new_dir} already holds, with other contents:\n"
                          f"{names}\nReplace them with the scenario's files, or keep the files there?", parent=self)
        replace = box.addButton("Replace", QMessageBox.ButtonRole.DestructiveRole)
        keep = box.addButton("Keep the files there", QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        clicked = box.clickedButton()
        return "overwrite" if clicked is replace else "keep" if clicked is keep else "cancel"

    def _show_file_message(self, verb: str, path: Path) -> None:
        """"Opened <file name>" in the status bar, elided in the middle to
        the room left of the permanent entries, with the whole path as the
        bar's tooltip until another message replaces it (UI audit UI-09:
        the absolute path was clipped at the first entry)."""
        show_status(self, f"{verb} {Path(path).name}", tooltip=str(path))

    # -- run-in-progress feedback -------------------------------------------
    def _set_running(self, running: bool) -> None:
        """Disables every Run-menu action while ANY run (single or Monte
        Carlo) is in flight -- previously only the action that started the
        run was disabled, so e.g. Run Monte Carlo could be triggered while a
        single run's worker was still using ``self._run_worker``, silently
        losing track of it. One run at a time.
        """
        self._running = running
        if hasattr(self, "stale_results_banner"):
            self._apply_stale_banner()
        pipeline = getattr(self, "pipeline_view", None)
        if pipeline is not None:
            pipeline.hold(running)  # no build before a run while one is going (TR-R2-17)
        needs_scenario = {self.live_plot_action, *self.run_mode_group.actions()}  # and none is open: disabled
        for action in (self.live_plot_action, self.check_kernels_action, *self.run_mode_group.actions()):
            reason = (_RUN_GOING if running else
                      _NO_SCENARIO_OPEN if not self._scenario_open and action in needs_scenario else "")
            self.commands.set_available(self.commands.command_of(action).id, reason)
        if getattr(self, "run_mode_button", None) is not None:
            self.run_mode_button.setEnabled(not running and self._scenario_open)
        self._refresh_run_command()

    def _run_blocker(self) -> str:
        """Why Run cannot start now, or "" when it can (UI audit UI-55): a
        run going, no scenario open, or an error in the scenario."""
        if getattr(self, "_running", False):
            return _RUN_GOING
        if not self._scenario_open:
            return _NO_SCENARIO_OPEN
        if any(severity == "error" for severity, _text in self.scenario_editor.problems):
            return "The scenario has an error. The Problems panel (Ctrl+J) says what to fix."
        return ""

    def _refresh_run_command(self) -> None:
        """Run enabled only when a run can start, else disabled with the
        reason in its tooltip and palette entry; the empty states' Run
        buttons follow it. A disabled Run is not drawn in the accent."""
        if not hasattr(self, "commands") or "run.run" not in self.commands:
            return  # still being built
        reason = self._run_blocker()
        self.commands.set_available("run.run", reason)
        for button in self._empty_run_buttons():
            button.setEnabled(not reason)
            button.setToolTip(reason or self.run_action.toolTip())
        self._refresh_run_case_command()

    def _empty_run_buttons(self) -> tuple:
        """The Run buttons of the run views' empty states: they follow Run."""
        return (self.history_view.empty_run_button, self.results_overview.empty_run_button,
                self.results_widget.empty_run_button, self.mission_view_widget.empty_run_button,
                self.mission_view_widget.ground_map.empty_run_button, self.event_timeline_widget.empty_run_button,
                self.compare_widget.empty_run_button, self.mission_dashboard_widget.empty_run_button,
                self.pipeline_view.empty_run_button)

    def _show_mission_sequence(self) -> None:
        """Results › Output's empty state: Scenario › Mission sequence, where a Report step is added."""
        self.show_view(self.scenario_editor.mission_sequence_page)

    def _refresh_run_case_command(self) -> None:
        """Run This Case: enabled when a case of an orbit batch is picked and
        a run can start, else disabled with the reason (UI audit UI-55)."""
        if not hasattr(self, "commands") or "run.monte_carlo_case" not in self.commands:
            return  # still being built
        reason = self.monte_carlo_results_widget.case_unavailable() or self._run_blocker()
        self.commands.set_available("run.monte_carlo_case", reason)

    def _start_busy(self, message: str, determinate: bool = False, cancellable: bool = True,
                    cancel_note: str = "") -> None:
        """A run starts: the progress strip shows ``message`` until the run
        reports its phase; its bar is busy until the run reports a fraction
        (``determinate``: it starts at 0 %)."""
        self.finish_run_end()  # the last run's views, before this one's
        self._run_open_serial = self._open_serial  # the run belongs to the scenario open now
        self._set_running(True)
        self._busy_elapsed.start()
        self._run_started_at = datetime.now(UTC)
        self.run_progress.start(message.rstrip("."), cancellable=cancellable, cancel_note=cancel_note)
        if determinate:
            self.run_progress.set_fraction(0.0)
        self._busy_timer.start()
        self._run_started_s = time.monotonic()
        self.run_chip.set_state("running", "Running")
        self.run_chip.hide()  # the job beside it says the same, with its bar
        self.statusBar().showMessage(message)

    def _show_run_going(self, run_name: str) -> None:
        """The top bar says that ``run_name`` ("Run 4") is going, not the
        state of the run before it (audit 2026-12 UX-05);
        :meth:`_stop_busy` puts the run's end in its place."""
        if self._header_before_run is None:
            self._header_before_run = self.top_bar.last_run
        self.top_bar.set_last_run(f"{run_name} running since {time.strftime('%H:%M %Z')}")

    def _forget_shown_run(self) -> None:
        """New or Open: the run state of the scenario before goes from the
        chip and the top bar (audit 2026-12 UX-05: a new scenario said
        "Run 6: done"). Not while a run goes: it keeps its own state."""
        if getattr(self, "_running", False):
            return
        earlier = bool(self._listed_runs())  # an opened scenario's earlier runs are in Run › History
        self.run_chip.set_state("idle", "No run shown" if earlier else "No run yet")
        self._header_before_run = None
        self.top_bar.set_last_run("no run shown" if earlier else "")

    def _stop_busy(self, message: str, chip_state: str = "idle", chip_text: str = "Ready",
                   run_name: str = "") -> None:
        """End the busy state; the chip shows ``chip_state``, the top bar the
        run's start time and length when it ran. ``run_name`` ("Run 2")
        names a run that is kept (U-22)."""
        if self._header_before_run is not None:  # the "running" text goes, also when the job ends with no state
            self.top_bar.set_last_run(self._header_before_run)
            self._header_before_run = None
        self.last_run_seconds = None
        if self._run_started_s is not None:
            seconds = time.monotonic() - self._run_started_s
            self.last_run_seconds = seconds
            if chip_state in ("done", "failed", "cancelled", "problems"):
                chip_text = (f"{chip_text} in {_duration_text(seconds)}" if chip_state in ("done", "problems")
                             else chip_text)
                if run_name:
                    chip_text = f"{run_name}: {chip_text[0].lower()}{chip_text[1:]}"
                state = "done with problems" if chip_state == "problems" else chip_state  # HF-01
                self.top_bar.set_last_run(f"{run_name + ' at ' if run_name else 'last run '}"
                                          f"{time.strftime('%H:%M %Z')}, {state}, {_duration_text(seconds)}")
            self._run_started_s = None
        self.run_chip.set_state(chip_state, chip_text)
        self.run_chip.setVisible(self._scenario_open)  # the run state of no scenario says nothing (UI audit B8)
        self._set_running(False)
        self.commands.set_available("run.cancel", _NO_RUN_GOING)
        self._busy_timer.stop()
        self._mc_poll.stop()
        self.run_progress.finish()
        self.statusBar().showMessage(message)

    def _report_run_problem(self, text: str, view=None, level: int = logging.ERROR) -> None:
        """A run could not start, or went wrong (U-23, U-39): written to the
        Log (where it stays), said in a toast and the status bar, and the view
        where it is dealt with opened. No message box: those are kept for
        confirming what cannot be undone. ``run_problems`` keeps the texts."""
        self.run_problems.append(text)
        _logger.log(level, "%s", text)
        first = text.strip().splitlines()[0] if text.strip() else text
        short = first if len(first) <= 160 else first[:157] + "..."
        kind = "error" if level >= logging.ERROR else "warning" if level >= logging.WARNING else "info"
        show_toast(self, short, kind=kind, duration_ms=6000)
        self.statusBar().showMessage(first)
        if view is not None:
            self.show_view(view)

    def _cannot_run(self, exc: Exception) -> None:
        """The scenario is not valid: say so, and open the problem at its field."""
        text = self.scenario_editor.problem_display(str(exc))
        self._report_run_problem(f"Cannot run: {text}", level=logging.WARNING)
        self._show_problem_at_field(str(exc))

    def _open_problem(self, text: str, problem: str) -> None:
        """Say ``text`` (a toast, the status bar, the Log) and open
        ``problem`` at its field, as a refused run does (U-39)."""
        report(self, text, kind="warning")
        self._show_problem_at_field(problem)

    def _show_problem_at_field(self, problem: str) -> None:
        self.problems_dock.show()
        self._on_problem_activated(problem)

    def _update_busy_elapsed(self) -> None:
        """The status chip mirrors the strip: the percentage when the run
        reports one, else the time elapsed."""
        seconds = self._busy_elapsed.elapsed() // 1000
        self.run_progress.refresh_time()
        if self._busy_progress.maximum() > 0:
            self.run_chip.set_state("running", f"Running {self._busy_progress.value()} %")
        else:
            self.run_chip.set_state("running", f"Running {seconds // 60}:{seconds % 60:02d}")

    # -- Run --------------------------------------------------------------
    # -- Run > Run: the Monte Carlo archive folder, the SIL spacecraft (M5b) ---------------
    def _archive_key(self) -> str:
        name = str(self._current_path.resolve()) if self._current_path is not None else \
            f"unsaved:{self.scenario_editor.name_edit.text().strip()}"
        return "monte_carlo_archive/" + hashlib.sha256(name.encode("utf-8")).hexdigest()

    def _remember_archive_dir(self, folder: str) -> None:
        """The Monte Carlo archive folder of this scenario, for next time."""
        from .recent_files import _settings

        settings = _settings()
        if folder:
            settings.setValue(self._archive_key(), folder)
        else:
            settings.remove(self._archive_key())

    def _recall_archive_dir(self) -> None:
        from .recent_files import _settings

        self.run_page.set_archive_dir(str(_settings().value(self._archive_key(), "") or ""))

    def _refresh_run_page(self, *_args) -> None:
        """The SIL spacecraft, when the Run page is shown in SIL mode."""
        if self.run_mode != "sil" or not self.run_page.isVisibleTo(self):
            return
        from .fsw_workbench_widget import exportable_reason

        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError:
            return
        names = [sc.name for sc in scenario.spacecraft if exportable_reason(scenario, sc) is None]
        self.run_page.set_sil_spacecraft(names, self.flight_software_widget._folder_of)

    def _confirm_not_flyable(self) -> bool:
        """Ask "Run anyway?" when an initial state cannot be flown: below
        the surface, inside the Earth, escaping (audit 2026-12 HF-01,
        decision (b); engine.findings.NOT_FLYABLE_RULES). Such a run stops
        at once or goes through the Earth, and its zeros look like a
        result. The default answer is No. True: no such state, or the user
        said Run anyway."""
        problems = not_flyable([text for _severity, text in self.scenario_editor.problems])
        if not problems:
            return True
        listed = "\n".join(f"- {problem}" for problem in problems[:5])
        more = f"\n(and {len(problems) - 5} more)" if len(problems) > 5 else ""
        answer = QMessageBox.question(
            self, "Run anyway?",
            f"This initial state cannot be flown:\n{listed}{more}\n\nA run stops at once or goes through the "
            "Earth, and its results are not those of an orbit. Check the units (a semi-major axis is measured "
            "from the Earth's centre, in km). Run anyway?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            self.statusBar().showMessage("Run not started: the initial state cannot be flown.")
            return False
        return True

    def _confirm_script_blocks(self, blocks, bundle: bool = False) -> bool:
        """Ask before running ``script_block`` code (SRS-S-03): it is
        unrestricted Python from the scenario file. Shows all of each
        block's code (a scrollable view), with its length and SHA-256;
        the default answer is No. ``bundle``: the scenario of a
        reproduction bundle (Reproduce a Bundle..., the command line's
        ``reproduce --allow-scripts``)."""
        def entry(path, command) -> str:
            code = str(command.params.get("code", ""))
            digest = hashlib.sha256(code.encode("utf-8")).hexdigest()
            return (f"{path}" + (f" ({command.label})" if command.label else "")
                    + f": {len(code)} characters, SHA-256 {digest}\n{code}")

        listing = "\n\n".join(entry(path, command) for path, command in blocks)
        what = "The bundle's scenario" if bundle else "This scenario"
        box = QMessageBox(QMessageBox.Icon.Warning, "Run the bundle's script blocks?" if bundle else "Run script blocks?",
                          f"{what} has {len(blocks)} script block(s). They run as unrestricted Python, "
                          "with your user's access to files and the network. Run them only if you trust the "
                          "scenario and have read all of the code (Show Details).",
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        box.setDetailedText(listing)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    # The run modes (U-18): what the mode button and the Run tooltip say.
    _RUN_MODE_TEXT = {"single": ("Single run", "run the scenario once"),
                      "monte_carlo": ("Monte Carlo", "run the scenario's Monte Carlo batch"),
                      "sil": ("SIL", "run with a spacecraft's flight software in the loop")}

    @property
    def run_mode(self) -> str:
        """``"single"``, ``"monte_carlo"`` or ``"sil"``: what Run starts."""
        action = self.run_mode_group.checkedAction()
        return action.data() if action is not None else "single"

    def set_run_mode(self, mode: str) -> None:
        action = next(a for a in self.run_mode_group.actions() if a.data() == mode)
        action.setChecked(True)
        self._on_run_mode_changed(action)

    def _on_run_mode_changed(self, _action=None) -> None:
        label, doing = self._RUN_MODE_TEXT[self.run_mode]
        self.run_mode_button.setText(label)  # the top bar's: the button draws its own menu arrow
        if hasattr(self, "run_page") and hasattr(self, "shell"):
            self.run_page.show_mode(self.run_mode, label)
            self._refresh_run_page()
        self.commands.refresh_tooltip("run.run", tip=f"{doing}. Pick another mode beside it. The scenario must be "
                                                     "valid first: Problems says what to fix.")
        self._refresh_run_command()  # the empty states' Run buttons take the new tooltip

    def _on_live_plot_toggled(self, checked: bool) -> None:
        self.live_plot_action.setText(f"Live plot: {'on' if checked else 'off'}")
        if hasattr(self, "commands"):
            self.commands.refresh_tooltip("run.live_plot")

    def _refuse_while_running(self) -> bool:
        """True, with the reason said, while a run or another job is going:
        Run's callers that stay enabled during a run (the stale banner's
        Re-run, a palette entry, an empty state's button) start nothing then
        (audit 2026-12 UX-01: a second run started under the first)."""
        # _running: set by _start_busy, cleared by the run's terminal signal (its thread can still be returning
        # then: _retire_worker); _run_going: a run's or a batch's thread is alive.
        if getattr(self, "_running", False) and self._run_going():
            self._report_run_problem(_RUN_GOING, level=logging.INFO)
            return True
        return False

    def on_run(self) -> None:
        """Run: start the selected mode (U-18)."""
        if self._refuse_while_running():
            return
        mode = self.run_mode
        if mode == "monte_carlo":
            self.on_run_monte_carlo()
        elif mode == "sil":
            self._run_sil_mode()
        else:
            self._launch_run()

    def _run_sil_mode(self) -> None:
        """Run in SIL mode: the spacecraft and the program chosen on Run > Run
        (M5b; they were asked for in two dialogs)."""
        try:
            self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._cannot_run(exc)
            return
        self.show_view(self.run_page)
        self._refresh_run_page()
        name, options = self.run_page.sil_choice()
        if name is None:
            if not self.run_page.sil_combo.count():
                self.show_view(self.flight_software_widget)  # it says why none can be exported
            show_toast(self, options, kind="error")
            return
        self.on_run_sil(name, options)

    def on_run_sil(self, spacecraft_name: str, options) -> None:
        """Run in SIL mode: the scenario with that spacecraft's flight
        software in the program ``options.binary`` (sil.runner); the user
        confirmed the program in SilRunDialog."""
        if self._run_worker is not None and self._run_worker.isRunning():
            self._report_run_problem("A run is in progress: wait for it to finish, or cancel it (Esc).",
                                     level=logging.INFO)
            return
        self.set_run_mode("sil")
        self._launch_run(sil=(spacecraft_name, options))

    def on_run_monte_carlo_case(self, case: int) -> None:
        """Run This Case (Results › Monte Carlo › Runs; plan A3): case
        ``case`` of the batch shown, run again in the run worker as a plain
        run with its draws and seeds, and shown like any run. The worker
        refuses it when the open scenario is not the batch's
        (:meth:`_on_case_refused`)."""
        if self._run_going():
            self._report_run_problem(_RUN_GOING, level=logging.INFO)
            return
        folder = self.monte_carlo_results_widget.folder
        if folder is None:
            self._report_run_problem("The Monte Carlo batch's folder is not known: open it with Open results... "
                                     "first.", level=logging.WARNING)
            return
        # Checked here first (a light check, no Basilisk import): a refused case leaves the shown run's views
        # as they are. The worker checks again (a backstop: _on_case_refused).
        from ..engine.monte_carlo_case import case_refusal

        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError:
            scenario = None  # _launch_run reports the scenario's problem
        refusal = case_refusal(scenario, folder, int(case)) if scenario is not None else ""
        if refusal:
            self._refuse_case(refusal)
            return
        self.monte_carlo_results_widget.set_case_problem("")
        self._launch_run(case=(folder, int(case)))

    def _refuse_case(self, message: str) -> None:
        """A case not run again: the Problems panel says why and what to do;
        so do the Log, a toast and the status bar."""
        self.monte_carlo_results_widget.set_case_problem(message)
        self.problems_dock.show()
        self._report_run_problem(message, level=logging.WARNING)

    def _on_case_refused(self, message: str) -> None:
        """The worker refused the case (a backstop: :meth:`on_run_monte_carlo_case`
        checks first). The run's busy state ends; :meth:`_refuse_case`."""
        self._stop_busy("Case not run.", "failed", "Not run")
        self._refuse_case(message)

    def _launch_run(self, sil=None, case=None) -> None:
        if self._refuse_while_running():
            return
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._cannot_run(exc)
            return
        if case is None and not self._confirm_not_flyable():  # a Monte Carlo case is the batch's own (HF-01)
            return
        blocks = [] if sil is not None else script_blocks(scenario.mission_sequence)  # SIL leaves the sequence out
        if blocks and not self._confirm_script_blocks(blocks):
            return

        # engine.mission_engine.MissionEngine (used when scenario.
        # mission_sequence is non-empty) has no run_live() equivalent --
        # see RunWorker.run()'s docstring -- so live plotting only applies
        # when there's no mission sequence to execute instead.
        live = self.live_plot_action.isChecked() and (sil is not None or not runs_sequence(scenario.mission_sequence))
        # Show in 3D View while running (Run › Run): every Single run --
        # Mission Sequences and segmented long runs too -- not SIL, whose
        # run is built by sil.runner (engine.live_view).
        # Not for a Monte Carlo case either: it is built as the batch built it (engine.monte_carlo.prepare_case).
        self._live_feed = (LiveFeed(pacing=self.run_page.pacing(),
                                    duration_s=scenario.sim_settings.duration_days * 86400.0)  # [s]
                           if sil is None and case is None and self.run_page.live_view() else None)
        doing = (f" with {sil[0]}'s flight software in the loop..." if sil is not None
                 else f": Monte Carlo case {case[1]} again..." if case is not None else "...")
        self._start_busy(f"Running {scenario.name}{doing}", determinate=live)
        self._show_run_going(f"Run {self.run_history.next_number}")
        # Always clear the PREVIOUS run's results before this one starts --
        # not just when live (a real gap: a non-live run, or a scenario
        # with a mission_sequence, used to leave whatever the last run
        # produced on screen for the whole duration of this new run, which
        # looks exactly like this run already has results before it
        # actually does -- part of the "running another simulation seems
        # to break a lot of things" feedback).
        self._clear_run_views()
        if self._live_feed is None and live:
            self.show_view(self.results_widget)
        # Reset once per run -- see _on_run_progress's own comment for why
        # this exists: suppresses a dialog-per-chunk storm if something
        # about THIS run's own data keeps failing on every single update.
        self._progress_error_shown = False
        # Captured now (not read back from self.scenario_editor later,
        # e.g. in _on_run_finished()): the editor isn't locked while a run
        # is in flight, so it could hold different, later edits by the
        # time this run actually finishes. This is the exact epoch that
        # exact ResultSet's time_s values are relative to -- and the exact
        # rf_link/ground_station/power config mission_dashboard_widget
        # needs to recompute a live link-budget breakdown.
        self._last_run_epoch_utc = scenario.epoch_utc
        self._last_run_scenario = scenario
        self._last_run_path = self._current_path  # the file it runs from (audit HF-06)
        self._last_run_file = self._unchanged_file_record()
        self.results_widget.scenario_folder = self._current_path.parent if self._current_path is not None else None
        self.results_widget.set_featured_series(featured_series(scenario))
        self.results_widget.set_device_labels(device_column_labels(scenario))  # a wheel's name, not wheel_0
        self.results_widget.set_layout_key(scenario.name)  # the plot grid is kept per scenario (U-24)
        _retire_worker(self, self._run_worker)
        extra = {"sil": sil} if sil is not None else {}  # a plain run builds its worker exactly as before
        if case is not None:
            extra["case"] = case
        if self._live_feed is not None:
            extra["live_feed"] = self._live_feed
        # A 3D model's relative mesh paths are relative to the scenario file.
        model_base_dir = str(self._current_path.parent) if self._current_path is not None else None
        self._run_worker = RunWorker(scenario, model_base_dir=model_base_dir, live=live,
                                     allow_scripts=bool(blocks), **extra)
        self._last_run_sil = sil is not None
        self._last_run_case = case
        _run_logger.info("Run %d started: %s (%s)", self.run_history.next_number, scenario.name,
                         "SIL" if sil is not None else f"Monte Carlo case {case[1]}" if case is not None else "Single")
        if sil is not None:
            self.flight_software_widget.set_sil_running(sil[0])
            self._run_worker.sil_report.connect(self.flight_software_widget.show_sil_report)
        self._run_worker.progress.connect(self._on_run_progress)
        self._run_worker.phase.connect(self.run_progress.set_phase)
        self._run_worker.fraction.connect(self.run_progress.set_fraction)
        self._run_worker.finished_ok.connect(self._on_run_finished)
        self._run_worker.failed.connect(self._on_run_failed)
        self._run_worker.cancelled.connect(self._on_run_cancelled)
        self._run_worker.refused.connect(self._on_case_refused)
        if self._live_feed is not None:
            self.mission_view_widget.start_live(scenario, self._live_feed, self._scenario_dir())
            self.show_view(self.mission_view_widget)
        self._run_worker.start()
        # Only RunWorker has a request_cancel() to call (see on_abort_run
        # and this action's own construction comment) -- enabled here,
        # right after start(), rather than lumped into _set_running(),
        # since on_run_monte_carlo()'s _start_busy() call must NOT enable
        # it.
        self.commands.set_available("run.cancel")

    def on_abort_run(self) -> None:
        if self._run_worker is not None and self._run_worker.isRunning():
            self._run_worker.request_cancel()
            # Cancellation is cooperative, not instant (see RunWorker's own
            # module docstring) -- disabled immediately so the user isn't
            # tempted to click it again while waiting for the next
            # checkpoint; _stop_busy() re-disables it anyway once the
            # worker actually reports back, but that can be a moment away.
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the run stops at its next checkpoint.")
        elif self._reproduction is not None:
            self._reproduction.request_cancel()  # Reproduce a Bundle... (FA-14): at its next checkpoint
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the reproduction stops at its next checkpoint.")
        elif self._project_job is not None and self._project_job.cancellable:
            self._project_job.request_cancel()  # Export Project...: before its next scenario, and no file is left
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the export stops before its next scenario.")
        elif self._mc_worker is not None and self._mc_worker.isRunning():
            self._mc_worker.request_cancel()  # audit G3: the cases finished stay
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the cases finished are kept.")

    def _on_run_progress(self, partial_result, fraction: float) -> None:
        # Real user feedback ("the app really should be robust and
        # resilient and not crash whenever something unusual happens"):
        # this slot runs on every single live-progress chunk, so if
        # anything it touches ever raised (e.g. a widget hitting an edge
        # case specific to this scenario's own series/spacecraft set), the
        # exception would propagate back through Qt's signal dispatch on
        # EVERY subsequent chunk too -- deterministically leaving the
        # Results tab stuck on its placeholder for the rest of the run
        # while the simulation itself (a separate thread, unaffected)
        # keeps going and completes normally, which looks exactly like
        # "the GUI broke" with no error ever shown. Caught here, logged
        # once with a full traceback, and surfaced ONCE per run (not a
        # dialog-per-chunk storm) via self._progress_error_shown -- the
        # run itself is never aborted by this, only this chunk's GUI
        # update is skipped.
        try:
            self.results_widget.set_live_result(partial_result, self._last_run_epoch_utc)
            self.mission_dashboard_widget.set_live_result(partial_result, self._last_run_scenario)
            self.run_progress.set_fraction(fraction)
        except Exception as exc:  # noqa: BLE001 -- see this method's own comment on why ANY failure is caught here
            _logger.exception("Failed to apply a live progress update")
            if not self._progress_error_shown:
                self._progress_error_shown = True
                self._report_run_problem(
                    _with_log_file_hint(
                        f"Updating the live display failed ({exc}): the run goes on, and the plots and dashboard "
                        "catch up when it ends. (Said once per run.)"),
                    level=logging.WARNING)

    def _unchanged_file_record(self) -> dict | None:
        """The open file's record (``output_provenance.scenario_file_record``:
        its name, the SHA-256 of its bytes, what loading it changed), when the
        run starts from it unchanged (saved, no edits since); None otherwise,
        since the file is then not the scenario run (transparency audit,
        Phase 2b, 2c)."""
        if self._current_path is None or self._dirty:
            return None
        try:
            return output_provenance.scenario_file_record(self._current_path)
        except OSError:
            return None

    def _ending_live_view(self) -> bool:
        """The run just ended was shown live: True if its 3D View is on
        screen (it stays there, the result replacing the live frames)."""
        live, self._live_feed = self._live_feed, None
        if live is None:
            return False
        return self.mission_view_widget.isVisible()

    def _on_pacing_changed(self, pacing: float) -> None:
        """The pace chosen on Run › Run, during a live run too."""
        if self._live_feed is not None:
            self._live_feed.set_pacing(pacing)

    def _on_run_finished(self, result, command_summary=None) -> None:
        stay_in_3d = self._ending_live_view()
        file_record = self._last_run_file
        if file_record is not None and result.provenance is not None:
            result.provenance = dataclasses.replace(result.provenance, **file_record)
        # Explain > Simulation takes its tasks and modules from this run's pipeline.json record (TR-101).
        self.scenario_explainer_widget.set_pipeline(getattr(result, "pipeline", None))
        self._refresh_scenario_explainer()
        number = self.run_history.next_number
        # A run whose results a finding makes invalid or partial (a re-entry, a position below the surface)
        # is "done with problems", never a green "done" (audit 2026-12 HF-01).
        affected = results_affected(result.warnings)
        if affected:
            self._stop_busy(f"Run {number} done with problems: {affected[0]}", "problems", "Done with problems",
                            run_name=f"Run {number}")
        else:
            self._stop_busy(f"Run {number} complete: {len(result.series)} result series.", "done", "Done",
                            run_name=f"Run {number}")
        took = f" in {_duration_text(self.last_run_seconds)}" if self.last_run_seconds is not None else ""
        summary = events_summary(result)
        case = getattr(self, "_last_run_case", None)
        done = (f"Monte Carlo case {case[1]} ran again as Run {number}{took}" if case is not None
                else f"Run {number} complete{took}")
        if affected:
            show_toast(self, f"Run {number} done with problems{took}: {affected[0]}", kind="warning",
                       duration_ms=10000)
        else:
            show_toast(self, done + (f": {summary}" if summary else ""))

        def failed(exc) -> None:  # the run itself DID succeed; never hide that behind a GUI bug
            _logger.exception("Run completed, but displaying its results failed")
            self._report_run_problem(
                _with_log_file_hint(
                    f"The run finished with {len(result.series)} result series, but showing them failed ({exc}). "
                    "The run itself is not affected: run again to show its results."),
                view=self.log_widget)

        def views() -> None:
            self.mission_dashboard_widget.set_live_result(result, self._last_run_scenario)
            self.mission_view_widget.set_run(self._last_run_scenario, result, self._scenario_dir())
            self.event_timeline_widget.set_result(result, self._last_run_epoch_utc)
            self.pipeline_view.set_record(result.pipeline, self._last_run_sha256())  # made in the run worker (TR-R2-12)
            self._set_shown_run()
            self._keep_run(result, cancelled=False)
            self.lifetime_widget.set_last_run(self._last_run_scenario, result)
            self.budget_widget.set_last_run(self._last_run_scenario, result)
            self.budgets_views.pointing_page.set_last_run(result, f"Run {number}")
            self._set_model_analyses_tab(self._last_run_scenario, result)
            self.thermal_widget.set_run(self._last_run_scenario, result, self._scenario_dir())
            self.plan_widget.set_run(self._last_run_scenario, result, self._scenario_dir())
            # Trace inputs at this time (TR-R1b-16): the run again needs the scenario as run.
            self.calculation_panel.set_run(self._last_run_scenario, result, self._scenario_dir())

        def shown() -> None:
            if stay_in_3d:
                self.show_view(self.mission_view_widget)
            elif command_summary is not None:
                self.show_view(self.mission_output_widget)
            elif getattr(self, "_last_run_sil", False):
                self.show_view(self.flight_software_widget)
            else:
                self.show_view(self.results_widget)

        # set_live_result(), not set_result(): a live run's final chunk
        # and its "finished" result always share the same series names,
        # so using set_result() here would rebuild series_combo and
        # silently snap the user's current selection back to the first
        # series the instant the run they were watching actually
        # completes -- see ResultsWidget.set_live_result()'s docstring
        # for why that rebuild is skipped when the series set hasn't
        # changed. Also correct for a non-live run: set_live_result()
        # still rebuilds normally whenever the series set differs from
        # whatever was shown before.
        self._show_run_end([lambda: self.results_widget.set_live_result(result, self._last_run_epoch_utc), views,
                            lambda: (command_summary is not None
                                     and self.mission_output_widget.set_command_summary(command_summary, result)),
                            shown], failed)

    def _on_run_failed(self, message: str) -> None:
        """A failed run: the Log opens at its error (SIL: the Flight Software
        page, with its report), and a toast says what failed (U-23)."""
        self._stop_busy("Run failed.", "failed", "Failed")
        self._ending_live_view()
        self.mission_view_widget.end_live()
        self._report_run_problem(_with_log_file_hint(f"Run failed: {message}"))
        case = getattr(self, "_last_run_case", None)
        self._add_history_extra("failed", "SIL" if getattr(self, "_last_run_sil", False)
                                else f"Monte Carlo case {case[1]}" if case is not None else "Single", message)
        if getattr(self, "_last_run_sil", False):
            self.flight_software_widget.set_sil_running(None)
            self.show_view(self.flight_software_widget)
        else:
            self._show_log_errors()

    def _show_log_errors(self) -> None:
        """A failure opens the Log (the Run area) at its warnings and errors (U-23)."""
        self.log_widget.show_errors()
        self.show_view(self.log_widget)

    def _on_run_cancelled(self, partial_result, command_summary=None) -> None:
        """Handles RunWorker.cancelled -- a user-requested abort (see
        on_abort_run()), not a failure: whatever was already simulated
        before the cancellation took effect is shown exactly like a
        normal finish would show it, just with "cancelled" messaging
        instead of "complete".
        """
        stay_in_3d = self._ending_live_view()
        number = self.run_history.next_number
        self._stop_busy(f"Run {number} cancelled.", "cancelled", "Cancelled", run_name=f"Run {number}")
        show_toast(self, f"Run {number} cancelled: what was computed is shown", kind="info")

        def failed(_exc) -> None:  # same reasoning as _on_run_finished's
            _logger.exception("Run was cancelled, but displaying its partial results failed")
            self._report_run_problem(
                _with_log_file_hint("The run was cancelled, but showing what it computed failed."),
                view=self.log_widget)

        def views() -> None:
            self.mission_dashboard_widget.set_live_result(partial_result, self._last_run_scenario)
            self.mission_view_widget.set_run(self._last_run_scenario, partial_result, self._scenario_dir())
            self.event_timeline_widget.set_result(partial_result, self._last_run_epoch_utc)
            self.pipeline_view.set_record(partial_result.pipeline, self._last_run_sha256())
            self._set_shown_run()
            self._keep_run(partial_result, cancelled=True)

        self._show_run_end([
            lambda: self.results_widget.set_live_result(partial_result, self._last_run_epoch_utc), views,
            lambda: (command_summary is not None
                     and self.mission_output_widget.set_command_summary(command_summary, partial_result)),
            lambda: self.show_view(self.mission_view_widget if stay_in_3d
                                   else self.mission_output_widget if command_summary is not None
                                   else self.results_widget)], failed)

    # -- the end of a run, in steps (M6b) ------------------------------------------------------
    def _show_run_end(self, steps: list, failed) -> None:
        """Show a run's end in ``steps``, one an event-loop turn (each held
        the window 20-40 ms; all at once, 120 ms). ``failed(exc)`` says so
        when one raises; the rest are dropped."""
        self.finish_run_end()  # an earlier run's, first
        self._run_end_steps, self._run_end_failed = list(steps), failed
        self._next_run_end_step()

    @property
    def run_end_pending(self) -> bool:
        """A run's end is still being shown (its views filled in steps)."""
        return bool(getattr(self, "_run_end_steps", None))

    def _next_run_end_step(self) -> None:
        if not self.run_end_pending:
            return
        step = self._run_end_steps.pop(0)
        try:
            step()
        except Exception as exc:  # noqa: BLE001 -- the run's own result stands; say what could not be shown
            self._run_end_steps = []
            self._run_end_failed(exc)
            return
        if self._run_end_steps:
            # A few ms apart: with 0 two steps could run in one pass of the event loop
            QTimer.singleShot(_RUN_END_STEP_MS, self, self._next_run_end_step)

    def finish_run_end(self) -> None:
        """Take the steps of a run's end still waiting now (a new run,
        cleared views, closing)."""
        while self.run_end_pending:
            self._next_run_end_step()

    def _show_monte_carlo_settings(self) -> None:
        """Scenario › Monte Carlo, where the requirements are added."""
        self.show_view(self.scenario_editor.monte_carlo_page)

    def _enable_monte_carlo(self) -> None:
        """Enable Monte Carlo on the Run page: on, and on to its page to set
        the runs and dispersions."""
        self.scenario_editor.monte_carlo_group.enabled_check.setChecked(True)
        self.show_view(self.scenario_editor.monte_carlo_page)

    def on_run_monte_carlo(self) -> None:
        if self._refuse_while_running():
            return
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._cannot_run(exc)
            return
        if not scenario.monte_carlo.enabled:
            self._report_run_problem("Monte Carlo is off for this scenario: enable Monte Carlo and add at least one "
                                     "dispersion on the Monte Carlo page, then Run.", level=logging.WARNING)
            self.show_view(self.scenario_editor.monte_carlo_page)
            return
        if not self._confirm_not_flyable():  # the nominal state cannot be flown (HF-01)
            return

        # Every run flies the Mission Sequence (as Run Simulation does), so
        # its script blocks need the same consent.
        blocks = script_blocks(scenario.mission_sequence)
        if blocks and not self._confirm_script_blocks(blocks):
            return
        # The folder on Run > Run (M5b), remembered for the scenario; asked for when it is empty.
        archive_dir_str = self.run_page.archive_dir() or QFileDialog.getExistingDirectory(
            self, "Monte Carlo archive directory")
        if not archive_dir_str:
            return
        if archive_dir_str != self.run_page.archive_dir():
            self.run_page.set_archive_dir(archive_dir_str)
            self._remember_archive_dir(archive_dir_str)
        archive_dir = Path(archive_dir_str)
        state = monte_carlo_results.folder_state(archive_dir)
        if state == "other":
            self._report_run_problem(f"{archive_dir} holds other files: choose an empty folder for the Monte Carlo "
                                     "batch.", level=logging.WARNING)
            return
        overwrite = state == "batch"
        if overwrite and QMessageBox.question(
                self, "Replace the earlier batch?",
                f"Replace the earlier Monte Carlo batch in {archive_dir}? Its run files are deleted.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return

        self._start_busy(f"Monte Carlo: 0 of {scenario.monte_carlo.num_runs} cases done")
        self._show_run_going("Monte Carlo")
        _retire_worker(self, self._mc_worker)
        self._mc_archive_dir = archive_dir
        self._mc_total = scenario.monte_carlo.num_runs
        _run_logger.info("Monte Carlo batch started: %s, %d runs, saved in %s", scenario.name,
                         scenario.monte_carlo.num_runs, archive_dir)
        self._mc_poll.start()
        self._mc_worker = MonteCarloWorker(scenario, scenario.monte_carlo, archive_dir,
                                           allow_scripts=bool(blocks), overwrite=overwrite,
                                           scenario_file=self._unchanged_file_record())
        self._mc_worker.finished_ok.connect(self._on_monte_carlo_finished)
        self._mc_worker.failed.connect(self._on_monte_carlo_failed)
        self._mc_worker.cancelled.connect(self._on_monte_carlo_cancelled)
        self._mc_worker.start()

    def _poll_monte_carlo(self) -> None:
        """Count the batch's finished cases (Basilisk's Controller has no
        progress hook; it writes a file per case)."""
        total = getattr(self, "_mc_total", 0)
        if not total or getattr(self, "_mc_archive_dir", None) is None:
            return
        done = min(monte_carlo_results.finished_cases(self._mc_archive_dir), total)
        self.run_progress.set_phase(f"Monte Carlo: {done} of {total} cases done")
        self.run_progress.set_fraction(done / total)

    def _on_monte_carlo_finished(self, failures: list) -> None:
        total = getattr(self, "_mc_total", 0)
        self._stop_busy(
            f"Monte Carlo complete with {len(failures)} failed run(s)." if failures
            else "Monte Carlo complete – all runs succeeded.",
            "failed" if failures else "done", f"{len(failures)} runs failed" if failures else "Done",
        )
        took = f" in {_duration_text(self.last_run_seconds)}" if self.last_run_seconds is not None else ""
        try:
            if failures:
                # In the Log, where the failed runs' own errors are (U-23).
                self._report_run_problem(
                    f"Monte Carlo finished{took}: {len(failures)} of {total or '?'} runs failed "
                    f"(runs {', '.join(str(f) for f in failures)}). The Log has their errors.",
                    level=logging.WARNING)
            else:
                show_toast(self, f"Monte Carlo complete{took}: all {total} runs succeeded" if total
                           else f"Monte Carlo complete{took}: all runs succeeded")
            _run_logger.info("Monte Carlo batch done%s: %d of %s runs failed; saved in %s", took, len(failures),
                             total or "?", self._mc_archive_dir)
            self._add_history_extra("partial" if failures else "done", "Monte Carlo",
                                    f"{total or '?'} runs, {len(failures)} failed; saved in {self._mc_archive_dir}")
            if self.monte_carlo_results_widget.load_folder(self._mc_archive_dir):
                self._show_monte_carlo_tab()
        except Exception:  # noqa: BLE001 -- the batch itself DID finish; never hide that behind a GUI bug
            _logger.exception("Monte Carlo batch finished, but reporting its outcome failed")

    def _on_monte_carlo_cancelled(self, finished: int) -> None:
        """Cancelled (audit G3): the cases finished are in the archive folder,
        summarized; the Monte Carlo view opens on them."""
        total = getattr(self, "_mc_total", 0)
        self._stop_busy("Monte Carlo cancelled.", "cancelled", "Cancelled")
        message = (f"Monte Carlo cancelled after {finished} of {total or '?'} runs; "
                   + (f"the finished runs are in {self._mc_archive_dir}" if finished else "no run had finished"))
        self._report_run_problem(message, level=logging.INFO)
        self._add_history_extra("cancelled", "Monte Carlo", message)
        try:
            if finished and self.monte_carlo_results_widget.load_folder(self._mc_archive_dir):
                self._show_monte_carlo_tab()
        except Exception:  # noqa: BLE001 -- the cancel itself worked; never hide that behind a GUI bug
            _logger.exception("Monte Carlo batch cancelled, but showing its finished runs failed")

    def _on_monte_carlo_failed(self, message: str) -> None:
        self._stop_busy("Monte Carlo run failed.", "failed", "Failed")
        self._report_run_problem(_with_log_file_hint(f"Monte Carlo failed: {message}"))
        self._add_history_extra("failed", "Monte Carlo", message)
        self._show_log_errors()

    # -- window lifecycle ---------------------------------------------------
    def _confirm_cancel_batch(self) -> bool:
        """Closing during a Monte Carlo batch: Cancel and close, or Keep
        running (the default)."""
        total = getattr(self, "_mc_total", 0)
        done = min(monte_carlo_results.finished_cases(self._mc_archive_dir), total) if total else 0
        box = QMessageBox(QMessageBox.Icon.Question, "Monte Carlo is running",
                          f"A Monte Carlo batch is running ({done} of {total} runs finished). Cancel it and close? "
                          "The runs finished are kept in the archive folder.", parent=self)
        cancel_and_close = box.addButton("Cancel and close", QMessageBox.ButtonRole.AcceptRole)
        keep = box.addButton("Keep running", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.exec()
        return box.clickedButton() is cancel_and_close

    def close_own_windows(self) -> None:
        """Close the windows of their own this window opened
        (``widgets.make_window``: the manual, the change history, reference
        data, file checks, run records): they close with it. Floating
        panels, tool windows, are not among them."""
        for widget in self.findChildren(QWidget):
            if widget.isVisible() and widget.isWindow() and widget.windowType() == Qt.WindowType.Window:
                widget.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Refuse to close while a background run/Monte Carlo QThread is
        # still alive -- starting a run doesn't mark the scenario dirty, so
        # _confirm_discard_unsaved() alone would let the window (and, with
        # it, the whole process, since Qt tears down QApplication.exec()
        # once the last window closes) close right out from under a still
        # -running worker. Neither worker is parented. RunWorker has a
        # cooperative-cancellation hook (request_cancel(), see its own
        # module docstring / on_abort_run() above), but it only takes
        # effect at the next chunk/command checkpoint, not instantly -- so
        # closing waits for a single run, rather than firing an implicit
        # abort the user never asked for. A Monte Carlo batch asks first.
        if (self._run_worker is not None and self._run_worker.isRunning()) or \
                (self._reproduction is not None and self._reproduction.running) or \
                (self._project_job is not None and self._project_job.isRunning()):
            self._report_run_problem("A simulation is still running: wait for it to finish, or cancel it (Esc), "
                                     "before closing SpaceMissionStudio.", level=logging.INFO)
            event.ignore()
            return
        # A Monte Carlo batch can be cancelled (audit G3): Cancel and close
        # keeps the cases finished; Keep running leaves the window open.
        batch = self._mc_worker if self._mc_worker is not None and self._mc_worker.isRunning() else None
        if batch is not None and not self._confirm_cancel_batch():
            event.ignore()
            return
        if self._confirm_discard_unsaved():
            self.scenario_editor.spacecraft_list.close_model_editors()  # windows of their own: they go too
            self.breakouts.attach_all()  # every view back, its window's geometry kept (layout.ini)
            self.close_own_windows()
            if batch is not None:
                batch.request_cancel()
                batch.wait()  # its child ends the batch's processes; seconds at most
            # Closed: nothing more to autosave (the scenario was saved or
            # discarded), and no explanation is started for a window going away.
            self._autosave_timer.stop()
            self.scenario_explainer_widget.shut_down()
            self.pipeline_view.shut_down()  # a build before a run: its child ends at once
            self.finish_run_end()  # a run that just ended is kept (and saved, below)
            self.run_history.wait_loaded()
            self.run_history.wait_for_saves()  # a run ended just before must be on disk
            self.results_overview.wait_for_worker()
            for worker in list(self._retired_workers):  # each has signalled its end: microseconds from done
                _join_finished_worker(worker)
            self.mission_view_widget.pause()
            self.mission_view_widget.wait_for_worker()
            self.lifetime_widget.wait_for_worker()  # a few seconds at most; its thread must not be destroyed mid-run
            self.budget_widget.wait_for_worker()
            self.design_checks_widget.wait_for_worker()
            self.monte_carlo_results_widget.wait_for_insight()  # a batch's statistics, at most a second or so
            self.thermal_widget.wait_for_worker()
            self.plan_widget.wait_for_worker()
            self.flight_software_widget.wait_for_worker()
            self.settings_page.stop_compiler_search()  # a compiler search: cancelled, ends after its step
            self.data_panel_widget.wait_for_reader()  # the start-up read of the reference data files
            self.results_widget.wait_for_export()  # an export's files are finished, not cut off
            self.exports_page.wait_for_report()  # a calculation report is finished, not cut off
            self.load_scenario_widget.reference_card.wait()  # a download must not be cut off mid-file
            self._save_layout()
            event.accept()
        else:
            event.ignore()
