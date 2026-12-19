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
"""The Thermal area's workflow (thermal coherence review S2, TC-07/08/09):
its strip, its next step, the solves kept for the session, and the editor
shown there.

Part of :class:`gui.main_window.MainWindow` (a mixin of it, as
:mod:`gui.main_window_run_views`): it uses the window's attributes. The
widgets are in :mod:`gui.thermal_workspace`, the kept solves in
:mod:`gui.thermal_solves`."""

from __future__ import annotations

import weakref

from PySide6.QtCore import QEvent, QObject, QTimer

from .feedback import show_toast
from .thermal_solves import SolveStore
from .thermal_workspace import workflow

#: Run and solve: the run that solves once it is on the thermal page ("Run 5").
_RUN_PREFIX = "Run "


def _run_number(name: str) -> int | None:
    """5 for "Run 5", None for anything else."""
    text = name.removeprefix(_RUN_PREFIX)
    return int(text) if name.startswith(_RUN_PREFIX) and text.isdigit() else None


class _StateWatch(QObject):
    """Calls ``callback`` (a bound method, held weakly: the window must be
    freed once closed) when ``widget`` is turned on or off or its tooltip
    changes (the thermal page's Solve, which says why it is off)."""

    def __init__(self, widget, callback) -> None:
        super().__init__(widget)
        self._callback = weakref.WeakMethod(callback)
        widget.installEventFilter(self)

    def eventFilter(self, _watched, event) -> bool:  # noqa: N802 -- Qt API name
        if event.type() in (QEvent.Type.EnabledChange, QEvent.Type.ToolTipChange):
            callback = self._callback()
            if callback is not None:
                callback()
        return False


class ThermalMixin:
    """The Thermal area's workflow, for :class:`gui.main_window.MainWindow`."""

    def _wire_thermal_workspace(self) -> None:
        """Connect the Thermal area to the scenario editor, the thermal page
        and the run (called once both are built)."""
        workspace, page = self.thermal_workspace, self.thermal_widget
        self.thermal_solves = SolveStore()
        self._thermal_solve_after = ""  # Run and solve: the run ("Run 5") that solves when the page has it
        self._thermal_findings = (None, 0)  # (the analysis counted, its findings)
        self._thermal_strip_timer = QTimer(self)
        self._thermal_strip_timer.setSingleShot(True)
        self._thermal_strip_timer.setInterval(0)  # [ms] once per turn of the event loop, however many changes
        self._thermal_strip_timer.timeout.connect(self._refresh_thermal_strip)
        # A page cleared shows its kept solve a turn later. A timer of the window's own, not
        # QTimer.singleShot with a bound method: a shot not yet fired held the window alive.
        self._thermal_kept_timer = QTimer(self)
        self._thermal_kept_timer.setSingleShot(True)
        self._thermal_kept_timer.setInterval(0)  # [ms]
        self._thermal_kept_timer.timeout.connect(self._show_kept_thermal_solve)
        workspace.set_form_provider(self.scenario_editor.thermal_form)
        workspace.solve_shown.connect(self._show_thermal_solve_part)
        workspace.results_shown.connect(self._show_thermal_results_part)
        workspace.spacecraft_picked.connect(self._on_thermal_spacecraft_picked)
        workspace.add_spacecraft_requested.connect(self._add_spacecraft_from_thermal)
        workspace.strip.action_requested.connect(self.do_thermal_step)
        workspace.strip.restore_requested.connect(self.restore_thermal_solve)
        page.analysis_changed.connect(self._on_thermal_analysis_changed)
        page.problems_changed.connect(self._thermal_strip_later)
        page.spacecraft_combo.currentTextChanged.connect(self._on_thermal_page_spacecraft)
        self._thermal_solve_watch = _StateWatch(page.solve_button, self._thermal_strip_later)
        if hasattr(page, "solve_state_changed"):  # the Solve monitor's (review slice S1)
            page.solve_state_changed.connect(self._thermal_strip_later)
        self._thermal_strip_later()

    def _thermal_strip_later(self, *_args) -> None:
        if hasattr(self, "_thermal_strip_timer"):
            self._thermal_strip_timer.start()

    def _on_thermal_area_left(self, area_id: str) -> None:
        """Another area shown: the thermal editor goes back to its
        spacecraft form, where the Scenario Editor and Problems find it."""
        if area_id != "thermal":
            self.thermal_workspace.release_editor()

    # -- the strip -------------------------------------------------------------------------------------------------

    def _refresh_thermal_strip(self) -> None:
        """The strip says where the thermal work stands now (TC-08); Run
        and solve solves once its run is on the thermal page."""
        workspace, page = self.thermal_workspace, self.thermal_widget
        state = page.page_state()
        analysis = page.analysis
        if self._thermal_findings[0] is not analysis:
            self._thermal_findings = (analysis, len(analysis.findings()) if analysis is not None else 0)
        self._solve_after_run(state)
        run_action = getattr(self, "run_action", None)
        can_run = run_action is not None and run_action.isEnabled()
        steps, next_step = workflow(workspace.scenario(), workspace.picked_spacecraft(), state,
                                    self._thermal_findings[1], can_run,
                                    "Off: Run cannot start now. The top bar's Run says why.",
                                    problems=workspace.problems())
        kept = self.thermal_solves.kept(self._open_serial)
        workspace.set_workflow(steps, next_step, kept, next((k for k in kept if k.analysis is analysis), None))

    def _solve_after_run(self, state: dict) -> None:
        """Run and solve: its run is on the thermal page, so solve it there
        (a later run ends the wait: that run failed or was another mode)."""
        wanted = self._thermal_solve_after
        if not wanted or state["solving"]:
            return
        shown, waited = _run_number(state["run"] or ""), _run_number(wanted)
        if state["run"] == wanted and state["has_run"] and not state["cases"]:
            self._thermal_solve_after = ""
            if state["can_solve"]:
                self.shell.show_area("thermal")
                self.thermal_workspace.tree.setCurrentItem(self.thermal_workspace.solve_item)
                self.thermal_widget.solve()
            else:
                show_toast(self, f"{wanted} is done, but Solve is off: {state['off_reason'] or 'see the thermal page'}",
                           kind="warning")
        elif shown is not None and waited is not None and shown > waited:
            self._thermal_solve_after = ""

    def do_thermal_step(self, key: str) -> None:
        """The strip's next step ``key`` (thermal_workspace.NextStep.key)."""
        workspace, page = self.thermal_workspace, self.thermal_widget
        if key == "problems":
            self.show_problems()
        elif key == "add_spacecraft":
            self._add_spacecraft_from_thermal()
        elif key == "full_attitude":
            self.scenario_editor._on_attitude_mode_requested()  # the Thermal model section's own button does this
        elif key == "edit":
            workspace.show_model()
        elif key in ("show_solve", "solve"):
            workspace.tree.setCurrentItem(workspace.solve_item)
            if key == "solve" and page.solve_button.isEnabled():
                page.solve()
        elif key == "results":
            workspace.tree.setCurrentItem(workspace.analysis_item)
        elif key == "run_and_solve":
            if self.run_action.isEnabled():
                self._thermal_solve_after = f"{_RUN_PREFIX}{self.run_history.next_number}"
                self.run_action.trigger()
        self._thermal_strip_later()

    def _add_spacecraft_from_thermal(self) -> None:
        """Scenario › Spacecraft, where a spacecraft is added."""
        self.shell.show_area("scenario")
        self.scenario_editor.page_tree.show_page(self.scenario_editor.spacecraft_page)

    # -- the thermal page's parts ---------------------------------------------------------------------------------

    def _show_thermal_solve_part(self) -> None:
        """Thermal › Solve: the page shows its solve (the Solve monitor, when
        the page has one). Before any solve the monitor is empty, so the page
        keeps what it shows: its Solve button or the results."""
        page = self.thermal_widget
        show, monitor = getattr(page, "show_monitor", None), getattr(page, "monitor", None)
        if show is not None and monitor is not None and (monitor.running or monitor.started_utc is not None):
            show()

    def _show_thermal_results_part(self) -> None:
        """Thermal › Results or Studies: the page shows its results."""
        show = getattr(self.thermal_widget, "show_results", None)
        if show is not None:
            show()

    def _on_thermal_spacecraft_picked(self, name: str) -> None:
        """Model's spacecraft is the thermal page's too, when the run has it."""
        combo = self.thermal_widget.spacecraft_combo
        if name and combo.currentText() != name and combo.findText(name) >= 0 and \
                not self.thermal_widget.page_state()["solving"]:
            combo.setCurrentIndex(combo.findText(name))
        self._thermal_strip_later()

    def _on_thermal_page_spacecraft(self, name: str) -> None:
        if name and name != self.thermal_workspace.picked_spacecraft():
            self.thermal_workspace.model_page.pick(name)

    # -- the kept solves (TC-09) -----------------------------------------------------------------------------------

    def _on_thermal_analysis_changed(self, analysis, _result) -> None:
        """A solve shown is kept; a page cleared shows the solve kept for
        its run and spacecraft, if there is one."""
        if analysis is not None:
            snapshot = self.thermal_widget.solve_snapshot()
            if snapshot is not None:
                self.thermal_solves.keep(snapshot, self._open_serial)
        else:
            self._thermal_kept_timer.start()
        self._thermal_strip_later()

    def _show_kept_thermal_solve(self) -> None:
        page = self.thermal_widget
        state = page.page_state()
        if state["solving"] or state["cases"] or state["result"] is None:
            return
        snapshot = self.thermal_solves.find(state["result"], state["spacecraft"], self._open_serial)
        if snapshot is not None:
            page.restore_solve(snapshot)

    def restore_thermal_solve(self, snapshot) -> bool:
        """Kept solves: ``snapshot`` on the thermal page again, with its run,
        then Thermal › Results."""
        if not self.thermal_widget.restore_solve(snapshot):
            show_toast(self, f"Could not show the solve of {snapshot.run_name}: a solve is running, or its "
                             "spacecraft is not in that run", kind="warning")
            return False
        self.shell.show_area("thermal")
        self.thermal_workspace.tree.setCurrentItem(self.thermal_workspace.analysis_item)
        show_toast(self, f"Showing the kept solve of {snapshot.spacecraft} on {snapshot.run_name}. Solve again "
                         "solves on that run.", kind="info")
        return True
