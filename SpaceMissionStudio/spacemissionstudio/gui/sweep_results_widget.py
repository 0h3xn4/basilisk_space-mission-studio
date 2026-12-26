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

"""Results › Sweep: a parameter sweep's points (UXR-S4 part 2, decisions
PS-9 to PS-12).

:class:`SweepWorker` runs ``engine.sweep.run_sweep`` off the GUI thread:
the points fly in child processes there, and each point that ends comes
back as ``point_done``. Cancel ends every child and keeps the points that
finished (decision PS-6).

:class:`SweepResultsWidget` shows a sweep's ``sweep.json``: a line under
the title (how many points flew, how many meet every requirement), the
chart and the table of points. The chart draws one outcome against a
variable: a line for one variable, a heat map for two (the other
variables held at the values of the point picked in the table). A point
that meets every requirement is drawn filled, one that does not hollow,
and the requirement's limit on that outcome is a dashed line (decision
PS-10). **Fly this point** flies the point picked again as an ordinary
run (decision PS-5), **Export CSV...** writes the table with its
provenance beside it, and **Open sweep...** reads a sweep folder.
"""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .data_table import DataTable, Row
from .lifetime_sweep_section import nice_ticks
from .theme import PALETTE, SERIES_COLORS, set_role
from .widgets import ComboBox, set_off_reason

_MARKS = {
    "met": ("circle-check", "status.normal", "status.normal.text"),
    "yes": ("circle-check", "status.normal", "status.normal.text"),
    "not met": ("triangle-alert", "status.caution", "status.caution.text"),
    "no": ("triangle-alert", "status.caution", "status.caution.text"),
    "not evaluated": ("circle-minus", "status.standby", "status.standby.text"),
    "invalid": ("circle-minus", "status.standby", "status.standby.text"),
    "failed": ("triangle-alert", "status.warning", "status.warning.text"),
    "cancelled": ("circle-minus", "status.standby", "status.standby.text"),
}


class SweepWorker(QThread):
    """``engine.sweep.run_sweep`` in a thread: ``point_done(done, total,
    text)`` as each point ends; ``finished_ok(run)`` with the
    ``engine.sweep.SweepRun``; ``failed(message)`` when the sweep cannot
    start or stops on an error."""

    point_done = Signal(int, int, str)
    finished_ok = Signal(object)
    failed = Signal(str)

    def __init__(self, scenario, folder: Path, allow_scripts: bool = False, overwrite: bool = False,
                 scenario_file: dict | None = None, model_base_dir: str | None = None, parent=None):
        super().__init__(parent)
        self.scenario = scenario
        self.folder = Path(folder)
        self.allow_scripts = allow_scripts  # the user agreed to the Mission Sequence's script blocks
        self.overwrite = overwrite  # the user agreed to replace an earlier sweep in the folder
        self.scenario_file = scenario_file
        self.model_base_dir = model_base_dir
        self._cancel = False

    def request_cancel(self) -> None:
        """Stop the sweep: its processes end, the finished points stay."""
        self._cancel = True

    def run(self) -> None:
        from ..engine import sweep

        def on_point(point, done, total):
            text = f"point {point.index}: {point.status}" + (f" ({point.reason})" if point.reason else "")
            self.point_done.emit(done, total, text)

        try:
            run = sweep.run_sweep(self.scenario, self.folder, allow_scripts=self.allow_scripts,
                                  overwrite=self.overwrite, scenario_file=self.scenario_file,
                                  model_base_dir=self.model_base_dir, on_point=on_point,
                                  should_cancel=lambda: self._cancel)
        except sweep.SweepError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # noqa: BLE001 -- any failure reaches the window, never ends the thread silently
            self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.finished_ok.emit(run)


def _number(value) -> float | None:
    return value if isinstance(value, (int, float)) and math.isfinite(value) else None


class SweepChart(QWidget):
    """One outcome against one variable (a line) or two (a heat map); see
    the module docstring. :meth:`set_line` and :meth:`set_heat` give it
    its points; the texts are its axes' titles."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._kind = ""  # "line", "heat" or "" (nothing to draw)
        self._line: list = []  # [(x, y, meets)]: meets True, False or None (no requirements)
        self._heat: list = []  # [(x, y, value, meets)]
        self._limits: list = []  # [float]: a requirement's limit on the outcome
        self._titles = ("", "")
        self._empty = "Pick an outcome to draw."

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt override
        return QSize(480, 260)

    def set_empty(self, text: str) -> None:
        self._kind, self._empty = "", text
        self.update()

    def set_line(self, points: list, limits: list, x_title: str, y_title: str) -> None:
        self._kind, self._line, self._limits, self._titles = "line", list(points), list(limits), (x_title, y_title)
        self.update()

    def set_heat(self, cells: list, x_title: str, y_title: str) -> None:
        self._kind, self._heat, self._titles = "heat", list(cells), (x_title, y_title)
        self.update()

    def kind(self) -> str:
        return self._kind

    def line_points(self) -> list:
        return list(self._line)

    def heat_cells(self) -> list:
        return list(self._heat)

    def paintEvent(self, event) -> None:  # noqa: N802 -- Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(PALETTE["surface"]))
        ink = QColor(PALETTE["text"])
        muted = QColor(PALETTE["text_muted"])
        area = QRectF(self.rect()).adjusted(64, 12, -16, -40)
        if not self._kind or area.width() < 40 or area.height() < 40:
            painter.setPen(muted)
            painter.drawText(QRectF(self.rect()), Qt.AlignmentFlag.AlignCenter, self._empty)
            return
        if self._kind == "line":
            xs = [p[0] for p in self._line]
            ys = [p[1] for p in self._line] + list(self._limits)
        else:
            xs = [c[0] for c in self._heat]
            ys = [c[1] for c in self._heat]
        x_low, x_high = _span(xs)
        y_low, y_high = _span(ys)

        def at(x, y) -> QPointF:
            return QPointF(area.left() + (x - x_low) / (x_high - x_low) * area.width(),
                           area.bottom() - (y - y_low) / (y_high - y_low) * area.height())

        painter.setPen(QPen(QColor(PALETTE["border"]), 1))
        painter.drawRect(area)
        painter.setPen(muted)
        for tick in nice_ticks(x_low, x_high):
            point = at(tick, y_low)
            painter.drawText(QRectF(point.x() - 40, area.bottom() + 4, 80, 16), Qt.AlignmentFlag.AlignHCenter,
                             f"{tick:g}")
        for tick in nice_ticks(y_low, y_high):
            point = at(x_low, tick)
            painter.drawText(QRectF(area.left() - 62, point.y() - 8, 58, 16),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{tick:g}")
        painter.setPen(ink)
        painter.drawText(QRectF(area.left(), area.bottom() + 20, area.width(), 18), Qt.AlignmentFlag.AlignHCenter,
                         self._titles[0])
        painter.save()
        painter.translate(12, area.center().y())
        painter.rotate(-90)
        painter.drawText(QRectF(-area.height() / 2, -10, area.height(), 18), Qt.AlignmentFlag.AlignHCenter,
                         self._titles[1])
        painter.restore()
        if self._kind == "line":
            self._paint_line(painter, at, x_low, x_high)
        else:
            self._paint_heat(painter, at, area)

    def _paint_line(self, painter, at, x_low, x_high) -> None:
        colour = QColor(SERIES_COLORS[0])
        painter.setPen(QPen(QColor(PALETTE["warning"]), 1, Qt.PenStyle.DashLine))
        for limit in self._limits:
            painter.drawLine(at(x_low, limit), at(x_high, limit))
        ordered = sorted(self._line)
        painter.setPen(QPen(colour, 2))
        for (x0, y0, _m0), (x1, y1, _m1) in zip(ordered, ordered[1:]):
            painter.drawLine(at(x0, y0), at(x1, y1))
        for x, y, meets in ordered:
            painter.setBrush(colour if meets is not False else Qt.BrushStyle.NoBrush)
            painter.drawEllipse(at(x, y), 4, 4)

    def _paint_heat(self, painter, at, area) -> None:
        xs = sorted({c[0] for c in self._heat})
        ys = sorted({c[1] for c in self._heat})
        values = [c[2] for c in self._heat if c[2] is not None]
        low, high = _span(values) if values else (0.0, 1.0)
        width = area.width() / len(xs)
        height = area.height() / len(ys)
        base = QColor(SERIES_COLORS[0])
        for x, y, value, meets in self._heat:
            column, row = xs.index(x), ys.index(y)
            cell = QRectF(area.left() + column * width, area.bottom() - (row + 1) * height, width, height)
            if value is None:
                painter.fillRect(cell, QColor(PALETTE["surface_alt"]))
                continue
            shade = QColor(base)
            shade.setAlphaF(0.15 + 0.85 * (value - low) / (high - low))
            painter.fillRect(cell, shade)
            if meets:
                painter.setPen(QPen(QColor(PALETTE["success"]), 2))
                painter.drawRect(cell.adjusted(1, 1, -1, -1))


def _span(values) -> tuple[float, float]:
    """(low, high) of ``values``, widened when they are all the same."""
    finite = [v for v in values if _number(v) is not None]
    if not finite:
        return 0.0, 1.0
    low, high = min(finite), max(finite)
    if high == low:
        pad = abs(low) * 0.1 or 1.0
        return low - pad, high + pad
    pad = (high - low) * 0.05
    return low - pad, high + pad


class SweepResultsWidget(QWidget):
    """Results › Sweep (module docstring). ``point_requested(folder,
    index)``: Fly this point; ``open_requested``: Open sweep...;
    ``export_requested``: Export CSV..."""

    point_requested = Signal(str, int)
    open_requested = Signal()
    export_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.sweep = None  # engine.sweep.SweepFile shown
        layout = QVBoxLayout(self)
        self.title_label = QLabel("No sweep yet")
        set_role(self.title_label, role="heading")
        layout.addWidget(self.title_label)
        self.summary_label = QLabel("Run a sweep (the Sweep run mode), or open a sweep folder.")
        self.summary_label.setWordWrap(True)
        set_role(self.summary_label, tone="secondary")
        layout.addWidget(self.summary_label)

        buttons = QHBoxLayout()
        self.open_button = QPushButton("Open sweep...")
        self.open_button.setToolTip("Read a sweep folder (its sweep.json) and show its points.")
        self.open_button.clicked.connect(self.open_requested)
        self.fly_button = QPushButton("Fly this point")
        self.fly_button.setToolTip("Fly the point picked in the table again as an ordinary run, shown like any "
                                   "run: a sweep keeps no series.")
        self.fly_button.clicked.connect(self._on_fly)
        self.export_button = QPushButton("Export CSV...")
        self.export_button.setToolTip("Write the table of points as CSV, with its provenance beside it.")
        self.export_button.clicked.connect(self.export_requested)
        for button in (self.open_button, self.fly_button, self.export_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        choices = QFormLayout()
        self.outcome_combo = ComboBox()
        self.outcome_combo.setToolTip("The outcome the chart draws.")
        self.x_combo = ComboBox()
        self.x_combo.setToolTip("The variable along the chart's horizontal axis.")
        self.y_combo = ComboBox()
        self.y_combo.setToolTip("With two variables or more: the variable up the heat map. None draws a line "
                                "against the first, the others held at the point picked.")
        choices.addRow("Outcome", self.outcome_combo)
        choices.addRow("Across", self.x_combo)
        choices.addRow("Up", self.y_combo)
        layout.addLayout(choices)
        splitter = QSplitter(Qt.Orientation.Vertical)
        self.chart = SweepChart()
        splitter.addWidget(self.chart)
        self.table = DataTable("No points.")
        self.table.set_single_pick()
        splitter.addWidget(self.table)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)
        for combo in (self.outcome_combo, self.x_combo, self.y_combo):
            combo.currentIndexChanged.connect(lambda _index: self._draw())
        self.table.row_chosen.connect(lambda _row: (self._draw(), self._update_buttons()))
        self._update_buttons()

    # -- content ------------------------------------------------------------------------------------
    def load_folder(self, folder) -> str:
        """Show the sweep in ``folder``; "" when it was read, else why not."""
        from ..engine import sweep

        try:
            self.show_sweep(sweep.load(folder))
        except sweep.SweepError as exc:
            return str(exc)
        return ""

    def show_sweep(self, kept) -> None:
        """Show ``kept``, an ``engine.sweep.SweepFile``."""
        from ..engine import sweep

        self.sweep = kept
        points = kept.points
        flown = sum(1 for p in points if p.status == sweep.OK)
        meets = sum(1 for p in points if p.verdict == sweep.YES)
        judged = sum(1 for p in points if p.verdict in (sweep.YES, sweep.NO))
        stopped = " (cancelled)" if kept.provenance.get("cancelled") else ""
        self.title_label.setText(f"Sweep of {kept.scenario.name}{stopped}")
        line = f"{flown} of {len(points)} points flew; folder {kept.folder}."
        if judged:
            line += f" {meets} of {judged} meet every requirement."
        elif not kept.requirements:
            line += " No requirements: add them on Scenario › Monte Carlo to judge the points."
        self.summary_label.setText(line)
        columns = sweep.table_columns(kept.variables, kept.requirements, kept.outcome_units)
        rows = []
        for point in points:
            cells = sweep.table_row(point, columns)
            marks = {k: _MARKS[cell] for k, cell in enumerate(cells) if cell in _MARKS and k > 0}
            keys = [_key(cell) for cell in cells]
            rows.append(Row(cells, marks=marks, keys=keys, tooltips={len(cells) - 1: point.reason}
                            if point.reason else {}))
        numeric = [k for k, (key, _h) in enumerate(columns) if key == "index" or key.startswith(("value:", "outcome:"))]
        self.table.set_table([header for _key, header in columns], rows, numeric=numeric,
                             stretch=len(columns) - 1)
        self.table.set_sortable(0)
        self._fill_choices()
        self._update_buttons()
        self._draw()

    def _fill_choices(self) -> None:
        kept = self.sweep
        for combo in (self.outcome_combo, self.x_combo, self.y_combo):
            combo.blockSignals(True)
            combo.clear()
        for key, unit in sorted(kept.outcome_units.items()):
            self.outcome_combo.addItem(f"{key} [{unit}]", userData=key)
        judged = [k for k in (_requirement_key(r) for r in kept.requirements) if k in kept.outcome_units]
        if judged:  # the outcome the first requirement is on: what the study is about
            self.outcome_combo.setCurrentIndex(self.outcome_combo.findData(judged[0]))
        self.y_combo.addItem("None", userData=None)
        for variable in kept.variables:
            title = f"{variable['key']} [{variable['unit']}]"
            self.x_combo.addItem(title, userData=variable["key"])
            self.y_combo.addItem(title, userData=variable["key"])
        if len(kept.variables) > 1:
            self.y_combo.setCurrentIndex(2)
        for combo in (self.outcome_combo, self.x_combo, self.y_combo):
            combo.blockSignals(False)
        self.y_combo.setEnabled(len(kept.variables) > 1)

    def picked_index(self) -> int | None:
        """The point picked in the table (its index in the sweep), or None."""
        row = self.table.chosen_row()
        if row is None or self.sweep is None or not 0 <= row < len(self.sweep.points):
            return None
        return self.sweep.points[row].index

    def _update_buttons(self) -> None:
        from ..engine import sweep

        has = self.sweep is not None
        index = self.picked_index()
        flew = index is not None and self.sweep.points[index].status != sweep.INVALID
        set_off_reason(self.export_button, has, "No sweep shown yet.")
        set_off_reason(self.fly_button, flew,
                       "Pick a point in the table first." if index is None else
                       "This point is invalid: the scenario cannot take its values (its reason is in the table).")

    def _on_fly(self) -> None:
        index = self.picked_index()
        if index is not None and self.sweep is not None:
            self.point_requested.emit(str(self.sweep.folder), index)

    # -- the chart ----------------------------------------------------------------------------------
    def _draw(self) -> None:
        kept = self.sweep
        outcome = self.outcome_combo.currentData()
        x_key = self.x_combo.currentData()
        if kept is None or outcome is None or x_key is None:
            self.chart.set_empty("No outcome to draw: the points that flew have none." if kept is not None
                                 else "Pick an outcome to draw.")
            return
        y_key = self.y_combo.currentData() if self.y_combo.isEnabled() else None
        if y_key == x_key:
            y_key = None
        held = self._held(exclude={x_key, y_key})
        chosen = [p for p in kept.points if all(p.values.get(k) == v for k, v in held.items())]
        unit = kept.outcome_units.get(outcome, "")
        x_title = self.x_combo.currentText()
        if y_key is None:
            points = [(p.values[x_key], p.outcomes[outcome], _meets(p)) for p in chosen
                      if _number(p.outcomes.get(outcome)) is not None]
            limits = [lim for lim in (_limit(r, outcome) for r in kept.requirements) if lim is not None]
            if not points:
                self.chart.set_empty("No point drawn: none of these points has this outcome.")
                return
            self.chart.set_line(points, limits, x_title, f"{outcome} [{unit}]")
        else:
            cells = [(p.values[x_key], p.values[y_key], _number(p.outcomes.get(outcome)), _meets(p))
                     for p in chosen]
            self.chart.set_heat(cells, x_title, self.y_combo.currentText())

    def _held(self, exclude: set) -> dict:
        """The other variables' values: those of the point picked, else of the first point."""
        index = self.picked_index()
        point = self.sweep.points[index if index is not None else 0]
        return {k: v for k, v in point.values.items() if k not in exclude}


def _key(cell: str):
    try:
        return float(cell)
    except ValueError:
        return cell


def _meets(point) -> bool | None:
    from ..engine import sweep

    return {sweep.YES: True, sweep.NO: False}.get(point.verdict)


def _requirement_key(requirement) -> str:
    """The outcome key a requirement is on ("sat-1.lowest_altitude")."""
    from ..schema.scenario import monte_carlo_outcome_key

    data = requirement if isinstance(requirement, dict) else vars(requirement)
    return monte_carlo_outcome_key(str(data.get("spacecraft") or ""), str(data.get("outcome")))


def _limit(requirement, outcome: str) -> float | None:
    """A requirement's limit when it is on ``outcome`` (its key), else None."""
    data = requirement if isinstance(requirement, dict) else vars(requirement)
    if _requirement_key(requirement) != outcome:
        return None
    for bound in ("at_least", "at_most"):
        if _number(data.get(bound)) is not None:
            return float(data[bound])
    return None
