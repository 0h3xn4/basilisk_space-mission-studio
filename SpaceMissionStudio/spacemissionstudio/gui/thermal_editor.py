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
"""The spacecraft editor's Thermal model group (3D model tab): the
spacecraft's ``thermal`` section (``schema.thermal.ThermalConfig``) as one
table per kind of record, built on the 3D model (decision T-32).

Each table edits a list of records of one dataclass; a cell holds text and
is read by its column's kind (a number, an optional number, a list of names
"a, b", a range "low, high", JSON). The environment and the solver are
one-row tables. **Generate from the 3D model** fills the tables with a
node per part, its faces and the conductors between parts in contact
(``thermal.generate``); **Conductance** computes the selected conductor's
value from its inputs (``thermal.conductors``). The JSON view edits the
same section. Checked: the spacecraft keeps a thermal model; unchecked:
none.

The tables are the editable model/view grid of the GUI (a
``QAbstractTableModel`` with ``ItemIsEditable``, as Budgets' tables): no grid
lines, numbers right-aligned in tabular figures, each table as tall as its
rows and its columns fitted to the page, so the page never scrolls sideways
(UI audit UI-13). The kinds of record are six tabs that fit the page at
1280 x 720: Nodes, Faces, Couplings (conductors, heat pipes, radiative
links), Heat loads (dissipation, heaters), Cases (the cases and the thermal
Monte Carlo) and Solver (the environment and the solver).

A heading is never cut (UI audit B9): a column is at least as wide as its
heading, which is short, with its unit ("C [J/K]"), and names the field in
full on hover (``_HEADING_TIPS``). A table whose headings do not fit the
page (the conductors and the nodes, with the Inspector open at 1280 px)
scrolls sideways itself; the page never does."""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ..schema import thermal as thermal_schema
from .data_table import fit_widths
from .field_paths import tag
from .theme import ROW_HEIGHT, SPACE, numeric_font, set_role
from .widgets import ComboBox, EmptyStack, EmptyState, TabWidget

# Column kinds: "s" text, "f" number, "f?" number or blank, "i" whole number, "b" yes/no, "L" names "a, b",
# "R?" a range "low, high" or blank, "R" a range, "J" JSON or blank.
# A heading is short, with its unit; _HEADING_TIPS names it in full on hover (UI audit B9).
_NODE = (("name", "Name", "s"), ("parts", "Parts", "L"), ("capacitance_j_k", "C [J/K]", "f?"),
         ("mass_kg", "Mass [kg]", "f?"), ("specific_heat_j_kg_k", "cp [J/(kg·K)]", "f?"),
         ("material", "Material", "s"), ("specific_heat_table", "cp(T)", "J"),
         ("operating_c", "Operating [°C]", "R?"),
         ("survival_c", "Survival [°C]", "R?"), ("initial_c", "Initial [°C]", "f?"))
_FACE = (("part", "Part", "s"), ("face", "Face", "s"), ("node", "Node", "s"), ("coating", "Coating", "s"),
         ("absorptance", "Absorptance", "f?"), ("emissivity", "Emissivity", "f?"),
         ("mli_effective_emittance", "MLI e*", "f?"), ("radiator", "Radiator", "b"))
_CONDUCTOR = (("name", "Name", "s"), ("a", "Node a", "s"), ("b", "Node b", "s"), ("kind", "Kind", "s"),
              ("conductance_w_k", "G [W/K]", "f?"), ("material", "Material", "s"),
              ("conductivity_w_m_k", "k [W/(m·K)]", "f?"), ("length_m", "L [m]", "f?"),
              ("section_m2", "A [m²]", "f?"), ("contact_area_m2", "Ac [m²]", "f?"),
              ("contact_coefficient_w_m2_k", "hc [W/(m²·K)]", "f?"),
              ("conductivity_table", "k(T)", "J"))
_HEAT_PIPE = (("name", "Name", "s"), ("a", "Node a", "s"), ("b", "Node b", "s"),
              ("conductance_w_k", "G [W/K]", "f"), ("operating_c", "Operating [°C]", "R"),
              ("off_conductance_w_k", "G off [W/K]", "f"))
_LINK = (("name", "Name", "s"), ("a", "Node a", "s"), ("b", "Node b", "s"),
         ("effective_area_m2", "ε·A·F [m²]", "f"))
_DISSIPATION = (("name", "Name", "s"), ("node", "Node", "s"), ("power_w", "Power [W]", "f?"),
                ("source", "Power-budget load", "s"))
_HEATER = (("name", "Name", "s"), ("node", "Node", "s"), ("power_w", "Power [W]", "f"), ("on_c", "On below [°C]", "f"),
           ("off_c", "Off above [°C]", "f"), ("enabled", "Enabled", "b"))
_CASE = (("name", "Name", "s"), ("preset", "Preset", "s"), ("overrides", "Overrides (JSON)", "J"))
_ENVIRONMENT = (("solar_flux_w_m2", "Solar flux at 1 AU [W/m²]", "f?"), ("albedo", "Albedo", "f?"),
                ("planet_ir_w_m2", "Planet IR [W/m²]", "f?"), ("albedo_model", "Albedo model", "s"))
_MONTE_CARLO = (("runs", "Runs", "i"), ("seed", "Seed", "i"), ("case", "Case", "s"),
                ("confidence", "Confidence [-]", "f?"))
_DISPERSION = (("path", "Parameter path", "s"), ("sigma", "σ or half-width", "f"),
               ("distribution", "Distribution", "s"), ("relative", "Relative", "b"))
_SOLVER = (("time_step_s", "Time step [s]", "f"), ("start", "Start", "s"), ("tolerance_k", "Tolerance [K]", "f"),
           ("max_orbits", "Max orbits", "i"), ("initial_c", "Initial [°C]", "f?"))
# A heading's full name, on hover (UI audit B9); a heading not listed is its own.
_HEADING_TIPS = {
    "Confidence [-]": ("Confidence [-]: the confidence of the upper bound on the probability that a run leaves a "
                       "node's operating or survival range, between 0 and 1 (blank: counts and the estimate only)"),
    "C [J/K]": "C [J/K]: the capacitance (blank: mass × specific heat)",
    "cp [J/(kg·K)]": "cp [J/(kg·K)]: the specific heat",
    "cp(T)": "cp(T): the specific heat by temperature, as JSON [[°C, J/(kg·K)], ...]",
    "Operating [°C]": "Operating [°C]: the operating range, 'lowest, highest'",
    "Survival [°C]": "Survival [°C]: the survival range, 'lowest, highest'",
    "MLI e*": "MLI e*: the effective emittance of a multi-layer insulation blanket on the face",
    "G [W/K]": "G [W/K]: the conductance",
    "k [W/(m·K)]": "k [W/(m·K)]: the material's thermal conductivity",
    "L [m]": "L [m]: the length",
    "A [m²]": "A [m²]: the cross-section",
    "Ac [m²]": "Ac [m²]: the contact area",
    "hc [W/(m²·K)]": "hc [W/(m²·K)]: the contact coefficient",
    "k(T)": "k(T): the conductivity by temperature, as JSON [[°C, W/(m·K)], ...]",
    "G off [W/K]": "G off [W/K]: the conductance outside the operating range",
    "ε·A·F [m²]": "ε·A·F [m²]: the effective area (emittance, area and view factor)",
    "σ or half-width": "σ or half-width: the sigma of a normal distribution, or the half-width of a uniform one",
    "Tolerance [K]": "Tolerance [K]: the periodic tolerance (the change over an orbit that ends the solve)",
}

# What Add puts in a new row (decision FA-28): a row that validates, with a free name, the first nodes, and a
# value for each number its kind needs. The values are small and plain; the user types the real ones.
_NEW_NAMES = {"nodes": "node", "conductors": "conductor", "heat_pipes": "heat pipe", "radiative_links": "link",
              "dissipations": "dissipation", "heaters": "heater", "cases": "case"}
_NEW_CAPACITANCE_J_K = 1000.0  # [J/K] about 1 kg of aluminium
_NEW_CONDUCTANCE_W_K = 0.1  # [W/K] a bolted joint of a small unit
_NEW_HEAT_PIPE_W_K = 1.0  # [W/K] while operating (the schema's off value and operating range)
_NEW_LINK_M2 = 0.01  # [m^2] effective area
_NEW_HEATER_C = (0.0, 5.0)  # [degC] on below, off above; 0 W until the power is typed
_NEW_DISPERSION_SIGMA = 0.1  # [-] relative, normal
_NEW_DISPERSION_PATHS = ("environment.solar_flux_w_m2", "environment.planet_ir_w_m2")
# A row's noun on its Add and Remove buttons ("Add heat pipe"): a tab holds several tables.
_ROW_NOUNS = {"nodes": "node", "faces": "face", "conductors": "conductor", "heat_pipes": "heat pipe",
              "radiative_links": "radiative link", "dissipations": "dissipation", "heaters": "heater",
              "cases": "case", "monte_carlo": "dispersion"}
_ADD_TIPS = {
    "nodes": "Add a node with a free name, no part and a capacitance of 1000 J/K.",
    "faces": "Add a face entry: the first part and face of the 3D model that has none, on the part's node.",
    "conductors": "Add a conductor of kind 'value', 0.1 W/K, between the first two nodes.",
    "heat_pipes": "Add a heat pipe of 1 W/K between the first two nodes.",
    "radiative_links": "Add a radiative link of 0.01 m² between the first two nodes.",
    "dissipations": "Add a dissipation of 0 W on the first node.",
    "heaters": "Add a heater of 0 W on the first node, on below 0 °C and off above 5 °C.",
    "cases": "Add a case: a preset not yet used (nominal, hot, cold), else a nominal case with a free name.",
    "monte_carlo": "Add a dispersion of 10 % (normal) of a parameter not yet drawn.",
}

TABLES = (("nodes", "Nodes", thermal_schema.ThermalNodeConfig, _NODE),
          ("faces", "Faces", thermal_schema.ThermalFaceConfig, _FACE),
          ("conductors", "Conductors", thermal_schema.ThermalConductorConfig, _CONDUCTOR),
          ("heat_pipes", "Heat pipes", thermal_schema.ThermalHeatPipeConfig, _HEAT_PIPE),
          ("radiative_links", "Radiative links", thermal_schema.ThermalRadiativeLinkConfig, _LINK),
          ("dissipations", "Dissipation", thermal_schema.ThermalDissipationConfig, _DISSIPATION),
          ("heaters", "Heaters", thermal_schema.ThermalHeaterConfig, _HEATER),
          ("cases", "Cases", thermal_schema.ThermalCaseConfig, _CASE))
# The tabs (UI audit UI-13): six that fit the page at 1280 x 720, not one per kind of record (ten, cut).
TAB_OF = {"nodes": "Nodes", "faces": "Faces", "conductors": "Couplings", "heat_pipes": "Couplings",
          "radiative_links": "Couplings", "dissipations": "Heat loads", "heaters": "Heat loads", "cases": "Cases",
          "monte_carlo": "Cases", "environment": "Solver", "solver": "Solver"}
TAB_TITLES = ("Nodes", "Faces", "Couplings", "Heat loads", "Cases", "Solver")
_NUMERIC_KINDS = ("f", "f?", "i")
_TIPS = {
    "nodes": "One isothermal node per row: the parts it is made of, and its capacitance (or mass and specific heat, "
             "or the material's). Ranges are 'lowest, highest'.",
    "faces": "Optics per face ('part', face blank for all of the part's faces): a coating from the library or the "
             "model, or absorptance and emissivity; MLI e* puts a blanket on it; a radiator is reported.",
    "conductors": "Kind 'value' (the conductance), 'material' (k, length, section: k·A/L) or 'contact' (area × "
                  "coefficient). Select a row and press Conductance to see the value.",
    "heat_pipes": "High conductance within its operating range, the small one outside it.",
    "radiative_links": "An optional radiative exchange between two nodes (effective area, view factor included).",
    "dissipations": "Heat a node dissipates: a constant power, or a load of the power budget by name.",
    "heaters": "Thermostatic heaters: on below 'on', off above 'off'. Run › Thermal sizes them for the cold case.",
    "cases": "Cases with a preset (nominal, hot, cold) and overrides by path, e.g. {\"environment.albedo\": 0.3}. "
             "None: nominal, hot and cold.",
}


def _text(value, kind: str) -> str:
    if value is None:
        return ""
    if kind == "b":
        return "yes" if value else "no"
    if kind in ("L", "R", "R?"):
        return ", ".join(_number(v) for v in value)
    if kind == "J":
        return "" if value in ({}, []) else json.dumps(value)
    return _number(value)


def _number(value) -> str:
    """Floats as the shortest text that reads back the same (an edit
    round-trips every value exactly)."""
    if isinstance(value, float):
        return repr(int(value)) if value.is_integer() and abs(value) < 1e15 else repr(value)
    return str(value)


def _read(text: str, kind: str, where: str):
    text = text.strip()
    try:
        if kind == "s":
            return text
        if kind == "b":
            if text.lower() in ("yes", "true", "1", "on"):
                return True
            if text.lower() in ("", "no", "false", "0", "off"):
                return False
            raise ValueError(f"'{text}' is not yes or no")
        if kind == "L":
            return [name.strip() for name in text.split(",") if name.strip()]
        if kind == "J":
            return json.loads(text) if text else None
        if not text:
            if kind.endswith("?"):
                return None
            raise ValueError("a value is needed")
        if kind == "i":
            return int(text)
        if kind in ("R", "R?"):
            values = [float(v) for v in text.split(",")]
            if len(values) != 2:
                raise ValueError("give 'lowest, highest'")
            return values
        return float(text)
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"thermal.{where}: {exc}") from exc


def _note(text: str) -> QLabel:
    label = set_role(QLabel(text), tone="secondary")
    label.setWordWrap(True)
    return label


class RecordModel(QAbstractTableModel):
    """The cells of a :class:`RecordTable`: one row of text per record,
    edited in place (``ItemIsEditable``) and read by the column's kind."""

    def __init__(self, columns, parent=None) -> None:
        super().__init__(parent)
        self.columns = columns
        self.rows: list[list[str]] = []
        self._numeric_font = numeric_font()

    def rowCount(self, parent=None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def columnCount(self, parent=None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(self.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        text = self.rows[index.row()][index.column()]
        numeric = self.columns[index.column()][2] in _NUMERIC_KINDS
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return text
        if role == Qt.ItemDataRole.ToolTipRole:
            return text or None  # the whole value when the column is narrow
        if numeric and role == Qt.ItemDataRole.TextAlignmentRole:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if numeric and role == Qt.ItemDataRole.FontRole:
            return self._numeric_font
        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802 -- Qt API name
        if orientation != Qt.Orientation.Horizontal or not 0 <= section < len(self.columns):
            return None
        _name, label, kind = self.columns[section]
        if role == Qt.ItemDataRole.DisplayRole:
            return label
        if role == Qt.ItemDataRole.ToolTipRole:
            return _HEADING_TIPS.get(label, label)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int((Qt.AlignmentFlag.AlignRight if kind in _NUMERIC_KINDS else Qt.AlignmentFlag.AlignLeft)
                       | Qt.AlignmentFlag.AlignVCenter)
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole) -> bool:  # noqa: N802 -- Qt API name
        if not index.isValid() or role != Qt.ItemDataRole.EditRole:
            return False
        text = "" if value is None else str(value)
        if self.rows[index.row()][index.column()] == text:
            return False
        self.rows[index.row()][index.column()] = text
        self.dataChanged.emit(index, index)
        return True

    def set_rows(self, rows: list[list[str]]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def append(self, row: list[str]) -> None:
        self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows))
        self.rows.append(row)
        self.endInsertRows()

    def remove(self, row: int) -> None:
        self.beginRemoveRows(QModelIndex(), row, row)
        del self.rows[row]
        self.endRemoveRows()


class _ChoiceDelegate(QStyledItemDelegate):
    """A cell with known values (a kind, a node, a material, yes or no): its editor offers them, and
    still takes a name typed (FA-25: a choice field offers its values; the cells were free text)."""

    def __init__(self, choices: Callable[[int], list], parent=None) -> None:
        super().__init__(parent)
        self._choices = choices  # row -> the values offered

    def createEditor(self, parent, option, index):  # noqa: N802 -- Qt API name
        combo = ComboBox(parent)
        combo.setEditable(True)
        combo.addItems([str(value) for value in self._choices(index.row())])
        return combo

    def setEditorData(self, editor, index) -> None:  # noqa: N802 -- Qt API name
        text = str(index.data(Qt.ItemDataRole.EditRole) or "")
        found = editor.findText(text)
        if found >= 0:
            editor.setCurrentIndex(found)
        else:
            editor.setEditText(text)

    def setModelData(self, editor, model, index) -> None:  # noqa: N802 -- Qt API name
        model.setData(index, editor.currentText())


class RecordTable(QTableView):
    """A list of records of one dataclass, a row each, edited in place.
    Its columns share the page's width (a long value elided, whole on
    hover; UI audit UI-13); a column is never narrower than its heading
    (UI audit B9), so a table whose headings do not fit the page scrolls
    sideways itself."""

    _COLUMN_MAX_PX = 15 * SPACE["lg"]  # [px] the widest a column starts, before it is fitted to the page
    _COLUMN_MIN_PX = SPACE["xxl"] + SPACE["sm"]  # [px] the narrowest a column is fitted to

    def __init__(self, cls, columns, records=(), fixed_rows: bool = False, parent=None):
        super().__init__(parent)
        self.cls, self.columns, self.fixed_rows = cls, columns, fixed_rows
        self.model_ = RecordModel(columns, self)
        self.setModel(self.model_)
        self.setShowGrid(False)  # surfaces, not lines
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
                             | QAbstractItemView.EditTrigger.AnyKeyPressed
                             | QAbstractItemView.EditTrigger.SelectedClicked)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)  # only when its headings do not fit
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # as tall as its rows
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setTextElideMode(Qt.TextElideMode.ElideRight)
        for signal in (self.model_.modelReset, self.model_.rowsInserted, self.model_.rowsRemoved,
                       self.model_.dataChanged):
            signal.connect(self._fit)
        self._delegates: list = []  # kept: a view does not own its delegates
        for column, (name, _label, kind) in enumerate(columns):
            if kind == "b":
                self.set_choices(name, lambda _row: ["yes", "no"])
        self.set_records(records)

    def set_choices(self, name: str, choices: Callable[[int], list]) -> None:
        """The cells of column ``name`` offer ``choices(row)``."""
        column = next(i for i, (field, _label, _kind) in enumerate(self.columns) if field == name)
        delegate = _ChoiceDelegate(choices, self)
        self._delegates.append(delegate)
        self.setItemDelegateForColumn(column, delegate)

    def column_texts(self, name: str) -> list[str]:
        """The texts of column ``name``, row by row."""
        column = next(i for i, (field, _label, _kind) in enumerate(self.columns) if field == name)
        return [row[column] for row in self.model_.rows]

    # -- the records ------------------------------------------------------------------------------
    def set_records(self, records) -> None:
        self.model_.set_rows([self._texts(record) for record in records])

    def add_record(self, record=None) -> None:
        self.model_.append(self._texts(record))

    def _texts(self, record) -> list[str]:
        return [_text(getattr(record, name) if record is not None else None, kind)
                for name, _label, kind in self.columns]

    def records(self, where: str) -> list:
        out = []
        for row, texts in enumerate(self.model_.rows):
            values = {}
            for (name, _label, kind), text in zip(self.columns, texts):
                value = _read(text, kind, f"{where}[{row}].{name}")
                if value is not None or kind.endswith("?"):  # blank JSON: the field's default
                    values[name] = value
            try:
                out.append(self.cls(**values))
            except TypeError as exc:
                raise ValueError(f"thermal.{where}[{row}]: {exc}") from exc
        return out

    # -- cells and rows, for the group and for tests -----------------------------------------
    def row_count(self) -> int:
        return self.model_.rowCount()

    def cell(self, row: int, column: int) -> str:
        return self.model_.rows[row][column]

    def set_cell(self, row: int, column: int, text: str) -> None:
        """Set a cell as an edit in it does."""
        self.model_.setData(self.model_.index(row, column), text)

    def current_row(self) -> int:
        """The selected row, else the row of the current cell, or -1. A header that moves the current
        cell clears the selection: Remove then takes the current row (FA-28)."""
        rows = self.selectionModel().selectedRows()
        if rows:
            return rows[0].row()
        current = self.currentIndex()
        return current.row() if current.isValid() else -1

    def set_current_row(self, row: int) -> None:
        self.selectRow(row)

    def remove_current(self) -> None:
        """Remove the selected row, if there is one."""
        row = self.current_row()
        if row >= 0:
            self.model_.remove(row)

    # -- its size ---------------------------------------------------------------------------------
    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self._fit()

    def _widths(self, column: int) -> tuple[int, int]:
        """[px] what column ``column`` needs for its heading (the floor it
        is never narrower than), and for its widest cell too."""
        padding = 2 * SPACE["md"]
        # The heading's own size, as the style draws it (the style sheet's font and padding, the header's margins).
        heading = max(self.horizontalHeader().sectionSizeHint(column), self._COLUMN_MIN_PX)
        cells = max([self.fontMetrics().horizontalAdvance(row[column]) for row in self.model_.rows] + [0]) + padding
        return heading, max(heading, min(cells, self._COLUMN_MAX_PX))

    def _fit(self, *_args) -> None:
        """The columns fitted to the page's width (``data_table.fit_widths``):
        each as wide as its heading and cells need when they all fit (the
        last takes what is left); else the longest values are elided
        (whole on hover); a heading is never cut, so a table whose headings
        do not fit scrolls sideways, every value whole. The height follows
        the rows, and the scroll bar when it shows."""
        room = self.viewport().width()
        if room > 0 and self.columns:
            pairs = [self._widths(c) for c in range(len(self.columns))]
            widths = fit_widths([w for _h, w in pairs], [h for h, _w in pairs], room)
            for column, width in enumerate(widths):
                self.setColumnWidth(column, max(1, width))
        header = self.horizontalHeader()
        height = header.sizeHint().height() + self.model_.rowCount() * ROW_HEIGHT + 2 * self.frameWidth()
        if room > 0 and header.length() > room:
            height += self.horizontalScrollBar().sizeHint().height()
        self.setFixedHeight(height)


def _section(title: str) -> QLabel:
    return set_role(QLabel(title), role="heading")


class ThermalGroup(QGroupBox):
    """The thermal model of one spacecraft."""

    def __init__(self, config: thermal_schema.ThermalConfig | None,
                 spacecraft_provider: Callable[[], object] | None = None,
                 base_dir_provider: Callable[[], object] | None = None, parent=None):
        super().__init__("Thermal model", parent)
        self.setCheckable(True)
        self.setChecked(config is not None)
        self.setToolTip("A lumped-parameter thermal model on the 3D model's parts, solved after a run in "
                        "Run › Thermal (user manual, chapter 15, \"Thermal analysis\").")
        self._spacecraft_provider = spacecraft_provider
        self._base_dir_provider = base_dir_provider
        self._version = config.version if config is not None else thermal_schema.THERMAL_VERSION
        c = config or thermal_schema.ThermalConfig()
        layout = QVBoxLayout(self)
        buttons = QHBoxLayout()
        self.generate_button = QPushButton("Generate from the 3D model")
        self.generate_button.setToolTip("A node per part with its mass, every face with its material's optics, and "
                                        "a contact conductor between parts that touch (thermal.generate).")
        self.generate_button.clicked.connect(self._on_generate)
        buttons.addWidget(self.generate_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self.tabs = TabWidget()
        self.tabs.setDocumentMode(True)
        self.pages: dict[str, QWidget] = {}  # tab title -> its page
        for title in TAB_TITLES:
            page = QWidget()
            page_layout = QVBoxLayout(page)
            page_layout.setContentsMargins(0, SPACE["md"], 0, 0)
            page_layout.setSpacing(SPACE["sm"])
            self.tabs.addTab(page, title)
            self.pages[title] = page
        self.tables: dict[str, RecordTable] = {}
        self.stacks: dict[str, EmptyStack] = {}  # each list's table, or its empty state
        for key, title, cls, columns in TABLES:
            page_layout = self.pages[TAB_OF[key]].layout()
            if TAB_OF[key] != title:  # a tab of several kinds: each under its heading
                page_layout.addWidget(_section(title))
            page_layout.addWidget(_note(_TIPS[key]))
            table = RecordTable(cls, columns, getattr(c, key))
            self.tables[key] = table
            add = QPushButton(f"Add {_ROW_NOUNS[key]}")
            add.setToolTip(_ADD_TIPS[key])
            add.clicked.connect(lambda _checked=False, k=key: self.add_row(k))
            remove = QPushButton(f"Remove {_ROW_NOUNS[key]}")
            remove.setToolTip("Remove the selected row.")
            remove.clicked.connect(lambda _checked=False, t=table: t.remove_current())
            page_layout.addWidget(self._listed(key, table, title, add, remove))
            for widget in (table, add, remove):  # the list's field (gui.field_paths; the group is "thermal")
                tag(widget, key)
            row = QHBoxLayout()
            row.addWidget(add)
            row.addWidget(remove)
            if key == "conductors":
                self.conductance_button = QPushButton("Conductance")
                self.conductance_button.setToolTip("The selected conductor's conductance from its inputs")
                self.conductance_button.clicked.connect(self._on_conductance)
                row.addWidget(self.conductance_button)
                self.conductance_label = set_role(QLabel(""), tone="secondary")
                row.addWidget(self.conductance_label, 1)
                self.stacks[key].hide_while_empty(add, remove, self.conductance_button)
            row.addStretch(1)
            page_layout.addLayout(row)
        cases = self.pages["Cases"].layout()
        cases.addWidget(_section("Monte Carlo"))
        cases.addWidget(_note("Thermal Monte Carlo (Run › Thermal › Monte Carlo...): the runs, the seed (the "
                              "same seed, the same draws), the case, and the parameters it draws by path. "
                              "No dispersion: no Monte Carlo."))
        mc = c.monte_carlo or thermal_schema.ThermalMonteCarloConfig()
        self.monte_carlo_table = RecordTable(thermal_schema.ThermalMonteCarloConfig, _MONTE_CARLO, [mc],
                                             fixed_rows=True)
        cases.addWidget(self.monte_carlo_table)
        self.dispersion_table = RecordTable(thermal_schema.ThermalDispersionConfig, _DISPERSION, mc.dispersions)
        add = QPushButton(f"Add {_ROW_NOUNS['monte_carlo']}")
        add.setToolTip(_ADD_TIPS["monte_carlo"])
        add.clicked.connect(lambda: self.add_row("monte_carlo"))
        remove = QPushButton(f"Remove {_ROW_NOUNS['monte_carlo']}")
        remove.setToolTip("Remove the selected row.")
        remove.clicked.connect(self.dispersion_table.remove_current)
        cases.addWidget(self._listed("monte_carlo", self.dispersion_table, "Dispersions", add, remove))
        row = QHBoxLayout()
        row.addWidget(add)
        row.addWidget(remove)
        row.addStretch(1)
        cases.addLayout(row)
        for widget in (self.monte_carlo_table, add, remove):  # a dispersion may add the Monte Carlo record
            tag(widget, "monte_carlo")
        tag(self.dispersion_table, "monte_carlo.dispersions")
        solver = self.pages["Solver"].layout()
        solver.addWidget(_section("Environment"))
        solver.addWidget(_note("Blank: the run's own, by the central body and the orbit's inclination band."))
        self.environment_table = RecordTable(thermal_schema.ThermalEnvironmentConfig, _ENVIRONMENT, [c.environment],
                                             fixed_rows=True)
        solver.addWidget(self.environment_table)
        solver.addWidget(_section("Solver"))
        solver.addWidget(_note("Start 'periodic' (repeats orbits until they repeat) or 'fixed' (from the initial "
                               "temperatures)."))
        self.solver_table = RecordTable(thermal_schema.ThermalSolverConfig, _SOLVER, [c.solver], fixed_rows=True)
        tag(self.environment_table, "environment")
        tag(self.solver_table, "solver")
        solver.addWidget(self.solver_table)
        for page in self.pages.values():
            page.layout().addStretch(1)
        layout.addWidget(self.tabs)
        self._offer_choices()
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

    def _offer_choices(self) -> None:
        """The cells that name a kind, a node, a part, a face, a material or a power load offer the names
        there are: the schema's kinds, this model's nodes, and the 3D model's parts and faces and the
        materials of the library and the model (``thermal.context_for``)."""
        def nodes(blank: bool = False):
            return lambda _row: ([""] if blank else []) + self.tables["nodes"].column_texts("name")

        context = self._context

        def parts(_row):
            found = context()
            return sorted(found.parts) if found is not None else []

        def faces(row):
            found = context()
            part = self.tables["faces"].column_texts("part")[row]
            return [""] + list((found.parts.get(part) or ()) if found is not None else ())

        def materials(_row):
            found = context()
            return [""] + (sorted(found.materials) if found is not None else [])

        def loads(_row):
            found = context()
            return [""] + list(found.power_loads if found is not None else ())

        tables = self.tables
        for key in ("conductors", "heat_pipes", "radiative_links"):
            tables[key].set_choices("a", nodes())
            tables[key].set_choices("b", nodes())
        for key in ("dissipations", "heaters"):
            tables[key].set_choices("node", nodes())
        tables["faces"].set_choices("node", nodes(blank=True))
        tables["faces"].set_choices("part", parts)
        tables["faces"].set_choices("face", faces)
        tables["faces"].set_choices("coating", materials)
        tables["nodes"].set_choices("material", materials)
        tables["conductors"].set_choices("material", materials)
        tables["conductors"].set_choices("kind", lambda _row: list(thermal_schema.CONDUCTOR_KINDS))
        tables["dissipations"].set_choices("source", loads)
        tables["cases"].set_choices("preset", lambda _row: list(thermal_schema.CASE_PRESETS))
        self.environment_table.set_choices("albedo_model", lambda _row: list(thermal_schema.ALBEDO_MODELS))
        self.solver_table.set_choices("start", lambda _row: list(thermal_schema.START_MODES))
        self.dispersion_table.set_choices("distribution", lambda _row: list(thermal_schema.DISTRIBUTIONS))
        self.monte_carlo_table.set_choices("case", lambda _row: (
            [name for name in tables["cases"].column_texts("name") if name]
            or [preset for preset in thermal_schema.CASE_PRESETS if preset]))

    # -- a new row ------------------------------------------------------------------------------
    def add_row(self, key: str) -> None:
        """Add a row to table ``key`` ("nodes" ... "cases", or "monte_carlo" for a dispersion) that
        validates (decision FA-28), or say in the status line why there is none."""
        try:
            record = self.new_record(key)
        except ValueError as exc:
            self.status_label.setText(str(exc))
            return
        if key == "monte_carlo":
            self._keep_monte_carlo_case()
            self.dispersion_table.add_record(record)
        else:
            self.tables[key].add_record(record)
        self.status_label.setText("")

    def new_record(self, key: str):
        """The record Add puts in table ``key``. Raises ValueError when the model has nothing for it
        (a coupling needs two nodes, a face a part of the 3D model)."""
        nodes = [name for name in self.tables["nodes"].column_texts("name") if name]
        if key == "monte_carlo":
            return thermal_schema.ThermalDispersionConfig(self._free_dispersion_path(), _NEW_DISPERSION_SIGMA,
                                                          "normal", True)
        if key == "faces":
            return self._new_face(nodes)
        if key == "cases":
            name = self._free_case_name()
            preset = name if name in thermal_schema.CASE_PRESETS else "nominal"
            return thermal_schema.ThermalCaseConfig(name, preset)
        name = self._free_name(key)
        if key == "nodes":
            return thermal_schema.ThermalNodeConfig(name, capacitance_j_k=_NEW_CAPACITANCE_J_K)
        if key in ("dissipations", "heaters"):
            if not nodes:
                raise ValueError("Add a node first: a heat load is on a node.")
            if key == "dissipations":
                return thermal_schema.ThermalDissipationConfig(name, nodes[0], power_w=0.0)
            return thermal_schema.ThermalHeaterConfig(name, nodes[0], 0.0, *_NEW_HEATER_C)
        if len(nodes) < 2:
            raise ValueError("Add two nodes first: a coupling is between two nodes.")
        a, b = nodes[0], nodes[1]
        if key == "conductors":
            return thermal_schema.ThermalConductorConfig(name, a, b, "value", conductance_w_k=_NEW_CONDUCTANCE_W_K)
        if key == "heat_pipes":
            return thermal_schema.ThermalHeatPipeConfig(name, a, b, _NEW_HEAT_PIPE_W_K)
        return thermal_schema.ThermalRadiativeLinkConfig(name, a, b, _NEW_LINK_M2)

    def _free_name(self, key: str) -> str:
        """"node 7": the kind's word and the first number from the row count on that no row has."""
        taken = set(self.tables[key].column_texts("name"))
        number = self.tables[key].row_count() + 1
        while f"{_NEW_NAMES[key]} {number}" in taken:
            number += 1
        return f"{_NEW_NAMES[key]} {number}"

    def _monte_carlo_case(self) -> str | None:
        """The Monte Carlo's case while it has a dispersion, else None."""
        if not self.dispersion_table.row_count():
            return None
        return self.monte_carlo_table.column_texts("case")[0]

    def _free_case_name(self) -> str:
        """The Monte Carlo's case when no case has its name (the first case replaces the presets), else
        the first preset no case has, else "case N"."""
        taken = set(self.tables["cases"].column_texts("name"))
        wanted = [self._monte_carlo_case()] + [preset for preset in thermal_schema.CASE_PRESETS if preset]
        for name in wanted:
            if name and name not in taken:
                return name
        return self._free_name("cases")

    def _keep_monte_carlo_case(self) -> None:
        """Before the first dispersion: the Monte Carlo's case set to one there is (its row was not read
        while it had no dispersion)."""
        if self.dispersion_table.row_count():
            return
        known = [name for name in self.tables["cases"].column_texts("name") if name] or \
            [preset for preset in thermal_schema.CASE_PRESETS if preset]
        column = next(i for i, (name, _label, _kind) in enumerate(_MONTE_CARLO) if name == "case")
        if self.monte_carlo_table.cell(0, column) not in known:
            self.monte_carlo_table.set_cell(0, column, known[0])

    def _free_dispersion_path(self) -> str:
        """The first parameter no dispersion draws: the solar flux, the planet's infrared, then what a
        sensitivity varies (``thermal.sweeps.default_parameters``)."""
        from ..thermal.sweeps import default_parameters

        taken = set(self.dispersion_table.column_texts("path"))
        paths = list(_NEW_DISPERSION_PATHS)
        try:
            paths += default_parameters(self.to_config() or thermal_schema.ThermalConfig())
        except ValueError:  # a cell that does not read yet: the environment's two only
            pass
        found = next((path for path in paths if path not in taken), None)
        if found is None:
            raise ValueError("Each parameter a dispersion can draw is drawn: type a path in a row.")
        return found

    def _new_face(self, nodes: list):
        """The first part and face of the 3D model that no entry has ("" first: every face of the part),
        on the node that holds the part, else on the first node."""
        parts = self._context_parts()
        if not parts:
            raise ValueError("A face entry is on a part of the 3D model: build the model first.")
        if not nodes:
            raise ValueError("Add a node first: a face is on a node.")
        table = self.tables["faces"]
        taken = set(zip(table.column_texts("part"), table.column_texts("face"), strict=True))
        owner = {}
        for name, text in zip(self.tables["nodes"].column_texts("name"), self.tables["nodes"].column_texts("parts"),
                              strict=True):
            for part in _read(text, "L", "nodes"):
                owner.setdefault(part, name)
        for part, faces in parts.items():
            for face in ("", *(faces or ())):
                if (part, face) not in taken:
                    return thermal_schema.ThermalFaceConfig(part, face, node=owner.get(part) or nodes[0])
        raise ValueError("Each face of the 3D model has an entry.")

    def _context(self):
        """The spacecraft's :class:`thermal.ThermalContext`, or None without a spacecraft."""
        spacecraft = self._spacecraft_provider() if self._spacecraft_provider else None
        if spacecraft is None:
            return None
        try:
            return thermal_schema.context_for(spacecraft)
        except AttributeError:  # the form's own view of the spacecraft: its model and arrays, no power
            from types import SimpleNamespace

            full = SimpleNamespace(**{"power": None, "comms_pointing": None, "data_handling": None,
                                      "solar_arrays": [], **vars(spacecraft)})
            return thermal_schema.context_for(full)

    def _context_parts(self) -> dict:
        """The 3D model's parts and their faces (``thermal.context_for``), or none."""
        found = self._context()
        return dict(found.parts) if found is not None else {}

    def _listed(self, key: str, table: RecordTable, title: str, add: QPushButton, remove: QPushButton) -> EmptyStack:
        """``table``, or its empty state with Add while it has no row."""
        empty = EmptyState(f"No {title.lower()}", "", action=f"Add {_ROW_NOUNS[key]}", compact=True)
        empty.button.clicked.connect(add.click)
        tag(empty.button, key)  # adds to the list "key" (the dispersions: to the Monte Carlo record)
        stack = EmptyStack(table, empty, fit_rows=True)
        if key not in ("conductors",):
            stack.hide_while_empty(add, remove)
        self.stacks[key] = stack
        return stack

    def field_widget(self, name: str) -> QWidget | None:
        """The table holding the field ``name`` ("nodes"), shown, or None."""
        key = name.split("[")[0].split(".")[0]
        table = self.tables.get(key) or {"environment": self.environment_table, "solver": self.solver_table,
                                         "monte_carlo": self.dispersion_table}.get(key)
        if table is None:
            return None
        self.tabs.setCurrentWidget(self.pages[TAB_OF[key]])
        return table

    def set_config(self, config: thermal_schema.ThermalConfig) -> None:
        self.setChecked(True)
        self._version = config.version
        for key, table in self.tables.items():
            table.set_records(getattr(config, key))
        self.environment_table.set_records([config.environment])
        self.solver_table.set_records([config.solver])
        mc = config.monte_carlo or thermal_schema.ThermalMonteCarloConfig()
        self.monte_carlo_table.set_records([mc])
        self.dispersion_table.set_records(mc.dispersions)

    def to_config(self) -> thermal_schema.ThermalConfig | None:
        """The thermal model, or None when the group is off. A cell that
        does not read is refused with its place (``thermal.nodes[1].mass_kg``)."""
        if not self.isChecked():
            return None
        values = {key: table.records(key) for key, table in self.tables.items()}
        environment = self.environment_table.records("environment")
        solver = self.solver_table.records("solver")
        dispersions = self.dispersion_table.records("monte_carlo.dispersions")
        monte_carlo = None
        if dispersions:
            monte_carlo = self.monte_carlo_table.records("monte_carlo")[0]
            monte_carlo.dispersions = dispersions
        return thermal_schema.ThermalConfig(
            version=self._version, **values,
            environment=environment[0] if environment else thermal_schema.ThermalEnvironmentConfig(),
            solver=solver[0] if solver else thermal_schema.ThermalSolverConfig(), monte_carlo=monte_carlo)

    def _on_generate(self) -> None:
        from ..thermal import generate

        spacecraft = self._spacecraft_provider() if self._spacecraft_provider else None
        if spacecraft is None or getattr(spacecraft, "model", None) is None:
            self.status_label.setText("Generate needs a 3D model: build or open one first.")
            return
        has_records = any(table.row_count() for table in self.tables.values())
        if has_records and QMessageBox.question(
                self, "Replace the thermal model?",
                "Generating replaces the nodes, faces and conductors with ones from the 3D model; heat pipes, "
                "heaters, dissipation and cases are kept.") != QMessageBox.StandardButton.Yes:
            return
        try:
            generated = generate.generate(spacecraft, self._base_dir_provider() if self._base_dir_provider else None)
        except (ValueError, OSError) as exc:
            self.status_label.setText(f"Could not generate: {exc}")
            return
        kept = self.to_config() if has_records else None
        model = generated.thermal
        if kept is not None:
            model = dataclasses.replace(model, heat_pipes=kept.heat_pipes, radiative_links=kept.radiative_links,
                                        dissipations=kept.dissipations, heaters=kept.heaters, cases=kept.cases,
                                        environment=kept.environment, solver=kept.solver)
        self.set_config(model)
        self.status_label.setText(f"Generated {len(model.nodes)} nodes, {len(model.faces)} face entries and "
                                  f"{len(model.conductors)} conductors. " + " ".join(generated.notes))

    def _on_conductance(self) -> None:
        from ..thermal import conductors

        table = self.tables["conductors"]
        row = table.current_row()
        if row < 0:
            self.conductance_label.setText("Select a conductor.")
            return
        try:
            record = table.records("conductors")[row]
            spacecraft = self._spacecraft_provider() if self._spacecraft_provider else None
            materials = getattr(getattr(spacecraft, "model", None), "materials", ()) or ()
            value = conductors.conductance(record, materials)
        except (ValueError, TypeError, conductors.ConductorError) as exc:
            self.conductance_label.setText(f"{exc}")
            return
        self.conductance_label.setText(f"{record.name}: {value.value_w_k:.4g} W/K ({value.how})")
