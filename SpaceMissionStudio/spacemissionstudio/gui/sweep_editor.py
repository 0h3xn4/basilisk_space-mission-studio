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

"""Scenario › Sweep: the scenario's ``sweep`` section (schema 29,
UXR-S4, decisions PS-1 and PS-9).

:class:`SweepVariableListWidget` lists the variables, one
:class:`schema.sweep.SweepVariableConfig` per row, with the selected
row's form under the list (``gui.inline_form``), as the Monte Carlo
dispersions. A variable is a value of the fixed list
(``schema.sweep.SWEEPABLE_VALUES``), its target (a spacecraft, a ground
station, a labelled command, or nothing for a run value) and either a
list of values or evenly spaced values from a start to a stop.

:class:`SweepGroupWidget` holds the switch, the design, the processes,
the point limit and the list. Off, the scenario has no sweep section and
saves as before. The outcomes and requirements a sweep shows are the
Monte Carlo page's (decision PS-3): the page says so and opens it.
"""

from __future__ import annotations

import os

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..schema.scenario import MAX_MONTE_CARLO_THREADS
from ..schema.sweep import (
    DEFAULT_POINT_LIMIT,
    MAX_POINT_LIMIT,
    MAX_VALUES_PER_VARIABLE,
    SWEEPABLE_VALUES,
    SweepConfig,
    SweepVariableConfig,
)
from ..form_fields import parse_values, sweep_variable_fields, sweep_variable_of
from . import native_pages
from .feedback import show_toast
from .field_paths import scope, tag, tag_fields
from .field_text import field_title, labelled
from .inline_form import InlineForm
from .theme import set_role
from .widgets import ComboBox, SpinBox, finish_form, precise_spin

_DESIGN_TITLES = {"grid": "Grid: every combination", "paired": "Paired: the n-th values together"}
_SCOPE_TITLES = {"spacecraft": "Spacecraft", "ground_station": "Ground station", "command": "Command label",
                 "run": "Target"}
_LIST, _RANGE = "list", "range"
_RUN_TARGET = "(the run)"


def value_title(value: str) -> str:
    """"Altitude (...) [km]" for "orbit.altitude_km": the list's words."""
    spec = SWEEPABLE_VALUES.get(value)
    if spec is None:
        return value
    return spec.title if spec.unit == "-" else f"{spec.title} [{spec.unit}]"


def variable_text(variable: SweepVariableConfig) -> str:
    """One line for the list: the value, its target and its values."""
    target = f" of {variable.target}" if variable.target else ""
    if variable.values is not None:
        shown = ", ".join(f"{v:g}" for v in variable.values[:6]) + (", ..." if len(variable.values) > 6 else "")
        values = f"{len(variable.values)} value(s): {shown}"
    else:
        values = f"{variable.count} values from {variable.start:g} to {variable.stop:g}"
    return f"{value_title(variable.value)}{target}: {values}"


def value_offers(values, targets: dict) -> list[dict]:
    """What the C++ pages offer for the value that a study changes: each of
    ``values``, what it belongs to and which of those there are. ``targets``:
    {scope: [names]}; "command": [(label, kind)]."""
    offers = []
    for value in values:
        scope_name = SWEEPABLE_VALUES[value].scope
        if scope_name == "run":
            names = [{"value": None, "text": _RUN_TARGET}]
        else:
            kind = value.split(".")[0]
            names = [{"value": name, "text": name} for name in (
                [label for label, command_kind in targets.get("command", []) if command_kind == kind]
                if scope_name == "command" else targets.get(scope_name, []))]
        offers.append({"value": value, "text": value_title(value), "owner": _SCOPE_TITLES[scope_name],
                       "targets": names, "ofTheRun": scope_name == "run"})
    return offers


class _VariableForm(QDialog):
    """One variable's fields (embedded under the list by ``InlineForm``)."""

    def __init__(self, targets: dict, item: SweepVariableConfig, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Sweep variable")
        self._targets = targets  # {scope: [names]}; "command": [(label, kind)]
        layout = QVBoxLayout(self)
        self.page = native_pages.fill(
            self, "scenario.sweep_variable", sweep_variable_fields(item),
            {"value_combo": "value", "target_combo": "target", "mode_combo": "given", "values_edit": "values",
             "start_spin": "start", "stop_spin": "stop", "count_spin": "count"},
            {"values": value_offers(SWEEPABLE_VALUES, targets), "most": MAX_VALUES_PER_VARIABLE})
        if self.page is not None:
            layout.addWidget(self.page)
            self.target_label = self.page.row_of(self.target_combo).labelForField(self.target_combo)
        else:
            layout.addLayout(self._fields(item))

    def _fields(self, item: SweepVariableConfig) -> QFormLayout:
        """The fields in Python, where this installation has no C++ page (``cpp/pages/study_pages.cpp``)."""
        form = QFormLayout()

        self.value_combo = ComboBox()
        for key in SWEEPABLE_VALUES:
            self.value_combo.addItem(value_title(key), userData=key)
        self.value_combo.setToolTip("The value each point of the sweep sets, from a fixed list: each has its unit, "
                                    "its limits and the checks that this scenario can take it.")
        form.addRow("Value", self.value_combo)

        self.target_label = QLabel(_SCOPE_TITLES["spacecraft"])
        self.target_combo = ComboBox()
        self.target_combo.setToolTip("What the value belongs to: a spacecraft, a ground station, a labelled "
                                     "Mission Sequence command, or the run itself.")
        form.addRow(self.target_label, self.target_combo)

        self.mode_combo = ComboBox()
        self.mode_combo.addItem("A list of values", userData=_LIST)
        self.mode_combo.addItem("Evenly spaced values", userData=_RANGE)
        form.addRow("Values given as", self.mode_combo)

        self.values_edit = QLineEdit()
        self.values_edit.setPlaceholderText("400, 500, 600")
        self.values_edit.setToolTip(f"The values in the value's unit, separated by commas: 1 to "
                                    f"{MAX_VALUES_PER_VARIABLE}.")
        form.addRow("Values", self.values_edit)
        self.start_spin = precise_spin(-1.0e12, 1.0e12, 0.0, decimals=3)
        self.stop_spin = precise_spin(-1.0e12, 1.0e12, 1.0, decimals=3)
        self.count_spin = SpinBox()
        self.count_spin.setRange(2, MAX_VALUES_PER_VARIABLE)
        self.count_spin.setValue(5)
        form.addRow("From", self.start_spin)
        form.addRow("To", self.stop_spin)
        form.addRow("Count", self.count_spin)
        self._form = form
        self._load(item)
        self.value_combo.currentIndexChanged.connect(lambda _index: self._keep_target())
        self.mode_combo.currentIndexChanged.connect(lambda _index: self._show_mode())
        return form

    def _keep_target(self) -> None:
        """Another value: its target stays where the new one can have it, too."""
        target = self.target_combo.currentData()
        self._fill_targets(None)
        self.target_combo.setCurrentIndex(max(0, self.target_combo.findData(target) if target else 0))

    def _load(self, item: SweepVariableConfig) -> None:
        index = self.value_combo.findData(item.value)
        self.value_combo.setCurrentIndex(max(0, index))
        self._fill_targets(item.target)
        ranged = item.values is None
        self.mode_combo.setCurrentIndex(1 if ranged else 0)
        if ranged:
            self.start_spin.setValue(float(item.start if item.start is not None else 0.0))
            self.stop_spin.setValue(float(item.stop if item.stop is not None else 1.0))
            self.count_spin.setValue(int(item.count if item.count is not None else 5))
        else:
            self.values_edit.setText(", ".join(f"{v:g}" for v in item.values or []))
        self._show_mode()

    def _fill_targets(self, target: str | None) -> None:
        value = self.value_combo.currentData()
        spec = SWEEPABLE_VALUES[value]
        blocked = self.target_combo.blockSignals(True)
        try:
            self.target_combo.clear()
            self.target_label.setText(_SCOPE_TITLES[spec.scope])
            if spec.scope == "run":
                self.target_combo.addItem(_RUN_TARGET, userData=None)
            elif spec.scope == "command":
                kind = value.split(".")[0]
                for label, command_kind in self._targets.get("command", []):
                    if command_kind == kind:
                        self.target_combo.addItem(label, userData=label)
            else:
                for name in self._targets.get(spec.scope, []):
                    self.target_combo.addItem(name, userData=name)
            if target is not None and self.target_combo.findData(target) < 0:
                # Renamed or removed since: kept as it is, and the scenario's validation says why.
                self.target_combo.addItem(f"{target} (not found in this scenario)", userData=target)
            index = self.target_combo.findData(target) if target is not None else 0
            self.target_combo.setCurrentIndex(max(0, index))
        finally:
            self.target_combo.blockSignals(blocked)
        self.target_combo.setEnabled(spec.scope != "run")

    def _show_mode(self) -> None:
        listed = self.mode_combo.currentData() == _LIST
        for widget, shown in ((self.values_edit, listed), (self.start_spin, not listed),
                              (self.stop_spin, not listed), (self.count_spin, not listed)):
            self._form.setRowVisible(widget, shown)

    def to_dataclass(self) -> SweepVariableConfig:
        """The variable as edited; raises ``ValueError`` for values that are
        not numbers or a target that is missing (the banner says why)."""
        value = self.value_combo.currentData()
        target = self.target_combo.currentData()
        if SWEEPABLE_VALUES[value].scope != "run" and not target:
            raise ValueError(f"{value_title(value)} needs a {_SCOPE_TITLES[SWEEPABLE_VALUES[value].scope].lower()}: "
                             "add one to the scenario first")
        if self.page is not None:
            return sweep_variable_of(self.page.record())
        if self.mode_combo.currentData() == _LIST:
            return SweepVariableConfig(value=value, target=target, values=parse_values(self.values_edit.text()))
        return SweepVariableConfig(value=value, target=target, start=self.start_spin.value(),
                                   stop=self.stop_spin.value(), count=self.count_spin.value())


class SweepVariableListWidget(QWidget):
    """The variables, with Add and Remove; the selected one's form is under
    the list and applies its edits as they are made (``gui.inline_form``)."""

    changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._items: list = []
        self._targets: dict = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip("Add a variable (the first spacecraft's altitude): its form opens below.")
        self.remove_button = QPushButton("Remove")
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

    def set_targets(self, spacecraft: list, stations: list, commands: list) -> None:
        """What a variable can name: the spacecraft and station names, and
        the (label, kind) of each labelled command."""
        targets = {"spacecraft": list(spacecraft), "ground_station": list(stations), "command": list(commands)}
        if targets == self._targets:
            return
        self.inline.flush()
        self._targets = targets
        if self.inline.form is not None:
            self.inline.show_row(self.inline.row)

    def _form_for(self, row: int) -> _VariableForm:
        form = _VariableForm(self._targets, self._items[row], parent=self)
        tag_fields(form, {"value_combo": "value", "target_combo": "target", "values_edit": "values",
                          "start_spin": "start", "stop_spin": "stop", "count_spin": "count",
                          "mode_combo": "values"})  # a list, or start, stop and count: of the same variable
        return form

    def _refresh_list(self) -> None:
        blocked = self.list_widget.blockSignals(True)
        try:
            self.list_widget.clear()
            for item in self._items:
                self.list_widget.addItem(QListWidgetItem(variable_text(item)))
        finally:
            self.list_widget.blockSignals(blocked)

    def _on_add(self) -> None:
        self.inline.flush()
        spacecraft = self._targets.get("spacecraft", [])
        item = (SweepVariableConfig(value="orbit.altitude_km", target=spacecraft[0], start=400.0, stop=800.0, count=5)
                if spacecraft else SweepVariableConfig(value="run.epoch_shift_days", values=[0.0, 30.0, 60.0]))
        self._items.append(item)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._items) - 1)
        show_toast(self.window(), f"Added sweep variable: {variable_text(item)}")
        self.changed.emit()

    def _on_applied(self, row: int, item) -> None:
        if not 0 <= row < len(self._items) or item == self._items[row]:
            return
        self._items[row] = item
        self.list_widget.item(row).setText(variable_text(item))
        self.changed.emit()

    def _on_remove(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0:
            return
        self.inline.discard()
        item = self._items.pop(row)
        self._refresh_list()
        show_toast(self.window(), f"Removed sweep variable: {value_title(item.value)}", kind="info")
        self.changed.emit()

    def to_list(self) -> list:
        return list(self._items)

    def from_list(self, items: list) -> None:
        self.inline.discard()
        self._items = list(items)
        self._refresh_list()


class SweepGroupWidget(QGroupBox):
    """Scenario › Sweep (composed into ``scenario_editor.py`` as the Monte
    Carlo group is)."""

    changed = Signal()
    outcomes_requested = Signal()  # "Outcomes and requirements..." opens the Monte Carlo page (decision PS-3)

    # Where a SweepConfig field's widget is (a message's field).
    _FIELD_WIDGETS = {"sweep.design": "design_combo", "sweep.thread_count": "thread_count_spin",
                      "sweep.point_limit": "point_limit_spin"}

    def __init__(self, parent: QWidget | None = None):
        super().__init__("Sweep", parent)
        layout = QVBoxLayout(self)
        self.enabled_check = QCheckBox("Sweep this scenario")
        self.enabled_check.setToolTip("On: Run, in Sweep mode, flies the scenario once per point of the values "
                                      "below and shows each point's outcomes and requirements. Off: the scenario "
                                      "has no sweep section.")
        layout.addWidget(self.enabled_check)
        self.off_label = QLabel("Off: no sweep. On: Run, in Sweep mode, flies one run per point of chosen values.")
        self.off_label.setWordWrap(True)
        set_role(self.off_label, tone="secondary")
        layout.addWidget(self.off_label)
        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.body)

        form = QFormLayout()
        self.design_combo = ComboBox()
        for key, title in _DESIGN_TITLES.items():
            self.design_combo.addItem(title, userData=key)
        self.design_combo.setToolTip("Grid: a point for every combination of the variables' values. Paired: the "
                                     "first values together, then the second, and so on (every variable needs as "
                                     "many values).")
        form.addRow("Design", self.design_combo)
        self.thread_count_spin = SpinBox()
        self.thread_count_spin.setRange(1, MAX_MONTE_CARLO_THREADS)
        self.thread_count_spin.setToolTip(f"How many points fly at once, each in its own process; at most one per "
                                          f"CPU ({os.cpu_count() or 1} here).")
        form.addRow("Processes", self.thread_count_spin)
        self.point_limit_spin = SpinBox()
        self.point_limit_spin.setRange(1, MAX_POINT_LIMIT)
        self.point_limit_spin.setValue(DEFAULT_POINT_LIMIT)
        self.point_limit_spin.setToolTip("The most points the sweep may make: every point is a whole run, so a "
                                         "grid over this is refused with the count it would make.")
        form.addRow("Point limit", self.point_limit_spin)
        body.addLayout(form)
        body.addWidget(QLabel("Variables"))
        self.variable_list = SweepVariableListWidget()
        body.addWidget(self.variable_list)
        self.points_label = QLabel()
        set_role(self.points_label, tone="secondary")
        body.addWidget(self.points_label)
        shared = QHBoxLayout()
        note = QLabel("A sweep shows the outcomes and requirements of the Monte Carlo page.")
        note.setWordWrap(True)
        set_role(note, tone="secondary")
        self.outcomes_button = QPushButton("Outcomes and requirements...")
        self.outcomes_button.setToolTip("Open Scenario › Monte Carlo, where the outcomes and requirements that "
                                        "both studies show are set.")
        self.outcomes_button.clicked.connect(self.outcomes_requested)
        shared.addWidget(note, 1)
        shared.addWidget(self.outcomes_button)
        body.addLayout(shared)

        for path, attribute in self._FIELD_WIDGETS.items():
            tag(getattr(self, attribute), path)
        tag(self.enabled_check, "sweep")
        scope(self.variable_list, "sweep.variables")
        for signal in (self.enabled_check.toggled, self.variable_list.changed,
                       self.thread_count_spin.valueChanged, self.point_limit_spin.valueChanged):
            signal.connect(self._on_changed)
        self.design_combo.currentIndexChanged.connect(lambda _index: self._on_changed())
        self.enabled_check.toggled.connect(self._show_enabled)
        self._show_enabled(False)
        finish_form(self)

    def _show_enabled(self, enabled: bool) -> None:
        self.body.setVisible(enabled)
        self.off_label.setVisible(not enabled)

    def _on_changed(self, *_args) -> None:
        self._show_points()
        self.changed.emit()

    def _show_points(self) -> None:
        config = self.to_dataclass()
        if config is None or not config.variables:
            self.points_label.setText("No variables yet: Add one.")
            return
        try:
            points = config.point_count()
        except (TypeError, ValueError, ZeroDivisionError):
            self.points_label.setText("")
            return
        over = points > config.point_limit
        self.points_label.setText(f"{points} point(s), each a whole run" + (
            f": more than the point limit {config.point_limit}" if over else ""))

    def set_targets(self, spacecraft: list, stations: list, commands: list) -> None:
        self.variable_list.set_targets(spacecraft, stations, commands)

    def field_title(self, code: str) -> str:
        """The form's title for the field ``code`` names ("Sweep: Point
        limit" for "sweep.point_limit"), or ""."""
        attribute = self._FIELD_WIDGETS.get(code)
        return field_title(getattr(self, attribute)) if attribute else ""

    def problem_text(self, message: str) -> str:
        """``message`` with its field codes as this form's titles."""
        return labelled(message, self.field_title)

    def to_dataclass(self) -> SweepConfig | None:
        """The section as edited, or None when the switch is off. Checked
        with the scenario (``SweepConfig.validate``)."""
        if not self.enabled_check.isChecked():
            return None
        return SweepConfig(variables=self.variable_list.to_list(), design=self.design_combo.currentData(),
                           thread_count=self.thread_count_spin.value(), point_limit=self.point_limit_spin.value())

    def from_dataclass(self, config: SweepConfig | None) -> None:
        widgets = (self.enabled_check, self.design_combo, self.thread_count_spin, self.point_limit_spin,
                   self.variable_list)
        blocked = [w.blockSignals(True) for w in widgets]
        try:
            self.enabled_check.setChecked(config is not None)
            shown = config if config is not None else SweepConfig()
            self.design_combo.setCurrentIndex(max(0, self.design_combo.findData(shown.design)))
            self.thread_count_spin.setValue(shown.thread_count)
            self.point_limit_spin.setValue(shown.point_limit)
            self.variable_list.from_list(shown.variables)
        finally:
            for widget, was in zip(widgets, blocked):
                widget.blockSignals(was)
        self._show_enabled(config is not None)
        self._show_points()
