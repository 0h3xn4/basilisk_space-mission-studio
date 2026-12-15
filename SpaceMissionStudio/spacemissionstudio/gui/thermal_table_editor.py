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
"""The editor of a temperature table in the thermal model (thermal review
TH-07): a node's specific heat by temperature, cp(T), or a conductor's
conductivity by temperature, k(T). They were JSON typed into a table cell
("[[-50, 410], [50, 395]]").

The editor sits on the page under its table (no dialog: modal dialogs are
for destructive confirmations only, CLAUDE.md). It shows one row per
point, a temperature and a value, each a number field that keeps the
value exactly, and a plot of the table as the solver reads it (linear
between the points, held beyond its ends). Each change that gives a valid
table (at least two rows, temperatures increasing, values above zero: the
schema's rule) is written to the cell as the same JSON at once; until
then the editor says what is wrong and the cell keeps its last valid
table. No row: no table."""

from __future__ import annotations

import json

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .theme import SERIES_COLORS, SPACE, TOKENS, numeric_font, set_role
from .widgets import precise_spin

_ABSOLUTE_ZERO_C = -273.15  # [degC]
_MAX_C = 2000.0  # [degC] the schema's plausibility ceiling
_MAX_VALUE = 1.0e6  # [J/(kg*K)] or [W/(m*K)] far above any material
_PLOT_HEIGHT_PX = 10 * SPACE["lg"]  # [px]
_NEW_STEP_C = 50.0  # [degC] a new row lies this far above the last one

#: The table's field -> (its symbol, the value's label and unit, what a first row starts at).
TABLES = {
    "specific_heat_table": ("cp(T)", "cp [J/(kg·K)]", 900.0),
    "conductivity_table": ("k(T)", "k [W/(m·K)]", 150.0),
}


def table_problem(rows: list) -> str:
    """Why ``rows`` ([[degC, value], ...]) is not a table the solver takes
    (the schema's rule), or "" when it is one. No row is no table."""
    if not rows:
        return ""
    if len(rows) < 2:
        return "Give at least two rows, or none."
    for k in range(len(rows) - 1):
        if not rows[k][0] < rows[k + 1][0]:
            return f"Row {k + 2}: the temperature must be above the row before ({rows[k][0]:g} °C)."
    for k, row in enumerate(rows):
        if not row[1] > 0.0:
            return f"Row {k + 1}: the value must be above zero."
    return ""


class TablePlot(QWidget):
    """The table as the solver reads it: points joined by lines, held flat
    beyond the first and last (a dashed line to the plot's edges)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.rows: list = []
        self.setMinimumHeight(_PLOT_HEIGHT_PX)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolTip("The table as the solve reads it: linear between the rows, constant beyond the ends.")

    def set_rows(self, rows: list) -> None:
        self.rows = [list(row) for row in rows]
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt API name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        margin = SPACE["lg"]
        box = QRectF(self.rect()).adjusted(4 * margin, margin, -margin, -2 * margin)
        painter.setPen(QPen(QColor(TOKENS["text.secondary"]), 1))
        painter.drawRect(box)
        points = sorted(self.rows)
        if len(points) < 2:
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, "Two rows or more draw the table.")
            painter.end()
            return
        t_low, t_high = points[0][0], points[-1][0]
        v_low, v_high = min(p[1] for p in points), max(p[1] for p in points)
        span_t = (t_high - t_low) or 1.0
        span_v = (v_high - v_low) or max(abs(v_high), 1.0)
        t_low, t_high = t_low - 0.1 * span_t, t_high + 0.1 * span_t
        v_low, v_high = v_low - 0.1 * span_v, v_high + 0.1 * span_v

        def at(t: float, v: float) -> QPointF:
            return QPointF(box.left() + (t - t_low) / (t_high - t_low) * box.width(),
                           box.bottom() - (v - v_low) / (v_high - v_low) * box.height())

        painter.setFont(numeric_font())
        for v, flag in ((v_high, Qt.AlignmentFlag.AlignTop), (v_low, Qt.AlignmentFlag.AlignBottom)):
            painter.drawText(QRectF(0, box.top(), box.left() - SPACE["sm"], box.height()),
                             Qt.AlignmentFlag.AlignRight | flag, f"{v:.4g}")
        for t, flag in ((t_low, Qt.AlignmentFlag.AlignLeft), (t_high, Qt.AlignmentFlag.AlignRight)):
            painter.drawText(QRectF(box.left(), box.bottom() + SPACE["xs"], box.width(), 2 * margin),
                             flag | Qt.AlignmentFlag.AlignTop, f"{t:.4g} °C")
        line = QColor(SERIES_COLORS[0])
        held = QPen(line, 1.5, Qt.PenStyle.DashLine)
        painter.setPen(held)
        painter.drawLine(at(t_low, points[0][1]), at(points[0][0], points[0][1]))
        painter.drawLine(at(points[-1][0], points[-1][1]), at(t_high, points[-1][1]))
        painter.setPen(QPen(line, 2))
        painter.drawPolyline(QPolygonF([at(t, v) for t, v in points]))
        painter.setBrush(line)
        for t, v in points:
            painter.drawEllipse(at(t, v), 3, 3)
        painter.end()


class TemperatureTableEditor(QWidget):
    """Edit a temperature table ("specific_heat_table" or
    "conductivity_table"). :meth:`set_table` shows one; ``changed`` gives
    the cell's text (JSON, blank for none) after each change that makes a
    valid table; Done (``closed``) puts the editor away."""

    changed = Signal(str)
    closed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.field = ""
        self._first_value = 0.0
        self._loading = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["sm"], 0, 0)
        self.title = set_role(QLabel(""), role="heading")
        layout.addWidget(self.title)
        self.intro = set_role(QLabel(""), tone="secondary")
        self.intro.setWordWrap(True)
        layout.addWidget(self.intro)
        self.grid = QGridLayout()
        self.grid.addWidget(set_role(QLabel("T [°C]"), tone="secondary"), 0, 0)
        self.value_heading = set_role(QLabel(""), tone="secondary")
        self.grid.addWidget(self.value_heading, 0, 1)
        self.grid.setColumnStretch(3, 1)
        layout.addLayout(self.grid)
        self.rows: list[tuple] = []  # (temperature field, value field, remove button)
        self.add_button = QPushButton("Add row")
        self.add_button.setToolTip(f"A row {_NEW_STEP_C:g} °C above the last one, with its value.")
        self.add_button.clicked.connect(lambda: self.add_row())
        self.done_button = QPushButton("Done")
        self.done_button.setToolTip("Put the table editor away (each valid change is already in the model).")
        self.done_button.clicked.connect(self.closed.emit)
        row = QHBoxLayout()
        row.addWidget(self.add_button)
        row.addStretch(1)
        row.addWidget(self.done_button)
        layout.addLayout(row)
        self.plot = TablePlot()
        layout.addWidget(self.plot)
        self.status_label = set_role(QLabel(""), tone="secondary")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

    def set_table(self, field: str, owner: str, rows: list | None) -> None:
        """Show table ``field`` of record ``owner``; ``rows`` its value (None: no table)."""
        symbol, value_label, self._first_value = TABLES[field]
        self.field = field
        self.title.setText(f"{symbol} of {owner}")
        self.intro.setText(f"{symbol}: one row per temperature. The solve reads the table linearly between the "
                           "rows and holds the end values beyond them. No row: no table.")
        self.value_heading.setText(value_label)
        self._loading = True
        while self.rows:
            self.remove_row(0)
        for t, v in rows or []:
            self.add_row(float(t), float(v))
        self._loading = False
        self._changed()

    def add_row(self, temperature: float | None = None, value: float | None = None) -> None:
        """Add a row (by default, :data:`_NEW_STEP_C` above the last, with its value)."""
        last = self.table()
        if temperature is None:
            temperature = last[-1][0] + _NEW_STEP_C if last else 20.0
        if value is None:
            value = last[-1][1] if last else self._first_value
        t = precise_spin(_ABSOLUTE_ZERO_C, _MAX_C, temperature, decimals=1, suffix="degC")
        v = precise_spin(0.0, _MAX_VALUE, value, decimals=1)
        remove = QPushButton("Remove")
        remove.setToolTip("Remove this row.")
        entry = (t, v, remove)
        remove.clicked.connect(lambda: self.remove_row(self.rows.index(entry)))
        for field in (t, v):
            field.valueChanged.connect(self._changed)
        index = len(self.rows) + 1
        for column, widget in enumerate(entry):
            self.grid.addWidget(widget, index, column)
        self.rows.append(entry)
        self._changed()

    def remove_row(self, index: int) -> None:
        for widget in self.rows.pop(index):
            self.grid.removeWidget(widget)
            widget.deleteLater()
        for row, entry in enumerate(self.rows, start=1):  # the grid's rows follow the list
            for column, widget in enumerate(entry):
                self.grid.addWidget(widget, row, column)
        self._changed()

    def table(self) -> list:
        """The rows as the fields hold them: [[degC, value], ...]."""
        return [[t.value(), v.value()] for t, v, _remove in self.rows]

    def problem(self) -> str:
        """Why the rows are not a table yet, or ""."""
        return table_problem(self.table())

    def _changed(self, *_args) -> None:
        if self._loading:
            return
        rows = self.table()
        self.plot.set_rows(rows)
        self.plot.setVisible(len(rows) >= 2)
        problem = table_problem(rows)
        if problem:
            self.status_label.setText(f"{problem} The model keeps the last valid table until then.")
            return
        self.status_label.setText("No table." if not rows else "")
        self.changed.emit(self.cell_text())

    def cell_text(self) -> str:
        """The table cell's text: the table as JSON, blank for none."""
        rows = self.table()
        return json.dumps(rows) if rows else ""
