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
"""Orbit › TLE from a run (GMAT review GM-06, decisions TF-1 to TF-7):
the two-line element set that stays closest to the run shown
(``engine.tle_fit``), with how far it is from the run, day by day.

The fields say which part of the run to fit. A change fits again, in a
worker (:class:`model_worker.SerialWorker`), a quarter of a second after
the last key and only while the page shows.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..engine import tle_fit
from .data_table import DataTable, Row
from .feedback import report, show_toast
from .field_rows import labelled, together
from .model_worker import SerialWorker
from .theme import FIELD_WIDTH, SPACE, mono_font, set_role
from .value_sheet import NoteList
from .widgets import ComboBox, EmptyState, NumberField, SpinBox, flow_row

FIT_DELAY_MS = 250  # [ms] after the last change of a field
DEFAULT_DAYS = 3.0  # [d] of a longer run
_DAY_S = 86400.0  # [s]
_INTRO = ("The TLE whose SGP4 orbit stays closest to the run shown. Ground stations and tracking tools read it. "
          "The table tells how far it is from the run, in the part fitted and after it.")


class TLEPage(QWidget):
    """The page. :meth:`set_run` gives it the run shown."""

    run_requested = Signal()  # the empty state's Run

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._run: tuple | None = None  # (scenario, result, label)
        self._dirty = True
        self._filling = False
        self.found: tle_fit.Fit | None = None
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_fitted)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(FIT_DELAY_MS)
        self._timer.timeout.connect(self.fit_now)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        intro = set_role(QLabel(_INTRO), tone="secondary")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self._build_fields(layout)
        self.stack = QStackedWidget()
        self.empty = EmptyState("No run yet", "", "Run")
        self.empty.button.clicked.connect(self.run_requested)
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self._build_found())
        layout.addWidget(self.stack, 1)
        self.set_run(None, None)

    def _build_fields(self, layout: QVBoxLayout) -> None:
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("The spacecraft of the run")
        self.start_field = NumberField("d", 0.0, 1e5, 4, 0.5, 0.0)
        self.start_field.setToolTip("The start of the part to fit, in days after the run's epoch. After a burn, start "
                                    "behind it")
        self.end_field = NumberField("d", 0.0, 1e5, 4, 0.5, DEFAULT_DAYS)
        self.end_field.setToolTip("The end of the part to fit, in days after the run's epoch")
        for field in (self.start_field, self.end_field):
            field.setMinimumWidth(FIELD_WIDTH["number"])  # a run's length in days has many digits
        self.epoch_combo = ComboBox()
        self.epoch_combo.addItem("Start of the part", tle_fit.START)
        self.epoch_combo.addItem("End of the part", tle_fit.END)
        self.epoch_combo.setToolTip("The TLE's own epoch. The end suits a prediction, as tracking services do it")
        self.number_spin = SpinBox()
        self.number_spin.setRange(0, 99999)
        self.number_spin.setValue(99999)
        self.number_spin.setToolTip("The catalogue number in the TLE. 99999 marks an object without one")
        self.designator_edit = QLineEdit()
        self.designator_edit.setMaxLength(8)
        self.designator_edit.setPlaceholderText("e.g. 98067A")
        self.designator_edit.setToolTip("The international designator: launch year, launch number and piece. Optional")
        layout.addWidget(flow_row(
            labelled("Spacecraft", self.spacecraft_combo),
            together(labelled("Fit from", self.start_field), labelled("to", self.end_field)),
            labelled("Epoch at the", self.epoch_combo), labelled("Catalogue number", self.number_spin),
            labelled("Designator", self.designator_edit), spacing=SPACE["md"]))
        for combo in (self.spacecraft_combo, self.epoch_combo):
            combo.currentIndexChanged.connect(self._ask)
        for field in (self.start_field, self.end_field, self.number_spin):
            field.valueChanged.connect(self._ask)
        self.designator_edit.textChanged.connect(self._ask)

    def _build_found(self) -> QWidget:
        found = QWidget()
        column = QVBoxLayout(found)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        self.lines = QPlainTextEdit()
        self.lines.setReadOnly(True)
        self.lines.setFont(mono_font())
        self.lines.setAccessibleName("The TLE")
        self.lines.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.lines.setFixedHeight(3 * self.lines.fontMetrics().lineSpacing() + 2 * SPACE["lg"])
        column.addWidget(self.lines)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip("Copy the TLE: the name and the two lines")
        self.copy_button.clicked.connect(self._on_copy)
        self.save_button = QPushButton("Save TLE...")
        self.save_button.setToolTip("Write the name and the two lines to a file")
        self.save_button.clicked.connect(self._on_save)
        buttons = QHBoxLayout()
        buttons.addWidget(self.copy_button)
        buttons.addWidget(self.save_button)
        buttons.addStretch(1)
        column.addLayout(buttons)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        column.addWidget(self.summary)
        self.notes = NoteList("note")
        column.addWidget(self.notes)
        self.table = DataTable()
        self.table.setAccessibleName("How far the TLE is from the run")
        column.addWidget(self.table, 1)
        return found

    # -- the run ------------------------------------------------------------------

    def set_run(self, scenario, result, label: str = "") -> None:
        """The run shown (None, None: none). Its first days are the part to fit."""
        self._run = (scenario, result, label) if result is not None and scenario is not None else None
        names = [sc.name for sc in scenario.spacecraft if f"{sc.name}.position_N" in result.series] if self._run else []
        self._filling = True
        current = self.spacecraft_combo.currentText()
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(names)
        if current in names:
            self.spacecraft_combo.setCurrentText(current)
        if names:
            days = float(result.series[f"{names[0]}.position_N"].time_s[-1]) / _DAY_S
            if self.end_field.value() > days or self.start_field.value() >= days or self.end_field.value() <= 0.0:
                self.start_field.setValue(0.0)
                self.end_field.setValue(min(days, DEFAULT_DAYS))
        self._filling = False
        self._ask()

    # -- the fit ----------------------------------------------------------------------

    def _ask(self, *_args) -> None:
        """Fit a moment after the last change, or when the page is next shown."""
        if self._filling:
            return
        self.worker.cancel()
        self._dirty = True
        if self.isVisible():
            self._timer.start()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        if self._dirty:
            self.fit_now()

    def fit_now(self) -> None:
        """Fit with the fields as they are."""
        self._timer.stop()
        self._dirty = False
        self.found = None
        if self._run is None or self.spacecraft_combo.count() == 0:
            self._show_empty("No run yet", "Run the scenario: the TLE is fitted to its trajectory.", "Run")
            return
        scenario, result, _label = self._run
        name, epoch_at = self.spacecraft_combo.currentText(), self.epoch_combo.currentData()
        start_s, end_s = self.start_field.value() * _DAY_S, self.end_field.value() * _DAY_S
        number, designator = self.number_spin.value(), self.designator_edit.text().strip()
        self.worker.request(lambda: tle_fit.fit(result, scenario, name, start_s, end_s, epoch_at, number, designator))
        self._show_empty("Fitting the TLE...", "", None)

    def wait(self) -> None:
        """Until the fit asked for is done (tests); the result still arrives through the event loop."""
        self.worker.wait()

    def _show_empty(self, title: str, text: str, action: str | None) -> None:
        self.empty.set_text(title, text, action)
        self.stack.setCurrentIndex(0)

    def _on_fitted(self, found, error: str) -> None:
        if found is None:
            reason = error.partition(": ")[2] or error
            self._show_empty("No TLE from this part", f"{reason[:1].upper()}{reason[1:]}.", None)
            return
        self.found = found
        self.lines.setPlainText(found.text.rstrip("\n"))
        after = [span for span in found.spans if not span.fitted and span.start_s >= found.end_s]
        text = f"In the part fitted the TLE is {found.rms_km:.2f} km from the run (RMS)."
        if after:
            days = (after[-1].end_s - found.end_s) / _DAY_S
            text += (f" At the end of the run, {days:.1f} days after the part, it is up to "
                     f"{after[-1].largest_km:.1f} km away.")
        self.summary.setText(text)
        self.notes.set_notes([*found.notes, tle_fit.LIMITS])
        self.table.set_table(tle_fit.HEADERS, [Row(row) for row in tle_fit.rows(found)], numeric=tle_fit.NUMERIC,
                             stretch=2)
        self.stack.setCurrentIndex(1)

    # -- giving it away ---------------------------------------------------------------------

    def _on_copy(self) -> None:
        if self.found is not None:
            QGuiApplication.clipboard().setText(self.found.text)
            show_toast(self, "Copied the TLE", kind="success")

    def _on_save(self) -> None:
        if self.found is None:
            return
        name = f"{self.found.spacecraft}.tle".replace(" ", "_")
        path, _filter = QFileDialog.getSaveFileName(self, "Save the TLE", name, "TLE (*.tle *.txt)")
        if not path:
            return
        try:
            Path(path).write_text(self.found.text, encoding="ascii", errors="replace")
        except OSError as exc:
            report(self, f"Could not write {path}: {exc}")
            return
        report(self, f"Saved the TLE to {path}", kind="success")
