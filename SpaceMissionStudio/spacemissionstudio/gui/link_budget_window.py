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

"""Comms › Link budget (decision FA-13; workspaces review 2026-12, slice
C-1): the downlink's budget at one range, elevation and pointing error, as
the command line's ``link-budget`` gives it. It was the window of Tools ›
Link budget at a geometry...; that command now opens this page of the
Comms area (:mod:`gui.comms_workspace`).

The run gives the link margin over its own geometry (Comms › Results ›
Link margins and Plots, group Link; Results › Dashboard for a spacecraft
with Comms pointing).
This page answers "what if": a
spacecraft with an RF link, a ground station, the range (or the slant
range of the orbit at the elevation), the elevation and the pointing
error. The numbers are :func:`engine.link_budget.budget_at_geometry`'s,
the command line's own; **Show calculation** opens the Calculation
panel with the traces that ``link-budget --explain`` prints, the margin
first. The Dashboard's RF link card opens it at the time cursor's
geometry (**What if...**) here.

The budget is a few equations: it is computed on the GUI thread, 250 ms
after the last edit (design rule 6), and again when the scenario changes.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QCheckBox, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..engine import link_budget
from . import copy_as_script
from .badges import DANGER, MUTED, SUCCESS, StatusBadge
from .calculation_panel import Explanation
from .theme import CONTENT_MAX_WIDTH_PX, SPACE, set_role
from .value_sheet import NoteList, ValueSheet
from .model_choice import ModelChoiceField
from .widgets import ComboBox, NumberField, set_off_reason

DEBOUNCE_MS = 250  # [ms] after the last edit, the budget is computed again (design rule 6)
TITLE = "Comms › Link budget"
# Where the inputs come from, as the traces and the messages name them (the command line names its options).
GUI_INPUTS = {"range": "a Range", "elevation": "an Elevation",
              "range_source": f"option: {TITLE}, Range",
              "elevation_source": f"option: {TITLE}, Elevation",
              "pointing_source": f"option: {TITLE}, Pointing error"}
_FROM_ORBIT_OFF = ("Off: the spacecraft's orbit is not given as classical elements, so its slant range at an "
                   "elevation is not known. Type the Range.")


def _unit(trace) -> str:
    return trace.unit.strip("[]")


class LinkBudgetPage(QWidget):
    """The what-if link budget (module docstring), a page of the Comms
    area: the area gives it its inset. ``calculation_requested`` carries
    the :class:`Explanation` of the budget shown."""

    calculation_requested = Signal(object)
    # A model chosen on the page went into the project configuration file (decision MIP-2): the scenario
    # reads it again, then set_scenario computes the budget with it.
    configuration_edited = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("linkBudgetPage")
        self.setMaximumWidth(CONTENT_MAX_WIDTH_PX)  # a form, not a canvas: as wide as the Scenario pages
        self._scenario = None
        self.budget: link_budget.GeometryBudget | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DEBOUNCE_MS)
        self._timer.timeout.connect(self.compute)

        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["md"])
        # Not "on Results › Dashboard": that page shows only a spacecraft with Comms pointing (WK-05).
        intro = set_role(QLabel("The downlink's budget at one geometry, as 'spacemissionstudio link-budget' gives "
                                "it. A run's own link margin over its passes is on Comms › Results › Link margins."),
                         tone="secondary")
        intro.setWordWrap(True)
        self.intro_label = intro
        layout.addWidget(intro)

        form = QFormLayout()
        form.setHorizontalSpacing(SPACE["md"])
        form.setVerticalSpacing(SPACE["sm"])
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setAccessibleName("Spacecraft")
        self.spacecraft_combo.setToolTip("A spacecraft with a downlink RF link (its Communications section).")
        form.addRow("Spacecraft", self.spacecraft_combo)
        self.station_combo = ComboBox()
        self.station_combo.setAccessibleName("Ground station")
        self.station_combo.setToolTip("The ground station that receives the downlink.")
        form.addRow("Ground station", self.station_combo)
        self.from_orbit_check = QCheckBox("Slant range of the orbit at the elevation")
        self.from_orbit_check.setToolTip("The range to a circular orbit of radius a (the orbit's semi-major axis) "
                                         "seen at the Elevation: the longest range of a pass at that elevation.")
        self.from_orbit_check.setChecked(True)
        form.addRow("", self.from_orbit_check)
        self.range_field = NumberField("km", minimum=0.001, maximum=1.0e9, decimals=1, step=100.0, value=1000.0)
        self.range_field.setAccessibleName("Range")
        self.range_field.setToolTip("The slant range from the station to the spacecraft.")
        form.addRow("Range", self.range_field)
        self.elevation_field = NumberField("deg", minimum=-90.0, maximum=90.0, decimals=2, step=1.0, value=10.0)
        self.elevation_field.setAccessibleName("Elevation")
        self.elevation_field.setToolTip("The spacecraft's elevation above the station's horizon. The atmospheric "
                                        "gases (link.atmospheric_loss) take it; with Slant range of the orbit, it "
                                        "gives the range.")
        form.addRow("Elevation", self.elevation_field)
        self.pointing_field = NumberField("deg", minimum=0.0, maximum=180.0, decimals=2, step=1.0, value=0.0)
        self.pointing_field.setAccessibleName("Pointing error")
        self.pointing_field.setToolTip("The angle between the antenna's boresight and the station.")
        form.addRow("Pointing error", self.pointing_field)
        # The model of the atmospheric gases, chosen where the budget uses it (slice TR-R4-20).
        self.atmospheric_loss_field = ModelChoiceField("link.atmospheric_loss")
        self.atmospheric_loss_field.edited.connect(lambda _choice: self.configuration_edited.emit())
        form.addRow("Atmospheric gases", self.atmospheric_loss_field)
        layout.addLayout(form)

        verdict_row = QHBoxLayout()
        self.verdict = StatusBadge(MUTED, "No budget yet")
        verdict_row.addWidget(self.verdict)
        verdict_row.addStretch(1)
        self.calculation_button = QPushButton("Show calculation")
        self.calculation_button.setToolTip("How each figure was computed: its equation, its inputs and their "
                                           "sources, as 'link-budget --explain' prints them.")
        self.calculation_button.clicked.connect(self.show_calculation)
        verdict_row.addWidget(self.calculation_button)
        self.copy_script_button = copy_as_script.button(self, self.script_text)
        self._script_inputs = None  # (scenario, fields) of the budget shown
        layout.addLayout(copy_as_script.row(verdict_row, self.copy_script_button))
        self.sheet = ValueSheet("Link budget", empty="Choose a spacecraft with an RF link and a ground station.")
        layout.addWidget(self.sheet)
        self.problems = NoteList("warning")
        layout.addWidget(self.problems)
        layout.addStretch(1)

        for combo in (self.spacecraft_combo, self.station_combo):
            combo.currentIndexChanged.connect(self._on_edited)
        self.from_orbit_check.toggled.connect(self._on_edited)
        for field in (self.range_field, self.elevation_field, self.pointing_field):
            field.valueChanged.connect(self._on_edited)
        self._show_range()
        self._show(None)

    # -- the inputs -----------------------------------------------------------

    def set_configuration(self, configuration) -> None:
        """Where the model choice is read and written: ``configuration``
        (the Assumptions page: ``file_path()``, ``overrides()``)."""
        self.atmospheric_loss_field.set_source(configuration)

    def set_scenario(self, scenario) -> None:
        """The scenario the budget is of (None: none open, or it does not
        validate): the lists follow it, and the budget is computed again."""
        self._scenario = scenario
        self.atmospheric_loss_field.refresh()
        self._fill(self.spacecraft_combo, [sc.name for sc in scenario.spacecraft if sc.rf_link is not None]
                   if scenario is not None else [])
        self._fill(self.station_combo, [gs.name for gs in scenario.ground_stations] if scenario is not None else [])
        self._show_range()
        self.compute()

    @staticmethod
    def _fill(combo: ComboBox, names: list[str]) -> None:
        if names == [combo.itemText(i) for i in range(combo.count())]:
            return
        current = combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(names)
        if current in names:
            combo.setCurrentText(current)
        combo.blockSignals(False)

    def set_geometry(self, spacecraft: str | None = None, station: str | None = None, range_km: float | None = None,
                     elevation_deg: float | None = None, pointing_deg: float | None = None) -> None:
        """Fill the fields (the Dashboard's What if...: the time cursor's
        geometry); a range given turns Slant range of the orbit off."""
        widgets = (self.spacecraft_combo, self.station_combo, self.from_orbit_check, self.range_field,
                   self.elevation_field, self.pointing_field)
        for widget in widgets:
            widget.blockSignals(True)
        if spacecraft and self.spacecraft_combo.findText(spacecraft) >= 0:
            self.spacecraft_combo.setCurrentText(spacecraft)
        if station and self.station_combo.findText(station) >= 0:
            self.station_combo.setCurrentText(station)
        # A run's geometry to the fields' own steps (0.1 km, 0.01 deg): a number to read and change, not 17 digits.
        if range_km is not None:
            self.from_orbit_check.setChecked(False)
            self.range_field.setValue(round(range_km, 1))
        if elevation_deg is not None:
            self.elevation_field.setValue(round(elevation_deg, 2))
        if pointing_deg is not None:
            self.pointing_field.setValue(round(pointing_deg, 2))
        for widget in widgets:
            widget.blockSignals(False)
        self._show_range()
        self.compute()

    def _spacecraft(self):
        name = self.spacecraft_combo.currentText()
        if self._scenario is None:
            return None
        return next((sc for sc in self._scenario.spacecraft if sc.name == name), None)

    def _show_range(self) -> None:
        sc = self._spacecraft()
        classical = sc is None or sc.orbit.type == "classical_elements"
        if not classical and self.from_orbit_check.isChecked():
            self.from_orbit_check.blockSignals(True)
            self.from_orbit_check.setChecked(False)
            self.from_orbit_check.blockSignals(False)
        set_off_reason(self.from_orbit_check, classical, _FROM_ORBIT_OFF)
        self.range_field.setEnabled(not self.from_orbit_check.isChecked())

    def _on_edited(self, *_args) -> None:
        self._show_range()
        self._timer.start()

    def inputs(self) -> dict:
        """The fields as :func:`engine.link_budget.budget_at_geometry`'s
        arguments (the command line's flags)."""
        return {"spacecraft": self.spacecraft_combo.currentText() or None,
                "station": self.station_combo.currentText() or None,
                "range_km": None if self.from_orbit_check.isChecked() else self.range_field.value(),
                "elevation_deg": self.elevation_field.value(), "pointing_deg": self.pointing_field.value()}

    # -- the budget -----------------------------------------------------------

    def compute(self) -> None:
        """The budget of the fields now (the debounce's end)."""
        self._timer.stop()
        if self._scenario is None:
            self._show(None, ["No scenario that validates is open: open one, or see the Problems panel."])
            return
        if not self.spacecraft_combo.count():
            self._show(None, ["No spacecraft of the scenario has a downlink RF link: give one in Scenario › "
                              "Spacecraft › (name) › Communications."])
            return
        if not self.station_combo.count():
            self._show(None, ["The scenario has no ground station: add one in Scenario › Ground stations."])
            return
        try:
            budget = link_budget.budget_at_geometry(self._scenario, inputs=GUI_INPUTS, **self.inputs())
        except link_budget.GeometryError as exc:
            message = str(exc)
            self._show(None, [message[0].upper() + message[1:]])
            return
        self._script_inputs = (self._scenario, self.inputs())
        self._show(budget)

    def _show(self, budget, problems=()) -> None:
        self.budget = budget
        self.problems.set_notes(problems)
        set_off_reason(self.calculation_button, budget is not None,
                       "Off: there is no budget to explain. Choose a spacecraft and a ground station.")
        set_off_reason(self.copy_script_button, budget is not None,
                       "Off: there is no budget to copy. Choose a spacecraft and a ground station.")
        if budget is None:
            self.sheet.title_label.setText("Link budget")
            self.sheet.set_rows([])
            self.verdict.set_status(MUTED, "No budget")
            return
        traces = budget.traces
        self.sheet.title_label.setText(f"{budget.spacecraft.name} to {budget.station.name}, {budget.where}")
        self.sheet.set_rows([(traces[key].quantity, f"{traces[key].value:.2f}", _unit(traces[key]))
                             for key in link_budget.FIGURES if key in traces],
                            [traces[key].equation for key in link_budget.FIGURES if key in traces])
        required = traces["closes"].input("M_req")
        closes = traces["closes"].value == "yes"
        self.verdict.set_status(SUCCESS if closes else DANGER,
                                f"The link {'closes' if closes else 'does not close'} (required margin "
                                f"{required:g} dB)")

    def script_text(self) -> str | None:
        """The budget shown as a Python program (Copy as script): the
        scenario's values and ``engine.link_budget.budget_at_geometry``
        with the page's fields, as 'link-budget' takes them."""
        from ..engine.analysis_script import Figure, analysis_script, value

        if self.budget is None or self._script_inputs is None:
            return None
        scenario, fields = self._script_inputs
        traces = self.budget.traces
        figures = [Figure(f"{traces[key].quantity} [{_unit(traces[key])}]", f"found.traces[{key!r}].value")
                   for key in link_budget.FIGURES if key in traces]
        figures.append(Figure("The link closes", "found.traces['closes'].value"))
        return analysis_script("the link budget", scenario, getattr(scenario, "_base_dir", None),
                               "link_budget.budget_at_geometry", {key: value(item) for key, item in fields.items()},
                               figures, prelude=["from spacemissionstudio.engine import link_budget"])

    def explanation(self) -> Explanation | None:
        """The budget's calculation: the margin first, then every trace in
        the order 'link-budget --explain' prints them."""
        if self.budget is None:
            return None
        traces = list(self.budget.traces.values())
        margin = self.budget.traces["margin"]
        return Explanation(f"Link budget: {self.sheet.title_label.text()}",
                           [margin] + [trace for trace in traces if trace is not margin])

    def show_calculation(self) -> None:
        explanation = self.explanation()
        if explanation is not None:
            self.calculation_requested.emit(explanation)
