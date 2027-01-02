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
"""The main window's side of solving for values (UXR-S6 part 2): the
Solve run mode, Results › Solve and what its buttons do. The pages are in
:mod:`gui.solve_editor` and :mod:`gui.solve_results_widget`.

Kept out of ``main_window.py``: the window builds the page
(:func:`build_solve_results`), and its Run, Cancel and close call the
functions here. A solve runs as a sweep does: one at a time, with the
window's progress strip and Cancel, and nothing else runs meanwhile.
"""

from __future__ import annotations

import logging

from PySide6.QtWidgets import QFileDialog

from ..schema.command import script_blocks
from ..schema.scenario import ScenarioValidationError
from .feedback import report, show_toast
from .solve_results_widget import SolveResultsWidget, SolveWorker

_logger = logging.getLogger("spacemissionstudio.run")


def build_solve_results(window) -> SolveResultsWidget:
    """Results › Solve for ``window``: a tab while it has a solve to show or
    the scenario has a solve section (:func:`update_solve_tab`)."""
    widget = SolveResultsWidget(window)
    widget.hide()
    widget.apply_requested.connect(window.on_apply_solved_values)
    widget.export_requested.connect(window.on_export_solve_json)
    return widget


def update_solve_tab(window, scenario=None) -> None:
    """Results › Solve is shown while it has a solve or the scenario has one."""
    widget = window.solve_results_widget
    wanted = widget.scenario is not None or (scenario is not None and getattr(scenario, "solve", None) is not None)
    index = window.results_views.indexOf(widget)
    if wanted and index < 0:
        window.results_views.addTab(widget, "Solve")
    elif not wanted and index >= 0:
        window.results_views.removeTab(index)  # the widget stays, hidden, as the tab stack's child


def show_solve_tab(window, show=None) -> None:
    """Results › Solve in view, through ``show`` when given (MainWindow._show_run_view)."""
    if window.results_views.indexOf(window.solve_results_widget) < 0:
        window.results_views.addTab(window.solve_results_widget, "Solve")
    (show or window.show_view)(window.solve_results_widget)


def run_solve(window) -> None:
    """Run, in Solve mode: find the values of the scenario's solve section,
    listing each run in Results › Solve as it ends."""
    try:
        scenario = window.scenario_editor.to_scenario()
    except ScenarioValidationError as exc:
        window._cannot_run(exc)
        return
    if scenario.solve is None:
        window._report_run_problem("This scenario has no solve: turn it on and add a variable and a goal on "
                                   "Scenario › Solve, then Run.", level=logging.WARNING)
        window.show_view(window.scenario_editor.solve_page)
        return
    if not window._confirm_not_flyable():
        return
    blocks = script_blocks(scenario.mission_sequence)
    if blocks and not window._confirm_script_blocks(blocks):
        return
    window._start_busy("Solve: run 1...", determinate=False)
    window._show_run_going("Solve")
    from .main_window_support import _retire_worker

    _retire_worker(window, window._solve_worker)
    window._last_run_scenario = scenario
    window.solve_results_widget.start(scenario)
    show_solve_tab(window)
    model_base_dir = str(window._current_path.parent) if window._current_path is not None else None
    worker = SolveWorker(scenario, allow_scripts=bool(blocks), model_base_dir=model_base_dir)
    worker.try_done.connect(window._on_solve_try_done)
    worker.finished_ok.connect(window._on_solve_finished)
    worker.failed.connect(window._on_solve_failed)
    window._solve_worker = worker
    _logger.info("Solve started: %s, %d variable(s), %d goal(s)", scenario.name, len(scenario.solve.variables),
                 len(scenario.solve.goals))
    worker.start()


def on_try_done(window, attempt) -> None:
    outcome = "failed" if attempt.error else f"largest miss {attempt.worst:.3g} tolerance(s)"
    window.run_progress.set_phase(f"Solve: run {attempt.number} ({attempt.kind}): {outcome}")
    window.solve_results_widget.add_try(attempt)


def on_finished(window, result) -> None:
    """The solve ended (or was cancelled): Results › Solve shows the best run."""
    from ..engine import solve

    scenario = window._last_run_scenario
    if result.status == solve.CANCELLED:
        window._stop_busy("Solve cancelled.", "cancelled", "Cancelled")
        window._report_run_problem("Solve cancelled; Results › Solve shows the best run so far.", level=logging.INFO)
        outcome = "cancelled"
    elif result.status == solve.MET:
        window._stop_busy(f"Solve complete: every goal met ({len(result.tries)} runs).", "done", "Done")
        show_toast(window, "Solve complete: every goal is met. Apply solved values writes them into the scenario.")
        outcome = "done"
    else:
        window._stop_busy("Solve stopped: the goals are not met.", "failed", "Goals not met")
        window._report_run_problem(f"Solve stopped without meeting every goal: {result.reason}.",
                                   level=logging.WARNING)
        outcome = "partial"
    window._add_history_extra(outcome, "Solve", result.reason)
    try:
        window.solve_results_widget.show_result(result, scenario)
        show_solve_tab(window, window._show_run_view)
    except Exception:  # noqa: BLE001 -- the solve itself DID finish; never hide that behind a GUI bug
        logging.getLogger(__name__).exception("Solve finished, but showing it failed")


def on_failed(window, message: str) -> None:
    window._stop_busy("Solve failed.", "failed", "Failed")
    window._report_run_problem(f"Solve not run: {message}")
    window._add_history_extra("failed", "Solve", message)


def apply_solved_values(window) -> None:
    """Apply solved values: the values found go into the edited scenario as
    one edit (Undo takes it back, decision TG-5)."""
    widget = window.solve_results_widget
    if widget.result is None:
        return
    count = window.scenario_editor.apply_solved_values(widget.result.values)
    if count is None:
        report(window, "Not applied: the scenario no longer has the solve's variables (renamed or removed "
                       "since the solve).", kind="warning")
        return
    show_toast(window, f"Applied {count} solved value(s) to the scenario. Undo: Ctrl+Z.")


def export_solve_json(window) -> None:
    """Export JSON...: the solve record (ICD 5.3.3.14)."""
    from ..commands.solve import _write_json

    widget = window.solve_results_widget
    if widget.result is None:
        return
    path, _filter = QFileDialog.getSaveFileName(window, "Export solve", "solve.json", "JSON (*.json)")
    if not path:
        return
    try:
        _write_json(path, widget.result, window._unchanged_file_record() or {})
    except OSError as exc:
        report(window, f"Not exported: {exc}", kind="error")
        return
    show_toast(window, f"Exported the solve's {len(widget.result.tries)} runs to {path}")
