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

"""A labelled form for an open ``params`` dict, driven by parameter specs.

Used by the sensor/actuator dialog and the spacecraft dialog's Attitude
control tab. Both used to show a bullet list of every key above a raw
JSON box; real user feedback called that cramped and unreadable. Here
each known parameter gets its own row:

- the label is a short name, with the unit shown in the field;
- the full description is in the tooltip;
- an optional parameter's label is a checkbox (unticked = the default is
  used and the key is left out of ``params``);
- a 3-component vector gets x/y/z boxes, plus Normalize for directions;
- keys the specs don't know stay editable in a collapsed "Advanced" JSON box.

A spec is any object with ``key``, ``required``, ``example`` and
``help_text`` attributes. It may also have ``normalizable`` (bool) and
``label`` (str) attributes.

The form is a scope of :mod:`gui.field_paths` at ``path`` (the dict's
field, e.g. ``params``): each row's widgets are tagged with their key, a
vector's boxes with ``key[0]`` to ``key[2]``, and the Advanced box with
the dict itself (slice TR-R1a-18).
"""

from __future__ import annotations

import json
import math
import re

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLayout,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .field_paths import scope, tag
from .theme import FORM_SPACING, set_role
from . import native_pages, units
from .display_units import RAD_TO_DEG, file_value, set_file_value
from .widgets import VECTOR_FIELD_MAX_WIDTH_PX, ComboBox, PreciseDoubleSpinBox, style_number


def is_vector(spec) -> bool:
    return isinstance(spec.example, list) and len(spec.example) == 3


def short_label(spec) -> tuple[str, str]:
    """(label, unit) for a spec. The text before " – " (or " -- ") in the
    help is used. For example, "1-sigma gyro noise [rad/s] – ..." gives
    ("1-sigma gyro noise", "rad/s"). A non-empty ``spec.label`` overrides
    the label text."""
    first = re.split(" (?:–|--) ", spec.help_text, maxsplit=1)[0]
    unit = ""
    if "[" in first and "]" in first:
        unit = first[first.rfind("[") + 1:first.rfind("]")]
        first = first[:first.rfind("[")]
    text = getattr(spec, "label", "") or first.split(",")[0].strip().rstrip(":") or spec.key
    return text[:1].upper() + text[1:], ("" if unit in ("-", "") else unit)


# A rate is shown in deg/s, as everywhere else in the app; the file keeps
# rad/s (audit 2026-12 HF-14). {file unit: (shown unit, factor)}.
DISPLAY_UNITS = {"rad/s": ("deg/s", RAD_TO_DEG)}


def _factor(spec) -> float:
    """The factor from the file's value to the value a number box shows."""
    if isinstance(spec.example, (bool, str)) or (isinstance(spec.example, int) and not is_vector(spec)):
        return 1.0
    _text, unit = short_label(spec)
    return DISPLAY_UNITS.get(unit, (unit, 1.0))[1]


def choices(spec) -> list[str]:
    """Quoted option names listed in a string spec's help text, e.g.
    'none' / 'stuck_current'. Empty when fewer than two are listed."""
    found = re.findall(r"'([A-Za-z0-9_]+)'", spec.help_text)
    return list(dict.fromkeys(found)) if len(found) >= 2 else []


def _described(spec) -> tuple[str, str, str]:
    """The label of ``spec``'s row, the unit its field shows, and the tip."""
    text, unit = short_label(spec)
    tooltip = f"{spec.key}: {spec.help_text}"
    if _factor(spec) != 1.0:
        shown = DISPLAY_UNITS[unit][0]
        tooltip += f"\nShown in {units.plot_unit(shown)}, saved in the scenario in {unit} ({spec.key})."
        unit = shown
    return text, unit, tooltip


def _native_row(spec, option) -> dict:
    """``spec`` as the C++ page takes it; ``option``: (choices, editable) of a text."""
    text, unit, tooltip = _described(spec)
    kind = ("yes" if isinstance(spec.example, bool) else "text" if isinstance(spec.example, str)
            else "vector" if is_vector(spec) else "number")
    names, editable = option if option is not None else (choices(spec), not choices(spec))
    return {"key": spec.key, "text": text, "unit": unit, "tip": tooltip, "kind": kind, "required": spec.required,
            "whole": kind == "number" and isinstance(spec.example, int), "scale": _factor(spec),
            "choices": list(names) if kind == "text" else [], "editable": editable,
            "normalizable": getattr(spec, "normalizable", True), "example": spec.example}


def _component_box() -> QDoubleSpinBox:
    box = PreciseDoubleSpinBox()
    box.setRange(-1.0e6, 1.0e6)
    box.setDecimals(6)
    box.setSingleStep(0.1)
    box.setFixedWidth(130)
    return box


def _laid_out_width(widget: QWidget) -> int:
    """[px] the width a layout gives ``widget`` on a line with room: its
    size hint within its least and largest width (a box of fixed width)."""
    return widget.sizeHint().expandedTo(widget.minimumSize()).boundedTo(widget.maximumSize()).width()


class _VectorRow(QWidget):
    """A vector's x, y and z boxes and its unit on one line, and Normalize
    after them where the line has room, else under them. Normalize beside
    the boxes held the Attitude control page and the sensor and actuator
    forms wider than the room the Inspector leaves at 1280 x 720 (Windows
    fonts, audit 2026-12 VC-01): the row's least width is now that of its
    boxes and unit."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("vectorRow")
        # The row takes the form's width, as the line with a stretch at its end did; resizeEvent then knows the room.
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)  # narrower than one line: see resizeEvent
        self._items: list[QWidget] = []
        self.extra: QWidget | None = None
        self._wide = True

    def add(self, widget: QWidget) -> None:
        """The next widget of the first line."""
        self.layout().addWidget(widget, 0, len(self._items))
        self._items.append(widget)
        self._keep_left()

    def _keep_left(self) -> None:
        """Only the column after Normalize's stretches: the line keeps to the
        left, and no widget of it is stretched."""
        grid = self.layout()
        for column in range(grid.columnCount() + 1):
            grid.setColumnStretch(column, 0)
        grid.setColumnStretch(len(self._items) + 1, 1)

    def set_extra(self, widget: QWidget) -> None:
        """Normalize: beside the line where it fits, else under it."""
        self.extra = widget
        self._place()

    def _place(self) -> None:
        grid = self.layout()
        grid.removeWidget(self.extra)
        if self._wide:
            grid.addWidget(self.extra, 0, len(self._items))
        else:
            grid.addWidget(self.extra, 1, 0, 1, len(self._items), Qt.AlignmentFlag.AlignLeft)

    def _spacing(self) -> int:
        spacing = self.layout().horizontalSpacing()  # [px]
        return spacing if spacing >= 0 else self.style().pixelMetric(QStyle.PixelMetric.PM_LayoutHorizontalSpacing)

    def _line_width(self, extra: bool) -> int:
        """[px] the first line's width, with Normalize or without it."""
        widgets = self._items + ([self.extra] if extra and self.extra is not None else [])
        margins = self.contentsMargins()
        return (margins.left() + margins.right() + sum(_laid_out_width(w) for w in widgets)
                + self._spacing() * max(len(widgets) - 1, 0))

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        return QSize(self._line_width(True), super().sizeHint().height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        return QSize(self._line_width(False), self.layout().minimumSize().height())

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        wide = event.size().width() >= self._line_width(True)
        if self.extra is not None and wide != self._wide:
            self._wide = wide
            self._place()
            self.updateGeometry()  # one line more or less: a new height


class ParamForm(QWidget):
    """Form rows for a list of specs, plus a collapsed JSON box for extras.

    Call :meth:`set_specs` to (re)build it. :meth:`params` returns the
    merged dict (form values win over extras with the same key).
    """

    changed = Signal()

    def __init__(self, parent: QWidget | None = None, show_advanced: bool = True, path: str = ""):
        super().__init__(parent)
        scope(self, path)  # the dict this form edits (gui.field_paths)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(FORM_SPACING["row"])
        self.form = QFormLayout()
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        self.form.setVerticalSpacing(FORM_SPACING["row"])
        self.form.setHorizontalSpacing(FORM_SPACING["label"])
        layout.addLayout(self.form)

        self.advanced_toggle = QToolButton()
        self.advanced_toggle.setText("Advanced: other parameters (JSON)")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.advanced_toggle.setArrowType(Qt.ArrowType.RightArrow)
        self.advanced_toggle.toggled.connect(self._on_advanced_toggled)
        layout.addWidget(self.advanced_toggle)  # parent it first: shown parentless it would be a window
        self.advanced_toggle.setVisible(show_advanced)
        self.params_edit = QPlainTextEdit("{}")
        self.params_edit.setTabChangesFocus(True)
        self.params_edit.setPlaceholderText('Extra parameters the form above does not cover, e.g. {"key": 1.0}')
        self.params_edit.setFixedHeight(90)
        self.params_edit.setVisible(False)
        self.params_edit.textChanged.connect(self.changed)
        tag(self.params_edit, "")  # its keys are the dict's own
        layout.addWidget(self.params_edit)

        self._page: native_pages.NativePage | None = None  # the rows in C++, where the installation has them (CPP-12)
        self.fields: dict = {}  # key -> (spec, include checkbox or None, widget)
        self.vector_boxes: dict[str, tuple[QDoubleSpinBox, QDoubleSpinBox, QDoubleSpinBox]] = {}

    # -- building ------------------------------------------------------
    def set_specs(self, specs, params: dict, options: dict | None = None,
                  empty_text: str = "No parameters.", group_headings: bool = True) -> None:
        """Rebuild the rows.

        ``options`` maps a string key to ``(choices, editable)``. It
        overrides the choices taken from the help text, e.g. for a list of
        the scenario's ground stations.
        """
        while self.form.rowCount():
            self.form.removeRow(0)
        if self._page is not None:
            self.layout().removeWidget(self._page)
            self._page.hide()
            self._page.deleteLater()
            self._page = None
        self.fields.clear()
        self.vector_boxes.clear()
        options = options or {}
        specs = list(specs)
        required = [spec for spec in specs if spec.required]
        optional = [spec for spec in specs if not spec.required]
        if native_pages.library() is not None:
            self._add_native_rows([*required, *optional], params, options, empty_text, group_headings)
            required, optional = [], []
        for title, group in (("Required", required), ("Optional", optional)):
            if not group:
                continue
            if group_headings and required:
                heading = QLabel(title)
                set_role(heading, role="heading", tone="secondary")
                self.form.addRow(heading)
            for spec in group:
                self._add_row(spec, params, options.get(spec.key))
        if not specs and self._page is None:
            empty = QLabel(empty_text)
            set_role(empty, tone="secondary")
            self.form.addRow(empty)
        known = {spec.key for spec in specs}
        extras = {k: v for k, v in params.items() if k not in known}
        self.params_edit.blockSignals(True)
        self.params_edit.setPlainText(json.dumps(extras, indent=2) if extras else "{}")
        self.params_edit.blockSignals(False)
        self.advanced_toggle.setChecked(bool(extras))

    def _add_native_rows(self, specs: list, params: dict, options: dict, empty_text: str, headings: bool) -> None:
        """The rows of ``specs`` (the required ones first) as a C++ page
        (``cpp/pages/params_page.cpp``), under the names of the rows made here."""
        self._page = native_pages.NativePage("params", {
            "params": [_native_row(spec, options.get(spec.key)) for spec in specs],
            "emptyText": empty_text, "headings": headings})
        self._page.load({spec.key: params[spec.key] for spec in specs if spec.key in params})
        self.layout().insertWidget(1, self._page)  # over the Advanced box
        for spec in specs:
            if is_vector(spec):
                self.vector_boxes[spec.key] = tuple(self._page.field(f"{spec.key}[{k}]") for k in range(3))
            field = self._page.field(spec.key)
            self.fields[spec.key] = (spec, None if spec.required else self._page.field(f"{spec.key}?"), field)
            if _factor(spec) != 1.0:  # the file's own digits, until the user changes them
                self._set_value(spec, field, params.get(spec.key, spec.example))
        self._page.changed.connect(self.changed)

    def _add_row(self, spec, params: dict, option) -> None:
        text, unit, tooltip = _described(spec)
        widget = self._make_widget(spec, unit, option)
        self._set_value(spec, widget, params.get(spec.key, spec.example))
        widget.setToolTip(tooltip)
        tag(widget, spec.key)
        if spec.required:
            label = QLabel(text)
            label.setToolTip(tooltip)
            include = None
        else:
            label = include = QCheckBox(text)
            tag(include, spec.key)  # unticked leaves the key out
            include.setToolTip(f"{tooltip}\n\nUnticked: the default is used.")
            include.setChecked(spec.key in params)
            widget.setEnabled(spec.key in params)
            include.toggled.connect(widget.setEnabled)
            include.toggled.connect(self.changed)
        if is_vector(spec):
            # x/y/z boxes on their own indented line under the label, so a
            # vector never widens the whole form's field column.
            self.form.addRow(label)
            # Line up under the label text: past a check box's indicator and its gap.
            indent = 0 if include is None else (
                include.style().pixelMetric(QStyle.PixelMetric.PM_IndicatorWidth, None, include)
                + include.style().pixelMetric(QStyle.PixelMetric.PM_CheckBoxLabelSpacing, None, include))
            widget.setContentsMargins(indent, 0, 0, 0)
            self.form.addRow(widget)
        else:
            self.form.addRow(label, widget)
        self.fields[spec.key] = (spec, include, widget)

    def _make_widget(self, spec, unit: str, option):
        example = spec.example
        if isinstance(example, bool):
            box = QCheckBox("Yes")
            box.toggled.connect(self.changed)
            return box
        if isinstance(example, str):
            names, editable = option if option is not None else (choices(spec), not choices(spec))
            combo = ComboBox()
            combo.setEditable(editable)
            combo.addItems(list(names))
            combo.setMinimumWidth(220)
            combo.currentTextChanged.connect(self.changed)
            return combo
        if is_vector(spec):
            boxes = tuple(_component_box() for _ in range(3))
            holder = _VectorRow()
            for index, (axis, box) in enumerate(zip("xyz", boxes)):
                tag(box, f"{spec.key}[{index}]")
                box.setPrefix(f"{axis}  ")
                box.valueChanged.connect(self.changed)
                style_number(box, max_width=VECTOR_FIELD_MAX_WIDTH_PX)
                holder.add(box)
            if unit:
                holder.add(QLabel(units.display(unit) or unit))  # typeset, as the fields' suffixes are
            if getattr(spec, "normalizable", True):
                normalize = QPushButton("Normalize")
                normalize.setAutoDefault(False)
                normalize.setToolTip("Rescale to a unit vector (keeps the direction).")
                normalize.clicked.connect(lambda _checked, k=spec.key: self.normalize(k))
                holder.set_extra(normalize)
            self.vector_boxes[spec.key] = boxes
            return holder
        box = PreciseDoubleSpinBox()
        box.setRange(-1.0e12, 1.0e12)
        box.setDecimals(0 if isinstance(example, int) else 3)
        style_number(box, unit or None)  # the unit typeset as every form shows it (M4a)
        box.setFixedWidth(200)
        box.valueChanged.connect(self.changed)
        return box

    def _set_value(self, spec, widget, value) -> None:
        factor = _factor(spec)
        if factor != 1.0 and is_vector(spec):
            for box, component in zip(self.vector_boxes[spec.key], value):
                set_file_value(box, float(component), factor)
            return
        if factor != 1.0:
            set_file_value(widget, float(value), factor)
            return
        if isinstance(spec.example, bool):
            widget.setChecked(bool(value))
        elif isinstance(spec.example, str):
            text = str(value)
            if text and widget.findText(text) < 0:
                widget.addItem(text)
            if text:
                widget.setCurrentText(text)
        elif is_vector(spec):
            for box, component in zip(self.vector_boxes[spec.key], value):
                box.setValue(float(component))
        else:
            widget.setValue(value)

    @staticmethod
    def _value(spec, widget, vector_boxes):
        if isinstance(spec.example, bool):
            return widget.isChecked()
        if isinstance(spec.example, str):
            return widget.currentText().strip()
        factor = _factor(spec)
        if is_vector(spec):
            return [file_value(box, factor) for box in vector_boxes[spec.key]]
        if isinstance(spec.example, int):
            return int(round(widget.value()))
        return file_value(widget, factor)

    # -- access --------------------------------------------------------
    def include_box(self, key: str) -> QCheckBox | None:
        entry = self.fields.get(key)
        return entry[1] if entry else None

    def widget(self, key: str):
        entry = self.fields.get(key)
        return entry[2] if entry else None

    def set_value(self, key: str, value, include: bool = True) -> None:
        spec, box, widget = self.fields[key]
        self._set_value(spec, widget, value)
        if box is not None:
            box.setChecked(include)

    def form_params(self) -> dict:
        params = {}
        for key, (spec, include, widget) in self.fields.items():
            if include is None or include.isChecked():
                params[key] = self._value(spec, widget, self.vector_boxes)
        return params

    def extra_params(self) -> dict:
        text = self.params_edit.toPlainText().strip() or "{}"
        try:
            params = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"the advanced params are not valid JSON: {exc}") from exc
        if not isinstance(params, dict):
            raise ValueError("the advanced params must be a JSON object (e.g. {\"noise_std\": 0.01})")
        return params

    def params(self) -> dict:
        """Extras first, then the form's values (the form wins on a clash)."""
        params = {k: v for k, v in self.extra_params().items() if k not in self.fields}
        params.update(self.form_params())
        return params

    def normalize(self, key: str) -> None:
        x, y, z = self.vector_boxes[key]
        magnitude = math.sqrt(x.value() ** 2 + y.value() ** 2 + z.value() ** 2)
        if magnitude > 0.0:
            x.setValue(x.value() / magnitude)
            y.setValue(y.value() / magnitude)
            z.setValue(z.value() / magnitude)

    def _on_advanced_toggled(self, checked: bool) -> None:
        self.params_edit.setVisible(checked)
        self.advanced_toggle.setArrowType(Qt.ArrowType.DownArrow if checked else Qt.ArrowType.RightArrow)
