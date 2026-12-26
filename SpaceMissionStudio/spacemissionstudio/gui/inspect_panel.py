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
"""The Inspect panel of a debug run (transparency release R5; slices
TR-R5-10, TR-R5-13, TR-R5-15 and TR-R5-16, decisions DR-13 to DR-19).

It sits on Run › Run in Debug mode, under the run controls. While the run
is paused it reads the run through the request queue
(``gui.run_worker.DebugRequests``), never on the GUI thread:

* **Messages:** each output message of the run, with the module that
  writes it and its spacecraft; the message picked shows its payload in a
  ``ValueSheet`` (name, value, unit). A number of it can be watched, or a
  breakpoint set on it.
* **States:** each spacecraft's states from its dynamics manager.
* **Watches:** the watched fields, their newest values and a live plot of
  them (:class:`WatchPlot`), redrawn a few times a second while the run
  goes.
* **Breakpoints:** add, switch off and remove breakpoints (a time, an
  event of the run, a condition on a watched field); a stop says which one
  held and why. They are kept in the user's settings for the scenario's
  file (decision TR-R5-13 of the design), not in the scenario.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSettings, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFormLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy,
                               QSplitter, QStackedWidget, QVBoxLayout, QWidget)

from ..engine import run_control as rc
from ..engine.watch_probe import WatchError, WatchField
from .data_table import DataTable, Row
from .theme import SPACE, TOKENS, current_theme, on_change, palettes, set_role, ui_font
from .value_sheet import ValueSheet
from .widgets import ComboBox, NumberField, TabWidget, finish_form, set_off_reason

_BREAKPOINTS_KEY = "debug_run/breakpoints/"  # QSettings: + the SHA-256 of the scenario file's path
_REFRESH_MS = 250  # [ms] the watch plot and the counts while the run goes
_NOT_PAUSED = "Pause the run first (F6): the run is read only while it is paused."
_NO_RUN = "Start a debug run first: choose Debug run beside Run, then Run (Ctrl+R)."


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def breakpoints_key(scenario_path: str | None) -> str:
    """The settings key of the breakpoints of the scenario file
    ``scenario_path`` (an unsaved scenario: one key for all)."""
    name = str(Path(scenario_path).resolve()) if scenario_path else "unsaved"
    return _BREAKPOINTS_KEY + hashlib.sha256(name.encode("utf-8")).hexdigest()


def load_breakpoints(scenario_path: str | None) -> list[rc.Breakpoint]:
    """The breakpoints kept for ``scenario_path``; a saved entry that is
    not a breakpoint (an older form) is left out."""
    try:
        data = json.loads(str(_settings().value(breakpoints_key(scenario_path), "[]") or "[]"))
    except (TypeError, ValueError):
        return []
    found = []
    for item in data if isinstance(data, list) else []:
        try:
            found.append(rc.Breakpoint.from_dict(item))
        except (ValueError, AttributeError):
            continue
    return found


def save_breakpoints(scenario_path: str | None, breakpoints: list[rc.Breakpoint]) -> None:
    """Keep ``breakpoints`` for ``scenario_path`` in the user's settings."""
    settings = _settings()
    key = breakpoints_key(scenario_path)
    if breakpoints:
        settings.setValue(key, json.dumps([b.to_dict() for b in breakpoints]))
    else:
        settings.remove(key)


def value_text(value) -> str:
    """A payload value as text: a number in up to 10 significant figures."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.10g}"
    return "" if value is None else str(value)


def payload_rows(entries: list[dict], prefix: str = "") -> list[tuple[str, str, str]]:
    """``(name, value, unit)`` rows of a payload (``run_control.read_message``'s
    fields): an array one row per element (``r_BN_N[0]``), a nested object
    its fields under its name, a note (not read, shortened) as the value."""
    rows = []
    for entry in entries:
        name, value, unit = prefix + entry["name"], entry.get("value"), entry.get("unit", "")
        if entry.get("fields"):
            rows.extend(payload_rows(entry["fields"], f"{name}."))
        elif isinstance(value, list):
            for index, item in enumerate(value):
                if isinstance(item, list):
                    rows.append((f"{name}[{index}]", ", ".join(value_text(v) for v in item), unit))
                else:
                    rows.append((f"{name}[{index}]", value_text(item), unit))
        elif value is None and entry.get("note"):
            rows.append((name, entry["note"], ""))
        else:
            rows.append((name, value_text(value), unit))
    return rows


# -- the live plot of the watches ---------------------------------------------------------------------------
class WatchPlot(QWidget):
    """The watched fields against mission time: a line per field in the
    categorical palette, in fixed order, a legend for more than one, axis
    titles with units. Painted from the theme's tokens (it repaints on a
    theme change); no Plotly view, so it is cheap to redraw while the run
    goes."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(160)  # [px]
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.series: list[tuple[str, str, object, object]] = []  # (label, unit, t [s], values)
        self.setAccessibleName("Live plot of the watched fields")
        on_change(self._on_theme)  # a bound method: dropped with the widget (a lambda outlived it)

    def _on_theme(self, _mode=None) -> None:
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt's name
        return QSize(420, 220)

    def set_series(self, series: list[tuple[str, str, object, object]]) -> None:
        self.series = [entry for entry in series if len(entry[2])]
        self.setToolTip(self.text())
        self.update()

    def text(self) -> str:
        """The plot in words (its tooltip and accessible description)."""
        if not self.series:
            return "No watched field has a value yet."
        return "; ".join(f"{label}: {len(t)} values, last {values[-1]:.6g}{' ' + unit if unit else ''}"
                         for label, unit, t, values in self.series)

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setFont(ui_font("caption"))
        metrics = painter.fontMetrics()
        ink = QColor(TOKENS["text.secondary"])
        left = metrics.horizontalAdvance("-0.000e+00") + SPACE["sm"]
        legend_h = (metrics.height() + SPACE["xs"]) if len(self.series) > 1 else 0
        plot = QRectF(left, SPACE["sm"], max(self.width() - left - SPACE["sm"], 10),
                      max(self.height() - SPACE["sm"] - 2 * metrics.height() - SPACE["sm"] - legend_h, 10))
        painter.setPen(QPen(QColor(TOKENS["border.strong"]), 1))
        painter.drawLine(plot.bottomLeft(), plot.bottomRight())
        painter.drawLine(plot.bottomLeft(), plot.topLeft())
        painter.setPen(ink)
        finite = [(t, v) for _l, _u, times, values in self.series for t, v in zip(times, values) if math.isfinite(v)]
        if not finite:
            painter.drawText(plot, Qt.AlignmentFlag.AlignCenter, "Watch a field: its values show here as the run goes")
            painter.end()
            return
        t_low, t_high = min(t for t, _ in finite), max(t for t, _ in finite)
        v_low, v_high = min(v for _, v in finite), max(v for _, v in finite)
        if t_high <= t_low:
            t_high = t_low + 1.0  # [s]
        if v_high <= v_low:
            pad = abs(v_low) * 0.05 or 1.0
            v_low, v_high = v_low - pad, v_high + pad

        def point(t: float, v: float) -> QPointF:
            return QPointF(plot.left() + plot.width() * (t - t_low) / (t_high - t_low),
                           plot.bottom() - plot.height() * (v - v_low) / (v_high - v_low))

        for value, align in ((v_high, Qt.AlignmentFlag.AlignTop), (v_low, Qt.AlignmentFlag.AlignBottom)):
            y = plot.top() if align == Qt.AlignmentFlag.AlignTop else plot.bottom() - metrics.height()
            painter.drawText(QRectF(0, y, left - SPACE["xs"], metrics.height()),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{value:.4g}")
        units = sorted({unit for _l, unit, _t, _v in self.series if unit})
        axis = f"mission time, s ({t_low:,.1f} to {t_high:,.1f})"
        painter.drawText(QRectF(plot.left(), plot.bottom() + 2, plot.width(), metrics.height()),
                         Qt.AlignmentFlag.AlignRight, axis)
        painter.drawText(QRectF(plot.left(), plot.bottom() + 2, plot.width(), metrics.height()),
                         Qt.AlignmentFlag.AlignLeft, f"value, {', '.join(units)}" if units else "value")
        colours = palettes.categorical(current_theme())
        x = plot.left()
        legend_y = self.height() - legend_h
        for k, (label, _unit, times, values) in enumerate(self.series[:len(colours)]):  # never cycled
            colour = QColor(colours[k])
            painter.setPen(QPen(colour, 2))
            path, drawing = QPainterPath(), False
            for t, v in zip(times, values):
                if not math.isfinite(v):
                    drawing = False
                    continue
                if drawing:
                    path.lineTo(point(t, v))
                else:
                    path.moveTo(point(t, v))
                    drawing = True
            painter.drawPath(path)
            if legend_h:
                painter.drawLine(QPointF(x, legend_y + legend_h / 2), QPointF(x + 14, legend_y + legend_h / 2))
                painter.setPen(ink)
                painter.drawText(QPointF(x + 18, legend_y + metrics.ascent()), label)
                x += 18 + metrics.horizontalAdvance(label) + SPACE["md"]
        painter.end()


# -- the panel ----------------------------------------------------------------------------------------------
class InspectPanel(QWidget):
    """Messages, states, watches and breakpoints of a debug run (module
    docstring). ``breakpoints_changed`` carries the list after each change."""

    breakpoints_changed = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.session: rc.DebugSession | None = None
        self.requests = None
        self.scenario_path: str | None = None
        self.spacecraft: list[str] = []
        self._breakpoints: list[rc.Breakpoint] = []  # before a run, and kept after it
        self._watches: list[WatchField] = []
        self._units: dict[str, str] = {}  # field key -> unit
        self._pending: dict[int, object] = {}  # request number -> its answer's handler
        self._messages: list[dict] = []
        self._payload_fields: list[tuple[str, int | None, str]] = []
        self._paused = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        self.stop_label = set_role(QLabel("No debug run yet."), tone="secondary")
        self.stop_label.setWordWrap(True)
        self.stop_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.stop_label)
        self.cost_label = set_role(QLabel(""), role="caption")
        layout.addWidget(self.cost_label)
        self.tabs = TabWidget()
        layout.addWidget(self.tabs, 1)
        self._build_messages()
        self._build_states()
        self._build_watches()
        self._build_breakpoints()
        layout.insertWidget(layout.indexOf(self.tabs), self.edit_label)  # the values set by hand (R5-19)
        self.timer = QTimer(self)
        self.timer.setInterval(_REFRESH_MS)
        self.timer.timeout.connect(self._refresh_live)
        self._show_state()

    # -- building ---------------------------------------------------------------------------------
    def _build_messages(self) -> None:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, SPACE["sm"], 0, 0)
        # The payload under the list: the list's four columns need the page's width.
        split = QSplitter(Qt.Orientation.Vertical)
        self.message_table = DataTable("Pause the run to list its messages.")
        self.message_table.set_single_pick()
        self.message_table.row_chosen.connect(self._on_message_chosen)
        split.addWidget(self.message_table)
        right = QWidget()
        right_column = QVBoxLayout(right)
        right_column.setContentsMargins(0, SPACE["sm"], 0, 0)
        self.payload_sheet = ValueSheet("Payload", empty="Pick a message to read its payload.")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self.payload_sheet)
        right_column.addWidget(scroll, 1)
        row = QHBoxLayout()
        self.field_combo = ComboBox()
        self.field_combo.setToolTip("A number of the payload shown: watch it, or stop the run on it.")
        row.addWidget(self.field_combo, 1)
        self.watch_button = QPushButton("Watch")
        self.watch_button.setToolTip("Keep this field's value at each task step and plot it (Watches).")
        self.watch_button.clicked.connect(self._on_watch_field)
        row.addWidget(self.watch_button)
        right_column.addLayout(row)
        set_row = QHBoxLayout()
        set_row.addStretch(1)
        self.message_value = NumberField("", -1.0e15, 1.0e15, decimals=6, step=1.0)
        self.message_value.setToolTip("The value to set the field chosen above to, in its unit.")
        set_row.addWidget(self.message_value)
        self.set_message_button = QPushButton("Set value")
        self.set_message_button.setToolTip("Set the field chosen above to this value while the run is paused. It "
                                           "holds until the message's module writes it again, at the next task "
                                           "step. Kept in the run's record.")
        self.set_message_button.clicked.connect(self._on_set_message)
        set_row.addWidget(self.set_message_button)
        right_column.addLayout(set_row)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        column.addWidget(split)
        self.tabs.addTab(page, "Messages")

    def _build_states(self) -> None:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, SPACE["sm"], 0, 0)
        self.states_holder = QVBoxLayout()
        column.addLayout(self.states_holder)
        self.states_empty = set_role(QLabel("Pause the run to read the spacecraft states."), tone="secondary")
        column.addWidget(self.states_empty)
        column.addStretch(1)
        self.state_sheets: list[ValueSheet] = []
        column.addWidget(set_role(QLabel("Set a state"), role="section-title"))
        form = QFormLayout()
        self.state_spacecraft_combo = ComboBox()
        form.addRow("Of spacecraft", self.state_spacecraft_combo)
        self.state_combo = ComboBox()
        for _attribute, label, unit in rc.HUB_STATES:
            self.state_combo.addItem(label, (label, unit))
        form.addRow("State", self.state_combo)
        self.state_axis_combo = ComboBox()
        for index, axis in enumerate(("x", "y", "z")):
            self.state_axis_combo.addItem(axis, index)
        form.addRow("Element", self.state_axis_combo)
        self.state_value = NumberField("m", -1.0e15, 1.0e15, decimals=6, step=1.0)
        form.addRow("Value", self.state_value)
        column.addLayout(form)
        set_row = QHBoxLayout()
        set_row.addStretch(1)
        self.set_state_button = QPushButton("Set state")
        self.set_state_button.setToolTip("Set this state while the run is paused: the next task step starts from "
                                         "it. Kept in the run's record.")
        self.set_state_button.clicked.connect(self._on_set_state)
        set_row.addWidget(self.set_state_button)
        column.addLayout(set_row)
        self.state_combo.currentIndexChanged.connect(
            lambda _i: self.state_value.set_unit((self.state_combo.currentData() or ("", ""))[1].replace("-", "")))
        self.edit_label = set_role(QLabel(""), tone="secondary")
        self.edit_label.setWordWrap(True)
        self.edit_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(page)
        self.tabs.addTab(scroll, "States")

    def _build_watches(self) -> None:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, SPACE["sm"], 0, 0)
        self.watch_table = DataTable("No watched field. Pick a message on Messages, then a number of it, then "
                                     "Watch.")
        self.watch_table.set_single_pick()
        column.addWidget(self.watch_table, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.unwatch_button = QPushButton("Stop watching")
        self.unwatch_button.setToolTip("Remove the field picked above from the watches.")
        self.unwatch_button.clicked.connect(self._on_unwatch)
        row.addWidget(self.unwatch_button)
        column.addLayout(row)
        self.watch_plot = WatchPlot()
        column.addWidget(self.watch_plot, 2)
        self.tabs.addTab(page, "Watches")

    def _build_breakpoints(self) -> None:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, SPACE["sm"], 0, 0)
        self.breakpoint_table = DataTable("No breakpoint. Add one below: at a time, on an event of the run, or on "
                                          "a condition on a watched field.")
        self.breakpoint_table.set_single_pick()
        column.addWidget(self.breakpoint_table, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.toggle_button = QPushButton("Switch on or off")
        self.toggle_button.setToolTip("A breakpoint switched off is kept but does not stop the run.")
        self.toggle_button.clicked.connect(self._on_toggle_breakpoint)
        buttons.addWidget(self.toggle_button)
        self.remove_button = QPushButton("Remove")
        self.remove_button.clicked.connect(self._on_remove_breakpoint)
        buttons.addWidget(self.remove_button)
        column.addLayout(buttons)
        column.addWidget(set_role(QLabel("Add a breakpoint"), role="section-title"))
        form = QFormLayout()
        self.kind_combo = ComboBox()
        for text, kind in (("At a time", "time"), ("On an event", "event"), ("On a condition", "condition")):
            self.kind_combo.addItem(text, kind)
        form.addRow("Stop", self.kind_combo)
        self.kind_stack = QStackedWidget()
        time_page = QWidget()
        time_form = QFormLayout(time_page)
        time_form.setContentsMargins(0, 0, 0, 0)
        self.time_field = NumberField("s", 0.0, 1.0e10, decimals=3, step=60.0)
        self.time_field.setToolTip("The mission time: the run stops at the first task step at or after it.")
        time_form.addRow("Mission time", self.time_field)
        self.kind_stack.addWidget(time_page)
        event_page = QWidget()
        event_form = QFormLayout(event_page)
        event_form.setContentsMargins(0, 0, 0, 0)
        self.event_combo = ComboBox()
        self.event_combo.addItem("Any event", "")
        for kind in rc.EVENT_KINDS:
            self.event_combo.addItem(rc.EVENT_NAMES[kind][:1].upper() + rc.EVENT_NAMES[kind][1:], kind)
        event_form.addRow("Event", self.event_combo)
        self.event_spacecraft_combo = ComboBox()
        event_form.addRow("Of spacecraft", self.event_spacecraft_combo)
        self.kind_stack.addWidget(event_page)
        condition_page = QWidget()
        condition_form = QFormLayout(condition_page)
        condition_form.setContentsMargins(0, 0, 0, 0)
        self.condition_field_combo = ComboBox()
        self.condition_field_combo.setToolTip("A watched field (watch it on Messages first).")
        condition_form.addRow("Field", self.condition_field_combo)
        self.test_combo = ComboBox()
        for text, test in (("Rises above", rc.ABOVE), ("Falls below", rc.BELOW), ("Crosses", rc.CROSSES)):
            self.test_combo.addItem(text, test)
        condition_form.addRow("When it", self.test_combo)
        self.value_field = NumberField("", -1.0e15, 1.0e15, decimals=6, step=1.0)
        condition_form.addRow("Value", self.value_field)
        self.kind_stack.addWidget(condition_page)
        form.addRow(self.kind_stack)
        column.addLayout(form)
        add_row = QHBoxLayout()
        add_row.addStretch(1)
        self.add_button = QPushButton("Add breakpoint")
        self.add_button.clicked.connect(self._on_add_breakpoint)
        add_row.addWidget(self.add_button)
        column.addLayout(add_row)
        self.breakpoint_problem = set_role(QLabel(""), tone="secondary")
        self.breakpoint_problem.setWordWrap(True)
        column.addWidget(self.breakpoint_problem)
        self.kind_combo.currentIndexChanged.connect(self.kind_stack.setCurrentIndex)
        finish_form(page)  # fields at their widths, one label column
        self.tabs.addTab(page, "Breakpoints")

    # -- the scenario and the run ---------------------------------------------------------------
    def set_scenario(self, scenario_path: str | None, spacecraft: list[str]) -> None:
        """The scenario open: its breakpoints (kept for its file) and its
        spacecraft (for event breakpoints). Not while a debug run goes."""
        if self.session is not None:
            return
        self.spacecraft = list(spacecraft)
        current = self.event_spacecraft_combo.currentData()
        self.event_spacecraft_combo.clear()
        self.event_spacecraft_combo.addItem("Any spacecraft", "")
        for name in self.spacecraft:
            self.event_spacecraft_combo.addItem(name, name)
        self.event_spacecraft_combo.setCurrentIndex(max(0, self.event_spacecraft_combo.findData(current)))
        current = self.state_spacecraft_combo.currentText()
        self.state_spacecraft_combo.clear()
        self.state_spacecraft_combo.addItems(self.spacecraft)
        if current in self.spacecraft:
            self.state_spacecraft_combo.setCurrentText(current)
        if scenario_path != self.scenario_path or not self._breakpoints:
            self.scenario_path = scenario_path
            self._breakpoints = load_breakpoints(scenario_path)
            for number, breakpoint in enumerate(self._breakpoints, start=1):
                breakpoint.number = number
        self._show_breakpoints()

    def new_session(self) -> rc.DebugSession:
        """A debug session for the next run, with the breakpoints and the
        watches of this panel (the run worker's)."""
        return rc.DebugSession(stop_at_start=True, breakpoints=list(self._breakpoints), watches=list(self._watches))

    def attach(self, session: rc.DebugSession, requests) -> None:
        """A debug run starts with ``session``; ``requests`` is its
        ``DebugRequests``."""
        self.session, self.requests = session, requests
        self._breakpoints = session.breakpoints()
        requests.answered.connect(self._on_answered)
        self._paused = False
        self.stop_label.setText("The debug run is starting: it stops at its start.")
        self.edit_label.setText("")
        self.timer.start()
        self._show_breakpoints()
        self._show_state()

    def detach(self) -> None:
        """The debug run ended: its watches' values and breakpoints stay."""
        if self.session is not None:
            self._breakpoints = [rc.Breakpoint.from_dict(b.to_dict()) for b in self.session.breakpoints()]
            for number, breakpoint in enumerate(self._breakpoints, start=1):
                breakpoint.number = number
        self._refresh_live()
        self.timer.stop()
        self.session, self.requests, self._paused = None, None, False
        self._pending.clear()
        self.stop_label.setText(self.stop_label.text().replace("Paused", "Was paused") + " The debug run ended."
                                if self.stop_label.text().startswith("Paused") else "The debug run ended.")
        self._show_breakpoints()
        self._show_state()

    def on_stop(self, stop: rc.Stop) -> None:
        """The run stopped: say where and why, and read it."""
        self._paused = True
        self.stop_label.setText(stop_text(stop))
        self._refresh_live()
        self._show_breakpoints()
        self._show_state()
        self._ask(rc.messages, self._show_messages)
        self._ask(rc.read_states, self._show_states)
        self._read_chosen_message()

    def on_resume(self) -> None:
        self._paused = False
        self.stop_label.setText("Running. Pause (F6) stops it at the next task step.")
        self._show_state()

    def _show_state(self) -> None:
        """Enable what can be done now; each off control says why."""
        reason = "" if self._paused else (_NOT_PAUSED if self.session is not None else _NO_RUN)
        for widget in (self.watch_button, self.field_combo):
            set_off_reason(widget, not reason and bool(self._payload_fields), reason or
                           "Pick a message whose payload has a number first.")
        set_off_reason(self.set_message_button, not reason and bool(self._payload_fields),
                       reason or "Pick a message whose payload has a number first.")
        set_off_reason(self.set_state_button, not reason and self.state_spacecraft_combo.count() > 0,
                       reason or "The run has no spacecraft.")
        self.unwatch_button.setEnabled(bool(self._watches))
        have = bool(self._breakpoints)
        self.toggle_button.setEnabled(have)
        self.remove_button.setEnabled(have)

    # -- requests -------------------------------------------------------------------------------------
    def _ask(self, call, handler) -> None:
        if self.requests is None:
            return
        self._pending[self.requests.ask(call)] = handler

    def _on_answered(self, number: int, result, error: str) -> None:
        handler = self._pending.pop(number, None)
        if handler is not None and self.session is not None:
            handler(result, error)

    # -- messages ---------------------------------------------------------------------------------------
    def _show_messages(self, found, error: str) -> None:
        if error:
            self.message_table.clear(f"The messages were not read: {error}")
            return
        chosen = self._chosen_message()
        self._messages = list(found)
        rows = [Row([m["spacecraft"] or "shared", m["module"], m["message"], m["payload"]],
                    tooltips={2: "" if m["linked"] else "Not linked: it is not read (a read would link it)."},
                    muted=frozenset() if m["linked"] else frozenset({2}))
                for m in self._messages]
        self.message_table.set_table(["Spacecraft", "Module", "Message", "Payload"], rows, stretch=2, code=(1, 2, 3))
        if chosen is not None:
            for index, message in enumerate(self._messages):
                if (message["module"], message["message"]) == chosen:
                    self.message_table.view.selectRow(index)
                    break

    def _chosen_message(self) -> tuple[str, str] | None:
        row = self.message_table.chosen_row()
        if row is None or row >= len(self._messages):
            return None
        return self._messages[row]["module"], self._messages[row]["message"]

    def _on_message_chosen(self, _row: int) -> None:
        self._read_chosen_message()

    def _read_chosen_message(self) -> None:
        chosen = self._chosen_message()
        if chosen is None or not self._paused:
            return
        module, message = chosen
        self._ask(lambda session: rc.read_message(session, module, message), self._show_payload)

    def _show_payload(self, payload, error: str) -> None:
        if error:
            self.payload_sheet.title_label.setText("Payload")
            self.payload_sheet.set_rows([])
            self.payload_sheet.empty_label.setText(f"Not read: {error}")
            self.payload_sheet.empty_label.show()
            self._payload_fields = []
        else:
            self.payload_sheet.title_label.setText(
                f"{payload['producer']}.{payload['message']} ({payload['payload']}) at t = {payload['t_s']:,.3f} s")
            self.payload_sheet.title_label.show()
            self.payload_sheet.set_rows(payload_rows(payload["fields"]))
            self._payload_fields = rc.numeric_fields(payload["fields"])
            self._payload_source = (payload["producer"], payload["message"])
        self.field_combo.clear()
        for name, index, unit in self._payload_fields:
            label = name if index is None else f"{name}[{index}]"
            self.field_combo.addItem(f"{label} [{unit}]" if unit else label, (name, index, unit))
        self._show_state()

    def _on_watch_field(self) -> None:
        data = self.field_combo.currentData()
        if not data or self.session is None:
            return
        name, index, unit = data
        module, message = self._payload_source
        watch = WatchField(module, message, name, index)
        self._units[watch.key] = unit
        self.add_watch(watch)

    def add_watch(self, watch: WatchField) -> None:
        """Watch ``watch`` (in the run going, and in the next runs)."""
        if watch not in self._watches:
            self._watches.append(watch)
        if self.session is not None:
            self.session.add_watch(watch)
        self._refresh_live()
        self._fill_condition_fields()
        self._show_state()
        self.tabs.setCurrentIndex(2)

    def _on_unwatch(self) -> None:
        row = self.watch_table.chosen_row()
        if row is None or row >= len(self._watches):
            row = len(self._watches) - 1
        if row < 0:
            return
        watch = self._watches.pop(row)
        if self.session is not None:
            self.session.remove_watch(watch)
        self._refresh_live()
        self._fill_condition_fields()
        self._show_state()

    # -- values set by hand (R5-19) ---------------------------------------------------------------------
    def _on_set_message(self) -> None:
        data = self.field_combo.currentData()
        if not data or not self._paused:
            return
        name, index, _unit = data
        module, message = self._payload_source
        value = float(self.message_value.value())
        self._ask(lambda session: rc.set_message_field(session, module, message, name, index, value), self._on_edit)

    def _on_set_state(self) -> None:
        spacecraft = self.state_spacecraft_combo.currentText()
        if not spacecraft or not self._paused:
            return
        label, _unit = self.state_combo.currentData()
        index, value = int(self.state_axis_combo.currentData()), float(self.state_value.value())
        self._ask(lambda session: rc.set_state(session, spacecraft, label, index, value), self._on_edit)

    def _on_edit(self, edit, error: str) -> None:
        if error:
            self.edit_label.setText(f"Not set: {error}")
            return
        where = edit["target"] + (f" {edit['field']}" if edit["kind"] == "message" else "")
        element = f"[{edit['index']}]" if edit["index"] is not None else ""
        unit = f" {edit['unit']}" if edit["unit"] and edit["unit"] != "-" else ""
        count = len(self.session.edits) if self.session is not None else 1
        self.edit_label.setText(
            f"Set {where}{element} from {value_text(edit['old'])} to {value_text(edit['new'])}{unit} at "
            f"t = {edit['t_s']:,.3f} s. {count} value{'s' if count != 1 else ''} set by hand in this run, kept in "
            "its provenance record.")
        self._ask(rc.read_states, self._show_states)
        self._read_chosen_message()

    # -- states ---------------------------------------------------------------------------------------
    def _show_states(self, found, error: str) -> None:
        for sheet in self.state_sheets:
            sheet.hide()
            sheet.deleteLater()
        self.state_sheets = []
        if error:
            self.states_empty.setText(f"The states were not read: {error}")
            self.states_empty.show()
            return
        self.states_empty.setVisible(not found)
        for name, rows in found.items():
            sheet_rows = []
            for state in rows:
                axes = ("x", "y", "z") if len(state["value"]) == 3 else range(len(state["value"]))
                sheet_rows.extend((f"{state['name']} {axis}", value_text(v), state["unit"])
                                  for axis, v in zip(axes, state["value"]))
            sheet = ValueSheet(f"{name}: states", sheet_rows, note="From the dynamics manager, at the stop.")
            self.states_holder.addWidget(sheet)
            self.state_sheets.append(sheet)

    # -- watches ----------------------------------------------------------------------------------------
    def _refresh_live(self) -> None:
        """The watches' values, their plot, the hit counts and the cost per step."""
        session = self.session
        rows, series = [], []
        for watch in self._watches:
            unit = self._units.get(watch.key, "")
            if session is not None:
                t, values = session.samples.get(watch.key)
                refused = session.refused.get(watch.key, "")
            else:
                t, values, refused = (), (), ""
            last = values_last(values)
            rows.append(Row([watch.label, last, f"{len(t):,}", unit], tooltips={0: refused} if refused else {}))
            series.append((watch.label, unit, t, values))
        self.watch_table.set_table(["Field", "Last value", "Values", "Unit"], rows, numeric=(1, 2), stretch=0,
                                   code=(0,))
        self.watch_plot.set_series(series)
        if session is not None:
            cost = session.cost_per_step_us()
            self.cost_label.setText(f"Watches and breakpoints cost {cost:,.1f} µs per task step." if cost else "")
            self._show_breakpoints()

    def _fill_condition_fields(self) -> None:
        current = self.condition_field_combo.currentData()
        self.condition_field_combo.clear()
        for watch in self._watches:
            self.condition_field_combo.addItem(watch.label, watch.key)
        self.condition_field_combo.setCurrentIndex(max(0, self.condition_field_combo.findData(current)))

    # -- breakpoints ------------------------------------------------------------------------------------
    def breakpoints(self) -> list[rc.Breakpoint]:
        return self.session.breakpoints() if self.session is not None else list(self._breakpoints)

    def _show_breakpoints(self) -> None:
        current = self.breakpoints()
        rows = [Row([str(b.number), "on" if b.enabled else "off", b.text, str(b.hits)],
                    muted=frozenset() if b.enabled else frozenset({1, 2})) for b in current]
        chosen = self.breakpoint_table.chosen_row()
        self.breakpoint_table.set_table(["No.", "State", "Stops", "Hits"], rows, numeric=(0, 3), stretch=2)
        if chosen is not None and chosen < len(rows):
            self.breakpoint_table.view.selectRow(chosen)
        self.toggle_button.setEnabled(bool(current))
        self.remove_button.setEnabled(bool(current))

    def _chosen_breakpoint(self) -> rc.Breakpoint | None:
        current = self.breakpoints()
        row = self.breakpoint_table.chosen_row()
        if row is None or row >= len(current):
            return current[-1] if current else None
        return current[row]

    def _on_add_breakpoint(self) -> None:
        kind = self.kind_combo.currentData()
        breakpoint = rc.Breakpoint(kind=kind)
        if kind == "time":
            breakpoint.time_s = self.time_field.value()
        elif kind == "event":
            breakpoint.event = self.event_combo.currentData() or ""
            breakpoint.spacecraft = self.event_spacecraft_combo.currentData() or ""
        else:
            key = self.condition_field_combo.currentData()
            if not key:
                self.breakpoint_problem.setText("A condition needs a watched field: watch one on Messages first.")
                return
            try:
                breakpoint.field = WatchField.from_key(key)
            except WatchError as error:
                self.breakpoint_problem.setText(str(error))
                return
            breakpoint.test, breakpoint.value = self.test_combo.currentData(), self.value_field.value()
        try:
            self.add_breakpoint(breakpoint)
        except ValueError as error:
            self.breakpoint_problem.setText(f"Not added: {error}")
            return
        self.breakpoint_problem.setText("")

    def add_breakpoint(self, breakpoint: rc.Breakpoint) -> rc.Breakpoint:
        """Add ``breakpoint`` (to the run going too) and keep the list."""
        breakpoint.validate()
        if self.session is not None:
            added = self.session.add_breakpoint(breakpoint)
        else:
            added = rc.Breakpoint.from_dict(breakpoint.to_dict())
            added.number = max((b.number for b in self._breakpoints), default=0) + 1
            self._breakpoints.append(added)
        self._kept()
        return added

    def _on_toggle_breakpoint(self) -> None:
        breakpoint = self._chosen_breakpoint()
        if breakpoint is None:
            return
        if self.session is not None:
            self.session.set_enabled(breakpoint.number, not breakpoint.enabled)
        else:
            breakpoint.enabled = not breakpoint.enabled
        self._kept()

    def _on_remove_breakpoint(self) -> None:
        breakpoint = self._chosen_breakpoint()
        if breakpoint is None:
            return
        if self.session is not None:
            self.session.remove_breakpoint(breakpoint.number)
        else:
            self._breakpoints = [b for b in self._breakpoints if b.number != breakpoint.number]
        self._kept()

    def _kept(self) -> None:
        current = self.breakpoints()
        save_breakpoints(self.scenario_path, current)
        self._show_breakpoints()
        self._show_state()
        self.breakpoints_changed.emit(current)


def values_last(values) -> str:
    return value_text(float(values[-1])) if len(values) else ""


def stop_text(stop: rc.Stop) -> str:
    """Where and why the run stopped, in one line."""
    when = f"t = {stop.t_s:,.3f} s" + (f" ({stop.utc})" if stop.utc else "")
    why = {rc.START: "at the start of the run", rc.PAUSE: "you paused it", rc.STEP: "one task step done",
           rc.TIME: stop.detail, rc.EVENT: stop.detail, rc.COMMAND: stop.detail,
           rc.BREAKPOINT: stop.detail}.get(stop.reason, stop.detail)
    return f"Paused at {when}: {why}."
