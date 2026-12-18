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
"""The thermal 3D viewer with readouts (slice S4: review TC-05, TC-06):
Run › Thermal's 3D model tab.

- The banded temperature map (``thermal_map``, decision TM-08) in a 3D
  view: each thermal element of a meshed model in its band's colour, each
  face of a lumped one in its node's. **Colour by** the hottest, coldest
  or mean over the run, or the temperature at a time.
- **One scale** (decision TV-01): by default the bands span the case's
  coldest to hottest element over the whole run, so a colour means the
  same temperature at every time, in every colour mode and on Results ›
  3D View, which takes the same bands, palette and range
  (``thermal_readouts.scale_settings``). Clear **Auto range** to fix it.
- **A time bar**: Play and Pause, a slider and the elapsed time. It moves
  the app's shared time cursor and follows it, so the plots, the Timeline
  and the 3D View show the same time. Moving it shows the temperatures at
  that time.
- **Readouts** (``thermal_readouts.ThermalReadouts``): the time, sunlit or
  eclipse, the heaters' power, the hottest and coldest element, and each
  node's temperature now, range, margin, status and heaters. In the view:
  hovering an element gives its node, its temperature, its range over the
  run and its margin; the hottest and coldest elements are labelled; a
  click on an element (or a double click on a node) pins a label with the
  node's name, its temperature now and its status.

The map, the readouts and the labels are made on the GUI thread within
its 50 ms (the meshed map: ``tests/gui/test_thermal_map.py``); changes
that come quickly (a slider dragged, playing) are drawn once per
:data:`_REDRAW_MS`; a control's change is drawn at once.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QPushButton, QSlider, QSplitter, QVBoxLayout,
                               QWidget)

from . import thermal_map
from .flow_layout import FlowLayout
from .theme import SPACE, icon, set_role
from .theme.palettes import CONTOUR_PALETTES
from .thermal_readouts import ThermalReadouts, clock_text, scale_settings
from .widgets import ComboBox, NumberField, set_off_reason

MODES = thermal_map.MODES
AT_A_TIME = MODES[3]
_REDRAW_MS = 60  # [ms] changes within this time are drawn once
_PLAY_MS = 250  # [ms] one step of playback
_PLAY_STEPS = 120  # [-] a whole case plays in about this many steps (30 s)
_MODEL_HEIGHT_PX = 240  # [px] the view's least height (the page fits a 720 px window)
_READOUTS_WIDTH_PX = 500  # [px] the readouts' width at first


class ThermalViewer(QWidget):
    """The 3D viewer with readouts (module docstring). Give it a case with
    :meth:`set_case`; its web view is made by :meth:`activate`, the first
    time its tab is shown. :attr:`show_in_3d_view` asks for a case on
    Results › 3D View, :attr:`export_requested` for a picture of the view."""

    show_in_3d_view = Signal(str)
    export_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.case = None
        self.prepared = None
        self.model_view = None  # gui.model_view_widget.ModelViewWidget, made by activate()
        self.pinned: list[str] = []
        self._map_cache: dict = {}  # (id(case), mode, index) -> thermal_map.TemperatureMap
        self._time_cursor = None
        self._following_cursor = False
        self._active = False
        self._redraw_timer = QTimer(self)
        self._redraw_timer.setSingleShot(True)
        self._redraw_timer.setInterval(_REDRAW_MS)
        self._redraw_timer.timeout.connect(self._draw)
        self._play_timer = QTimer(self)
        self._play_timer.setInterval(_PLAY_MS)
        self._play_timer.timeout.connect(self._tick)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        column.addLayout(self._build_time_row())
        column.addWidget(self._build_map_bar())
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(True)
        self.view_host = QWidget()
        host = QVBoxLayout(self.view_host)
        host.setContentsMargins(0, 0, 0, 0)
        self.view_host.setMinimumHeight(_MODEL_HEIGHT_PX)
        self.splitter.addWidget(self.view_host)
        self.readouts = ThermalReadouts()
        self.readouts.pin_toggled.connect(self.toggle_pin)
        self.splitter.addWidget(self.readouts)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes([4 * _READOUTS_WIDTH_PX, _READOUTS_WIDTH_PX])
        column.addWidget(self.splitter, 1)
        shortcut = QShortcut(QKeySequence("Space"), self)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.toggle_play)
        self._set_enabled()

    # -- building ----------------------------------------------------------------------------------------------

    def _build_time_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        colour_label = QLabel("Colour by")
        row.addWidget(colour_label)
        self.colour_combo = ComboBox()
        colour_label.setBuddy(self.colour_combo)
        self.colour_combo.addItems(MODES)
        self.colour_combo.setToolTip("Which temperature colours each element: its hottest, coldest or mean over "
                                     "the run, or at the time of the time bar")
        self.colour_combo.currentTextChanged.connect(lambda _text: self.redraw(now=True))
        row.addWidget(self.colour_combo)
        self.play_button = QPushButton(icon("play"), "Play")
        set_role(self.play_button, variant="secondary")
        self.play_button.setToolTip("Play the case through its run (Space)")
        self.play_button.clicked.connect(self.toggle_play)
        row.addWidget(self.play_button)
        self.time_slider = QSlider(Qt.Orientation.Horizontal)
        self.time_slider.setToolTip("The time shown: the readouts, the labels and, with 'At a time', the colours")
        self.time_slider.setAccessibleName("Time shown")
        self.time_slider.valueChanged.connect(self._on_slider)
        row.addWidget(self.time_slider, 1)
        self.time_label = set_role(QLabel(""), role="mono")
        self.time_label.setToolTip("The elapsed time since the run's start")
        row.addWidget(self.time_label)
        self.readouts_button = QPushButton("Readouts")
        set_role(self.readouts_button, variant="secondary")
        self.readouts_button.setCheckable(True)
        self.readouts_button.setChecked(True)
        self.readouts_button.setToolTip("Show or hide the readouts beside the view")
        self.readouts_button.toggled.connect(lambda on: self.readouts.setVisible(on))
        row.addWidget(self.readouts_button)
        self.view_3d_button = QPushButton("Show on 3D View")
        self.view_3d_button.setToolTip("Colour the spacecraft on Results › 3D View by this case's temperatures, on "
                                       "the same scale, following it as the run plays back")
        self.view_3d_button.clicked.connect(lambda: self.case is not None and self.show_in_3d_view.emit(
            self.case.name))
        row.addWidget(self.view_3d_button)
        return row

    def _build_map_bar(self) -> QWidget:
        """The banded map's controls (decision TM-08): bands, range (auto,
        or fixed with out-of-range bands), palette, element edges, the
        hottest and coldest labels, and exporting the view as a picture.
        They wrap onto a second line rather than widen the page."""
        self.map_bar = QWidget()
        row = FlowLayout(self.map_bar, spacing=SPACE["sm"])
        bands_label = QLabel("Bands")
        row.addWidget(bands_label)
        self.bands_combo = ComboBox()
        bands_label.setBuddy(self.bands_combo)
        self.bands_combo.addItems([str(b) for b in thermal_map.BAND_CHOICES])
        self.bands_combo.setCurrentText(str(thermal_map.DEFAULT_BANDS))
        self.bands_combo.setToolTip("How many equal temperature bands the legend has; each element is painted "
                                    "the flat colour of its band")
        self.bands_combo.currentTextChanged.connect(lambda _text: self._on_scale())
        row.addWidget(self.bands_combo)
        self.auto_range_check = QCheckBox("Auto range")
        self.auto_range_check.setChecked(True)
        self.auto_range_check.setToolTip("The bands span the case's coldest to hottest element over the whole run, "
                                         "so a colour means the same temperature at every time and on Results › 3D "
                                         "View. Clear it to fix the range: colder and hotter elements get their own "
                                         "< and > bands")
        self.auto_range_check.toggled.connect(self._on_auto_range)
        row.addWidget(self.auto_range_check)
        self.range_low = NumberField("degC", minimum=-273.0, maximum=3000.0, decimals=1, step=5.0, value=-20.0)
        self.range_high = NumberField("degC", minimum=-273.0, maximum=3000.0, decimals=1, step=5.0, value=60.0)
        for field_, name in ((self.range_low, "Lowest band limit"), (self.range_high, "Highest band limit")):
            field_.setAccessibleName(name)
            field_.setToolTip(name + " of the fixed range")
            field_.editingFinished.connect(self._on_scale)
            row.addWidget(field_)
        palette_label = QLabel("Palette")
        row.addWidget(palette_label)
        self.palette_combo = ComboBox()
        palette_label.setBuddy(self.palette_combo)
        self.palette_combo.addItems(list(CONTOUR_PALETTES))
        self.palette_combo.setToolTip("Plasma reads in grey and for colour-blind eyes; Rainbow is the classic "
                                      "thermal contour")
        self.palette_combo.currentTextChanged.connect(lambda _text: self._on_scale())
        row.addWidget(self.palette_combo)
        self.edges_check = QCheckBox("Element edges")
        self.edges_check.setChecked(True)
        self.edges_check.setToolTip("Draw the outline of each thermal element")
        self.edges_check.toggled.connect(lambda _on: self.redraw(now=True))
        row.addWidget(self.edges_check)
        self.markers_check = QCheckBox("Hottest and coldest")
        self.markers_check.setChecked(True)
        self.markers_check.setToolTip("Label the elements with the highest and the lowest temperature shown: the "
                                      "hottest and coldest now with 'At a time', else of the quantity shown")
        self.markers_check.toggled.connect(lambda _on: self.redraw(now=True))
        row.addWidget(self.markers_check)
        # Not "Save...": the page has one Save... (UI-44), and a picture of the view is an export of it.
        self.save_map_button = QPushButton("Export picture…")
        set_role(self.save_map_button, variant="secondary")
        self.save_map_button.setToolTip("Save the temperature map shown as a PNG picture")
        self.save_map_button.clicked.connect(self.export_requested)
        row.addWidget(self.save_map_button)
        for field_ in (self.range_low, self.range_high):
            field_.setHidden(True)  # shown with Auto range cleared
        return self.map_bar

    # -- the case ----------------------------------------------------------------------------------------------

    def set_case(self, case, prepared) -> None:
        """Show ``case`` (a ``CaseResult``) of the analysis ``prepared``;
        None shows nothing. The time stays where it was when it can; a
        pinned node stays pinned while the case has it."""
        self.pause()
        same_times = self.case is not None and case is not None and len(case.time_s) == len(self.case.time_s)
        self.case, self.prepared = case, prepared
        self._map_cache = {}
        if case is not None:
            names = set(case.network.names)
            self.pinned = [node for node in self.pinned if node in names]
            self.time_slider.blockSignals(True)
            self.time_slider.setRange(0, len(case.time_s) - 1)
            if not same_times:
                self.time_slider.setValue(0)
            self.time_slider.blockSignals(False)
            self._follow_cursor_time()
        self._set_enabled()
        self.redraw(now=True)

    def _set_enabled(self) -> None:
        on = self.case is not None
        for widget in (self.colour_combo, self.play_button, self.view_3d_button, self.map_bar,
                       self.readouts_button):
            widget.setEnabled(on)
        set_off_reason(self.time_slider, on, "Off: no thermal result. Solve, then the time bar moves through "
                                             "the run.")

    def index(self) -> int:
        """The sample of the case shown at the time bar."""
        if self.case is None:
            return 0
        return min(self.time_slider.value(), len(self.case.time_s) - 1)

    def map_options(self) -> dict:
        """The map's options from its controls (``thermal_map.map_figure``'s
        keywords, without the case's own range)."""
        fixed = None
        if not self.auto_range_check.isChecked():
            low, high = sorted((self.range_low.value(), self.range_high.value()))
            fixed = (low, high if high > low else low + 1.0)
        return {"bands": int(self.bands_combo.currentText()), "fixed_range": fixed,
                "palette": self.palette_combo.currentText(), "edges": self.edges_check.isChecked()}

    def temperature_map(self):
        """The ``thermal_map.TemperatureMap`` shown (None without a case);
        the last few are kept."""
        case = self.case
        if case is None:
            return None
        mode = self.colour_combo.currentText()
        index = self.index() if mode == AT_A_TIME else 0
        key = (id(case), mode, index)
        if key not in self._map_cache:
            if len(self._map_cache) > 8:
                self._map_cache.clear()
            self._map_cache[key] = thermal_map.temperature_map(case, self.prepared, mode, index)
        return self._map_cache[key]

    def field(self):
        """The case's ``thermal_map.CaseField`` (None without a case)."""
        return None if self.case is None else thermal_map.case_field(self.case, self.prepared)

    def snapshot(self):
        """The ``thermal_map.Snapshot`` at the time bar (None without a case)."""
        if self.case is None:
            return None
        return thermal_map.snapshot(self.case, self.index(), self.prepared, self.field())

    def toggle_pin(self, node: str) -> None:
        """Pin ``node``'s label in the view, or unpin it."""
        if node in self.pinned:
            self.pinned.remove(node)
        else:
            self.pinned.append(node)
        self.redraw(now=True)

    def _on_element(self, element: int) -> None:
        made = self.field()
        if made is not None and 0 <= element < len(made.element_node) and made.element_node[element] >= 0:
            self.toggle_pin(made.names[int(made.element_node[element])])

    # -- time ----------------------------------------------------------------------------------------------------

    def set_time_cursor(self, cursor) -> None:
        """Follow and move the app's shared ``gui.time_cursor.TimeCursor``."""
        self._time_cursor = cursor
        cursor.changed.connect(self._on_cursor)

    def _on_slider(self, _value: int) -> None:
        if self.case is None:
            return
        if self.colour_combo.currentText() != AT_A_TIME:
            self.colour_combo.blockSignals(True)
            self.colour_combo.setCurrentText(AT_A_TIME)  # a time chosen: its temperatures
            self.colour_combo.blockSignals(False)
        self._show_time()
        self._move_cursor()
        self.redraw()

    def _show_time(self) -> None:
        """The time bar's label: the elapsed time as a clock and in hours (as
        the map's caption gives it)."""
        if self.case is None:
            self.time_label.setText("")
            return
        seconds = float(self.case.time_s[self.index()])
        self.time_label.setText(f"{clock_text(seconds)} · {seconds / 3600.0:.2f} h")

    def _move_cursor(self) -> None:
        if self._time_cursor is None or self.case is None or self._following_cursor:
            return
        self._following_cursor = True
        try:
            self._time_cursor.set_time(float(self.case.time_s[self.index()]))
        finally:
            self._following_cursor = False

    def _on_cursor(self, time_s) -> None:
        if self._following_cursor or time_s is None or self.case is None or self._play_timer.isActive():
            return
        self._follow_cursor_time(float(time_s))

    def _follow_cursor_time(self, time_s: float | None = None) -> None:
        if time_s is None:
            time_s = None if self._time_cursor is None else self._time_cursor.time_s
        if time_s is None or self.case is None:
            return
        index = thermal_map.index_at(self.case.time_s, time_s)
        if index != self.time_slider.value():
            self._following_cursor = True
            try:
                self.time_slider.setValue(index)
            finally:
                self._following_cursor = False

    def toggle_play(self) -> None:
        """Play the case through its run, or pause."""
        if self._play_timer.isActive():
            self.pause()
            return
        if self.case is None:
            return
        if self.time_slider.value() >= self.time_slider.maximum():
            self.time_slider.setValue(0)
        self.colour_combo.setCurrentText(AT_A_TIME)
        self._play_timer.start()
        self._set_play_text()

    def pause(self) -> None:
        self._play_timer.stop()
        self._set_play_text()

    def is_playing(self) -> bool:
        return self._play_timer.isActive()

    def _set_play_text(self) -> None:
        playing = self._play_timer.isActive()
        self.play_button.setText("Pause" if playing else "Play")
        self.play_button.setIcon(icon("play") if not playing else icon(""))
        self.play_button.setToolTip("Pause (Space)" if playing else "Play the case through its run (Space)")

    def _tick(self) -> None:
        if self.case is None:
            self.pause()
            return
        step = max(1, len(self.case.time_s) // _PLAY_STEPS)
        value = self.time_slider.value() + step
        if value > self.time_slider.maximum():
            self.time_slider.setValue(self.time_slider.maximum())
            self.pause()
            return
        self.time_slider.setValue(value)

    # -- drawing ----------------------------------------------------------------------------------------------

    def _on_auto_range(self, on: bool) -> None:
        for field_ in (self.range_low, self.range_high):
            field_.setHidden(on)
        self._on_scale()

    def _on_scale(self) -> None:
        options = self.map_options()
        scale_settings().set(options["bands"], options["palette"], options["fixed_range"])
        self.redraw(now=True)

    def activate(self) -> None:
        """The tab is shown: make the web view (the first time) and draw."""
        self._active = True
        if self.model_view is None:
            from .model_view_widget import ModelViewWidget

            self.model_view = ModelViewWidget()
            self.model_view.setMinimumHeight(_MODEL_HEIGHT_PX)
            self.model_view.element_picked.connect(self._on_element)
            self.view_host.layout().addWidget(self.model_view, 1)
        self.redraw(now=True)

    def deactivate(self) -> None:
        """The tab is hidden: stop playing; nothing is drawn until shown again."""
        self._active = False
        self.pause()

    def redraw(self, now: bool = False) -> None:
        """Draw again: at once with ``now``, else once the changes that come
        within :data:`_REDRAW_MS` are in."""
        if now:
            self._redraw_timer.stop()
            self._draw()
        elif not self._redraw_timer.isActive():
            self._redraw_timer.start()

    def _draw(self) -> None:
        case = self.case
        at_time = self.colour_combo.currentText() == AT_A_TIME
        self._show_time()
        if case is None:
            self.readouts.show_snapshot(None)
            return
        shot = self.snapshot()
        self.readouts.show_snapshot(shot, self.pinned)
        if not self._active or self.model_view is None:
            return  # drawn when the tab is shown: the web view is made only then
        data = self.temperature_map()
        options = self.map_options()
        if options["fixed_range"] is None:
            options["range_c"] = data.case_range_c
        mode = self.colour_combo.currentText()
        options["annotations"] = thermal_map.map_annotations(
            self.field(), shot, self.markers_check.isChecked(), self.pinned,
            values=None if at_time else data.values_c, mode=mode)
        self.model_view.show_temperature_map(data, **options)
        self.time_label.setToolTip("The elapsed time since the run's start" + (
            "" if at_time else "; the colours show the whole run, the readouts this time"))
