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
"""The editable record table of the thermal editor and the material
library window (decision TE-1): a list of records of one dataclass, a
row each, each cell text read by its column's kind (a number, an
optional number, a list of names "a, b" or numbers, a range "low, high", JSON, named values "K=0.5, axis=0 0 1").

It is the model/view grid of the GUI (a ``QAbstractTableModel`` with
``ItemIsEditable``): no grid lines, numbers right-aligned in tabular
figures, each table as tall as its rows and its columns fitted to the
page (UI audit UI-13). A heading is never cut (UI audit B9) and names
its field in full on hover from :data:`HEADING_TIPS`, which the editors
fill. It is apart from ``thermal_editor`` so the material library window
uses it without importing the editor that opens it (no import cycle)."""

from __future__ import annotations

import dataclasses
import json
import re
from collections.abc import Callable

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QHeaderView, QLabel, QStyledItemDelegate,
                               QTableView, QWidget)

from ..schema import thermal as thermal_schema
from .data_table import fit_widths
from .theme import ROW_HEIGHT, SPACE, TOKENS, numeric_font
from .units import typed_number
from .widgets import ComboBox, precise_spin

_ABSOLUTE_ZERO_C = -273.15  # [degC]
_MAX_RANGE_C = 2000.0  # [degC] the highest a range picker offers (the schema's plausibility ceiling)
_NUMERIC_KINDS = ("f", "f?", "i", "i?")
#: A heading's full name, on hover (UI audit B9); a heading not listed is its own. The editors add theirs.
HEADING_TIPS: dict[str, str] = {}


def _field(record, name: str):
    """``record``'s field ``name``; a dotted name reads a nested record
    ("mesh.element_size_m": None without a mesh)."""
    for part in name.split("."):
        record = getattr(record, part, None) if record is not None else None
    return record


# The nested records a dotted column fills, and the field without which there is none.
_NESTED = {"mesh": (thermal_schema.ThermalMeshConfig, "element_size_m"),
           "profile": (thermal_schema.ThermalProfileConfig, "kind"),
           "control": (thermal_schema.ThermalHeaterControlConfig, None)}  # None: any field given makes one
_NESTED_KEY_NEEDED = {"mesh": "give the element size too, or leave the cell blank (the node is lumped)",
                      "profile": "choose a Profile too, or leave the cell blank (the power is constant)"}


def _nested(values: dict, where: str) -> dict:
    """``values`` with its dotted names ("mesh.thickness_m") made into
    their nested record: none when its key field (Element [m]) is blank,
    refused when another of its fields is given without it."""
    out = {name: value for name, value in values.items() if "." not in name}
    for prefix, (cls, key) in _NESTED.items():
        fields = {name.split(".", 1)[1]: value for name, value in values.items() if name.startswith(prefix + ".")}
        if not fields:
            continue
        fields = {name: value for name, value in fields.items() if value not in (None, "")}  # blank: the default
        if key is None:
            out[prefix] = cls(**fields) if fields else None
            continue
        if fields.get(key) is None:
            defaults = {f.name: f.default for f in dataclasses.fields(cls)}
            given = [name for name, value in fields.items() if value != defaults.get(name)]  # "quad" is no choice
            if given:
                raise ValueError(f"thermal.{where}.{prefix}.{given[0]}: " + _NESTED_KEY_NEEDED[prefix])
            out[prefix] = None
        else:
            out[prefix] = cls(**fields)
    return out


def _text(value, kind: str) -> str:
    if value is None or kind == "c":
        return ""
    if kind == "b":
        return "yes" if value else "no"
    if kind in ("L", "A", "R", "R?"):
        return ", ".join(_number(v) for v in value)
    if kind == "N":
        return _ranges(value)
    if kind == "W":
        return _named_text(value)
    if kind in ("J", "H"):
        return "" if value in ({}, []) else json.dumps(value)
    if kind == "D":
        return ", ".join(f"{k}={_number(v)}" for k, v in value.items())
    if kind == "P":
        return ", ".join(f"{_number(t)}:{_number(v)}" for t, v in value)
    if kind == "M":
        return ", ".join(f"{k}={_number(pair[0])}/{_number(pair[1])}" for k, pair in value.items())
    return _number(value)


def _number(value) -> str:
    """Floats as the shortest text that reads back the same (an edit
    round-trips every value exactly)."""
    if isinstance(value, float):
        return repr(int(value)) if value.is_integer() and abs(value) < 1e15 else repr(value)
    return str(value)


def _read(text: str, kind: str, where: str, section: str = "thermal"):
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
        if kind in ("L", "A"):
            parts = [part.strip() for part in text.split(",") if part.strip()]
            return parts if kind == "L" else [float(part) for part in parts]
        if kind == "N":
            return _numbers(text)
        if kind in ("J", "H"):
            return json.loads(text) if text else None
        if kind in ("D", "P", "M", "W"):
            return _READERS.get(kind, _pairs)(text, kind) if text else None
        if not text:
            if kind.endswith("?"):
                return None
            raise ValueError("a value is needed")
        if kind in ("i", "i?"):
            return int(text)
        if kind in ("R", "R?"):
            values = [float(v) for v in text.split(",")]
            if len(values) != 2:
                raise ValueError("give 'lowest, highest'")
            return values
        return typed_number(text)
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"{section}.{where}: {exc}") from exc


def _ranges(numbers) -> str:
    """Element numbers as runs: [1, 2, 3, 7] -> "1-3, 7" (S5)."""
    out, numbers = [], sorted(int(k) for k in numbers)
    k = 0
    while k < len(numbers):
        end = k
        while end + 1 < len(numbers) and numbers[end + 1] == numbers[end] + 1:
            end += 1
        out.append(str(numbers[k]) if end == k else f"{numbers[k]}-{numbers[end]}")
        k = end + 1
    return ", ".join(out)


def _numbers(text: str) -> list[int]:
    """"1-3, 7" (or "#1-#3") -> [1, 2, 3, 7]: an "N" cell read (S5)."""
    found = []
    for item in text.replace("#", "").split(","):
        item = item.strip()
        if not item:
            continue
        low, dash, high = item.partition("-")
        if dash:
            first, last = int(low), int(high)
            if last < first or last - first > 100000:
                raise ValueError(f"'{item}' is not a run 'first-last'")
            found += list(range(first, last + 1))
        else:
            found.append(int(item))
    return found


def _pairs(text: str, kind: str):
    """A "D" ("key=value, ..."), "P" ("s:value, ...") or "M"
    ("mode=on/off, ...") cell read (R7)."""
    items = [item.strip() for item in text.split(",") if item.strip()]
    if kind == "P":
        rows = []
        for item in items:
            time, sep, value = item.partition(":")
            if not sep:
                raise ValueError(f"'{item}' is not 'time:factor'")
            rows.append([float(time), float(value)])
        return rows
    out = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not sep or not key.strip():
            raise ValueError(f"'{item}' is not 'key=value'")
        if kind == "M":
            on, slash, off = value.partition("/")
            if not slash:
                raise ValueError(f"'{item}' is not 'mode=on/off'")
            out[key.strip()] = [float(on), float(off)]
        else:
            out[key.strip()] = float(value)
    return out


def _named_values(text: str, _kind: str = "W") -> dict:
    """A "W" cell read: "K=0.5, axis=0 0 1, station=Svalbard, damp=yes". A
    value of numbers is a number, or a list with spaces between; any other
    is text, in double quotes where it holds a comma or looks like a number."""
    out: dict = {}
    for item in re.findall(r'(?:[^,"]|"[^"]*")+', text):
        key, sep, value = item.partition("=")
        key, value = key.strip(), value.strip()
        if not sep or not key or not value:
            raise ValueError(f"'{item.strip()}' is not 'name=value'")
        if value[0] == '"' and value[-1] == '"' and len(value) > 1:
            out[key] = value[1:-1]
        elif value in ("yes", "no"):
            out[key] = value == "yes"
        else:
            try:
                numbers = [float(part) for part in value.split()]
                out[key] = numbers if len(numbers) > 1 else numbers[0]
            except ValueError:
                out[key] = value
    return out


def _named_text(values: dict) -> str:
    """The text of a "W" cell (:func:`_named_values` reads it back)."""
    parts = []
    for key, value in values.items():
        if isinstance(value, bool):
            text = "yes" if value else "no"
        elif isinstance(value, (list, tuple)):
            text = " ".join(_number(float(v)) for v in value)
        elif isinstance(value, str):
            plain = "," not in value and value.strip() == value and _named_values(f"v={value or 0}")["v"] == value
            text = value if plain else f'"{value}"'
        else:
            text = _number(value)
        parts.append(f"{key}={text}")
    return ", ".join(parts)


_READERS = {"W": _named_values}


class RecordModel(QAbstractTableModel):
    """The cells of a :class:`RecordTable`: one row of text per record,
    edited in place (``ItemIsEditable``) and read by the column's kind. A
    computed column (kind "c") holds the value the solver uses, set by
    :meth:`set_computed`, read-only, its source on hover (TH-06).
    ``edited`` tells of a change the user made (a cell, a row added or
    removed, new records), never of a computed value."""

    edited = Signal()

    def __init__(self, columns, parent=None) -> None:
        super().__init__(parent)
        self.columns = columns
        self.rows: list[list[str]] = []
        self.computed: dict[tuple[int, int], tuple[str, str]] = {}  # (row, column) -> (text, its source)
        self._numeric_font = numeric_font()

    def rowCount(self, parent=None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def columnCount(self, parent=None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(self.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        kind = self.columns[index.column()][2]
        if kind == "c":
            return self._computed_data(index, role)
        text = self.rows[index.row()][index.column()]
        numeric = kind in _NUMERIC_KINDS
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return text
        if role == Qt.ItemDataRole.ToolTipRole:
            return text or None  # the whole value when the column is narrow
        if numeric and role == Qt.ItemDataRole.TextAlignmentRole:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if numeric and role == Qt.ItemDataRole.FontRole:
            return self._numeric_font
        return None

    def _computed_data(self, index, role):
        """A computed cell: its value, right-aligned in tabular figures, in the secondary tone (it is read,
        not typed), and its source on hover."""
        text, source = self.computed.get((index.row(), index.column()), ("", ""))
        if role == Qt.ItemDataRole.DisplayRole:
            return text
        if role == Qt.ItemDataRole.ToolTipRole:
            return source or None
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if role == Qt.ItemDataRole.FontRole:
            return self._numeric_font
        if role == Qt.ItemDataRole.ForegroundRole:
            return QColor(TOKENS["text.secondary"])  # looked up when drawn: it follows a theme change
        return None

    def set_computed(self, name: str, values: list[tuple[str, str]]) -> None:
        """Computed column ``name``: ``(text, source)`` per row."""
        column = next(i for i, (field, _label, _kind) in enumerate(self.columns) if field == name)
        for row in range(len(self.rows)):
            self.computed[(row, column)] = values[row] if row < len(values) else ("", "")
        if self.rows:
            self.dataChanged.emit(self.index(0, column), self.index(len(self.rows) - 1, column))

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802 -- Qt API name
        if orientation != Qt.Orientation.Horizontal or not 0 <= section < len(self.columns):
            return None
        _name, label, kind = self.columns[section]
        if role == Qt.ItemDataRole.DisplayRole:
            return label
        if role == Qt.ItemDataRole.ToolTipRole:
            return HEADING_TIPS.get(label, label)
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return int((Qt.AlignmentFlag.AlignRight if kind in (*_NUMERIC_KINDS, "c") else Qt.AlignmentFlag.AlignLeft)
                       | Qt.AlignmentFlag.AlignVCenter)
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        if self.columns[index.column()][2] in ("c", "H"):  # the solver's value, or JSON edited elsewhere
            return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole) -> bool:  # noqa: N802 -- Qt API name
        if not index.isValid() or role != Qt.ItemDataRole.EditRole or self.columns[index.column()][2] == "c":
            return False
        text = "" if value is None else str(value)
        if self.rows[index.row()][index.column()] == text:
            return False
        self.rows[index.row()][index.column()] = text
        self.dataChanged.emit(index, index)
        self.edited.emit()
        return True

    def set_rows(self, rows: list[list[str]]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.computed = {}
        self.endResetModel()
        self.edited.emit()

    def append(self, row: list[str]) -> None:
        self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows))
        self.rows.append(row)
        self.endInsertRows()
        self.edited.emit()

    def remove(self, row: int) -> None:
        self.beginRemoveRows(QModelIndex(), row, row)
        del self.rows[row]
        self.computed = {(r - (r > row), c): v for (r, c), v in self.computed.items() if r != row}
        self.endRemoveRows()
        self.edited.emit()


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


class _RangeEditor(QWidget):
    """A range as two numbers, lowest and highest [°C] (TH-07: it was
    typed "low, high"). A highest below the lowest is marked as out of
    range (the field's minimum follows the lowest; a value is never changed
    silently, HF-04); an optional range has a box that sets it, unchecked
    for none."""

    def __init__(self, optional: bool, parent=None) -> None:
        super().__init__(parent)
        self.setAutoFillBackground(True)  # drawn over the cell's text
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE["xs"])
        self.set_box = QCheckBox() if optional else None
        if self.set_box is not None:
            self.set_box.setToolTip("Checked: the node has this range; unchecked: none.")
            row.addWidget(self.set_box)
        self.low = precise_spin(_ABSOLUTE_ZERO_C, _MAX_RANGE_C, 0.0, decimals=0, suffix="degC")
        self.high = precise_spin(_ABSOLUTE_ZERO_C, _MAX_RANGE_C, 0.0, decimals=0, suffix="degC")
        self.low.setToolTip("The lowest temperature of the range")
        self.high.setToolTip("The highest temperature of the range (above the lowest)")
        self.low.valueChanged.connect(lambda value: self.high.setMinimum(value))
        row.addWidget(self.low)
        row.addWidget(QLabel("to"))
        row.addWidget(self.high)
        if self.set_box is not None:
            self.set_box.toggled.connect(self.low.setEnabled)
            self.set_box.toggled.connect(self.high.setEnabled)

    def set_text(self, text: str) -> None:
        """Show the range of a cell's text ("-30, 50"; blank: none, or 0 to 0 °C)."""
        try:
            low, high = (float(v) for v in text.split(","))
        except ValueError:
            low = high = None
        if self.set_box is not None:
            self.set_box.setChecked(low is not None)
            self.low.setEnabled(low is not None)
            self.high.setEnabled(low is not None)
        self.high.setMinimum(_ABSOLUTE_ZERO_C)
        self.low.setValue(low if low is not None else 0.0)
        self.high.setValue(high if high is not None else 0.0)
        self.high.setMinimum(self.low.value())

    def text(self) -> str:
        """The cell's text: "lowest, highest", or blank for none."""
        if self.set_box is not None and not self.set_box.isChecked():
            return ""
        return f"{_number(self.low.value())}, {_number(self.high.value())}"


class _RangeDelegate(QStyledItemDelegate):
    """A range cell is edited with :class:`_RangeEditor`, as wide as it needs."""

    def __init__(self, optional: bool, parent=None) -> None:
        super().__init__(parent)
        self._optional = optional

    def createEditor(self, parent, option, index):  # noqa: N802 -- Qt API name
        return _RangeEditor(self._optional, parent)

    def setEditorData(self, editor, index) -> None:  # noqa: N802 -- Qt API name
        editor.set_text(str(index.data(Qt.ItemDataRole.EditRole) or ""))

    def setModelData(self, editor, model, index) -> None:  # noqa: N802 -- Qt API name
        model.setData(index, editor.text())

    def updateEditorGeometry(self, editor, option, index) -> None:  # noqa: N802 -- Qt API name
        rect = option.rect
        rect.setWidth(max(rect.width(), editor.sizeHint().width()))
        editor.setGeometry(rect)


class RecordTable(QTableView):
    """A list of records of one dataclass, a row each, edited in place.
    Its columns share the page's width (a long value elided, whole on
    hover; UI audit UI-13); a column is never narrower than its heading
    (UI audit B9), so a table whose headings do not fit the page scrolls
    sideways itself."""

    _COLUMN_MAX_PX = 15 * SPACE["lg"]  # [px] the widest a column starts, before it is fitted to the page
    _COLUMN_MIN_PX = SPACE["xxl"] + SPACE["sm"]  # [px] the narrowest a column is fitted to

    #: A cell edited in its own editor (a JSON table, a case's overrides; TH-07): (row, column).
    dialog_requested = Signal(int, int)
    _DIALOG_TRIGGERS = (QAbstractItemView.EditTrigger.DoubleClicked, QAbstractItemView.EditTrigger.EditKeyPressed,
                        QAbstractItemView.EditTrigger.SelectedClicked)

    def __init__(self, cls, columns, records=(), fixed_rows: bool = False, parent=None, section: str = "thermal"):
        super().__init__(parent)
        self.cls, self.columns, self.fixed_rows = cls, columns, fixed_rows
        self.section = section  # where a refused cell's place starts ("thermal.nodes[1].mass_kg")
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
            elif kind in ("R", "R?"):  # two numbers, not "low, high" typed (TH-07)
                delegate = _RangeDelegate(kind == "R?", self)
                self._delegates.append(delegate)
                self.setItemDelegateForColumn(column, delegate)
        self.set_records(records)

    def edit(self, index, trigger=None, event=None):  # noqa: D102 -- Qt API (both overloads)
        """A JSON cell opens its own editor (``dialog_requested``), never a line of JSON (TH-07)."""
        if trigger is None:
            return super().edit(index)
        if index.isValid() and self.columns[index.column()][2] == "J":
            if trigger in self._DIALOG_TRIGGERS:
                self.dialog_requested.emit(index.row(), index.column())
            return False
        return super().edit(index, trigger, event)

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
        return [_text(_field(record, name) if record is not None and kind != "c" else None, kind)
                for name, _label, kind in self.columns]

    def records(self, where: str) -> list:
        return [self.record(row, where) for row in range(self.row_count())]

    def record(self, row: int, where: str):
        """The record of row ``row``. A cell that does not read is refused
        with its place (``thermal.nodes[1].mass_kg``)."""
        return self.record_of(self.model_.rows[row], f"{where}[{row}]")

    def record_of(self, texts: list, where: str):
        """The record of one row's cell texts ``texts`` (a row kept aside, as a
        firmware case keeps its criteria's rows), refused with its place
        ``where`` as :meth:`record` refuses."""
        values = {}
        for (name, _label, kind), text in zip(self.columns, texts):
            if kind == "c":  # the solver's value, not a field
                continue
            value = _read(text, kind, f"{where}.{name}", self.section)
            if value is not None or kind.endswith("?"):  # blank JSON: the field's default
                values[name] = value
        try:
            return self.cls(**_nested(values, where))
        except TypeError as exc:
            raise ValueError(f"{self.section}.{where}: {exc}") from exc

    def rows_texts(self) -> list:
        """Every row's cell texts (copies), to keep aside and give back with :meth:`set_rows_texts`."""
        return [list(row) for row in self.model_.rows]

    def set_rows_texts(self, rows: list) -> None:
        """Show rows of cell texts kept with :meth:`rows_texts`."""
        self.model_.set_rows([list(row) for row in rows])

    def column(self, name: str) -> int:
        """The index of column ``name``."""
        return next(i for i, (field, _label, _kind) in enumerate(self.columns) if field == name)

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
        texts = [str(self.model_.data(self.model_.index(row, column)) or "") for row in range(self.row_count())]
        cells = max([self.fontMetrics().horizontalAdvance(text) for text in texts] + [0]) + padding
        return heading, max(heading, min(cells, self._COLUMN_MAX_PX))

    def _fit(self, *_args) -> None:
        """The columns fitted to the page's width (``data_table.fit_widths``):
        each as wide as its heading and cells need when they all fit (the
        last takes what is left); else the longest values are elided
        (whole on hover); a heading is never cut, so a table whose headings
        do not fit scrolls sideways, every value whole. The height follows
        the rows, and the scroll bar when it shows."""
        room = self.viewport().width()
        shown = [c for c in range(len(self.columns)) if not self.isColumnHidden(c)]
        if room > 0 and shown:
            pairs = [self._widths(c) for c in shown]
            widths = fit_widths([w for _h, w in pairs], [h for h, _w in pairs], room)
            for column, width in zip(shown, widths, strict=True):
                self.setColumnWidth(column, max(1, width))
        header = self.horizontalHeader()
        height = header.sizeHint().height() + self.model_.rowCount() * ROW_HEIGHT + 2 * self.frameWidth()
        if room > 0 and header.length() > room:
            height += self.horizontalScrollBar().sizeHint().height()
        self.setFixedHeight(height)
