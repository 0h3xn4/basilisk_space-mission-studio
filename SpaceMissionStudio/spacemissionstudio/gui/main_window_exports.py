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
"""Exports and imports: CCSDS orbits, the run comparison, the link budget window, space weather, reproduction bundles and project folders.

Part of :class:`gui.main_window.MainWindow` (a mixin of it, audit 2026-12 CQ-08):
the methods moved here unchanged and use the window's attributes as before."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog
from PySide6.QtWidgets import QFileDialog
from pathlib import Path

from . import export_log, file_places
from ..schema.scenario import ScenarioValidationError
from .background_threads import start_detached
from .feedback import bring_into_view
from .feedback import report
from .feedback import show_toast
from .link_budget_window import LinkBudgetPage
from .widgets import show_window
from .main_window_support import (_FILE_FILTER, _RUN_GOING, _run_logger)


#: The formats of the budget report in the save dialog, with their file endings.
_REPORT_FILTERS = {"PDF (*.pdf)": ".pdf", "Markdown (*.md)": ".md", "CSV (*.csv)": ".csv"}


class ExportsMixin:
    """Exports and imports: CCSDS orbits, the run comparison, the link budget window, space weather, reproduction bundles and project folders."""

    def on_export_ccsds_orbits(self) -> None:
        """Export orbits as CCSDS... (Tools; ``ccsds-export``): each
        spacecraft's starting orbit as an OPM, or an OMM for a TLE, in a
        folder the user chooses."""
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._open_problem(f"Cannot export the orbits: {self.scenario_editor.problem_display(str(exc))}",
                               str(exc))
            return
        if not scenario.spacecraft:
            self.show_view(self.scenario_editor)
            show_toast(self, "Add a spacecraft first: there is no orbit to export", kind="info")
            return
        folder = QFileDialog.getExistingDirectory(self, "Export the starting orbits as CCSDS OPM/OMM (choose a folder)")
        if folder:
            self.export_ccsds_orbits(scenario, Path(folder))

    def export_ccsds_orbits(self, scenario, folder: Path) -> list:
        """Write ``scenario``'s starting orbits into ``folder``; returns the
        files (none when it failed, which is reported)."""
        from .ccsds_dialogs import write_initial_states

        try:
            written = write_initial_states(scenario, folder)
        except ImportError as exc:
            report(self, f"Could not export the orbits: Basilisk, which computes the starting states, could not be "
                         f"loaded ({exc})")
            return []
        except (OSError, ValueError) as exc:
            report(self, f"Could not export the orbits to {folder}: {exc}")
            return []
        export_log.record("ccsds_orbits", folder)
        report(self, f"Wrote {len(written)} CCSDS file(s) to {folder}: {', '.join(p.name for p in written)}",
               kind="success")
        return written

    def on_export_budget_report(self) -> None:
        """File › Export budget report... (``budgets --report``): every
        budget of every spacecraft in the format of the file chosen."""
        try:
            scenario = self.scenario_editor.to_scenario()
        except ScenarioValidationError as exc:
            self._open_problem(f"Cannot export the budgets: {self.scenario_editor.problem_display(str(exc))}",
                               str(exc))
            return
        if not scenario.spacecraft:
            self.show_view(self.scenario_editor)
            show_toast(self, "Add a spacecraft first: there is no budget to export", kind="info")
            return
        path, chosen = QFileDialog.getSaveFileName(self, "Export the budget report", "budget_report.pdf",
                                                   ";;".join(_REPORT_FILTERS))
        if path:
            if not Path(path).suffix:  # typed without an ending: the format picked in the dialog
                path += _REPORT_FILTERS.get(chosen, ".pdf")
            self.export_budget_report(scenario, Path(path))

    def export_budget_report(self, scenario, path: Path) -> bool:
        """Write ``scenario``'s budget report to ``path``; False when it
        failed, which is reported."""
        from ..analyses import budget_report

        try:
            budget_report.write(budget_report.build(scenario), path)
        except (OSError, ValueError) as exc:
            report(self, f"Could not export the budget report to {path}: {exc}")
            return False
        export_log.record("budget_report", path)
        report(self, f"Wrote the budget report to {path}", kind="success")
        return True

    def on_check_ccsds_file(self) -> None:
        """Check a CCSDS file... (Tools; ``ccsds-validate``)."""
        from .ccsds_dialogs import FILE_FILTER

        path, _ = QFileDialog.getOpenFileName(self, "Check a CCSDS file (OPM, OMM or OEM)", "", FILE_FILTER)
        if path:
            dialog = self.check_ccsds_file(path)
            dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            show_window(dialog)  # one window per file checked, each of its own

    def check_ccsds_file(self, path):
        """The check dialog of the file at ``path``, not yet shown."""
        from .ccsds_dialogs import CcsdsCheckDialog

        return CcsdsCheckDialog(path, self)

    def _on_export_open_requested(self, key: str) -> None:
        """Exports › All exports: the view that makes export ``key``."""
        if key == "model_obj":
            self.on_open_3d_model()
            return
        if key == "ccsds_orbits":
            self.on_export_ccsds_orbits()
            return
        if key == "budget_report":
            self.on_export_budget_report()
            return
        if key == "calculation_report":  # made on the Exports page itself
            self.exports_page.report_button.setFocus()
            return
        if key in ("monte_carlo_csv", "monte_carlo_report") and \
                self.results_views.indexOf(self.monte_carlo_results_widget) < 0:
            self.show_view(self.results_views)
            show_toast(self, "No Monte Carlo batch is shown: run one, or Open Monte Carlo results...", kind="info")
            return
        views = {"events_csv": self.event_timeline_widget, "output_csv": self.mission_output_widget,
                 "monte_carlo_csv": self.monte_carlo_results_widget,
                 "monte_carlo_report": self.monte_carlo_results_widget, "budget_csv": self.budget_widget,
                 "design_checks": self.design_checks_widget, "reentry_json": self.lifetime_widget,
                 "model_analyses": self.model_workspace.results_page, "thermal": self.thermal_widget,
                 "plan": self.plan_scroll, "operations": self.plan_scroll, "operations_robustness": self.plan_scroll,
                 "fsw_project": self.flight_software_widget, "sil_report": self.software_workspace.sil_runs_page,
                 "comparison_json": self.compare_widget}
        self.show_view(views.get(key, self.results_widget))  # the plot exports: Results › Plots

    # -- the command line's features in the app (FA-11 to FA-14) ------------------------------
    def on_export_comparison(self) -> None:
        """File › Export run comparison... (``compare --out``): Results ›
        Compare in view, then its Export JSON..., or why not (FA-11)."""
        self.show_view(self.compare_widget)
        self._refresh_compare_if_shown()
        self.compare_widget.on_export()

    def _refresh_comparison_command(self) -> None:
        """The command says what Export JSON... says while Compare is shown
        (a hidden Compare is refreshed when shown: the command shows it)."""
        if "file.export_comparison" not in self.commands:
            return
        reason = self.compare_widget.export_unavailable() if self.compare_widget.isVisibleTo(self) else ""
        tip = reason.removeprefix("Off: ") if "an export" in reason else ""
        self.commands.set_available("file.export_comparison", tip)

    def on_link_budget(self) -> LinkBudgetPage:
        """Tools › Link budget at a geometry... (``link-budget``, FA-13):
        Comms › Link budget, with the scenario open (workspaces review
        2026-12, slice C-1: it was a window of its own)."""
        page = self._link_budget_window
        self.show_view(page)  # the Comms area shows: it reads the scenario (gui.main_window_comms)
        self.comms_workspace.wiring.refresh()
        return page

    def on_link_budget_what_if(self, geometry: dict) -> None:
        """Results › Dashboard's What if...: the page at the time cursor's geometry."""
        self.on_link_budget().set_geometry(**geometry)

    def on_space_weather_file(self) -> None:
        """Tools › Space-weather file of the run (``spaceweather-resolve``,
        FA-12): Scenario › Environment, at the file the run reads."""
        editor = self.scenario_editor
        self.show_view(editor)
        editor.page_tree.show_page(editor.environment_page)
        form = editor._environment_form
        if form is not None:
            form.space_weather_file.refresh()
            QTimer.singleShot(0, self, lambda: bring_into_view(form.space_weather_file.place()))

    def on_reproduce_bundle(self) -> None:
        """Exports › Reproduce a bundle... (``reproduce``, FA-14): choose the
        bundle's folder, then :meth:`reproduce_bundle`."""
        blocker = _RUN_GOING if getattr(self, "_running", False) else ""
        if blocker:
            report(self, blocker, kind="info")
            return
        folder = QFileDialog.getExistingDirectory(self, "Reproduce a bundle (choose the bundle's folder)")
        if folder:
            self.reproduce_bundle(Path(folder))

    def reproduce_bundle(self, folder: Path) -> bool:
        """Check the bundle in ``folder``, ask before its script blocks run,
        run it again and compare, in workers with the progress strip and
        Cancel (Esc). False when it cannot start (a run goes)."""
        from .reproduce_bundle import BundleReproduction

        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return False
        job = self._reproduction = BundleReproduction(Path(folder), self._confirm_bundle_scripts, self)
        job.phase.connect(self.run_progress.set_phase)
        job.fraction.connect(self.run_progress.set_fraction)
        job.finished_ok.connect(self._on_reproduced)
        job.failed.connect(self._on_reproduction_failed)
        job.cancelled.connect(self._on_reproduction_cancelled)
        job.refused.connect(self._on_reproduction_refused)
        self._start_busy(f"Reproducing the bundle {Path(folder).name}...")
        self.commands.set_available("run.cancel")
        self.commands.set_available("file.reproduce_bundle", _RUN_GOING)
        _run_logger.info("Reproducing the bundle %s", folder)
        job.start()
        return True

    def _confirm_bundle_scripts(self, blocks) -> bool:
        return self._confirm_script_blocks(blocks, bundle=True)

    def _end_reproduction(self, message: str, state: str, text: str) -> None:
        self._stop_busy(message, state, text)
        self.commands.set_available("file.reproduce_bundle", "")

    def _on_reproduced(self, outcome) -> None:
        """The bundle ran again: its new run kept (Run › History), both runs
        in Results › Compare with the report, and a toast with the verdict."""
        job, self._reproduction = self._reproduction, None
        report_ = outcome.report
        verdict = report_.lines()[0]
        self._end_reproduction(f"{verdict}.", "done" if report_.reproduced else "failed",
                               "Reproduced" if report_.reproduced else "Not reproduced")
        record = self.run_history.add(report_.scenario.to_dict(), report_.result, report_.scenario.epoch_utc)
        self._runs_since_open.add(record.number)
        self._run_modes[record.number], self._run_seconds[record.number] = "Reproduction", self.last_run_seconds
        for line in report_.lines():
            _run_logger.info("Reproduction of %s: %s", report_.bundle, line)
        if job is not None:
            job.clean_up()  # the new run's files: the run is kept in the run store
        self.compare_widget.set_extra_runs([outcome.bundle_run])
        self.show_view(self.compare_widget)
        self._compare_stale = True
        self._refresh_compare_if_shown()
        self.compare_widget.set_checked([outcome.bundle_run.number, record.number])
        self.compare_widget.show_reproduction(report_.bundle, report_.lines(), report_.reproduced)
        self.results_widget.set_runs(self._listed_runs(), self.results_widget._current_run)
        self._refresh_history()
        report(self, f"Bundle {report_.bundle.name}: {verdict}", kind="success" if report_.reproduced else "warning")

    def _on_reproduction_failed(self, message: str) -> None:
        self._reproduction = None
        self._end_reproduction("Reproduction failed.", "failed", "Failed")
        self._report_run_problem(f"Reproduction failed: {message}")

    def _on_reproduction_cancelled(self) -> None:
        self._reproduction = None
        self._end_reproduction("Reproduction cancelled.", "cancelled", "Cancelled")
        show_toast(self, "Reproduction cancelled: nothing was kept", kind="info")

    def _on_reproduction_refused(self, message: str) -> None:
        self._reproduction = None
        self._end_reproduction("Reproduction not run.", "idle", "Ready")
        report(self, message, kind="info")

    def _project_folder(self) -> Path:
        """Where the project dialogs start: the open scenario's folder, else the one for the user's files."""
        return Path(self._current_path).parent if self._current_path is not None else file_places.home()

    def on_export_project(self) -> None:
        """File › Export project... (``project export``): the folder, the
        file and the results check box, then :meth:`export_project`."""
        from .project_file_dialogs import ProjectExportDialog

        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return
        dialog = ProjectExportDialog(self._project_folder(), self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            folder, out, results = dialog.choices()
            self.export_project(folder, out, include_results=results)
        dialog.deleteLater()

    def on_import_project(self) -> None:
        """File › Import project... (``project import``): the file, then the
        folder it goes into, then :meth:`import_project`."""
        from .. import project_file

        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return
        name, _ = QFileDialog.getOpenFileName(self, "Import a project", str(self._project_folder()),
                                              f"Project file (*{project_file.SUFFIX})")
        if not name:
            return
        folder = QFileDialog.getExistingDirectory(self, "Import the project into this folder (best an empty one)",
                                                  str(Path(name).parent))
        if folder:
            self.import_project(Path(name), Path(folder))

    def on_open_ephemeris_as_run(self) -> None:
        """File › Open ephemeris as run... (42 review I42-22): an OEM, then
        an AEM for its attitude or none, then :meth:`open_ephemeris_as_run`."""
        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return
        if not self._confirm_discard_unsaved():
            return
        oem, _ = QFileDialog.getOpenFileName(self, "Open an ephemeris as a run", str(self._project_folder()),
                                             "CCSDS OEM (*.oem *.txt *.kvn);;All files (*)")
        if not oem:
            return
        aem, _ = QFileDialog.getOpenFileName(self, "Its attitude (AEM), or Cancel for none", str(Path(oem).parent),
                                             "CCSDS AEM (*.aem *.txt *.kvn);;All files (*)")
        self.open_ephemeris_as_run(Path(oem), Path(aem) if aem else None)

    def open_ephemeris_as_run(self, oem: Path, aem: Path | None = None) -> bool:
        """Open ``oem`` (and ``aem``) as a read-only run: its scenario in
        the editor, unsaved, and the run in Results, the 3D view, the map
        and the Timeline as a run of it (engine.external_run). Nothing is
        simulated. False when the files cannot be opened (reported)."""
        from ..engine import external_run

        try:
            scenario, result = external_run.open_as_run(oem, aem)
        except (external_run.ExternalRunError, OSError) as exc:
            report(self, f"Could not open {Path(oem).name} as a run: {exc}")
            return False
        self._open_scenario(scenario, current_path=None, verb="Opened", files_from=Path(oem).parent)
        self._last_run_epoch_utc = scenario.epoch_utc
        self._last_run_scenario = scenario
        self._last_run_path = None
        self._last_run_file = None
        self._last_run_sil = False
        self._last_run_case = None
        self._run_open_serial = self._open_serial
        self.results_widget.set_layout_key(scenario.name)
        self._on_run_finished(result)
        return True

    def export_project(self, folder: Path, out: Path, include_results: bool = False) -> bool:
        """Write the project file ``out`` from the scenarios of ``folder``
        in a worker, with the progress strip and Cancel (Esc). False when it
        cannot start (a run or another project job goes)."""
        from .project_file_dialogs import ProjectJob

        job = ProjectJob("export", folder=Path(folder), out_path=Path(out), include_results=include_results,
                         runs_root=self.run_history.store_root)
        return self._start_project_job(job, f"Exporting the project {Path(out).name}...")

    def import_project(self, path: Path, folder: Path) -> bool:
        """Read the project file ``path`` into ``folder`` in a worker; the
        report opens when it is done. False when it cannot start."""
        from .project_file_dialogs import ProjectJob

        job = ProjectJob("import", path=Path(path), folder=Path(folder))
        return self._start_project_job(job, f"Importing the project {Path(path).name}...")

    def _start_project_job(self, job, message: str) -> bool:
        if getattr(self, "_running", False):
            report(self, _RUN_GOING, kind="info")
            return False  # the job never started and has no parent: dropping it is enough
        self._project_job = job
        job.progress.connect(self._on_project_progress)
        job.finished_ok.connect(self._on_project_done)
        job.failed.connect(self._on_project_failed)
        job.cancelled.connect(self._on_project_cancelled)
        self._start_busy(message, determinate=job.cancellable, cancellable=job.cancellable,
                         cancel_note="" if job.cancellable else "An import checks every file first, then moves "
                                                                 "them in one step: it is not cancelled.")
        if job.cancellable:
            self.commands.set_available("run.cancel")
        for command_id in ("file.export_project", "file.import_project"):
            self.commands.set_available(command_id, _RUN_GOING)
        _run_logger.info(message.rstrip("."))
        start_detached(job)  # no parent: the job outlives a window that goes while it runs (K-44)
        return True

    def _on_project_progress(self, done: int, total: int) -> None:
        if self._project_job is not None:
            self.run_progress.set_phase(f"Exporting the project: scenario {done} of {total}")
            self.run_progress.set_fraction(done / total if total else 1.0)

    def _end_project_job(self, message: str, state: str, text: str) -> None:
        job, self._project_job = self._project_job, None
        if job is not None:
            job.wait()  # it emitted from its last lines; start_detached lets it go after its finished
        self._stop_busy(message, state, text)
        for command_id in ("file.export_project", "file.import_project"):
            self.commands.set_available(command_id, "")

    def _on_project_done(self, result) -> None:
        from .. import project_file

        if isinstance(result, project_file.ExportReport):
            self._end_project_job("Project exported.", "idle", "Ready")
            left_out = [f"not a scenario, left out: {line}" for line in result.skipped]
            left_out += [f"not found, left out: {line}" for line in result.missing]
            for line in left_out:
                _run_logger.warning("Export Project: %s", line)
            runs = f", the last run of {len(result.results)}" if result.results else ""
            report(self, f"Wrote {result.path.name}: {len(result.scenarios)} scenarios, {result.files} files{runs}"
                   + (f"; {len(left_out)} left out (see the Log)" if left_out else ""),
                   kind="warning" if left_out else "success")
            return
        source = self._project_job.source if self._project_job is not None else None
        self._end_project_job("Project imported.", "idle", "Ready")
        self.show_project_report(result, source)
        report(self, f"Imported {len(result.scenarios)} scenarios into {result.folder}",
               kind="warning" if result.notes() else "success")

    def show_project_report(self, result, source: Path | None = None) -> None:
        """The import's report, in a window of its own (not modal)."""
        from .project_file_dialogs import ProjectImportReport

        if self._project_report is not None:
            self._project_report.close()
            self._project_report.deleteLater()
        dialog = self._project_report = ProjectImportReport(result, source, self)
        dialog.open_requested.connect(self._open_from_project_folder)
        dialog.show()

    def _open_from_project_folder(self, folder) -> None:
        if not self._confirm_discard_unsaved():
            return
        name, _ = QFileDialog.getOpenFileName(self, "Open scenario", str(folder), _FILE_FILTER)
        if name:
            self.open_path(Path(name))

    def _on_project_failed(self, message: str) -> None:
        kind = self._project_job.kind if self._project_job is not None else "export"
        self._end_project_job(f"Project {kind} failed.", "failed", "Failed")
        report(self, f"Could not {kind} the project: {message}. Nothing was written.")

    def _on_project_cancelled(self) -> None:
        self._end_project_job("Export cancelled.", "cancelled", "Cancelled")
        show_toast(self, "Export cancelled: no project file was written", kind="info")
