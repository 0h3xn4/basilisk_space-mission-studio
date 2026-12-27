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
"""Scenario › Solve: the scenario's ``solve`` section (schema 20, UXR-S6,
decisions TG-1 and TG-9).

Two lists, each with the selected row's form under it (``gui.inline_form``),
as Scenario › Sweep: the variables (a value of
``schema.solve.SOLVABLE_VALUES``, its target, and optional perturbation,
limits and largest step) and the goals (a labelled Mission Sequence
command, a spacecraft, a quantity, its target and tolerance).

:class:`SolveGroupWidget` holds the switch, the step limit, the processes
and the two lists. Off, the scenario has no solve section and saves as
before. Run, in Solve mode, finds the values; Results › Solve shows them
and applies them (``gui.solve_results_widget``).
"""

from __future__ import annotations

import os
from typing import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..engine.command_outcomes import GOAL_QUANTITIES
from ..schema.scenario import MAX_MONTE_CARLO_THREADS
from ..schema.solve import (
    DEFAULT_MAX_ITERATIONS,
    MAX_ITERATIONS,
    SOLVABLE_VALUES,
    SolveConfig,
    SolveGoalConfig,
    SolveVariableConfig,
)
from ..schema.sweep import SWEEPABLE_VALUES
from . import native_pages
from .feedback import show_toast
from .field_paths import scope, tag, tag_fields
from .field_text import field_title, labelled
from .inline_form import InlineForm
from .sweep_editor import value_offers, value_title
from .theme import set_role
from .widgets import ComboBox, SpinBox, finish_form, precise_spin

_SCOPE_TITLES = {"spacecraft": "Spacecraft", "command": "Command label", "run": "Target"}
_RUN_TARGET = "(the run)"
_NOT_FOUND = " (not found in this scenario)"
# The optional numbers of a variable: (field, its row's title, its tooltip).
_OPTIONAL = (
    ("perturbation", "Perturbation", "The change that measures how the goals move with this value, in its unit. "
                                     "Off: one part in 100,000 of the value (at least one unit's)."),
    ("minimum", "Minimum", "The least the value may take, in its unit. Off: the value's own range."),
    ("maximum", "Maximum", "The most the value may take, in its unit. Off: the value's own range."),
    ("max_step", "Largest step", "The most the value may change in one step, in its unit. Off: no limit. "
                                 "Set it when the start is far off, so each step stays small."),
)


def quantity_title(quantity: str) -> str:
    """"Distance from the central body [km]" for "radius_km"."""
    spec = GOAL_QUANTITIES.get(quantity)
    if spec is None:
        return quantity
    return spec.title if spec.unit == "-" else f"{spec.title} [{spec.unit}]"


def variable_text(variable: SolveVariableConfig) -> str:
    """One line for the list: the value, its target and its limits."""
    target = f" of {variable.target}" if variable.target else ""
    limits = [f"{name.replace('_', ' ')} {getattr(variable, name):g}" for name, _title, _tip in _OPTIONAL
              if getattr(variable, name) is not None]
    return f"{value_title(variable.value)}{target}" + (f" ({', '.join(limits)})" if limits else "")


def goal_text(goal: SolveGoalConfig) -> str:
    """One line for the list: "Eccentricity of sat-1 after GOI = 0 ± 0.001"."""
    unit = GOAL_QUANTITIES[goal.quantity].unit if goal.quantity in GOAL_QUANTITIES else ""
    unit = "" if unit in ("", "-") else f" {unit}"
    title = GOAL_QUANTITIES[goal.quantity].title if goal.quantity in GOAL_QUANTITIES else goal.quantity
    return f"{title} of {goal.spacecraft} after {goal.command} = {goal.target:g}{unit} ± {goal.tolerance:g}{unit}"


def _fill(combo: ComboBox, names: list, current: str | None) -> None:
    """``combo`` offers ``names``, with ``current`` kept (marked) when it is
    not one of them: the scenario's validation says why."""
    blocked = combo.blockSignals(True)
    try:
        combo.clear()
        for name in names:
            combo.addItem(name, userData=name)
        if current and combo.findData(current) < 0:
            combo.addItem(current + _NOT_FOUND, userData=current)
        combo.setCurrentIndex(max(0, combo.findData(current)) if current else 0)
    finally:
        combo.blockSignals(blocked)


class _VariableForm(QDialog):
    """One variable's fields (embedded under the list by ``InlineForm``)."""

    def __init__(self, targets: dict, item: SolveVariableConfig, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Solve variable")
        self._targets = targets  # {"spacecraft": [names], "command": [(label, kind)]}
        layout = QVBoxLayout(self)
        numbers = {f"{name}_check": f"{name}?" for name, _title, _tip in _OPTIONAL} | {
            f"{name}_spin": name for name, _title, _tip in _OPTIONAL}
        self.page = native_pages.fill(self, "scenario.solve_variable", item,
                                      {"value_combo": "value", "target_combo": "target"} | numbers,
                                      {"values": value_offers(SOLVABLE_VALUES, targets)})
        if self.page is not None:
            layout.addWidget(self.page)
            self.target_label = self.page.row_of(self.target_combo).labelForField(self.target_combo)
        else:
            layout.addLayout(self._fields(item))

    def _fields(self, item: SolveVariableConfig) -> QFormLayout:
        """The fields in Python, where this installation has no C++ page (``cpp/pages/study_pages.cpp``)."""
        form = QFormLayout()
        self.value_combo = ComboBox()
        for key in SOLVABLE_VALUES:
            self.value_combo.addItem(value_title(key), userData=key)
        self.value_combo.setToolTip("The value the solve may change: the values of the sweep's list that move a "
                                    "spacecraft (a burn, an orbit element, a time of flight, ...).")
        form.addRow("Value", self.value_combo)
        self.target_label = QLabel(_SCOPE_TITLES["spacecraft"])
        self.target_combo = ComboBox()
        self.target_combo.setToolTip("What the value belongs to: a spacecraft, a labelled Mission Sequence "
                                     "command, or the run itself.")
        form.addRow(self.target_label, self.target_combo)
        for name, title, tip in _OPTIONAL:
            check = QCheckBox(title)
            check.setToolTip(tip)
            spin = precise_spin(-1.0e12, 1.0e12, 0.0, decimals=6)
            spin.setToolTip(tip)
            row = QHBoxLayout()
            row.addWidget(check)
            row.addWidget(spin, 1)
            form.addRow(row)
            check.toggled.connect(spin.setEnabled)
            setattr(self, f"{name}_check", check)
            setattr(self, f"{name}_spin", spin)
        self._load(item)
        self.value_combo.currentIndexChanged.connect(lambda _index: self._keep_target())
        return form

    def _keep_target(self) -> None:
        """Another value: its target stays where the new one can have it, too."""
        target = self.target_combo.currentData()
        self._fill_targets(None)
        self.target_combo.setCurrentIndex(max(0, self.target_combo.findData(target) if target else 0))

    def _load(self, item: SolveVariableConfig) -> None:
        self.value_combo.setCurrentIndex(max(0, self.value_combo.findData(item.value)))
        self._fill_targets(item.target)
        for name, _title, _tip in _OPTIONAL:
            number = getattr(item, name)
            check, spin = getattr(self, f"{name}_check"), getattr(self, f"{name}_spin")
            check.setChecked(number is not None)
            spin.setEnabled(number is not None)
            spin.setValue(float(number) if number is not None else 0.0)

    def _fill_targets(self, target: str | None) -> None:
        value = self.value_combo.currentData()
        spec = SWEEPABLE_VALUES[value]
        self.target_label.setText(_SCOPE_TITLES.get(spec.scope, "Target"))
        if spec.scope == "run":
            _fill(self.target_combo, [], None)
            self.target_combo.addItem(_RUN_TARGET, userData=None)
        elif spec.scope == "command":
            kind = value.split(".")[0]
            _fill(self.target_combo, [label for label, command_kind in self._targets.get("command", [])
                                      if command_kind == kind], target)
        else:
            _fill(self.target_combo, self._targets.get(spec.scope, []), target)
        self.target_combo.setEnabled(spec.scope != "run")

    def to_dataclass(self) -> SolveVariableConfig:
        """The variable as edited; raises ``ValueError`` when its target is
        missing (the banner says why)."""
        value = self.value_combo.currentData()
        target = self.target_combo.currentData()
        scope_name = SWEEPABLE_VALUES[value].scope
        if scope_name != "run" and not target:
            raise ValueError(f"{value_title(value)} needs a {_SCOPE_TITLES[scope_name].lower()}: "
                             "add one to the scenario first")
        numbers = {name: (getattr(self, f"{name}_spin").value() if getattr(self, f"{name}_check").isChecked()
                          else None) for name, _title, _tip in _OPTIONAL}
        return SolveVariableConfig(value=value, target=target, **numbers)


class _GoalForm(QDialog):
    """One goal's fields (embedded under the list by ``InlineForm``)."""

    def __init__(self, targets: dict, item: SolveGoalConfig, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Solve goal")
        layout = QVBoxLayout(self)
        self.page = native_pages.fill(
            self, "scenario.solve_goal", item,
            {"command_combo": "command", "spacecraft_combo": "spacecraft", "quantity_combo": "quantity",
             "target_spin": "target", "tolerance_spin": "tolerance"},
            {"otherSpacecraft": targets.get("spacecraft", []),
             "commands": [label for label, _kind in targets.get("command", [])],
             "quantities": [{"value": key, "text": quantity_title(key)} for key in GOAL_QUANTITIES]})
        if self.page is not None:
            layout.addWidget(self.page)
        else:
            layout.addLayout(self._fields(targets, item))

    def _fields(self, targets: dict, item: SolveGoalConfig) -> QFormLayout:
        """The fields in Python, where this installation has no C++ page (``cpp/pages/study_pages.cpp``)."""
        form = QFormLayout()
        self.command_combo = ComboBox()
        self.command_combo.setToolTip("The labelled Mission Sequence command: the goal is judged on the state "
                                      "right after it.")
        form.addRow("After command", self.command_combo)
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("Whose state the goal is judged on.")
        form.addRow("Spacecraft", self.spacecraft_combo)
        self.quantity_combo = ComboBox()
        for key in GOAL_QUANTITIES:
            self.quantity_combo.addItem(quantity_title(key), userData=key)
        self.quantity_combo.setToolTip("What of the state: a distance, a speed, a position component or an "
                                       "osculating element about the central body.")
        form.addRow("Quantity", self.quantity_combo)
        self.target_spin = precise_spin(-1.0e12, 1.0e12, 0.0, decimals=6)
        self.target_spin.setToolTip("The value the quantity must have, in its unit.")
        form.addRow("Target", self.target_spin)
        self.tolerance_spin = precise_spin(1.0e-12, 1.0e12, 0.1, decimals=9)
        self.tolerance_spin.setToolTip("The goal is met when the quantity is within this of its target, in its "
                                       "unit. An angle counts the short way round.")
        form.addRow("Tolerance", self.tolerance_spin)
        _fill(self.command_combo, [label for label, _kind in targets.get("command", [])], item.command)
        _fill(self.spacecraft_combo, targets.get("spacecraft", []), item.spacecraft)
        self.quantity_combo.setCurrentIndex(max(0, self.quantity_combo.findData(item.quantity)))
        self.target_spin.setValue(float(item.target))
        self.tolerance_spin.setValue(float(item.tolerance))
        return form

    def to_dataclass(self) -> SolveGoalConfig:
        command, spacecraft = self.command_combo.currentData(), self.spacecraft_combo.currentData()
        if not command:
            raise ValueError("a goal needs a labelled Mission Sequence command: give a command a label first")
        if not spacecraft:
            raise ValueError("a goal needs a spacecraft: add one to the scenario first")
        return SolveGoalConfig(command=command, spacecraft=spacecraft, quantity=self.quantity_combo.currentData(),
                               target=self.target_spin.value(), tolerance=self.tolerance_spin.value())


class _ItemList(QWidget):
    """A list with Add and Remove; the selected item's form is under the
    list and applies its edits as they are made (``gui.inline_form``)."""

    changed = Signal()

    def __init__(self, noun: str, make_form: Callable, fields: dict, text: Callable, new_item: Callable,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._noun, self._make_form, self._fields, self._text, self._new_item = noun, make_form, fields, text, new_item
        self._items: list = []
        self._targets: dict = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip(f"Add a {noun}: its form opens below.")
        self.remove_button = QPushButton("Remove")
        self.remove_button.setToolTip(f"Remove the {noun} picked.")
        row.addWidget(self.add_button)
        row.addWidget(self.remove_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.inline = InlineForm(self.list_widget, self._form_for, lambda form, _row: form.to_dataclass())
        self.inline.applied.connect(self._on_applied)
        layout.addWidget(self.inline)
        for widget in (self.list_widget, self.add_button, self.remove_button):
            tag(widget, "")
        self.add_button.clicked.connect(self._on_add)
        self.remove_button.clicked.connect(self._on_remove)

    def set_targets(self, targets: dict) -> None:
        if targets == self._targets:
            return
        self.inline.flush()
        self._targets = targets
        if self.inline.form is not None:
            self.inline.show_row(self.inline.row)

    def _form_for(self, row: int):
        form = self._make_form(self._targets, self._items[row], parent=self)
        tag_fields(form, self._fields)
        return form

    def _refresh_list(self) -> None:
        blocked = self.list_widget.blockSignals(True)
        try:
            self.list_widget.clear()
            for item in self._items:
                self.list_widget.addItem(QListWidgetItem(self._text(item)))
        finally:
            self.list_widget.blockSignals(blocked)

    def _on_add(self) -> None:
        self.inline.flush()
        item = self._new_item(self._targets)
        self._items.append(item)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._items) - 1)
        show_toast(self.window(), f"Added solve {self._noun}: {self._text(item)}")
        self.changed.emit()

    def _on_applied(self, row: int, item) -> None:
        if not 0 <= row < len(self._items) or item == self._items[row]:
            return
        self._items[row] = item
        self.list_widget.item(row).setText(self._text(item))
        self.changed.emit()

    def _on_remove(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0:
            return
        self.inline.discard()
        item = self._items.pop(row)
        self._refresh_list()
        show_toast(self.window(), f"Removed solve {self._noun}: {self._text(item)}", kind="info")
        self.changed.emit()

    def to_list(self) -> list:
        return list(self._items)

    def from_list(self, items: list) -> None:
        self.inline.discard()
        self._items = list(items)
        self._refresh_list()


def _new_variable(targets: dict) -> SolveVariableConfig:
    """Add's variable: the first burn's first component, else the first
    spacecraft's altitude, else the epoch shift."""
    burns = [label for label, kind in targets.get("command", []) if kind == "maneuver"]
    if burns:
        return SolveVariableConfig("maneuver.delta_v_x_m_s", burns[0])
    spacecraft = targets.get("spacecraft", [])
    if spacecraft:
        return SolveVariableConfig("orbit.altitude_km", spacecraft[0])
    return SolveVariableConfig("run.epoch_shift_days")


def _new_goal(targets: dict) -> SolveGoalConfig:
    """Add's goal: the distance after the last labelled command, within 1 km."""
    commands = [label for label, _kind in targets.get("command", [])]
    spacecraft = targets.get("spacecraft", [])
    return SolveGoalConfig(command=commands[-1] if commands else "", spacecraft=spacecraft[0] if spacecraft else "",
                           quantity="radius_km", target=7000.0, tolerance=1.0)


class SolveGroupWidget(QGroupBox):
    """Scenario › Solve (composed into ``scenario_editor.py`` as the Sweep
    group is)."""

    changed = Signal()

    # Where a SolveConfig field's widget is (a message's field).
    _FIELD_WIDGETS = {"solve.max_iterations": "max_iterations_spin", "solve.thread_count": "thread_count_spin"}

    def __init__(self, parent: QWidget | None = None):
        super().__init__("Solve", parent)
        layout = QVBoxLayout(self)
        self.enabled_check = QCheckBox("Solve for values")
        self.enabled_check.setToolTip("On: Run, in Solve mode, finds the values below that meet the goals, and "
                                      "Results › Solve applies them. Off: the scenario has no solve section.")
        layout.addWidget(self.enabled_check)
        self.off_label = QLabel("Off: no solve. On: Run, in Solve mode, finds values (burns, orbit elements, "
                                "times) that meet goals after labelled Mission Sequence commands.")
        self.off_label.setWordWrap(True)
        set_role(self.off_label, tone="secondary")
        layout.addWidget(self.off_label)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.body)

        form = QFormLayout()
        self.max_iterations_spin = SpinBox()
        self.max_iterations_spin.setRange(1, MAX_ITERATIONS)
        self.max_iterations_spin.setValue(DEFAULT_MAX_ITERATIONS)
        self.max_iterations_spin.setToolTip("The most steps the solve takes before it stops without a solution.")
        form.addRow("Step limit", self.max_iterations_spin)
        self.thread_count_spin = SpinBox()
        self.thread_count_spin.setRange(1, MAX_MONTE_CARLO_THREADS)
        self.thread_count_spin.setToolTip(f"How many runs fly at once when the solve measures how the goals move "
                                          f"(one run per variable); at most one per CPU ({os.cpu_count() or 1} "
                                          "here).")
        form.addRow("Processes", self.thread_count_spin)
        body.addLayout(form)
        body.addWidget(QLabel("Variables: what the solve may change"))
        self.variable_list = _ItemList(
            "variable", _VariableForm,
            {"value_combo": "value", "target_combo": "target"} | {
                f"{name}_{part}": name for name, _title, _tip in _OPTIONAL for part in ("check", "spin")},
            variable_text, _new_variable)
        body.addWidget(self.variable_list)
        body.addWidget(QLabel("Goals: what the state must be after a labelled command"))
        self.goal_list = _ItemList(
            "goal", _GoalForm,
            {"command_combo": "command", "spacecraft_combo": "spacecraft", "quantity_combo": "quantity",
             "target_spin": "target", "tolerance_spin": "tolerance"},
            goal_text, _new_goal)
        body.addWidget(self.goal_list)
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        set_role(self.summary_label, tone="secondary")
        body.addWidget(self.summary_label)

        for path, attribute in self._FIELD_WIDGETS.items():
            tag(getattr(self, attribute), path)
        tag(self.enabled_check, "solve")
        scope(self.variable_list, "solve.variables")
        scope(self.goal_list, "solve.goals")
        for signal in (self.enabled_check.toggled, self.variable_list.changed, self.goal_list.changed,
                       self.max_iterations_spin.valueChanged, self.thread_count_spin.valueChanged):
            signal.connect(self._on_changed)
        self.enabled_check.toggled.connect(self._show_enabled)
        self._show_enabled(False)
        finish_form(self)

    def _show_enabled(self, enabled: bool) -> None:
        self.body.setVisible(enabled)
        self.off_label.setVisible(not enabled)

    def _on_changed(self, *_args) -> None:
        self._show_summary()
        self.changed.emit()

    def _show_summary(self) -> None:
        variables, goals = len(self.variable_list.to_list()), len(self.goal_list.to_list())
        if not variables or not goals:
            self.summary_label.setText("Add at least one variable and one goal.")
            return
        self.summary_label.setText(
            f"{variables} variable(s), {goals} goal(s). Each try flies the whole scenario; measuring flies one "
            f"run per variable." + ("" if variables == goals else
                                    " With more goals than variables the solve misses least overall; with fewer, "
                                    "it takes the smallest change that meets them."))

    def set_targets(self, spacecraft: list, commands: list) -> None:
        """What a variable and a goal can name: the spacecraft, and the
        (label, kind) of each labelled command."""
        targets = {"spacecraft": list(spacecraft), "command": list(commands)}
        self.variable_list.set_targets(targets)
        self.goal_list.set_targets(targets)

    def field_title(self, code: str) -> str:
        """The form's title for the field ``code`` names, or ""."""
        attribute = self._FIELD_WIDGETS.get(code)
        return field_title(getattr(self, attribute)) if attribute else ""

    def problem_text(self, message: str) -> str:
        """``message`` with its field codes as this form's titles."""
        return labelled(message, self.field_title)

    def to_dataclass(self) -> SolveConfig | None:
        """The section as edited, or None when the switch is off. Checked
        with the scenario (``SolveConfig.validate``)."""
        if not self.enabled_check.isChecked():
            return None
        return SolveConfig(variables=self.variable_list.to_list(), goals=self.goal_list.to_list(),
                           max_iterations=self.max_iterations_spin.value(),
                           thread_count=self.thread_count_spin.value())

    def from_dataclass(self, config: SolveConfig | None) -> None:
        widgets = (self.enabled_check, self.max_iterations_spin, self.thread_count_spin, self.variable_list,
                   self.goal_list)
        blocked = [w.blockSignals(True) for w in widgets]
        try:
            self.enabled_check.setChecked(config is not None)
            shown = config if config is not None else SolveConfig()
            self.max_iterations_spin.setValue(shown.max_iterations)
            self.thread_count_spin.setValue(shown.thread_count)
            self.variable_list.from_list(shown.variables)
            self.goal_list.from_list(shown.goals)
        finally:
            for widget, was in zip(widgets, blocked):
                widget.blockSignals(was)
        self._show_enabled(config is not None)
        self._show_summary()
