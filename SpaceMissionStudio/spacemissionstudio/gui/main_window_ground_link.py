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
"""The main window's part of the ground link: what the section on Run › Run is
about, the run that has a link, and Results › Ground Link (as functions of the
window, as :mod:`.main_window_sweep`)."""

from __future__ import annotations

import logging
import weakref
from datetime import UTC, datetime
from pathlib import Path

from ..schema.base import ScenarioValidationError
from .ground_link_section import LinkRun
from .ground_link_view import GroundLinkResults
from .shell import INSET_INSIDE


def connect(window) -> None:
    """The section on the Run page and the page in Results, for ``window``."""
    me = weakref.ref(window)  # weakly: a lambda holding the window keeps a closed one alive
    section = window.run_page.ground_link
    section.set_run_provider(lambda: _run_of(me()))
    window.scenario_editor.ground_link_editor.set_base_dir_provider(lambda: _base_dir(me()))
    section.how_to_requested.connect(lambda: _show_how_to(me()))
    page = window.ground_link_results
    page.repeat_requested.connect(lambda records, name: _repeat(me(), records, name))


def build_results(window) -> GroundLinkResults:
    page = GroundLinkResults(window)
    page.setProperty(INSET_INSIDE, True)
    page.hide()
    return page


def _show_how_to(window) -> None:
    from .help_dialog import GROUND_LINK_DOCS

    window.open_model_page(GROUND_LINK_DOCS)


def _base_dir(window) -> str | None:
    return str(window._current_path.parent) if window._current_path else None


def _run_of(window) -> LinkRun:
    path = window._current_path
    key = window.scenario_editor.scenario_id or (str(path.resolve()) if path else "")
    try:
        scenario = window.scenario_editor.to_scenario()
    except ScenarioValidationError:
        scenario = None
    return LinkRun(scenario, _base_dir(window),
                   window.run_page.sil_programs() if window.run_mode == "sil" else {}, key)


def choose_settings(window, scenario, sil, plain: bool) -> bool:
    """The link of the run that starts, kept for :func:`worker_options`. False when it cannot run, with the reason in the
    Problems panel."""
    try:
        window._ground_link = _settings_of_run(window, scenario, sil, plain)
    except (ValueError, OSError) as exc:
        window._report_run_problem(f"Cannot run with the ground link: {exc}.", level=logging.WARNING)
        return False
    return True


def worker_options(window) -> dict:
    """The worker's part of it: nothing for a run without a link, so that its worker is built as before."""
    return {} if window._ground_link is None else {"ground_link": window._ground_link}


def follow_run(window) -> None:
    """Run › Run shows what the link does, and while it waits, how to go on."""
    if window._ground_link is None:
        return
    window._run_worker.link_started.connect(window.run_page.ground_live.start)
    if window._live_feed is None:
        window.show_view(window.run_page)


def _settings_of_run(window, scenario, sil, plain: bool):
    """The ``LinkSettings`` of the run that starts, None for a run without a link. ``plain``: a run of the scenario as
    it is; no other kind has one. ValueError when they do not fit."""
    section = window.run_page.ground_link
    if not plain or not section.wanted:
        return None
    from ..sil.trace import new_run_folder

    window._ground_commands_dir = None
    settings = section.settings("later")
    if settings.record_dir is not None:  # beside the traces of a SIL run, else in a folder of its own
        folder = Path(sil[1].trace_dir) if sil is not None and sil[1].trace_dir else new_run_folder(
            scenario.spacecraft[0].name, datetime.now(UTC), commands_folder())
        folder.mkdir(parents=True, exist_ok=True)
        window._ground_commands_dir = str(folder)
        settings = section.settings(str(folder))
    section.remember()
    return settings


def commands_folder() -> Path:
    """Where the runs of the window write the commands that they take; the newest are kept (``sil.trace.KEEP_RUNS``)."""
    return Path.home() / ".spacemissionstudio" / "ground_commands"


def set_results(window, result, run_name: str = "") -> None:
    """Results › Ground Link, while the run shown had a link."""
    page, tabs = window.ground_link_results, window.results_views
    reports = list(result.ground_link) if result is not None else []
    index = tabs.indexOf(page)
    page.set_run(reports, run_name, getattr(window, "_ground_commands_dir", None))
    if reports and index < 0:
        tabs.addTab(page, "Ground Link")
    elif not reports and index >= 0:
        tabs.removeTab(index)  # the widget stays, hidden, as the tab stack's child


def _repeat(window, records: list, run_name: str) -> None:
    window.run_page.ground_link.set_repeat(records, run_name)
    window.set_run_mode("sil" if window._last_run_sil else "single")
    window.show_view(window.run_page)
