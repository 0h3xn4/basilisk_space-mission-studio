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
"""The editor of a thermal case's overrides (thermal review TH-07). A
case changes parameters of the thermal model by path
(``{"dissipations[avionics].power_w": 15.0}``); they were typed as JSON in
a table cell, so a misspelt path or a value of the wrong type showed up as
a validation error far from its cause.

The editor sits under the Cases table and shows the selected case's
overrides, one row each: the parameter, picked by its label from the
thermal model's parameters (as the Studies picker names them; "Other
parameter" takes any path), the value the case gives it, and the value the
model has. A value is read by the parameter's type (a number, yes or no,
text, a list). Each change that gives a valid set of overrides
(``thermal.cases.apply`` takes it) is written to the cell as the same JSON
at once; until then the editor says which row is wrong."""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..schema.scenario import resolve_value_path
from . import units
from .theme import SPACE, numeric_font, set_role
from .widgets import ComboBox

OTHER_PARAMETER = "Other parameter, by its path"

#: A record kind of the thermal model (``kind[name]`` in a path) and its label, as the Studies picker names it.
_RECORD_KINDS = {"faces": "Face", "nodes": "Node", "conductors": "Conductor", "heat_pipes": "Heat pipe",
                 "radiative_links": "Radiative link", "dissipations": "Dissipation", "heaters": "Heater"}
#: A field a case can change: its label and unit (the code's spelling; ``units.label`` shows it).
_FIELDS = {"absorptance": ("absorptance", "-"), "emissivity": ("emissivity", "-"),
           "mli_effective_emittance": ("MLI effective emittance", "-"), "coating": ("coating", ""),
           "conductance_w_k": ("conductance", "W/K"), "off_conductance_w_k": ("conductance when off", "W/K"),
           "conductivity_w_m_k": ("conductivity", "W/(m·K)"), "length_m": ("length", "m"),
           "section_m2": ("cross-section", "m²"), "contact_area_m2": ("contact area", "m²"),
           "contact_coefficient_w_m2_k": ("contact coefficient", "W/(m²·K)"),
           "effective_area_m2": ("effective area", "m²"),
           "power_w": ("power", "W"), "source": ("power-budget load", ""), "enabled": ("enabled", ""),
           "on_c": ("on below", "degC"), "off_c": ("off above", "degC"),
           "capacitance_j_k": ("heat capacity", "J/K"), "mass_kg": ("mass", "kg"),
           "specific_heat_j_kg_k": ("specific heat", "J/(kg·K)"), "initial_c": ("initial temperature", "degC"),
           "solar_flux_w_m2": ("solar flux", "W/m²"), "planet_ir_w_m2": ("planetary infrared", "W/m²"),
           "albedo": ("albedo", "-"), "albedo_model": ("albedo model", ""),
           "age_years": ("mission age of the optics", "year")}
#: The fields a case can change, per kind of record, in the order the picker lists them.
_CASE_FIELDS = {
    "faces": ("absorptance", "emissivity", "mli_effective_emittance", "coating"),
    "nodes": ("capacitance_j_k", "mass_kg", "specific_heat_j_kg_k", "initial_c"),
    "heat_pipes": ("conductance_w_k", "off_conductance_w_k"),
    "radiative_links": ("effective_area_m2",),
    "dissipations": ("power_w", "source"),
    "heaters": ("power_w", "on_c", "off_c", "enabled"),
}
_PATH = re.compile(r"^(?P<kind>\w+)(?:\[(?P<name>[^\]]*)\])?\.(?P<field>\w+)$")
_CONDUCTOR_FIELDS = {"value": ("conductance_w_k",),
                     "material": ("conductivity_w_m_k", "length_m", "section_m2"),
                     "contact": ("contact_area_m2", "contact_coefficient_w_m2_k")}
_ENVIRONMENT = ("solar_flux_w_m2", "albedo", "planet_ir_w_m2", "albedo_model", "age_years")


def case_parameters(thermal) -> list[str]:
    """The paths a case can override in ``thermal`` (a ThermalConfig, or
    None for the environment's only): the environment, then each record's
    fields by kind (a conductor's of its kind)."""
    paths = [f"environment.{name}" for name in _ENVIRONMENT]
    if thermal is None:
        return paths
    for kind in ("faces", "nodes", "conductors", "heat_pipes", "radiative_links", "dissipations", "heaters"):
        for record in getattr(thermal, kind):
            fields = _CONDUCTOR_FIELDS.get(record.kind, ()) if kind == "conductors" else _CASE_FIELDS[kind]
            paths += [f"{kind}[{record.name}].{name}" for name in fields]
    return paths


def override_label(path: str) -> str:
    """A parameter's label with its unit, as the Studies picker shows it
    ("Heater battery heater: power [W]"); a path it does not know is its
    own label."""
    match = _PATH.match(path.strip())
    if match is None:
        return path
    kind, name, field = match.group("kind"), match.group("name"), match.group("field")
    if kind == "environment" and name is None:
        owner = "Environment"
    elif kind in _RECORD_KINDS and name is not None:
        part, _sep, side = name.partition(":")
        owner = f"{_RECORD_KINDS[kind]} {part}" + (f", side {side}" if side else "")
    else:
        return path
    text, unit = _FIELDS.get(field, (field.replace("_", " "), ""))
    label = f"{owner}: {text}"
    return units.label(f"{label} [{unit}]") if unit and unit != "-" else label


def field_type(thermal, path: str) -> str:
    """The type of the field ``path`` names in ``thermal``: "bool", "number",
    "text", "list" or "" (unknown: no model, or no such field). Raises
    ValueError for a path that names no field of the model."""
    if thermal is None:
        return ""
    record, name = resolve_value_path(thermal, path)
    annotation = str({f.name: f.type for f in dataclasses.fields(record)}.get(name, ""))
    for word, kind in (("bool", "bool"), ("float", "number"), ("int", "number"), ("list", "list"),
                       ("str", "text")):
        if word in annotation:
            return kind
    return ""


def value_text(value) -> str:
    """An override's value as its field shows it."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return repr(int(value)) if value.is_integer() and abs(value) < 1e15 else repr(value)
    if isinstance(value, (list, dict)) or value is None:
        return json.dumps(value)
    return str(value)


def read_value(text: str, kind: str):
    """The value of ``text`` for a field of type ``kind`` (``field_type``).
    Raises ValueError saying what is wrong."""
    stripped = text.strip()
    if kind == "text":
        return text
    if kind == "bool":
        if stripped.lower() in ("yes", "true", "on", "1"):
            return True
        if stripped.lower() in ("no", "false", "off", "0"):
            return False
        raise ValueError(f"'{text}' is not yes or no")
    if kind == "number":
        if not stripped:
            raise ValueError("give a number")
        try:
            return float(stripped)
        except ValueError:
            raise ValueError(f"'{text}' is not a number") from None
    try:  # a list, or a field of a type not known: JSON (a number, true, "text" ...)
        return json.loads(stripped)
    except json.JSONDecodeError:
        if kind == "list":
            raise ValueError(f"'{text}' is not a list such as [1, 2]") from None
        return text


class _OverrideRow:
    """The widgets of one override: the parameter, its path (Other), the value, the model's value, Remove."""

    def __init__(self, editor: CaseOverridesEditor) -> None:
        self.parameter = ComboBox()
        self.parameter.setToolTip("The parameter the case changes (its path on hover)")
        self.path = QLineEdit()
        self.path.setPlaceholderText("path, such as environment.albedo")
        self.path.setToolTip("The parameter's path: kind[name].field, or environment.field")
        self.value = QLineEdit()
        self.value.setFont(numeric_font())
        self.model_value = set_role(QLabel(""), tone="secondary")
        self.model_value.setFont(numeric_font())
        self.remove = QPushButton("Remove")
        self.remove.setToolTip("Remove this override: the case keeps the model's value.")
        self.parameter.activated.connect(lambda _index: editor.parameter_picked(self))
        self.path.editingFinished.connect(editor.write)
        self.value.textEdited.connect(lambda _text: editor.write())
        self.remove.clicked.connect(lambda: editor.remove_row(self))

    def widgets(self) -> tuple:
        return (self.parameter, self.path, self.value, self.model_value, self.remove)

    def chosen_path(self) -> str:
        data = self.parameter.currentData()
        return (data if data is not None else self.path.text()).strip()


class CaseOverridesEditor(QWidget):
    """The overrides of the case selected in ``table`` (the Cases
    RecordTable), on the page under it. ``base()`` is the thermal model a
    case changes (None while a cell of it does not read)."""

    changed = Signal()

    def __init__(self, table, base: Callable[[], object], parent=None) -> None:
        super().__init__(parent)
        self.table = table
        self._base = base
        self._row = -1
        self._written = None  # the cell's text this editor wrote last: no reload for it
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["sm"], 0, 0)
        self.title = set_role(QLabel(""), role="heading")
        layout.addWidget(self.title)
        self.note = set_role(QLabel("Each override sets one parameter for this case; the rest keeps the model's "
                                    "value and the preset's environment."), tone="secondary")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        self.grid = QGridLayout()
        for column, heading in enumerate(("Parameter", "", "Value in this case", "Model's value")):
            self.grid.addWidget(set_role(QLabel(heading), tone="secondary"), 0, column)
        self.grid.setColumnStretch(0, 1)
        layout.addLayout(self.grid)
        self.rows: list[_OverrideRow] = []
        self.add_button = QPushButton("Add override")
        self.add_button.setToolTip("Add an override of the first parameter the case does not change yet.")
        self.add_button.clicked.connect(lambda: self.add_row())
        row = QHBoxLayout()
        row.addWidget(self.add_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        table.selectionModel().currentRowChanged.connect(lambda _current, _previous: self.load())
        table.selectionModel().selectionChanged.connect(lambda *_args: self.load())
        table.model_.edited.connect(self.load)
        self.load()

    # -- the case shown ---------------------------------------------------------------------------
    def _cell_column(self) -> int:
        return self.table.column("overrides")

    def load(self) -> None:
        """Show the selected case's overrides (no case selected: the editor hides)."""
        row = self.table.current_row()
        if not 0 <= row < self.table.row_count():
            self._row = -1
            self.hide()
            return
        self.show()
        name = self.table.cell(row, self.table.column("name")) or f"case {row + 1}"
        preset = self.table.cell(row, self.table.column("preset"))
        self.title.setText(f"Overrides of case {name}" + (f" (preset {preset})" if preset else ""))
        text = self.table.cell(row, self._cell_column())
        if row == self._row and text == self._written:
            return  # this editor's own change: the rows are already right
        self._row = row
        self._written = text
        while self.rows:
            self._drop(self.rows[0])
        try:
            overrides = json.loads(text) if text else {}
        except json.JSONDecodeError as exc:
            self.status_label.setText(f"The overrides do not read as JSON ({exc}): add them again here.")
            return
        if not isinstance(overrides, dict):
            self.status_label.setText("The overrides are not a set of parameters: add them again here.")
            return
        for path, value in overrides.items():
            self.add_row(path, value, write=False)
        self.status_label.setText("" if overrides else "No override: the case is its preset alone.")

    # -- rows -------------------------------------------------------------------------------------
    def _parameters(self) -> list[str]:
        return case_parameters(self._base())

    def add_row(self, path: str | None = None, value=None, write: bool = True) -> _OverrideRow:
        """Add an override of ``path`` (by default the first parameter not yet
        overridden, at the model's value)."""
        base = self._base()
        paths = self._parameters()
        if path is None:
            taken = {row.chosen_path() for row in self.rows}
            path = next((p for p in paths if p not in taken), "")
            value = self._model_value(base, path)
        row = _OverrideRow(self)
        for p in paths:
            row.parameter.addItem(override_label(p), p)
            row.parameter.setItemData(row.parameter.count() - 1, p, Qt.ItemDataRole.ToolTipRole)
        row.parameter.addItem(OTHER_PARAMETER, None)
        index = row.parameter.findData(path)
        row.parameter.setCurrentIndex(index if index >= 0 else row.parameter.count() - 1)
        row.path.setText(path)
        row.path.setVisible(index < 0)
        row.value.setText("" if value is None else value_text(value))
        at = len(self.rows) + 1
        for column, widget in enumerate(row.widgets()):
            self.grid.addWidget(widget, at, column)
        self.rows.append(row)
        self._show_model_value(row)
        if write:
            self.write()
        return row

    def remove_row(self, row: _OverrideRow) -> None:
        self._drop(row)
        for at, entry in enumerate(self.rows, start=1):
            for column, widget in enumerate(entry.widgets()):
                self.grid.addWidget(widget, at, column)
        self.write()

    def _drop(self, row: _OverrideRow) -> None:
        self.rows.remove(row)
        for widget in row.widgets():
            self.grid.removeWidget(widget)
            widget.deleteLater()

    def parameter_picked(self, row: _OverrideRow) -> None:
        """A parameter picked: Other shows the path field; a listed one takes the model's value to start from."""
        other = row.parameter.currentData() is None
        row.path.setVisible(other)
        if not other:
            row.path.setText(row.chosen_path())
            value = self._model_value(self._base(), row.chosen_path())
            row.value.setText("" if value is None else value_text(value))
        self._show_model_value(row)
        self.write()

    @staticmethod
    def _model_value(base, path: str):
        if base is None or not path:
            return None
        try:
            record, name = resolve_value_path(base, path)
        except ValueError:
            return None
        return getattr(record, name)

    def _show_model_value(self, row: _OverrideRow) -> None:
        base = self._base()
        try:
            record, name = resolve_value_path(base, row.chosen_path()) if base is not None else (None, "")
        except ValueError:
            row.model_value.setText("no such parameter")
            return
        value = getattr(record, name) if record is not None else None
        if record is None:
            row.model_value.setText("")
        elif value is None:
            row.model_value.setText("not set (computed or the preset's)")
        else:
            row.model_value.setText(value_text(value))

    # -- the overrides ------------------------------------------------------------------------------
    def overrides(self) -> dict:
        """The overrides the rows give. Raises ValueError naming the row that is wrong."""
        base = self._base()
        out: dict = {}
        for number, row in enumerate(self.rows, start=1):
            path = row.chosen_path()
            if not path:
                raise ValueError(f"Override {number}: give the parameter's path.")
            if path in out:
                raise ValueError(f"Override {number}: {override_label(path)} is overridden twice.")
            try:
                kind = field_type(base, path)
            except ValueError as exc:
                raise ValueError(f"Override {number}: {exc}.") from None
            try:
                out[path] = read_value(row.value.text(), kind)
            except ValueError as exc:
                raise ValueError(f"Override {number} ({override_label(path)}): {exc}.") from None
        if base is not None:
            from ..thermal import cases

            try:
                cases.apply(base, out)
            except cases.CaseError as exc:
                raise ValueError(str(exc)) from None
        return out

    def write(self) -> None:
        """Write the overrides to the case's cell when they are valid; else say which row is wrong."""
        for row in self.rows:
            self._show_model_value(row)
        if not 0 <= self._row < self.table.row_count():
            return
        try:
            overrides = self.overrides()
        except ValueError as exc:
            self.status_label.setText(f"{exc} The case keeps its last valid overrides until then.")
            return
        self.status_label.setText("" if overrides else "No override: the case is its preset alone.")
        text = json.dumps(overrides) if overrides else ""
        self._written = text
        self.table.set_cell(self._row, self._cell_column(), text)
        self.changed.emit()
