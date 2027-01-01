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
"""Results › Model Analyses: a run's model analyses
(``analyses.run_analyses``) for each spacecraft that asked for them: the
disturbance-torque budget with the momentum and the sizing, the blinding,
antenna obstruction, array shading, exposure and brightness tables, and
the findings. The series themselves are in Results › Plots and the
events on the Timeline. Save... writes the record and the tables with
their provenance.

Each figure has **How was this computed?** (slice TR-R1b-08): a table's
current cell, a cell of the momentum table or the largest momentum opens
its trace (``RunReport.traces``) in the Trace panel
(``calculation_requested``)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFileDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import analysis_traces, copy_as_script, export_log, trace_affordance
from .data_table import DataTable, Row
from .theme import set_role
from .value_sheet import NoteList, ValueSheet, ValueTable
from .widgets import ComboBox, DoubleSpinBox, layout_item_widget, set_off_reason

_NO_SPACECRAFT = ("No run yet, or no spacecraft of it sets model analyses. Set them in the 3D model editor, page Analyses, "
                  "then run.")
_TABLES = (("disturbance_torques", "Disturbance torques"), ("blinding", "Sensor blinding"),
           ("antenna_obstruction", "Antenna obstruction during passes"), ("array_shading", "Array shading"),
           ("surface_exposure", "Surface exposure (atomic oxygen, sun hours)"),
           ("brightness", "Brightness from the ground"))


#: Per table, the column of each figure and the key of its trace under ``<table key>/<row's name>/``
#: (TR-R1b-08); the first column names the row.
_FIGURES = {
    "disturbance_torques": ("disturbance", {"max_n_m": "max", "mean_n_m": "mean", "orbit_average_n_m": "orbit_average",
                                            "analytic_worst_n_m": "analytic_worst"}),
    "blinding": ("blinding", {"blinded_percent": "percent", "blinded_minutes": "minutes"}),
    "antenna_obstruction": ("obstruction", {"pass_minutes": "pass_minutes", "obstructed_minutes": "obstructed_minutes"}),
    "array_shading": ("shading", {"mean_shaded_percent": "mean", "max_shaded_percent": "max"}),
    "surface_exposure": ("exposure", {"ao_fluence_cm2": "ao_fluence", "sun_hours": "sun_hours",
                                      "erosion_um": "erosion"}),
    "brightness": ("brightness", {"visible_minutes": "visible_minutes", "brightest_mag": "brightest"}),
}


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.4g}"
    return str(value)


class ModelAnalysesWidget(QWidget):
    """The Model Analyses tab of Results. ``calculation_requested(Explanation)``:
    How was this computed? on a figure.

    A subject workspace shows its own part (workspaces review 2026-12, wave
    3): ``tables`` the keys of the tables it shows (None: all of them),
    ``sizing`` the momentum and the actuator sizing, ``lazy`` computes the
    report only while the widget shows (a page nobody opens costs nothing)."""

    calculation_requested = Signal(object)  # a gui.calculation_panel.Explanation

    def __init__(self, parent: QWidget | None = None, tables=None, sizing: bool = True, lazy: bool = False):
        super().__init__(parent)
        self._scenario = None
        self._result = None
        self._base_dir = None  # set_run
        self._shown_tables = tuple(key for key, _title in _TABLES if tables is None or key in tables)
        self._sizing_shown = sizing
        self._lazy = lazy
        self._dirty = False  # lazy: a run came while hidden
        self.report = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)  # the page's inset is the area's
        top = QHBoxLayout()
        top.addWidget(QLabel("Spacecraft"))
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.currentTextChanged.connect(lambda _name: self._show())
        top.addWidget(self.spacecraft_combo, 1)
        self.save_button = QPushButton("Save...")
        self.save_button.setToolTip("Write the record (model_analyses.json) and each table (CSV), each with its "
                                    "provenance, to a folder")
        self.save_button.clicked.connect(self._save_clicked)
        top.addWidget(self.save_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        layout.addLayout(copy_as_script.row(top, self.copy_script_button))
        self.summary_label = set_role(QLabel(""), tone="secondary")
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)
        # The momentum the disturbances build up, per body axis (never a sentence of numbers).
        self.momentum_table = ValueTable("Momentum [N·m·s]", ["", "x", "y", "z"], numeric=(1, 2, 3))
        self.momentum_sheet = ValueSheet()
        self.momentum_table.layout().addWidget(self.momentum_sheet)
        self.momentum_table.setVisible(False)
        layout.addWidget(self.momentum_table)
        # The wheels and torque rods the disturbances ask for (42 review I42-04): the secular and cyclic parts of
        # the momentum, the wheels' need with a margin set here, the time between dumps and the rods' dipole.
        self.sizing_group = QWidget()
        sizing_layout = QVBoxLayout(self.sizing_group)
        sizing_layout.setContentsMargins(0, 0, 0, 0)
        margin_row = QHBoxLayout()
        margin_row.addWidget(QLabel("Margin on the cyclic momentum"))
        self.wheel_margin_spin = DoubleSpinBox()
        self.wheel_margin_spin.setRange(0.0, 500.0)
        self.wheel_margin_spin.setDecimals(0)
        self.wheel_margin_spin.setSingleStep(5.0)
        self.wheel_margin_spin.setSuffix(" %")
        self.wheel_margin_spin.setToolTip("The wheels' momentum needed is the cyclic momentum times one plus this "
                                          "margin; the rest of what they hold fills with the secular torque")
        self.wheel_margin_spin.valueChanged.connect(lambda _value: self._show_sizing())
        margin_row.addWidget(self.wheel_margin_spin)
        margin_row.addStretch(1)
        self.sizing_table = ValueTable("Actuator sizing", ["", "x", "y", "z"], numeric=(1, 2, 3))
        sizing_layout.addWidget(self.sizing_table)
        sizing_layout.addLayout(margin_row)
        self.dipole_sheet = ValueSheet("Torque rods")
        sizing_layout.addWidget(self.dipole_sheet)
        self.sizing_group.setVisible(False)
        layout.addWidget(self.sizing_group)
        self._margin_traces: dict = {}  # the sizing's traces at the margin shown (_show_sizing)
        self.findings_label = NoteList("finding")
        layout.addWidget(self.findings_label)
        self.tables: dict = {}
        self.groups: dict = {}
        for key, title in _TABLES:
            if key not in self._shown_tables:
                continue
            table = DataTable()
            group = QGroupBox(title)
            QVBoxLayout(group).addWidget(table)
            layout.addWidget(group)
            self.tables[key], self.groups[key] = table, group
            analysis_traces.install_table(table, self._trace_title, self._traces,
                                          lambda row, column, key=key: self._keys(key, row, column),
                                          self.calculation_requested.emit)
        self.notes_label = NoteList("note")
        layout.addWidget(self.notes_label)
        layout.addStretch(1)

    @staticmethod
    def has_analyses(scenario) -> bool:
        return scenario is not None and any(sc.model_analyses is not None for sc in scenario.spacecraft)

    def set_run(self, scenario, result, base_dir=None) -> None:
        """The run's scenario and results (None: nothing to show), and the
        folder its model's relative mesh paths are read from."""
        self._scenario, self._result, self._base_dir = scenario, result, base_dir
        names = [sc.name for sc in scenario.spacecraft if sc.model_analyses is not None] if scenario else []
        self.spacecraft_combo.blockSignals(True)
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(names)
        set_off_reason(self.spacecraft_combo, bool(names), _NO_SPACECRAFT)
        self.spacecraft_combo.blockSignals(False)
        if self._lazy and not self.isVisible():
            self._dirty = True
            return
        self._show()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        if self._dirty:
            self._show()

    def script_text(self) -> str | None:
        """The analyses shown as a Python program (Copy as script): the
        run's scenario run again and ``api.model_analyses`` on it."""
        from ..engine.analysis_script import Figure, analysis_script, value

        if self.report is None or self._scenario is None:
            return None
        figures = [Figure(f"{key.capitalize()}: rows", f"len(found.{key})")
                   for key in ("blinding", "obstruction", "shading", "exposure", "brightness")]
        budget = self.report.disturbances
        if budget is not None and budget.momentum_n_m_s is not None:
            figures += [Figure(f"Momentum at the end, {axis} [N·m·s]",
                               f"float(found.disturbances.momentum_n_m_s[-1, {index}])")
                        for index, axis in enumerate("xyz")]
        if budget is not None and budget.momentum_per_orbit_n_m_s is not None:
            figures += [Figure(f"Momentum per orbit, {axis} [N·m·s]",
                               f"float(found.disturbances.momentum_per_orbit_n_m_s[{index}])")
                        for index, axis in enumerate("xyz")]
        return analysis_script("the model analyses", self._scenario, self._base_dir, "api.model_analyses",
                               {"result": "result", "spacecraft": value(self.report.spacecraft),
                                "base_dir": "SCENARIO_FOLDER"}, figures, run=self._scenario)

    def _show(self) -> None:
        from ..analyses import run_analyses

        self._dirty = False
        name = self.spacecraft_combo.currentText()
        sc = next((s for s in self._scenario.spacecraft if s.name == name), None) if self._scenario else None
        self.report = run_analyses.report(self._result, self._scenario, sc, self._base_dir) if sc and self._result else None
        self.save_button.setEnabled(self.report is not None)
        copy_as_script.turn(self.copy_script_button, self.report is not None)
        if self.report is None:
            self.summary_label.setText("Run a scenario whose spacecraft set model analyses to see them here.")
            for group in self.groups.values():
                group.setVisible(False)
            self.momentum_table.setVisible(False)
            self.sizing_group.setVisible(False)
            self.findings_label.set_notes([])
            self.notes_label.set_notes([])
            return
        tables = self.report.tables()
        for key, table in self.tables.items():
            rows = tables.get(key, [])
            self.groups[key].setVisible(bool(rows))
            if rows:
                columns = list(rows[0])
                table.set_table(columns, [Row(tuple(_text(r.get(c)) for c in columns)) for r in rows],
                                numeric=range(1, len(columns)), stretch=0)
                table.fit_rows()
        budget = self.report.disturbances if self._sizing_shown else None
        if budget is not None:
            per_orbit = budget.required_momentum_n_m_s()
            span = "per orbit" if budget.momentum_per_orbit_n_m_s is not None else "over the run"
            rows = [[f"Needed {span}"] + [f"{v:.4g}" for v in per_orbit]]
            if budget.wheel_capacity_n_m_s is not None:
                rows.append(["The wheels hold"] + [f"{v:.4g}" for v in budget.wheel_capacity_n_m_s])
            self.momentum_table.set_rows(rows)
            self.momentum_sheet.set_rows([("Largest over the run", f"{budget.momentum_max_n_m_s:.4g}", "N·m·s")])
            self._install_momentum(budget)
            self.momentum_table.setVisible(True)
            self._show_sizing()
            self.sizing_group.setVisible(True)
            self.summary_label.setText("From the disturbance torques of the run, in the body frame.")
        elif self._sizing_shown:
            self.momentum_table.setVisible(False)
            self.sizing_group.setVisible(False)
            self.summary_label.setText("No disturbance torques recorded (model_analyses.disturbance_torques).")
        else:
            self.momentum_table.setVisible(False)
            self.sizing_group.setVisible(False)
            shown = [title for key, title in _TABLES if key in self._shown_tables and tables.get(key)]
            self.summary_label.setText("From the run's model analyses." if shown else
                                       "The run's model analyses have none of these tables: set them on the "
                                       "spacecraft's model analyses, then run again.")
        findings = self.report.findings()
        self.findings_label.set_notes(findings)
        notes = list(self.report.notes) + (list(budget.notes) if budget is not None else [])
        self.notes_label.set_notes(notes)

    def _show_sizing(self) -> None:
        """The actuator sizing at the margin of the spin box."""
        budget = self.report.disturbances if self.report is not None and self._sizing_shown else None
        if budget is None:
            return
        sizing = budget.sizing(self.wheel_margin_spin.value() / 100.0)
        span = "over the whole orbits" if sizing.whole_orbits else "over the run"
        self.sizing_table.title_label.setText(f"Actuator sizing ({span}, body frame)")
        self.sizing_table.set_rows(sizing.rows())
        dipole = sizing.dipole_rows()
        self.dipole_sheet.set_rows(dipole)
        self.dipole_sheet.setVisible(bool(dipole))
        # The needed momentum and the time between dumps follow the margin shown: their traces are made again at
        # it, next to the run's (which hold them at margin 0).
        from ..analyses import run_analyses

        cyclic = self._traces().get("sizing/cyclic/x")
        prefix = cyclic.id[:-len("sizing/cyclic/x")] if cyclic is not None and cyclic.id else ""
        self._margin_traces = run_analyses.sizing_margin_traces(prefix, sizing)
        for row, kind in enumerate(("sizing/secular", "sizing/cyclic", "sizing/needed", "momentum/wheels",
                                    "sizing/dumps"), start=1):
            for column, axis in enumerate("xyz", start=1):
                cell = layout_item_widget(self.sizing_table.grid, row, column)
                key = f"{kind}/{axis}"
                if cell is not None and key in self._sizing_traces():
                    trace_affordance.install(cell,
                                             lambda key=key: analysis_traces.explanation(self._trace_title(),
                                                                                         self._sizing_traces(), [key]),
                                             self.calculation_requested.emit, icon_shown=False)
        if dipole:
            analysis_traces.install_sheet(self.dipole_sheet, self._trace_title, self._traces,
                                          {"Dipole to cancel the secular torque": "sizing/dipole"},
                                          self.calculation_requested.emit)

    # -- How was this computed? (TR-R1b-08) --

    def _trace_title(self) -> str:
        return f"Model analyses: {self.report.spacecraft}" if self.report is not None else "Model analyses"

    def _traces(self) -> dict:
        return self.report.traces if self.report is not None else {}

    def _sizing_traces(self) -> dict:
        """The run's traces, with the sizing's at the margin shown."""
        return {**self._traces(), **self._margin_traces}

    def _keys(self, table: str, row: int, column: int | None) -> list:
        rows = self.report.tables().get(table, []) if self.report is not None else []
        if not 0 <= row < len(rows):
            return []
        area, figures = _FIGURES[table]
        columns = list(rows[0])
        name = list(self.report.disturbances.sources)[row] if table == "disturbance_torques" else rows[row][columns[0]]
        chosen = figures.get(columns[column]) if column is not None and 0 <= column < len(columns) else None
        return [f"{area}/{name}/{figure}" for figure in ([chosen] if chosen else []) + list(figures.values())]

    def _install_momentum(self, budget) -> None:
        """The action on each cell of the momentum table and on the largest
        momentum (their labels are made again with each spacecraft)."""
        for row, kind in enumerate(("needed", "wheels"), start=1):
            for column, axis in enumerate("xyz", start=1):
                cell = layout_item_widget(self.momentum_table.grid, row, column)
                if cell is not None:
                    key = f"momentum/{kind}/{axis}"
                    trace_affordance.install(cell,
                                             lambda key=key: analysis_traces.explanation(self._trace_title(),
                                                                                         self._traces(), [key]),
                                             self.calculation_requested.emit, icon_shown=False)
        analysis_traces.install_sheet(self.momentum_sheet, self._trace_title, self._traces,
                                      {"Largest over the run": "momentum/max"}, self.calculation_requested.emit)

    def _save_clicked(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Save the model analyses to a folder")
        if folder:
            self.save(Path(folder))

    def save(self, folder: Path) -> list[Path]:
        from ..analyses import records

        record = records.run_record(self._scenario, self.report, self._result)
        folder.mkdir(parents=True, exist_ok=True)
        written = [records.write_record(folder / "model_analyses.json", record)]
        written += records.write_tables(self.report.tables(), folder, record)
        export_log.record("model_analyses", folder)
        return written
