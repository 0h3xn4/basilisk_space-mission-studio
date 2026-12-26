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

"""Results › Libration Orbit: a libration-point orbit in the frame that
turns with its two bodies (follow-up FU-LP, decision LP-18).

Shown while the run on the views has a spacecraft on a libration-point
orbit (its ``<sc>.libration.position_R`` series). It shows:

* the headline figures (the orbit, its period and size in the three-body
  problem, the run's closest and farthest distance from the point) as a
  :class:`ValueSheet`;
* one of four views: **Rotating frame 3D** (the run's path around the
  point, the three-body orbit it started on dashed, the point and the
  nearer body), and the three planes **x-y** (seen from above the bodies'
  orbit), **x-z** and **y-z** (seen along the line through both bodies);
* the time cursor: the spacecraft's place at the cursor (at the end of
  the run without one).

Nothing is added to the run: the page reads the series the run already
has, and the three-body orbit from ``engine.libration`` (cached)."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .theme import INSPECTOR_WIDTH, SERIES_COLORS, SPACE, TOKENS
from .theme import plotly_template as pt
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, EmptyState, connect_while_alive

#: The views of the page, in the order the View box offers them: key, label.
VIEWS = (("3d", "Rotating frame 3D"), ("xy", "x-y (from above)"), ("xz", "x-z (from the side)"),
         ("yz", "y-z (along the bodies' line)"))
_REDRAW_MS = 250  # [ms] a moving time cursor redraws the view this long after it stops (design rule 6)
_NONE = "The libration-orbit view needs a spacecraft on a libration-point orbit in the run."
_SUFFIX = ".libration.position_R"
_AXES = {"x": ("x", 0, "toward the smaller body"), "y": ("y", 1, "along its motion"),
         "z": ("z", 2, "along the bodies' orbit normal")}


def spacecraft_on_libration_orbits(scenario, result) -> list[str]:
    """The spacecraft of ``scenario`` on a libration-point orbit whose run ``result`` has the rotating-frame
    series, in the scenario's order."""
    if scenario is None or result is None:
        return []
    series = getattr(result, "series", {}) or {}
    return [sc.name for sc in scenario.spacecraft
            if getattr(sc.orbit, "type", "") == "libration_point" and f"{sc.name}{_SUFFIX}" in series]


class LibrationTrack:
    """One spacecraft's run in the rotating frame and its three-body orbit (lengths in m)."""

    def __init__(self, scenario, result, name: str):
        from ..engine import libration

        self.name = name
        self.orbit_ic = next(sc.orbit for sc in scenario.spacecraft if sc.name == name)
        series = result.series[f"{name}{_SUFFIX}"]
        self.time_s = np.asarray(series.time_s, dtype=float)
        self.position_m = np.asarray(series.data, dtype=float)[:, :3]
        self.distance_m = np.linalg.norm(self.position_m, axis=1)
        self.notes: list[str] = []
        self.reference_m = None
        self.orbit = None
        try:
            self.orbit = libration.orbit_of(self.orbit_ic)
        except libration.LibrationError as exc:
            self.notes.append(f"No three-body orbit to compare with: {exc}")
        mu = libration.mass_ratio(str(self.orbit_ic.libration_system))
        xl, yl = libration.point_position(mu, str(self.orbit_ic.libration_point))
        unit = libration.MEAN_DISTANCE_M[str(self.orbit_ic.libration_system)]
        # The nearer body, at the primaries' mean distance (the run's frame scales with their real distance).
        larger, smaller = np.array([-mu - xl, -yl, 0.0]), np.array([1.0 - mu - xl, -yl, 0.0])
        self.body_name, self.body_m = (("Earth" if self.orbit_ic.libration_system == "sun_earth" else "Moon"),
                                       smaller * unit)
        if self.orbit_ic.libration_point == "L3":
            self.body_name = "Sun" if self.orbit_ic.libration_system == "sun_earth" else "Earth"
            self.body_m = larger * unit
        if self.orbit is not None:
            states = self.orbit.sample()
            self.reference_m = np.column_stack([states[:, 0] - xl, states[:, 1] - yl, states[:, 2]]) * unit

    def index_at(self, cursor_s: float | None) -> int:
        if cursor_s is None:
            return len(self.time_s) - 1
        return int(np.clip(np.searchsorted(self.time_s, cursor_s), 0, len(self.time_s) - 1))

    def rows(self) -> list[tuple[str, str, str]]:
        """The headline figures as (name, value, unit) rows."""
        from ..engine.libration_series import describe

        rows = [("Orbit", describe(self.orbit_ic), "")]
        if self.orbit is not None:
            unit_s, unit_m = self.orbit.time_unit_s(), self.orbit.length_unit_m()
            which = "In-plane period" if self.orbit_ic.libration_family == "lissajous" else "Period"
            rows += [(which, f"{self.orbit.period * unit_s / 86400.0:.1f}", "d"),
                     ("Size along x", f"{self.orbit.x_amplitude * unit_m / 1e3:,.0f}", "km"),
                     ("Size along y", f"{self.orbit.y_amplitude * unit_m / 1e3:,.0f}", "km"),
                     ("Size along z", f"{self.orbit.z_amplitude * unit_m / 1e3:,.0f}", "km")]
        near, far = int(np.argmin(self.distance_m)), int(np.argmax(self.distance_m))
        rows += [("Closest to the point", f"{self.distance_m[near] / 1e3:,.0f}", "km"),
                 ("When closest", f"T+{self.time_s[near] / 86400.0:.2f}", "d"),
                 ("Farthest from the point", f"{self.distance_m[far] / 1e3:,.0f}", "km"),
                 ("When farthest", f"T+{self.time_s[far] / 86400.0:.2f}", "d")]
        return rows


def _layout(title: str, subtitle: str, **extra) -> dict:
    from .relative_motion_widget import _layout as layout

    return layout(title, subtitle, **extra)


def _marker(name: str, coords, colour: str, symbol: str, three_d: bool) -> dict:
    from .relative_motion_widget import _markers

    return _markers({name: (tuple(coords), colour, symbol)}, three_d)[0]


def view_figure(track: LibrationTrack, view: str, cursor_s: float | None = None, show_body: bool = True) -> dict:
    """The figure of ``view`` (a key of :data:`VIEWS`) for ``track``; lengths in thousands of km."""
    scale, unit = 1e6, "1000 km"
    path = track.position_m / scale
    now = track.index_at(cursor_s)
    now_name = "Spacecraft at the cursor" if cursor_s is not None else "Spacecraft at the end"
    path_colour, ref_colour, point_colour = SERIES_COLORS[0], TOKENS["text.secondary"], TOKENS["text.primary"]
    point = str(track.orbit_ic.libration_point)
    subtitle = (f"{track.name} around {point}, in the frame that turns with the two bodies; dashed: the three-body "
                "orbit it started on")
    three_d = view == "3d"
    axes = ("x", "y", "z") if three_d else tuple(view)
    columns = [_AXES[a][1] for a in axes]
    data = []
    if track.reference_m is not None:
        ref = track.reference_m / scale
        trace = {"type": "scatter3d" if three_d else "scatter", "mode": "lines", "name": "Three-body orbit",
                 "line": {"color": ref_colour, "width": 2, "dash": "dash"}, "hoverinfo": "skip"}
        for axis, column in zip("xyz", columns, strict=False):
            trace[axis] = ref[:, column]
        data.append(trace)
    trace = {"type": "scatter3d" if three_d else ("scattergl" if len(path) > 5000 else "scatter"), "mode": "lines",
             "name": f"{track.name}'s path", "line": {"color": path_colour, "width": 4 if three_d else 2},
             "customdata": track.time_s / 86400.0,
             "hovertemplate": "<br>".join(f"{a} %{{{k}:.4g}} {unit}" for a, k in zip(axes, "xyz", strict=False))
             + "<br>T+%{customdata:.2f} d<extra></extra>"}
    for axis, column in zip("xyz", columns, strict=False):
        trace[axis] = path[:, column]
    data.append(trace)
    data.append(_marker(point, [0.0] * len(columns), point_colour, "diamond", three_d))
    if show_body:
        data.append(_marker(track.body_name, track.body_m[columns] / scale, TOKENS["status.caution"], "circle",
                            three_d))
    data.append(_marker("Start", path[0, columns], path_colour, "circle-open", three_d))
    data.append(_marker(now_name, path[now, columns], path_colour, "circle", three_d))
    labels = {a: f"{a}, {_AXES[a][2]} [{unit}]" for a in "xyz"}
    if three_d:
        scene_axis = pt.scene_axis(TOKENS)
        scene = {"aspectmode": "data", "camera": {"eye": {"x": -1.6, "y": -1.6, "z": 1.0}}}
        for axis in "xyz":
            scene[f"{axis}axis"] = dict(scene_axis, title={"text": labels[axis]})
        return {"data": data, "layout": _layout("Rotating frame", subtitle, scene=scene,
                                                margin={"l": 0, "r": 0, "t": 100, "b": 0})}
    axis = dict(pt.axis(TOKENS), separatethousands=True)
    return {"data": data, "layout": _layout(f"{axes[0]}-{axes[1]} plane", subtitle,
                                            xaxis=dict(axis, title_text=labels[axes[0]]),
                                            yaxis=dict(axis, title_text=labels[axes[1]], scaleanchor="x",
                                                       scaleratio=1))}


class LibrationViewWidget(QWidget):
    """The Libration Orbit tab of Results (module docstring)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._result = None
        self._cursor = None  # a gui.time_cursor.TimeCursor
        self.track: LibrationTrack | None = None
        self.plot = None  # an InsightPlot (a web view), made the first time there is a figure
        self._redraw_timer = QTimer(self)
        self._redraw_timer.setSingleShot(True)
        self._redraw_timer.setInterval(_REDRAW_MS)
        self._redraw_timer.timeout.connect(self._draw)

        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        top = QHBoxLayout()
        top.setSpacing(SPACE["sm"])
        top.addWidget(QLabel("Spacecraft"))
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setAccessibleName("Spacecraft")
        self.spacecraft_combo.setToolTip("The spacecraft on a libration-point orbit whose path is shown")
        top.addWidget(self.spacecraft_combo)
        top.addSpacing(SPACE["md"])
        top.addWidget(QLabel("View"))
        self.view_combo = ComboBox()
        self.view_combo.setAccessibleName("View")
        for key, label in VIEWS:
            self.view_combo.addItem(label, key)
        self.view_combo.setToolTip("x points from the larger body to the smaller one, z along their orbit's "
                                   "angular momentum; the origin is the libration point")
        top.addWidget(self.view_combo)
        top.addStretch(1)
        layout.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(SPACE["lg"])
        side = QVBoxLayout()
        side.setSpacing(SPACE["sm"])
        self.sheet = ValueSheet("Libration-point orbit", empty="Pick a spacecraft.")
        side.addWidget(self.sheet)
        self.notes = NoteList("note", [])
        side.addWidget(self.notes)
        side.addStretch(1)
        side_widget = QWidget()
        side_widget.setLayout(side)
        side_widget.setMinimumWidth(INSPECTOR_WIDTH)  # the inspector's width: every name and value whole
        body.addWidget(side_widget, 0)
        self._plot_layout = QVBoxLayout()
        self._plot_layout.setContentsMargins(0, 0, 0, 0)
        body.addLayout(self._plot_layout, 1)
        self._body = QWidget()
        self._body.setLayout(body)
        layout.addWidget(self._body, 1)
        self.empty_state = EmptyState("No libration-point orbit", _NONE)
        layout.addWidget(self.empty_state, 1)
        self.spacecraft_combo.currentTextChanged.connect(lambda _name: self._compute())
        self.view_combo.currentIndexChanged.connect(lambda _i: self._draw())
        self._set_shown(False)

    # -- the run -----------------------------------------------------------------------

    @staticmethod
    def has_orbit(scenario, result) -> bool:
        """The run has a spacecraft on a libration-point orbit to show."""
        return bool(spacecraft_on_libration_orbits(scenario, result))

    def set_run(self, scenario, result) -> None:
        """The run shown (``result`` None: nothing to show)."""
        self._scenario, self._result = scenario, result
        names = spacecraft_on_libration_orbits(scenario, result)
        self.spacecraft_combo.blockSignals(True)
        self.spacecraft_combo.clear()
        self.spacecraft_combo.addItems(names)
        self.spacecraft_combo.blockSignals(False)
        self._compute()

    def set_time_cursor(self, cursor) -> None:
        self._cursor = cursor
        connect_while_alive(cursor.changed, self._on_cursor_changed)

    def current_view(self) -> str:
        return str(self.view_combo.currentData())

    def set_view(self, key: str) -> None:
        index = self.view_combo.findData(key)
        if index >= 0:
            self.view_combo.setCurrentIndex(index)

    def _on_cursor_changed(self, _time_s) -> None:
        if self.track is not None and self.isVisible():
            self._redraw_timer.start()

    def showEvent(self, event) -> None:  # the cursor moved while the tab was hidden
        super().showEvent(event)
        if self.track is not None and self.plot is not None:
            self._redraw_timer.start()

    # -- showing -----------------------------------------------------------------------

    def _set_shown(self, shown: bool) -> None:
        self._body.setVisible(shown)
        self.empty_state.setVisible(not shown)
        for widget in (self.spacecraft_combo, self.view_combo):
            widget.setEnabled(shown)

    def _compute(self) -> None:
        name = self.spacecraft_combo.currentText()
        self.track = LibrationTrack(self._scenario, self._result, name) if name and self._result is not None \
            else None
        self._set_shown(self.track is not None)
        self.notes.set_notes(self.track.notes if self.track is not None else [])
        self.sheet.set_rows(self.track.rows() if self.track is not None else [])
        self._draw()

    def _draw(self) -> None:
        self._redraw_timer.stop()
        if self.track is None:
            if self.plot is not None:
                self.plot.clear()
            return
        if self.plot is None:
            from .monte_carlo_insight import InsightPlot

            self.plot = InsightPlot(_NONE)
            self._plot_layout.addWidget(self.plot, 1)
        track, view = self.track, self.current_view()
        cursor_s = self._cursor.time_s if self._cursor is not None else None
        # The nearer body is shown only when it is within a few orbit sizes (Sun-Earth L3: an AU away).
        size = float(np.max(track.distance_m)) if len(track.distance_m) else 0.0
        show_body = float(np.linalg.norm(track.body_m)) <= 20.0 * max(size, 1.0)
        self.plot.show_figure(lambda: view_figure(track, view, cursor_s, show_body))

    def wait(self) -> None:
        """Until the plot page is written (tests, closing)."""
        if self.plot is not None:
            self.plot.wait()
