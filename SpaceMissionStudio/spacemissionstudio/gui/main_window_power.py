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
slice P-1): the area on the rail (``MainWindow.add_workspace_area``), the
Budgets area's Power page shared with it, and where its buttons lead. The
pages are in :mod:`gui.power_workspace`.

Kept out of ``main_window.py``, so the window gains a call to build the
area, one to put it on the rail, and one each to give it the scenario and
the run (the other subject workspaces add theirs beside them).
"""

from __future__ import annotations

import weakref

from .power_workspace import PowerWorkspace
from .problem_location import SPACECRAFT, ProblemLocation


def build_power_area(window) -> PowerWorkspace:
    """The Power area's pages for ``window`` (a ``MainWindow``), with the
    Budgets area's Power page shared: call it once ``budgets_views`` is
    built, before the first scenario reaches the window."""
    workspace = PowerWorkspace()
    workspace.share_budget(window.budgets_views)
    # Weakly: a lambda holding the window would keep a closed window alive (test_the_window_is_freed...).
    me = weakref.ref(window)
    workspace.edit_requested.connect(lambda name: me() is not None and show_power_fields(me(), name))
    workspace.equipment_requested.connect(window.show_budgets)
    return workspace


def add_power_area(window) -> None:
    """The Power area on ``window``'s rail (call it in or after
    ``_fill_areas``, once the screens are in their areas)."""
    workspace = window.power_workspace
    window.add_workspace_area("power", workspace)
    workspace.tree.currentItemChanged.connect(window._refresh_breadcrumbs)


def show_power_fields(window, name: str) -> bool:
    """Spacecraft ``name``'s power system in the Scenario area (Edit power
    system): its form at the power fields. False when there is no such
    spacecraft or its form cannot show them."""
    editor = window.scenario_editor
    window._show_scenario_editor()
    if editor.json_mode and not editor.set_json_mode(False):
        return False  # the JSON text does not apply: its banner says why
    return editor.show_field(ProblemLocation(SPACECRAFT, name, "power"))
