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

"""The main window's part of a run with NASA cFS: what the section on Run ›
Run is about, the run that has a cFS, and Results › cFS (as functions of the
window, as :mod:`.main_window_ground_link`)."""

from __future__ import annotations

import logging
import weakref

from ..schema.base import ScenarioValidationError
from .cfs_section import CfsRun
from .cfs_view import CfsResults
from .shell import INSET_INSIDE


def connect(window) -> None:
    """The section on the Run page, for ``window``."""
    me = weakref.ref(window)  # weakly: a lambda holding the window keeps a closed one alive
    section = window.run_page.cfs
    section.set_run_provider(lambda: _run_of(me()))
    window.scenario_editor.cfs_editor.set_base_dir_provider(lambda: _run_of(me()).base_dir)
    section.how_to_requested.connect(lambda: _show_how_to(me()))
    section.switched.connect(lambda: _switched(me()))
    window.run_page.cfs_live.message_wanted.connect(lambda number: show_values_of(me(), number))


def build_results(window) -> CfsResults:
    page = CfsResults(window)
    page.setProperty(INSET_INSIDE, True)
    page.hide()
    return page


def _show_how_to(window) -> None:
    from .help_dialog import CFS_DOCS

    window.open_model_page(CFS_DOCS)


def _switched(window) -> None:
    """The live 3D View needs the run in this process."""
    window.run_page.set_live_view_off("Off: a run with cFS has a process of its own, and the live 3D View cannot follow it."
                                      if window.run_page.cfs.wanted else "")


def _run_of(window) -> CfsRun:
    path = window._current_path
    key = window.scenario_editor.scenario_id or (str(path.resolve()) if path else "")
    try:
        scenario = window.scenario_editor.to_scenario()
    except ScenarioValidationError:
        scenario = None
    plan = window.plan_widget
    return CfsRun(scenario, str(path.parent) if path else None, key, None if plan.is_stale() else plan.plan,
                  window.run_page.sil_programs() if window.run_mode == "sil" else {})


def choose_link(window, plain: bool) -> bool:
    """The link of the run that starts, kept for :func:`worker_options`. ``plain``: a run of the scenario as it is,
    also with a flight software program; no other kind has one. False when it cannot run, with the reason in the Problems panel."""
    section = window.run_page.cfs
    window._cfs_link = None
    if not plain or not section.wanted:
        return True
    try:
        if window.run_page.ground_link.wanted:
            raise ValueError("a run of the window has either cFS or a ground link. Turn one of them off on Run › Run. A ground "
                             "tool can get a copy of the messages for cFS")
        window._cfs_link = section.settings()
    except ValueError as exc:
        window._report_run_problem(f"Cannot run with cFS: {exc}.", level=logging.WARNING)
        return False
    section.remember()
    return True


def worker_options(window) -> dict:
    """The worker's part of it: nothing for a run without cFS, so that its worker is built as before."""
    return {} if window._cfs_link is None else {"cfs": window._cfs_link}


def follow_run(window) -> None:
    """Run › Run shows what the link does."""
    if window._cfs_link is None:
        return
    worker, live = window._run_worker, window.run_page.cfs_live
    live.start(window._cfs_link)
    worker.cfs_started.connect(live.set_software)
    worker.cfs_seen.connect(live.show_seen)
    window.show_view(window.run_page)


def show_values_of(window, message_id) -> None:
    """The live view shows the values of another message."""
    if window._run_worker is not None:
        window._run_worker.cfs_message = message_id


def set_results(window, result, run_name: str = "") -> None:
    """Results › cFS, while the run shown had one."""
    page, tabs = window.cfs_results, window.results_views
    report = result.cfs if result is not None else None
    index = tabs.indexOf(page)
    page.set_run(report, run_name)
    if report is not None and index < 0:
        tabs.addTab(page, "cFS")
    elif report is None and index >= 0:
        tabs.removeTab(index)  # the widget stays, hidden, as the tab stack's child
