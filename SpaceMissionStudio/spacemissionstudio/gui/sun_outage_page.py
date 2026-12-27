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
"""Comms › Sun outages (GMAT review GM-07, decisions SO-1 to SO-6): when
the Sun stands behind a spacecraft, as a ground station's antenna sees it
(``analyses.sun_outage``).

Two questions: the outages in **the run shown**, and those of **a
geostationary satellite** over a longitude, a year ahead. The fields say
what counts as an outage. A change looks again, in a worker
(:class:`model_worker.SerialWorker`), a quarter of a second after the last
key and only while the page shows. ``events_changed``: the outages of the
run shown, for the Timeline.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from ..analyses import sun_outage
from .data_table import DataTable, Row
from .feedback import report
from .model_worker import SerialWorker
from .theme import SPACE, set_role
from .value_sheet import NoteList
from .widgets import ComboBox, EmptyState, NumberField, SpinBox, flow_row, set_off_reason

SEARCH_DELAY_MS = 250  # [ms] after the last change of a field
RUN, GEOSTATIONARY = "run", "geostationary"
LOSS, ANGLE = "loss", "angle"
_INTRO = ("When the Sun stands behind the spacecraft, the station's antenna receives the Sun's radio noise too, and "
          "the downlink can be lost. Each row is one outage.")


class SunOutagePage(QWidget):
    """The page. :meth:`set_scenario` gives it the scenario in the editor
    (its stations and its epoch), :meth:`set_run` the run shown."""

    events_changed = Signal(list)
    run_requested = Signal()  # the empty state's Run

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._run: tuple | None = None  # (scenario, result, label)
        self._epoch = ""  # the scenario's, which the start follows until it is typed
        self._dirty = True
        self.found: sun_outage.Found | None = None
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_found)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SEARCH_DELAY_MS)
        self._timer.timeout.connect(self.search_now)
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
        self.table = DataTable()
        self.table.setAccessibleName("Sun outages")
        self.stack.addWidget(self.table)
        layout.addWidget(self.stack, 1)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.notes = NoteList("note")
        layout.addWidget(self.notes)
        self.save_button = QPushButton("Save CSV...")
        self.save_button.setToolTip("Write the outages as CSV, in SI units and UTC")
        self.save_button.clicked.connect(self._on_save)
        buttons = QHBoxLayout()
        buttons.addWidget(self.save_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self._on_question()

    def _build_fields(self, layout: QVBoxLayout) -> None:
        self.question_combo = ComboBox()
        self.question_combo.addItem("The run shown", RUN)
        self.question_combo.addItem("A geostationary satellite", GEOSTATIONARY)
        self.question_combo.setToolTip("The spacecraft of the run, or a satellite held over a longitude, as far ahead "
                                       "as you like")
        self.longitude_field = NumberField("deg", -180.0, 360.0, 3, 1.0, 0.0)
        self.longitude_field.setToolTip("The east longitude the satellite stays over")
        self.start_edit = QLineEdit()
        self.start_edit.setMinimumWidth(self.start_edit.fontMetrics().horizontalAdvance("2030-01-01T00:00:00Z")
                                        + 2 * SPACE["lg"])
        self.start_edit.setPlaceholderText("ISO 8601 UTC, e.g. 2030-01-01T00:00:00")
        self.start_edit.setToolTip("The first day to look at, UTC. It follows the scenario's epoch until you type one")
        self.days_spin = SpinBox()
        self.days_spin.setRange(1, 3660)
        self.days_spin.setValue(365)
        self.days_spin.setSuffix(" d")
        self.days_spin.setToolTip("How far ahead to look: a year has two seasons, near the equinoxes")
        self.frequency_field = NumberField("GHz", 0.1, 100.0, 4, 0.5, sun_outage.DEFAULT_FREQUENCY_HZ * 1e-9)
        self.frequency_field.setToolTip("The satellite's downlink carrier. The Sun is brighter at a low frequency")
        self.rule_combo = ComboBox()
        self.rule_combo.addItem("Counts from a loss of", LOSS)
        self.rule_combo.addItem("Counts below an angle of", ANGLE)
        self.rule_combo.setAccessibleName("What counts as an outage")
        self.rule_combo.setToolTip("The loss of C/N, from the station's receive gain and system noise temperature; or "
                                   "a fixed angle between the spacecraft and the Sun, as deep-space stations plan it")
        self.loss_field = NumberField("dB", 0.01, 60.0, 2, 0.5, sun_outage.DEFAULT_LOSS_DB)
        self.loss_field.setToolTip("The loss of C/N that your link does not survive: its margin")
        self.angle_field = NumberField("deg", 0.01, 90.0, 2, 0.5, 2.0)
        self.angle_field.setToolTip("Between the spacecraft and the Sun's centre, as the station sees them")
        self.geostationary_fields = [_labelled("Longitude", self.longitude_field),
                                     _labelled("From", self.start_edit), _labelled("for", self.days_spin),
                                     _labelled("Downlink", self.frequency_field)]
        layout.addWidget(flow_row(_labelled("Look at", self.question_combo), *self.geostationary_fields,
                                  _together(self.rule_combo, self.loss_field, self.angle_field), spacing=SPACE["md"]))
        self.question_combo.currentIndexChanged.connect(self._on_question)
        self.rule_combo.currentIndexChanged.connect(self._on_question)
        for field in (self.longitude_field, self.days_spin, self.frequency_field, self.loss_field, self.angle_field):
            field.valueChanged.connect(self._ask)
        self.start_edit.textChanged.connect(self._ask)

    def question(self) -> str:
        return self.question_combo.currentData()

    def _on_question(self, _index: int = 0) -> None:
        for widget in self.geostationary_fields:
            widget.setVisible(self.question() == GEOSTATIONARY)
        self.loss_field.setVisible(self.rule_combo.currentData() == LOSS)
        self.angle_field.setVisible(self.rule_combo.currentData() == ANGLE)
        self._ask()

    # -- what it looks at ------------------------------------------------------

    def set_scenario(self, scenario) -> None:
        """The scenario in the editor (None: none open, or one that does not validate)."""
        self._scenario = scenario
        if scenario is not None and self.start_edit.text() in ("", self._epoch):
            self._epoch = scenario.epoch_utc
            self.start_edit.setText(scenario.epoch_utc)
        if self.question() == GEOSTATIONARY:
            self._ask()

    def set_run(self, scenario, result, label: str = "") -> None:
        """The run shown (None, None: none)."""
        self._run = (scenario, result, label) if result is not None and scenario is not None else None
        self.events_changed.emit([])  # the last run's are not this one's
        if self.question() == RUN:
            self._ask()

    # -- the search ---------------------------------------------------------------

    def _ask(self, *_args) -> None:
        """Look again a moment after the last change, or when the page is next shown."""
        self.worker.cancel()
        self._dirty = True
        if self.isVisible():
            self._timer.start()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        if self._dirty:
            self.search_now()

    def _nothing_to_look_at(self) -> tuple[str, str, bool] | None:
        """``(title, text, offer Run)`` when the question cannot be asked yet."""
        if self.question() == RUN:
            if self._run is None:
                return "No run yet", "Run the scenario to see the outages in it, or look at a geostationary " \
                                     "satellite.", True
            scenario = self._run[0]
        else:
            scenario = self._scenario
            if scenario is None:
                return "No valid scenario", "The ground stations come from the scenario. Fix the problems in the " \
                                            "Problems panel (Ctrl+J).", False
        if not scenario.ground_stations:
            return "No ground station", "Add one on Ground stations: the outages are seen from there.", False
        return None

    def search_now(self) -> None:
        """Look with the fields as they are."""
        self._timer.stop()
        self._dirty = False
        self.found = None
        missing = self._nothing_to_look_at()
        if missing is not None:
            title, text, run = missing
            self._show_empty(title, text, "Run" if run else None)
            return
        loss, angle = self.loss_field.value(), None
        if self.rule_combo.currentData() == ANGLE:
            angle = self.angle_field.value()
        if self.question() == RUN:
            scenario, result, _label = self._run
            self.worker.request(lambda: (RUN, sun_outage.of_run(result, scenario, loss, angle)))
        else:
            stations, longitude = list(self._scenario.ground_stations), self.longitude_field.value()
            start, days = self.start_edit.text().strip(), float(self.days_spin.value())
            carrier = self.frequency_field.value() * 1e9  # [GHz] -> [Hz]
            self.worker.request(lambda: (GEOSTATIONARY, sun_outage.of_geostationary(
                stations, longitude, start, days, loss, angle, carrier)))
        self._show_empty("Looking for the Sun...", "", None)

    def wait(self) -> None:
        """Until the search asked for is done (tests); the result still arrives through the event loop."""
        self.worker.wait()

    def _show_empty(self, title: str, text: str, action: str | None) -> None:
        self.empty.set_text(title, text, action)
        self.stack.setCurrentWidget(self.empty)
        self.summary.setText("")
        self.notes.set_notes([])
        set_off_reason(self.save_button, False, "Off: there is no outage to write.")

    def _on_found(self, answer, error: str) -> None:
        if answer is None:
            reason = error.partition(": ")[2] or error
            self._show_empty("The outages cannot be computed", f"{reason[:1].upper()}{reason[1:]}.", None)
            return
        question, found = answer
        self.found = found
        if found.outages:
            self.table.set_table(sun_outage.HEADERS, [Row(row) for row in sun_outage.rows(found)],
                                 numeric=sun_outage.NUMERIC)
            self.stack.setCurrentWidget(self.table)
        else:
            self._show_empty("No Sun outage", "The Sun is never close enough behind the spacecraft in this time.", None)
        set_off_reason(self.save_button, bool(found.outages), "Off: there is no outage to write.")
        self.summary.setText(_summary(found) if found.outages else "")
        self.notes.set_notes(sun_outage.limit_lines(found) + [f"{note}." for note in found.notes])
        if question == RUN:
            self.events_changed.emit(sun_outage.events(found))

    def _on_save(self) -> None:
        if self.found is None or not self.found.outages:
            return
        path, _filter = QFileDialog.getSaveFileName(self, "Save the Sun outages", "sun_outages.csv", "CSV (*.csv)")
        if not path:
            return
        try:
            Path(path).write_text(sun_outage.csv_text(self.found), encoding="utf-8")
        except OSError as exc:
            report(self, f"Could not write {path}: {exc}")
            return
        report(self, f"Saved the Sun outages to {path}", kind="success")


def _summary(found: sun_outage.Found) -> str:
    """How many and how long, a station and a spacecraft each."""
    totals: dict[tuple[str, str], list[float]] = {}
    for outage in found.outages:
        totals.setdefault((outage.station, outage.spacecraft), []).append(outage.duration_s / 60.0)
    return " ".join(f"{station}, {spacecraft}: {len(minutes)} outage{'s' if len(minutes) > 1 else ''}, "
                    f"{sum(minutes):.1f} min together, the longest {max(minutes):.1f} min."
                    for (station, spacecraft), minutes in totals.items())


def _labelled(text: str, field: QWidget) -> QWidget:
    """``field`` after its label, as one piece of a wrapping row."""
    label = QLabel(text)
    label.setBuddy(field)
    return _together(label, field)


def _together(*widgets: QWidget) -> QWidget:
    """``widgets`` side by side, never parted by a line break."""
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(SPACE["sm"])
    for widget in widgets:
        row.addWidget(widget)
    return holder
