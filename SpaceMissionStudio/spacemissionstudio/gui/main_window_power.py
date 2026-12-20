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
"""The main window's side of the Power area (workspaces review 2026-12,
slices P-1 to P-4, X-1): the area on the rail
(``MainWindow.add_workspace_area``), its Power budget (the Budgets area's
page until X-1), the borrowed Power section,
the Results page's plots and events, and where its buttons lead. The pages
are in :mod:`gui.power_workspace`.

Kept out of ``main_window.py``, so the window gains a call to build the
area, one to put it on the rail, and one each to give it the scenario and
the run (the other subject workspaces add theirs beside them).
"""

from __future__ import annotations

import weakref

from .power_workspace import AREA_ID, PowerWorkspace
from .workspace_kit import add_plots_page


def build_power_area(window) -> PowerWorkspace:
    """The Power area's pages for ``window`` (a ``MainWindow``): call it
    before the first scenario reaches the window."""
    workspace = PowerWorkspace()
    workspace.calculation_requested.connect(window.show_calculation)
    workspace.equipment_requested.connect(window.show_budgets)
    return workspace


def add_power_area(window) -> None:
    """The Power area on ``window``'s rail (call it in or after
    ``_fill_areas``, once the screens are in their areas)."""
    workspace = window.power_workspace
    me = weakref.ref(window)  # weakly: a lambda holding the window keeps a closed one alive
    workspace.borrower.set_form_provider(window.scenario_editor.section_form)
    window.shell.area_changed.connect(workspace.borrower.on_area_changed)
    window.shell.area_changed.connect(workspace.refresh_if_stale)  # its pages filled when shown (X-1)
    workspace.add_spacecraft_requested.connect(lambda: me() is not None and _add_spacecraft(me()))
    results = workspace.results_page
    add_plots_page(window.plots_share, results.plots_page)
    results.events_page.follow(window.event_timeline_widget)
    results.events_page.set_time_cursor(window.time_cursor)
    results.events_page.calculation_requested.connect(window.show_calculation)
    results.events_page.run_requested.connect(window.on_run)
    window.model_analyses_views.append(workspace.shading_view)
    workspace.shading_view.calculation_requested.connect(window.show_calculation)
    window.add_workspace_area(AREA_ID, workspace)
    workspace.tree.currentItemChanged.connect(window._refresh_breadcrumbs)


def _add_spacecraft(window) -> None:
    """Scenario › Spacecraft, where a spacecraft is added (Power system's empty state)."""
    window.shell.show_area("scenario")
    window.scenario_editor.page_tree.show_page(window.scenario_editor.spacecraft_page)
