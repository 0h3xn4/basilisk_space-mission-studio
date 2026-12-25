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
"""End of Life › Re-entry casualty (preliminary): the DAS-like estimate of
``analyses.reentry`` for one spacecraft, with the population density the
user gives, computed in a worker thread. Labelled preliminary beside every
number; Save... writes its record.

Each figure has **How was this computed?** (slice TR-R1b-09): a cell of
the table (its fate, mass or casualty areas) or a row of the sheet under
it opens its trace (``ReentryEstimate.traces``) in the Trace panel
(``calculation_requested``)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QCheckBox, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from . import analysis_traces, copy_as_script, export_log, trace_affordance
from .analysis_staleness import NOT_CURRENT, StaleAnalysisBanner, scenario_key
from .background_threads import start_detached
from .data_table import DataTable, Row
from .theme import set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, NumberField, set_off_reason

PRELIMINARY = ("Preliminary estimate (DAS-like, simplified): not a substitute for DAS, DRAMA or SESAM. "
               "See the user manual, chapter 15, \"Analyses built on the 3D model\".")


class _Worker(QThread):
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, scenario, sc, base_dir, density, parent=None):
        super().__init__(parent)
        self._args = (scenario, sc, base_dir, density)

    def run(self) -> None:
        from ..analyses.reentry import reentry_estimate

        scenario, sc, base_dir, density = self._args
        try:
            self.finished_ok.emit(reentry_estimate(sc, base_dir, density, scenario))
        except Exception as exc:  # noqa: BLE001 -- shown on the page
            self.failed.emit(f"{type(exc).__name__}: {exc}")


#: The sheet's rows that show a figure, and the key of its trace (TR-R1b-09).
_SHEET_ROWS = {"Casualty area, survival-prone bound": "casualty_area",
               "Casualty area, demise-prone": "casualty_area_demise_prone", "Casualty risk": "risk"}


class ReentrySection(QGroupBox):
    """The re-entry casualty section of the End of Life page.
    ``calculation_requested(Explanation)``: How was this computed? on a
    figure."""

    calculation_requested = Signal(object)  # a gui.calculation_panel.Explanation

    def __init__(self, parent=None):
        super().__init__("Re-entry casualty (preliminary)", parent)
        self._scenario = None
        self._base_dir: Path | None = None
        self._worker: _Worker | None = None
        self.estimate = None
        self._computed_key = None  # scenario_key of the scenario the estimate shown was computed for (HF-02)
        self._verdict = ("", None)  # the verdict's text and tone, while it is current
        layout = QVBoxLayout(self)
        label = set_role(QLabel(PRELIMINARY), tone="caution")
        label.setWordWrap(True)
        layout.addWidget(label)
        row = QHBoxLayout()
        row.addWidget(QLabel("Spacecraft"))
        self.spacecraft_combo = ComboBox()
        row.addWidget(self.spacecraft_combo, 1)
        self.density_check = QCheckBox("Population density")
        self.density_check.setToolTip("People per km² under the re-entry: no default (model-analyses decision D-16)")
        row.addWidget(self.density_check)
        self.density_field = NumberField("/km²", minimum=0.0, maximum=1.0e5, decimals=2)
        self.density_field.setToolTip("People per km² under the re-entry.")
        self.density_check.toggled.connect(self._show_density)
        self._show_density(False)
        row.addWidget(self.density_field)
        self.compute_button = QPushButton("Estimate")  # secondary: the top bar's Run is the one accent (UI-03)
        self.compute_button.clicked.connect(self.compute)
        row.addWidget(self.compute_button)
        self.save_button = QPushButton("Save...")
        self.save_button.setToolTip("Write the estimate shown to a file.")
        set_off_reason(self.save_button, False, "Off: there is no estimate to save. Press Estimate first.")
        self.save_button.clicked.connect(self._save_clicked)
        row.addWidget(self.save_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        row.addWidget(self.copy_script_button)
        row.addStretch(1)  # the buttons at their own widths (UI audit UI-26)
        layout.addLayout(row)
        self.stale_banner = StaleAnalysisBanner("Estimate")  # computed for an earlier version (HF-02)
        self.stale_banner.rerun_requested.connect(self.compute)
        layout.addWidget(self.stale_banner)
        self.table = DataTable("Estimate breaks the 3D model's parts up at the break-up altitude and follows each "
                               "to the ground.")
        layout.addWidget(self.table)
        analysis_traces.install_table(self.table, self._trace_title, self._traces, self._keys,
                                      self.calculation_requested.emit)
        self.result_label = set_role(QLabel(""), role="strong")  # the verdict, in words
        self.result_label.setWordWrap(True)
        trace_affordance.install(self.result_label,
                                 lambda: analysis_traces.explanation(self._trace_title(), self._traces(), ["verdict"]),
                                 self.calculation_requested.emit, icon_shown=False)
        layout.addWidget(self.result_label)
        self.result_sheet = ValueSheet()  # the numbers behind it, a value per row
        layout.addWidget(self.result_sheet)
        self.notes_label = NoteList("note")
        layout.addWidget(self.notes_label)
        self._update_enabled()

    def set_scenario(self, scenario, base_dir: Path | None = None) -> None:
        self._scenario, self._base_dir = scenario, base_dir
        names = [sc.name for sc in scenario.spacecraft if sc.model is not None] if scenario is not None else []
        if names != [self.spacecraft_combo.itemText(i) for i in range(self.spacecraft_combo.count())]:
            current = self.spacecraft_combo.currentText()
            self.spacecraft_combo.clear()
            self.spacecraft_combo.addItems(names)
            if current in names:
                self.spacecraft_combo.setCurrentText(current)
        self._update_enabled()
        self._apply_staleness()

    def is_stale(self) -> bool:
        """Whether the estimate shown was computed for an earlier version of the scenario."""
        return self.estimate is not None and self.stale_banner.set_stale(self._computed_key, self._scenario)

    def _apply_staleness(self) -> None:
        """The banner, the verdict and Save for the estimate shown (HF-02)."""
        if self.estimate is None:
            self.stale_banner.hide()
            return
        stale = self.is_stale()
        text, tone = self._verdict
        self.result_label.setText(f"{NOT_CURRENT.capitalize()}: computed for an earlier version of the scenario."
                                  if stale else text)
        set_role(self.result_label, role="strong", tone=None if stale else tone)
        set_off_reason(self.save_button, not stale, "Off: the estimate is not current. Press Estimate again first.")

    def script_text(self) -> str | None:
        """The estimate shown as a Python program (Copy as script): the
        scenario's values estimated and ``api.reentry`` with the
        population density used."""
        from ..engine.analysis_script import Figure, analysis_script, value

        scenario = getattr(self, "_computed_scenario", None)
        if self.estimate is None or scenario is None:
            return None
        arguments = {"spacecraft": value(self.estimate.spacecraft),
                     "population_density_per_km2": value(getattr(self, "_computed_density", None)),
                     "base_dir": "SCENARIO_FOLDER"}
        figures = [Figure("Casualty area, survival-prone bound [m²]", "found.casualty_area_m2"),
                   Figure("Casualty area, demise-prone [m²]", "found.casualty_area_demise_prone_m2")]
        if self.estimate.risk is not None:
            figures += [Figure("Casualty risk", "found.risk"), Figure("Within the limit", "found.compliant")]
        return analysis_script("the re-entry estimate", scenario, self._base_dir, "api.reentry", arguments, figures)

    def _show_density(self, on: bool) -> None:
        set_off_reason(self.density_field, on, "Off: the estimate gives the casualty area without a casualty "
                                               "expectation. Tick Population density to give one.")

    def _update_enabled(self) -> None:
        if self._worker is not None:
            reason = "Off: an estimate is running."
        else:
            reason = ("Off: no spacecraft has a 3D model. Build one with Tools › 3D Model..., then come back."
                      if not self.spacecraft_combo.count() else "")
        set_off_reason(self.compute_button, not reason, reason)

    def compute(self) -> None:
        name = self.spacecraft_combo.currentText()
        sc = next((s for s in self._scenario.spacecraft if s.name == name), None) if self._scenario else None
        if sc is None or self._worker is not None:
            return
        density = self.density_field.value() if self.density_check.isChecked() else None
        self.result_label.setText(f"Estimating {name}...")
        self._computed_key = scenario_key(self._scenario)
        self._computed_scenario = self._scenario
        self._computed_density = density
        self.result_sheet.set_rows([])
        self._worker = _Worker(self._scenario, sc, self._base_dir, density)  # no parent (K-44)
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
        self.result_label.setText(f"Could not estimate: {message}")

    def _show(self, estimate) -> None:
        self.estimate = estimate
        rows = []
        for r in estimate.rows():
            fate = (f"demises at {r['demise_altitude_km']:.1f} km" if r["demise_altitude_km"] is not None
                    else f"lands: {r['surviving_mass_kg']:.2f} kg, {r['impact_energy_j']:.3g} J")
            rows.append(Row((r["part"], r["material"] or "(none)", f"{r['mass_kg']:g}", fate,
                             f"{r['casualty_area_m2']:.3f}", f"{r['demise_prone_casualty_area_m2']:.3f}"),
                            tooltips={3: r["note"]} if r["note"] else {}))
        self.table.set_table(("Part", "Material", "Mass [kg]", "Fate (eps = 1)", "Casualty area [m²]",
                              "Demise-prone [m²]"), rows, numeric=(2, 4, 5), stretch=3)
        self.table.fit_rows()
        rows = [("Casualty area, survival-prone bound", f"{estimate.casualty_area_m2:.3f}", "m²"),
                ("Casualty area, demise-prone", f"{estimate.casualty_area_demise_prone_m2:.3f}", "m²")]
        if estimate.risk is not None:
            verdict = "within" if estimate.compliant else "over"
            rows += [("Population density", f"{estimate.population_density_per_km2:g}", "people/km²"),
                     ("Casualty risk", f"{estimate.risk:.3g}", ""), ("Limit", f"{estimate.risk_limit:g}", "")]
            text = f"Casualty risk {verdict} the limit (NASA-STD-8719.14B)."
        else:
            text = "Give a population density for the casualty risk."
        self.result_sheet.set_rows(rows)
        analysis_traces.install_sheet(self.result_sheet, self._trace_title, self._traces, _SHEET_ROWS,
                                      self.calculation_requested.emit)
        self._verdict = (text, "critical" if estimate.compliant is False else None)
        self.result_label.setText(text)
        set_role(self.result_label, role="strong", tone=self._verdict[1])
        self.notes_label.set_notes(estimate.notes)
        set_off_reason(self.save_button, True, "")
        copy_as_script.turn(self.copy_script_button, True)
        self._apply_staleness()  # the scenario may have changed while it computed

    # -- How was this computed? (TR-R1b-09) --

    def _trace_title(self) -> str:
        return f"Re-entry: {self.estimate.spacecraft}" if self.estimate is not None else "Re-entry"

    def _traces(self) -> dict:
        return self.estimate.traces if self.estimate is not None else {}

    def _keys(self, row: int, column: int | None) -> list:
        fragments = self.estimate.fragments if self.estimate is not None else []
        if not 0 <= row < len(fragments):
            return []
        fragment = fragments[row].part
        key = f"fragment/{fragment}/"
        if column == 4:
            return [key + "casualty_area"]
        if column == 5:
            return [f"demise_prone/{fragment}/casualty_area"]
        return [key + "demise_altitude", key + "surviving_mass"]

    def _save_clicked(self) -> None:
        path, _filter = QFileDialog.getSaveFileName(self, "Save the re-entry estimate", "reentry.json", "JSON (*.json)")
        if path:
            self.save(Path(path))

    def save(self, path: Path) -> Path:
        from ..analyses import records

        written = records.write_record(path, records.reentry_record(
            getattr(self, "_computed_scenario", None) or self._scenario, self.estimate))  # the one estimated
        export_log.record("reentry_json", written)
        return written
