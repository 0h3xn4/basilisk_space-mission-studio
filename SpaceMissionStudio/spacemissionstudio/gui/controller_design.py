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

"""The user's own controller (``schema.designed_controller``, decision
CTL-7) in the Controller group of the Attitude section: its law, filters and
limits, and what its loop gives about each body axis.

The three laws share the filters, the limits and the feedforward. What the
form shows of one law stays while the user looks at another; only the law
chosen is used.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import fields

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QLabel, QPlainTextEdit, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from ..engine import designed_controller
from ..schema.designed_controller import (FILTER_KINDS, DesignedControllerConfig, StateSpaceConfig, TorqueFilterConfig,
                                          matrix_of_text, text_of_matrix)
from .field_paths import scope, tag
from .field_rows import labelled
from .firmware_editor import RecordList
from .param_form import ParamForm
from .pointing_modes import PointingParam
from .theme import FORM_SPACING, SPACE, mono_font, set_role
from .value_sheet import NoteList, ValueTable
from .widgets import ComboBox, flow_row, precise_spin

LAWS = (("axes", "Gains for each axis"), ("matrix", "Gain matrix (from an LQR design, for example)"),
        ("states", "State space (a controller with states)"))
FILTER_COLUMNS = [("kind", "Filter", "s"), ("frequency_hz", "Frequency [Hz]", "f"), ("axes", "Axes", "s"),
                  ("damping", "Damping", "f"), ("depth", "Notch depth", "f"), ("pole_hz", "Lead-lag pole [Hz]", "f?")]
FILTER_HELP = ("low_pass: first order. low_pass_2: second order, with its damping. notch: takes out a band; its width is "
               "twice the damping times the frequency, and its depth is the gain in the middle. lead_lag: its zero is "
               "the frequency; a pole above it leads, below it lags.")
_NONE = [0.0, 0.0, 0.0]


def _row(key: str, unit: str, text: str, label: str, example=None, required: bool = False) -> PointingParam:
    return PointingParam(key, required, example or _NONE, f"{text} [{unit}]", normalizable=False, label=label)


_INTEGRAL = _row("integral_limit_deg_s", "deg*s", "the largest integral of the angle that the law keeps", "Integral limit",
                 [10.0] * 3)
GAIN_ROWS = (
    _row("kp", "N*m/rad", "torque for an angle of 1 rad", "Angle gain Kp", required=True),
    _row("kd", "N*m*s/rad", "torque for a rate error of 1 rad/s", "Rate gain Kd", required=True),
    _row("ki", "N*m/(rad*s)", "torque for an integral of the angle of 1 rad*s: takes out a lasting error", "Integral gain Ki"),
    _INTEGRAL)
LIMIT_ROWS = (
    _row("max_torque_n_m", "N*m", "the largest torque command about an axis; 0 for no limit", "Largest torque"),
    _row("deadband_deg", "deg", "no torque below this angle and below the rate of the next row", "Deadband, angle"),
    _row("deadband_rate_deg_s", "deg/s", "no torque below this rate and below the angle of the row before", "Deadband, rate"),
    _row("known_torque_n_m", "N*m", "an outside torque that the controller takes out", "Known outside torque"))


class MatrixField(QWidget):
    """A matrix as text, typed or pasted: a line for each row. MATLAB's and
    Python's own forms are read too. :meth:`rows` is empty while the text is
    no matrix; the line below says why."""

    changed = Signal()

    def __init__(self, title: str, meaning: str, lines: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["xs"])
        column.addWidget(QLabel(title))
        self.text = QPlainTextEdit()
        self.text.setFont(mono_font())
        self.text.setAccessibleName(title)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setTabChangesFocus(True)
        self.text.setFixedHeight(lines * self.text.fontMetrics().lineSpacing() + 2 * SPACE["lg"])
        self.text.setToolTip(f"{meaning}\nType or paste it: a line for each row, or the form of MATLAB or Python.")
        column.addWidget(self.text)
        self._meaning = meaning
        self.line = QLabel("")
        self.line.setWordWrap(True)
        column.addWidget(self.line)
        self._given: list = []
        self._given_text = ""
        self._show_state()
        self.text.textChanged.connect(self._on_edited)

    def set_rows(self, rows: list) -> None:
        self._given, self._given_text = copy.deepcopy(rows), text_of_matrix(rows)
        self.text.blockSignals(True)
        self.text.setPlainText(self._given_text)
        self.text.blockSignals(False)
        self._show_state()

    def rows(self) -> list:
        if self.text.toPlainText() == self._given_text:
            return copy.deepcopy(self._given)  # as the file has it
        try:
            return matrix_of_text(self.text.toPlainText())
        except ValueError:
            return []

    def _on_edited(self) -> None:
        self._show_state()
        self.changed.emit()

    def _show_state(self) -> None:
        try:
            rows = matrix_of_text(self.text.toPlainText())
        except ValueError as error:
            self.line.setText(f"Not read: {error}.")
            set_role(self.line, tone="critical")
            return
        widths = sorted({len(row) for row in rows})
        size = f"{len(rows)} × {' or '.join(map(str, widths))}. " if rows else ""
        self.line.setText(f"{size}{self._meaning}")
        set_role(self.line, tone="critical" if len(widths) > 1 else "secondary")


def _column(*widgets) -> QWidget:
    page = QWidget()
    column = QVBoxLayout(page)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(FORM_SPACING["row"])
    for widget in widgets:
        column.addWidget(widget)
    column.addStretch(1)
    return page


class _Pages(QStackedWidget):
    """As tall as the page it shows."""

    def sizeHint(self):  # noqa: N802 -- Qt API name
        return self.currentWidget().sizeHint()

    def minimumSizeHint(self):  # noqa: N802 -- Qt API name
        return self.currentWidget().minimumSizeHint()


class DesignForm(QWidget):
    """The form (module docstring). ``inertia`` gives the row-major 3x3
    inertia of the form, ``step`` the flight software's step [s] or None."""

    changed = Signal()

    def __init__(self, config: DesignedControllerConfig, inertia: Callable[[], list], step: Callable[[], float | None],
                 path: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = copy.deepcopy(config)
        self._inertia, self._step = inertia, step
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(FORM_SPACING["row"])
        form = QFormLayout()
        self.law_combo = ComboBox()
        for code, title in LAWS:
            self.law_combo.addItem(title, userData=code)
        self.law_combo.setCurrentIndex(self.law_combo.findData(config.law))
        self.law_combo.setToolTip("How you give the gains. The law acts on the angle from the target attitude (a rotation "
                                  "vector) and on the rate error, in the body frame.")
        tag(self.law_combo, "law")
        form.addRow("Law", self.law_combo)
        column.addLayout(form)
        self.pages = _Pages()
        for page in (self._gains_page(), self._matrix_page(), self._states_page()):
            self.pages.addWidget(page)
        column.addWidget(self.pages)
        self.filters = RecordList("Filters on the torque, in the order they run", TorqueFilterConfig, FILTER_COLUMNS,
                                  self._new_filter, "filter", section="filters")
        self.filters.choices("kind", lambda: FILTER_KINDS)
        self.filters.table.setToolTip(FILTER_HELP)
        self.filters.table.set_records(self._config.filters)
        tag(self.filters.table, "filters")
        column.addWidget(self.filters)
        column.addWidget(set_role(QLabel("Limits"), role="heading", tone="secondary"))
        self.limits = self._rows(LIMIT_ROWS)
        column.addWidget(self.limits)
        self.gyroscopic = QCheckBox("Take out the gyroscopic torque of the body and its wheels")
        self.gyroscopic.setChecked(config.gyroscopic)
        self.reference_acceleration = QCheckBox("Add the torque that the target's own motion needs")
        self.reference_acceleration.setChecked(config.reference_acceleration)
        for name, box in (("gyroscopic", self.gyroscopic), ("reference_acceleration", self.reference_acceleration)):
            tag(box, name)
            column.addWidget(box)
        self.response_table = ValueTable(
            "What your design gives", ["Axis", "Crossover [Hz]", "Phase margin [deg]", "Gain margin [dB]", "Delay margin [s]",
                                       "Settling [s]", "Overshoot [%]"], numeric=range(1, 7),
            note="Calculated for small turns of a rigid body at the flight software's step, with the filters. The limits, the "
                 "deadband and the sensor errors are left out. Attitude › Controller test runs them.")
        self.response_table.note_label.setWordWrap(True)
        column.addWidget(self.response_table)
        self.notes = NoteList("warning")
        column.addWidget(self.notes)
        scope(self, path)
        self._show_law()
        self.law_combo.currentIndexChanged.connect(self._on_law)
        for signal in (self.gains.changed, self.matrix_limits.changed, self.limits.changed, self.matrix.changed,
                       *(field.changed for field in self.state_fields.values()), self.sample_time.valueChanged,
                       self.gyroscopic.toggled, self.reference_acceleration.toggled, self.filters.table.model_.edited,
                       self.filters.table.model_.rowsInserted, self.filters.table.model_.rowsRemoved):
            signal.connect(self._on_edited)

    # -- the parts ---------------------------------------------------------------------------------------------

    def _rows(self, specs: tuple) -> ParamForm:
        rows = ParamForm()
        first = {f.name: f for f in fields(DesignedControllerConfig)}
        given = {spec.key: getattr(self._config, spec.key) for spec in specs}
        rows.set_specs(specs, {spec.key: given[spec.key] for spec in specs
                               if spec.required or given[spec.key] != first[spec.key].default_factory()},
                       group_headings=False)
        return rows

    def _gains_page(self) -> QWidget:
        kp, kd, moment = self._config.kp[0], self._config.kd[0], max(self._inertia()[0], 1.0e-9)
        w = math.sqrt(kp / moment) if kp > 0.0 else 0.06  # [rad/s] what the gains give the first axis now
        self.frequency = precise_spin(1.0e-6, 1.0e3, float(f"{w / (2.0 * math.pi):.3g}"), decimals=5, step=0.001, suffix="Hz")
        self.frequency.setToolTip("The natural frequency that the gains give each axis. Keep it below a tenth of the "
                                  "flight software's rate and below the first flexible mode.")
        self.damping = precise_spin(0.05, 10.0, float(f"{kd / (2.0 * moment * w):.3g}") if kd > 0.0 else 0.7,
                                    decimals=3, step=0.05)
        self.damping.setToolTip("The damping ratio of each axis. 0.7 overshoots by 5 %; 1 does not overshoot.")
        self.integral_time = precise_spin(0.0, 1.0e6, 0.0, decimals=2, step=10.0, suffix="s")
        self.integral_time.setSpecialValueText("None")
        self.integral_time.setToolTip("How slowly the integral term acts: Ki is Kp over this time. Take ten times 1 over "
                                      "the natural frequency in rad/s, or more. None: no integral term.")
        self.fill_button = QPushButton("Fill in the gains")
        self.fill_button.setToolTip("Work out Kp, Kd and Ki of each axis from its moment of inertia.")
        self.fill_button.clicked.connect(self._fill_gains)
        self.gains = self._rows(GAIN_ROWS)
        return _column(flow_row(labelled("Frequency", self.frequency), labelled("Damping", self.damping),
                                labelled("Integral time", self.integral_time), self.fill_button), self.gains)

    def _matrix_page(self) -> QWidget:
        self.matrix = MatrixField("Gain matrix", "A row for each body axis. Columns: the angles x, y, z [N·m/rad], then the "
                                  "rates x, y, z [N·m·s/rad], then, if you want them, their integrals [N·m/(rad·s)]. The torque "
                                  "is minus this matrix times them.", 3)
        self.matrix.set_rows(self._config.matrix)
        tag(self.matrix.text, "matrix")
        self.matrix_limits = self._rows((_INTEGRAL,))
        return _column(self.matrix, self.matrix_limits)

    def _states_page(self) -> QWidget:
        given = self._config.states or StateSpaceConfig()
        inputs = "Inputs: the angles x, y, z [rad], then the rates x, y, z [rad/s]."
        meanings = (("a", "Matrix A", "A row and a column for each state.", 4), ("b", "Matrix B", f"A row for each state. {inputs}", 4),
                    ("c", "Matrix C", "A row for each body axis. The torque [N·m] is minus the output.", 3),
                    ("d", "Matrix D", "A row for each body axis and a column for each input. Empty: zero.", 3))
        self.state_fields: dict[str, MatrixField] = {}
        for name, title, meaning, lines in meanings:
            field = MatrixField(title, meaning, lines)
            field.set_rows(getattr(given, name))
            tag(field.text, f"states.{name}")
            self.state_fields[name] = field
        self.sample_time = precise_spin(0.0, 1.0e4, given.sample_time_s, decimals=4, step=0.1, suffix="s")
        self.sample_time.setSpecialValueText("Continuous")
        self.sample_time.setToolTip("The step that the matrices are for. It must be the flight software's step. Continuous "
                                    "matrices are made discrete for you.")
        tag(self.sample_time, "states.sample_time_s")
        return _column(flow_row(labelled("Step of the matrices", self.sample_time)), *self.state_fields.values())

    def _new_filter(self) -> TorqueFilterConfig:
        """A low-pass filter ten times above the fastest crossover, below half of the flight software's rate."""
        loop, step = self._loop()[0], self._step()
        fastest = max((axis.crossover_hz or 0.0 for axis in loop.axes), default=0.0) if loop is not None else 0.0
        value = 10.0 * fastest or 1.0  # [Hz]
        return TorqueFilterConfig("low_pass", float(f"{min(value, 0.4 / step) if step else value:.3g}"))

    # -- the table ---------------------------------------------------------------------------------------------

    def config(self) -> DesignedControllerConfig:
        """The table as the form shows it. What cannot be read is empty in
        it, so that the scenario's checks refuse it."""
        new = copy.deepcopy(self._config)
        new.law = self.law_combo.currentData()
        first = DesignedControllerConfig()
        rows = self.matrix_limits if new.law == "matrix" else self.gains
        for form in (self.gains, rows, self.limits):
            shown = form.params()
            for key in form.fields:
                setattr(new, key, shown.get(key, getattr(first, key)))
        new.matrix = self.matrix.rows()
        states = StateSpaceConfig(**{name: field.rows() for name, field in self.state_fields.items()},
                                  sample_time_s=self.sample_time.value())
        new.states = states if new.law == "states" or states != StateSpaceConfig() else None
        new.gyroscopic = self.gyroscopic.isChecked()
        new.reference_acceleration = self.reference_acceleration.isChecked()
        try:
            new.filters = self.filters.table.records("filters")
        except ValueError:
            pass  # as before the edit; the line under the table says why
        return new

    def _on_law(self, _index: int) -> None:
        self._show_law()
        self._on_edited()

    def _show_law(self) -> None:
        self.pages.setCurrentIndex([code for code, _title in LAWS].index(self.law_combo.currentData()))
        self.pages.updateGeometry()

    def _fill_gains(self) -> None:
        gains = designed_controller.gains_for(self._inertia(), self.frequency.value(), self.damping.value(),
                                              self.integral_time.value())
        for key, values in gains.items():
            self.gains.set_value(key, [float(f"{value:.4g}") for value in values], include=key != "ki" or any(values))
        self._on_edited()

    def _on_edited(self, *_args) -> None:
        self.show_response()
        self.changed.emit()

    # -- what it gives -----------------------------------------------------------------------------------------

    def _loop(self) -> tuple[designed_controller.Loop | None, str]:
        """The calculated loop, or None and why there is none."""
        step = self._step()  # [s]
        config = self.config()
        try:
            self.filters.table.records("filters")
        except ValueError as error:
            return None, f"{str(error).rstrip('.')}. Until then the filters stay as they were"
        try:
            config.validate("The design")
            return (designed_controller.linear(config, self._inertia(), step), "") if step else (None, "")
        except ValueError as error:  # a value that the checks refuse, or that does not fit the step
            return None, str(error)

    def show_response(self) -> None:
        """What the loop gives about each axis, and what is wrong with it."""
        loop, problem = self._loop()
        text = "" if not problem else problem[:1].upper() + problem[1:]
        rows = designed_controller.response_rows(loop) if loop is not None else []
        self.response_table.set_rows(rows)
        self.response_table.setVisible(bool(rows))
        notes = [f"{text.rstrip('.')}."] if text else designed_controller.loop_warnings(loop, self._step())
        self.notes.set_notes(notes)
        self.notes.setVisible(bool(notes))
