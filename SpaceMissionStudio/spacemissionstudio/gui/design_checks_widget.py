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
"""Spacecraft model › Design checks (it was Run › Design Checks until the
workspaces review 2026-12, slice M-1): the static checks of a spacecraft's
3D model (``analyses.design_checks``) on one page.

The checks run in a worker thread when Check is pressed (a mesh model can
take seconds): fields of view, thrusters and plumes, the mass budget with
maturity margins, and the launcher envelope, each in its table, with the
findings above them (the same findings the Problems panel lists). Save...
writes the record (JSON) and each table (CSV) with its provenance.

Each figure has **How was this computed?** (slice TR-R1b-07): a table's
current cell, or a row of the sheets under the tables, opens its trace
(``DesignReport.traces``) in the Trace panel (``calculation_requested``).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import analysis_traces, copy_as_script, export_log
from .background_threads import start_detached
from .data_table import DataTable, Row
from .theme import set_role
from .value_sheet import NoteList, ValueSheet
from .analysis_staleness import StaleAnalysisBanner, scenario_key
from .widgets import ComboBox, EmptyState, set_off_reason

STIFFNESS_NOTE = ("Launcher compatibility here is geometry, mass and centre of mass only: stiffness and "
                  "fundamental frequencies need a structural model and are not checked.")


class _Worker(QThread):
    finished_ok = Signal(object)  # DesignReport
    failed = Signal(str)

    def __init__(self, sc, base_dir, parent=None):
        super().__init__(parent)
        self._sc, self._base_dir = sc, base_dir

    def run(self) -> None:
        from ..analyses.design_checks import design_checks

        try:
            self.finished_ok.emit(design_checks(self._sc, base_dir=self._base_dir))
        except Exception as exc:  # noqa: BLE001 -- shown on the page, not raised in the thread
            self.failed.emit(f"{type(exc).__name__}: {exc}")


def _kg(value) -> str:
    """A mass in a table cell; "unknown" for a line whose mass is a
    placeholder of the equipment list (analyses.mass_budget)."""
    return "unknown" if value is None else f"{value:.2f}"


def _group(title: str, table: DataTable) -> QGroupBox:
    group = QGroupBox(title)
    QVBoxLayout(group).addWidget(table)
    group.setVisible(False)
    return group


#: The sheets' rows that show a figure, and the key of its trace (TR-R1b-07).
_MASS_ROWS = {"Basic dry mass": "mass/basic_dry", "+ Growth": "mass/growth", "+ System margin": "mass/system_margin",
              "+ Propellant": "mass/propellant", "= Launch mass": "mass/launch_mass", "Headroom": "mass/headroom"}
_LAUNCHER_ROWS = {"Parts outside": "launcher/parts_outside", "Faceting error, at most": "launcher/faceting_error",
                  "Centre of mass above the separation plane": "launcher/com_height",
                  "Centre of mass off the axis": "launcher/com_lateral"}


class DesignChecksWidget(QWidget):
    """The Design checks page. ``calculation_requested(Explanation)``: How
    was this computed? on a figure."""

    calculation_requested = Signal(object)  # a gui.calculation_panel.Explanation

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._scenario = None
        self._base_dir: Path | None = None
        self._worker: _Worker | None = None
        self.report = None
        self._checked_key = None  # scenario_key of the scenario the report shown was checked for (HF-02)
        self._checked_scenario = None
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("Spacecraft"))
        self.spacecraft_combo = ComboBox()
        top.addWidget(self.spacecraft_combo, 1)
        self.check_button = QPushButton("Check")  # secondary: the top bar's Run is the one accent (UI-03)
        self.check_button.setToolTip("Check the spacecraft's 3D model: fields of view, thrusters and plumes, mass "
                                     "budget, launcher envelope")
        self.check_button.clicked.connect(self.check)
        top.addWidget(self.check_button)
        self.save_button = QPushButton("Save...")
        self.save_button.setToolTip("Write the record (design_checks.json) and each table (CSV), each with its "
                                    "provenance, to a folder")
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self._save_clicked)
        top.addWidget(self.save_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        top.addWidget(self.copy_script_button)
        layout.addLayout(top)
        self.status_label = set_role(QLabel("Inputs: the spacecraft's 3D model (Tools › 3D Model...): its "
                                            "mounted equipment, stowed configuration, maturity categories and "
                                            "launcher."), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.stale_banner = StaleAnalysisBanner("Check")  # checked for an earlier version (HF-02)
        self.stale_banner.rerun_requested.connect(self.check)
        layout.addWidget(self.stale_banner)
        # Before the first check: the empty state with Check, not "No design finding." (UI audit UI-45).
        self.empty_state = EmptyState("Not checked yet", "Check lists the fields of view, the thrusters and plumes, "
                                      "the mass budget and the launcher envelope here, with their findings.", "Check",
                                      compact=True)
        self.empty_state.button.clicked.connect(self.check)
        layout.addWidget(self.empty_state)
        # One Check on the page: the row's own shows once the empty state has gone (as an empty list's Add, B3).
        self.check_button.setVisible(False)
        self.findings_label = NoteList("finding", empty="No design finding.")
        self.findings_label.setVisible(False)  # until a check has run: then its findings, or that there are none
        layout.addWidget(self.findings_label)
        self.fov_table = DataTable("No mounted sensor, camera or antenna with a field of view.")
        self.thruster_table = DataTable("No thruster with a position and a direction.")
        self.plume_table = DataTable("No thruster with a plume half-angle.")
        self.mass_table = DataTable("No mass.")
        self.launcher_table = DataTable("Every part is inside the envelope.")
        self.fov_group = _group("Field of view obstruction", self.fov_table)
        self.thruster_group = _group("Thruster authority (beginning and end of life)", self.thruster_table)
        self.plume_group = _group("Plume impingement (geometry only)", self.plume_table)
        self.mass_group = _group("Mass budget", self.mass_table)
        self.launcher_group = _group("Launcher envelope", self.launcher_table)
        for group in (self.fov_group, self.thruster_group, self.plume_group, self.mass_group, self.launcher_group):
            layout.addWidget(group)
        # Under each table, its sums and its verdict, a value per row.
        self.mass_sheet = ValueSheet()
        self.mass_group.layout().addWidget(self.mass_sheet)
        self.launcher_sheet = ValueSheet()
        self.launcher_group.layout().addWidget(self.launcher_sheet)
        self.notes_label = NoteList("note", [STIFFNESS_NOTE])
        layout.addWidget(self.notes_label)
        layout.addStretch(1)
        for table, keys_of in ((self.fov_table, self._fov_keys), (self.thruster_table, self._thruster_keys),
                               (self.plume_table, self._plume_keys), (self.mass_table, self._mass_keys),
                               (self.launcher_table, self._launcher_keys)):
            analysis_traces.install_table(table, self._trace_title, self._traces, keys_of,
                                          self.calculation_requested.emit)
        self._update_enabled()

    # -- How was this computed? (TR-R1b-07) --

    def _trace_title(self) -> str:
        return f"Design checks: {self.report.spacecraft}" if self.report is not None else "Design checks"

    def _traces(self) -> dict:
        return self.report.traces if self.report is not None else {}

    def _fov_keys(self, row: int, column: int | None) -> list:
        found = self.report.fov.obstructions if self.report is not None and self.report.fov is not None else []
        if not 0 <= row < len(found):
            return []
        o = found[row]
        key = f"fov/{o.item}/{o.configuration}/"
        parts = [f"{key}part/{part}" for part in o.by_part] if column == 5 else []
        return parts + [key + ("standard_error" if column == 4 else "blocked"), key + "blocked"]

    def _thruster_keys(self, row: int, column: int | None) -> list:
        authority = self.report.authority if self.report is not None else None
        if authority is None or not 0 <= row < len(authority.columns):
            return []
        key = f"thruster/{authority.columns[row].name}/"
        return [key + {3: "torque_eol", 4: "arm_change"}.get(column, "torque_bol"), key + "torque_bol"]

    def _plume_keys(self, row: int, column: int | None) -> list:
        plumes = self.report.plumes if self.report is not None else []
        if not 0 <= row < len(plumes):
            return []
        key = f"plume/{plumes[row].thruster}/"
        parts = [f"{key}part/{part}" for part in plumes[row].by_part] if column == 3 else []
        return parts + [key + "blocked"]

    def _mass_keys(self, row: int, column: int | None) -> list:
        chosen = "growth_percent" if column == 4 else "growth_kg"
        return [f"mass/line/{row}/{chosen}", f"mass/line/{row}/growth_kg"]

    def _launcher_keys(self, row: int, column: int | None) -> list:
        check = self.report.launcher if self.report is not None else None
        if check is None or not 0 <= row < len(check.protrusions):
            return []
        return [f"launcher/part/{check.protrusions[row].part}/outside"]

    def set_scenario(self, scenario, base_dir: Path | None = None) -> None:
        self._scenario, self._base_dir = scenario, base_dir
        current = self.spacecraft_combo.currentText()
        names = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        if names != [self.spacecraft_combo.itemText(i) for i in range(self.spacecraft_combo.count())]:
            self.spacecraft_combo.clear()
            self.spacecraft_combo.addItems(names)
            if current in names:
                self.spacecraft_combo.setCurrentText(current)
        self._update_enabled()
        self._apply_staleness()

    def is_stale(self) -> bool:
        """Whether the report shown was checked for an earlier version of the scenario."""
        return self.report is not None and self.stale_banner.set_stale(self._checked_key, self._scenario)

    def script_text(self) -> str | None:
        """The checks shown as a Python program (Copy as script): the
        scenario's values checked and ``api.design_checks`` with the rays
        per cone used."""
        from ..engine.analysis_script import Figure, analysis_script, value

        scenario = self._checked_scenario
        if self.report is None or scenario is None:
            return None
        arguments = {"spacecraft": value(self.report.spacecraft), "samples": value(self.report.samples),
                     "base_dir": "SCENARIO_FOLDER"}
        figures = [Figure("Findings", "[str(finding) for finding in found.findings()]")]
        if self.report.mass is not None:
            figures += [Figure("Launch mass [kg]", "found.mass.launch_mass_kg"),
                        Figure("Mass headroom [kg]", "found.mass.headroom_kg")]
        return analysis_script("the design checks", scenario, self._base_dir, "api.design_checks", arguments,
                               figures)

    def _apply_staleness(self) -> None:
        """The banner and Save for the report shown (HF-02)."""
        if self.report is None:
            self.stale_banner.hide()
            return
        set_off_reason(self.save_button, not self.is_stale(), "Off: the checks are not current. Press Check again "
                                                              "first.")

    def _update_enabled(self) -> None:
        self.check_button.setEnabled(self._scenario is not None and self.spacecraft_combo.count() > 0
                                     and self._worker is None)
        self.empty_state.button.setEnabled(self.check_button.isEnabled())

    def _spacecraft(self):
        name = self.spacecraft_combo.currentText()
        return next((sc for sc in self._scenario.spacecraft if sc.name == name), None) if self._scenario else None

    def check(self) -> None:
        sc = self._spacecraft()
        if sc is None or self._worker is not None:
            return
        self.status_label.setText(f"Checking {sc.name}...")
        self._checked_key, self._checked_scenario = scenario_key(self._scenario), self._scenario
        self._worker = _Worker(sc, self._base_dir)  # no parent (K-44, background_threads.start_detached)
        self._worker.finished_ok.connect(self._show)
        self._worker.failed.connect(self._show_error)
        self._worker.finished.connect(self._worker_done)
        self._update_enabled()
        start_detached(self._worker)

    def wait_for_worker(self, timeout_ms: int = 60000) -> None:
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def _worker_done(self) -> None:
        self._worker = None
        self._update_enabled()

    def _show_error(self, message: str) -> None:
        self.status_label.setText(f"The checks could not run: {message}")

    def _show(self, report) -> None:
        self.report = report
        findings = report.findings()
        self.empty_state.setVisible(False)
        self.check_button.setVisible(True)  # to check again, or another spacecraft
        self.findings_label.setVisible(True)
        self.findings_label.set_notes(findings)
        rows = report.fov.rows() if report.fov is not None else []
        self.fov_table.set_table(("Item", "Configuration", "Field of view [deg]", "Blocked [%]", "+- [%]",
                                  "Blocking parts"),
                                 [Row((r["item"], r["configuration"], f"{r['field_of_view_deg']:g}",
                                       f"{r['blocked_percent']:.1f}", f"{r['standard_error_percent']:.1f}",
                                       r["blocking_parts"])) for r in rows], numeric=(2, 3, 4), stretch=5)
        self.fov_group.setVisible(report.fov is not None)
        authority = report.authority
        self.thruster_table.set_table(("Thruster", "Thrust [N]", "Torque, beginning of life [N*m]",
                                       "Torque, end of life [N*m]", "Arm moves [mm]"),
                                      [Row((r["thruster"], f"{r['thrust_n']:g}",
                                            " ".join(f"{v:.4g}" for v in r["torque_bol_n_m"]),
                                            " ".join(f"{v:.4g}" for v in r["torque_eol_n_m"]),
                                            f"{1000.0 * r['arm_change_m']:.1f}"))
                                       for r in (authority.rows() if authority is not None else [])],
                                      numeric=(1, 4), stretch=2)
        self.thruster_group.setVisible(authority is not None)
        if authority is not None:
            self.thruster_group.setTitle(f"Thruster authority: rank {authority.rank('bol')} of 6 at the beginning "
                                         f"of life, {authority.rank('eol')} at the end")
        self.plume_table.set_table(("Thruster", "Half-angle [deg]", "Cone meeting parts [%]", "Parts"),
                                   [Row((p.thruster, f"{p.half_angle_deg:g}", f"{100.0 * p.blocked_fraction:.1f}",
                                         ", ".join(p.by_part))) for p in report.plumes], numeric=(1, 2), stretch=3)
        self.plume_group.setVisible(bool(report.plumes))
        mass = report.mass
        self.mass_table.set_table(("Item", "Subsystem", "Maturity", "Basic [kg]", "Growth [%]", "Growth [kg]"),
                                  [Row((r["item"], r["subsystem"], r["maturity"], _kg(r["basic_mass_kg"]),
                                        f"{r['growth_percent']:g}", _kg(r["growth_kg"])),
                                       tooltips={4: r["column"]}) for r in mass.rows()], numeric=(3, 4, 5), stretch=0)
        self.mass_group.setVisible(True)
        self.mass_group.setTitle(f"Mass budget ({mass.policy})")
        rows = [("Basic dry mass", f"{mass.basic_dry_kg:.2f}", "kg"), ("+ Growth", f"{mass.growth_kg:.2f}", "kg"),
                ("+ System margin", f"{mass.system_margin_kg:.2f}", "kg"),
                ("+ Propellant", f"{mass.propellant_kg:.2f}", "kg"), ("= Launch mass", f"{mass.launch_mass_kg:.2f}", "kg")]
        if mass.mass_limit_kg is not None:
            rows += [("Launch mass limit", f"{mass.mass_limit_kg:g}", "kg"), ("Headroom", f"{mass.headroom_kg:.2f}", "kg")]
        self.mass_sheet.set_rows(rows)
        analysis_traces.install_sheet(self.mass_sheet, self._trace_title, self._traces, _MASS_ROWS,
                                      self.calculation_requested.emit)
        self.mass_sheet.note_label.setText("" if mass.mass_limit_kg is None else
                                           f"Limit from {mass.limit_source or 'no source given'}.")
        self.mass_sheet.note_label.setVisible(mass.mass_limit_kg is not None)
        check = report.launcher
        self.launcher_table.set_table(("Part", "Outside [mm]", "Where"),
                                      [Row((p.part, f"{1000.0 * p.distance_m:.0f}", p.where))
                                       for p in (check.protrusions if check is not None else [])], numeric=(1,),
                                      stretch=2)
        self.launcher_group.setVisible(check is not None)
        if check is not None:
            rows = [("Envelope", check.envelope, ""), ("Configuration", check.configuration, ""),
                    ("Parts outside", "none" if check.fits else f"{len(check.protrusions)}", ""),
                    ("Faceting error, at most", f"{1000.0 * check.largest_faceting_error_m:.2f}", "mm")]
            if check.mass_kg is not None:
                rows += [("Centre of mass above the separation plane", f"{check.com_height_m:.3f}", "m"),
                         ("Centre of mass off the axis", f"{check.com_lateral_m:.3f}", "m")]
            self.launcher_sheet.set_rows(rows)
            analysis_traces.install_sheet(self.launcher_sheet, self._trace_title, self._traces, _LAUNCHER_ROWS,
                                          self.calculation_requested.emit)
            self.launcher_sheet.note_label.setText(f"Envelope from {check.source or 'no source given'}.")
            self.launcher_sheet.note_label.setVisible(True)
        else:
            self.launcher_sheet.set_rows([])
        notes = [f"field of view not checked: {item}: {why}" for item, why in
                 (report.fov.skipped if report.fov is not None else [])]
        notes += [f"plume not checked: {item}: {why}" for item, why in report.plume_skipped]
        for part in (authority, mass, check):
            notes += list(getattr(part, "notes", []) or [])
        self.notes_label.set_notes(notes + [STIFFNESS_NOTE])
        self.status_label.setText(f"{report.spacecraft}: checked with {report.samples} rays per cone.")
        self.save_button.setEnabled(True)
        copy_as_script.turn(self.copy_script_button, True)
        self._apply_staleness()  # the scenario may have changed while it checked

    def _save_clicked(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Save the design checks to a folder")
        if folder:
            self.save(Path(folder))

    def save(self, folder: Path) -> list[Path]:
        """The record and the tables in ``folder``; returns the files written."""
        from ..analyses import records

        record = records.design_record(self._checked_scenario or self._scenario, self.report)  # the one checked
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "design_checks.json"
        records.write_record(path, record)
        written = [path, *records.write_tables(records.design_tables(self.report), folder, record)]
        export_log.record("design_checks", folder)
        self.status_label.setText(f"Saved {len(written)} file(s) to {folder}")
        return written
