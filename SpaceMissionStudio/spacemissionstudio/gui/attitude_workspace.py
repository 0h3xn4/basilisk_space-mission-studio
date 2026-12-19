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

The pages fill from the scenario only while the area is shown, so an edit
elsewhere costs the area nothing (as the Budgets area, decision B-23).
"""

from __future__ import annotations

from collections import Counter

from PySide6.QtCore import Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from .budgets_area import EditableTable, PointingPage
from .data_table import Row
from .field_paths import own_tag, scope, tag, tag_fields
from .field_text import kind_label, mode_label
from .theme import SPACE, icon
from .widgets import set_off_reason
from .workspace_area import Workspace
from .workspace_kit import NEEDS_FULL_ATTITUDE, OverviewPage, SpacecraftPicker, orbit_only, state_row

OVERVIEW_PAGE = "Overview"
POINTING_PAGE = "Pointing budget"
CONTROL_MARGINS_PAGE = "Control margins"
#: The page titles in the list's order: the order of the work.
PAGES = (OVERVIEW_PAGE, POINTING_PAGE, CONTROL_MARGINS_PAGE)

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
        # Copy as CSV: the page's own (the window's Ctrl+Shift+C copies the Budgets page shown).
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


class AttitudeWorkspace(Workspace):
    """The Attitude area's pages: Overview, Pointing budget and Control margins."""

    budgets_edited = Signal(str, object)  # (spacecraft, section): the Pointing budget page's edit
    calculation_requested = Signal(object)
    attitude_requested = Signal(str)  # Edit attitude control: a spacecraft's name

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Attitude", parent)
        self._scenario = None
        self._problems = False
        self._stale = False
        self.overview_page = AttitudeOverviewPage()
        self.pointing_budget_page = PointingBudgetPage()
        self.pointing_page = self.pointing_budget_page.page
        self.overview_item = self.add_page(OVERVIEW_PAGE, self.overview_page)
        self.pointing_item = self.add_page(POINTING_PAGE, self.pointing_budget_page)
        from .control_margins_page import ControlMarginsPage

        self.control_margins_page = ControlMarginsPage()
        self.control_margins_item = self.add_page(CONTROL_MARGINS_PAGE, self.control_margins_page)
        self.overview_page.open_requested.connect(self.show_pointing)
        self.overview_page.attitude_requested.connect(self.attitude_requested)
        self.pointing_budget_page.budgets_edited.connect(self.budgets_edited)
        self.pointing_budget_page.calculation_requested.connect(self.calculation_requested)

    def set_scenario(self, scenario, draft=None, problems: bool = False) -> None:
        """The scenario in the editor: ``scenario`` when it validates, else
        None; ``draft`` as edited, valid or not; ``problems``: an open
        scenario that does not validate. The Overview fills while it shows."""
        self._scenario, self._problems = scenario, problems
        self.pointing_budget_page.set_scenario(scenario, draft)
        self.control_margins_page.set_scenario(scenario)  # its read-out: cheap, no run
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
