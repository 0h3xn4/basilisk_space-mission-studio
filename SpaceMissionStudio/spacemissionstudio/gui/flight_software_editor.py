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
"""Software › Modules and modes (FSW review slice SW-22): a spacecraft's own
flight software modules, its further pointing modes and what switches
between them (``schema.flight_software``). One spacecraft at a time; Apply
checks the section as Validate does and hands it on (``section_changed``:
the window gives it to the Scenario editor, one Undo step).
"""

from __future__ import annotations

import copy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFormLayout, QVBoxLayout, QWidget

from ..schema import flight_software as fs
from .firmware_editor import RecordList, WaitingBody, _ApplyBar, _note, _scrolled
from .theme import SPACE
from .widgets import ComboBox, finish_form

SECTION = "flight_software"  # a refused cell's place starts with it
MODULE_COLUMNS = [("module", "Module", "s"), ("params", "Values", "W")]
MODE_COLUMNS = [("name", "Mode", "s"), ("fsw_mode", "Pointing mode", "s"), ("fsw_params", "Settings", "W")]
TRANSITION_COLUMNS = [("from_mode", "From", "s"), ("to_mode", "To", "s"), ("signal", "When", "s"),
                      ("test", "Is", "s"), ("value", "Value", "f"), ("hold_s", "For [s]", "f")]


def module_help(kind: str) -> str:
    """What a module does and the values it takes, in one paragraph."""
    spec = fs.CHAIN_MODULES.get(kind)
    if spec is None:
        return "Pick a module in the table to see its values."
    values = []
    for p in spec.parameters:
        default = ("from the inertia" if p.from_inertia else "you give it" if p.default is None else
                   " ".join(f"{v:g}" for v in (p.default if isinstance(p.default, tuple) else (p.default,))))
        values.append(f"{p.name} [{p.unit}], {p.description} (default: {default})")
    if kind == fs.DESIGNED:
        return f"{spec.title}: choose Your own design as the controller there."
    return f"{spec.title}. Values: {'; '.join(values)}."


class FlightSoftwareEditor(QWidget):
    """The page (module docstring). ``section_changed`` gives the
    spacecraft's name and its new section, None when it is empty."""

    section_changed = Signal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._loaded: dict[str, object] = {}  # spacecraft -> its section as the scenario has it
        self._kept: dict[str, list] = {}  # spacecraft -> each table's cell texts as edited
        self._shown = ""
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)  # the Software area gives its pages theme.PAGE_INSET
        column.setSpacing(SPACE["md"])
        column.addWidget(_note("Modules of Basilisk's flight software in the attitude chain, and further pointing "
                               "modes. Without any, the run flies the app's own chain."))
        form = QFormLayout()
        self.spacecraft = ComboBox()
        form.addRow("Spacecraft", self.spacecraft)
        column.addLayout(form)
        self.modules = RecordList("Modules, in the order they run", fs.FswModuleConfig, MODULE_COLUMNS,
                                  lambda: fs.FswModuleConfig("mrpSteering"), "module", section=SECTION)
        self.modules.choices("module", lambda: fs.CHAIN_MODULE_KINDS)
        self.module_note = _note("")
        self.modes = RecordList("Further pointing modes", fs.FswModeConfig, MODE_COLUMNS, self._new_mode, "mode",
                                section=SECTION)
        self.modes.choices("fsw_mode", lambda: fs.SWITCHED_FSW_MODES)
        self.transitions = RecordList("Changes of mode", fs.ModeTransitionConfig, TRANSITION_COLUMNS,
                                      self._new_transition, "change", section=SECTION)
        self.transitions.choices("from_mode", lambda: [fs.ANY_MODE, *self._mode_names()])
        self.transitions.choices("to_mode", self._mode_names)
        self.transitions.choices("signal", lambda: fs.MODE_SIGNAL_NAMES)
        self.transitions.choices("test", lambda: fs.MODE_TESTS)
        column.addWidget(self.modules)
        column.addWidget(self.module_note)
        column.addWidget(self.modes)
        column.addWidget(_note(f"The spacecraft's own pointing mode is called {fs.NOMINAL}. It is in force at the "
                               "start. Settings are those of the pointing mode, such as sHatBdyCmd=1 0 0."))
        column.addWidget(self.transitions)
        column.addWidget(_note("The first change in the list whose value has been past its limit for the time given "
                               "is made. " + " ".join(f"{name}: {signal.description} [{signal.unit}]."
                                                      for name, signal in fs.MODE_SIGNALS.items())))
        column.addStretch(1)
        finish_form(body)
        self._tables = (self.modules.table, self.modes.table, self.transitions.table)
        self.body = WaitingBody(self)
        layout = QVBoxLayout(self.body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(_scrolled(body), 1)
        self.bar = _ApplyBar("Check the values and put them into the scenario (Undo takes them back).")
        self.bar.apply_button.clicked.connect(self.apply)
        self.bar.revert_button.clicked.connect(self.revert)
        layout.addWidget(self.bar)
        self.spacecraft.currentTextChanged.connect(self._show_spacecraft)
        self.modules.table.selectionModel().currentRowChanged.connect(lambda *_: self._show_module())
        self.modules.table.model_.edited.connect(self._show_module)
        self.set_scenario(None)

    # ------------------------------------------------------------------ rows

    def _mode_names(self) -> list[str]:
        return [fs.NOMINAL, *(row[0].strip() for row in self.modes.table.rows_texts() if row[0].strip())]

    def _new_mode(self):
        names = self._mode_names()
        return fs.FswModeConfig(next(name for name in ("safe", *(f"mode{k}" for k in range(2, 99)))
                                     if name not in names), "sunSafePoint")

    def _new_transition(self):
        return fs.ModeTransitionConfig(fs.NOMINAL, self._mode_names()[-1], "pointing_error_deg", "above", 30.0, 60.0)

    def _show_module(self) -> None:
        row, texts = self.modules.table.currentIndex().row(), self.modules.table.rows_texts()
        self.module_note.setText(module_help(texts[row][0] if 0 <= row < len(texts) else ""))

    # ------------------------------------------------------------------ the scenario

    def set_scenario(self, scenario) -> None:
        """The scenario as edited (None while it does not validate). The
        same sections again keep the edits not applied."""
        self._scenario = scenario
        craft = [sc for sc in scenario.spacecraft if sc.fsw_mode is not None] if scenario is not None else []
        if scenario is None:
            self.body.set_on(False)
        else:
            self.body.set_on(bool(craft), "No spacecraft has a pointing mode: give one its FSW mode in its Attitude section first.")
        loaded = {sc.name: copy.deepcopy(sc.flight_software) for sc in craft}
        if scenario is not None and loaded == self._loaded and self.spacecraft.count() == len(loaded):
            return
        self._loaded, shown = loaded, self._shown
        self._kept, self._shown = {}, ""
        self.spacecraft.blockSignals(True)
        self.spacecraft.clear()
        self.spacecraft.addItems(list(loaded))
        if shown in loaded:
            self.spacecraft.setCurrentText(shown)
        self.spacecraft.blockSignals(False)
        self._show_spacecraft(self.spacecraft.currentText())
        self.bar.say("")

    def revert(self) -> None:
        """Show the sections as the scenario has them."""
        self._kept, self._shown = {}, ""
        self.bar.say("")
        self._show_spacecraft(self.spacecraft.currentText())

    def _show_spacecraft(self, name: str) -> None:
        if self._shown:
            self._kept[self._shown] = [table.rows_texts() for table in self._tables]
        self._shown = name
        if name in self._kept:
            for table, rows in zip(self._tables, self._kept[name]):
                table.set_rows_texts(rows)
        else:
            section = self._loaded.get(name) or fs.FlightSoftwareConfig()
            for table, records in zip(self._tables, (section.chain, section.modes, section.transitions)):
                table.set_records(records)
        self._show_module()

    def edited_section(self):
        """The section of the spacecraft shown, as edited; None when it is empty."""
        read = [[table.record_of(texts, f"{name}[{k}]") for k, texts in enumerate(table.rows_texts())]
                for table, name in zip(self._tables, ("chain", "modes", "transitions"))]
        section = fs.FlightSoftwareConfig(*read)
        kept = self._loaded.get(self._shown)  # the table of the user's own controller is edited in Attitude
        design = next((m.design for m in kept.chain if m.design is not None), None) if kept is not None else None
        for module in section.chain:
            if module.module == fs.DESIGNED:
                module.design = copy.deepcopy(design)
        return None if section.empty else section

    def apply(self) -> bool:
        """Check the section of the spacecraft shown and hand it on; a
        refusal is shown and nothing changes."""
        if self._scenario is None or not self._shown:
            return False
        name = self._shown
        try:
            section = self.edited_section()
            craft = copy.copy(next(sc for sc in self._scenario.spacecraft if sc.name == name))
            craft.flight_software = section
            if section is not None:
                section.validate(craft)
                problems = fs.reference_problems(self._scenario, craft)
                if problems:
                    raise ValueError(problems[0])
        except ValueError as exc:
            self.bar.say(f"Not applied: {exc}", refused=True)
            return False
        if section == self._loaded.get(name):
            self.bar.say("No change to apply.")
            return False
        self._loaded[name] = copy.deepcopy(section)
        self._kept.pop(name, None)
        self.bar.say("Applied.")
        self.section_changed.emit(name, section)
        return True
