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
"""Orbit › Orbit design (GMAT review GM-01, decisions OD-1 to OD-8): find
an Earth orbit by what it has to do (``engine.orbit_finder``), see its
ground track, and give it to a spacecraft of the scenario.

The table lists the orbits that fit, one per row; the fields above it say
what the orbit has to do. A change searches again, in a worker
(:class:`model_worker.SerialWorker`), a quarter of a second after the
last key. **Use for spacecraft** emits ``orbit_chosen(spacecraft, OrbitIC)``:
the scenario editor writes it, and Undo takes it back.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QStackedWidget,
                               QVBoxLayout, QWidget)

from ..engine import orbit_finder as finder
from .data_table import DataTable, Row
from .model_worker import SerialWorker
from .radiation_belts_page import BeltMapCanvas
from .theme import SPACE, set_role
from .widgets import ComboBox, EmptyState, NumberField, SpinBox, flow_row, set_off_reason

TABLE_HEIGHT_PX = 170  # [px] its header and some rows, at least
ONE_ROW_HEIGHT_PX = 70  # [px] its header and one row
QWIDGETSIZE_MAX = 16777215  # [px] Qt's "no limit"
SEARCH_DELAY_MS = 250  # [ms] after the last change of a field
_EPOCH = "2030-01-01T00:00:00"  # until a scenario gives its own
TRACK_DAYS = 3  # [-] a longer cycle shows its first day on the map: all of it would be a grey map

#: (the entry of the list, its key, what the orbit does)
KINDS = (
    ("Repeating ground track", finder.REPEAT,
     "The ground track closes after a whole number of revolutions and days: the same places come back under the "
     "spacecraft at the end of each cycle."),
    ("Sun-synchronous", finder.SUN_SYNC,
     "The orbit plane turns with the mean Sun, once a year: each pass over a latitude is at the same local time."),
    ("Frozen", finder.FROZEN,
     "The perigee stays over the same latitude, so the height over a place is the same on every pass."),
    ("Molniya", "molniya",
     "Two revolutions a day at the critical inclination: the spacecraft spends most of its time high over one "
     "hemisphere."),
    ("Tundra", "tundra",
     "One revolution a day at the critical inclination: the spacecraft dwells over one region, once a day."),
    ("Geostationary", finder.GEOSTATIONARY, "The spacecraft stays over one longitude of the equator."),
)


def search(kind: str, values: dict) -> list[finder.Design]:
    """The orbits of ``kind`` for the fields' ``values``, in the worker."""
    if kind == finder.REPEAT:
        return finder.repeat_orbits(values["min_days"], values["max_days"], values["min_altitude_km"],
                                    values["max_altitude_km"], values["inclination_deg"], values["frozen"])
    if kind == finder.SUN_SYNC:
        return [finder.sun_synchronous(values["altitude_km"], values["frozen"])]
    if kind == finder.FROZEN:
        return [finder.frozen(values["altitude_km"], values["inclination_deg"])]
    if kind == finder.GEOSTATIONARY:
        return [finder.geostationary()]
    return [finder.dwell(2 if kind == "molniya" else 1, values["perigee_km"], values["south"])]


class OrbitDesignPage(QWidget):
    """Orbit › Orbit design. :meth:`set_scenario` gives it the epoch, the
    central body and the spacecraft. ``orbit_chosen``: the spacecraft's name
    and its new initial orbit (``OrbitIC``)."""

    orbit_chosen = Signal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.designs: list[finder.Design] = []
        self._epoch = _EPOCH
        self._body = "earth"
        self._names: list[str] = []
        self._dirty = True  # searches when first shown
        self.worker = SerialWorker(self)
        self.worker.finished.connect(self._on_found)
        self.placer = SerialWorker(self)  # the start state: a day of flight, a fraction of a second
        self.placer.finished.connect(self._on_placed)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SEARCH_DELAY_MS)
        self._timer.timeout.connect(self.search_now)
        content = QWidget()
        column = QVBoxLayout(content)
        column.setSpacing(SPACE["sm"])
        self._build_fields(column)
        self.stack = QStackedWidget()
        self.empty = EmptyState("Searching...", "")
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self._build_found())
        column.addWidget(self.stack, 1)
        scroll = QScrollArea()  # a short window scrolls the page rather than squeeze its table and its map
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll)
        self._on_kind()

    # -- the fields -------------------------------------------------------------------

    def _build_fields(self, column: QVBoxLayout) -> None:
        self.kind_combo = ComboBox()
        for label, key, _text in KINDS:
            self.kind_combo.addItem(label, key)
        self.kind_combo.setToolTip("What the orbit has to do")
        self.min_days_spin, self.max_days_spin = SpinBox(), SpinBox()
        for box, value, tip in ((self.min_days_spin, 1, "The shortest cycle to look for"),
                                (self.max_days_spin, 5, "The longest cycle to look for")):
            box.setRange(1, finder.MAX_REPEAT_DAYS)
            box.setValue(value)
            box.setSuffix(" d")
            box.setToolTip(f"{tip}: nodal days until the ground track closes")
        lowest = finder.MIN_ALTITUDE_KM
        self.min_altitude_field = NumberField("km", lowest, 40000.0, 1, 10.0, 450.0)
        self.min_altitude_field.setToolTip("The lowest mean altitude: the semi-major axis less the equatorial radius")
        self.max_altitude_field = NumberField("km", lowest, 40000.0, 1, 10.0, 800.0)
        self.max_altitude_field.setToolTip("The highest mean altitude")
        self.altitude_field = NumberField("km", lowest, 40000.0, 1, 10.0, 550.0)
        self.altitude_field.setToolTip("The mean altitude: the semi-major axis less the equatorial radius")
        self.perigee_field = NumberField("km", lowest, 40000.0, 1, 10.0, 600.0)
        self.perigee_field.setToolTip("The altitude of the perigee; the period gives the apogee")
        self.sun_check = QCheckBox("Sun-synchronous")
        self.sun_check.setChecked(True)
        self.sun_check.setToolTip("Each orbit gets the inclination that keeps its local time. Off: type the "
                                  "inclination")
        self.inclination_field = NumberField("deg", 1.0, 179.0, 3, 1.0, 51.6)
        self.inclination_field.setToolTip("The mean inclination")
        self.frozen_check = QCheckBox("Frozen")
        self.frozen_check.setToolTip("The small eccentricity that holds the perigee, over the north for most "
                                     "inclinations. Off: a circular mean orbit")
        self.south_check = QCheckBox("Over the south")
        self.south_check.setToolTip("The apogee over the southern hemisphere")
        self.fields: dict[str, tuple[QWidget, tuple[str, ...]]] = {}
        widgets = [_labelled("Orbit", self.kind_combo)]
        low, both, dwells = (finder.REPEAT,), (finder.REPEAT, finder.SUN_SYNC), ("molniya", "tundra")
        for key, widget, kinds in (
                ("min_days", _labelled("Cycle from", self.min_days_spin), low),
                ("max_days", _labelled("to", self.max_days_spin), low),
                ("min_altitude", _labelled("Altitude from", self.min_altitude_field), low),
                ("max_altitude", _labelled("to", self.max_altitude_field), low),
                ("altitude", _labelled("Altitude", self.altitude_field), (finder.SUN_SYNC, finder.FROZEN)),
                ("perigee", _labelled("Perigee altitude", self.perigee_field), dwells),
                ("sun", self.sun_check, low),
                ("inclination", _labelled("Inclination", self.inclination_field), (finder.REPEAT, finder.FROZEN)),
                ("frozen", self.frozen_check, both),
                ("south", self.south_check, dwells)):
            self.fields[key] = (widget, kinds)
            widgets.append(widget)
        column.addWidget(flow_row(*widgets, spacing=SPACE["md"]))
        self.meaning = set_role(QLabel(""), tone="secondary")
        self.meaning.setWordWrap(True)
        column.addWidget(self.meaning)
        self.kind_combo.currentIndexChanged.connect(self._on_kind)
        for box in (self.min_days_spin, self.max_days_spin, self.min_altitude_field, self.max_altitude_field,
                    self.altitude_field, self.perigee_field, self.inclination_field):
            box.valueChanged.connect(self._ask)
        for check in (self.frozen_check, self.south_check):
            check.toggled.connect(self._ask)
        self.sun_check.toggled.connect(self._on_sun)

    def _build_found(self) -> QWidget:
        found = QWidget()
        column = QVBoxLayout(found)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        self.table = DataTable()
        self.table.set_single_pick()
        self.table.set_fit_width()
        self.table.setMinimumHeight(TABLE_HEIGHT_PX)
        self.table.row_chosen.connect(self._show_track)
        column.addWidget(self.table, 2)
        self.ltan_field = NumberField("h", 0.0, 24.0, 3, 0.5, 10.5)
        self.ltan_field.setToolTip("The local mean solar time at the ascending node: 10.5 h is 10:30")
        self.longitude_field = NumberField("deg", -180.0, 360.0, 3, 1.0, 0.0)
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("The spacecraft that gets the orbit")
        self.use_button = QPushButton("Use for spacecraft")
        set_role(self.use_button, role="primary")
        self.use_button.setToolTip("Write the orbit into the scenario as the spacecraft's initial orbit, at the "
                                   "scenario's epoch. Undo: Ctrl+Z")
        self.use_button.clicked.connect(self._on_use)
        self.ltan_row = _labelled("Local time of the ascending node", self.ltan_field)
        self.longitude_row = _labelled("Longitude", self.longitude_field)
        self.longitude_label = self.longitude_row.layout().itemAt(0).widget()
        column.addWidget(flow_row(self.ltan_row, self.longitude_row, _labelled("Spacecraft", self.spacecraft_combo),
                                  self.use_button, spacing=SPACE["md"]))
        self.map = BeltMapCanvas()
        column.addWidget(self.map, 3)
        self.caption = set_role(QLabel(""), tone="secondary")
        self.caption.setWordWrap(True)
        column.addWidget(self.caption)
        self.ltan_field.valueChanged.connect(self._show_track)
        self.longitude_field.valueChanged.connect(self._show_track)
        return found

    def kind(self) -> str:
        return self.kind_combo.currentData()

    def values(self) -> dict:
        """The fields as :func:`search` takes them; no inclination: Sun-synchronous."""
        sun = self.kind() == finder.REPEAT and self.sun_check.isChecked()
        return {"min_days": self.min_days_spin.value(), "max_days": self.max_days_spin.value(),
                "min_altitude_km": self.min_altitude_field.value(), "max_altitude_km": self.max_altitude_field.value(),
                "altitude_km": self.altitude_field.value(), "perigee_km": self.perigee_field.value(),
                "inclination_deg": None if sun else self.inclination_field.value(),
                "frozen": self.frozen_check.isChecked(), "south": self.south_check.isChecked()}

    def _on_kind(self, _index: int = 0) -> None:
        kind = self.kind()
        for widget, kinds in self.fields.values():
            widget.setVisible(kind in kinds)
        self.meaning.setText(next(text for _label, key, text in KINDS if key == kind))
        if kind in ("molniya", "tundra"):  # each its usual perigee
            self.perigee_field.setValue(600.0 if kind == "molniya" else 24000.0)
        self._on_sun()

    def _on_sun(self, _on: bool = True) -> None:
        self.fields["inclination"][0].setVisible(self.kind() == finder.FROZEN or (
            self.kind() == finder.REPEAT and not self.sun_check.isChecked()))
        self._ask()

    # -- the search ---------------------------------------------------------------------

    def _ask(self, *_args) -> None:
        """Search a moment after the last change, or when the page is next shown."""
        self.worker.cancel()
        self._dirty = True
        if self.isVisible():
            self._timer.start()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        if self._dirty:
            self.search_now()

    def search_now(self) -> None:
        """Search for the fields as they are."""
        self._timer.stop()
        self._dirty = False
        kind, values = self.kind(), self.values()
        self.worker.request(lambda: search(kind, values))

    def wait(self) -> None:
        """Until the search asked for is done (tests); the result still arrives through the event loop."""
        self.worker.wait()

    def _on_found(self, designs, error: str) -> None:
        self.designs = designs or []
        if not self.designs:
            reason = error.partition(": ")[2] or error
            text = f"{reason[:1].upper()}{reason[1:]}." if reason else ("No ground track closes in these cycles and "
                                                                       "altitudes. Widen one of them.")
            self.empty.set_text("No orbit fits", text)
            self.stack.setCurrentIndex(0)
            return
        chosen = self.table.chosen_row()
        self.table.set_table(finder.HEADERS, [Row(finder.table_row(design)) for design in self.designs],
                             numeric=tuple(range(len(finder.HEADERS))))
        repeats, circular = self.designs[0].kind == finder.REPEAT, all(d.eccentricity == 0.0 for d in self.designs)
        self.table.set_hidden_columns((() if repeats else finder.CYCLE_COLUMNS)
                                      + (finder.SHAPE_COLUMNS if circular else ()))
        if repeats:
            self.table.setMinimumHeight(TABLE_HEIGHT_PX)
            self.table.setMaximumHeight(QWIDGETSIZE_MAX)
        else:  # one orbit: the room is the map's
            self.table.setFixedHeight(ONE_ROW_HEIGHT_PX)
        sun = self.designs[0].sun_synchronous
        self.ltan_row.setVisible(sun)
        self.longitude_row.setVisible(not sun)
        name, tip = {finder.DWELL: ("Longitude of the apogee", "The east longitude the spacecraft dwells over"),
                     finder.GEOSTATIONARY: ("Longitude", "The east longitude the spacecraft stays over")}.get(
                         self.designs[0].kind, ("Longitude of the ascending node",
                                                "The east longitude of the first ascending node, at the epoch"))
        self.longitude_label.setText(name)
        self.longitude_field.setToolTip(tip)
        self.stack.setCurrentIndex(1)
        self.table.view.selectRow(min(chosen or 0, len(self.designs) - 1))
        self._show_track()

    # -- the orbit picked ------------------------------------------------------------------

    def design(self) -> finder.Design | None:
        """The orbit of the row picked."""
        row = self.table.chosen_row()
        return self.designs[row] if row is not None and row < len(self.designs) else None

    def placement(self) -> finder.Placement:
        if self.designs and self.designs[0].sun_synchronous:
            return finder.Placement(ltan_hour=self.ltan_field.value())
        return finder.Placement(longitude_deg=self.longitude_field.value())

    def _show_track(self, *_args) -> None:
        design = self.design()
        if design is None:
            return
        whole = design.revolutions > 0 and design.days <= TRACK_DAYS
        days = design.days if whole else 1
        try:
            track = finder.ground_track(design, self._epoch, self.placement(), days * 86400.0)
        except ValueError:  # an epoch the editor marks as wrong
            self.map.set_data(None, 0, self.map.track_deg[:0])
            self.caption.setText("The scenario's epoch is not a date: no ground track.")
            return
        self.map.set_data(None, 0, track)
        self.map.set_index(0)
        self.map.setAccessibleName("World map: the ground track of the orbit picked")
        if design.kind == finder.GEOSTATIONARY:
            text = "The dot is the place the spacecraft stays over."
        elif whole:
            text = f"The whole cycle, {design.days} d from the scenario's epoch. The dot is the start."
        else:
            text = "The first day from the scenario's epoch. The dot is the start."
        self.caption.setText(f"{text} The Sun, the Moon and drag move a real orbit away from its design: orbit "
                             "control holds it.")

    # -- the scenario --------------------------------------------------------------------------

    def set_scenario(self, scenario, names: list[str]) -> None:
        """The scenario as the editor has it (None while it does not
        validate) and its spacecraft."""
        if scenario is not None:
            self._epoch, self._body = scenario.epoch_utc, scenario.gravity.central_body
        if names != self._names:
            current = self.spacecraft_combo.currentText()
            self.spacecraft_combo.clear()
            self.spacecraft_combo.addItems(names)
            if current in names:
                self.spacecraft_combo.setCurrentText(current)
            self._names = list(names)
        self._refresh_use()
        if self.isVisible():
            self._show_track()

    def _refresh_use(self) -> None:
        if not self._names:
            set_off_reason(self.use_button, False, "Off: the scenario has no spacecraft.")
        else:
            set_off_reason(self.use_button, self._body == "earth" and not self.placer.busy,
                           "Off: these are orbits around the Earth, and the scenario has another central body."
                           if self._body != "earth" else "Off: the orbit is being placed.")

    def _on_use(self) -> None:
        design, name = self.design(), self.spacecraft_combo.currentText()
        if design is None or not name:
            return
        epoch, placement = self._epoch, self.placement()
        self.placer.request(lambda: (name, finder.place(design, epoch, placement)))
        self._refresh_use()

    def _on_placed(self, answer, error: str) -> None:
        self._refresh_use()
        if error:
            logging.getLogger(__name__).error("The orbit could not be placed: %s", error)
            self.caption.setText(f"Not used: {error.partition(': ')[2] or error}.")
            return
        self.orbit_chosen.emit(*answer)


def _labelled(text: str, field: QWidget) -> QWidget:
    """``field`` after its label, as one piece of a wrapping row."""
    holder = QWidget()
    row = QHBoxLayout(holder)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(SPACE["sm"])
    label = QLabel(text)
    label.setBuddy(field)
    row.addWidget(label)
    row.addWidget(field)
    return holder
