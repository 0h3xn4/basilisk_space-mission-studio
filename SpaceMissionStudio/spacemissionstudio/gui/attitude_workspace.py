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
"""The Attitude area (workspaces review 2026-12, slice A-1, WK-02): the
attitude and pointing work in one place, built from the workspace kit
(:mod:`gui.workspace_kit`) on the Thermal area's design.

* **Overview**: a row per spacecraft with its state ("Controlled", "No
  controller", "Needs Full attitude"), its guidance mode, its actuators
  and sensors, and the status of its pointing budget. **Open pointing
  budget** opens the picked spacecraft's budget; **Edit attitude control**
  opens its attitude control in the Scenario area.
* **Pointing budget**: the pointing error budget page
  (:class:`.budgets_area.PointingPage`), moved here from Budgets › Pointing,
  with a spacecraft picker above it. Its edits go into the scenario as
  before (``MainWindow._on_budgets_edited``: saved, undone, checked).
* **Control margins**: what a spacecraft's attitude gains give and the
  gain and delay margins of its loop
  (:class:`.control_margins_page.ControlMarginsPage`, 42 review I42-02,
  I42-03), moved here from Software (decision AW-6).
* **Controller test**: a turn that settles, flown with the spacecraft's own
  controller and with others (:class:`.controller_test_page.
  ControllerTestPage`, decision CTL-3).
* **Attitude**, **Sensors and actuators** and **Navigation** (slice A-2):
  the spacecraft form's sections of those names, borrowed
  (:class:`.workspace_kit.SectionBorrower`). In orbit-only mode the first
  two say "Needs Full attitude" and offer the switch.
* **Actuator sizing** (slice A-3): the run's disturbance torques, the
  momentum they build up and the wheels and torque rods they ask for,
  moved from Results › Model Analyses.
* **Results** (slice A-4): the run's attitude and sensor plots (the
  Results Plots view, moved in), its mode changes and sensor blinding
  events, the sensor blinding table, and a link to the Sky View.

The pages fill from the scenario only while the area is shown, so an edit
elsewhere costs the area nothing (as the Budgets area, decision B-23).
"""

from __future__ import annotations

from collections import Counter

import weakref

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QPushButton, QScrollArea, QVBoxLayout, QWidget

from .budgets_area import EditableTable, PointingPage
from .data_table import Row
from .field_paths import own_tag, scope, tag, tag_fields
from .field_text import kind_label, mode_label
from .theme import SPACE, icon
from .widgets import EmptyState, set_off_reason
from .workspace_area import Workspace
from .workspace_kit import (
    NEEDS_FULL_ATTITUDE,
    BorrowedSectionPage,
    OverviewPage,
    SectionBorrower,
    SpacecraftPicker,
    SubjectResultsPage,
    add_plots_page,
    orbit_only,
    state_row,
)

AREA_ID = "attitude"
OVERVIEW_PAGE = "Overview"
ATTITUDE_PAGE = "Attitude"  # the spacecraft form's sections of these titles (W0-1), borrowed
SENSORS_PAGE = "Sensors and actuators"
NAVIGATION_PAGE = "Navigation"
POINTING_PAGE = "Pointing budget"
CONTROL_MARGINS_PAGE = "Control margins"
CONTROLLER_TEST_PAGE = "Controller test"
SIZING_PAGE = "Actuator sizing"  # was part of Results › Model Analyses
RESULTS_PAGE = "Results"
#: The page titles in the list's order: the order of the work.
PAGES = (OVERVIEW_PAGE, ATTITUDE_PAGE, SENSORS_PAGE, NAVIGATION_PAGE, POINTING_PAGE, CONTROL_MARGINS_PAGE,
         CONTROLLER_TEST_PAGE, SIZING_PAGE, RESULTS_PAGE)
#: The Results page's plot groups and event kinds, and its model analyses table.
RESULT_GROUPS = ("Attitude", "Sensors")
RESULT_KINDS = ("mode", "blinding")
BLINDING_TAB = "Sensor blinding"

# The states of a spacecraft's attitude, as the Overview says them.
CONTROLLED, NO_CONTROLLER, NEEDS_ATTITUDE = "Controlled", "No controller", NEEDS_FULL_ATTITUDE
_HEADERS = ("Spacecraft", "State", "Guidance mode", "Actuators", "Sensors", "Pointing budget")
_POINTING_COLUMN = 5
_MARKS = {
    "met": ("circle-check", "status.normal", "status.normal.text"),
    "not met": ("octagon-alert", "status.critical", "status.critical.text"),
    "open": ("triangle-alert", "status.caution", "status.caution.text"),
}
_PROBLEMS_TEXT = "The scenario has problems. Fix them first: they are listed in the Problems panel (Ctrl+J)."


def devices_text(devices) -> str:
    """The kinds of ``devices`` (sensors or actuators) with their counts, in
    the order first met: "Reaction wheel × 4, Magnetorquer × 3"; "None"."""
    counts = Counter(device.kind for device in devices)
    return ", ".join(f"{kind_label(kind)} × {count}" for kind, count in counts.items()) or "None"


def pointing_status(spacecraft) -> tuple[str, str]:
    """The status of ``spacecraft``'s pointing budget as the Overview says
    it, and its mark ("met", "not met", "open", or "" for no mark): the
    words the Pointing budget page's badge has."""
    from ..engine.pointing_budget import pointing_budget

    section = spacecraft.budgets.pointing if spacecraft.budgets is not None else None
    if section is None:
        return "None", ""
    statuses = [result.status for result in pointing_budget(spacecraft).results]
    if "not met" in statuses:
        return f"Not met: {statuses.count('not met')}", "not met"
    if statuses and all(status == "met" for status in statuses):
        return "All met", "met"
    return ("TBD values" if statuses else "No requirement"), "open"


def attitude_rows(scenario) -> list[Row]:
    """A row per spacecraft of ``scenario``: its attitude's state, guidance
    mode, actuators, sensors and pointing budget status. An orbit-only
    scenario simulates no attitude: its rows say "Needs Full attitude"
    and the pointing budget, which needs no run, still shows."""
    rows = []
    no_attitude = orbit_only(scenario)
    for spacecraft in scenario.spacecraft if scenario is not None else []:
        status, mark = pointing_status(spacecraft)
        marks = {_POINTING_COLUMN: _MARKS[mark]} if mark else {}
        if no_attitude:
            row = state_row(spacecraft.name, NEEDS_ATTITUDE, len(_HEADERS),
                            "Orbit only simulates no attitude. Switch Scenario › General › Simulation mode to Full "
                            "attitude to control it.")
            cells = list(row.cells)
            cells[_POINTING_COLUMN] = status
            rows.append(Row(cells, tooltips=row.tooltips, muted=row.muted, marks=marks))
            continue
        mode = spacecraft.fsw_mode
        state = CONTROLLED if mode else NO_CONTROLLER
        rows.append(Row([spacecraft.name, state, mode_label(mode) if mode else "None",
                         devices_text(spacecraft.actuators), devices_text(spacecraft.sensors), status],
                        tooltips={} if mode else {1: "The spacecraft has no guidance mode: its attitude is not "
                                                    "commanded. Edit attitude control sets one."},
                        muted=frozenset() if mode else frozenset({1}), marks=marks))
    return rows


class AttitudeOverviewPage(OverviewPage):
    """Each spacecraft's attitude at a glance (the kit's Overview page),
    with **Open pointing budget** (:attr:`open_requested`) and **Edit
    attitude control** (:attr:`attitude_requested`)."""

    attitude_requested = Signal(str)  # a spacecraft's name

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("The attitude of each spacecraft: its guidance mode, actuators, sensors and pointing budget. "
                         "Pick one, then open its pointing budget or edit its attitude control.",
                         "Open pointing budget", _HEADERS,
                         open_tip=lambda name: f"Open the pointing budget of {name} under Attitude › Pointing budget.",
                         rows=attitude_rows, parent=parent)
        self.attitude_button = QPushButton("Edit attitude control")
        self.attitude_button.clicked.connect(self._on_attitude)
        self.commands.insertWidget(1, self.attitude_button)
        self.table.row_chosen.connect(self._refresh_attitude)
        self._problems = False
        self._orbit_only = False
        self._refresh_attitude()

    def set_scenario(self, scenario, problems: bool = False) -> None:
        """As :meth:`OverviewPage.set_scenario`; ``problems``: the scenario
        does not validate, and the table says so."""
        self._problems = problems
        self._orbit_only = orbit_only(scenario)
        self.table.set_empty_text(_PROBLEMS_TEXT if problems else "The scenario has no spacecraft. Add one in "
                                                                  "Scenario › Spacecraft.")
        super().set_scenario(scenario)
        self._refresh_attitude()

    def _refresh_attitude(self, *_args) -> None:
        if not hasattr(self, "attitude_button"):
            return  # OverviewPage.__init__ fills the table before this page has its button
        name = self.picked()
        if self._orbit_only:
            reason = "Off: Orbit only simulates no attitude. Choose Full attitude in Scenario › General."
        else:
            reason = "Off: pick a spacecraft in the table." if self.names() else "Off: the scenario has no spacecraft."
        set_off_reason(self.attitude_button, name is not None and not self._orbit_only, reason)
        if self.attitude_button.isEnabled():
            self.attitude_button.setToolTip(f"Open the attitude control of {name} in Scenario › Spacecraft.")

    def _on_attitude(self) -> None:
        name = self.picked()
        if name is not None:
            self.attitude_requested.emit(name)


class PointingBudgetPage(QWidget):
    """Attitude › Pointing budget: the picked spacecraft's pointing error
    budget (:class:`.budgets_area.PointingPage`, moved from Budgets ›
    Pointing), filled from the scenario while it is shown.
    :attr:`budgets_edited` carries (spacecraft name, section) after an
    edit, as the Budgets area's."""

    budgets_edited = Signal(str, object)
    calculation_requested = Signal(object)  # the page's "How was this computed?" (TR-R1b-04)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._draft = None
        self._stale = False  # a scenario came while the page was not shown: shown, it fills
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        self.picker = SpacecraftPicker("The spacecraft whose pointing budget the page shows")
        self.picker.combo.setAccessibleName("Spacecraft")
        layout.addWidget(self.picker)
        self.page = PointingPage()
        self.page.edited.connect(self._on_edited)
        self.page.calculation_requested.connect(self.calculation_requested)
        layout.addWidget(self.page, 1)
        # Copy as CSV: the page's own (the window's Ctrl+Shift+C copies the budget shown).
        self.copy_action = QAction(icon("file-output", "text.secondary"), "Copy as CSV", self)
        self.copy_action.setToolTip("Copy the pointing budget's result as CSV, with the scenario's provenance")
        self.copy_action.triggered.connect(self.copy_csv)
        self.page.set_copy_action(self.copy_action)
        # Each table and field's place in the spacecraft's budgets (gui.field_paths, TR-R1a-19b); this page is the
        # scope spacecraft[i].budgets of the spacecraft it shows (refresh).
        tag_fields(self.page, {"requirements_table": "pointing.requirements",
                               "contributors_table": "pointing.contributors",
                               "line_of_sight_combo": "pointing.line_of_sight",
                               "fix_interval_edit": "pointing.attitude_fix_interval_s",
                               "fix_source_edit": "pointing.attitude_fix_interval_s"})
        for table in self.page.findChildren(EditableTable):  # a table's empty state adds to its table
            if own_tag(table) is not None:
                tag(table.empty.button, own_tag(table))
        tag(self.page.results_table.empty_button, "pointing.requirements")  # its Add Requirement
        tag(self.page.terms_table.empty_button, "pointing.contributors")  # its Add Contributor
        tag(self.page.empty_state.button, "pointing")  # Add pointing budget
        self.picker.picked_changed.connect(self._on_picked)

    # -- the scenario ---------------------------------------------------------------------------------------------
    def set_scenario(self, scenario, draft=None) -> None:
        """``scenario``: the edited scenario when it validates, else None;
        ``draft``: the scenario as edited, valid or not (the page edits it
        either way)."""
        self._scenario = scenario
        self._draft = draft if draft is not None else scenario
        names = [sc.name for sc in self._draft.spacecraft] if self._draft is not None else []
        self.picker.update_names(names)
        self.refresh()

    def spacecraft_name(self) -> str:
        return self.picker.picked()

    def _on_picked(self, _name: str) -> None:
        self.refresh()

    def show_spacecraft(self, name: str) -> None:
        self.picker.pick(name)

    def shown(self) -> bool:
        """The page is the one shown."""
        return self.isVisibleTo(self.window())

    def refresh(self) -> None:
        """The page from the scenario; nothing while it is not shown."""
        if not self.shown():
            self._stale = True
            return
        self._stale = False
        name = self.spacecraft_name()
        names = [sc.name for sc in self._draft.spacecraft] if self._draft is not None else []
        scope(self, f"spacecraft[{names.index(name)}].budgets" if name in names else "")
        draft_sc = _named(self._draft, name)
        invalid = self._scenario is None and self._draft is not None and draft_sc is not None
        self.page.set_spacecraft(draft_sc, self._scenario, invalid)

    def refresh_if_stale(self, *_args) -> None:
        if self._stale:
            self.refresh()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self.refresh_if_stale()

    # -- edits and copy -------------------------------------------------------------------------------------------
    def _on_edited(self, section) -> None:
        self.budgets_edited.emit(self.spacecraft_name(), section)

    def copy_csv(self) -> str:
        """The pointing budget's result as CSV, to the clipboard
        (:meth:`.budgets_area.PointingPage.copy_csv`). Returns the text copied."""
        return self.page.copy_csv()


def _named(scenario, name: str):
    if scenario is None:
        return None
    return next((sc for sc in scenario.spacecraft if sc.name == name), None)


class AttitudeSectionPage(BorrowedSectionPage):
    """A borrowed section that orbit-only mode hides (Attitude, Sensors and
    actuators): while :attr:`needs_full_attitude`, the page shows why
    instead, with a button to switch (``full_attitude_state.button``)."""

    def __init__(self, section: str, tip: str = "", parent: QWidget | None = None) -> None:
        super().__init__(section, tip=tip, parent=parent)
        self.needs_full_attitude = False
        self.full_attitude_state = EmptyState(
            NEEDS_FULL_ATTITUDE, f"Orbit only simulates no attitude, so the spacecraft's {section[:1].lower()}"
            f"{section[1:]} is not used. Switch to Full attitude to edit it (Undo brings Orbit only back).",
            "Switch to Full attitude")
        self.stack.addWidget(self.full_attitude_state)

    def bind(self) -> bool:
        if self.needs_full_attitude:
            self.release(forget=True)
            self.stack.setCurrentWidget(self.full_attitude_state)
            return False
        return super().bind()

    def show_editor(self, shown: bool) -> None:
        if getattr(self, "needs_full_attitude", False) and self.names():
            self.stack.setCurrentWidget(self.full_attitude_state)
            return
        super().show_editor(shown)


def _scrolled(widget: QWidget) -> QScrollArea:
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setWidget(widget)
    return scroll


class AttitudeWorkspace(Workspace):
    """The Attitude area's pages (:data:`PAGES`)."""

    budgets_edited = Signal(str, object)  # (spacecraft, section): the Pointing budget page's edit
    calculation_requested = Signal(object)
    attitude_requested = Signal(str)  # Edit attitude control: a spacecraft's name
    add_spacecraft_requested = Signal()  # a borrowed section's empty state
    full_attitude_requested = Signal()  # a borrowed section's Switch to Full attitude

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Attitude", parent)
        from .control_margins_page import ControlMarginsPage
        from .controller_test_page import ControllerTestPage
        from .model_analyses_widget import ModelAnalysesWidget

        self._scenario = None
        self._problems = False
        self._stale = False
        # Every page before the first add_page: it shows its page, and the borrower hears of it.
        self.overview_page = AttitudeOverviewPage()
        self.attitude_page = AttitudeSectionPage(ATTITUDE_PAGE, "The spacecraft whose attitude this page edits")
        self.sensors_page = AttitudeSectionPage(SENSORS_PAGE, "The spacecraft whose sensors and actuators this "
                                                "page edits")
        self.navigation_page = BorrowedSectionPage(NAVIGATION_PAGE, tip="The spacecraft whose navigation this page "
                                                   "edits")
        self.pointing_budget_page = PointingBudgetPage()
        self.pointing_page = self.pointing_budget_page.page
        self.control_margins_page = ControlMarginsPage()
        self.controller_test_page = ControllerTestPage()
        # The run's disturbance torques, momentum and actuator sizing (A-3), filled while shown.
        self.sizing_view = ModelAnalysesWidget(tables=("disturbance_torques",), sizing=True, lazy=True)
        self.sizing_page = _scrolled(self.sizing_view)
        self.results_page = SubjectResultsPage(RESULT_GROUPS, RESULT_KINDS, "The attitude and sensor plots, the "
                                               "mode changes and the sensor blinding of the run shown.")
        self.blinding_view = ModelAnalysesWidget(tables=("blinding",), sizing=False, lazy=True)
        self.results_page.add_tab(_scrolled(self.blinding_view), BLINDING_TAB)
        self.borrower = SectionBorrower(self, AREA_ID)
        self.overview_item = self.add_page(OVERVIEW_PAGE, self.overview_page)
        self.attitude_item = self.add_page(ATTITUDE_PAGE, self.borrower.add(self.attitude_page))
        self.sensors_item = self.add_page(SENSORS_PAGE, self.borrower.add(self.sensors_page))
        self.navigation_item = self.add_page(NAVIGATION_PAGE, self.borrower.add(self.navigation_page))
        self.pointing_item = self.add_page(POINTING_PAGE, self.pointing_budget_page)
        self.control_margins_item = self.add_page(CONTROL_MARGINS_PAGE, self.control_margins_page)
        self.controller_test_item = self.add_page(CONTROLLER_TEST_PAGE, _scrolled(self.controller_test_page))
        self.sizing_item = self.add_page(SIZING_PAGE, self.sizing_page)
        self.results_item = self.add_tabs_page(RESULTS_PAGE, self.results_page, self.results_page.tabs,
                                               keys=self.results_page.keys())
        for page in (self.attitude_page, self.sensors_page, self.navigation_page):
            page.empty_state.button.clicked.connect(self.add_spacecraft_requested)
        for page in (self.attitude_page, self.sensors_page):
            page.full_attitude_state.button.clicked.connect(self.full_attitude_requested)
        for view in (self.sizing_view, self.blinding_view):
            view.calculation_requested.connect(self.calculation_requested)
        self.overview_page.open_requested.connect(self.show_pointing)
        self.overview_page.attitude_requested.connect(self.attitude_requested)
        self.pointing_budget_page.budgets_edited.connect(self.budgets_edited)
        self.pointing_budget_page.calculation_requested.connect(self.calculation_requested)

    def model_analyses_views(self) -> tuple:
        """The views of the run's model analyses this area shows (A-3, A-4)."""
        return self.sizing_view, self.blinding_view

    def set_names(self, names: list[str], no_attitude: bool) -> None:
        """The editor's spacecraft (valid scenario or not) for the borrowed
        sections; ``no_attitude``: the scenario is orbit only."""
        for page in (self.attitude_page, self.sensors_page):
            if page.needs_full_attitude != no_attitude:
                page.needs_full_attitude = no_attitude
                if no_attitude:
                    page.release(forget=True)
                page.show_editor(page.stack.currentWidget() is page.holder or no_attitude)
        self.borrower.set_names(names)
        if self.current_page() in (self.attitude_page, self.sensors_page):
            self.borrower.bind_shown()

    def show_attitude(self, name: str = "") -> None:
        """Attitude › Attitude for spacecraft ``name`` (the one picked when empty)."""
        self.borrower.show(self.attitude_page, name)

    def set_scenario(self, scenario, draft=None, problems: bool = False) -> None:
        """The scenario in the editor: ``scenario`` when it validates, else
        None; ``draft`` as edited, valid or not; ``problems``: an open
        scenario that does not validate. The Overview fills while it shows."""
        self._scenario, self._problems = scenario, problems
        shown = draft if draft is not None else scenario
        self.set_names([sc.name for sc in shown.spacecraft] if shown is not None else [], orbit_only(shown))
        self.pointing_budget_page.set_scenario(scenario, draft)
        self.control_margins_page.set_scenario(scenario)  # its read-out: cheap, no run
        self.controller_test_page.set_scenario(scenario)
        if self.overview_page.isVisibleTo(self.window()):
            self._fill_overview()
        else:
            self._stale = True

    def _fill_overview(self) -> None:
        self._stale = False
        self.overview_page.set_scenario(self._scenario, self._problems)

    def show_pointing(self, name: str = "") -> None:
        """Pointing budget, of spacecraft ``name`` when given."""
        if name:
            self.pointing_budget_page.show_spacecraft(name)
        self.tree.setCurrentItem(self.pointing_item)

    def refresh_if_stale(self, *_args) -> None:
        """The page shown filled from the scenario, when a scenario came
        while it was not shown (the window calls it when the area shows;
        the window itself may be hidden, as in a test, so no show event
        comes)."""
        if self._stale and self.overview_page.isVisibleTo(self.window()):
            self._fill_overview()
        self.pointing_budget_page.refresh_if_stale()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self.refresh_if_stale()

    def _on_page_shown(self, page: QWidget) -> None:
        super()._on_page_shown(page)
        self.refresh_if_stale()


# -- the main window's hook (wave 3) --------------------------------------------------------------------------------


class _AttitudeLinks(QObject):
    """The Attitude area's links into the rest of the window (the Scenario
    area, Results). It holds the window weakly, so a closed window is freed."""

    def __init__(self, window, parent: QObject) -> None:
        super().__init__(parent)
        self._window = weakref.ref(window)

    def add_spacecraft(self) -> None:
        window = self._window()
        if window is not None:
            window.shell.show_area("scenario")
            window.scenario_editor.page_tree.show_page(window.scenario_editor.spacecraft_page)

    def full_attitude(self) -> None:
        """Switch the scenario to Full attitude, as the Thermal model section's own button does."""
        window = self._window()
        if window is not None:
            window.scenario_editor._on_attitude_mode_requested()

    def open_sky_view(self) -> None:
        window = self._window()
        if window is not None and window.results_views.indexOf(window.sky_view_widget) >= 0:
            window.show_view(window.sky_view_widget)

    def refresh_links(self, *_args) -> None:
        """Open Sky View is on while Results has it (a run with a body-frame sky to show)."""
        window = self._window()
        workspace = getattr(window, "attitude_workspace", None)
        button = getattr(workspace, "sky_view_button", None)
        if window is None or button is None:
            return
        set_off_reason(button, window.results_views.indexOf(window.sky_view_widget) >= 0,
                       "Off: Results has the Sky View after a run whose spacecraft has a sensor, camera or antenna "
                       "and an attitude.")


def install_attitude_wave3(window) -> None:
    """Connect the Attitude area's wave 3 pages to ``window`` (a
    ``MainWindow`` whose screens are built): the borrowed sections, the
    Results page's plots and events, and the model analyses' views."""
    workspace = window.attitude_workspace
    editor = window.scenario_editor
    links = workspace.links = _AttitudeLinks(window, workspace)
    workspace.borrower.set_form_provider(editor.section_form)
    window.shell.area_changed.connect(workspace.borrower.on_area_changed)
    workspace.add_spacecraft_requested.connect(links.add_spacecraft)
    workspace.full_attitude_requested.connect(links.full_attitude)
    results = workspace.results_page
    add_plots_page(window.plots_share, results.plots_page)
    results.events_page.follow(window.event_timeline_widget)
    results.events_page.set_time_cursor(window.time_cursor)
    results.events_page.calculation_requested.connect(window.show_calculation)
    results.events_page.run_requested.connect(window.on_run)
    workspace.sky_view_button = results.add_link(
        "Open Sky View", "Results › Sky View: the Sun, Earth and Moon in the body frame, against the sensors' fields "
        "of view", links.open_sky_view)
    workspace.page_shown.connect(links.refresh_links)
    links.refresh_links()
    window.model_analyses_views.extend(workspace.model_analyses_views())
