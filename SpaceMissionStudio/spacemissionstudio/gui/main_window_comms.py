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
"""The Comms area in the main window (workspaces review 2026-12, slice
C-1): :func:`add_comms_area` builds the workspace
(:mod:`gui.comms_workspace`), puts it on the rail
(``MainWindow.add_workspace_area``) and connects it, so the window's own
module gets one line.

* The Scenario tree's Ground stations and Links pages move in while the
  Comms area shows and go back when another area shows
  (:class:`.comms_workspace.BorrowedScenarioPage`).
* The Overview and the Link budget page read the scenario when the area
  shows, and 250 ms after the scenario changes while it shows (design
  rule 6): an area no one looks at costs nothing.
* Tools › Link budget at a geometry... and Results › Dashboard's What
  if... open Comms › Link budget (``MainWindow.on_link_budget``).
* Spacecraft radio and data borrows the form's Communications section
  (slice C-2); Results takes the Results Plots view, the Timeline's
  events, the run (Link margins) and the model analyses' antenna
  obstruction table (slice C-3).
"""

from __future__ import annotations

import functools
import weakref

import shiboken6
from PySide6.QtCore import QObject, QTimer

from ..schema.scenario import ScenarioValidationError
from .comms_workspace import AREA_ID, CommsWorkspace
from .link_budget_window import LinkBudgetPage
from .workspace_kit import add_plots_page

REFRESH_MS = 250  # [ms] after the last change, the area reads the scenario again (design rule 6)


class CommsWiring(QObject):
    """The Comms area's connections to the window. It keeps the window
    weakly (a closed window is freed) and is the workspace's child."""

    def __init__(self, window, workspace: CommsWorkspace) -> None:
        super().__init__(workspace)
        self._window = weakref.ref(window)
        self.workspace = workspace
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self.refresh)

    def window(self):
        window = self._window()
        return window if window is not None and shiboken6.isValid(window) else None

    def shown(self) -> bool:
        window = self.window()
        return window is not None and window.shell.current_area() == AREA_ID

    def on_area_changed(self, area_id: str) -> None:
        """The Scenario pages here while the area shows, back otherwise."""
        if area_id == AREA_ID:
            self.workspace.borrow()
            self.refresh()
        else:
            self._timer.stop()
            self.workspace.release()

    def on_scenario_changed(self, *_args) -> None:
        """The scenario was edited or opened: read again soon, while shown."""
        if self.shown():
            self._timer.start()

    def refresh(self) -> None:
        """The Overview and the Link budget page from the scenario now."""
        self._timer.stop()
        window = self.window()
        if window is None:
            return
        scenario, problems, names, draft = None, False, [], None
        if window.scenario_open:
            try:
                scenario = window.scenario_editor.to_scenario()
            except ScenarioValidationError:
                problems, draft = True, window.scenario_editor.draft_scenario()
            names = [config.name for config in window.scenario_editor.spacecraft_list.to_list()]
        self.workspace.set_scenario(scenario, problems, names, draft)

    def add_spacecraft(self) -> None:
        """Scenario › Spacecraft, where a spacecraft is added (the radio page's empty state)."""
        window = self.window()
        if window is not None:
            window.shell.show_area("scenario")
            window.scenario_editor.page_tree.show_page(window.scenario_editor.spacecraft_page)

    def edit_station(self, row: int) -> None:
        """A station's Edit (or Add) on the borrowed Ground stations page:
        its form is a node of the Scenario tree, so the Scenario area shows
        first (the page goes back there with it)."""
        window = self.window()
        if window is None:
            return
        if self.workspace.stations_page.holds():
            window.shell.show_area("scenario")
        window.scenario_editor.show_station(row)


def add_comms_area(window) -> CommsWorkspace:
    """The Comms area on ``window``'s rail, connected (module docstring).
    Call it once the window's screens are built (``_fill_areas``)."""
    editor = window.scenario_editor
    link_budget = LinkBudgetPage()
    link_budget.calculation_requested.connect(window.show_calculation)
    # The model choice on the page reads and writes the project configuration (slice TR-R4-20).
    link_budget.set_configuration(editor.assumptions_page)
    link_budget.configuration_edited.connect(editor.reread_configuration)
    workspace = CommsWorkspace(editor.ground_station_page, editor.links_page, link_budget)
    wiring = CommsWiring(window, workspace)
    workspace.wiring = wiring
    workspace.budgets_edited.connect(window._on_budgets_edited)
    window.comms_workspace = workspace
    window._link_budget_window = link_budget  # Tools › Link budget at a geometry... (FA-13) shows it
    window.add_workspace_area(AREA_ID, workspace)
    window.shell.area_changed.connect(wiring.on_area_changed)
    editor.problems_changed.connect(wiring.on_scenario_changed)  # after every validation: edits and opens
    editor.ground_station_list.set_edit_handler(wiring.edit_station)
    workspace.borrower.set_form_provider(editor.section_form)
    window.shell.area_changed.connect(workspace.borrower.on_area_changed)
    workspace.add_spacecraft_requested.connect(wiring.add_spacecraft)
    results = workspace.results_page
    add_plots_page(window.plots_share, results.plots_page)
    results.events_page.follow(window.event_timeline_widget)
    results.events_page.set_time_cursor(window.time_cursor)
    results.events_page.calculation_requested.connect(window.show_calculation)
    results.events_page.run_requested.connect(window.on_run)
    # partial of the Timeline's method, not a lambda holding the window (test_a_closed_window_is_freed)
    workspace.sun_outage_page.events_changed.connect(functools.partial(window.event_timeline_widget.set_extra_events,
                                                                       source="sun outage"))
    workspace.sun_outage_page.run_requested.connect(window.on_run)
    window.model_analyses_views.append(workspace.obstruction_view)
    workspace.obstruction_view.calculation_requested.connect(window.show_calculation)
    workspace.tree.currentItemChanged.connect(window._refresh_breadcrumbs)
    if window.shell.current_area() == AREA_ID:
        wiring.on_area_changed(AREA_ID)
    return workspace
