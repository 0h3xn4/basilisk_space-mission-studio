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
"""Running: the run mode, starting, cancelling and ending a run, its progress and Monte Carlo batches.

Part of :class:`gui.main_window.MainWindow` (a mixin of it, audit 2026-12 CQ-08):
the methods moved here unchanged and use the window's attributes as before."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QMessageBox
from datetime import UTC
from datetime import datetime
from pathlib import Path
import dataclasses
import hashlib
import logging
import time

from .. import network
from .. import output_provenance
from . import main_window_cfs, main_window_ground_link, preferences
from ..engine import monte_carlo_results
from ..engine.findings import not_flyable
from ..engine.findings import results_affected
from ..engine.live_view import LiveFeed
from ..engine.series_names import device_column_labels
from ..engine.series_names import featured_series
from ..schema.command import runs_sequence
from ..schema.command import script_blocks
from ..schema.scenario import ScenarioValidationError
from .feedback import report
from .feedback import show_toast
from .monte_carlo_process import ADDING_FOLDER
from .run_worker import MonteCarloWorker
from .run_worker import RunWorker
from .main_window_support import (_DEBUG_PAUSED, _DEBUG_RUNNING, _NO_DEBUG_RUN, _NO_RUN_GOING, _NO_SCENARIO_OPEN, _RUN_CANCELLING, _RUN_END_STEP_MS, _is_template,
                                 _RUN_GOING, _duration_text, _logger, _retire_worker, _run_logger,
                                 _with_log_file_hint, events_summary)


class RunMixin:
    """Running: the run mode, starting, cancelling and ending a run, its progress and Monte Carlo batches."""

    # -- run-in-progress feedback -------------------------------------------
    def _set_running(self, running: bool) -> None:
        """Disables every Run-menu action while ANY run (single or Monte
        Carlo) is in flight -- previously only the action that started the
        run was disabled, so e.g. Run Monte Carlo could be triggered while a
        single run's worker was still using ``self._run_worker``, silently
        losing track of it. One run at a time.
        """
        self._running = running
        if hasattr(self, "stale_results_banner"):
            self._apply_stale_banner()
        pipeline = getattr(self, "pipeline_view", None)
        if pipeline is not None:
            pipeline.hold(running)  # no build before a run while one is going (TR-R2-17)
        needs_scenario = {self.live_plot_action, *self.run_mode_group.actions()}  # and none is open: disabled
        for action in (self.live_plot_action, self.check_kernels_action, *self.run_mode_group.actions()):
            reason = (_RUN_GOING if running else
                      _NO_SCENARIO_OPEN if not self._scenario_open and action in needs_scenario else "")
            self.commands.set_available(self.commands.command_of(action).id, reason)
        if getattr(self, "run_mode_button", None) is not None:
            self.run_mode_button.setEnabled(not running and self._scenario_open)
        self._refresh_run_command()

    def _run_blocker(self) -> str:
        """Why Run cannot start now, or "" when it can (UI audit UI-55): a
        run going, no scenario open, or an error in the scenario."""
        if getattr(self, "_running", False):
            return _RUN_GOING
        if not self._scenario_open:
            return _NO_SCENARIO_OPEN
        if any(severity == "error" for severity, _text in self.scenario_editor.problems):
            return "The scenario has an error. The Problems panel (Ctrl+J) says what to fix."
        return ""

    def _refresh_run_command(self) -> None:
        """Run enabled only when a run can start, else disabled with the
        reason in its tooltip and palette entry; the empty states' Run
        buttons follow it. A disabled Run is not drawn in the accent."""
        if not hasattr(self, "commands") or "run.run" not in self.commands:
            return  # still being built
        reason = self._run_blocker()
        self.commands.set_available("run.run", reason)
        for button in self._empty_run_buttons():
            button.setEnabled(not reason)
            button.setToolTip(reason or self.run_action.toolTip())
        self._refresh_run_case_command()

    def _empty_run_buttons(self) -> tuple:
        """The Run buttons of the run views' empty states: they follow Run
        (none while only the first screen is built, START-1)."""
        if self._building_first_screen():
            return ()
        return (self.history_view.empty_run_button, self.results_overview.empty_run_button,
                self.results_widget.empty_run_button, self.mission_view_widget.empty_run_button,
                self.mission_view_widget.ground_map.empty_run_button, self.event_timeline_widget.empty_run_button,
                self.compare_widget.empty_run_button, self.mission_dashboard_widget.empty_run_button,
                self.pipeline_view.empty_run_button)

    def _show_mission_sequence(self) -> None:
        """Results › Output's empty state: Scenario › Mission sequence, where a Report step is added."""
        self.show_view(self.scenario_editor.mission_sequence_page)

    def _refresh_run_case_command(self) -> None:
        """Run this case: enabled when a case of an orbit batch is picked and
        a run can start, else disabled with the reason (UI audit UI-55)."""
        if not hasattr(self, "commands") or "run.monte_carlo_case" not in self.commands or \
                self._building_first_screen():
            return  # still being built
        reason = self.monte_carlo_results_widget.case_unavailable() or self._run_blocker()
        self.commands.set_available("run.monte_carlo_case", reason)

    def _start_busy(self, message: str, determinate: bool = False, cancellable: bool = True,
                    cancel_note: str = "") -> None:
        """A run starts: the progress strip shows ``message`` until the run
        reports its phase; its bar is busy until the run reports a fraction
        (``determinate``: it starts at 0 %)."""
        self.finish_run_end()  # the last run's views, before this one's
        self._run_open_serial = self._open_serial  # the run belongs to the scenario open now
        self._set_running(True)
        self._busy_elapsed.start()
        self._run_started_at = datetime.now(UTC)
        self.run_progress.start(message.rstrip("."), cancellable=cancellable, cancel_note=cancel_note)
        if determinate:
            self.run_progress.set_fraction(0.0)
        self._busy_timer.start()
        self._run_started_s = time.monotonic()
        self.run_chip.set_state("running", "Running")
        self.run_chip.hide()  # the job beside it says the same, with its bar
        self.statusBar().showMessage(message)

    def _show_run_going(self, run_name: str) -> None:
        """The top bar says that ``run_name`` ("Run 4") is going, not the
        state of the run before it (audit 2026-12 UX-05);
        :meth:`_stop_busy` puts the run's end in its place."""
        if self._header_before_run is None:
            self._header_before_run = self.top_bar.last_run
        self.top_bar.set_last_run(f"{run_name} running since {time.strftime('%H:%M %Z')}")

    def _forget_shown_run(self) -> None:
        """New or Open: the run state and the thermal solve of the scenario
        before go from the chips and the top bar (audit 2026-12 UX-05: a new
        scenario said "Run 6: done"). Not while a run goes: it keeps its own
        state."""
        if getattr(self, "_running", False):
            return
        earlier = bool(self._listed_runs())  # an opened scenario's earlier runs are in Run › History
        self.run_chip.set_state("idle", "No run shown" if earlier else "No run yet")
        self._header_before_run = None
        self.top_bar.set_last_run("no run shown" if earlier else "")
        if not self.thermal_widget.page_state()["solving"]:
            self.thermal_chip.hide()  # the solve was the other scenario's

    def _stop_busy(self, message: str, chip_state: str = "idle", chip_text: str = "Ready",
                   run_name: str = "") -> None:
        """End the busy state; the chip shows ``chip_state``, the top bar the
        run's start time and length when it ran. ``run_name`` ("Run 2")
        names a run that is kept (U-22)."""
        if self._header_before_run is not None:  # the "running" text goes, also when the job ends with no state
            self.top_bar.set_last_run(self._header_before_run)
            self._header_before_run = None
        self.last_run_seconds = None
        if self._run_started_s is not None:
            seconds = time.monotonic() - self._run_started_s
            self.last_run_seconds = seconds
            if chip_state in ("done", "failed", "cancelled", "problems"):
                chip_text = (f"{chip_text} in {_duration_text(seconds)}" if chip_state in ("done", "problems")
                             else chip_text)
                if run_name:
                    chip_text = f"{run_name}: {chip_text[0].lower()}{chip_text[1:]}"
                state = "done with problems" if chip_state == "problems" else chip_state  # HF-01
                self.top_bar.set_last_run(f"{run_name + ' at ' if run_name else 'last run '}"
                                          f"{time.strftime('%H:%M %Z')}, {state}, {_duration_text(seconds)}")
            self._run_started_s = None
        self.run_chip.set_state(chip_state, chip_text)
        self.run_chip.setVisible(self._scenario_open)  # the run state of no scenario says nothing (UI audit B8)
        self._set_running(False)
        self.commands.set_available("run.cancel", _NO_RUN_GOING)
        self._busy_timer.stop()
        self._mc_poll.stop()
        self.run_progress.finish()
        self.run_page.ground_live.stop()
        self.run_page.cfs_live.stop()
        self.statusBar().showMessage(message)
        self._tell_run_ended(chip_state)

    def _report_run_problem(self, text: str, view=None, level: int = logging.ERROR) -> None:
        """A run could not start, or went wrong (U-23, U-39): written to the
        Log (where it stays), said in a toast and the status bar, and the view
        where it is dealt with opened. No message box: those are kept for
        confirming what cannot be undone. ``run_problems`` keeps the texts."""
        self.run_problems.append(text)
        _logger.log(level, "%s", text)
        first = text.strip().splitlines()[0] if text.strip() else text
        short = first if len(first) <= 160 else first[:157] + "..."
        kind = "error" if level >= logging.ERROR else "warning" if level >= logging.WARNING else "info"
        show_toast(self, short, kind=kind, duration_ms=6000, logged=True)  # logged above, the status bar below
        self.statusBar().showMessage(first)
        if view is not None:
            self.show_view(view)

    def _cannot_run(self, exc: Exception) -> None:
        """The scenario is not valid: say so, and open the problem at its field."""
        text = self.scenario_editor.problem_display(str(exc))
        self._report_run_problem(f"Cannot run: {text}", level=logging.WARNING)
        self._show_problem_at_field(str(exc))

    def _open_problem(self, text: str, problem: str) -> None:
        """Say ``text`` (a toast, the status bar, the Log) and open
        ``problem`` at its field, as a refused run does (U-39)."""
        report(self, text, kind="warning")
        self._show_problem_at_field(problem)

    def _show_problem_at_field(self, problem: str) -> None:
        self.problems_dock.show()
        self._on_problem_activated(problem)

    def _update_busy_elapsed(self) -> None:
        """The status chip mirrors the strip: the percentage when the run
        reports one, else the time elapsed."""
        seconds = self._busy_elapsed.elapsed() // 1000
        self.run_progress.refresh_time()
        if self._busy_progress.maximum() > 0:
            self.run_chip.set_state("running", f"Running {self._busy_progress.value()} %")
        else:
            self.run_chip.set_state("running", f"Running {seconds // 60}:{seconds % 60:02d}")

    # -- Run --------------------------------------------------------------
    # -- Run > Run: the Monte Carlo archive folder, the SIL spacecraft (M5b) ---------------
    def _archive_key(self) -> str:
        name = str(self._current_path.resolve()) if self._current_path is not None else \
            f"unsaved:{self.scenario_editor.name_edit.text().strip()}"
        return "monte_carlo_archive/" + hashlib.sha256(name.encode("utf-8")).hexdigest()

    def _remember_archive_dir(self, folder: str) -> None:
        """The Monte Carlo archive folder of this scenario, for next time."""
        from .recent_files import _settings

        settings = _settings()
        if folder:
            settings.setValue(self._archive_key(), folder)
        else:
            settings.remove(self._archive_key())

    def _recall_archive_dir(self) -> None:
        from .recent_files import _settings

        self.run_page.set_archive_dir(str(_settings().value(self._archive_key(), "") or ""))

    def _refresh_run_page(self, *_args) -> None:
        """The SIL spacecraft, when the Run page is shown in SIL mode; the
        scenario's breakpoints and spacecraft in debug-run mode."""
        if self.run_mode not in ("sil", "debug", "monte_carlo") or not self.run_page.isVisibleTo(self):
            return

        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError:
            return
        if self.run_mode == "debug":
            self.run_page.inspect_panel.set_scenario(self._debug_key(scenario), [sc.name for sc in scenario.spacecraft])
            return
        self._fill_sil_form(scenario)

    def _fill_sil_form(self, scenario) -> None:
        """The spacecraft of ``scenario`` that can fly in the loop, into Run's SIL form."""
        from .fsw_workbench_widget import exportable_reason

        names = [sc.name for sc in scenario.spacecraft if exportable_reason(scenario, sc) is None]
        # The scenario's identity keys the choices remembered from its last SIL run (review FSW-UX-14, SW-09).
        key = getattr(scenario, "scenario_id", "") or (str(self._current_path.resolve()) if self._current_path else "")
        self.run_page.set_sil_spacecraft(names, self.flight_software_widget._folder_of, scenario_key=key)

    def _debug_key(self, scenario) -> str:
        """The scenario's identity: its breakpoints are kept for it (R5-13)."""
        return getattr(scenario, "scenario_id", "") or (str(self._current_path.resolve()) if self._current_path
                                                         else scenario.name)

    def _confirm_not_flyable(self) -> bool:
        """Ask "Run anyway?" when an initial state cannot be flown: below
        the surface, inside the Earth, escaping (audit 2026-12 HF-01,
        decision (b); engine.findings.NOT_FLYABLE_RULES). Such a run stops
        at once or goes through the Earth, and its zeros look like a
        result. The default answer is No. True: no such state, or the user
        said Run anyway."""
        problems = not_flyable([text for _severity, text in self.scenario_editor.problems])
        if not problems:
            return True
        listed = "\n".join(f"- {problem}" for problem in problems[:5])
        more = f"\n(and {len(problems) - 5} more)" if len(problems) > 5 else ""
        answer = QMessageBox.question(
            self, "Run anyway?",
            f"This initial state cannot be flown:\n{listed}{more}\n\nA run stops at once or goes through the "
            "Earth, and its results are not those of an orbit. Check the units (a semi-major axis is measured "
            "from the Earth's centre, in km). Run anyway?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            self.statusBar().showMessage("Run not started: the initial state cannot be flown.")
            return False
        return True

    def _confirm_script_blocks(self, blocks, bundle: bool = False) -> bool:
        """Ask before running ``script_block`` code (SRS-S-03): it is
        unrestricted Python from the scenario file. Shows all of each
        block's code (a scrollable view), with its length and SHA-256;
        the default answer is No. ``bundle``: the scenario of a
        reproduction bundle (Reproduce a bundle..., the command line's
        ``reproduce --allow-scripts``)."""
        def entry(path, command) -> str:
            code = str(command.params.get("code", ""))
            digest = hashlib.sha256(code.encode("utf-8")).hexdigest()
            return (f"{path}" + (f" ({command.label})" if command.label else "")
                    + f": {len(code)} characters, SHA-256 {digest}\n{code}")

        listing = "\n\n".join(entry(path, command) for path, command in blocks)
        what = "The bundle's scenario" if bundle else "This scenario"
        box = QMessageBox(QMessageBox.Icon.Warning, "Run the bundle's script blocks?" if bundle else "Run script blocks?",
                          f"{what} has {len(blocks)} script block(s). They run as unrestricted Python, "
                          "with your user's access to files and the network. Run them only if you trust the "
                          "scenario and have read all of the code (Show Details).",
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        box.setDetailedText(listing)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    def _confirm_module_overrides(self, scenario) -> bool:
        """Ask before a run whose overrides put an installed plugin's
        Python in place of a module (decision OV-13): it runs inside the
        simulation at the scenario's request. Names each plugin with its
        distribution and version; the default answer is No. True when
        there is none."""
        from ..schema import overrides as overrides_schema

        found = overrides_schema.module_overrides(getattr(scenario, "overrides", None))
        if not found:
            return True
        from .. import plugins

        versions = {p.name: f"{p.distribution} {p.version}".strip() for p in plugins.loaded()}
        listing = "\n".join(
            f"{path}: {override.plugin} in place of {override.target} "
            f"({versions.get(override.plugin.split(':', 1)[0], 'not loaded')}): {override.reason}"
            for path, override in found)
        box = QMessageBox(QMessageBox.Icon.Warning, "Run a plugin's code in the simulation?",
                          f"This scenario puts {len(found)} module(s) of the simulation in a plugin's hands. "
                          "The plugin's Python runs at each step, with your user's access to files and the "
                          "network. Run it only if you trust the plugin (Show Details).",
                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        box.setDetailedText(listing)
        box.setDefaultButton(QMessageBox.StandardButton.No)
        return box.exec() == QMessageBox.StandardButton.Yes

    @property
    def run_mode(self) -> str:
        """``"single"``, ``"monte_carlo"``, ``"sil"``, ``"sweep"`` or ``"solve"``: what Run starts."""
        action = self.run_mode_group.checkedAction()
        return action.data() if action is not None else "single"

    def set_run_mode(self, mode: str) -> None:
        action = next(a for a in self.run_mode_group.actions() if a.data() == mode)
        action.setChecked(True)
        self._on_run_mode_changed(action)

    def _on_run_mode_changed(self, _action=None) -> None:
        label, doing = self._RUN_MODE_TEXT[self.run_mode]
        self.run_mode_button.setText(label)  # the top bar's: the button draws its own menu arrow
        if hasattr(self, "run_page") and hasattr(self, "shell"):
            self.run_page.show_mode(self.run_mode, label)
            self._refresh_run_page()
        self.commands.refresh_tooltip("run.run", tip=f"{doing}. Pick another mode beside it. The scenario must be "
                                                     "valid first: Problems says what to fix.")
        self._refresh_run_command()  # the empty states' Run buttons take the new tooltip

    def _on_live_plot_toggled(self, checked: bool) -> None:
        self.live_plot_action.setText(f"Live plot: {'on' if checked else 'off'}")
        if hasattr(self, "commands"):
            self.commands.refresh_tooltip("run.live_plot")

    def _refuse_while_running(self) -> bool:
        """True, with the reason said, while a run or another job is going:
        Run's callers that stay enabled during a run (the stale banner's
        Re-run, a palette entry, an empty state's button) start nothing then
        (audit 2026-12 UX-01: a second run started under the first)."""
        # _running: set by _start_busy, cleared by the run's terminal signal (its thread can still be returning
        # then: _retire_worker); _run_going: a run's or a batch's thread is alive.
        if getattr(self, "_running", False) and self._run_going():
            self._report_run_problem(_RUN_GOING, level=logging.INFO)
            return True
        return False

    def _saved_before_run(self) -> bool:
        """Settings › Runs › Before a run: save the changes to the
        scenario's own file first. False when the save did not go through
        (it said why), so nothing runs that the file does not hold."""
        path = self._current_path
        if not preferences.value(preferences.SAVE_FIRST) or not self._dirty or path is None or _is_template(path):
            return True
        self.on_save()
        return not self._dirty

    def _show_run_view(self, view) -> None:
        """Open ``view`` as a run or a batch ends, or what the user chose
        instead (Settings › Runs › When it ends, open): a run's 3D view, or
        nothing. Its results are there either way; a failure still opens the
        Log."""
        wanted = preferences.value(preferences.WHEN_DONE)
        if wanted == "stay":
            return
        plain_run = view in (self.results_widget, self.mission_output_widget)
        self.show_view(self.mission_view_widget if wanted == "3d" and plain_run else view)

    def _tell_run_ended(self, chip_state: str) -> None:
        """Settings › Runs › Notify at the end: mark the app in the taskbar, with a
        sound if asked, while another program's window is in front."""
        how = preferences.value(preferences.TELL_ME)
        if how == "no" or chip_state not in ("done", "problems", "failed", "cancelled") or \
                QApplication.activeWindow() is not None:
            return
        QApplication.alert(self)
        if how == "sound":
            QApplication.beep()

    def on_run(self) -> None:
        """Run: start the selected mode (U-18)."""
        if self._refuse_while_running() or not self._saved_before_run():
            return
        mode = self.run_mode
        if mode == "monte_carlo":
            self.on_run_monte_carlo()
        elif mode == "sil":
            self._run_sil_mode()
        elif mode == "sweep":
            self.on_run_sweep()
        elif mode == "solve":
            self.on_run_solve()
        elif mode == "debug":
            self._launch_run(debug=True)
        else:
            self._launch_run()

    def _run_sil_mode(self) -> None:
        """Run in SIL mode: the spacecraft and the program chosen on Run > Run
        (M5b; they were asked for in two dialogs)."""
        try:
            self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._cannot_run(exc)
            return
        self.show_view(self.run_page)
        self._refresh_run_page()
        name, options = self.run_page.sil_choice()
        if name is None:
            if not self.run_page.sil_combo.count():
                self.show_view(self.flight_software_widget)  # it says why none can be exported
            else:  # the form says why, in place; so does the comparison panel, in full (review FSW-UX-09)
                self.flight_software_widget.show_sil_refusal(self.run_page.sil_combo.currentText(), options)
            show_toast(self, options, kind="error")
            return
        self.on_run_sil(name, options)

    def _on_sil_report_arrived(self, *_args) -> None:
        self._sil_reported = None

    def on_run_sil(self, spacecraft_name: str, options) -> None:
        """Run in SIL mode: the scenario with that spacecraft's flight
        software in the program ``options.binary`` (sil.runner); the user
        confirmed the program in SilRunDialog."""
        if self._run_worker is not None and self._run_worker.isRunning():
            self._report_run_problem("A run is in progress: wait for it to finish, or cancel it (Esc).",
                                     level=logging.INFO)
            return
        from ..sil.trace import for_gui_run

        if not self._saved_before_run():
            return
        self.set_run_mode("sil")
        # Every GUI SIL run is recorded, the newest few kept, for Replay Offline (review FSW-UX-11, slice SW-08).
        self._launch_run(sil=(spacecraft_name, for_gui_run(options, spacecraft_name)))

    def on_run_monte_carlo_case(self, case: int) -> None:
        """Run this case (Results › Monte Carlo › Runs; plan A3): case
        ``case`` of the batch shown, run again in the run worker as a plain
        run with its draws and seeds, and shown like any run. The worker
        refuses it when the open scenario is not the batch's
        (:meth:`_on_case_refused`)."""
        if self._run_going():
            self._report_run_problem(_RUN_GOING, level=logging.INFO)
            return
        folder = self.monte_carlo_results_widget.folder
        if folder is None:
            self._report_run_problem("The Monte Carlo batch's folder is not known: open it with Open results... "
                                     "first.", level=logging.WARNING)
            return
        # Checked here first (a light check, no Basilisk import): a refused case leaves the shown run's views
        # as they are. The worker checks again (a backstop: _on_case_refused).
        from ..engine.monte_carlo_case import case_refusal

        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError:
            scenario = None  # _launch_run reports the scenario's problem
        refusal = case_refusal(scenario, folder, int(case)) if scenario is not None else ""
        sil = None
        if not refusal:
            sil, refusal = self._case_flight_software(scenario, folder, int(case))
        if refusal:
            self._refuse_case(refusal)
            return
        self.monte_carlo_results_widget.set_case_problem("")
        if sil is not None:
            self._launch_run(sil=sil, case=(folder, int(case)))
            return
        # In debug-run mode the case runs in a debug run: stopped at its start (R5-20).
        if self.run_mode == "debug":
            self._launch_run(case=(folder, int(case)), debug=True)
        else:
            self._launch_run(case=(folder, int(case)))

    def _case_flight_software(self, scenario, folder, case: int) -> tuple:
        """((spacecraft, SIL options), "") for a case of a batch flown with
        external flight software (slice SW-24): the program of the SIL form,
        which can be a new build. (None, "") for any other batch, (None,
        why) when the form has no program to run."""
        from ..engine.monte_carlo_case import batch_flight_software, needs_flight_software

        flown = batch_flight_software(folder)
        if not flown or scenario is None:
            return None, ""
        from ..sil.trace import for_gui_run

        self._fill_sil_form(scenario)
        combo = self.run_page.sil_combo
        if combo.findText(str(flown[0].get("spacecraft"))) >= 0:
            combo.setCurrentText(str(flown[0].get("spacecraft")))
        name, options = self.run_page.sil_choice()
        if name is None:
            return None, f"{needs_flight_software(folder, case)} {options}"
        return (name, for_gui_run(options, name)), ""

    def _refuse_case(self, message: str) -> None:
        """A case not run again: the Problems panel says why and what to do;
        so do the Log, a toast and the status bar."""
        self.monte_carlo_results_widget.set_case_problem(message)
        self.problems_dock.show()
        self._report_run_problem(message, level=logging.WARNING)

    def _on_case_refused(self, message: str) -> None:
        """The worker refused the case (a backstop: :meth:`on_run_monte_carlo_case`
        checks first). The run's busy state ends; :meth:`_refuse_case`."""
        self._end_debug()
        self._stop_busy("Case not run.", "failed", "Not run")
        if getattr(self, "_last_run_sil", False):
            self.flight_software_widget.set_sil_running(None)
            self.software_workspace.sil_runs_page.run_ended()
        self._refuse_case(message)

    def _launch_run(self, sil=None, case=None, point=None, debug: bool = False) -> None:
        """``point``: (scenario, service settings, label) of a sweep point
        flown again (Results › Sweep › Fly this point): that scenario, not
        the editor's."""
        if self._refuse_while_running():
            return
        if point is not None:
            scenario = point[0]  # the sweep's own scenario with the point's values: checked when the sweep ran
        else:
            try:
                scenario = self.scenario_editor.to_scenario()
            except ScenarioValidationError as exc:
                self._cannot_run(exc)
                return
        if case is None and point is None and not self._confirm_not_flyable():  # a case is the batch's own (HF-01)
            return
        blocks = [] if sil is not None else script_blocks(scenario.mission_sequence)  # SIL leaves the sequence out
        if blocks and not self._confirm_script_blocks(blocks):
            return
        plain = case is None and point is None and not debug
        if not (self._confirm_module_overrides(scenario)
                and main_window_ground_link.choose_settings(self, scenario, sil, plain)
                and main_window_cfs.choose_link(self, scenario, sil, plain)):
            return

        # engine.mission_engine.MissionEngine (used when scenario.
        # mission_sequence is non-empty) has no run_live() equivalent --
        # see RunWorker.run()'s docstring -- so live plotting only applies
        # when there's no mission sequence to execute instead.
        live = self.live_plot_action.isChecked() and (sil is not None or not runs_sequence(scenario.mission_sequence))
        # Show in 3D View while running (Run › Run): every Single run --
        # Mission Sequences and segmented long runs too -- not SIL, whose
        # run is built by sil.runner (engine.live_view).
        # Not for a Monte Carlo case either: it is built as the batch built it (engine.monte_carlo.prepare_case).
        self._live_feed = (LiveFeed(pacing=self.run_page.pacing(),
                                    duration_s=scenario.sim_settings.duration_days * 86400.0)  # [s]
                           if sil is None and case is None and not debug and self.run_page.live_view() else None)
        doing = (f" with {sil[0]}'s flight software in the loop..." if sil is not None
                 else f": Monte Carlo case {case[1]} again{' in a debug run' if debug else ''}..." if case is not None
                 else f": {point[2]} again..." if point is not None
                 else " in a debug run..." if debug else "...")
        self._start_busy(f"Running {scenario.name}{doing}", determinate=live)
        self._show_run_going(f"Run {self.run_history.next_number}")
        # Always clear the PREVIOUS run's results before this one starts --
        # not just when live (a real gap: a non-live run, or a scenario
        # with a mission_sequence, used to leave whatever the last run
        # produced on screen for the whole duration of this new run, which
        # looks exactly like this run already has results before it
        # actually does -- part of the "running another simulation seems
        # to break a lot of things" feedback).
        self._clear_run_views()
        if self._live_feed is None and live and preferences.value(preferences.WHEN_DONE) != "stay":
            self.show_view(self.results_widget)  # else the plots grow there unseen
        # Reset once per run -- see _on_run_progress's own comment for why
        # this exists: suppresses a dialog-per-chunk storm if something
        # about THIS run's own data keeps failing on every single update.
        self._progress_error_shown = False
        # Captured now (not read back from self.scenario_editor later,
        # e.g. in _on_run_finished()): the editor isn't locked while a run
        # is in flight, so it could hold different, later edits by the
        # time this run actually finishes. This is the exact epoch that
        # exact ResultSet's time_s values are relative to -- and the exact
        # rf_link/ground_station/power config mission_dashboard_widget
        # needs to recompute a live link-budget breakdown.
        self._last_run_epoch_utc = scenario.epoch_utc
        self._last_run_scenario = scenario
        self._last_run_path = self._current_path  # the file it runs from (audit HF-06)
        self._last_run_file = self._unchanged_file_record()
        self.results_widget.scenario_folder = self._current_path.parent if self._current_path is not None else None
        self.results_widget.set_featured_series(featured_series(scenario))
        self.results_widget.set_device_labels(device_column_labels(scenario))  # a wheel's name, not wheel_0
        self.results_widget.set_layout_key(scenario.name)  # the plot grid is kept per scenario (U-24)
        _retire_worker(self, self._run_worker)
        extra = {"sil": sil} if sil is not None else {}  # a plain run builds its worker exactly as before
        if case is not None:
            extra["case"] = case
        if point is not None and point[1]:
            extra["service_settings"] = point[1]
        if self._live_feed is not None:
            extra["live_feed"] = self._live_feed
        extra.update(main_window_ground_link.worker_options(self))
        extra.update(main_window_cfs.worker_options(self))
        session = None
        if debug:  # a debug run (transparency R5): the Inspect panel's breakpoints and watches
            self._refresh_run_page()
            self.run_page.inspect_panel.set_scenario(self._debug_key(scenario), [sc.name for sc in scenario.spacecraft])
            session = self.run_page.inspect_panel.new_session()
            extra["debug"] = session
        # A 3D model's relative mesh paths are relative to the scenario file.
        model_base_dir = str(self._current_path.parent) if self._current_path is not None else None
        self._run_worker = RunWorker(scenario, model_base_dir=model_base_dir, live=live,
                                     allow_scripts=bool(blocks), **extra)
        self._last_run_sil = sil is not None
        self._last_run_case = case
        self._last_run_debug = debug
        _run_logger.info("Run %d started: %s (%s)", self.run_history.next_number, scenario.name,
                         point[2] if point is not None else self._run_mode_label())
        self._sil_reported = None  # SIL: the spacecraft until its report comes (a failure without one: a refusal)
        if sil is not None:
            self._sil_reported = sil[0]
            self.flight_software_widget.set_sil_running(sil[0])
            self._run_worker.sil_report.connect(self._on_sil_report_arrived)
            self._run_worker.sil_report.connect(self.flight_software_widget.show_sil_report)
            # Software › SIL runs follows the run live (review FSW-UX-15, slice SW-15).
            self.software_workspace.sil_runs_page.run_started(sil[0])
            self._run_worker.sil_live.connect(self.software_workspace.sil_runs_page.live_panel.update_state)
        self._run_worker.progress.connect(self._on_run_progress)
        self._run_worker.phase.connect(self.run_progress.set_phase)
        self._run_worker.fraction.connect(self.run_progress.set_fraction)
        self._run_worker.finished_ok.connect(self._on_run_finished)
        self._run_worker.failed.connect(self._on_run_failed)
        self._run_worker.cancelled.connect(self._on_run_cancelled)
        self._run_worker.refused.connect(self._on_case_refused)
        if self._live_feed is not None:
            self.mission_view_widget.start_live(scenario, self._live_feed, self._scenario_dir())
            self.show_view(self.mission_view_widget)
        if session is not None:
            self._start_debug(session)
        main_window_ground_link.follow_run(self)
        main_window_cfs.follow_run(self)
        self._run_worker.start()
        # Only RunWorker has a request_cancel() to call (see on_abort_run
        # and this action's own construction comment) -- enabled here,
        # right after start(), rather than lumped into _set_running(),
        # since on_run_monte_carlo()'s _start_busy() call must NOT enable
        # it.
        self.commands.set_available("run.cancel")

    def _run_mode_label(self) -> str:
        """The last run's mode, as Run › History says it."""
        case = getattr(self, "_last_run_case", None)
        debug = " (debug run)" if getattr(self, "_last_run_debug", False) else ""
        if getattr(self, "_last_run_sil", False):
            return "SIL"
        if case is not None:
            return f"Monte Carlo case {case[1]}{debug}"
        return "Debug run" if debug else "Single"

    # -- the debug run (transparency R5) -------------------------------------------------------
    def _start_debug(self, session) -> None:
        """A debug run starts: the Inspect panel follows it, and its
        controls work as its state allows."""
        from .run_worker import DebugRequests

        self._debug_session = session
        self._debug_requests = DebugRequests(session, self)
        self.run_page.inspect_panel.attach(session, self._debug_requests)
        self._run_worker.debug_stopped.connect(self._on_debug_stopped)
        self._run_worker.debug_resumed.connect(self._on_debug_resumed)
        self._refresh_debug_commands()
        self.show_view(self.run_page)

    def _end_debug(self) -> None:
        """The debug run ended (finished, failed or cancelled)."""
        if getattr(self, "_debug_session", None) is None:
            return
        self.run_page.inspect_panel.detach()
        self._debug_session = None
        self._debug_requests = None
        self._refresh_debug_commands()

    def _refresh_debug_commands(self) -> None:
        session = getattr(self, "_debug_session", None)
        paused = session is not None and session.state == "paused"
        for command_id in ("run.debug.continue", "run.debug.step", "run.debug.run_to"):
            self.commands.set_available(command_id, _NO_DEBUG_RUN if session is None else
                                        "" if paused else _DEBUG_RUNNING)
        self.commands.set_available("run.debug.pause", _NO_DEBUG_RUN if session is None else
                                    _DEBUG_PAUSED if paused else "")

    def _on_debug_stopped(self, stop) -> None:
        if getattr(self, "_debug_session", None) is None:
            return
        self.run_page.inspect_panel.on_stop(stop)
        self._refresh_debug_commands()
        self.run_progress.set_phase(f"Paused at t = {stop.t_s:,.3f} s")

    def _on_debug_resumed(self) -> None:
        if getattr(self, "_debug_session", None) is None:
            return
        self.run_page.inspect_panel.on_resume()
        self._refresh_debug_commands()
        self.run_progress.set_phase("Running (debug run)")

    def _debug_control(self, control) -> None:
        """``control(session)``, with its refusal said."""
        from ..engine.run_control import DebugError

        session = getattr(self, "_debug_session", None)
        if session is None:
            self._report_run_problem(_NO_DEBUG_RUN, level=logging.INFO)
            return
        try:
            control(session)
        except DebugError as exc:
            self._report_run_problem(str(exc), level=logging.INFO)
        self._refresh_debug_commands()

    def on_debug_continue(self) -> None:
        self._debug_control(lambda session: session.continue_())

    def on_debug_pause(self) -> None:
        self._debug_control(lambda session: session.pause())

    def on_debug_step(self) -> None:
        self._debug_control(lambda session: session.step())

    def on_debug_run_to(self) -> None:
        kind, t_s = self.run_page.run_to_choice()
        if kind == "time":
            self._debug_control(lambda session: session.run_to_time(t_s))
        elif kind == "event":
            self._debug_control(lambda session: session.run_to_event())
        else:
            self._debug_control(lambda session: session.run_to_command())

    def on_abort_run(self) -> None:
        if self._run_worker is not None and self._run_worker.isRunning():
            self._run_worker.request_cancel()
            # Cancellation is cooperative, not instant (see RunWorker's own
            # module docstring) -- disabled immediately so the user isn't
            # tempted to click it again while waiting for the next
            # checkpoint; _stop_busy() re-disables it anyway once the
            # worker actually reports back, but that can be a moment away.
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the run stops at its next checkpoint.")
        elif self._reproduction is not None:
            self._reproduction.request_cancel()  # Reproduce a bundle... (FA-14): at its next checkpoint
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the reproduction stops at its next checkpoint.")
        elif self._project_job is not None and self._project_job.cancellable:
            self._project_job.request_cancel()  # Export project...: before its next scenario, and no file is left
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the export stops before its next scenario.")
        elif self._sweep_worker is not None and self._sweep_worker.isRunning():
            self._sweep_worker.request_cancel()  # its processes end; the finished points stay (decision PS-6)
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the points finished are kept.")
        elif self._solve_worker is not None and self._solve_worker.isRunning():
            self._solve_worker.request_cancel()  # its processes end; the best run so far is kept
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the best run so far is kept.")
        elif self._mc_worker is not None and self._mc_worker.isRunning():
            self._mc_worker.request_cancel()  # audit G3: the cases finished stay
            self.commands.set_available("run.cancel", _RUN_CANCELLING)
            self.run_progress.cancelling()
            self.statusBar().showMessage("Cancelling... the cases finished are kept.")

    def _on_run_progress(self, partial_result, fraction: float) -> None:
        # Real user feedback ("the app really should be robust and
        # resilient and not crash whenever something unusual happens"):
        # this slot runs on every single live-progress chunk, so if
        # anything it touches ever raised (e.g. a widget hitting an edge
        # case specific to this scenario's own series/spacecraft set), the
        # exception would propagate back through Qt's signal dispatch on
        # EVERY subsequent chunk too -- deterministically leaving the
        # Results tab stuck on its placeholder for the rest of the run
        # while the simulation itself (a separate thread, unaffected)
        # keeps going and completes normally, which looks exactly like
        # "the GUI broke" with no error ever shown. Caught here, logged
        # once with a full traceback, and surfaced ONCE per run (not a
        # dialog-per-chunk storm) via self._progress_error_shown -- the
        # run itself is never aborted by this, only this chunk's GUI
        # update is skipped.
        try:
            self.results_widget.set_live_result(partial_result, self._last_run_epoch_utc)
            self.mission_dashboard_widget.set_live_result(partial_result, self._last_run_scenario)
            self.run_progress.set_fraction(fraction)
        except Exception as exc:  # noqa: BLE001 -- see this method's own comment on why ANY failure is caught here
            _logger.exception("Failed to apply a live progress update")
            if not self._progress_error_shown:
                self._progress_error_shown = True
                self._report_run_problem(
                    _with_log_file_hint(
                        f"Updating the live display failed ({exc}): the run goes on, and the plots and dashboard "
                        "catch up when it ends. (Said once per run.)"),
                    level=logging.WARNING)

    def _unchanged_file_record(self) -> dict | None:
        """The open file's record (``output_provenance.scenario_file_record``:
        its name, the SHA-256 of its bytes, what loading it changed), when the
        run starts from it unchanged (saved, no edits since); None otherwise,
        since the file is then not the scenario run (transparency audit,
        Phase 2b, 2c)."""
        if self._current_path is None or self._dirty:
            return None
        try:
            return output_provenance.scenario_file_record(self._current_path)
        except OSError:
            return None

    def _ending_live_view(self) -> bool:
        """The run just ended was shown live: True if its 3D View is on
        screen (it stays there, the result replacing the live frames)."""
        live, self._live_feed = self._live_feed, None
        if live is None:
            return False
        return self.mission_view_widget.isVisible()

    def _on_pacing_changed(self, pacing: float) -> None:
        """The pace chosen on Run › Run, during a live run too."""
        if self._live_feed is not None:
            self._live_feed.set_pacing(pacing)

    def _on_run_finished(self, result, command_summary=None) -> None:
        self._end_debug()
        stay_in_3d = self._ending_live_view()
        file_record = self._last_run_file
        if file_record is not None and result.provenance is not None:
            result.provenance = dataclasses.replace(result.provenance, **file_record)
        # Explain > Simulation takes its tasks and modules from this run's pipeline.json record (TR-101).
        # _set_shown_run, a step below, shows it.
        self.scenario_explainer_widget.set_pipeline(getattr(result, "pipeline", None))
        number = self.run_history.next_number
        # A run whose results a finding makes invalid or partial (a re-entry, a position below the surface)
        # is "done with problems", never a green "done" (audit 2026-12 HF-01).
        affected = results_affected(result.warnings)
        if affected:
            self._stop_busy(f"Run {number} done with problems: {affected[0]}", "problems", "Done with problems",
                            run_name=f"Run {number}")
        else:
            self._stop_busy(f"Run {number} complete: {len(result.series)} result series.", "done", "Done",
                            run_name=f"Run {number}")
        took = f" in {_duration_text(self.last_run_seconds)}" if self.last_run_seconds is not None else ""
        summary = events_summary(result)
        case = getattr(self, "_last_run_case", None)
        done = (f"Monte Carlo case {case[1]} ran again as Run {number}{took}" if case is not None
                else f"Run {number} complete{took}")
        if affected:
            show_toast(self, f"Run {number} done with problems{took}: {affected[0]}", kind="warning",
                       duration_ms=10000)
        else:
            show_toast(self, done + (f": {summary}" if summary else ""))

        def failed(exc) -> None:  # the run itself DID succeed; never hide that behind a GUI bug
            _logger.exception("Run completed, but displaying its results failed")
            self._refresh_scenario_explainer()
            self._report_run_problem(
                _with_log_file_hint(
                    f"The run finished with {len(result.series)} result series, but showing them failed ({exc}). "
                    "The run itself is not affected: run again to show its results."),
                view=self.log_widget)

        def budgets_and_areas() -> None:
            self.lifetime_widget.set_last_run(self._last_run_scenario, result)
            self.budget_widget.set_last_run(self._last_run_scenario, result)
            self.attitude_workspace.pointing_page.set_last_run(result, f"Run {number}")
            self.power_workspace.set_run(self._last_run_scenario, result, f"Run {number}")  # Power › Overview
            self.orbit_workspace.set_run(self._last_run_scenario, result, f"Run {number}")
            self.scenario_editor.payloads_group.result.set_run(self._last_run_scenario, result)
            if hasattr(self, "comms_workspace"):  # Comms › Results › Link margins (C-3)
                self.comms_workspace.set_run(self._last_run_scenario, result, f"Run {number}")

        def analysis_tabs() -> None:
            self._set_model_analyses_tab(self._last_run_scenario, result)
            self._set_sky_view_tab(self._last_run_scenario, result)
            self._set_relative_motion_tab(self._last_run_scenario, result)
            self._set_libration_view_tab(self._last_run_scenario, result)
            main_window_ground_link.set_results(self, result, f"Run {number}")
            main_window_cfs.set_results(self, result, f"Run {number}")

        def main_views() -> None:  # the run is in the history as soon as the 3D View shows it
            self.mission_dashboard_widget.set_live_result(result, self._last_run_scenario)
            self.mission_view_widget.set_run(self._last_run_scenario, result, self._scenario_dir())
            self.event_timeline_widget.set_result(result, self._last_run_epoch_utc)
            self.pipeline_view.set_record(result.pipeline, self._last_run_sha256())  # made in the run worker (TR-R2-12)
            self._keep_run(result, cancelled=False)

        def thermal_and_plan() -> None:  # after the run is kept: a solve is stored with it
            self.thermal_widget.set_run(self._last_run_scenario, result, self._scenario_dir(), f"Run {number}")
            self.plan_widget.set_run(self._last_run_scenario, result, self._scenario_dir())
            # Trace inputs at this time (TR-R1b-16): the run again needs the scenario as run.
            self.calculation_panel.set_run(self._last_run_scenario, result, self._scenario_dir())

        def shown() -> None:
            if stay_in_3d:
                self._show_run_view(self.mission_view_widget)
            elif command_summary is not None:
                self._show_run_view(self.mission_output_widget)
            elif getattr(self, "_last_run_sil", False):
                self._show_run_view(self.software_workspace.sil_runs_page)  # Software › SIL runs (SW-10)
            else:
                self._show_run_view(self.results_widget)

        # set_live_result(), not set_result(): a live run's final chunk
        # and its "finished" result always share the same series names,
        # so using set_result() here would rebuild series_combo and
        # silently snap the user's current selection back to the first
        # series the instant the run they were watching actually
        # completes -- see ResultsWidget.set_live_result()'s docstring
        # for why that rebuild is skipped when the series set hasn't
        # changed. Also correct for a non-live run: set_live_result()
        # still rebuilds normally whenever the series set differs from
        # whatever was shown before.
        self._show_run_end([lambda: self.results_widget.set_live_result(result, self._last_run_epoch_utc, final=True),
                            self._set_shown_run, budgets_and_areas, analysis_tabs, main_views, thermal_and_plan,
                            lambda: (command_summary is not None
                                     and self.mission_output_widget.set_command_summary(command_summary, result)),
                            shown], failed)

    def _on_run_failed(self, message: str) -> None:
        """A failed run: the Log opens at its error (SIL: Software › SIL
        runs, with its report), and a toast says what failed (U-23)."""
        self._end_debug()
        self._stop_busy("Run failed.", "failed", "Failed")
        self._ending_live_view()
        self.mission_view_widget.end_live()
        self._report_run_problem(_with_log_file_hint(f"Run failed: {message}"))
        self._add_history_extra("failed", self._run_mode_label(), message)
        if getattr(self, "_last_run_sil", False):
            refused = getattr(self, "_sil_reported", None)
            if refused:  # stopped before a report: the comparison panel says why, not "No SIL run yet" (FSW-UX-09)
                self.flight_software_widget.show_sil_refusal(refused, message.removeprefix("SIL run failed: "))
            self.flight_software_widget.set_sil_running(None)
            self.software_workspace.sil_runs_page.run_ended()
            self.show_view(self.software_workspace.sil_runs_page)
        elif getattr(self._run_worker, "missing_reference_data", False) and not network.policy().offline:
            # Home's card offers the download, where the user can act on it (E2E-16).
            self._ask_reference_data_now()
            self.show_view(self.load_scenario_widget)
            show_toast(self, "This run needs reference data that is not on this computer yet. Fetch it here, then run "
                             "again.", kind="warning", duration_ms=10000)
        else:
            self._show_log_errors()

    def _show_log_errors(self) -> None:
        """A failure opens the Log (the Run area) at its warnings and errors (U-23)."""
        self.log_widget.show_errors()
        self.show_view(self.log_widget)

    def _on_run_cancelled(self, partial_result, command_summary=None) -> None:
        """Handles RunWorker.cancelled -- a user-requested abort (see
        on_abort_run()), not a failure: whatever was already simulated
        before the cancellation took effect is shown exactly like a
        normal finish would show it, just with "cancelled" messaging
        instead of "complete".
        """
        self._end_debug()
        stay_in_3d = self._ending_live_view()
        number = self.run_history.next_number
        self._stop_busy(f"Run {number} cancelled.", "cancelled", "Cancelled", run_name=f"Run {number}")
        show_toast(self, f"Run {number} cancelled: what was computed is shown", kind="info")

        def failed(_exc) -> None:  # same reasoning as _on_run_finished's
            _logger.exception("Run was cancelled, but displaying its partial results failed")
            self._report_run_problem(
                _with_log_file_hint("The run was cancelled, but showing what it computed failed."),
                view=self.log_widget)

        def views() -> None:
            self.mission_dashboard_widget.set_live_result(partial_result, self._last_run_scenario)
            self.mission_view_widget.set_run(self._last_run_scenario, partial_result, self._scenario_dir())
            self.event_timeline_widget.set_result(partial_result, self._last_run_epoch_utc)
            self.pipeline_view.set_record(partial_result.pipeline, self._last_run_sha256())
            self._set_shown_run()
            main_window_ground_link.set_results(self, partial_result, f"Run {number}")
            main_window_cfs.set_results(self, partial_result, f"Run {number}")
            self._keep_run(partial_result, cancelled=True)

        self._show_run_end([
            lambda: self.results_widget.set_live_result(partial_result, self._last_run_epoch_utc, final=True), views,
            lambda: (command_summary is not None
                     and self.mission_output_widget.set_command_summary(command_summary, partial_result)),
            lambda: self._show_run_view(self.mission_view_widget if stay_in_3d
                                        else self.mission_output_widget if command_summary is not None
                                        else self.results_widget)], failed)

    # -- the end of a run, in steps (M6b) ------------------------------------------------------
    def _show_run_end(self, steps: list, failed) -> None:
        """Show a run's end in ``steps``, one an event-loop turn (each held
        the window 20-40 ms; all at once, 120 ms). ``failed(exc)`` says so
        when one raises; the rest are dropped."""
        self.finish_run_end()  # an earlier run's, first
        self._run_end_steps, self._run_end_failed = list(steps), failed
        self._next_run_end_step()

    @property
    def run_end_pending(self) -> bool:
        """A run's end is still being shown (its views filled in steps)."""
        return bool(getattr(self, "_run_end_steps", None))

    def _next_run_end_step(self) -> None:
        if not self.run_end_pending:
            return
        step = self._run_end_steps.pop(0)
        try:
            step()
        except Exception as exc:  # noqa: BLE001 -- the run's own result stands; say what could not be shown
            self._run_end_steps = []
            self._run_end_failed(exc)
            return
        if self._run_end_steps:
            # A few ms apart: with 0 two steps could run in one pass of the event loop
            QTimer.singleShot(_RUN_END_STEP_MS, self, self._next_run_end_step)

    def finish_run_end(self) -> None:
        """Take the steps of a run's end still waiting now (a new run,
        cleared views, closing)."""
        while self.run_end_pending:
            self._next_run_end_step()

    def _show_monte_carlo_settings(self) -> None:
        """Scenario › Monte Carlo, where the requirements are added."""
        self.show_view(self.scenario_editor.monte_carlo_page)

    def _enable_monte_carlo(self) -> None:
        """Enable Monte Carlo on the Run page: on, and on to its page to set
        the runs and dispersions."""
        self.scenario_editor.monte_carlo_group.enabled_check.setChecked(True)
        self.show_view(self.scenario_editor.monte_carlo_page)

    def on_run_monte_carlo(self) -> None:
        if self._refuse_while_running():
            return
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._cannot_run(exc)
            return
        if not scenario.monte_carlo.enabled:
            self._report_run_problem("Monte Carlo is off for this scenario: enable Monte Carlo and add at least one "
                                     "dispersion on the Monte Carlo page, then Run.", level=logging.WARNING)
            self.show_view(self.scenario_editor.monte_carlo_page)
            return
        if not self._confirm_not_flyable():  # the nominal state cannot be flown (HF-01)
            return

        # Every run flies the Mission Sequence (as Run Simulation does), so
        # its script blocks need the same consent.
        blocks = script_blocks(scenario.mission_sequence)
        if blocks and not self._confirm_script_blocks(blocks):
            return
        if not self._confirm_module_overrides(scenario):
            return
        # The folder on Run > Run (M5b), remembered for the scenario; asked for when it is empty.
        archive_dir_str = self.run_page.archive_dir() or QFileDialog.getExistingDirectory(
            self, "Monte Carlo archive directory")
        if not archive_dir_str:
            return
        if archive_dir_str != self.run_page.archive_dir():
            self.run_page.set_archive_dir(archive_dir_str)
            self._remember_archive_dir(archive_dir_str)
        archive_dir = Path(archive_dir_str)
        state = monte_carlo_results.folder_state(archive_dir)
        if state == "other":
            self._report_run_problem(f"{archive_dir} holds other files: choose an empty folder for the Monte Carlo "
                                     "batch.", level=logging.WARNING)
            return
        flight_software, why = self.run_page.batch_flight_software(archive_dir)
        if why:
            self._report_run_problem(f"The batch was not started. {why}", level=logging.WARNING)
            return
        overwrite = state == "batch"
        if overwrite and QMessageBox.question(
                self, "Replace the earlier batch?",
                f"Replace the earlier Monte Carlo batch in {archive_dir}? Its run files are deleted.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return

        self._start_busy(f"Monte Carlo: 0 of {scenario.monte_carlo.num_runs} cases done")
        self._show_run_going("Monte Carlo")
        _retire_worker(self, self._mc_worker)
        self._mc_archive_dir = archive_dir
        self._mc_count_dir = archive_dir  # where the finished cases are counted (_poll_monte_carlo)
        self._mc_total = scenario.monte_carlo.num_runs
        _run_logger.info("Monte Carlo batch started: %s, %d runs, saved in %s", scenario.name,
                         scenario.monte_carlo.num_runs, archive_dir)
        self._mc_poll.start()
        self._mc_worker = MonteCarloWorker(scenario, scenario.monte_carlo, archive_dir,
                                           allow_scripts=bool(blocks) or _has_module_overrides(scenario), overwrite=overwrite,
                                           scenario_file=self._unchanged_file_record(),
                                           flight_software=flight_software)
        self._mc_worker.finished_ok.connect(self._on_monte_carlo_finished)
        self._mc_worker.failed.connect(self._on_monte_carlo_failed)
        self._mc_worker.cancelled.connect(self._on_monte_carlo_cancelled)
        self._mc_worker.start()

    def on_add_monte_carlo_cases(self, count: int) -> None:
        """Add cases... (Results › Monte Carlo; backlog item MC-L2, decision
        MC-55): ``count`` cases added to the batch shown, in a child process
        as a batch runs (``engine.monte_carlo.add_cases``); each draws what
        a batch of N + ``count`` cases draws for it. Refused here first, with
        no Basilisk import, when the open scenario is not the batch's or the
        batch cannot take cases (``monte_carlo_case.add_cases_refusal``)."""
        if self._refuse_while_running():
            return
        folder = self.monte_carlo_results_widget.folder
        if folder is None:
            self._report_run_problem("The Monte Carlo batch's folder is not known: open it with Open results... "
                                     "first.", level=logging.WARNING)
            return
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._cannot_run(exc)
            return
        from ..engine.monte_carlo_case import add_cases_refusal, batch_case_count

        refusal = add_cases_refusal(scenario, folder, int(count))
        if refusal:
            self.monte_carlo_results_widget.set_case_problem(refusal)
            self.problems_dock.show()
            self._report_run_problem(refusal, level=logging.WARNING)
            return
        blocks = script_blocks(scenario.mission_sequence)  # every case flies the Mission Sequence
        if blocks and not self._confirm_script_blocks(blocks):
            return
        self.monte_carlo_results_widget.set_case_problem("")
        first = batch_case_count(folder) or 0
        self._start_busy(f"Monte Carlo: 0 of {count} added cases done")
        self._show_run_going("Monte Carlo")
        _retire_worker(self, self._mc_worker)
        self._mc_archive_dir = Path(folder)
        self._mc_count_dir = Path(folder) / ADDING_FOLDER
        self._mc_total = int(count)
        self._mc_first_added = first
        _run_logger.info("Adding %d case(s) to the Monte Carlo batch of %d in %s", count, first, folder)
        self._mc_poll.start()
        self._mc_worker = MonteCarloWorker(scenario, scenario.monte_carlo, Path(folder), allow_scripts=bool(blocks),
                                           scenario_file=self._unchanged_file_record(), add_count=int(count))
        self._mc_worker.finished_ok.connect(self._on_monte_carlo_cases_added)
        self._mc_worker.failed.connect(self._on_monte_carlo_failed)
        self._mc_worker.cancelled.connect(self._on_monte_carlo_addition_cancelled)
        self._mc_worker.start()

    def _on_monte_carlo_cases_added(self, failures: list) -> None:
        """The cases are in the batch: the view shows it with them."""
        added, first = getattr(self, "_mc_total", 0), getattr(self, "_mc_first_added", 0)
        self._stop_busy(f"Added {added} Monte Carlo case(s).", "done", "Done")
        took = f" in {_duration_text(self.last_run_seconds)}" if self.last_run_seconds is not None else ""
        try:
            new_failed = [case for case in failures if case >= first]
            message = (f"Added {added} case(s){took}: the batch has {first + added} cases now"
                       + (f"; {len(new_failed)} of the added cases failed (the Log has their errors)"
                          if new_failed else ""))
            if new_failed:
                self._report_run_problem(message + ".", level=logging.WARNING)
            else:
                show_toast(self, message)
            _run_logger.info("%s; saved in %s", message, self._mc_archive_dir)
            self._add_history_extra("partial" if new_failed else "done", "Monte Carlo", message)
            if self.monte_carlo_results_widget.load_folder(self._mc_archive_dir):
                self._show_monte_carlo_tab(self._show_run_view)
        except Exception:  # noqa: BLE001 -- the cases WERE added; never hide that behind a GUI bug
            _logger.exception("Monte Carlo cases added, but reporting it failed")

    def _on_monte_carlo_addition_cancelled(self, _finished: int) -> None:
        """Cancelled while adding: the batch is as it was (gui.monte_carlo_process.run_addition)."""
        self._stop_busy("Adding Monte Carlo cases cancelled.", "cancelled", "Cancelled")
        message = f"Adding cases cancelled: the batch in {self._mc_archive_dir} is unchanged"
        self._report_run_problem(message, level=logging.INFO)
        self._add_history_extra("cancelled", "Monte Carlo", message)

    def _finished_monte_carlo_cases(self) -> int:
        """The cases of the running batch, or of the running addition, that have finished."""
        folder = getattr(self, "_mc_count_dir", None) or self._mc_archive_dir
        return min(monte_carlo_results.finished_cases(folder), getattr(self, "_mc_total", 0))

    def _poll_monte_carlo(self) -> None:
        """Count the batch's finished cases (Basilisk's Controller has no
        progress hook; it writes a file per case)."""
        total = getattr(self, "_mc_total", 0)
        if not total or getattr(self, "_mc_archive_dir", None) is None:
            return
        done = self._finished_monte_carlo_cases()
        adding = getattr(self, "_mc_count_dir", None) not in (None, self._mc_archive_dir)
        self.run_progress.set_phase(f"Monte Carlo: {done} of {total} {'added ' if adding else ''}cases done")
        self.run_progress.set_fraction(done / total)

    def _on_monte_carlo_finished(self, failures: list) -> None:
        total = getattr(self, "_mc_total", 0)
        self._stop_busy(
            f"Monte Carlo complete with {len(failures)} failed run(s)." if failures
            else "Monte Carlo complete – all runs succeeded.",
            "failed" if failures else "done", f"{len(failures)} runs failed" if failures else "Done",
        )
        took = f" in {_duration_text(self.last_run_seconds)}" if self.last_run_seconds is not None else ""
        try:
            if failures:
                # In the Log, where the failed runs' own errors are (U-23).
                self._report_run_problem(
                    f"Monte Carlo finished{took}: {len(failures)} of {total or '?'} runs failed "
                    f"(runs {', '.join(str(f) for f in failures)}). The Log has their errors.",
                    level=logging.WARNING)
            else:
                show_toast(self, f"Monte Carlo complete{took}: all {total} runs succeeded" if total
                           else f"Monte Carlo complete{took}: all runs succeeded")
            _run_logger.info("Monte Carlo batch done%s: %d of %s runs failed; saved in %s", took, len(failures),
                             total or "?", self._mc_archive_dir)
            self._add_history_extra("partial" if failures else "done", "Monte Carlo",
                                    f"{total or '?'} runs, {len(failures)} failed; saved in {self._mc_archive_dir}")
            if self.monte_carlo_results_widget.load_folder(self._mc_archive_dir):
                self._show_monte_carlo_tab(self._show_run_view)
        except Exception:  # noqa: BLE001 -- the batch itself DID finish; never hide that behind a GUI bug
            _logger.exception("Monte Carlo batch finished, but reporting its outcome failed")

    def _on_monte_carlo_cancelled(self, finished: int) -> None:
        """Cancelled (audit G3): the cases finished are in the archive folder,
        summarized; the Monte Carlo view opens on them."""
        total = getattr(self, "_mc_total", 0)
        self._stop_busy("Monte Carlo cancelled.", "cancelled", "Cancelled")
        message = (f"Monte Carlo cancelled after {finished} of {total or '?'} runs; "
                   + (f"the finished runs are in {self._mc_archive_dir}" if finished else "no run had finished"))
        self._report_run_problem(message, level=logging.INFO)
        self._add_history_extra("cancelled", "Monte Carlo", message)
        try:
            if finished and self.monte_carlo_results_widget.load_folder(self._mc_archive_dir):
                self._show_monte_carlo_tab(self._show_run_view)
        except Exception:  # noqa: BLE001 -- the cancel itself worked; never hide that behind a GUI bug
            _logger.exception("Monte Carlo batch cancelled, but showing its finished runs failed")

    def _on_monte_carlo_failed(self, message: str) -> None:
        self._stop_busy("Monte Carlo run failed.", "failed", "Failed")
        self._report_run_problem(_with_log_file_hint(f"Monte Carlo failed: {message}"))
        self._add_history_extra("failed", "Monte Carlo", message)
        self._show_log_errors()

    # -- window lifecycle ---------------------------------------------------
    def _confirm_cancel_batch(self) -> bool:
        """Closing during a Monte Carlo batch: Cancel and close, or Keep
        running (the default)."""
        total = getattr(self, "_mc_total", 0)
        done = self._finished_monte_carlo_cases() if total else 0
        box = QMessageBox(QMessageBox.Icon.Question, "Monte Carlo is running",
                          f"A Monte Carlo batch is running ({done} of {total} runs finished). Cancel it and close? "
                          "The runs finished are kept in the archive folder.", parent=self)
        cancel_and_close = box.addButton("Cancel and close", QMessageBox.ButtonRole.AcceptRole)
        keep = box.addButton("Keep running", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(keep)
        box.exec()
        return box.clickedButton() is cancel_and_close


def _has_module_overrides(scenario) -> bool:
    """True when the scenario puts a plugin's code in place of a module;
    the user consented before the batch starts (decision OV-13)."""
    return any(override.kind == "module" for override in getattr(scenario, "overrides", None) or ())
