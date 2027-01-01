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

"""Delta-V and propellant budget in the manner of ESA's AD10 guideline
(EOP-FM/2024-07-177; see engine/propellant_budget.py):

* :class:`BudgetInputsGroup` -- the inputs, a tab of the spacecraft editor
  (saved with the spacecraft as ``propellant_budget``);
* :class:`BudgetWidget` -- the "Budget" tab: the budget table for one
  spacecraft, using the last run for the simulated contributors; the
  launch-delay sweep (AD10 Sec. 5.5: launches up to 5 years late); and
  the altitude trade (that sweep at several altitudes, against the tank).
"""

from __future__ import annotations


from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from . import copy_as_script, export_log, trace_affordance
from .. import output_provenance
from ..schema.scenario import SUPPORTED_DISPOSALS, PropellantBudgetConfig
from .analysis_staleness import StaleAnalysisBanner, scenario_key
from .background_threads import start_detached
from .calculation_panel import Explanation
from .chained_inputs_panel import ChainedInputsPanel
from .data_table import DataTable, Row
from .field_paths import tag
from .theme import CONTROL_HEIGHT, SPACE, set_role
from .value_sheet import NoteList, ValueSheet
from .model_choice import ModelChoiceField
from .widgets import ComboBox, precise_spin, set_off_reason

_DISPOSAL_LABELS = {
    "uncontrolled_reentry": "Uncontrolled re-entry (lower perigee)",
    "controlled_reentry": "Controlled re-entry",
    "graveyard": "Graveyard orbit (GEO)",
    "none": "None",
}


def _spin(minimum, maximum, value, decimals=2, suffix=""):
    return precise_spin(minimum, maximum, value, decimals=decimals, suffix=suffix)  # " deg" shows "°" (UI-35)


class _OptionalValue(QWidget):
    """A value that can instead come "from the last run"."""

    def __init__(self, value: float | None, suffix: str, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.from_run = QCheckBox("from last run")
        self.spin = _spin(0.0, 1.0e5, value or 0.0, suffix=suffix)
        layout.addWidget(self.from_run)
        layout.addWidget(self.spin, 1)
        self.from_run.toggled.connect(lambda on: self.spin.setEnabled(not on))
        self.from_run.setChecked(value is None)
        self.spin.setEnabled(value is not None)

    def value(self) -> float | None:
        return None if self.from_run.isChecked() else self.spin.value()


# The sheets' values with a trace of the budget (slice TR-R1a-15): (sheet, row, key of Budget.traces).
# The iterations are an intermediate of the total's trace.
_SHEET_TRACES = (("totals_sheet", "Propellant", "total_propellant"), ("inputs_sheet", "Dry mass", "dry_mass"),
                 ("inputs_sheet", "Efficiency", "efficiency"), ("inputs_sheet", "Iterations", "total_propellant"))


class BudgetInputsGroup(QGroupBox):
    """The budget inputs of one spacecraft. Checked: the spacecraft keeps
    a ``propellant_budget``; unchecked: none (the defaults are used)."""

    def __init__(self, config: PropellantBudgetConfig | None, parent=None):
        super().__init__("Delta-V and propellant budget (ESA AD10)", parent)
        self.setCheckable(True)
        self.setChecked(config is not None)
        c = config or PropellantBudgetConfig()
        layout = QVBoxLayout(self)

        general = QFormLayout()
        self.mission_years = _spin(0.1, 30.0, c.mission_years, suffix=" years")
        general.addRow("Mission duration", self.mission_years)
        self.dry_includes_margin = QCheckBox("Dry mass already includes margins")
        self.dry_includes_margin.setChecked(c.dry_mass_includes_margin)
        general.addRow(self.dry_includes_margin)
        self.system_margin = _spin(0.0, 99.0, c.system_margin_fraction * 100.0, suffix=" %")
        self.system_margin.setToolTip("AD10 Sec. 5.10: 15% when no other margin policy applies. Shown in %, "
                                      "saved as a fraction (system_margin_fraction).")
        general.addRow("System margin on dry mass", self.system_margin)
        self.tank_capacity = _spin(0.0, 1.0e5, c.tank_capacity_kg, decimals=3, suffix=" kg")
        self.tank_capacity.setToolTip("Maximum propellant load: the residual (1%) and uncertainty (2%) are "
                                      "taken from it. 0: the budget's own total.")
        general.addRow("Tank capacity", self.tank_capacity)
        self.isp = _spin(0.0, 1.0e5, c.isp_s or 0.0, decimals=1, suffix=" s")
        self.isp.setSpecialValueText("orbit thruster's")
        general.addRow("Specific impulse", self.isp)
        self.thrust_angle = _spin(0.0, 89.9, c.thrust_angle_deg, suffix=" deg")
        self.misalignment = _spin(0.0, 89.9, c.misalignment_deg, suffix=" deg")
        self.plume = _spin(0.01, 1.0, c.plume_efficiency, decimals=3)
        self.modulation = _spin(0.01, 1.0, c.modulation_efficiency, decimals=3)
        general.addRow("Thrust angle / misalignment", _pair(self.thrust_angle, self.misalignment))
        general.addRow("Plume / modulation efficiency", _pair(self.plume, self.modulation))
        layout.addLayout(general)

        bol = QFormLayout()
        self.injection_sma = _spin(0.0, 1.0e4, c.injection_sma_error_km, suffix=" km")
        self.injection_ecc = _spin(0.0, 0.5, c.injection_eccentricity_error, decimals=5)
        self.injection_inc = _spin(0.0, 90.0, c.injection_inclination_error_deg, decimals=3, suffix=" deg")
        self.injection_raan = _spin(0.0, 1.0e4, c.injection_raan_delta_v_m_s, suffix=" m/s")
        self.acquisition = _spin(0.0, 1.0e4, c.orbit_acquisition_delta_v_m_s, suffix=" m/s")
        bol.addRow("Injection error (2-sigma): a", self.injection_sma)
        bol.addRow("Injection error: e vector", self.injection_ecc)
        bol.addRow("Injection error: inclination", self.injection_inc)
        bol.addRow("RAAN / local time correction", self.injection_raan)
        bol.addRow("Orbit acquisition", self.acquisition)
        layout.addWidget(_titled("Beginning of life", bol))

        ops = QFormLayout()
        self.transfer = _spin(0.0, 1.0e4, c.transfer_delta_v_m_s, suffix=" m/s")
        self.in_plane = _OptionalValue(c.in_plane_control_delta_v_m_s, " m/s")
        self.out_of_plane = _OptionalValue(c.out_of_plane_control_delta_v_m_s, " m/s")
        self.formation = _OptionalValue(c.formation_delta_v_m_s, " m/s")
        self.cam_count = _spin(0.0, 1.0e4, c.collision_avoidance_count, decimals=1)
        self.cam_count.setToolTip("Collision avoidances over the mission, e.g. from ESA's DRAMA; the budget "
                                  "counts four times as many (AD10 Sec. 5.6).")
        self.attitude_kg = _spin(0.0, 1.0e4, c.attitude_thruster_propellant_kg, decimals=3, suffix=" kg")
        self.attitude_kg.setToolTip("Attitude control by thrusters; the budget doubles it (AD10 Sec. 5.6).")
        self.hall_kg = _spin(0.0, 1.0e4, c.hall_thruster_ignition_kg, decimals=3, suffix=" kg")
        ops.addRow("Orbit transfers", self.transfer)
        ops.addRow("In-plane orbit control", self.in_plane)
        ops.addRow("Out-of-plane orbit control", self.out_of_plane)
        ops.addRow("Formation keeping", self.formation)
        ops.addRow("Collision avoidances", self.cam_count)
        ops.addRow("Thruster attitude control", self.attitude_kg)
        ops.addRow("Hall thruster ignitions", self.hall_kg)
        layout.addWidget(_titled("Operations", ops))

        eol = QFormLayout()
        self.disposal = ComboBox()
        for key in SUPPORTED_DISPOSALS:
            self.disposal.addItem(_DISPOSAL_LABELS[key], key)
        self.disposal.setCurrentIndex(SUPPORTED_DISPOSALS.index(c.disposal))
        self.disposal_years = _spin(0.1, 25.0, c.disposal_lifetime_years, suffix=" years")
        self.disposal_years.setToolTip("Orbit lifetime after the disposal burn: 5 years under ESA's LEO rule.")
        self.clearance = _spin(0.0, 1.0e3, c.clearance_sma_drop_km, suffix=" km")
        self.clearance.setToolTip("Drop out of the operational orbit first; AD10 suggests >= 5 km in formation.")
        self.controlled_dv = _spin(0.0, 1.0e4, c.controlled_reentry_delta_v_m_s, suffix=" m/s")
        self.controlled_last = _spin(0.0, 1.0e4, c.controlled_reentry_last_burn_m_s, suffix=" m/s")
        eol.addRow("Disposal", self.disposal)
        eol.addRow("Lifetime after disposal", self.disposal_years)
        eol.addRow("Clearance (lower a by)", self.clearance)
        eol.addRow("Controlled re-entry: earlier burns", self.controlled_dv)
        eol.addRow("Controlled re-entry: last burn", self.controlled_last)
        layout.addWidget(_titled("End of life", eol))
        for name, attribute in self.FIELD_WIDGETS.items():  # their fields (gui.field_paths)
            tag(getattr(self, attribute), name)

    # Where a PropellantBudgetConfig field's widget is (a message's field).
    FIELD_WIDGETS = {"mission_years": "mission_years", "dry_mass_includes_margin": "dry_includes_margin",
                      "system_margin_fraction": "system_margin", "tank_capacity_kg": "tank_capacity",
                      "isp_s": "isp", "thrust_angle_deg": "thrust_angle", "misalignment_deg": "misalignment",
                      "plume_efficiency": "plume", "modulation_efficiency": "modulation",
                      "injection_sma_error_km": "injection_sma", "injection_eccentricity_error": "injection_ecc",
                      "injection_inclination_error_deg": "injection_inc",
                      "injection_raan_delta_v_m_s": "injection_raan", "orbit_acquisition_delta_v_m_s": "acquisition",
                      "transfer_delta_v_m_s": "transfer", "in_plane_control_delta_v_m_s": "in_plane",
                      "out_of_plane_control_delta_v_m_s": "out_of_plane", "formation_delta_v_m_s": "formation",
                      "collision_avoidance_count": "cam_count", "attitude_thruster_propellant_kg": "attitude_kg",
                      "disposal": "disposal", "clearance_sma_drop_km": "clearance",
                      "disposal_lifetime_years": "disposal_years", "controlled_reentry_delta_v_m_s": "controlled_dv",
                      "controlled_reentry_last_burn_m_s": "controlled_last",
                      "hall_thruster_ignition_kg": "hall_kg"}

    def field_widget(self, name: str) -> QWidget | None:
        """The widget for the budget field ``name`` ("mission_years"), or None."""
        attribute = self.FIELD_WIDGETS.get(name)
        return getattr(self, attribute, None) if attribute else None

    def to_config(self) -> PropellantBudgetConfig | None:
        if not self.isChecked():
            return None
        return PropellantBudgetConfig(
            mission_years=self.mission_years.value(),
            dry_mass_includes_margin=self.dry_includes_margin.isChecked(),
            system_margin_fraction=self.system_margin.value() / 100.0,
            tank_capacity_kg=self.tank_capacity.value(),
            isp_s=self.isp.value() or None,
            thrust_angle_deg=self.thrust_angle.value(),
            misalignment_deg=self.misalignment.value(),
            plume_efficiency=self.plume.value(),
            modulation_efficiency=self.modulation.value(),
            injection_sma_error_km=self.injection_sma.value(),
            injection_eccentricity_error=self.injection_ecc.value(),
            injection_inclination_error_deg=self.injection_inc.value(),
            injection_raan_delta_v_m_s=self.injection_raan.value(),
            orbit_acquisition_delta_v_m_s=self.acquisition.value(),
            transfer_delta_v_m_s=self.transfer.value(),
            in_plane_control_delta_v_m_s=self.in_plane.value(),
            out_of_plane_control_delta_v_m_s=self.out_of_plane.value(),
            formation_delta_v_m_s=self.formation.value(),
            collision_avoidance_count=self.cam_count.value(),
            attitude_thruster_propellant_kg=self.attitude_kg.value(),
            disposal=self.disposal.currentData(),
            clearance_sma_drop_km=self.clearance.value(),
            disposal_lifetime_years=self.disposal_years.value(),
            controlled_reentry_delta_v_m_s=self.controlled_dv.value(),
            controlled_reentry_last_burn_m_s=self.controlled_last.value(),
            hall_thruster_ignition_kg=self.hall_kg.value(),
        )


def _pair(first, second) -> QWidget:
    widget = QWidget()
    row = QHBoxLayout(widget)
    row.setContentsMargins(0, 0, 0, 0)
    row.addWidget(first)
    row.addWidget(second)
    return widget


def _titled(title: str, form: QFormLayout) -> QGroupBox:
    box = QGroupBox(title)
    box.setLayout(form)
    return box


class _BudgetWorker(QThread):
    """One budget, the launch-delay sweep or the altitude trade (``mode``
    "budget", "sweep" or "trade"), off the GUI thread."""

    finished_ok = Signal(object)  # engine.propellant_budget.Budget, LaunchDelaySweep or AltitudeTrade
    failed = Signal(str)
    progressed = Signal(float, str)  # fraction [0, 1], what it is doing

    def __init__(self, scenario, name, result, run_scenario, mode="budget", altitudes_km=None, parent=None):
        super().__init__(parent)
        self._args = (scenario, name, result, run_scenario)
        self.mode = mode
        self._altitudes_km = altitudes_km
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        try:
            from ..engine import propellant_budget as pb
        except ImportError as exc:
            self.failed.emit(f"the budget needs Basilisk ({exc})")
            return
        scenario, name, result, run_scenario = self._args
        progress = lambda f, label: self.progressed.emit(f, label)  # noqa: E731
        try:
            if self.mode == "sweep":
                self.finished_ok.emit(pb.launch_delay_sweep(scenario, name, result, run_scenario, progress=progress,
                                                            should_cancel=lambda: self._cancelled))
            elif self.mode == "trade":
                self.finished_ok.emit(pb.altitude_trade(scenario, name, self._altitudes_km, result, run_scenario,
                                                        progress=progress, should_cancel=lambda: self._cancelled))
            else:
                self.finished_ok.emit(pb.compute_budget(scenario, name, result, run_scenario))
        except pb.BudgetError as exc:
            self.failed.emit(str(exc))
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- shown in the tab, never a crashed thread
            self.failed.emit("cancelled" if self._cancelled else f"budget failed: {exc}")


_COLUMNS = ("Phase", "Contributor", "Delta-V [m/s]", "Propellant [kg]", "Margin", "From")
_TRADE_COLUMNS = ("Altitude [km]", "Inclination [deg]", "Worst launch", "In-plane [m/s]", "Disposal [m/s]",
                  "Propellant [kg]", "Fits tank")
_SWEEP_COLUMNS = ("Launch", "Delay [y]", "In-plane [m/s]", "Disposal [m/s]", "Total [m/s]", "Propellant [kg]")


class BudgetWidget(QWidget):
    """The budget table of one spacecraft (AD10's summary-table layout).
    ``calculation_requested(Explanation)``: Show calculation was chosen, for
    the selected row or, with none selected, the propellant total."""

    calculation_requested = Signal(object)
    # The margin policy chosen on the page went into the project configuration file (slice TR-R4-20).
    configuration_edited = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._scenario = None
        self._last_run = None  # (scenario, ResultSet)
        self._worker: _BudgetWorker | None = None
        self._budget = None
        # scenario_key of the scenario each table shown was computed for, by kind (HF-02); the mode last started
        self._computed_keys: dict[str, str | None] = {}
        self._computed_scenario = None
        self._last_mode = "budget"
        self._started_for = ""  # the spacecraft of the worker started last
        self._nominal: tuple[str, float] | None = None  # (spacecraft, total delta-V [m/s]) of the last Compute budget
        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.currentTextChanged.connect(lambda _name: self._update_altitude_hint())
        top.addWidget(QLabel("Spacecraft"))
        top.addWidget(self.spacecraft_combo, 1)
        self.compute_button = QPushButton("Compute budget")
        self.compute_button.clicked.connect(self.compute)
        top.addWidget(self.compute_button)
        self.sweep_button = QPushButton("Launch delays")
        self.sweep_button.setToolTip("Repeat the budget for launches 1-5 years late (AD10 Sec. 5.5). "
                                     "Several minutes.")
        self.sweep_button.clicked.connect(self._sweep_clicked)
        top.addWidget(self.sweep_button)
        self.copy_button = QPushButton("Copy as CSV")
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self._copy)
        top.addWidget(self.copy_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        self._script_inputs = None  # (mode, scenario, spacecraft, run scenario, altitudes) of the result shown
        self._pending_script = None  # the same of the computation going
        layout.addLayout(copy_as_script.row(top, self.copy_script_button))
        trade_row = QHBoxLayout()
        trade_row.addWidget(QLabel("Altitudes [km]"))
        self.altitudes_edit = QLineEdit()
        self.altitudes_edit.setToolTip("Comma-separated altitudes for the altitude trade; empty: five around "
                                       "the spacecraft's own, 50 km apart.")
        trade_row.addWidget(self.altitudes_edit, 1)
        self.trade_button = QPushButton("Altitude trade")
        self.trade_button.setToolTip("The launch-delay sweep at each altitude, against the tank. Ten minutes "
                                     "or so; the altitudes run in parallel.")
        self.trade_button.clicked.connect(self._trade_clicked)
        trade_row.addWidget(self.trade_button)
        layout.addLayout(trade_row)
        # The margin policy, a model chosen in the project configuration, offered where the budget uses it
        # (slice TR-R4-20).
        policy_row = QHBoxLayout()
        policy_label = QLabel("Margin policy")
        policy_label.setMinimumHeight(CONTROL_HEIGHT["default"])  # level with the choice, not with the note under it (LK-2)
        policy_row.addWidget(policy_label, alignment=Qt.AlignmentFlag.AlignTop)
        self.margin_policy_field = ModelChoiceField("propellant_budget.margin_policy")
        self.margin_policy_field.edited.connect(lambda _choice: self.configuration_edited.emit())
        policy_row.addWidget(self.margin_policy_field, 1)
        layout.addLayout(policy_row)
        self.status_label = QLabel("Inputs: the spacecraft's Orbit control and propulsion section in the Scenario area. The last run supplies "
                                   "orbit control and formation keeping.")
        self.status_label.setWordWrap(True)
        set_role(self.status_label, tone="secondary")
        layout.addWidget(self.status_label)
        self.stale_banner = StaleAnalysisBanner("Compute again")  # computed for an earlier version (HF-02)
        self.stale_banner.rerun_requested.connect(lambda: self._start(self._last_mode))
        layout.addWidget(self.stale_banner)
        # What the budget takes from the last run, before it computes (Phase 8b).
        self.chain_panel = ChainedInputsPanel()
        layout.addWidget(self.chain_panel)
        self.spacecraft_combo.currentTextChanged.connect(lambda _name: self._show_chain())
        # DataTables (UI overhaul M6b): the budget, and the two tables a row of which picks it.
        self.table = DataTable("Compute budget shows the spacecraft's delta-V and propellant budget here.")
        self.table.setMinimumHeight(260)  # [px] a phase's rows stay readable when the result tables open below
        # How was this computed? on a row: its delta-V's trace (slice TR-R1a-15); Show calculation stays.
        trace_affordance.install(self.table.view, self.explanation, self.calculation_requested.emit, icon_shown=False)
        layout.addWidget(self.table, 1)
        totals_row = QHBoxLayout()
        totals_row.setSpacing(SPACE["xl"])
        # The totals and what they came from, a value per row (never a sentence of numbers).
        self.totals_sheet = ValueSheet("Totals")
        self.inputs_sheet = ValueSheet("Computed with")
        for sheet in (self.totals_sheet, self.inputs_sheet):
            sheet.setVisible(False)
            totals_row.addWidget(sheet, 0, Qt.AlignmentFlag.AlignTop)
        totals_row.addStretch(1)
        self.calculation_button = QPushButton("Show calculation")
        self.calculation_button.setToolTip("How the selected row's delta-V and propellant were computed (or, with no "
                                           "row selected, the total): the equations, each input and its source")
        self.calculation_button.setEnabled(False)
        self.calculation_button.clicked.connect(self.show_calculation)
        totals_row.addWidget(self.calculation_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(totals_row)
        self.notes_label = NoteList("note")
        layout.addWidget(self.notes_label)

        self._trade = None
        self.trade_group = QGroupBox("Altitude trade – pick a row for its launch dates")
        trade_layout = QVBoxLayout(self.trade_group)
        self.trade_table = self._picker_table()
        self.trade_table.row_chosen.connect(self._trade_row_picked)
        trade_layout.addWidget(self.trade_table)
        self.trade_notes_label = NoteList("note")
        trade_layout.addWidget(self.trade_notes_label)
        self.trade_group.setVisible(False)
        layout.addWidget(self.trade_group)

        self._sweep = None
        self.sweep_group = QGroupBox("Launch delays (AD10 Sec. 5.5) – pick a row for its budget")
        sweep_layout = QVBoxLayout(self.sweep_group)
        self.sweep_table = self._picker_table()
        self.sweep_table.row_chosen.connect(self._sweep_row_picked)
        sweep_layout.addWidget(self.sweep_table)
        self.sweep_notes_label = NoteList("note")
        sweep_layout.addWidget(self.sweep_notes_label)
        self.sweep_group.setVisible(False)
        layout.addWidget(self.sweep_group)
        self._update_enabled()

    @staticmethod
    def _picker_table() -> DataTable:
        table = DataTable()
        table.set_single_pick()
        return table

    @staticmethod
    def _fill(table: DataTable, columns, rows, bold_row: int | None) -> None:
        """``rows`` of cell texts into ``table`` (first column left-aligned,
        the rest right), ``bold_row`` in bold, sized to show every row."""
        table.view.selectionModel().blockSignals(True)
        table.set_table(columns, [Row(values, bold=row == bold_row) for row, values in enumerate(rows)],
                        numeric=range(1, len(columns)), stretch=0)
        table.view.selectionModel().blockSignals(False)
        table.fit_rows()

    def set_configuration(self, configuration) -> None:
        """Where the margin policy is read and written: ``configuration``
        (the Assumptions page: ``file_path()``, ``overrides()``)."""
        self.margin_policy_field.set_source(configuration)

    def set_scenario(self, scenario) -> None:
        self._scenario = scenario
        self.margin_policy_field.refresh()
        current = self.spacecraft_combo.currentText()
        names = [sc.name for sc in scenario.spacecraft] if scenario is not None else []
        if names != [self.spacecraft_combo.itemText(i) for i in range(self.spacecraft_combo.count())]:
            self.spacecraft_combo.clear()
            self.spacecraft_combo.addItems(names)
            if current in names:
                self.spacecraft_combo.setCurrentText(current)
        self._update_altitude_hint()
        self._update_enabled()
        self._show_chain()
        self._apply_staleness()

    def is_stale(self) -> bool:
        """Whether a table shown was computed for an earlier version of the scenario."""
        if not self._computed_keys:
            return False
        current = scenario_key(self._scenario)
        return any(key != current for key in self._computed_keys.values())

    def _apply_staleness(self) -> None:
        """The banner and Copy as CSV for the tables shown (HF-02)."""
        stale = self.is_stale()
        if stale:
            self.stale_banner.show_stale(scenario_valid=self._scenario is not None)
        else:
            self.stale_banner.hide()
        if self._budget is not None:
            set_off_reason(self.copy_button, not stale, "Off: the budget is not current. Compute it again first.")

    def _stamp(self, _result=None) -> None:
        """The result of the worker started last came: the tables it fills
        were computed for its scenario. A sweep also fills the budget table,
        a trade the sweep and the budget too."""
        mode, key, scenario = self._pending_stamp
        self._script_inputs = self._pending_script
        copy_as_script.turn(self.copy_script_button, _result is not None and self._script_inputs is not None)
        # The Overview's delta-V: the budget of Compute budget only (a sweep or a trade fills the table with others).
        self._nominal = (self._started_for, float(_result.total_delta_v_m_s)) \
            if mode == "budget" and _result is not None else None
        for kind in {"budget": ("budget",), "sweep": ("budget", "sweep")}.get(mode, ("budget", "sweep", "trade")):
            self._computed_keys[kind] = key
        self._computed_scenario = scenario
        self._apply_staleness()

    def script_text(self) -> str | None:
        """The result shown last (the budget, the launch-delay sweep or the
        altitude trade) as a Python program (Copy as script): the
        scenario's values, the last run when the budget took it, and the
        call of ``engine.propellant_budget``."""
        from ..engine.analysis_script import Figure, analysis_script, value

        if self._script_inputs is None:
            return None
        mode, scenario, name, run_scenario, altitudes = self._script_inputs
        arguments = {"spacecraft_name": value(name)}
        if mode == "trade":
            arguments["altitudes_km"] = value(altitudes) if altitudes else "None"
        if run_scenario is not None:
            arguments.update(result="result", run_scenario="run_scenario")
        call, title, figures = {
            "budget": ("propellant_budget.compute_budget", "the delta-V and propellant budget",
                       [Figure("Delta-V [m/s]", "found.total_delta_v_m_s"),
                        Figure("Propellant [kg]", "found.total_propellant_kg")]),
            "sweep": ("propellant_budget.launch_delay_sweep", "the launch-delay sweep",
                      [Figure("Worst launch delay [year]", "found.worst.delay_years"),
                       Figure("Worst delta-V [m/s]", "found.worst.budget.total_delta_v_m_s"),
                       Figure("Worst propellant [kg]", "found.worst.budget.total_propellant_kg")]),
            "trade": ("propellant_budget.altitude_trade", "the altitude trade",
                      [Figure("Lowest altitude that fits the tank [km]",
                              "found.lowest_fitting.altitude_km if found.lowest_fitting else None")]),
        }[mode]
        return analysis_script(title, scenario, getattr(scenario, "_base_dir", None), call, arguments, figures,
                               run=run_scenario, prelude=["from spacemissionstudio.engine import propellant_budget"])

    def _show_chain(self) -> None:
        """What the last run gives the budget (``engine.chained_inputs``):
        the orbit control and formation keeping it flew, scaled to the
        mission, and whether the scenario changed since."""
        name = self.spacecraft_combo.currentText()
        if self._last_run is None or self._scenario is None or not name:
            self.chain_panel.clear()
            return
        run_scenario, result = self._last_run
        if name not in {sc.name for sc in run_scenario.spacecraft}:
            self.chain_panel.clear()
            return
        from ..engine import chained_inputs

        spacecraft = next(sc for sc in self._scenario.spacecraft if sc.name == name)
        mission_years = (spacecraft.propellant_budget or PropellantBudgetConfig()).mission_years
        quantities = chained_inputs.budget_inputs(result, name, mission_years)
        if not quantities:
            self.chain_panel.clear()
            return
        started = getattr(getattr(result, "provenance", None), "run_started_utc", "")
        self.chain_panel.show_inputs("From the last run", quantities,
                                     chained_inputs.changed_since(run_scenario, self._scenario), started=started,
                                     note="A contributor set to \"from last run\" takes these values.")

    def _update_altitude_hint(self) -> None:
        from ..engine.propellant_budget import REQ_EARTH_M, default_altitudes_km

        name = self.spacecraft_combo.currentText()
        spacecraft = next((sc for sc in self._scenario.spacecraft if sc.name == name), None) \
            if self._scenario is not None else None
        if spacecraft is None or spacecraft.orbit.type != "classical_elements":
            self.altitudes_edit.setPlaceholderText("e.g. 400, 450, 500")
            return
        defaults = default_altitudes_km(spacecraft.orbit.semi_major_axis_km - REQ_EARTH_M / 1e3, self._scenario)
        self.altitudes_edit.setPlaceholderText(", ".join(f"{a:g}" for a in defaults) + " (default)")

    def set_last_run(self, scenario, result) -> None:
        self._last_run = (scenario, result) if scenario is not None and result is not None else None
        self._show_chain()

    def _update_enabled(self) -> None:
        idle = self._worker is None
        has_spacecraft = self.spacecraft_combo.count() > 0
        mode = None if idle else self._worker.mode
        self.compute_button.setEnabled(idle and has_spacecraft)
        for button, own_mode, label in ((self.sweep_button, "sweep", "Launch delays"),
                                        (self.trade_button, "trade", "Altitude trade")):
            button.setText("Cancel" if mode == own_mode else label)
            button.setEnabled(mode == own_mode or (idle and has_spacecraft))

    def compute(self) -> None:
        self._start("budget")

    def _sweep_clicked(self) -> None:
        self._start_or_cancel("sweep")

    def _trade_clicked(self) -> None:
        self._start_or_cancel("trade")

    def _start_or_cancel(self, mode: str) -> None:
        if self._worker is not None and self._worker.mode == mode:
            self._worker.cancel()
            self.status_label.setText("Cancelling...")
        else:
            self._start(mode)

    def _altitudes(self) -> list | None:
        """The altitudes typed in [km], [] for the default, None if unreadable."""
        text = self.altitudes_edit.text().strip()
        try:
            return [float(v) for v in text.replace(";", ",").split(",") if v.strip()]
        except ValueError:
            return None

    def _start(self, mode: str) -> None:
        name = self.spacecraft_combo.currentText()
        if self._scenario is None or not name or self._worker is not None:
            return
        altitudes = self._altitudes() if mode == "trade" else None
        if mode == "trade" and altitudes is None:
            self._show_error("Altitudes: numbers in km separated by commas, e.g. 400, 450, 500")
            return
        run_scenario, result = self._last_run if self._last_run is not None else (None, None)
        if run_scenario is not None and name not in {sc.name for sc in run_scenario.spacecraft}:
            run_scenario = result = None
        self._worker = _BudgetWorker(self._scenario, name, result, run_scenario, mode, altitudes)  # no parent (K-44)
        self._pending_script = (mode, self._scenario, name, run_scenario, altitudes)
        self._started_for = name
        self._worker.finished_ok.connect({"sweep": self._show_sweep, "trade": self._show_trade}.get(mode, self._show))
        self._last_mode = mode
        self._pending_stamp = (mode, scenario_key(self._scenario), self._scenario)
        self._worker.finished_ok.connect(self._stamp)  # a method: called in the GUI thread, after the table
        self._worker.failed.connect(self._show_error)
        self._worker.progressed.connect(self._show_progress)
        self._worker.finished.connect(self._worker_done)
        self.status_label.setText({"sweep": "Computing six launch dates (a minute or two)...",
                                   "trade": "Computing six launch dates per altitude (ten minutes or so)..."}.get(
            mode, "Computing (the disposal search can take a minute)..."))
        self._update_enabled()
        start_detached(self._worker)

    def _show_progress(self, fraction: float, label: str) -> None:
        self.status_label.setText(f"{fraction:.0%}: {label}...")

    def current_delta_v(self, name: str) -> float | None:
        """[m/s] the total delta-V of spacecraft ``name``'s budget from the
        last Compute budget, while the scenario is as it was computed for
        (the Orbit area's Overview, workspaces review O-1); None otherwise."""
        if self._nominal is None or self._nominal[0] != name:
            return None
        if self._computed_keys.get("budget") != scenario_key(self._scenario):
            return None
        return self._nominal[1]

    def wait_for_worker(self, timeout_ms: int = 300000) -> None:
        if self._worker is not None:
            self._worker.wait(timeout_ms)

    def _worker_done(self) -> None:
        self._worker = None
        self._update_enabled()

    def _show_error(self, message: str) -> None:
        self.status_label.setText(message)

    def _show_trade(self, trade) -> None:
        self._trade = trade
        best = trade.lowest_fitting
        rows = []
        for case in trade.altitudes:
            worst = case.worst
            fits = {True: "yes", False: "no", None: "-"}[trade.fits(case)]
            rows.append((f"{case.altitude_km:g}", f"{case.inclination_deg:.2f}", f"{worst.launch_utc:%Y-%m-%d}",
                         f"{worst.delta_v_of('Operations', 'In-plane'):.1f}",
                         f"{worst.delta_v_of('End of life', ''):.1f}", f"{worst.budget.total_propellant_kg:.2f}",
                         fits))
        self._fill(self.trade_table, _TRADE_COLUMNS, rows, trade.altitudes.index(best) if best is not None else None)
        self.trade_notes_label.set_notes(trade.notes)
        self.trade_group.setVisible(True)
        self.trade_table.view.clearSelection()
        self.trade_table.view.selectRow(trade.altitudes.index(best) if best is not None else len(trade.altitudes) - 1)

    def _trade_row_picked(self, row: int) -> None:
        if self._trade is not None:
            case = self._trade.altitudes[row]
            self._show_sweep(case.sweep)
            self.status_label.setText(f"{case.altitude_km:g} km, " + self.status_label.text())  # whose budget it is

    def _show_sweep(self, sweep) -> None:
        self._sweep = sweep
        worst = sweep.worst
        rows = [(f"{case.launch_utc:%Y-%m-%d}" + (" (worst)" if case is worst else ""), f"{case.delay_years:g}",
                 f"{case.delta_v_of('Operations', 'In-plane'):.1f}", f"{case.delta_v_of('End of life', ''):.1f}",
                 f"{case.budget.total_delta_v_m_s:.1f}", f"{case.budget.total_propellant_kg:.2f}")
                for case in sweep.cases]
        self._fill(self.sweep_table, _SWEEP_COLUMNS, rows, sweep.cases.index(worst))
        self.sweep_notes_label.set_notes(sweep.notes)
        self.sweep_group.setVisible(True)
        self.sweep_table.view.clearSelection()  # so re-selecting the same row still shows this sweep's budget
        self.sweep_table.view.selectRow(sweep.cases.index(worst))  # shows the worst case's budget

    def _sweep_row_picked(self, row: int) -> None:
        if self._sweep is not None:
            case = self._sweep.cases[row]
            self._show(case.budget)
            from ..engine.propellant_budget import years_late

            self.status_label.setText(f"Launch {case.launch_utc:%Y-%m-%d} ({years_late(case.delay_years)})")

    def _show(self, budget) -> None:
        self._budget = budget
        rows = []
        for entry in budget.rows:
            dv = "" if entry.delta_v_m_s is None else f"{entry.delta_v_m_s:.2f}"
            cells = (entry.phase, entry.contributor, dv, f"{entry.propellant_kg:.3f}", entry.margin, entry.source)
            rows.append(Row(cells, tooltips=dict(enumerate(cells))))
        self.table.set_table(_COLUMNS, rows, numeric=(2, 3), stretch=1)
        self.status_label.setText("")
        self.totals_sheet.set_rows([("Delta-V", f"{budget.total_delta_v_m_s:.2f}", "m/s"),
                                    ("Propellant", f"{budget.total_propellant_kg:.3f}", "kg")])
        self.inputs_sheet.set_rows([("Dry mass", f"{budget.dry_mass_kg:.1f}", "kg"),
                                    ("Specific impulse", f"{budget.isp_s:g}", "s"),
                                    ("Efficiency", f"{budget.efficiency:.3f}", ""),
                                    ("Iterations", f"{budget.iterations}", "")])
        for sheet in (self.totals_sheet, self.inputs_sheet):
            sheet.setVisible(True)
        for sheet, name, key in _SHEET_TRACES:  # the total delta-V and the specific impulse have no trace
            label, trace = getattr(self, sheet).value_label(name), budget.traces.get(key)
            if label is not None and trace is not None:
                trace_affordance.install(label, lambda trace=trace: self.explanation_of(trace),
                                         self.calculation_requested.emit, icon_shown=False)
        self.notes_label.set_notes(budget.notes)
        self.copy_button.setEnabled(True)
        self.calculation_button.setEnabled(True)

    def explanation(self) -> Explanation | None:
        """The calculation of the selected row (its delta-V's, else its
        propellant's), or of the propellant total; every other trace of the
        budget is reachable from it."""
        budget = self._budget
        if budget is None:
            return None
        every = [trace for row in budget.rows for trace in (row.delta_v_trace, row.propellant_trace)
                 if trace is not None] + list(budget.traces.values())
        row = self.table.chosen_row()  # the first selected
        if row is not None and 0 <= row < len(budget.rows):
            entry = budget.rows[row]
            first = entry.delta_v_trace or entry.propellant_trace
        else:
            first = budget.traces.get("total_propellant")
        if first is None:
            return None
        title = f"Budget: {self.spacecraft_combo.currentText()}"
        return Explanation(title, [first] + [trace for trace in every if trace is not first])

    def explanation_of(self, trace) -> Explanation | None:
        """The budget's explanation with ``trace`` first (a total or an
        input of the sheets under the table)."""
        explanation = self.explanation()
        return explanation.starting_with(trace) if explanation is not None else None

    def show_calculation(self) -> None:
        explanation = self.explanation()
        if explanation is not None:
            self.calculation_requested.emit(explanation)

    def _copy(self) -> None:
        if self._budget is None:
            return
        lines = [",".join(_COLUMNS)]
        for entry in self._budget.rows:
            dv = "" if entry.delta_v_m_s is None else f"{entry.delta_v_m_s:.3f}"
            lines.append(",".join(f'"{v}"' for v in (entry.phase, entry.contributor, dv,
                                                      f"{entry.propellant_kg:.4f}", entry.margin, entry.source)))
        lines.append(f'"Total","",{self._budget.total_delta_v_m_s:.3f},{self._budget.total_propellant_kg:.4f},"",""')
        scenario = self._computed_scenario or self._scenario  # the one the budget was computed for
        if scenario is not None:  # provenance on every output (UX/UI guidelines)
            lines += [f'"{line}"' for line in output_provenance.scenario_lines(scenario)]
        QApplication.clipboard().setText("\n".join(lines))
        export_log.record("budget_csv", "clipboard")
