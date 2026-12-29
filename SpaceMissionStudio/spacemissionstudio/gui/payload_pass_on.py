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
"""**Pass on to the run**, on Scenario › Payloads (decisions PAY-7 to PAY-9):
gives the values of the payload shown to an instrument, a heat source or the
planner's detector of one spacecraft (``payloads.pass_on``). Each row says
what the payload gives and what the scenario has. Nothing changes until the
button is pressed, and Undo takes it back."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..payloads import pass_on
from .theme import set_role
from .widgets import ComboBox

LABELS = {"instrument": ("Data and power", "As an instrument of the memory, with its power on the battery."),
          "heat": ("Heat", "As a heat source in a node of the thermal model."),
          "detector": ("Detector", "For the resolution and the coverage in the operations plan.")}


def state_text(state: pass_on.State) -> str:
    """What the scenario has, in words."""
    if state.problem:
        return state.problem
    if not state.has:
        return "Not passed on."
    return f"The scenario has the same: {state.has}." if state.same else f"The scenario has {state.has}."


class PassOnSection(QGroupBox):
    """The parts that the payload shown can pass on (:meth:`show_case`)."""

    asked = Signal(str, str, list, str)  # payload, spacecraft, parts, node: the editor changes the scenario

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Pass on to the run", parent)
        self._scenario, self._case = None, None
        layout = QVBoxLayout(self)
        note = set_role(QLabel("A run does not see a payload. Pass its values on to the parts of the spacecraft that a run "
                               "or a plan counts with."), tone="secondary")
        note.setWordWrap(True)
        layout.addWidget(note)
        picks = QHBoxLayout()
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("The spacecraft that gets the values.")
        self.spacecraft_combo.currentIndexChanged.connect(self._refresh)
        self.node_combo = ComboBox()
        self.node_combo.setToolTip("The node of the thermal model that takes the heat.")
        self.node_label = QLabel("Heat goes to")
        for widget in (QLabel("Spacecraft"), self.spacecraft_combo, self.node_label, self.node_combo):
            picks.addWidget(widget)
        picks.addStretch(1)
        layout.addLayout(picks)
        grid = QGridLayout()
        self.rows: dict[str, tuple[QCheckBox, QLabel, QLabel]] = {}
        for row, (part, (label, tip)) in enumerate(LABELS.items()):
            check = QCheckBox(label)
            check.setToolTip(tip)
            check.toggled.connect(self._enable)
            gives, has = QLabel(""), set_role(QLabel(""), tone="secondary")
            for column, widget in enumerate((check, gives, has)):
                grid.addWidget(widget, row, column)
            has.setWordWrap(True)
            self.rows[part] = (check, gives, has)
        grid.setColumnStretch(2, 1)
        layout.addLayout(grid)
        self.button = QPushButton("Pass on")
        self.button.setToolTip("Write the ticked values into the scenario. Undo takes them back.")
        self.button.clicked.connect(self._on_pass_on)
        last = QHBoxLayout()
        last.addWidget(self.button)
        last.addStretch(1)
        layout.addLayout(last)

    def show_case(self, scenario, case) -> None:
        """The payload of ``case`` (its design case) in ``scenario``; None: nothing to pass on."""
        other = self._case is None or case is None or case.payload != self._case.payload
        self._scenario, self._case = scenario, case
        carriers = [sc.name for sc in scenario.payloads.payload(case.payload).carriers(scenario)] if case is not None else []
        self.setVisible(bool(carriers))
        offer(self.spacecraft_combo, carriers)
        if other:
            for check, _gives, _has in self.rows.values():
                check.setChecked(False)
        self._refresh()

    def _refresh(self, *_args) -> None:
        name = self.spacecraft_combo.currentText()
        if self._case is None or not name:
            return
        spacecraft = next(sc for sc in self._scenario.spacecraft if sc.name == name)
        offer(self.node_combo, pass_on.nodes(spacecraft))
        found = {state.part: state for state in pass_on.states(self._scenario, self._case.payload, name, self._case)}
        for part, (check, gives, has) in self.rows.items():
            state = found.get(part)
            for widget in (check, gives, has):
                widget.setVisible(state is not None)
            if state is None or state.problem:
                check.setChecked(False)
            if state is None:
                continue
            check.setEnabled(not state.problem)
            gives.setText(state.gives)
            has.setText(state_text(state))
            set_role(has, tone="caution" if state.differs else "secondary")
        self._node_of_the_heat(spacecraft)
        self._enable()

    def _node_of_the_heat(self, spacecraft) -> None:
        """The node that has the heat already, else one with the name of the payload."""
        dissipations = spacecraft.thermal.dissipations if spacecraft.thermal is not None else []
        has = next((item.node for item in dissipations if item.name == self._case.payload), self._case.payload)
        if self.node_combo.findText(has) >= 0 and not self.rows["heat"][0].isChecked():
            self.node_combo.setCurrentIndex(self.node_combo.findText(has))

    def _enable(self, *_args) -> None:
        for widget in (self.node_label, self.node_combo):
            widget.setVisible(self.rows["heat"][0].isChecked())
        self.button.setEnabled(any(check.isChecked() for check, _gives, _has in self.rows.values()))

    def _on_pass_on(self) -> None:
        parts = [part for part, (check, _gives, _has) in self.rows.items() if check.isChecked()]
        node = self.node_combo.currentText() if "heat" in parts else ""
        for check, _gives, _has in self.rows.values():
            check.setChecked(False)
        self.asked.emit(self._case.payload, self.spacecraft_combo.currentText(), parts, node)


def offer(combo: ComboBox, names: list[str]) -> None:
    """``names`` in ``combo``, with the one that was chosen still chosen."""
    current = combo.currentText()
    if names == [combo.itemText(index) for index in range(combo.count())]:
        return
    blocked = combo.blockSignals(True)
    combo.clear()
    combo.addItems(names)
    combo.setCurrentIndex(max(combo.findText(current), 0))
    combo.blockSignals(blocked)
