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

"""The fields of the operations form (``gui/operations_editor.py``) and
the form a record is edited in.

A :class:`Spec` describes one field of a record: its key (an attribute
path, ``"agility.max_rate_deg_s"``, or a key of a dict,
``"scheduler.weights.gsd"``), its label (with the unit in brackets, which
``widgets.finish_form`` moves into the number box), its kind and range,
when it shows, and what it holds while it does not show. A
:class:`RecordForm` builds a ``QFormLayout`` row per spec, fills it from
a record and reads the record back from it.

Reading changes only what the user changed: a field whose value equals
the record's keeps the record's own value (``20`` stays an integer, a
weight left at its default is not written), so a record read back from an
untouched form is the record itself, and the file is written byte for
byte as it was.

A value can be missing (``None``): a number, a whole number, a vector or
a band then has a tick box before it, unticked ("not given"), and the
boxes are off with the reason. Optional fields always have it; a
required field has it while it has no value, so a new record never shows
a number it does not hold (decision O-07: no mission value has a
default).
"""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QWidget)

from ..schema import fields as schema_fields
from . import units
from .field_paths import tag
from .theme import FIELD_WIDTH, ROW_HEIGHT, SPACE, set_role
from .display_units import file_value, set_file_value
from .widgets import (ComboBox, PreciseDoubleSpinBox, RowHeightDelegate, SpinBox, exact_number_text, finish_form,
                      set_off_reason)

MISSING = object()  # a spec without a value of its own (clear, default)
_OFF = "Off: no value is given. Tick the box before it to give one."
_UTC_EXAMPLE = "2030-06-03T08:30:00Z"


class FieldError(ValueError):
    """A field's text cannot be read: ``key`` is the field, the message says why."""

    def __init__(self, key: str, message: str) -> None:
        super().__init__(message)
        self.key = key


@dataclass(frozen=True)
class Spec:
    """One field of a record (module docstring). ``kind``: "text",
    "choice", "names" (a choice among names the scenario has), "int",
    "bigint" (a whole number above 2^31, in a number box), "number",
    "bool", "utc", "window" ([start, end]), "vector" ([x, y, z]), "band"
    ([lowest, highest]), "checks" (names to tick), "pairs" (a number pair
    per line), "windows" (a window per line), "weights" (a number per
    priority) or "title" (a section title, no field)."""

    key: str
    label: str
    kind: str
    tip: str = ""
    low: float = -1.0e9
    high: float = 1.0e9
    decimals: int = 2
    step: float = 1.0
    optional: bool = False  # the value may be missing (None)
    choices: tuple = ()  # ((value, label), ...)
    names: str = ""  # what names a "names" or "checks" field offers (operations_editor.OperationsEditor.names)
    blank: str = ""  # the entry for "" in a "names" field ("(none)"), "" for none
    when: Callable | None = None  # shown while when(value_of) is true
    clear: object = MISSING  # written while it does not show (MISSING: the value is kept)
    default: object = MISSING  # shown when the record has no value at the key (a dict's missing key)
    empty: object = dataclasses.field(default_factory=list)  # what an empty "pairs" or "windows" field holds
    suffix: str = ""  # a unit units.py does not know ("µm"), shown as the box's suffix
    hint: str = ""  # a "pairs" or "windows" field's placeholder: how to write an entry
    scale: float = 1.0  # a "number" box shows the record's value times this (display_units, audit 2026-12 HF-14)


# -- reading and writing a record by its key -------------------------------------------------------------------------

def get_value(record, key: str, default=MISSING):
    """The value at ``key`` in ``record`` (``default``, else None, when it has none)."""
    node = record
    for part in key.split("."):
        if node is None:
            return None if default is MISSING else default
        if isinstance(node, dict):
            if part not in node:
                return None if default is MISSING else default
            node = node[part]
        else:
            node = getattr(node, part)
    return node


def set_value(record, key: str, value, makers: dict | None = None) -> None:
    """Put ``value`` at ``key`` in ``record`` (changed in place). A missing
    record on the way (a spacecraft's ``detector``) is made by ``makers``."""
    parts = key.split(".")
    node = record
    for part in parts[:-1]:
        child = node.get(part) if isinstance(node, dict) else getattr(node, part)
        if child is None:
            child = (makers or {})[part]()
            if isinstance(node, dict):
                node[part] = child
            else:
                setattr(node, part, child)
        node = child
    if isinstance(node, dict):
        node[parts[-1]] = value
    else:
        setattr(node, parts[-1], value)


def help_of(record: type) -> Callable[[str], str]:
    """The schema's description of a field of ``record`` by its key
    (``"agility.max_rate_deg_s"``): what the JSON page's hover shows."""
    def describe(key: str) -> str:
        cls, info = record, None
        for part in key.split("."):
            info = schema_fields.field(cls, part) if cls is not None else None
            if info is None:
                break
            cls = schema_fields.field_record(cls, part)
        return info.describe() if info is not None else ""
    return describe


def _same(new, old) -> bool:
    """``new`` is the value ``old`` already is (20 and 20.0 are; True and 1 are not)."""
    if isinstance(new, bool) or isinstance(old, bool):
        return new is old
    try:
        return bool(new == old)
    except (TypeError, ValueError):
        return False


# -- the inputs ------------------------------------------------------------------------------------------------------

def _number_text(value) -> str:
    return exact_number_text(value) if isinstance(value, (int, float)) else str(value)


class _Input(QObject):
    """One field's widgets: ``widget`` goes in the form's row, ``focus`` is
    the widget marked and focused for a problem. ``edited`` is emitted on
    each edit the user makes (not while the form fills it)."""

    edited = Signal()

    def __init__(self, spec: Spec, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self.filling = False
        self.widget: QWidget | None = None
        self.focus: QWidget | None = None

    def _poke(self, *_args) -> None:
        if not self.filling:
            self.edited.emit()

    def set_value(self, value) -> None:
        self.filling = True
        try:
            self._set(value)
        finally:
            self.filling = False

    def _set(self, value) -> None:
        raise NotImplementedError

    def value(self):
        """The value shown; raises :class:`FieldError` for text that cannot be read."""
        raise NotImplementedError

    def set_tooltip(self, tip: str) -> None:
        self.focus.setToolTip(tip)


class _Text(_Input):
    def __init__(self, spec: Spec, parent=None) -> None:
        super().__init__(spec, parent)
        self.widget = self.focus = QLineEdit()
        if spec.kind == "utc":
            self.widget.setPlaceholderText(f"ISO 8601 UTC, for example {_UTC_EXAMPLE}")
            self.widget.setMaximumWidth(FIELD_WIDTH["choice"])  # a time is no wider than a choice
        self.widget.textEdited.connect(self._poke)

    def _set(self, value) -> None:
        self.widget.setText("" if value is None else str(value))
        self.widget.setCursorPosition(0)

    def value(self):
        text = self.widget.text().strip()
        if self.spec.kind == "utc":
            return text or None
        return text


class _Choice(_Input):
    """A drop-down list: the spec's choices, or the names a provider gives
    (``names``), with the value it holds always among them."""

    def __init__(self, spec: Spec, names: Callable[[str], list], parent=None) -> None:
        super().__init__(spec, parent)
        self._names = names
        self.widget = self.focus = ComboBox()
        self.widget.currentIndexChanged.connect(self._poke)

    def _entries(self) -> list:
        if self.spec.kind == "names":
            entries = [("", self.spec.blank)] if self.spec.blank else []
            return entries + [(name, name) for name in self._names(self.spec.names)]
        return list(self.spec.choices)

    def _set(self, value) -> None:
        box = self.widget
        box.clear()
        entries = self._entries()
        if value not in [data for data, _label in entries]:
            entries.append((value, "(not set)" if value in (None, "") else str(value)))
        for data, label in entries:
            box.addItem(label, userData=data)
        box.setCurrentIndex(box.findData(value) if value is not None else len(entries) - 1)

    def value(self):
        return self.widget.currentData()


class _Bool(_Input):
    def __init__(self, spec: Spec, parent=None) -> None:
        super().__init__(spec, parent)
        self.widget = self.focus = QCheckBox()
        self.widget.toggled.connect(self._poke)

    def _set(self, value) -> None:
        self.widget.setChecked(bool(value))

    def value(self):
        return self.widget.isChecked()


class _Numbers(_Input):
    """One number, a whole number, or a row of numbers ([x, y, z], [lowest,
    highest]), behind a tick box when the value may be missing."""

    def __init__(self, spec: Spec, parent=None) -> None:
        super().__init__(spec, parent)
        count = {"vector": 3, "band": 2}.get(spec.kind, 1)
        self.widget = QWidget()
        row = QHBoxLayout(self.widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE["sm"])
        self.tick = QCheckBox()
        self.tick.setToolTip("Ticked: the value is given. Not ticked: it is not given.")
        self.tick.setAccessibleName(f"{spec.label}: given")
        self.tick.toggled.connect(self._on_tick)
        row.addWidget(self.tick)
        self.boxes = []
        for _index in range(count):
            if spec.kind == "int":
                box = SpinBox()
                box.setRange(int(spec.low), int(min(spec.high, 2 ** 31 - 1)))
            else:
                box = PreciseDoubleSpinBox()
                box.setRange(spec.low, spec.high)
                box.setDecimals(0 if spec.kind == "bigint" else spec.decimals)
                box.setSingleStep(spec.step)
            if spec.suffix:
                box.setSuffix(units.suffix(spec.suffix))
            box.valueChanged.connect(self._poke)
            box.setAccessibleName(spec.label)
            row.addWidget(box)
            self.boxes.append(box)
        row.addStretch(1)
        self.focus = self.boxes[0]

    def set_tooltip(self, tip: str) -> None:
        for box in self.boxes:
            box.setToolTip(tip)
            box.setProperty("sms_own_tip", None)  # set_off_reason keeps this one
        self._show_off()

    def _on_tick(self, _on: bool) -> None:
        self._show_off()
        self._poke()

    def _show_off(self) -> None:
        for box in self.boxes:
            set_off_reason(box, self.tick.isChecked() or self.tick.isHidden(), _OFF)

    def _set(self, value) -> None:
        missing = value is None
        self.tick.setVisible(self.spec.optional or missing)
        self.tick.setChecked(not missing)
        values = [value] if len(self.boxes) == 1 else (list(value) if isinstance(value, (list, tuple)) else [])
        for index, box in enumerate(self.boxes):
            if index < len(values) and isinstance(values[index], (int, float)) and math.isfinite(values[index]):
                if self.spec.scale != 1.0:
                    set_file_value(box, values[index], self.spec.scale)
                else:
                    box.setValue(int(values[index]) if self.spec.kind == "int" else values[index])
            else:
                box.setValue(max(box.minimum(), min(0, box.maximum())))
        self._show_off()

    def value(self):
        if not self.tick.isHidden() and not self.tick.isChecked():
            return None
        numbers = [file_value(box, self.spec.scale) if self.spec.scale != 1.0 else box.value() for box in self.boxes]
        if self.spec.kind in ("int", "bigint"):
            numbers = [int(round(n)) for n in numbers]
        return numbers[0] if len(numbers) == 1 else numbers


class _Checks(_Input):
    """Names to tick: a check list (DESIGN.md, UI audit UI-53), as tall as its rows."""

    def __init__(self, spec: Spec, names: Callable[[str], list], parent=None) -> None:
        super().__init__(spec, parent)
        self._names = names
        self.widget = self.focus = QListWidget()
        set_role(self.widget, role="checklist")
        self.widget.setFrameShape(QListWidget.Shape.NoFrame)
        self.widget.setItemDelegate(RowHeightDelegate(self.widget))
        self.widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.widget.setAccessibleName(spec.label)
        self.widget.itemChanged.connect(self._poke)
        self._order: list = []

    def _set(self, value) -> None:
        held = list(value or [])
        self._order = held
        known = list(self._names(self.spec.names))
        self.widget.clear()
        for name in known + [name for name in held if name not in known]:
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if name in held else Qt.CheckState.Unchecked)
            self.widget.addItem(item)
        if not self.widget.count():
            empty = QListWidgetItem("None in the scenario yet")
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            self.widget.addItem(empty)
        rows = self.widget.count()
        self.widget.setFixedHeight(rows * max(ROW_HEIGHT, self.widget.sizeHintForRow(0)) + 2 * self.widget.frameWidth())

    def value(self):
        ticked = [self.widget.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.widget.count())
                  if self.widget.item(i).checkState() == Qt.CheckState.Checked]
        # The names held stay in their order; a name ticked now comes after them.
        return [name for name in self._order if name in ticked] + [name for name in ticked if name not in self._order]


class _Window(_Input):
    """A window [start, end] in UTC, missing while both are empty."""

    def __init__(self, spec: Spec, parent=None) -> None:
        super().__init__(spec, parent)
        self.widget = QWidget()
        row = QHBoxLayout(self.widget)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE["sm"])
        self.start, self.end = QLineEdit(), QLineEdit()
        for edit, what in ((self.start, "start"), (self.end, "end")):
            edit.setPlaceholderText(f"{what}, ISO 8601 UTC")
            edit.setMaximumWidth(FIELD_WIDTH["number"])
            edit.setAccessibleName(f"{spec.label}: {what}")
            edit.textEdited.connect(self._poke)
            row.addWidget(edit, 1)
        row.addStretch(0)
        self.focus = self.start

    def set_tooltip(self, tip: str) -> None:
        self.start.setToolTip(tip)
        self.end.setToolTip(tip)

    def _set(self, value) -> None:
        start, end = (value[0], value[1]) if isinstance(value, (list, tuple)) and len(value) == 2 else ("", "")
        self.start.setText(str(start or ""))
        self.end.setText(str(end or ""))

    def value(self):
        start, end = self.start.text().strip(), self.end.text().strip()
        if not start and not end:
            return None
        if not start or not end:
            raise FieldError(self.spec.key, "give the start and the end, or neither")
        return [start, end]


class _Lines(_Input):
    """A list given one entry per line: number pairs ("0, 5") or windows
    ("2030-06-03T10:00:00Z, 2030-06-03T12:00:00Z")."""

    def __init__(self, spec: Spec, parent=None) -> None:
        super().__init__(spec, parent)
        self.widget = self.focus = QPlainTextEdit()
        self.widget.setTabChangesFocus(True)  # Tab leaves it: no keyboard trap (M9)
        self.widget.setFixedHeight(5 * ROW_HEIGHT)
        self.widget.setAccessibleName(spec.label)
        self.widget.setPlaceholderText(spec.hint or ("One pair per line: two numbers" if spec.kind == "pairs" else
                                                     "One window per line: start, end (ISO 8601 UTC)"))
        self.widget.textChanged.connect(self._poke)

    def _set(self, value) -> None:
        lines = []
        for item in value or []:
            if isinstance(item, (list, tuple)):
                lines.append(", ".join(_number_text(v) for v in item))
            else:
                lines.append(str(item))
        self.widget.setPlainText("\n".join(lines))

    def value(self):
        found = []
        for number, line in enumerate(self.widget.toPlainText().splitlines(), start=1):
            if not line.strip():
                continue
            parts = [part.strip() for part in line.split(",")]
            if len(parts) != 2 or not all(parts):
                raise FieldError(self.spec.key, f"line {number}: give two values separated by a comma")
            if self.spec.kind == "pairs":
                try:
                    found.append([float(parts[0]), float(parts[1])])
                except ValueError:
                    raise FieldError(self.spec.key, f"line {number}: {line.strip()!r} is not two numbers") from None
            else:
                found.append(parts)
        return found if found else (list(self.spec.empty) if isinstance(self.spec.empty, list) else self.spec.empty)


class _Weights(_Input):
    """A weight per priority ({"1": 100.0, ...}): a row per priority the
    section uses, each a number behind its tick box (not ticked: no
    weight for that priority)."""

    def __init__(self, spec: Spec, names: Callable[[str], list], parent=None) -> None:
        super().__init__(spec, parent)
        self._names = names
        self.widget = QWidget()
        self._form = QFormLayout(self.widget)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._rows: dict = {}
        self.focus = self.widget
        self._held: dict = {}

    def _set(self, value) -> None:
        self._held = dict(value or {})
        while self._form.rowCount():
            self._form.removeRow(0)
        self._rows = {}
        keys = sorted({str(p) for p in self._names("priorities")} | set(self._held), key=lambda k: (len(k), k))
        for key in keys:
            row = _Numbers(Spec(f"{self.spec.key}.{key}", f"Priority {key}", "number", optional=True, low=0.0,
                                high=1.0e9, decimals=1), self)
            row.set_value(self._held.get(key))
            row.edited.connect(self._poke)
            row.set_tooltip(f"The score of a placed request of priority {key}. Not ticked: no weight.")
            self._form.addRow(f"Priority {key}", row.widget)
            self._rows[key] = row
        if not keys:
            self._form.addRow(set_role(QLabel("No target or request has a priority yet."), tone="secondary"))
        finish_form(self.widget)

    def set_tooltip(self, tip: str) -> None:
        self.widget.setToolTip(tip)

    def value(self):
        found = {}
        for key, row in self._rows.items():
            number = row.value()
            if number is not None:
                found[key] = number
        return found


def make_input(spec: Spec, names: Callable[[str], list], parent: QObject | None = None) -> _Input:
    if spec.kind in ("text", "utc"):
        return _Text(spec, parent)
    if spec.kind in ("choice", "names"):
        return _Choice(spec, names, parent)
    if spec.kind == "bool":
        return _Bool(spec, parent)
    if spec.kind in ("int", "bigint", "number", "vector", "band"):
        return _Numbers(spec, parent)
    if spec.kind == "checks":
        return _Checks(spec, names, parent)
    if spec.kind == "window":
        return _Window(spec, parent)
    if spec.kind in ("pairs", "windows"):
        return _Lines(spec, parent)
    if spec.kind == "weights":
        return _Weights(spec, names, parent)
    raise ValueError(f"unknown field kind {spec.kind!r}")


# -- the form --------------------------------------------------------------------------------------------------------

class RecordForm(QWidget):
    """A record's fields, a row each (module docstring). ``edited`` is
    emitted on each edit the user makes; :meth:`read` gives the record
    back with the form's values."""

    edited = Signal()

    def __init__(self, specs: tuple, record, names: Callable[[str], list], help_for: Callable[[str], str],
                 makers: dict | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.specs = tuple(spec for spec in specs if spec.kind != "title")
        self._makers = makers or {}
        self.record = record
        self.inputs: dict[str, _Input] = {}
        self._titles: list = []  # (title label, the keys under it)
        self.form = QFormLayout(self)
        self.form.setContentsMargins(0, 0, 0, 0)
        title = None
        for spec in specs:
            if spec.kind == "title":
                title = set_role(QLabel(spec.label), role="section-title")
                self.form.addRow(title)
                self._titles.append((title, []))
                continue
            field = make_input(spec, names, self)
            help_text = help_for(spec.key)
            field.set_tooltip(f"{spec.tip}\n\n{help_text}" if spec.tip and help_text else spec.tip or help_text)
            label = QLabel(spec.label)
            label.setToolTip(spec.tip)
            self.form.addRow(label, field.widget)
            tag(field.widget, spec.key)  # its key in the record; the owner scopes the form (gui.field_paths)
            field.edited.connect(self._on_edit)
            self.inputs[spec.key] = field
            if title is not None:
                self._titles[-1][1].append(spec.key)
        self.fill(record)
        finish_form(self)

    def fill(self, record) -> None:
        """Show ``record``'s values."""
        self.record = record
        for spec in self.specs:
            self.inputs[spec.key].set_value(get_value(record, spec.key, spec.default))
        self._show_rows()

    def _on_edit(self) -> None:
        self._show_rows()
        self.edited.emit()

    def value_of(self, key: str):
        """The value the field ``key`` shows (None when it cannot be read)."""
        field = self.inputs.get(key)
        if field is None:
            return None
        try:
            return field.value()
        except FieldError:
            return None

    def shown(self, spec: Spec) -> bool:
        return spec.when is None or bool(spec.when(self.value_of))

    def _show_rows(self) -> None:
        for spec in self.specs:
            self.form.setRowVisible(self.inputs[spec.key].widget, self.shown(spec))
        for title, keys in self._titles:
            self.form.setRowVisible(title, any(self.shown(self._spec(key)) for key in keys))

    def _spec(self, key: str) -> Spec:
        return next(spec for spec in self.specs if spec.key == key)

    def field_widget(self, key: str) -> QWidget | None:
        field = self.inputs.get(key)
        return field.focus if field is not None else None

    def read(self, original):
        """``original`` with the form's values (a copy); only the values the
        user changed are written (module docstring). Raises
        :class:`FieldError` for a field that cannot be read."""
        import copy

        record = copy.deepcopy(original)
        for spec in self.specs:
            old = get_value(original, spec.key, spec.default)
            if self.shown(spec):
                new = self.inputs[spec.key].value()
            elif spec.clear is not MISSING:
                new = spec.clear
            else:
                continue
            if _same(new, old):
                continue
            set_value(record, spec.key, new, self._makers)
        return record
