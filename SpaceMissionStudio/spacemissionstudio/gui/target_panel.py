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
"""The panel beside the 2D map for one target: a place clicked on the map
that can become a target, or a target there is, with the times at which a
spacecraft of the run shown could take its picture (decision FOV-8).

The times are the windows of ``operations.opportunities``: the spacecraft
turns to the target, within the off-nadir and Sun limits. They are found in
a worker, :data:`WAIT_MS` after the last change. Picking one moves the time
shown there.
"""

from __future__ import annotations

import bisect

from PySide6.QtCore import QObject, QSignalBlocker, Qt, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import QBoxLayout, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QToolButton, QVBoxLayout, QWidget

from ..engine.events import utc_text
from ..operations import geometry, opportunities
from ..operations.new_target import new_target
from ..operations.targets import aim_point
from ..operations.timebase import TimeBase
from ..schema.operations import TargetConfig
from .data_table import DataTable, Row
from .theme import SPACE, icon, set_role
from .widgets import NumberField

WAIT_MS = 250  # [ms] after the last change of a field
WIDTH_PX = 370  # [px] beside the map
HEIGHT_PX = 330  # [px] under it
_NO_RUN = "Run the scenario to see when a spacecraft can take this picture."
_LIVE = "The picture times come when the run has finished."
_NONE = "No spacecraft can take this picture in the run shown, with these limits."
_LOOKING = "Looking for picture times..."


class PictureTimes(QObject):
    """The windows of one target in one finished run, from a worker; the
    newest request wins. The run's geometry is kept for the next one."""

    found = Signal(object, str)  # the windows by time (None: not found), why not

    _done = Signal(int, object, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._asked = self._answered = 0
        self._kept: tuple = (None, None)  # the worker's: the run, its geometry
        self._done.connect(self._on_done)

    def ask(self, scenario, result, target: TargetConfig) -> None:
        self._asked += 1
        number = self._asked
        self._pool.start(lambda: self._find(number, scenario, result, target))

    def forget(self) -> None:
        """An answer still to come is of no use now."""
        self._asked += 1
        self._answered = self._asked

    def is_idle(self) -> bool:
        return self._answered == self._asked

    def wait(self) -> None:
        self._pool.waitForDone()

    def _find(self, number: int, scenario, result, target: TargetConfig) -> None:
        windows, why = None, ""
        if number == self._asked:  # else a newer one waits
            try:
                if self._kept[0] is not result:
                    self._kept = (result, geometry.of_whole_run(result, scenario))
                windows = opportunities.target_windows(self._kept[1], target, list(self._kept[1].tracks),
                                                       TimeBase(scenario.epoch_utc))
                windows.sort(key=lambda window: window.best_s)
            except (geometry.GeometryError, ValueError, KeyError) as exc:
                why = str(exc)
        try:
            self._done.emit(number, windows, why)
        except RuntimeError:  # the window was closed meanwhile
            pass

    def _on_done(self, number: int, windows, why: str) -> None:
        if number == self._asked:
            self._answered = number
            self.found.emit(windows, why)


class TargetPanel(QWidget):
    """The panel (module docstring)."""

    changed = Signal()  # another place or name
    closed = Signal()
    add_requested = Signal(object)  # a TargetConfig
    edit_requested = Signal(str)  # a target's name
    time_picked = Signal(float)  # [s]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.target: TargetConfig | None = None
        self.is_new = False
        self.windows: list = []
        self._run: tuple | None = None  # (scenario, result) of a finished run
        self._live = False
        self._time_s = 0.0  # [s] shown now
        self._next: int | None = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["md"])
        outer.setSpacing(SPACE["sm"])
        head = QHBoxLayout()
        self.title = set_role(QLabel(), role="heading")
        head.addWidget(self.title, 1)
        self.close_button = QToolButton()
        self.close_button.setIcon(icon("x", "text.secondary"))
        self.close_button.setToolTip("Close (Esc)")
        self.close_button.setAccessibleName("Close the target panel")
        self.close_button.clicked.connect(self.close_panel)
        head.addWidget(self.close_button)
        outer.addLayout(head)
        self._halves = QBoxLayout(QBoxLayout.Direction.TopToBottom)  # the fields and the times (set_under)
        self._halves.setSpacing(SPACE["sm"])
        outer.addLayout(self._halves, 1)
        column = QVBoxLayout()
        column.setSpacing(SPACE["sm"])
        self._halves.addLayout(column)
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.name_edit = QLineEdit()
        self.name_edit.textEdited.connect(self._on_name)
        self.latitude = NumberField("deg", -90.0, 90.0, 2, 0.1)
        self.latitude.setToolTip("Geodetic latitude (WGS-84), north positive. Click the map to put another place here.")
        self.longitude = NumberField("deg", -180.0, 180.0, 2, 0.1)
        self.longitude.setToolTip("Longitude, east positive")
        self.off_nadir = NumberField("deg", 0.0, 89.0, 1, 1.0)
        self.off_nadir.setToolTip("How far from straight down the spacecraft may turn for the picture")
        self.sun = NumberField("deg", -90.0, 89.0, 1, 1.0)
        self.sun.setToolTip("The lowest height of the Sun above the horizon at the target, for enough light in the "
                            "picture. -90°: at night too")
        for text, field in (("Name", self.name_edit), ("Latitude", self.latitude), ("Longitude", self.longitude),
                            ("Farthest off nadir", self.off_nadir), ("Lowest Sun elevation", self.sun)):
            form.addRow(text, field)
            if field is not self.name_edit:
                field.valueChanged.connect(self._on_value)
        column.addLayout(form)
        self.button = QPushButton()  # secondary: the top bar's Run is the one accent (UI-03)
        self.button.clicked.connect(self._on_button)
        column.addWidget(self.button)
        column.addStretch(1)
        column = QVBoxLayout()
        column.setSpacing(SPACE["sm"])
        self._halves.addLayout(column, 1)
        self.times_title = set_role(QLabel("Picture times in this run"), role="heading")
        self.times_title.setToolTip("When a spacecraft can take the picture if it turns to the target, within the "
                                    "limits above. The Timeline shows when a camera really had it in view.")
        column.addWidget(self.times_title)
        self.table = DataTable(_NO_RUN)
        self.table.view.setAccessibleName("Picture times")
        self.table.set_single_pick()
        self.table.row_chosen.connect(self._on_row)
        column.addWidget(self.table, 1)
        self.note = set_role(QLabel(), role="caption")
        self.note.setWordWrap(True)
        column.addWidget(self.note)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(WAIT_MS)
        self._timer.timeout.connect(self._ask)
        self.times = PictureTimes(self)
        self.times.found.connect(self._on_found)
        self.set_under(False)

    def set_under(self, under: bool) -> None:
        """Under the map, the fields left and the times right; else beside it, one above the other."""
        self._halves.setDirection(QBoxLayout.Direction.LeftToRight if under else QBoxLayout.Direction.TopToBottom)
        self._halves.setSpacing(SPACE["lg" if under else "sm"])
        most = 16777215  # [px] Qt's QWIDGETSIZE_MAX: no limit
        self.setMinimumSize(0 if under else WIDTH_PX, HEIGHT_PX if under else 0)
        self.setMaximumSize(most if under else WIDTH_PX, HEIGHT_PX if under else most)

    # -- what it shows ------------------------------------------------------------------
    def open_place(self, section, latitude_deg: float, longitude_deg: float) -> None:
        """A place that can become a target; open already, only the place moves."""
        if self.target is None or not self.is_new:
            self._open(new_target(section, latitude_deg, longitude_deg), new=True)
            return
        self.latitude.setValue(round(latitude_deg, 4))
        self.longitude.setValue(round(longitude_deg, 4))

    def open_target(self, target: TargetConfig) -> None:
        """A target there is: its limits are changed on Scenario › Operations."""
        self._open(target, new=False)

    def _open(self, target: TargetConfig, new: bool) -> None:
        self.target, self.is_new = target, new
        self.title.setText("New target" if new else target.name)
        self.title.setToolTip(self.title.text())
        latitude, longitude, _altitude = aim_point(target)
        longitude = longitude if longitude < 180.0 else longitude - 360.0
        values = {self.latitude: round(latitude, 6), self.longitude: round(longitude, 6),  # [deg] 0.1 m on the ground
                  self.off_nadir: target.max_off_nadir_deg or 0.0,
                  self.sun: target.sun_elevation_deg[0] if target.sun_elevation_deg else -90.0}
        self.name_edit.setText(target.name)
        for field, value in values.items():
            with QSignalBlocker(field):
                field.setValue(value)
            field.setEnabled(new)
        self.name_edit.setEnabled(new)
        self.button.setText("Add target" if new else "Edit target")
        self.button.setToolTip("Adds it to Scenario › Operations › Targets, for the plan too (undo: Ctrl+Z)" if new
                               else "Opens Scenario › Operations › Targets")
        self.show()
        self._ask()
        self.changed.emit()

    def close_panel(self) -> None:
        self.target = None
        self._timer.stop()
        self.times.forget()
        self.hide()
        self.closed.emit()

    def set_run(self, scenario, result, live: bool = False) -> None:
        """The run whose picture times are shown (None: none, or not finished)."""
        self._run, self._live = (scenario, result) if result is not None else None, live
        if self.target is not None:
            self._ask()

    def set_time(self, time_s: float) -> None:
        """The time shown [s]: the next picture is the first one after it."""
        self._time_s = time_s
        if self._next_window() != self._next:
            self._fill()

    # -- the fields ---------------------------------------------------------------------
    def _on_name(self, text: str) -> None:
        self.target.name = text.strip()
        self.button.setEnabled(bool(self.target.name))
        self.changed.emit()

    def _on_value(self, _value: float) -> None:
        if self.target is None or not self.is_new:
            return
        moved = (self.target.latitude_deg, self.target.longitude_deg) != (self.latitude.value(), self.longitude.value())
        self.target.latitude_deg, self.target.longitude_deg = self.latitude.value(), self.longitude.value()
        self.target.max_off_nadir_deg = self.off_nadir.value()
        highest = self.target.sun_elevation_deg[1] if self.target.sun_elevation_deg else 90.0  # [deg]
        self.target.sun_elevation_deg = [self.sun.value(), highest] if self.sun.value() > -90.0 else None
        self._timer.start()
        if moved:
            self.changed.emit()

    def _on_button(self) -> None:
        if self.is_new:
            self.add_requested.emit(self.target)
        else:
            self.edit_requested.emit(self.target.name)

    # -- the times ----------------------------------------------------------------------
    def _ask(self) -> None:
        self._timer.stop()
        self._show_windows([], _LIVE if self._live else _NO_RUN if self._run is None else _LOOKING)
        if self._run is None or self.target is None:
            self.times.forget()
            return
        self.times.ask(*self._run, self.target)

    def _on_found(self, windows, why: str) -> None:
        self._show_windows(windows or [], _NONE if windows is not None else f"No picture times: {why}.")

    def _show_windows(self, windows: list, empty: str) -> None:
        self.windows = windows
        self.table.set_empty_text(empty)
        self._fill()
        if self._next is not None:
            self.table.view.scrollTo(self.table.proxy.index(self._next, 0))

    def _next_window(self) -> int | None:
        k = bisect.bisect_right([window.best_s for window in self.windows], self._time_s)
        return k if k < len(self.windows) else None

    def _fill(self) -> None:
        self._next = self._next_window()
        rows = []
        times = TimeBase(self._run[0].epoch_utc).to_utc([w.best_s for w in self.windows]) if self.windows else []
        for k, (window, moment) in enumerate(zip(self.windows, times)):
            cells = [utc_text(moment, "seconds"), f"{window.min_off_nadir_deg:.1f}",
                     f"{window.at(window.best_s, 'sun_elevation_deg'):.1f}"]
            tip = (f"Possible for {window.end_s - window.start_s:.0f} s around this time; here the spacecraft turns "
                   "least from straight down")
            rows.append(Row(cells, tooltips=dict.fromkeys(range(3), tip), bold=k == self._next,
                            notes={0: window.spacecraft + (" · next" if k == self._next else "")}))
        self.table.set_table(["Time (UTC)", "Off nadir [deg]", "Sun [deg]"], rows, numeric=(1, 2))
        self.note.setText("Without clouds. The plan (Run › Plan) also looks at the time to turn, power and data."
                          if rows else "")
        self.note.setVisible(bool(rows))

    def _on_row(self, row: int) -> None:
        if 0 <= row < len(self.windows):
            self.time_picked.emit(float(self.windows[row].best_s))

    def keyPressEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        if event.key() == Qt.Key.Key_Escape:
            self.close_panel()
            return
        super().keyPressEvent(event)
