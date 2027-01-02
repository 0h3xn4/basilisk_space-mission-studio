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

import functools
import logging
import re
import weakref
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QEvent, Qt, QTimer
from PySide6.QtGui import QActionGroup, QCloseEvent, QKeySequence
from PySide6.QtQuickWidgets import QQuickWidget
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
    QScrollArea,
    QDockWidget,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..engine import run_store
from ..operations.new_target import with_target
from ..schema.scenario import Scenario, ScenarioValidationError, new_scenario_id
from .actions import ActionRegistry
from .menu_bar import build_menu_bar, place_command
from .breakout import OPEN_TEXT, SHORTCUT as BREAKOUT_SHORTCUT, Breakouts
from .app_shell import (DockTitleBar, MessageBar, NoScenarioState, RunProgressStrip, StatusBarItems, StatusChip,
                        SteadyToolButton, TopBar, source_of)
from .feedback import RunProblemsBanner, StaleResultsBanner, report, show_toast
from .icons import toolbar_icon
from .data_panel_widget import NOT_READ, DataPanelWidget
from .event_timeline_widget import EventTimelineWidget
from .exports_page import ExportsPage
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
from .attitude_workspace import AttitudeWorkspace, install_attitude_wave3
from .design_checks_widget import DesignChecksWidget
from .model_analyses_widget import ModelAnalysesWidget
from .libration_view_widget import LibrationViewWidget
from .relative_motion_widget import RelativeMotionWidget
from .sky_view_widget import SkyViewWidget
from .fsw_workbench_widget import FlightSoftwareWidget
from .lifetime_widget import LifetimeWidget
from .shared_tab import SharedTab
from .workspace_kit import share_plots
from .model_workspace import AREA_TITLE, ModelWorkspace
from .orbit_workspace import install_orbit_area
from .software_workspace import SoftwareWorkspace
from .thermal_widget import ThermalWidget
from .thermal_workspace import ThermalWorkspace
from .pipeline_view import PipelineView
from .main_window_power import add_power_area, build_power_area
from . import (home_settings, main_window_cfs, main_window_ground_link, main_window_solve, main_window_sweep,
               preferences)
from .operations_editor import default_section
from .plan_widget import PlanWidget
from .scenario_explainer_widget import ScenarioExplainerWidget
from .settings_page import SettingsPage
from .shell import RAIL_AREAS, AreaPage, AreaStack, Shell, rail_order, rail_slot
from .spacecraft_editor import prepare_labels
from .time_cursor import TimeCursor
from .undo_history import ScenarioHistory
from .run_history import RunHistory, belongs_to
from .run_history_view import RunHistoryView
from .results_overview import ResultsOverview
from ..engine.live_view import LiveFeed
from .mission_view_widget import LAYOUTS as MAP_LAYOUTS, MissionViewWidget
from .run_page import RunPage
from .widgets import TabWidget, connect_while_alive, make_window, show_window
from .theme import (INSPECTOR_SHARE, INSPECTOR_WIDTH, icon, theme_setting)
from .compare_widget import CompareWidget
from .workspace_area import Workspace
from .workspace_panels import InspectorWidget, LogViewWidget, ProblemsWidget, install_log_view
from .main_window_layout import LayoutMixin
from .main_window_exports import ExportsMixin
from .script_export_dialog import EXPORT_TIP as _SCRIPT_EXPORT_TIP, IMPORT_TIP as _SCRIPT_IMPORT_TIP, ScriptExportMixin
from .main_window_document import DocumentMixin
from .main_window_run_views import RunViewsMixin
from .main_window_run import RunMixin
from .main_window_thermal import ThermalMixin
from .main_window_support import (_in_budgets, _is_template, _HISTORY_SETTLE_MS,
                                 _AUTOSAVE_INTERVAL_MS, _NO_SCENARIO_OPEN, _NO_RUN_GOING, _NO_RUN_SHOWN, _LAYOUT_VERSION,
                                 _RUN_GOING, _NO_DEBUG_RUN, _join_finished_worker)
# [ms] the rest of the window is built this long after the first screen at the latest, if it is not painted
# before (a window started minimised; start-up review 2026-12, START-1).
_FINISH_BUILD_AFTER_MS = 1000
# What the user does to the window (its platform window gets it first): the rest is built before it goes on (RESP-6).
_USER_INPUT = frozenset((QEvent.Type.MouseButtonPress, QEvent.Type.KeyPress, QEvent.Type.ShortcutOverride,
                         QEvent.Type.TouchBegin, QEvent.Type.DragEnter, QEvent.Type.Close))
_REST_BUILT = object()  # _build_some_more: no step is left

# Names that scripts and tests read as main_window.X; each is used where its mixin imports it.
from PySide6.QtWidgets import QMessageBox  # noqa: E402, F401
from .main_window_support import (  # noqa: E402, F401
    _INSPECTOR_MIN_SCREEN_PX, _retire_worker, events_summary, get_log_file_path)


class MainWindow(LayoutMixin, ExportsMixin, ScriptExportMixin, DocumentMixin, RunViewsMixin, RunMixin, ThermalMixin, QMainWindow):
    def __init__(self, prompt_startup_fetch: bool = True, check_autosave_recovery: bool = True, *,
                 defer_areas: bool = False):
        """``defer_areas``: show Home first and build the other areas once
        the window is painted (the app does; start-up review 2026-12,
        START-1). False builds the whole window here."""
        super().__init__()
        # The window is built in two steps (start-up review 2026-12, START-1). The first screen: the
        # window, the rail, Home, the top bar, the menus, the panels and the status bar, all a user sees
        # at start, with no scenario open. The rest: the other areas' screens, which wait behind their
        # "no scenario open" state. With defer_areas, the rest is built once the first screen is painted,
        # or at once when something asks for a part of it first (__getattr__): the window shows in about
        # half the time, and everything works as when it was built in one step.
        self._build_step = "first screen"  # then "waiting", "building" and "built"
        self._rest = None  # _build_rest() while it is under way
        self._when_built: list = []  # what waits for the rest of the window (when_built)
        self._start_up_checks = (prompt_startup_fetch, check_autosave_recovery)
        self._build_first_screen()
        self._build_step = "waiting"
        if defer_areas:
            self._finish_after_first_paint()
        else:
            self.finish_building()

    def _build_first_screen(self) -> None:
        """What the window shows at start (START-1): Home, the rail, the top
        bar, the menus, the panels and the status bar."""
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
        self._sweep_worker = None  # gui.sweep_results_widget.SweepWorker: the running or last sweep (UXR-S4)
        self._solve_worker = None  # gui.solve_results_widget.SolveWorker: the running or last solve (UXR-S6)
        self._progress_error_shown = False  # see _on_run_progress's own comment
        self._last_run_epoch_utc: str | None = None  # set in on_run(); see its own comment
        self._compare_stale = False  # Compare is refreshed when next shown (M5a)
        self._last_run_scenario: Scenario | None = None  # set in on_run(); fed to mission_dashboard_widget
        self._last_run_file: dict | None = None  # the unchanged file run (output_provenance.scenario_file_record)

        # Undo and redo (gui.undo_history): one snapshot per settled edit; the first once the editor is built.
        self._history = ScenarioHistory()
        self._restoring_history = False
        self._pending_save_reasons: list[str] = []  # why the next save changes the file (an imported script)
        self.load_scenario_widget = LoadScenarioWidget()
        self.load_scenario_widget.path_chosen.connect(self._on_load_scenario_path_chosen)
        self.load_scenario_widget.scenario_customized.connect(self._on_load_scenario_customized)
        self.load_scenario_widget.blank_requested.connect(self.on_new)
        # After a crash, Home's Recovered work card (home screen review 2026-12, rule 5): no box at start-up.
        self._recovery_info = None  # an autosave.RecoveryInfo while the card waits for Restore or Discard
        self.load_scenario_widget.recovered_card.restore_requested.connect(self._restore_recovery)
        self.load_scenario_widget.recovered_card.discard_requested.connect(self._discard_recovery)

        # One time cursor for every view of a run (UX/UI guidelines).
        self.time_cursor = TimeCursor(self)

        # Above every run view: says when the results shown are from an
        # earlier version of the scenario (docs/ux-audit.md U-20).
        self.stale_results_banner = StaleResultsBanner()
        self.stale_results_banner.rerun_requested.connect(self.on_run)
        # Under it: says when the run shown has a finding that makes its results invalid or partial (HF-01).
        self.run_problems_banner = RunProblemsBanner()
        self.run_problems_banner.problems_requested.connect(self._show_problems_panel)
        self._shown_run_sha256: str | None = None  # the scenario hash of the run the views show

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
        self.calculation_panel.source_requested.connect(self.open_source)
        self.calculation_panel.model_page_requested.connect(self.open_model_page)
        self.calculation_panel.override_requested.connect(self._override_value)  # its Override... (TR-R6-16)
        # The Problems panel, at the bottom (M2b): what does not validate or
        # looks implausible, as a table; Enter or a double-click goes to the field.
        self._error_count: int | None = None  # the errors last counted: None until the first count
        self.problems_widget = ProblemsWidget()
        self.problems_widget.activated.connect(self._on_problem_activated)
        self.problems_widget.counts_changed.connect(self._on_problem_counts)
        self.problems_dock = self._make_dock("Problems", "problemsDock", self.problems_widget,
                                             area=Qt.DockWidgetArea.BottomDockWidgetArea)

        self._manual_dialog = None  # Help > User Manual's window, once opened
        self._model_dialog = None  # the Calculation panel's Open model page: Help's window of a model page
        self._licences_dialog = None  # Help > Third-Party Licences' window, once opened
        self._about_dialog = None  # Help > About's window, once opened
        self._history_window = None  # File > Change History's window, once opened
        self._link_budget_window = None  # Comms › Link budget, the page of Tools › Link budget... (FA-13, C-1)
        self._reproduction = None  # Exports > Reproduce a bundle...: the one going (gui.reproduce_bundle, FA-14)
        self._project_job = None  # File > Export project... or Import project...: the one going (PROJ-04)
        self._project_report = None  # the last import's report window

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
        # A thermal solve's state (thermal coherence review TC-01, S1): seen from any area; hidden until one.
        self.thermal_chip = StatusChip()
        self.thermal_chip.setObjectName("thermalChip")
        self.thermal_chip.setToolTip("The thermal solve going or last done: Thermal › Analysis shows it, "
                                     "with its Solve log")
        self.thermal_chip.hide()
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
        self._show_nothing_open()  # the landing page: Home, with nothing open (_set_scenario_open once built)
        self.resizeDocks([self.side_dock], [INSPECTOR_WIDTH], Qt.Orientation.Horizontal)  # [px] UI-56
        self._inspector_width: int | None = None  # [px] the width _fit_inspector gave it; -1: the user's own
        self.side_dock.visibilityChanged.connect(self._fit_inspector)
        self.resizeDocks([self.problems_dock], [140], Qt.Orientation.Vertical)  # [px] about four rows
        self._hide_default_panels()
        self._default_layout = self.saveState(_LAYOUT_VERSION)
        self._restore_layout(splitters=False)  # the splitters once their screens are built (_restore_splitters)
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
        self.setStatusBar(MessageBar())
        for widget in (self.run_progress, self.run_chip, self.thermal_chip, *self.status_items.widgets):
            self.statusBar().addPermanentWidget(widget)
        self.status_items.set_details(self.status_details_action.isChecked())
        self._refresh_status_chips()
        # A bound method, not a lambda: a lambda holding self on a child's
        # signal keeps the window alive until the interpreter exits, and its
        # web views are then torn down too late (exit segfault, as in #48).
        self.status_items.data_clicked.connect(self._show_data_panel)
        # A fetch from Home's card: the status bar shows the job, then the files read again (audit 2026-12 UX-07).
        self.load_scenario_widget.reference_card.fetch_started.connect(self.status_items.show_fetching)
        self.status_items.problems_clicked.connect(self.show_problems)
        self.top_bar.problems_button.clicked.connect(self.show_problems)
        self.time_cursor_label = QLabel()
        self.time_cursor_label.setToolTip("The shared time cursor. Click a plot or the Timeline to move it; "
                                          "Clear time cursor (Alt+Backspace) clears it.")
        self.time_cursor_label.setVisible(False)
        self.statusBar().addPermanentWidget(self.time_cursor_label)
        self.time_cursor.changed.connect(self._on_time_cursor_changed)

        # A file's message names the file; its path is the bar's tooltip
        # while the message shows (UI audit UI-09, _show_file_message).
        self.statusBar().showMessage("Ready.")

    def finish_building(self) -> None:
        """Build the rest of the window now, if it is still waiting (START-1):
        the areas' screens, their commands and the start-up checks."""
        if self._build_step != "waiting":
            return
        self._build_step = "building"
        for _step in self._rest_steps():
            pass
        self._rest_is_built()

    def _rest_steps(self):
        """What is left of :meth:`_build_rest`, from its start or from where
        :meth:`_build_some_more` left it."""
        if self._rest is None:
            self._rest = self._build_rest(*self._start_up_checks)
        return self._rest

    def _build_some_more(self) -> None:
        """One more step of the rest, then the event loop, then the next
        (decision RESP-6): the window repaints and follows the mouse while
        the rest is built. A click or a key builds what is left first
        (:meth:`_watch_first_paint`), so it always meets a whole window."""
        if self._build_step != "waiting":
            return
        self._build_step = "building"
        if next(self._rest_steps(), _REST_BUILT) is _REST_BUILT:
            self._rest_is_built()
            return
        self._build_step = "waiting"
        QTimer.singleShot(0, self, self._build_some_more)

    def _rest_is_built(self) -> None:
        self._build_step = "built"
        self._rest = None
        self.removeEventFilter(self)
        handle = self.windowHandle()
        if handle is not None:
            handle.removeEventFilter(self)
        stand_in = self.__dict__.pop("_web_surface_stand_in", None)
        if stand_in is not None:
            stand_in.deleteLater()  # the web views hold the window's kind now
        callbacks, self._when_built = self._when_built, []
        for callback in callbacks:
            QTimer.singleShot(0, self, callback)  # queued after the start-up checks, as before START-1

    def when_built(self, callback) -> None:
        """Call ``callback`` once the whole window is built, from the event
        loop (as ``QTimer.singleShot(0, ...)`` did before START-1)."""
        if self._build_step == "built":
            QTimer.singleShot(0, self, callback)
        else:
            self._when_built.append(callback)

    @property
    def fully_built(self) -> bool:
        """Whether the whole window is built (START-1)."""
        return self._build_step == "built"

    def _finish_after_first_paint(self) -> None:
        """Build the rest once the first screen is painted: the window's
        first paint request is handled, then the rest is built from the
        event loop. A window that is never painted (minimised) builds it
        after a second anyway."""
        # The rest holds web views (Results, Compare), whose QQuickWidget needs an OpenGL (or Direct3D,
        # Metal) window. A window made for plain widgets is made again when the first one arrives: the
        # window flickers and loses the keyboard focus. A hidden stand-in of the same kind makes the window
        # right the first time, as when the views were there before it was shown (START-7).
        self._web_surface_stand_in = QQuickWidget(self)
        self._web_surface_stand_in.hide()
        self.installEventFilter(self)
        QTimer.singleShot(_FINISH_BUILD_AFTER_MS, self, self._build_some_more)

    def __getattr__(self, name: str):
        """Only reached for a name the window does not have (yet): while the
        rest of the window waits (START-1), a part of it asked for builds it
        first, so every command, signal and test finds the window whole."""
        if name.startswith("__") or self.__dict__.get("_build_step") != "waiting":
            raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}")
        self.finish_building()
        return object.__getattribute__(self, name)

    def _building_first_screen(self) -> bool:
        """Whether the window builds its first screen now (START-1): the
        views of the other areas do not exist yet, and nothing builds them."""
        return self.__dict__.get("_build_step") == "first screen"

    def _build_rest(self, prompt_startup_fetch: bool, check_autosave_recovery: bool):
        """The areas' screens, their commands and the start-up checks
        (START-1), in steps: a generator that yields where the event loop
        can take a turn (RESP-6)."""
        # the runs kept for comparison, saved in ~/.spacemissionstudio/runs (U-33, decision 5)
        # Read and saved in a worker thread (M5a): the end of a run does not wait for the disk.
        self.run_history = RunHistory(store_root=run_store.default_root(), background=True, parent=self)
        self.run_history.loaded.connect(self._on_runs_loaded)
        self.run_history.saved.connect(self._on_run_saved)
        self.run_history.pruned.connect(self._on_runs_pruned)
        yield

        self.scenario_editor = ScenarioEditorWidget()
        # Through a weak reference: a lambda holding the window would make a
        # cycle (window -> editor -> lambda -> window) that keeps the window
        # and its web views alive until interpreter exit, after Qt WebEngine
        # has shut down -- a segfault on exit, seen in CI's GUI tests.
        window = weakref.ref(self)
        self.scenario_editor.set_base_dir_provider(lambda: window()._scenario_dir() if window() else None)
        yield
        self.scenario_editor.reset_to_default()
        self.scenario_editor.changed.connect(self._mark_dirty)
        self.scenario_editor.changed.connect(self._on_scenario_changed)
        self.scenario_editor.typing_settled.connect(self._refresh_scenario_explainer)
        # Undo and redo (gui.undo_history): one snapshot per settled edit (the history: _build_first_screen).
        self._history_timer = QTimer(self)
        self._history_timer.setSingleShot(True)
        self._history_timer.setInterval(_HISTORY_SETTLE_MS)
        self._history_timer.timeout.connect(self._record_history)
        self.scenario_editor.changed.connect(self._schedule_history)
        self._history.reset(self._editor_state())
        yield

        self.results_widget = ResultsWidget()
        yield
        self.mission_dashboard_widget = MissionDashboardWidget()
        self.mission_output_widget = MissionOutputWidget()
        # A reproduction bundle holds the shown run's Mission Sequence summary too (audit 2026-12 CQ-05).
        self.results_widget.command_summary_of = self.mission_output_widget.summary_of
        self.data_panel_widget = DataPanelWidget(load=False)  # read in a worker below (M9)
        yield
        self.event_timeline_widget = EventTimelineWidget()
        self.event_timeline_widget.set_time_cursor(self.time_cursor)
        self.results_widget.set_time_cursor(self.time_cursor)
        self.mission_dashboard_widget.set_time_cursor(self.time_cursor)
        self.mission_output_widget.set_time_cursor(self.time_cursor)
        self.scenario_explainer_widget = ScenarioExplainerWidget()
        self.scenario_explainer_widget.model_requested.connect(self.open_3d_model_of)
        yield
        self.lifetime_widget = LifetimeWidget()
        self.budget_widget = BudgetWidget()
        self.budget_widget.set_configuration(self.scenario_editor.assumptions_page)  # the margin policy (TR-R4-20)
        self.budget_widget.configuration_edited.connect(self.scenario_editor.reread_configuration)
        yield
        self.design_checks_widget = DesignChecksWidget()  # the 3D model's design checks (model analyses)
        self.thermal_widget = ThermalWidget()  # the thermal analysis of the last run (SRS-F-29)
        yield
        self.plan_widget = PlanWidget()  # the operations plan of the scenario (SRS-F-30)
        self.flight_software_widget = FlightSoftwareWidget()
        self.flight_software_widget.exports_changed.connect(self.scenario_editor.set_fsw_exports)
        yield
        # The Software area (FSW review SW-10): the flight software's projects and this session's SIL runs. It
        # was Exports › Flight Software; Exports › All exports still names where each of its exports is made.
        self.software_workspace = SoftwareWorkspace(self.flight_software_widget)
        self.software_workspace.sil_runs_page.setup_requested.connect(self._prepare_sil_run)
        self.firmware_page = self.software_workspace.firmware_page  # Software › Firmware (slice FIL-09)
        # The scenario file as it is when the page looks (a weak reference: see the editor's provider).
        owner = weakref.ref(self)
        self.firmware_page.set_path_provider(lambda: owner()._current_path if owner() else None)
        self.firmware_page.new_requested.connect(self.on_new_firmware_test)
        self.firmware_page.fly_requested.connect(self._fly_firmware)
        # Setup's and SIL criteria's Apply: the section as edited, one Undo step (decision FE-1).
        self.firmware_page.section_changed.connect(self.scenario_editor.set_firmware)
        self.software_workspace.sil_criteria_page.section_changed.connect(self.scenario_editor.set_firmware)
        self.software_workspace.modules_page.section_changed.connect(self.scenario_editor.set_flight_software)
        yield
        # The Spacecraft model area (workspaces review slice M-2): the 3D model editor as pages. The spacecraft
        # list still owns the editors; Tools › 3D Model... still opens one in a window of its own.
        self.model_workspace = ModelWorkspace()
        self.model_workspace.set_spacecraft_list(self.scenario_editor.spacecraft_list)
        self.model_workspace.editor_page.shown_requested.connect(self._show_model_workspace)
        self.model_workspace.editor_page.add_spacecraft_requested.connect(self._add_spacecraft_from_thermal)
        # Its Overview, Equipment list and Mass budget (slice M-1): the Budgets area's Equipment and Mass pages moved
        # in; their edits go into the scenario as any edit.
        self.model_workspace.budgets_edited.connect(self._on_budgets_edited)
        self.model_workspace.calculation_requested.connect(self.show_calculation)
        yield
        # Exports (M8; the area was "Reports" until audit 2026-12 UX-12): every export in one table.
        self.exports_page = ExportsPage()
        self.exports_page.open_requested.connect(self._on_export_open_requested)
        self.reports_views = TabWidget()
        self.reports_views.setObjectName("reportsViews")
        self.reports_views.addTab(self.exports_page, "All exports")
        yield

        # The workspace (UI overhaul plan §5.1): a navigation rail of areas
        # (gui.shell), the top bar above them, the inspector on the right, Problems below,
        # and the reference data in a dialog opened from the status bar.
        # The Scenario area is the scenario tree with the editor's own
        # nodes; Templates is Home, the analyses are in Run and Exports.
        # In scroll areas: the End of Life form and its results need about
        # 560 px, which kept the window from fitting 720 px (U-03); the
        # budget, launch-delay and altitude tables together outgrow short
        # windows too.
        # Both are pages of the Orbit area (workspaces review slice O-2): Lifetime and disposal, Delta-V and
        # propellant. They were Run › End of Life and Budgets › Propellant (gui.orbit_workspace).
        self.lifetime_scroll = QScrollArea()
        self.lifetime_scroll.setWidgetResizable(True)
        self.lifetime_scroll.setWidget(self.lifetime_widget)
        self.budget_scroll = QScrollArea()
        self.budget_scroll.setWidgetResizable(True)
        self.budget_scroll.setWidget(self.budget_widget)
        design_scroll = QScrollArea()
        design_scroll.setWidgetResizable(True)
        design_scroll.setWidget(self.design_checks_widget)
        self.model_workspace.add_checks_page(design_scroll)  # moved from Run › Design Checks (slice M-1, WK-11)
        # Run › Thermal's tabs fit the window: no scroll area around it (T-41).
        self.thermal_widget.events_changed.connect(self.event_timeline_widget.set_extra_events)
        self.thermal_widget.monte_carlo_saved.connect(self._show_thermal_monte_carlo)
        self.thermal_widget.problems_changed.connect(self._on_plan_problems_changed)
        self.thermal_widget.problems_requested.connect(self.show_problems)
        self.thermal_widget.thermal_model_requested.connect(self.open_thermal_model)  # its empty state (TH-08)
        self.thermal_widget.solve_state_changed.connect(self._on_thermal_solve_state)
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
        yield

        # Results: the run's overview, the plots, the dashboard, the mission
        # output and, when there is something to show, the Monte Carlo statistics.
        self.results_views = TabWidget()
        self.results_views.setObjectName("resultsViews")
        self.results_overview = ResultsOverview()  # M6a: the run's headline figures, its provenance
        self.results_overview.run_requested.connect(self.on_run)
        self.results_views.addTab(self.results_overview, "Overview")
        self.results_views.addTab(self.results_widget, "Plots")
        # The subject workspaces' Results pages show the Plots view too, with their groups only (workspaces
        # review wave 3): the same view moves to the place shown (gui.workspace_kit.share_plots).
        self.plots_share = share_plots(self.results_widget, "Plots", (self.results_views, 1), [], parent=self)
        # The run in 3D, inside the app (the web view is made when first shown).
        self.mission_view_widget = MissionViewWidget()
        targets = self.mission_view_widget.targets  # the map's: seen by the cameras, or added by a click
        targets.watch.events_changed.connect(functools.partial(self.event_timeline_widget.set_extra_events,
                                                               source="targets"))
        targets.panel.add_requested.connect(self._add_map_target)
        targets.panel.edit_requested.connect(self._edit_map_target)
        targets.set_section(self.scenario_editor.operations())
        self.mission_view_widget.set_time_cursor(self.time_cursor)
        self.results_views.addTab(self.mission_view_widget, "3D View")
        yield
        # Results › Sky View (I42-18): added after the 3D View for a run whose spacecraft has a sensor, camera or
        # antenna and an attitude (_set_sky_view_tab), removed otherwise, as Monte Carlo.
        self.sky_view_widget = SkyViewWidget(self)
        self.sky_view_widget.hide()
        self.sky_view_widget.set_time_cursor(self.time_cursor)
        self.sky_view_widget.run_requested.connect(self.on_run)
        yield
        # The thermal result of the run shown colours the spacecraft on the 3D View (T-42).
        self.thermal_widget.analysis_changed.connect(self.mission_view_widget.set_thermal)
        self.thermal_widget.show_in_3d_view.connect(self._show_thermal_in_3d_view)
        self.thermal_widget.set_time_cursor(self.time_cursor)  # the 3D model's time bar (S4)
        self.results_views.addTab(self.mission_dashboard_widget, "Dashboard")
        self.results_views.addTab(self.mission_output_widget, "Output")
        # Added and removed as needed (_update_monte_carlo_tab), never kept
        # as a hidden tab: selecting a hidden tab crashed a CI test run.
        self.monte_carlo_results_widget = MonteCarloResultsWidget(self)
        self.monte_carlo_results_widget.hide()
        # The Requirements tab's empty state opens Scenario › Monte Carlo, where requirements are added
        # (a bound method: a lambda that holds the window would keep a closed window alive).
        self.monte_carlo_results_widget.edit_requirements_requested.connect(self._show_monte_carlo_settings)
        # Run this case (plan A3): the case runs in the run worker and opens like any run.
        self.monte_carlo_results_widget.case_requested.connect(self.on_run_monte_carlo_case)
        # Add cases... (MC-L2): the cases run in a child process, as a batch, and the view shows them.
        self.monte_carlo_results_widget.add_cases_requested.connect(self.on_add_monte_carlo_cases)
        self.monte_carlo_results_widget.case_changed.connect(self._refresh_run_case_command)
        self.monte_carlo_results_widget.problems_changed.connect(self._on_plan_problems_changed)
        yield
        # Results › Sweep, added and removed as Monte Carlo is (gui.main_window_sweep).
        self.sweep_results_widget = main_window_sweep.build_sweep_results(self)
        # Results › Solve, added and removed as Sweep is (gui.main_window_solve).
        self.solve_results_widget = main_window_solve.build_solve_results(self)
        # The subject workspaces' parts of the model analyses (workspaces review wave 3: Attitude › Actuator
        # sizing, ...): each a ModelAnalysesWidget of its own tables, fed the same run (_set_model_analyses_tab).
        # They replace Results › Model Analyses (slice X-1, WK-09).
        self.model_analyses_views: list = []
        # Added after a run with two or more spacecraft, removed otherwise (proximity operations, I42-13).
        self.relative_motion_widget = RelativeMotionWidget(self)
        self.relative_motion_widget.set_time_cursor(self.time_cursor)
        self.relative_motion_widget.hide()
        # Results › Libration Orbit: a libration-point orbit in its rotating frame (FU-LP, decision LP-18).
        self.libration_view_widget = LibrationViewWidget(self)
        self.libration_view_widget.set_time_cursor(self.time_cursor)
        self.libration_view_widget.hide()
        self.ground_link_results = main_window_ground_link.build_results(self)  # in Results after a run with a ground link
        self.cfs_results = main_window_cfs.build_results(self)  # the same after a run with NASA cFS
        yield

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
        yield
        self.log_widget = LogViewWidget()
        # Run > History (M5a): every run kept, and this session's failed runs and batches.
        self.history_view = RunHistoryView()
        self.history_view.run_requested.connect(self.on_run)
        # Run > Pipeline (TR-R2-13): the last run's modules, from its pipeline.json record (decision TR-100).
        self.pipeline_view = PipelineView()
        self.pipeline_view.run_requested.connect(self.on_run)
        self.pipeline_view.model_page_requested.connect(self.open_model_page)  # its module inspector (TR-R2-16)
        self.pipeline_view.override_requested.connect(self._override_value)  # its Override... (TR-R6-15)
        self.pipeline_view.message_override_requested.connect(self._override_message)  # (TR-R6-17)
        self.pipeline_view.module_override_requested.connect(self._override_module)
        # The run views' empty states lead to what fills them (FA-6): Run, the Mission Sequence, a template.
        for view in (self.results_widget, self.mission_view_widget, self.mission_view_widget.ground_map,
                     self.event_timeline_widget, self.compare_widget, self.mission_dashboard_widget,
                     self.thermal_widget):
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
        yield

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
        main_window_ground_link.connect(self)
        main_window_cfs.connect(self)
        self.run_views.addTab(self.run_page, "Run")
        self.run_views.addTab(self.plan_scroll, "Plan")
        self.run_views.addTab(self.pipeline_view, "Pipeline")
        self.run_views.addTab(self.history_view, "History")
        self.run_views.addTab(self.log_widget, "Log")
        yield
        # Thermal (thermal review TH-02): one page in Run, in Results, before Compare, where every other result
        # is, and in the Thermal area's Solve, Results and Studies (review R2, thermal coherence S2). It moves to
        # the place shown (gui.shared_tab). The area also shows the thermal model editor (Model, Cases).
        self.thermal_workspace = ThermalWorkspace()
        yield
        self.thermal_tab = SharedTab(self.thermal_widget, "Thermal",
                                     [(self.run_views, self.run_views.indexOf(self.plan_scroll)),
                                      (self.results_views, self.results_views.indexOf(self.compare_widget)),
                                      (self.thermal_workspace.analysis_holder, 0)],
                                     self.breakouts, "thermal", self)
        self.thermal_workspace.attach_analysis(self.thermal_widget.tabs)
        self.thermal_workspace.analysis_requested.connect(self._move_thermal_to_workspace)
        self.thermal_workspace.models_page.edit_requested.connect(self.open_thermal_model)
        self.thermal_tab.moved.connect(self.thermal_workspace.refresh_tab_bars)
        self._wire_thermal_workspace()  # its strip, its next step, the kept solves (gui.main_window_thermal)
        yield
        # The Attitude area (workspaces review 2026-12, slice A-1): its Overview and the pointing budget, which
        # moved from Budgets › Pointing. On the rail once the screens are built (_fill_areas).
        self.attitude_workspace = AttitudeWorkspace()
        yield
        self.attitude_workspace.budgets_edited.connect(self._on_budgets_edited)
        self.attitude_workspace.calculation_requested.connect(self.show_calculation)
        self.attitude_workspace.attitude_requested.connect(self._open_attitude_control)
        self.attitude_workspace.controller_test_page.section_changed.connect(self.scenario_editor.set_flight_software)
        self.attitude_workspace.controller_test_page.law_requested.connect(self.on_new_control_law)
        owner = weakref.ref(self)
        self.attitude_workspace.controller_test_page.set_path_provider(
            lambda: owner()._current_path if owner() else None)
        yield
        # The pointing budget's errors over the Monte Carlo batch shown (PEB-D, decision PE-43).
        self.monte_carlo_results_widget.batch_shown.connect(self.attitude_workspace.pointing_page.set_batch)
        yield
        self.power_workspace = build_power_area(self)  # its Power budget was Budgets › Power (P-1, X-1)
        self.power_workspace.budgets_edited.connect(self._on_budgets_edited)  # the bus load in the run (B-33)
        yield
        # Views that can open in a window of their own (gui.breakout; 2.12.0, decision "Breakout windows"):
        # the same widget moves, so nothing is built twice. They open docked ("Calm by default").
        # The 2D map sits in the 3D View, beside the globe, and opens in its own window on its own (Q3).
        for view_id, widget, title in (("3d_view", self.mission_view_widget, "3D View"),
                                       ("thermal", self.thermal_widget, "Thermal"),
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
        yield
        # No run is listed until a scenario is open; then its own (U-33, landing page).
        self.results_widget.set_runs(self._listed_runs(), None)
        self._refresh_compare_tab()

        for page in (self.budget_widget, self.lifetime_widget, self.mission_dashboard_widget, self.results_overview,
                     self.event_timeline_widget, self.results_widget, self.thermal_widget):
            page.calculation_requested.connect(self.show_calculation)
        self.monte_carlo_results_widget.calculation_requested.connect(self.show_calculation)
        self.scenario_explainer_widget.calculation_requested.connect(self.show_calculation)
        # The analysis pages of R1b (TR-R1b-07 to TR-R1b-10): their figures open their traces too.
        for page in (self.design_checks_widget, self.lifetime_widget.reentry_section,
                     self.plan_widget):
            page.calculation_requested.connect(self.show_calculation)
        self.overview_item = self.scenario_editor.page_tree.add_page("Overview", self.scenario_explainer_widget,
                                                                     index=0)
        self.scenario_explainer_widget.explained.connect(self._on_explained)
        self.scenario_editor.problems_changed.connect(self._on_problems_changed)
        app = QApplication.instance()
        if app is not None:
            app.focusChanged.connect(self._on_focus_changed)
        self.scenario_editor.changed.connect(self.inspector_widget.refresh)

        # The reference data files, with their downloads, imports and
        # rollbacks: a window of its own the status bar's entry opens.
        self.data_dialog = make_window(QDialog(self))
        self.mission_dashboard_widget.what_if_requested.connect(self.on_link_budget_what_if)
        self.compare_widget.export_changed.connect(self._refresh_comparison_command)
        self.data_dialog.setWindowTitle("Reference data")
        self.data_dialog.resize(1120, 480)  # [px] every column without a sideways scroll on a 1280 x 720 screen (UI-49)
        data_layout = QVBoxLayout(self.data_dialog)
        data_layout.addWidget(self.data_panel_widget)
        self._refresh_scenario_explainer()  # initial paint for the default scenario reset_to_default() just set up
        yield

        self._fill_commands()  # the commands of the views just built
        yield
        yield from self._fill_areas()  # their screens in the areas
        yield
        self._set_scenario_open(False)  # the landing page: Home, with nothing open
        self._restore_splitters()
        self.data_panel_widget.refreshed.connect(self._on_reference_data_read)
        self.data_panel_widget.refreshed.connect(self.scenario_editor.refresh_reference_data)
        self.scenario_editor.download_requested.connect(self._download_reference_data)
        self.data_panel_widget.read_failed.connect(self.status_items.show_data_read_failure)
        self.load_scenario_widget.reference_card.fetched.connect(self.data_panel_widget.refresh_in_background)
        # The files are read in a worker once the window is up (M9: 1.5 s
        # of start-up); the status bar fills in when they are.
        QTimer.singleShot(0, self.data_panel_widget, self.data_panel_widget.read_at_start_up)  # not once closed
        self._on_problems_changed(self.scenario_editor.problem_rows())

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
            # Since the home screen review (2026-12, rule 5) it asks only when something needs it: once the
            # files are read (_on_reference_data_read), if one needs attention or they could not be read.
            self._ask_reference_data = True
            self.data_panel_widget.read_failed.connect(self._ask_reference_data_now)

    def apply_network_policy(self) -> None:
        """After Settings > Network changed: the downloads follow the policy."""
        self.data_panel_widget.apply_network_policy()
        from .. import network

        if network.policy().offline:
            self.load_scenario_widget.reference_card.setVisible(False)

    # -- commands: the action registry (gui.actions) ----------------------------
    # The Pointing page's commands (decision FA-2): id, label, the page's action (an attribute of
    # AttitudeWorkspace.pointing_page), keys, tip.
    _POINTING_COMMANDS = (
        ("budgets.pointing.add_budget", "Add pointing budget", "add_pointing_action", None,
         "Give the spacecraft shown an empty pointing error budget (Attitude › Pointing budget)."),
        ("budgets.pointing.add_requirement", "Add pointing requirement", "add_requirement_action",
         "Ctrl+Shift+E", "Add a requirement to the pointing budget: its index, axis, limit and probability."),
        ("budgets.pointing.remove_requirement", "Remove pointing requirement",
         "remove_requirement_action", None,
         "Remove the requirement picked in Attitude › Pointing budget (Undo brings it back)."),
        ("budgets.pointing.add_contributor", "Add pointing contributor", "add_contributor_action",
         "Ctrl+Shift+T", "Add a source of pointing error to the budget, with its behaviour and spread."),
        ("budgets.pointing.remove_contributor", "Remove pointing contributor",
         "remove_contributor_action", None,
         "Remove the contributor picked in Attitude › Pointing budget (Undo brings it back)."),
        ("budgets.pointing.add_sensors", "Add scenario sensors to pointing budget", "add_sensors_action",
         None, "Add the spacecraft's star trackers, gyroscopes and sun sensors as knowledge contributors, "
               "with their noise and its source."),
        ("budgets.pointing.add_wheel_jitter", "Add wheel jitter to pointing budget", "add_wheel_jitter_action",
         None, "Add the jitter of each reaction wheel's imbalance as a periodic performance contributor, with its "
               "amplitude per axis and its period."))
    # The Spacecraft and Ground stations pages' buttons as commands (decision FA-3): id, label, the button
    # (its path from ScenarioEditorWidget), tip.
    _SCENARIO_BUTTON_COMMANDS = (
        ("scenario.add_spacecraft", "Add spacecraft", "spacecraft_list.add_button",
         "Add a spacecraft built from scratch (Scenario › Spacecraft › Add)."),
        ("scenario.spacecraft_from_template", "New spacecraft from the satellite gallery...",
         "spacecraft_list.choose_satellite_button",
         "Add a spacecraft from a picture gallery of all satellites of the examples and your own: Earth observation, "
         "radar, communications, telescopes, probes, ..."),
        ("scenario.save_satellite", "Save spacecraft to the satellite gallery...",
         "spacecraft_list.save_satellite_button",
         "Save the spacecraft selected in Scenario › Spacecraft with everything on board, to use it in other "
         "scenarios too."),
        ("scenario.generate_constellation", "Generate Walker constellation...",
         "spacecraft_list.generate_constellation_button",
         "Add a Walker delta or star constellation of copies of a spacecraft."),
        ("scenario.generate_phasing_formation", "Generate phasing formation...",
         "spacecraft_list.generate_phasing_formation_button",
         "Add a follower that flies at a set along-track distance behind a chosen spacecraft."),
        ("scenario.generate_roe_formation", "Generate ROE formation...",
         "spacecraft_list.generate_roe_formation_button",
         "Add a follower set by relative orbital elements, for example a passively safe helix."),
        ("scenario.add_ground_station", "Add ground station", "ground_station_list.add_button",
         "Add a ground station and open its page (Scenario › Ground stations › Add)."))
    # The analyses and tools that show a page: id, category, label, the page (a window attribute), area, tip.
    _PAGE_COMMANDS = (
        ("analyses.end_of_life", "Analyses", "&End of Life", "lifetime_widget", "orbit",
         "Lifetime, deorbit and re-entry estimates: Orbit › Lifetime and disposal."),
        ("analyses.budget", "Analyses", "&Budget", "budget_widget", "orbit",
         "Delta-V and propellant budgets: Orbit › Delta-V and propellant."),
        ("analyses.design_checks", "Analyses", "&Design Checks", "design_checks_widget", "model",
         "The 3D model's fields of view, thrusters, mass budget and launcher envelope: Spacecraft model › Design "
         "checks."),
        ("analyses.thermal", "Analyses", "&Thermal", "thermal_widget", "run",
         "Solve the spacecraft's thermal model on the last run: temperatures, heat flows, heaters."),
        ("analyses.plan", "Analyses", "&Plan", "plan_widget", "run",
         "Plan the scenario's operations: activities, passes, resources; fly, verify and export the plan."),
        ("tools.flight_software", "Tools", "&Flight Software", "flight_software_widget", "software",
         "Export the flight software, run SIL: Software › Projects."),
        ("tools.firmware", "Tools", "F&irmware", "firmware_page", "software",
         "Build and test your C firmware against the scenario's devices: Software › Firmware."),
        ("tools.reference_data", "Tools", "&Reference Data...", "data_panel_widget", "settings",
         "The data files, downloads and imports."))
    # The Budgets area's commands that are its views' own actions: id, the text until the view is built, tip.
    # The equipment list's two are the Spacecraft model area's (slice M-1); the ids stay (saved keyboard settings).
    _BUDGETS_COMMANDS = (
        ("budgets.add_item", "Add equipment item",
         "Add an item to the equipment list of the spacecraft shown (Spacecraft model › Equipment list)."),
        ("budgets.remove_item", "Remove equipment item",
         "Remove the item picked from the equipment list (Undo brings it back)."),
        ("budgets.copy_csv", "Copy as CSV",
         "Copy the budget shown (Spacecraft model › Equipment list or Mass budget, Attitude › Pointing budget, "
         "Power › Power budget) as CSV, with the scenario's provenance."))
    # The views that can open in a window of their own (gui.breakout): id and title, in their menu's order.
    _BREAKOUT_VIEWS = (("3d_view", "3D View"), ("thermal", "Thermal"), ("map", "Map"))
    # Results › Plots › Export... › Export all's run exports in File (decision FA-4): id, the view's action.
    _VIEW_ACTION_COMMANDS = (("file.export_bundle", "export_bundle_action"), ("file.export_oem", "export_oem_action"))

    def _build_actions(self) -> None:
        """Every command of the window, in one registry: the command
        palette, the area headers, the top bar, the shortcut list and the
        tooltips all come from it, and so does the menu bar
        (gui.menu_bar). The window owns the actions, so their shortcuts work
        in every area, with the menu bar shown or hidden."""
        self.commands = registry = ActionRegistry(self)
        registry.set_own_keys(preferences.shortcuts())  # Settings › Keyboard
        add = registry.add

        self.new_action = add(
            "file.new", "&New scenario", self.on_new, category="File", area="home",
            shortcut=QKeySequence.StandardKey.New, qicon=toolbar_icon("new"),
            tip="Discards the scenario open (asking to save first if it has unsaved changes) and starts an "
                "empty one.", keywords=("blank", "from scratch"))
        self.open_action = add(
            "file.open", "&Open...", self.on_open, category="File", area="home",
            shortcut=QKeySequence.StandardKey.Open, qicon=toolbar_icon("open"),
            tip="Loads a saved .json scenario, replacing the one open (asking to save first if it has unsaved "
                "changes).")
        self.continue_action = add(
            "file.continue", "&Continue last scenario", self.on_continue, category="File", area="home",
            shortcut="Ctrl+Shift+O", qicon=icon("history", "text.secondary"),
            tip="Opens the scenario you opened or saved last (Home's Continue), asking to save the one open "
                "first if it has unsaved changes.", keywords=("reopen", "last", "resume", "recent"))
        self.save_action = add(
            "file.save", "&Save", self.on_save, category="File", area="global",
            shortcut=QKeySequence.StandardKey.Save, qicon=toolbar_icon("save"),
            tip="Writes the scenario to its file; a scenario never saved asks where, as Save As does.")
        self.save_as_action = add(
            "file.save_as", "Save &as...", self.on_save_as, category="File", area="global",
            shortcut=QKeySequence.StandardKey.SaveAs,
            tip="Saves the scenario to a file you choose; later saves go there. Use it to branch off a variant.")
        self.change_history_action = add(
            "file.change_history", "Change &History...", self.on_change_history, category="File", area="scenario",
            qicon=toolbar_icon("change-history"),
            tip="Every change the saves of this scenario recorded, newest first, with the time, the author and the "
                "reason; filter by spacecraft or field. Read from the history file beside the scenario.",
            keywords=("history", "audit trail", "changes"))
        # The command line's export-script and import-script (TR-R3-05, decisions TR-112 to TR-114).
        add("file.export_script", "Export &script...", self.on_export_script, category="File", area="scenario",
            keywords=("export-script", "python", "script export", "basilisk script", "values block"),
            tip=_SCRIPT_EXPORT_TIP)
        add("file.import_script", "Import script &values...", self.on_import_script, category="File",
            area="scenario", keywords=("import-script", "python", "script values", "values block"),
            tip=_SCRIPT_IMPORT_TIP)
        # The project file (.smsproj) of the command line's project export and import (PROJ-04).
        add("file.export_project", "Export &project...", self.on_export_project, category="File", area="home",
            keywords=("project export", "smsproj", "share", "archive", "send the scenarios"),
            tip="Writes every scenario of a folder, the files they name and their change histories to one "
                ".smsproj file; a check box adds each scenario's last run.")
        add("file.import_project", "&Import project...", self.on_import_project, category="File", area="home",
            keywords=("project import", "smsproj", "unpack", "receive"),
            tip="Reads a .smsproj file into a folder you choose, after it checks every file in it; then it shows "
                "what needs a look. It runs nothing.")
        add("file.open_ephemeris", "Open &ephemeris as run...", self.on_open_ephemeris_as_run, category="File",
            area="home", keywords=("oem", "aem", "ccsds", "telemetry", "external trajectory", "compare with real data"),
            tip="Shows a CCSDS OEM, and an AEM for its attitude, as a run: Results, the 3D view, the map and the "
                "Timeline, without simulating. Its scenario opens unsaved.")
        add("file.quit", "&Quit", self.close, category="File", area="global",
            shortcut=QKeySequence.StandardKey.Quit,
            tip="Closes SpaceMissionStudio, asking to save first if the scenario has unsaved changes.")

        # The platform's Undo keys, but Alt+Backspace (in them on Linux): it is
        # Clear time cursor's, and a key bound twice fires neither.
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
            tip="The settings of the app: appearance, files, runs, plots, layout, shortcuts, reference data and "
                "network.")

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
                 "(Software › Projects)."),
                ("sweep", "run.mode.sweep", "S&weep", None,
                 "Fly the scenario once per point of its sweep (Scenario › Sweep) and show every point's "
                 "outcomes in Results › Sweep."),
                ("solve", "run.mode.solve", "S&olve", None,
                 "Find the values of the scenario's solve section (Scenario › Solve) that meet its goals, and show "
                 "them in Results › Solve."),
                ("debug", "run.mode.debug", "&Debug run (step and inspect)", None,
                 "Run the scenario once, stopped at its start: continue, pause, step or run to a time, an event or "
                 "a command, and look at its messages and states at each stop (Run › Run).")):
            action = add(command_id, label, None, category="Run mode", area="run", qicon=qicon, checkable=True,
                         tip=tip)
            action.setData(mode)
            # The menu's check column shows the mode chosen; an icon there beside
            # one mode of three read as a second mark (visual sweep VS-13).
            action.setIconVisibleInMenu(False)
            self.run_mode_group.addAction(action)
            self.run_mode_menu.addAction(action)
        self.single_run_action = registry.action("run.mode.single")
        self.monte_carlo_action = registry.action("run.mode.monte_carlo")
        self.sil_run_action = registry.action("run.mode.sil")
        self.sweep_run_action = registry.action("run.mode.sweep")
        self.solve_run_action = registry.action("run.mode.solve")
        self.debug_run_action = registry.action("run.mode.debug")
        self.single_run_action.setChecked(True)
        self.run_mode_group.triggered.connect(self._on_run_mode_changed)
        # The debug run's controls (transparency R5): they work while a debug run goes, as their state allows
        # (_refresh_debug_commands). Their buttons are on Run › Run.
        self.debug_actions = []
        for command_id, label, slot, shortcut, tip in (
                ("run.debug.continue", "&Continue", self.on_debug_continue, "F5",
                 "Continue the paused debug run: it runs until a breakpoint, a pause or its end."),
                ("run.debug.pause", "&Pause", self.on_debug_pause, "F6",
                 "Pause the debug run at the end of its next task step."),
                ("run.debug.step", "&Step", self.on_debug_step, "F10",
                 "Run one task step of the paused debug run, then stop again."),
                ("run.debug.run_to", "Run &to", self.on_debug_run_to, None,
                 "Run the paused debug run to the target chosen beside it on Run › Run: a mission time, the next "
                 "event or the next Mission Sequence command.")):
            action = add(command_id, label, slot, category="Run", area="run", shortcut=shortcut, tip=tip,
                         keywords=("debug run", "breakpoint", "step and inspect"))
            action.setData(command_id)
            self.commands.set_available(command_id, _NO_DEBUG_RUN)
            self.debug_actions.append(action)

        # "Abort a running simulation, if needed, without breaking the
        # tool" -- direct user feedback. Only ever enabled while a single
        # (non-Monte-Carlo) run is actually in flight -- see on_run()/
        # _stop_busy() for where it's toggled -- since RunWorker is the
        # only worker with a request_cancel() to call (see its module
        # docstring for the cooperative-cancellation design; Monte Carlo
        # batches have no equivalent hook and are out of scope here).
        self.abort_action = add("run.cancel", "&Cancel run", self.on_abort_run, category="Run", area="run",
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
            "run.check_data", "&Check reference data", self._show_data_panel, category="Run", area="settings",
            qicon=toolbar_icon("check-kernels"),
            tip="Shows every reference data file (SPICE kernels, gravity field, magnetic model, space weather, "
                "Earth orientation) with its source, dates and checksum. No network: downloads start only from "
                "the Download... button of the Reference data window, after asking.")
        self.open_monte_carlo_results_action = add(
            "run.open_monte_carlo", "Open Monte Carlo &results...", self.on_open_monte_carlo_results,
            category="Run", area="run", qicon=toolbar_icon("open-monte-carlo"),
            tip="Show the batch an earlier Monte Carlo run saved in a folder.")
        # The Monte Carlo view's own action (its button and right-click menu); its shortcut is the window's.
        # Its place now, the view's action once the view is built (START-1, _fill_commands).
        registry.reserve(
            "run.monte_carlo_case", "Run this case", None, category="Run", area="results", tip=RUN_CASE_TIP,
            keywords=("Monte Carlo case", "replay", "reproduce a case", "rerun"))
        self.clear_cursor_action = add(
            "run.clear_cursor", "Clear &time cursor", self.time_cursor.clear, category="Run", area="results",
            shortcut="Alt+Backspace", qicon=toolbar_icon("clear-cursor"), tip="Clears the shared time cursor; the views show the end of the run again.")

        # The analyses and tools, by their old menu names too (§5.2).
        self.model_3d_action = add(
            "tools.model_3d", "3D &Model...", self.on_open_3d_model, category="Tools", area="scenario",
            qicon=toolbar_icon("model-3d"),
            tip="Build or edit a spacecraft's 3D model: its look in the 3D views, its mass, center of mass and "
                "inertia, and its drag and solar pressure surfaces.")
        # CCSDS orbit data messages (CCSDS 502.0-B-3), as the command line's ccsds-export and ccsds-validate.
        self.ccsds_export_action = add(
            "tools.ccsds_export", "Export orbits as &CCSDS...", self.on_export_ccsds_orbits, category="Tools",
            area="scenario", keywords=("OPM", "OMM", "orbit file"),
            tip="Write each spacecraft's starting orbit as a CCSDS OPM (an OMM for a TLE spacecraft), for another "
                "flight-dynamics tool.")
        self.budget_report_action = add(
            "file.export_budget_report", "Export bu&dget report...", self.on_export_budget_report, category="File",
            area="scenario", keywords=("mass", "power", "pointing", "link", "PDF", "Markdown", "CSV"),
            tip="Write the mass, power, pointing and link budgets of every spacecraft to one file: PDF, Markdown or "
                "CSV.")
        self.ccsds_check_action = add(
            "tools.ccsds_check", "Check a CCSDS &file...", self.on_check_ccsds_file, category="Tools",
            area="reports", keywords=("OPM", "OMM", "OEM", "validate"),
            tip="Check an OPM, OMM or OEM against CCSDS 502.0-B-3: each issue with its line and clause.")
        for command_id, category, label, _widget, area, tip in self._PAGE_COMMANDS:
            # A bound method, not a lambda holding the window (see the status bar's). The page as its data once
            # it is built (START-1, _fill_commands).
            add(command_id, label, self._on_page_action, category=category, area=area, tip=tip)
        # Software › Firmware's jobs (slice FIL-09, decision FT-5): the page shows, then its button acts.
        for command_id, label, handler, tip in (
                ("software.new_firmware_test", "New firmware test...", self.on_new_firmware_test,
                 "Add a firmware project to the scenario: what it tests, your folder, its entry functions."),
                ("software.build_firmware", "Build firmware", self._on_build_firmware,
                 "Build the firmware project shown on Software › Firmware (Ctrl+B there)."),
                ("software.run_firmware_tests", "Run firmware tests", self._on_run_firmware_tests,
                 "Build the firmware project shown if needed, then run its cases (Ctrl+Shift+B on the page).")):
            add(command_id, label, handler, category="Software", area="software", tip=tip,
                keywords=("firmware in the loop", "FIL", "bench"))
        # The Budgets area's commands: the Equipment page's and the area's own actions. Their
        # shortcuts are the window's; Remove and Copy act on the page shown, else show it.
        # Their places now, the views' actions once the Budgets area is built (START-1, _fill_commands).
        for command_id, text, tip in self._BUDGETS_COMMANDS:
            registry.reserve(command_id, text, self._on_budgets_command, category="Budgets",
                             area="model", tip=tip,
                             keywords=("equipment list", "power budget", "mass budget"))
        # The Pointing page's commands (decision FA-2): window actions that show the page first (it is filled
        # from the scenario when shown), then do the page's own action. The page's buttons show the keys too.
        for command_id, label, _page_action, keys, tip in self._POINTING_COMMANDS:
            # The page's action (its icon and data) once the Attitude area is built (START-1, _fill_commands).
            add(command_id, label, self._on_pointing_command, category="Attitude", area="attitude", shortcut=keys,
                tip=tip, keywords=("pointing error budget", "pointing budget"))
        # The Spacecraft and Ground stations pages' buttons as commands (decision FA-3): the page shows,
        # then its button is clicked, so the command does what the button does, with its rules.
        for command_id, label, _button, tip in self._SCENARIO_BUTTON_COMMANDS:
            # The button as its data once the Scenario area is built (START-1, _fill_commands).
            add(command_id, label, self._on_scenario_button_command, category="Scenario", area="scenario", tip=tip,
                keywords=("spacecraft", "constellation", "formation", "ground station"))
        # Scenario › Operations (decision FA-21): the section, and a record of its lists, each shown on its page.
        for command_id, label, page, tip in (
                ("scenario.add_operations", "Add operations section", "",
                 "Add an operations section, the input of Run › Plan, and open Scenario › Operations."),
                ("scenario.add_activity_type", "Add activity type", "activity_types",
                 "Add an activity type of the operations section and open its form."),
                ("scenario.add_target", "Add target", "targets",
                 "Add a target to image to the operations section and open its form."),
                ("scenario.add_request", "Add request", "requests",
                 "Add a request (a calibration, a maneuver, ...) to the operations section and open its form."),
                ("scenario.add_what_if", "Add what-if event", "what_if",
                 "Add a what-if event (a lost pass, an outage, ...) that Replan applies, and open its form.")):
            add(command_id, label, self._on_operations_command, category="Scenario", area="scenario", tip=tip,
                keywords=("operations", "plan", "activity", "target", "request", "what-if")).setData(page)
        # Results › Plots › Export... › Export all's run exports, also in File (decision FA-4): window actions that do the
        # view's own actions, on whenever the view's Export all is.
        for command_id, label, tip in (
                ("file.export_bundle", "Export reproduction bundle...",
                 "The run shown as a folder that 'spacemissionstudio reproduce' runs again and compares: every "
                 "series as CSV, the provenance, the scenario as run and copies of the files it refers to."),
                ("file.export_oem", "Export ephemeris as CCSDS OEM...",
                 "Each spacecraft's recorded states in the run shown as a CCSDS OEM, for another flight-dynamics "
                 "tool.")):
            # The view's action as its data once Results is built (START-1, _fill_commands).
            add(command_id, label, self._on_view_action_command, category="File", area="results", tip=tip,
                keywords=("export", "run --bundle", "run --oem"))
            self.commands.set_available(command_id, _NO_RUN_SHOWN)
        # The command line's compare --out, reproduce, link-budget and spaceweather-resolve in the app (FA-11 to
        # FA-14). None is frequent enough for keys of its own.
        add("file.export_comparison", "Export run comparison...", self.on_export_comparison, category="File",
            area="results", keywords=("compare --out", "comparison JSON", "export"),
            tip="The comparison of the two runs ticked in Results › Compare as JSON, as 'spacemissionstudio compare "
                "--out' writes it: the scenario differences, the figures, the events and both provenances.")
        self.reproduce_bundle_action = add(
            "file.reproduce_bundle", "Reproduce a bundle...", self.on_reproduce_bundle, category="File",
            area="reports", qicon=icon("repeat"), keywords=("reproduce", "reproduction bundle", "run again"),
            tip="Run a reproduction bundle again and compare every series with the bundle's, as "
                "'spacemissionstudio reproduce' does; then the two runs side by side in Results › Compare.")
        add("tools.link_budget", "Link budget at a geometry...", self.on_link_budget, category="Tools",
            area="comms", keywords=("link-budget", "what if", "link margin", "slant range", "downlink"),
            tip="Comms › Link budget: the downlink's budget at a range, elevation and pointing error you choose, "
                "as 'spacemissionstudio link-budget' gives it, with Show calculation.")
        add("tools.space_weather_file", "Space-weather file of the run", self.on_space_weather_file,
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
            tip="What the scenario does: Scenario › Overview.")  # its page as data: _fill_commands
        add("view.calculation", "&Trace", None, category="View", area="global",
            action=self.calculation_dock.toggleViewAction(),
            keywords=("how computed", "calculation", "why", "equation", "source", "provenance"),
            tip="Show or hide the Trace panel: how a computed number was reached.").triggered.connect(
                self._on_dock_toggled)
        add("view.how_computed", "How was this &computed?", self.explain_focused, category="View", area="global",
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
        for view_id, title in self._BREAKOUT_VIEWS:
            add(f"view.window.{view_id}", self._breakout_text(view_id), self._on_window_command, category="Own Windows",
                area="global", keywords=("separate window", "detach", "dock", title),
                tip=f"{title} in a window of its own, beside the main window, or back in the main window. "
                    f"{BREAKOUT_SHORTCUT} does it for the view shown.").setData(view_id)
        # Results › 3D View: the globe, the 2D map or both (G, M and B in the view; its segmented control).
        for key, label, keys in MAP_LAYOUTS:
            add(f"view.3d_view.{key}", {"globe": "Show globe", "map": "Show map", "both": "Show globe and map"}[key],
                self._on_3d_layout_command, category="3D View", area="results",
                keywords=("ground track", "2D map", "globe", label.lower()),
                tip={"globe": "Results › 3D View shows the globe only.",
                     "map": "Results › 3D View shows the 2D map of the ground tracks only.",
                     "both": "Results › 3D View shows the globe and the 2D map side by side."}[key]
                    + f" Key in the 3D View: {keys}.").setData(key)
        self.menu_bar_action = add(
            "view.menu_bar", "&Menu bar", self._on_menu_bar_toggled, category="View", area="global",
            checkable=True, checked=True, keywords=("menus", "File Edit View"),
            tip="Show or hide the menu bar (File, Edit, View, Go, Run, Tools, Help). Hidden, every command "
                "keeps its shortcut and stays in the command palette (Ctrl+K).")
        self.status_details_action = add(
            "view.status_details", "Status bar: all details", self._on_status_details_toggled, category="View",
            area="global", checkable=True, keywords=("Basilisk version", "reference data", "Earth orientation"),
            tip="Show every status-bar entry (the Basilisk version, reference data, Earth orientation), or only "
                "those that need attention. The frames always show.")
        self.reset_layout_action = add("view.reset_layout", "&Reset layout", self.reset_layout, category="View",
                                       area="settings", tip="Put the panels back where they start.")
        self.rail_collapse_action = add(
            "view.rail_icons", "Navigation: icons only", self._on_rail_icons_toggled, category="View",
            area="global", checkable=True, tip="Show the navigation rail's areas as icons only, or with names.")
        # The theme: a choice applies at once, to every open view (gui/theme/).
        self.theme_group = QActionGroup(self)
        self.theme_actions = {}
        chosen = theme_setting()
        tips = {"system": "Follow the system's light or dark setting.", "light": "The light theme.",
                "dark": "The dark theme.",
                "dim": "A calm low-light theme for long sessions: grey surfaces and softer text."}
        for value, label in (("system", "&System"), ("light", "&Light"), ("dark", "&Dark"), ("dim", "D&im")):
            action = add(f"view.theme.{value}", f"Theme: {label}", None, category="View", area="settings",
                         checkable=True, checked=value == chosen, tip=tips[value])
            action.setData(value)
            action.triggered.connect(self._on_theme_chosen)
            self.theme_group.addAction(action)
            self.theme_actions[value] = action
        # The Results time cursor from the keyboard: the views' own actions,
        # whose shortcuts work while Results has the focus.
        # Their places now, the view's actions once Results is built (START-1, _fill_commands).
        for text, _keys, _method, _amount in ResultsWidget._CURSOR_KEYS:
            registry.reserve(self._cursor_command(text), text, None, category="Time Cursor", area="results",
                             on_window=False)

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
        add("help.pdf_documents", "&PDF documents", self.on_pdf_documents, category="Help", area="help",
            keywords=("PDF", "print", "manual", "ECSS", "documents folder"),
            tip="Opens the folder of the PDF editions the installer put on this computer: the User Manual, the "
                "guides and the ECSS documents.")
        self._refresh_pdf_documents()
        # The folder a template's own files come from (template recreatability TR-03): template 43's mesh.
        add("help.template_files", "&Template files", self.on_template_files, category="Help", area="help",
            keywords=("templates folder", "sample files", "mesh", "obj", "examples"),
            tip="Opens the folder of the built-in templates and the sample files they use (the camera mesh of "
                "template 43), to import a file into your own scenario or to copy a template.")
        self.shortcuts_action = add("help.shortcuts", "&Keyboard shortcuts", self.on_keyboard_shortcuts,
                                    category="Help", area="settings", shortcut="Ctrl+/",
                                    tip="Lists the keyboard shortcuts (Settings › Keyboard).")
        self.palette_action = add("help.palette", "&Command palette...", self.on_command_palette, category="Help",
                                  area="global", shortcut="Ctrl+K",
                                  tip="Find any command, area, page or object by typing part of its name.")
        self.about_action = add("help.about", "&About SpaceMissionStudio", self.on_about, category="Help",
                                area="settings", tip="Shows the installed version and licensing information.")
        self.disclaimer_action = add("help.disclaimer", "&Disclaimer and sources...", self.on_disclaimer,
                                     category="Help", area="help",
                                     keywords=("warranty", "affiliation", "trademark", "credits", "references",
                                               "books", "papers", "data"),
                                     tip="What the results are not for, and where the engine, the data and the "
                                         "methods come from (two help pages).")
        self.licences_action = add("help.licences", "Third-party &licences...", self.on_licences, category="Help",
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
    # The rail's areas, their order, icons, names, shortcuts and palette words: gui.shell.RAIL_AREAS
    # (workspaces review 2026-12, slice W0-2).

    def _build_areas(self) -> None:
        """The rail's areas, each hosting its screens unchanged (decision of
        M2a), with the area's commands in its header and its Go command
        (``RAIL_AREAS``: Ctrl+1 to Ctrl+9, the workspaces Ctrl+Shift+1 to
        Ctrl+Shift+5). Home's screen now, the others' once they are built
        (START-1, _fill_areas). A workspace that comes later
        (``RailSlot.later``) is added by :meth:`add_workspace_area`."""
        for slot in RAIL_AREAS:
            if not slot.later:
                self._register_area(slot)
        # While no scenario is open, the work areas say so, with the actions that open one.
        self.no_scenario_states = {}
        for area_id in self._scenario_areas():
            self._add_no_scenario_state(area_id)
        self.shell.register("settings", "settings", "Settings", None, len(RAIL_AREAS), bottom=True,
                            content_later=True)
        self.shell.register("help", "circle-help", "Help", None, len(RAIL_AREAS) + 1, bottom=True,
                            action=self.manual_action, keys="F1")
        self.shell.rail.collapsed_changed.connect(self.rail_collapse_action.setChecked)
        # The menu bar: the same commands, by menu (gui.menu_bar).
        self.menus = build_menu_bar(self.menuBar(), self.commands, self._on_recent_menu)
        # Home's Learn (home screen review 2026-12, rule 3): the help commands, folded at the Start column's foot.
        self.load_scenario_widget.set_learn_actions(
            [self.commands.action(command_id) for command_id in ("help.manual", "help.how_computes",
                                                                  "help.shortcuts", "help.palette")])
        self.load_scenario_widget.set_settings_action(self.commands.action("edit.settings"))
        self.shell.show_area("home")  # a new user's first move is picking a template or a file
        self._refresh_breadcrumbs()

    def _register_area(self, slot) -> None:
        """``slot``'s area on the rail (its screen later) and its Go command."""
        home = slot.id == "home"  # its screen now: the window shows Home first (START-1)
        self.shell.register(slot.id, slot.icon, slot.label, self.load_scenario_widget if home else None,
                            rail_order(slot.id), keys=slot.keys, content_later=not home, title=slot.title)
        action = self.commands.add(f"go.{slot.id}", f"Go to {slot.name}", None, category="Go", area=slot.id,
                                   shortcut=slot.keys, tip=f"Show the {slot.name} area.", keywords=slot.keywords)
        action.setData(slot.id)
        action.triggered.connect(self._on_go_to_area)

    def _add_no_scenario_state(self, area_id: str) -> None:
        """While no scenario is open, the area says so, with the actions that open one."""
        state = NoScenarioState(self.shell.areas[area_id].name)
        state.new_requested.connect(self.on_new)
        state.open_requested.connect(self.on_open)
        state.home_requested.connect(self._go_home)
        self.shell.page(area_id).set_empty_state(state)
        self.no_scenario_states[area_id] = state

    def add_workspace_area(self, area_id: str, content: QWidget) -> AreaPage:
        """Put a subject workspace on the rail in its place of
        ``RAIL_AREAS`` (one whose slot is ``later``: workspaces review
        2026-12, wave 2), with ``content`` as its screen: its rail button,
        its Go command in the Go menu and the palette, and the empty state
        while no scenario is open. Call it once the window's screens are
        built (in or after :meth:`_fill_areas`). Returns the area's page,
        for its header commands."""
        slot = rail_slot(area_id)
        if not slot.later:
            raise ValueError(f"area {area_id!r} is on the rail from the start")
        self._register_area(slot)
        place_command(self.menus, self.commands, f"go.{area_id}")
        page = self.shell.page(area_id)
        page.set_content(content)
        self._add_no_scenario_state(area_id)
        page.show_empty(not self._scenario_open)
        return page

    def _scenario_areas(self) -> list[str]:
        """The areas that work on an open scenario: ``_SCENARIO_AREAS`` and
        the subject workspaces on the rail now."""
        return [*self._SCENARIO_AREAS,
                *(slot.id for slot in RAIL_AREAS if slot.later and slot.id in self.shell.areas)]

    def _fill_areas(self):
        """The areas' screens, their header commands and their signals,
        once the screens are built (START-1); in steps, as
        :meth:`_build_rest`."""
        contents = {"scenario": self.scenario_editor, "run": self.run_views,
                    "results": self.results_views,
                    "timeline": self.event_timeline_widget, "reports": self.reports_views,
                    "thermal": self.thermal_workspace, "software": self.software_workspace}
        for area_id, content in contents.items():
            self.shell.page(area_id).set_content(content)
            yield
        self.settings_page = SettingsPage(self.commands)
        self.shell.page("settings").set_content(self.settings_page)
        yield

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
        self.run_page.set_debug_actions(self.debug_actions)  # the debug run's controls, on its page (R5-14)
        self.run_page.live_plot_check.setChecked(self.live_plot_action.isChecked())
        self.run_page.live_plot_check.toggled.connect(self.live_plot_action.setChecked)
        self.live_plot_action.toggled.connect(self.run_page.live_plot_check.setChecked)
        connect_while_alive(self.run_views.currentChanged, self._refresh_run_page)
        self.shell.area_changed.connect(self._refresh_run_page)
        for area_id in ("results", "timeline"):
            self.shell.page(area_id).add_command(self.clear_cursor_action)
        # Exports: Reproduce a bundle... (FA-14), the command line's reproduce.
        self.shell.page("reports").add_command(self.reproduce_bundle_action)

        self.shell.area_changed.connect(self._on_area_changed)
        self.shell.area_changed.connect(self._on_thermal_area_left)  # the thermal editor back in its form
        self.run_action.changed.connect(self._thermal_strip_later)  # Run on or off: the strip's Run and solve
        # View > Own Windows > Open in own window follows the view shown.
        self.shell.area_changed.connect(self._refresh_breakout_commands)
        for tabs in (self.results_views, self.run_views):
            connect_while_alive(tabs.currentChanged, self._refresh_breakout_commands)
        # Compare, refreshed when shown (M5a): its tab, or the Results area, chosen.
        self.shell.area_changed.connect(self._refresh_compare_if_shown)
        connect_while_alive(self.results_views.currentChanged, self._refresh_compare_if_shown)
        self.scenario_editor.page_tree.tree.currentItemChanged.connect(self._refresh_breadcrumbs)
        self.scenario_editor.page_tree.title_changed.connect(self._refresh_breadcrumbs)
        self.scenario_editor.mode_changed.connect(self._refresh_breadcrumbs)
        for tabs in (self.results_views, self.run_views, self.reports_views):
            connect_while_alive(tabs.currentChanged, self._refresh_breadcrumbs)
        for workspace in (self.thermal_workspace, self.software_workspace, self.model_workspace):
            workspace.tree.currentItemChanged.connect(self._refresh_breadcrumbs)
        # The thermal page's own tab bar: hidden in the Thermal area (the list names its tabs), shown elsewhere.
        self.breakouts.changed.connect(self.thermal_workspace.refresh_tab_bars)
        self.load_scenario_widget.learn_hidden.connect(self.settings_page.refresh_home_choices)
        self.settings_page.learn_shown_changed.connect(self.load_scenario_widget.show_learn)
        self.settings_page.preference_changed.connect(self._on_preference_changed)
        yield
        # The Spacecraft model area (workspaces review slice M-2): the 3D model editor's pages.
        self.add_workspace_area("model", self.model_workspace)
        yield
        self.shell.area_changed.connect(self.model_workspace.refresh_if_stale)  # its pages filled when shown (M-1)
        # Its Mass and drag section (M-3) and Results (M-4): the exposure and brightness tables.
        self.model_workspace.borrower.set_form_provider(self.scenario_editor.section_form)
        self.shell.area_changed.connect(self.model_workspace.borrower.on_area_changed)
        self.model_workspace.add_spacecraft_requested.connect(self._add_spacecraft_from_thermal)
        self.model_analyses_views.append(self.model_workspace.results_view)
        self.model_workspace.results_view.calculation_requested.connect(self.show_calculation)
        yield
        self.add_workspace_area("attitude", self.attitude_workspace)  # slice A-1
        yield
        install_attitude_wave3(self)  # its borrowed sections, Actuator sizing and Results (A-2 to A-4)
        self.attitude_workspace.tree.currentItemChanged.connect(self._refresh_breadcrumbs)
        self.shell.area_changed.connect(self.attitude_workspace.refresh_if_stale)  # filled when shown
        yield
        add_power_area(self)  # the Power area on the rail (workspaces review P-1)
        self._refresh_breadcrumbs()
        self._on_run_mode_changed()  # the Run area's mode button has its text too
        yield
        install_orbit_area(self)  # the Orbit area (workspaces review O-1): Ctrl+Shift+2
        yield
        from .main_window_comms import add_comms_area  # the Comms area (workspaces review 2026-12, slice C-1)

        add_comms_area(self)

    def _show_model_workspace(self) -> None:
        """An editor of the Spacecraft model area was asked to show (Tools ›
        3D Model..., a Problems entry): the area, at Parts."""
        self.shell.show_area("model")
        self.model_workspace.show_parts()

    def _fill_commands(self) -> None:
        """The commands that are views' own actions, or that act on a view,
        once the views are built (START-1): each in the place
        :meth:`_build_actions` kept for it."""
        registry = self.commands
        # The Monte Carlo view's own action (its button and right-click menu); its shortcut is the window's.
        self.run_case_action = registry.adopt("run.monte_carlo_case", self.monte_carlo_results_widget.run_case_action)
        for command_id, _category, _label, widget, _area, _tip in self._PAGE_COMMANDS:
            registry.action(command_id).setData(getattr(self, widget))
        # The Budgets area's commands: the Equipment page's and the area's own actions. Their
        # shortcuts are the window's; Remove and Copy act on the page shown, else show it.
        equipment = self.model_workspace.equipment_page
        for (command_id, _text, _tip), action in zip(self._BUDGETS_COMMANDS, (
                equipment.add_item_action, equipment.remove_item_action, self.power_workspace.copy_action)):
            registry.adopt(command_id, action, text=action.text())
        # The Pointing page's commands (decision FA-2): window actions that show the page first (it is filled
        # from the scenario when shown), then do the page's own action. The page's buttons show the keys too.
        pointing = self.attitude_workspace.pointing_page
        for command_id, _label, name, keys, _tip in self._POINTING_COMMANDS:
            page_action = getattr(pointing, name)
            action = registry.action(command_id)
            action.setIcon(page_action.icon())
            action.setData(page_action)
            if keys:
                page_action.setToolTip(f"{page_action.text()} ({keys})")
        # The Spacecraft and Ground stations pages' buttons (decision FA-3): the command clicks the button.
        for command_id, _label, path, _tip in self._SCENARIO_BUTTON_COMMANDS:
            button = self.scenario_editor
            for name in path.split("."):
                button = getattr(button, name)
            registry.action(command_id).setData(button)
        self.scenario_editor.operations_presence_changed.connect(self._refresh_operations_commands)
        # Results › Plots › Export... › Export all's run exports, also in File (decision FA-4): window actions
        # that do the view's own actions, on whenever the view's Export all is.
        for command_id, name in self._VIEW_ACTION_COMMANDS:
            registry.action(command_id).setData(getattr(self.results_widget, name))
        self.results_widget.run_exports_changed.connect(self._refresh_run_export_commands)
        registry.action("view.explain").setData(self.scenario_explainer_widget)
        # The Results time cursor from the keyboard: the views' own actions,
        # whose shortcuts work while Results has the focus.
        for action in self.results_widget.cursor_actions:
            registry.adopt(self._cursor_command(action.text()), action, text=action.text(), tip=action.toolTip())

    @staticmethod
    def _cursor_command(text: str) -> str:
        """The id of a time cursor command, from its text ("Next sample")."""
        return f"cursor.{text.lower().replace(' ', '_')}"

    def _show_nothing_open(self) -> None:
        """The first screen's "nothing open" state (START-1): what
        :meth:`_set_scenario_open` shows, for the parts already built. The
        whole switch runs once the rest of the window is built."""
        for area_id in self._scenario_areas():
            self.shell.page(area_id).show_empty(True)
        for command_id in (*self._SCENARIO_COMMANDS, *self._OPERATIONS_COMMANDS, "edit.undo", "edit.redo"):
            self.commands.set_available(command_id, _NO_SCENARIO_OPEN)
        self._refresh_clear_cursor()
        self.run_mode_button.setEnabled(False)  # as _set_running leaves it with nothing open
        self.load_scenario_widget.set_primary(True)
        self._update_window_title()

    # The areas that work on an open scenario: an empty state while none is.
    # The subject workspaces that join later (RailSlot.later) work on an open scenario too (_scenario_areas).
    _SCENARIO_AREAS = ("scenario", "run", "results", "timeline", "reports", "thermal", "software")
    # The commands that need an open scenario: disabled while none is (Settings, Help, New and Open stay).
    # Run and Clear time cursor have their own rules too (_refresh_run_command, _refresh_clear_cursor).
    _SCENARIO_COMMANDS = ("file.save", "file.save_as", "file.change_history", "file.export_script",
                          "file.import_script", "run.run", "run.mode.single",
                          "run.mode.monte_carlo", "run.mode.sweep", "run.mode.solve", "run.mode.sil", "run.mode.debug",
                          "run.live_plot",
                          "run.open_monte_carlo",
                          "tools.model_3d", "tools.ccsds_export", "file.export_budget_report",
                          "analyses.end_of_life", "analyses.budget", "analyses.design_checks",
                          "tools.flight_software", "view.explain", "budgets.add_item", "budgets.remove_item",
                          "budgets.copy_csv", "view.window.3d_view", "view.window.thermal",
                          "view.window.map", "view.3d_view.globe", "view.3d_view.map", "view.3d_view.both",
                          "budgets.pointing.add_budget", "budgets.pointing.add_requirement",
                          "budgets.pointing.remove_requirement", "budgets.pointing.add_contributor",
                          "budgets.pointing.remove_contributor", "budgets.pointing.add_sensors",
                          "scenario.add_spacecraft", "scenario.spacecraft_from_template", "scenario.save_satellite",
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
        for area_id in self._scenario_areas():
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
        return any(worker is not None and worker.isRunning()
                   for worker in (self._run_worker, self._mc_worker, self._sweep_worker, self._solve_worker))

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
        parts = [self.shell.areas[area_id].name]
        if not self._scenario_open and area_id in self._scenario_areas():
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
        elif isinstance(self.shell.page(area_id).content, Workspace):  # Thermal, Software, the subject workspaces
            parts += self.shell.page(area_id).content.current_path()
        elif area_id in ("results", "run", "reports"):
            tabs = {"results": self.results_views, "run": self.run_views, "reports": self.reports_views}[area_id]
            parts.append(tabs.tabText(tabs.currentIndex()).replace("&", ""))
        self.top_bar.set_breadcrumbs(parts)

    def _show_data_panel(self) -> None:
        self.data_panel_widget.refresh_in_background()  # the dialog shows at once, the table follows
        self.show_view(self.data_panel_widget)

    def _download_reference_data(self, key: str) -> None:
        """A page asked for a download (decision EPH-3): Reference data shows
        and asks first, naming the source, the files and the size."""
        self._show_data_panel()
        self.data_panel_widget.download(key)

    def _on_reference_data_read(self) -> None:
        """The reference data panel read the files: the status bar's summary, from the same list."""
        panel = self.data_panel_widget
        version = None if panel.basilisk_version is NOT_READ else panel.basilisk_version
        self.status_items.refresh(panel.files, version)
        if getattr(self, "_ask_reference_data", False):
            from ..engine import reference_data

            if any(reference_data.needs_attention(item) for item in panel.files):
                self._ask_reference_data_now()
            self._ask_reference_data = False
        prepare_labels(self)  # start-up has settled: the messages' titles, a section per turn (once per process)

    def _ask_reference_data_now(self, *_args) -> None:
        """The start-up question on Home (once per start): a file a run needs is missing or out of date."""
        self._ask_reference_data = False
        self.load_scenario_widget.reference_card.ask()

    def on_continue(self) -> None:
        """File › Continue (Ctrl+Shift+O, Enter on Home): open the scenario
        opened or saved last (home screen review 2026-12, rule 1)."""
        from . import recent_files

        last = recent_files.last()
        if last is None:
            self.statusBar().showMessage("No recent scenario to continue: open one or start from a template.")
            return
        self._on_load_scenario_path_chosen(last)

    def start_up(self, scenario: Path | None = None) -> None:
        """What the window opens once shown: ``scenario`` (the command
        line's file), else, when Settings › Layout › At start says so and
        no recovered work waits, the last scenario; else it stays on Home."""
        from . import home_settings, recent_files

        if scenario is not None:
            self.open_path(Path(scenario))
            return
        if home_settings.at_start() != home_settings.START_LAST or self._recovery_info is not None:
            return
        last = recent_files.last()
        if last is not None:
            self.open_path(last)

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
        """How was this computed? (Ctrl+Shift+I): the trace of the focused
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
                                             f"{ref.name}{folder} holds them with its seeds. Run this case "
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
        field of a spacecraft's budgets opens its budget page (show_budgets). The status
        bar names a field without a widget of its own."""
        editor = self.scenario_editor
        spacecraft = [c.name for c in editor.spacecraft_list.to_list()]
        stations = [g.name for g in editor.ground_station_list.to_list()]
        location = locate_field(path, spacecraft, stations, self._trace_spacecraft(spacecraft))
        if location.area == SPACECRAFT and _in_budgets(location.path):
            self.show_budgets(location.name, location.path)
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

    def on_disclaimer(self) -> bool:
        """Help › Disclaimer and Sources (CRD-6): the disclaimer in a Help
        window; its first lines link to the page of the sources."""
        from .help_dialog import DISCLAIMER_DOCS

        shown = self.open_model_page(DISCLAIMER_DOCS)
        if shown:
            self._model_dialog.setWindowTitle("Disclaimer and sources")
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
        self._model_dialog.setWindowTitle("How-to" if path.parent.name == "user-manual" else f"Model page: {path.stem}")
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
    _BREAKOUT_TIP = ("Open the view shown (Results › 3D View or the thermal page) in a window of its own, "
                     "or bring it back to the main window. Closing its window brings it back too. The 3D View's "
                     "2D map has its own command.")
    # The area whose commands a view's window carries besides the global ones (Ctrl+K, Ctrl+S, Ctrl+R, ...).
    _BREAKOUT_AREAS = {"3d_view": "results", "thermal": "run", "map": "results"}

    #: The views of a run that can open in their own window, each with its own pair of banners there (HF-05).
    _RUN_VIEW_WINDOWS = ("3d_view", "map", "thermal")

    def _on_guide_navigate(self, target: str) -> None:
        """The Scenario page's guide pointing at a page this window owns:
        the templates (Home) or the first analysis (Orbit › Lifetime and disposal)."""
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
        if widget is self.results_widget and hasattr(self, "plots_share"):
            self.plots_share.move_to(self.results_views)  # Results › Plots, not a workspace's Results page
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
            elif isinstance(widget, Workspace):  # the Thermal and Software areas: the page picked in the list
                widget = widget.current_page()
            else:
                break
        return widget.widget() if isinstance(widget, QScrollArea) else widget

    def _show_tree_item(self, item) -> None:
        """The scenario tree's node ``item``: its page, then the node (a
        section of the page, too)."""
        tree = self.scenario_editor.page_tree
        self.show_view(tree.page_of(item))
        tree.tree.setCurrentItem(item)

    def _show_workspace_item(self, workspace, item) -> None:
        """A workspace list's node ``item``: its area, then the node."""
        self.show_view(workspace)
        workspace.tree.setCurrentItem(item)

    def on_new_firmware_test(self) -> bool:
        """New Firmware Test... (slice FIL-10): the wizard on the scenario as
        edited; Create puts the new project into the scenario (Undo takes
        it back) and shows it on Software › Firmware."""
        from .firmware_wizard import FirmwareWizard

        self.finish_building()
        self._show_page(self.firmware_page)
        return self._run_firmware_wizard(
            FirmwareWizard(self.scenario_editor.draft_scenario(), self._current_path, self)) is not None

    def _run_firmware_wizard(self, wizard):
        """The wizard's new project once it is in the scenario, else None."""
        accepted = self.exec_firmware_wizard(wizard)
        wizard.wait()
        wizard.deleteLater()  # once this click is done (decision FAST-8)
        if not accepted or wizard.section is None:
            return None
        self.scenario_editor.set_firmware(wizard.section)
        self.firmware_page.show_project_id(wizard.project.id)
        return wizard.project

    def on_new_control_law(self, spacecraft: str) -> None:
        """Control law in C... (Attitude › Controller test, decision CTL-10):
        the wizard on the spacecraft's control law; the new project is then
        ticked for the next test."""
        from ..schema.firmware import CONTROL_LAW
        from .firmware_wizard import FirmwareWizard

        project = self._run_firmware_wizard(FirmwareWizard(self.scenario_editor.draft_scenario(), self._current_path,
                                                           self, (spacecraft, CONTROL_LAW)))
        if project is not None:
            self.attitude_workspace.controller_test_page.tick_program(project.id)

    def exec_firmware_wizard(self, wizard) -> bool:
        """Runs the wizard (a test replaces this)."""
        return wizard.exec() == wizard.DialogCode.Accepted

    def _on_build_firmware(self) -> None:
        self.finish_building()
        self._show_page(self.firmware_page)
        self.firmware_page.build_button.click()

    def _on_run_firmware_tests(self) -> None:
        self.finish_building()
        self._show_page(self.firmware_page)
        self.firmware_page.run_button.click()

    def _on_page_action(self) -> None:
        self.finish_building()  # the page is the action's data once built (START-1)
        self._show_page(self.sender().data())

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
            self.show_budgets(location.name, location.path)  # the section's place is the Budgets area (B-15, PR B)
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

    def show_budgets(self, spacecraft: str = "", path: str = "") -> None:
        """Spacecraft model › Equipment list (it was Budgets › Equipment,
        slice M-1), of the spacecraft named ``spacecraft`` when given;
        Attitude › Pointing budget for a field ``path`` of its pointing
        budget (slice A-1)."""
        if path == "budgets.pointing" or path.startswith(("budgets.pointing.", "budgets.pointing[")):
            self.shell.show_area("attitude")
            self.attitude_workspace.show_pointing(spacecraft)
            return
        self.show_view(self.model_workspace.equipment_list_page)
        if spacecraft:
            self.model_workspace.show_equipment(spacecraft)

    def _open_attitude_control(self, name: str) -> None:
        """Attitude › Overview's Edit attitude control: spacecraft ``name``'s
        Attitude section, borrowed under Attitude › Attitude (slice A-2)."""
        self.shell.show_area("attitude")
        self.attitude_workspace.show_attitude(name)

    def _on_budgets_edited(self, spacecraft: str, section) -> None:
        """An edit on an equipment list or a pointing budget: into the
        scenario, as any edit (saved, undone, checked: its problems are in
        the Problems panel)."""
        self.scenario_editor.set_budgets(spacecraft, section)

    def _on_budgets_command(self) -> None:
        """A budgets command from the menu or the palette: its page in view.
        Add and Remove equipment item act on Spacecraft model › Equipment
        list (slice M-1). Copy as CSV copies the budget shown (Power ›
        Power budget copies itself: its action is the command's), else
        shows Power › Power budget (the Budgets area's last page, X-1)."""
        if self.sender() is not self.power_workspace.copy_action:
            self.show_view(self.model_workspace.equipment_list_page)
            return
        if self.shell.current_area() == "model":
            # Spacecraft model › Equipment list or Mass budget shown: the window's Copy as CSV copies it there.
            page = next((page for page in (self.model_workspace.equipment_list_page,
                                           self.model_workspace.mass_budget_page) if page.shown()), None)
            if page is not None:
                page.copy_csv()
                return
        if self.shell.current_area() == "attitude":
            # Attitude › Pointing budget shown: the window's Copy as CSV copies it there (slice A-1).
            if self.attitude_workspace.pointing_budget_page.shown():
                self.attitude_workspace.pointing_budget_page.copy_csv()
                return
        if self.shell.current_area() == "power" and self.power_workspace.holds_budget():
            return  # copied by the action's own slot (PowerWorkspace.copy_csv)
        self.shell.show_area("power")
        self.power_workspace.show_budget()

    def _on_pointing_command(self) -> None:
        """An Attitude › Pointing budget command from the menu, the palette
        or its keys: the Pointing page in view (filled from the scenario),
        then the page's own action; when it cannot act, a note says why."""
        page = self.attitude_workspace.pointing_page
        page_action = self.sender().data()
        self.show_view(page)
        if not page.spacecraft_name:
            show_toast(self, "No spacecraft: add one in Scenario › Spacecraft first.", kind="info")
        elif page_action is not page.add_pointing_action and page.pointing is None:
            show_toast(self, f"{page.spacecraft_name} has no pointing budget yet: Add pointing budget first.",
                       kind="info")
        elif page_action is page.add_pointing_action and page.pointing is not None:
            show_toast(self, f"{page.spacecraft_name} has a pointing budget already.", kind="info")
        else:
            page_action.trigger()

    def _on_scenario_button_command(self) -> None:
        """A Tools › Scenario command: its page in view, then its button
        clicked (off: the button's reason as a note)."""
        self.finish_building()  # the button is the action's data once built (START-1)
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
        """Add operations section while the scenario has none; the commands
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
                                         "operations section adds one.")
            self.commands.set_available(command_id, reason)

    def _on_add_operations_section(self) -> None:
        self.show_view(self.scenario_editor)
        self.scenario_editor.add_operations_section()

    def _add_map_target(self, target) -> None:
        """Add target on the 3D View's map: into the scenario's operations
        section, a new one for a scenario without (decision FOV-8)."""
        editor = self.scenario_editor
        scenario = editor.draft_scenario()
        section = editor.operations()
        if section is None:
            section = default_section(scenario)
            turning = [item for item in section.spacecraft if item.agility.source != "limits"]
            section.spacecraft = turning or section.spacecraft  # the others need values that only the user has
        section, added = with_target(scenario, section, target)
        editor.set_operations(section)
        self.mission_view_widget.targets.set_section(section)
        self.mission_view_widget.targets.added(target.name)
        text = f"Added {target.name} to Scenario › Operations" + (f", and {added[0]}" if added else "")
        scenario.operations = section
        try:
            scenario.validate()
        except ScenarioValidationError as exc:
            show_toast(self, f"{text}. Still to fill in: {exc}", kind="warning")
        else:
            show_toast(self, text)

    def _edit_map_target(self, _name: str) -> None:
        self.show_view(self.scenario_editor)
        self.scenario_editor.show_operations("targets")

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
            show_toast(self, "The scenario has no operations section: Add operations section adds one.", kind="info")
            return
        button = editor.operations_editor.list_pages[page].add_button
        if button.isEnabled():
            button.click()
        else:
            show_toast(self, button.toolTip().split("\n")[0] or "Not available now.", kind="info")

    def _on_view_action_command(self) -> None:
        """A File export of the run shown: the view's own action."""
        self.finish_building()  # the view's action is the data once built (START-1)
        self.sender().data().trigger()

    def _refresh_run_export_commands(self, available: bool) -> None:
        for command_id in ("file.export_bundle", "file.export_oem"):
            self.commands.set_available(command_id, "" if available else _NO_RUN_SHOWN)

    # -- the project file (.smsproj; PROJ-04, decisions PROJ-14 to PROJ-17) ----------------------------------------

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
        bar. An edit that makes the scenario invalid no longer opens the
        Problems panel (audit 2026-12 VC-06, Burki's decision 2026-12-15,
        replacing G8's "opens it"): the field, the page's banner and these
        counts say it, and a refused Run opens the panel."""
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

    def _fit_inspector(self, *_args) -> None:
        """The Inspector at :data:`theme.INSPECTOR_WIDTH`, or at
        :data:`theme.INSPECTOR_SHARE` of a narrower window (audit 2026-12
        VC-01): at 1280 px its 320 px took the room that the editor's pages
        and Budgets' tables had beside it. A width the user dragged it to,
        or a saved layout's, is kept."""
        dock = self.side_dock
        if not dock.isVisible() or dock.isFloating() or self._inspector_width == -1:
            return
        if self._inspector_width is not None and abs(dock.width() - self._inspector_width) > 2:  # [px]
            self._inspector_width = -1  # dragged: the user's width from now on
            return
        width = min(INSPECTOR_WIDTH, round(self.width() * INSPECTOR_SHARE))  # [px]
        if width != dock.width():
            self.resizeDocks([dock], [width], Qt.Orientation.Horizontal)
        self._inspector_width = width

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self._fit_inspector()

    def eventFilter(self, watched, event):  # noqa: N802 -- Qt API name
        # From the instance's own attributes, never __getattr__ (it would build the rest of the window in the
        # middle of an event, START-1); a window that Python's garbage collector frees has its attributes
        # cleared before Qt deletes its children, and their last events still come here (the style-sheet
        # test, Linux CI).
        attributes = self.__dict__
        if attributes.get("_build_step") == "waiting":
            self._watch_first_paint(watched, event)
        if (watched is attributes.get("compare_widget") and event.type() == QEvent.Type.Show
                and attributes.get("_compare_stale")):
            QTimer.singleShot(0, self, self._refresh_compare_if_shown)
        return super().eventFilter(watched, event)

    def _watch_first_paint(self, watched, event) -> None:
        """While the rest waits (START-1): once the window is shown, its
        platform window is watched; its first expose paints the first screen,
        and the rest is built from the event loop after it. Every click, key
        and drop comes to the platform window first."""
        if watched is self and event.type() == QEvent.Type.Show:
            handle = self.windowHandle()
            if handle is not None:
                handle.installEventFilter(self)
        elif watched is self.windowHandle() and event.type() == QEvent.Type.Expose and watched.isExposed():
            if self._rest is None:
                QTimer.singleShot(0, self, self._build_some_more)
        elif watched is self.windowHandle() and event.type() in _USER_INPUT:
            self.finish_building()  # what the user does meets the whole window (RESP-6)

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

        entries = [e for e in command_entries(self.commands) if e.label != "Help > Command palette..."]
        for area in self.shell.page_areas():
            if area.id == "scenario":
                continue  # its tree's paths below
            keywords = rail_slot(area.id).keywords if area.id in {slot.id for slot in RAIL_AREAS} else ()
            entries.append(PaletteEntry(f"Go to > {area.name}", lambda area_id=area.id: self.shell.show_area(area_id),
                                        keywords=" ".join(keywords)))
        # With no scenario open, its pages and the run views are not offered: their areas show the empty state.
        scenario_pages = self.scenario_editor.page_tree.paths() if self._scenario_open else []
        for path, item in scenario_pages:
            entries.append(PaletteEntry(f"Go to > Scenario > {path}", lambda item=item: self._show_tree_item(item)))
        if self._scenario_open:
            entries += self._thermal_palette_entries()
            # The Spacecraft model area's pages (slice M-1: Equipment list, Mass budget, Design checks came from
            # Budgets and Run, whose tabs the palette named).
            entries += [PaletteEntry(f"Go to > {AREA_TITLE} > {path}",
                                     lambda item=item: self._show_workspace_item(self.model_workspace, item))
                        for path, item in self.model_workspace.paths()]
            entries += [PaletteEntry(f"Go to > Attitude > {path}", lambda item=item: self._show_workspace_item(self.attitude_workspace, item))
                        for path, item in self.attitude_workspace.paths()]
            if hasattr(self, "comms_workspace"):  # its pages (C-2, C-3: Spacecraft radio and data, Results)
                entries += [PaletteEntry(f"Go to > Communications > {path}",
                                         lambda item=item: self._show_workspace_item(self.comms_workspace, item))
                            for path, item in self.comms_workspace.paths()]
            # The Power area's pages (P-2 to P-4: Power system, Energy balance, Results and its tabs).
            entries += [PaletteEntry(f"Go to > Power > {path}",
                                     lambda item=item: self._show_workspace_item(self.power_workspace, item))
                        for path, item in self.power_workspace.paths()]
            if hasattr(self, "orbit_workspace"):  # its pages (O-2: Lifetime and disposal, Delta-V and propellant)
                entries += [PaletteEntry(f"Go to > Orbit > {path}",
                                         lambda item=item: self._show_workspace_item(self.orbit_workspace, item))
                            for path, item in self.orbit_workspace.paths()]
            entries.append(PaletteEntry("Go to > Scenario > JSON",
                                        lambda: self.show_view(self.scenario_editor.json_page), keywords="form text"))
        view_tabs = (("Results", self.results_views), ("Run", self.run_views),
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
        entries += self._settings_palette_entries()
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

    def _thermal_palette_entries(self) -> list:
        """The palette's thermal commands (thermal review TH-02): edit each
        spacecraft's thermal model, solve it, see its results."""
        from .command_palette import PaletteEntry

        keywords = "thermal analysis temperatures heaters radiator nodes conductors cases"
        names = [config.name for config in self.scenario_editor.spacecraft_list.to_list()]
        entries = [PaletteEntry(f"Thermal > Edit thermal model of {name}",
                                lambda name=name: self.open_thermal_model(name), keywords=keywords)
                   for name in names]
        entries.append(PaletteEntry("Thermal > Solve Thermal Model", self._solve_thermal_from_palette,
                                    keywords=f"{keywords} run solve"))
        entries.append(PaletteEntry("Thermal > Thermal Results", self.show_thermal_results,
                                    keywords=f"{keywords} results"))
        return entries

    def _move_thermal_to_workspace(self) -> None:
        """Thermal › Solve, Results or Studies picked: the thermal page comes
        there now, so the list's nodes show its tabs."""
        self.thermal_tab.move_to(self.thermal_workspace.analysis_holder)

    def _prepare_sil_run(self) -> None:
        """Software › SIL runs › Prepare a SIL run: SIL beside Run, and Run ›
        Run, where its program is picked (one Run, ux-audit U-18)."""
        self.set_run_mode("sil")
        self.show_view(self.run_page)

    def _fly_firmware(self, spacecraft: str, program: str) -> None:
        """Software › Firmware › Fly in SIL Mode...: Run › Run with the project's program in the form."""
        self._prepare_sil_run()
        if not self.run_page.pick_sil_program(spacecraft, program):
            show_toast(self, f"{spacecraft} cannot fly in SIL mode now. Run › Run says why.")

    def open_thermal_model(self, name: str = "") -> None:
        """Spacecraft ``name``'s thermal model: Thermal › Model (thermal
        coherence review TC-07: it left for the Scenario area, where
        Scenario › Spacecraft › (name) › Thermal model still shows it).
        Without such a spacecraft (the thermal page's empty state before a
        run, TH-08): the first one that has a thermal model, else the
        first one."""
        configs = self.scenario_editor.spacecraft_list.to_list()
        names = [config.name for config in configs]
        if name not in names:
            name = next((config.name for config in configs if config.thermal is not None), names[0] if names else "")
        self.shell.show_area("thermal")
        self.thermal_workspace.show_model(name)

    def _on_thermal_solve_state(self, state: str, text: str) -> None:
        """A thermal solve's state in the status bar; a toast when it ends
        while the thermal page is out of sight (S1)."""
        self.thermal_chip.set_state(state, text)
        self.thermal_chip.show()
        if state != "running" and not self.thermal_widget.isVisible():
            kind = {"done": "success", "problems": "warning", "failed": "error"}.get(state, "info")
            show_toast(self, text, kind=kind)

    def show_thermal_results(self) -> None:
        """Thermal › Results: the thermal page's results, in the Thermal area
        (thermal coherence review TC-07; Results › Thermal is the same page)."""
        self.shell.show_area("thermal")
        self.thermal_workspace.tree.setCurrentItem(self.thermal_workspace.analysis_item)

    def _solve_thermal_from_palette(self) -> None:
        """Thermal › Solve, solving when Solve is on there (its tooltip says
        why when it is off)."""
        self.do_thermal_step("solve")

    def show_settings(self, section: str = "") -> None:
        """The Settings area, at ``section`` ("keyboard", "appearance", ...)."""
        self.shell.show_area("settings")
        if section:
            self.settings_page.show_section(section)

    def _settings_palette_entries(self) -> list:
        """Every section of Settings, and every setting by its label and by
        what its control says."""
        from .command_palette import PaletteEntry

        sections = dict(self.settings_page.sections())
        entries = [PaletteEntry(f"Settings > {label}", lambda section=section: self.show_settings(section))
                   for section, label in sections.items()]
        return entries + [PaletteEntry(f"Settings > {sections[setting.section]} > {setting.label}",
                                       lambda setting=setting: self._show_setting(setting), keywords=setting.words)
                          for setting in self.settings_page.settings()]

    def _show_setting(self, setting) -> None:
        """One setting, from the palette."""
        self.shell.show_area("settings")
        self.settings_page.show_setting(setting)

    def _on_preference_changed(self, key: str) -> None:
        """A preference that an open view shows; ``key`` "": all of them
        changed (loaded from a file, or back to their defaults)."""
        if key in ("", preferences.TIME_AXIS):
            self.results_widget.use_time_axis(preferences.value(preferences.TIME_AXIS))
        if not key:
            self.theme_actions[theme_setting()].trigger()
            self.load_scenario_widget.show_learn(not home_settings.learn_hidden())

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
            self._about_dialog = AboutDialog(self, (self.disclaimer_action, self.licences_action, self.manual_action))
            self._about_dialog.adjustSize()  # as tall as its lines at its width
        show_window(self._about_dialog)

    def _refresh_pdf_documents(self):
        """Enable Help › PDF documents when the installed folder exists (a
        few file-system checks, no worker needed); its folder or None."""
        from ..pdf_documents import NOT_INSTALLED, installed_folder

        folder = installed_folder()
        self.commands.set_available("help.pdf_documents", "" if folder is not None else NOT_INSTALLED)
        return folder

    def on_pdf_documents(self) -> bool:
        """Help › PDF documents: the installed folder of the PDF editions in
        the system's file manager; False, with a status message, when it is
        gone."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        folder = self._refresh_pdf_documents()
        if folder is None:
            self.statusBar().showMessage("This installation has no PDF documents.")
            return False
        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def on_template_files(self) -> bool:
        """Help › Template files: the folder of the built-in templates and
        their sample files (``templates/`` and ``meshes/``) in the system's
        file manager, so a user who builds a template from a blank scenario
        can import the same files (TR-03)."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        return QDesktopServices.openUrl(QUrl.fromLocalFile(str(TEMPLATES_DIR.parent)))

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

    def _on_scenario_changed(self) -> None:
        # A letter typed waits for a pause (typing_settled, RESP-8); while a scenario is filled in, each field is a
        # change, and who fills it refreshes once at the end (FAST-6).
        if not self.scenario_editor.typing and not self.scenario_editor.filling:
            self._refresh_scenario_explainer()

    def _refresh_scenario_explainer(self) -> None:
        # Same "silently skip a tick where the in-memory scenario doesn't
        # currently validate" tolerance as _on_autosave_tick -- this runs
        # on every edit (via ScenarioEditorWidget.changed), so a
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
        self.scenario_editor.contact_result.set_scenario(scenario)
        self.scenario_editor.payloads_group.result.set_scenario(scenario)
        self.scenario_editor.ground_link_editor.set_scenario(scenario)
        self.scenario_editor.cfs_editor.set_scenario(scenario)
        self.run_page.ground_link.refresh()
        self.run_page.cfs.refresh()
        if hasattr(self, "mission_view_widget"):  # built after the first screen
            self.mission_view_widget.targets.set_section(self.scenario_editor.operations())
        self.lifetime_widget.set_scenario(scenario)
        self.plan_widget.set_scenario(scenario)
        self.thermal_widget.set_scenario(scenario)  # Solve solves the editor's thermal model (thermal review TH-01)
        self.budget_widget.set_scenario(scenario)
        # The budgets' pages edit the section of a scenario that does not validate too.
        draft = scenario if scenario is not None else self.scenario_editor.draft_scenario()
        self.attitude_workspace.set_scenario(scenario, draft, problems=scenario is None and self._scenario_open)
        self.design_checks_widget.set_scenario(scenario, self._current_path.parent if self._current_path else None)
        self.model_workspace.set_scenario(scenario, scenario if scenario is not None
                                          else self.scenario_editor.draft_scenario(),
                                          self._current_path.parent if self._current_path else None,
                                          problems=scenario is None and self._scenario_open)
        self.lifetime_widget.reentry_section.set_scenario(
            scenario, self._current_path.parent if self._current_path else None)
        self.flight_software_widget.set_base_dir(self._current_path.parent if self._current_path else None)
        self.flight_software_widget.set_scenario(scenario)
        self.software_workspace.firmware_page.set_scenario(scenario, None)
        self.software_workspace.sil_criteria_page.set_scenario(scenario)
        self.software_workspace.modules_page.set_scenario(scenario)
        # Thermal › Overview's table, Model's spacecraft and the workflow strip (thermal coherence S2).
        self.thermal_workspace.set_scenario(scenario, problems=scenario is None and self._scenario_open)
        self._thermal_strip_later()
        self.power_workspace.set_scenario(scenario, draft)  # filled when shown (P-1)
        if hasattr(self, "orbit_workspace"):  # Orbit › Overview, once the areas are built (O-1)
            names = [config.name for config in self.scenario_editor.spacecraft_list.to_list()]
            self.orbit_workspace.set_scenario(scenario, len(names), names)
        # Run > Pipeline builds it without a run when the page shows (TR-R2-17).
        self.pipeline_view.set_scenario(scenario, str(self._current_path.parent) if self._current_path else None)
        self._update_monte_carlo_tab(scenario)
        main_window_sweep.update_sweep_tab(self, scenario)
        main_window_solve.update_solve_tab(self, scenario)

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
        """The model analyses' views in the workspaces (Attitude › Actuator
        sizing, Power and Comms › Results, Spacecraft model › Results), fed
        the run shown when it asked for some. Results › Model Analyses,
        which had all of them, went with slice X-1 (WK-09)."""
        wanted = ModelAnalysesWidget.has_analyses(scenario) and result is not None
        for view in self.model_analyses_views:  # each computes its part when it shows
            view.set_run(scenario if wanted else None, result if wanted else None, self._scenario_dir())

    def _set_sky_view_tab(self, scenario, result) -> None:
        """Results › Sky View, after the 3D View, while the run shown has a body-frame sky to show."""
        from ..analyses.sky_view import has_sky

        wanted = has_sky(scenario, result)
        index = self.results_views.indexOf(self.sky_view_widget)
        if wanted:
            self.sky_view_widget.set_run(scenario, result, getattr(self, "_last_run_epoch_utc", None))
            if index < 0:
                self.results_views.insertTab(self.results_views.indexOf(self.mission_view_widget) + 1,
                                             self.sky_view_widget, "Sky View")
        else:
            self.sky_view_widget.set_run(None, None)
            if index >= 0:
                self.results_views.removeTab(index)

    def _set_relative_motion_tab(self, scenario, result) -> None:
        """Results › Relative Motion, while the run shown has two spacecraft
        or more; after the 3D View and the Sky View, where proximity
        operations are looked at."""
        wanted = RelativeMotionWidget.has_pair(result)
        widget = self.relative_motion_widget
        index = self.results_views.indexOf(widget)
        widget.set_run(scenario if wanted else None, result if wanted else None, self._last_run_epoch_utc)
        if wanted and index < 0:
            after = max(self.results_views.indexOf(self.mission_view_widget),
                        self.results_views.indexOf(self.sky_view_widget))
            self.results_views.insertTab(after + 1, widget, "Relative Motion")
        elif not wanted and index >= 0:
            self.results_views.removeTab(index)  # the widget stays, hidden, as the tab stack's child

    def _set_libration_view_tab(self, scenario, result) -> None:
        """Results › Libration Orbit, while the run shown has a spacecraft on a libration-point orbit;
        after the 3D View, the Sky View and Relative Motion (decision LP-18)."""
        wanted = LibrationViewWidget.has_orbit(scenario, result)
        widget = self.libration_view_widget
        index = self.results_views.indexOf(widget)
        widget.set_run(scenario if wanted else None, result if wanted else None)
        if wanted and index < 0:
            after = max(self.results_views.indexOf(self.mission_view_widget),
                        self.results_views.indexOf(self.sky_view_widget),
                        self.results_views.indexOf(self.relative_motion_widget))
            self.results_views.insertTab(after + 1, widget, "Libration Orbit")
        elif not wanted and index >= 0:
            self.results_views.removeTab(index)  # the widget stays, hidden, as the tab stack's child

    def _show_thermal_in_3d_view(self, case: str) -> None:
        """Run › Thermal's "Show on 3D View": the 3D View, coloured by ``case``."""
        self.mission_view_widget.show_temperatures(case)
        self.show_view(self.mission_view_widget)

    def _show_thermal_monte_carlo(self, folder: str) -> None:
        """A thermal Monte Carlo saved from Run › Thermal: shown in the Monte Carlo view."""
        if self.monte_carlo_results_widget.load_folder(folder):
            self._show_monte_carlo_tab()

    def _show_monte_carlo_tab(self, show=None) -> None:
        """A batch was just loaded into the Monte Carlo view: shown, and
        compared with the open scenario (plan B6: a batch of another
        scenario says so). ``show``: what brings it into view, when not
        :meth:`show_view` (a batch that ended: :meth:`_show_run_view`)."""
        self._set_monte_carlo_tab(True)
        self.monte_carlo_results_widget.compare_with_scenario(self._scenario_to_compare())
        (show or self.show_view)(self.monte_carlo_results_widget)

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

    # -- undo and redo ----------------------------------------------------

    # The run modes (U-18): what the mode button and the Run tooltip say.
    _RUN_MODE_TEXT = {"single": ("Single run", "run the scenario once"),
                      "monte_carlo": ("Monte Carlo", "run the scenario's Monte Carlo batch"),
                      "sil": ("SIL", "run with a spacecraft's flight software in the loop"),
                      "sweep": ("Sweep", "fly the scenario once per point of its sweep"),
                      "solve": ("Solve", "find the values that meet the scenario's goals"),
                      "debug": ("Debug run", "run the scenario once in a debug run: pause, step and inspect it")}

    # -- parameter sweeps (gui.main_window_sweep) --------------------------
    def on_run_sweep(self) -> None:
        main_window_sweep.run_sweep(self)

    def on_open_sweep(self) -> None:
        main_window_sweep.open_sweep(self)

    def on_export_sweep_csv(self) -> None:
        main_window_sweep.export_sweep_csv(self)

    def on_run_sweep_point(self, folder: str, index: int) -> None:
        """Results › Sweep › Fly this point: the point flown again as an
        ordinary run, shown like any run (decision PS-5)."""
        if self._run_going():
            self._report_run_problem(_RUN_GOING, level=logging.INFO)
            return
        from ..engine.sweep import SweepError

        try:
            scenario, settings = main_window_sweep.point_scenario(folder, index)
        except (SweepError, ScenarioValidationError, ValueError) as exc:
            self._report_run_problem(f"Point {index} not flown: {exc}", level=logging.WARNING)
            return
        self._launch_run(point=(scenario, settings, f"sweep point {index}"))

    def _on_sweep_point_done(self, done: int, total: int, text: str) -> None:
        main_window_sweep.on_point_done(self, done, total, text)

    def _on_sweep_finished(self, run) -> None:
        main_window_sweep.on_finished(self, run)

    def _on_sweep_failed(self, message: str) -> None:
        main_window_sweep.on_failed(self, message)

    # -- solving for values (gui.main_window_solve) ------------------------
    def on_run_solve(self) -> None:
        main_window_solve.run_solve(self)

    def on_apply_solved_values(self) -> None:
        main_window_solve.apply_solved_values(self)

    def on_export_solve_json(self) -> None:
        main_window_solve.export_solve_json(self)

    def _on_solve_try_done(self, attempt) -> None:
        main_window_solve.on_try_done(self, attempt)

    def _on_solve_finished(self, result) -> None:
        main_window_solve.on_finished(self, result)

    def _on_solve_failed(self, message: str) -> None:
        main_window_solve.on_failed(self, message)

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
                (self._sweep_worker is not None and self._sweep_worker.isRunning()) or \
                (self._solve_worker is not None and self._solve_worker.isRunning()) or \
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
            for page in (self.attitude_workspace.control_margins_page, self.attitude_workspace.controller_test_page):
                page.cancel()  # ends after the run under way
                page.wait_for_worker()
            self.scenario_editor.contact_result.cancel()
            self.scenario_editor.contact_result.wait_for_worker()
            self.settings_page.stop_compiler_search()  # a compiler search: cancelled, ends after its step
            self.data_panel_widget.wait_for_reader()  # the start-up read of the reference data files
            self.results_widget.wait_for_export()  # an export's files are finished, not cut off
            self.exports_page.wait_for_report()  # a calculation report is finished, not cut off
            self.load_scenario_widget.reference_card.wait()  # a download must not be cut off mid-file
            self._save_layout()
            event.accept()
        else:
            event.ignore()
