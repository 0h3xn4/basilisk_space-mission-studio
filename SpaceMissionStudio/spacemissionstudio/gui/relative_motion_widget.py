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
"""Results › Relative Motion: one spacecraft seen from another (I42-13).

Shown while the run on the views has two or more spacecraft. Pick a
chief and a deputy; the page works out the deputy's position and
velocity in the chief's Hill frame from the run's own states
(``engine.relative_motion``; no setting in the scenario, nothing added
to the run, decision PX-1) and shows:

* the headline figures (closest approach and when, greatest range, the
  span of the relative orbit on each axis, the keep-out sphere's entries
  and the time inside it) as a :class:`ValueSheet`;
* one of four views: **Chief-centred 3D** (the deputy's path around the
  chief, the keep-out sphere, a grid on each axis), **V-bar / R-bar**
  (the orbit plane, as proximity-operations plots draw it: along-track to
  the right, radial up), **V-bar / H-bar** (seen from above) and **Range**
  over time;
* the keep-out sphere's radius, a view setting kept with the app's
  settings, never in the scenario (decision PX-3);
* the approach ellipsoid and the approach corridor (decision PX-9), view
  settings too, each switched on in the side column: the sheet counts the
  entries into the ellipsoid and the times the deputy is inside the
  keep-out sphere but outside the corridor, and the views draw both;
* the rendezvous plan (decision PX-10): a two-impulse transfer from the
  deputy's state at the time cursor (the run's start without one) to a
  point near the chief, its two burns on the sheet and its arc dashed in
  the views; it plans, nothing goes into the scenario or the run;
* the time cursor: the deputy's place at the cursor (at the end of the
  run without one).

Save CSV... writes the pair's relative states with the run's provenance
beside the file, in a worker (design rule 6)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QSettings, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import (QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from .. import output_provenance
from ..engine import relative_motion as rm
from . import export_log
from .feedback import report
from .theme import INSPECTOR_WIDTH, SERIES_COLORS, SPACE, TOKENS
from .theme import plotly_template as pt
from .value_sheet import NoteList, ValueSheet
from .widgets import ComboBox, EmptyState, NumberField, ScrollBody, connect_while_alive

#: The views of the page, in the order the View box offers them: key, label.
VIEWS = (("3d", "Chief-centred 3D"), ("vbar_rbar", "V-bar / R-bar"), ("vbar_hbar", "V-bar / H-bar"),
         ("range", "Range"))
_SETTINGS_GROUP = "relative_motion"
_REDRAW_MS = 250  # [ms] a moving time cursor redraws the view this long after it stops (design rule 6)
_KM_FROM_M = 10_000.0  # [m] from this greatest range on, lengths show in km
_SPHERE_STEPS = 24  # [-] the keep-out sphere's mesh, per angle
_NO_PAIR = "Relative motion needs two spacecraft in the run."
_CONE_STEPS = 24  # [-] the approach corridor's mesh around its axis
_DEFAULT_TRANSFER_MIN = 45.0  # [min] a new plan's transfer time
_DEFAULT_TARGET_ALONG_M = -100.0  # [m] a new plan's target: 100 m behind the chief on V-bar
_AXIS_INDEX = {"radial": 0, "along": 1, "cross": 2}


def zones_figure_parts(scale: float, ellipsoid: rm.ApproachEllipsoid | None, corridor: rm.ApproachCorridor | None,
                       reach_m: float, view: str) -> tuple[list[dict], list[dict]]:
    """``(traces, shapes)`` that draw the approach ellipsoid and corridor in
    ``view`` (3D: surfaces; a plane view: an ellipse and the cone's two
    edges where its axis lies in the plane), lengths divided by ``scale``.
    ``reach_m`` [m] is how far the corridor's edges are drawn."""
    zone_colour, traces, shapes = TOKENS["text.secondary"], [], []
    if view == "range":
        return traces, shapes
    if ellipsoid is not None:
        a_r, a_v, a_h = (axis / scale for axis in ellipsoid.semi_axes)
        if view == "3d":
            u, v = np.meshgrid(np.linspace(0, 2 * math.pi, _SPHERE_STEPS), np.linspace(0, math.pi, _SPHERE_STEPS))
            traces.append({"type": "surface", "x": (a_v * np.cos(u) * np.sin(v)).tolist(),
                           "y": (a_h * np.sin(u) * np.sin(v)).tolist(), "z": (a_r * np.cos(v)).tolist(),
                           "opacity": 0.12, "showscale": False, "name": "Approach ellipsoid", "showlegend": True,
                           "colorscale": [[0, zone_colour], [1, zone_colour]], "hoverinfo": "skip"})
        else:
            vertical = a_r if view == "vbar_rbar" else a_h
            shapes.append({"type": "circle", "xref": "x", "yref": "y", "x0": -a_v, "x1": a_v, "y0": -vertical,
                           "y1": vertical, "line": {"color": zone_colour, "dash": "dot", "width": 1.5},
                           "layer": "below", "name": "Approach ellipsoid"})
    if corridor is not None:
        unit = corridor.unit
        half = math.radians(corridor.half_angle_deg)
        reach = reach_m / scale
        if view == "3d":
            # a cone about the axis: (x, y, z) in Hill order -> the scene's (V-bar, H-bar, R-bar)
            other = np.array([0.0, 0.0, 1.0])
            side = np.cross(unit, other)
            side /= np.linalg.norm(side)
            up = np.cross(unit, side)
            ring = np.linspace(0, 2 * math.pi, _CONE_STEPS)
            length = np.linspace(0, reach, 2)
            rr, ll = np.meshgrid(ring, length)
            points = (ll[..., None] * (math.cos(half) * unit + math.sin(half) * (np.cos(rr)[..., None] * side
                                                                                + np.sin(rr)[..., None] * up)))
            traces.append({"type": "surface", "x": points[..., 1].tolist(), "y": points[..., 2].tolist(),
                           "z": points[..., 0].tolist(), "opacity": 0.15, "showscale": False,
                           "name": "Approach corridor", "showlegend": True,
                           "colorscale": [[0, TOKENS["status.normal"]], [1, TOKENS["status.normal"]]],
                           "hoverinfo": "skip"})
        else:
            vertical_axis = 0 if view == "vbar_rbar" else 2
            if unit[vertical_axis] == 0.0 and unit[1] == 0.0:  # the axis points out of this plane
                return traces, shapes
            direction = np.array([unit[1], unit[vertical_axis]])
            for sign in (-1.0, 1.0):
                c, s_ = math.cos(sign * half), math.sin(sign * half)
                edge = reach * np.array([c * direction[0] - s_ * direction[1], s_ * direction[0] + c * direction[1]])
                shapes.append({"type": "line", "xref": "x", "yref": "y", "x0": 0.0, "y0": 0.0, "x1": float(edge[0]),
                               "y1": float(edge[1]), "line": {"color": TOKENS["status.normal"], "width": 1.5},
                               "layer": "below", "name": "Approach corridor"})
    return traces, shapes


def plan_trace(plan: rm.TransferPlan, scale: float, view: str, unit: str) -> list[dict]:
    """The planned arc (dashed) and its target, in ``view``."""
    rho = plan.position_H / scale
    target = plan.target_H / scale
    colour = SERIES_COLORS[1]
    if view == "range":
        hours = plan.time_s / 3600.0
        return [{"type": "scatter", "x": hours, "y": np.linalg.norm(rho, axis=1), "mode": "lines",
                 "name": "Planned transfer", "line": {"color": colour, "width": 2, "dash": "dash"},
                 "hovertemplate": f"Planned: %{{y:.6g}} {unit} at T+%{{x:.4f}} h<extra></extra>"}]
    if view == "3d":
        return [{"type": "scatter3d", "x": rho[:, 1], "y": rho[:, 2], "z": rho[:, 0], "mode": "lines",
                 "name": "Planned transfer", "line": {"color": colour, "width": 4, "dash": "dash"},
                 "hoverinfo": "skip"},
                {"type": "scatter3d", "x": [target[1]], "y": [target[2]], "z": [target[0]], "mode": "markers",
                 "name": "Plan target", "marker": {"size": 5, "color": colour, "symbol": "cross"}}]
    vertical = 0 if view == "vbar_rbar" else 2
    return [{"type": "scatter", "x": rho[:, 1], "y": rho[:, vertical], "mode": "lines", "name": "Planned transfer",
             "line": {"color": colour, "width": 2, "dash": "dash"}, "hoverinfo": "skip"},
            {"type": "scatter", "x": [target[1]], "y": [target[vertical]], "mode": "markers", "name": "Plan target",
             "marker": {"size": 10, "color": colour, "symbol": "x"}}]


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def _stored_bool(settings: QSettings, key: str, default: bool) -> bool:
    value = settings.value(f"{_SETTINGS_GROUP}/{key}", default)
    return value if isinstance(value, bool) else str(value).lower() == "true"


def _stored_float(settings: QSettings, key: str, default: float) -> float:
    try:
        value = float(settings.value(f"{_SETTINGS_GROUP}/{key}", default))
    except (TypeError, ValueError):
        return default
    return value if math.isfinite(value) else default


def default_pair(scenario, names: list[str]) -> tuple[str, str] | None:
    """The pair the page starts with: a formation follower and its chief
    when the scenario has one (phasing keeping or ROE formation), else the
    first two spacecraft. None with fewer than two."""
    if len(names) < 2:
        return None
    for sc in getattr(scenario, "spacecraft", None) or []:
        for config in (getattr(sc, "roe_formation", None), getattr(sc, "phasing_keeping", None)):
            chief = getattr(config, "chief_spacecraft", None) if config is not None else None
            if chief in names and sc.name in names and chief != sc.name:
                return chief, sc.name
    return names[0], names[1]


def length_scale(motion: rm.RelativeMotion) -> tuple[float, str]:
    """(metres per unit shown, unit): km from a greatest range of 10 km on, else m."""
    return (1000.0, "km") if float(motion.range_m.max()) >= _KM_FROM_M else (1.0, "m")


# -- the figures (Plotly's JSON form; built on the GUI thread, written in InsightPlot's worker) ------------------


def _layout(title: str, subtitle: str, **extra) -> dict:
    from .results_widget import _template_layout

    import plotly.graph_objects as go

    from .background_threads import wait_for_pandas

    layout = dict(_template_layout(), title=pt.title(TOKENS, title, subtitle), showlegend=True,
                  legend={"orientation": "h", "x": 0, "y": 1.0, "yanchor": "bottom",
                          "font": {"color": TOKENS["text.secondary"]}},
                  margin={"l": 70, "r": 30, "t": 100, "b": 60})
    layout.update(extra)
    wait_for_pandas()  # plotly reads pandas; a worker may be importing it (SRelD K-44)
    return go.Layout(**layout).to_plotly_json()  # "title_text" and the like become plotly's own keys


def _markers(points: dict[str, tuple], three_d: bool) -> list[dict]:
    """Chief, start and now markers: ``{name: (coords, colour, symbol)}``."""
    traces = []
    for name, (coords, colour, symbol) in points.items():
        trace = {"type": "scatter3d" if three_d else "scatter", "mode": "markers", "name": name,
                 "marker": {"size": 6 if three_d else 10, "color": colour, "symbol": symbol,
                            "line": {"color": TOKENS["bg.surface"], "width": 1}},
                 "hovertemplate": f"{name}<extra></extra>"}
        for axis, value in zip("xyz" if three_d else "xy", coords, strict=False):
            trace[axis] = [value]
        traces.append(trace)
    return traces


def _cursor_index(motion: rm.RelativeMotion, cursor_s: float | None) -> int:
    if cursor_s is None:
        return len(motion.time_s) - 1
    return int(np.clip(np.searchsorted(motion.time_s, cursor_s), 0, len(motion.time_s) - 1))


def view_figure(motion: rm.RelativeMotion, view: str, keep_out_m: float, cursor_s: float | None = None,
                ellipsoid: rm.ApproachEllipsoid | None = None, corridor: rm.ApproachCorridor | None = None,
                plan: rm.TransferPlan | None = None) -> dict:
    """The figure of ``view`` (a key of :data:`VIEWS`) for ``motion``, with
    the approach zones and the planned transfer when given."""
    figure = _view_figure(motion, view, keep_out_m, cursor_s)
    if ellipsoid is None and corridor is None and plan is None:
        return figure
    scale, unit = length_scale(motion)
    reach = max((keep_out_m, *(ellipsoid.semi_axes if ellipsoid is not None else ()))) * 1.5
    traces, shapes = zones_figure_parts(scale, ellipsoid, corridor, reach, view)
    if plan is not None:
        traces += plan_trace(plan, scale, view, unit)
    figure["data"] = [*figure["data"], *traces]
    if shapes:
        figure["layout"]["shapes"] = [*figure["layout"].get("shapes", []), *shapes]
    return figure


def _view_figure(motion: rm.RelativeMotion, view: str, keep_out_m: float, cursor_s: float | None) -> dict:
    scale, unit = length_scale(motion)
    rho = motion.position_H / scale
    radial, along, cross = rho[:, 0], rho[:, 1], rho[:, 2]
    now = _cursor_index(motion, cursor_s)
    now_name = "Deputy at the cursor" if cursor_s is not None else "Deputy at the end"
    keep = keep_out_m / scale
    path_colour, now_colour, chief_colour = SERIES_COLORS[0], SERIES_COLORS[0], TOKENS["text.primary"]
    keep_colour = TOKENS["status.caution"]
    subtitle = f"{motion.deputy} seen from {motion.chief}, in {motion.chief}'s Hill frame (R-bar up, away from the body)"
    if view == "range":
        hours = motion.time_s / 3600.0
        t_min, r_min = motion.closest_approach()
        data = [{"type": "scattergl" if len(hours) > 5000 else "scatter", "x": hours, "y": motion.range_m / scale,
                 "mode": "lines", "name": "Range", "line": {"color": path_colour, "width": 2},
                 "hovertemplate": f"T+%{{x:.4f}} h: %{{y:.6g}} {unit}<extra></extra>"},
                {"type": "scatter", "x": [t_min / 3600.0], "y": [r_min / scale], "mode": "markers",
                 "name": "Closest approach", "marker": {"size": 9, "color": chief_colour, "symbol": "diamond"},
                 "hovertemplate": f"Closest approach: %{{y:.6g}} {unit} at T+%{{x:.4f}} h<extra></extra>"}]
        axis = dict(pt.axis(TOKENS), separatethousands=True)
        shapes = [{"type": "line", "xref": "paper", "x0": 0, "x1": 1, "y0": keep, "y1": keep,
                   "line": {"color": keep_colour, "dash": "dash", "width": 1.5}}]
        if cursor_s is not None:
            shapes.append({"type": "line", "yref": "paper", "y0": 0, "y1": 1, "x0": cursor_s / 3600.0,
                           "x1": cursor_s / 3600.0, "line": {"color": TOKENS["text.secondary"], "width": 1}})
        annotations = [{"xref": "paper", "x": 0, "y": keep, "xanchor": "left", "yanchor": "bottom",
                        "text": "Keep-out radius", "showarrow": False,
                        "font": {"color": TOKENS["text.secondary"]}}]
        return {"data": data, "layout": _layout("Range", subtitle, xaxis=dict(axis, title_text="Time since epoch [h]"),
                                                yaxis=dict(axis, title_text=f"Range [{unit}]", rangemode="tozero"),
                                                shapes=shapes, annotations=annotations)}
    if view == "3d":
        u, v = np.meshgrid(np.linspace(0, 2 * math.pi, _SPHERE_STEPS), np.linspace(0, math.pi, _SPHERE_STEPS))
        # Nested lists: the page's typed-array form of a numpy array is for 1-D data only.
        sphere = {"type": "surface", "x": (keep * np.cos(u) * np.sin(v)).tolist(),
                  "y": (keep * np.sin(u) * np.sin(v)).tolist(), "z": (keep * np.cos(v)).tolist(), "opacity": 0.3, "showscale": False, "name": "Keep-out sphere",
                  "showlegend": True, "colorscale": [[0, keep_colour], [1, keep_colour]], "hoverinfo": "skip"}
        path = {"type": "scatter3d", "x": along, "y": cross, "z": radial, "mode": "lines", "name": "Deputy's path",
                "line": {"color": path_colour, "width": 4},
                "hovertemplate": (f"V-bar %{{x:.6g}} {unit}<br>H-bar %{{y:.6g}} {unit}<br>"
                                  f"R-bar %{{z:.6g}} {unit}<extra></extra>")}
        markers = _markers({motion.chief: ((0.0, 0.0, 0.0), chief_colour, "diamond"),
                            "Deputy at the start": ((along[0], cross[0], radial[0]), path_colour, "circle-open"),
                            now_name: ((along[now], cross[now], radial[now]), now_colour, "circle")}, True)
        scene_axis = pt.scene_axis(TOKENS)
        scene = {"aspectmode": "data",
                 "xaxis": dict(scene_axis, title={"text": f"V-bar, along-track [{unit}]"}),
                 "yaxis": dict(scene_axis, title={"text": f"H-bar, cross-track [{unit}]"}),
                 "zaxis": dict(scene_axis, title={"text": f"R-bar, radial [{unit}]"}),
                 "camera": {"eye": {"x": -0.9, "y": -3.0, "z": 1.2}}}
        return {"data": [sphere, path, *markers],
                "layout": _layout("Chief-centred view", subtitle, scene=scene,
                                  margin={"l": 0, "r": 0, "t": 100, "b": 0})}
    vertical, label = (radial, "R-bar, radial (up: away from the body)") if view == "vbar_rbar" else \
        (cross, "H-bar, cross-track")
    letter = "R" if view == "vbar_rbar" else "H"
    path = {"type": "scattergl" if len(along) > 5000 else "scatter", "x": along, "y": vertical, "mode": "lines",
            "name": "Deputy's path", "line": {"color": path_colour, "width": 2},
            "hovertemplate": f"V-bar %{{x:.6g}} {unit}<br>{letter}-bar %{{y:.6g}} {unit}<extra></extra>"}
    markers = _markers({motion.chief: ((0.0, 0.0), chief_colour, "diamond"),
                        "Deputy at the start": ((along[0], vertical[0]), path_colour, "circle-open"),
                        now_name: ((along[now], vertical[now]), now_colour, "circle")}, False)
    axis = dict(pt.axis(TOKENS), separatethousands=True)
    shapes = [{"type": "circle", "xref": "x", "yref": "y", "x0": -keep, "x1": keep, "y0": -keep, "y1": keep,
               "line": {"color": keep_colour, "dash": "dash", "width": 1.5}, "layer": "below"}]
    title = "V-bar / R-bar (orbit plane)" if view == "vbar_rbar" else "V-bar / H-bar (from above)"
    return {"data": [path, *markers],
            "layout": _layout(title, subtitle + "; dashed circle: keep-out sphere", shapes=shapes,
                              xaxis=dict(axis, title_text=f"V-bar, along-track [{unit}]"),
                              yaxis=dict(axis, title_text=f"{label} [{unit}]", scaleanchor="x", scaleratio=1))}


def summary_rows(motion: rm.RelativeMotion, keep_out_m: float, epoch_utc: str | None,
                 ellipsoid: rm.ApproachEllipsoid | None = None, corridor: rm.ApproachCorridor | None = None,
                 plan: rm.TransferPlan | None = None) -> list[tuple[str, str, str]]:
    """The headline figures as ``(name, value, unit)`` text rows, then the
    planned transfer's burns (radial, along-track, cross-track) when given."""
    scale, unit = length_scale(motion)
    rows = []
    for name, value, si_unit in motion.summary(keep_out_m, ellipsoid, corridor):
        if si_unit == "m":
            rows.append((name, f"{value / scale:.6g}" if unit == "km" else f"{value:.1f}", unit))
        elif name == "Closest approach at":
            rows.append((name, _utc(value, epoch_utc), "UTC" if epoch_utc else "s"))
        elif si_unit == "s":
            rows.append((name, f"{value:.0f}", "s"))
        else:
            rows.append((name, f"{value:.0f}", "-"))
    if plan is not None:
        rows += [("Plan starts at", _utc(plan.start_s, epoch_utc), "UTC" if epoch_utc else "s"),
                 ("First burn", f"{np.linalg.norm(plan.first_burn_H):.4f}", "m/s"),
                 ("First burn (R, V, H)", _vector(plan.first_burn_H), "m/s"),
                 ("Second burn", f"{np.linalg.norm(plan.second_burn_H):.4f}", "m/s"),
                 ("Second burn (R, V, H)", _vector(plan.second_burn_H), "m/s"),
                 ("Plan delta-V", f"{plan.total_delta_v:.4f}", "m/s")]
    return rows


def _vector(values) -> str:
    return ", ".join(f"{round(float(v), 4) + 0.0:.4f}" for v in values)  # never "-0.0000"


def _utc(time_s: float, epoch_utc: str | None) -> str:
    if not epoch_utc:
        return f"{time_s:.0f}"
    from ..engine import time_system
    from ..engine.events import utc_text

    try:
        return utc_text(time_system.elapsed_to_utc(epoch_utc, [time_s])[0], "seconds").replace(" ", "T") + "Z"
    except ValueError:
        return f"T+{time_s:.0f} s"


class _Relay(QObject):
    done = Signal(object)  # (path, error text or "")


def _write(relay: _Relay, motion: rm.RelativeMotion, path: Path, comments: list[str], record: dict | None) -> None:
    """The CSV and its provenance, in a worker; reports through ``relay``."""
    try:
        motion.write_csv(path, comments)
        if record is not None:
            output_provenance.write_sidecar(path, record)
    except OSError as exc:
        relay.done.emit((str(path), str(exc)))
        return
    relay.done.emit((str(path), ""))


class RelativeMotionWidget(QWidget):
    """The Relative Motion tab of Results (module docstring)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._result = None
        self._epoch_utc: str | None = None
        self._cursor = None  # a gui.time_cursor.TimeCursor
        self.motion: rm.RelativeMotion | None = None
        self._error = ""  # why the pair can't be compared
        self.plot = None  # an InsightPlot (a web view), made the first time there is a figure
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._relay = _Relay()
        self._relay.done.connect(self._on_written)  # queued: emitted in the worker
        self._redraw_timer = QTimer(self)
        self._redraw_timer.setSingleShot(True)
        self._redraw_timer.setInterval(_REDRAW_MS)
        self._redraw_timer.timeout.connect(self._draw)

        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        top = QHBoxLayout()
        top.setSpacing(SPACE["sm"])
        top.addWidget(QLabel("Chief"))
        self.chief_combo = ComboBox()
        self.chief_combo.setAccessibleName("Chief")
        self.chief_combo.setToolTip("The spacecraft the frame turns with: its Hill frame is the reference")
        top.addWidget(self.chief_combo)
        top.addWidget(QLabel("Deputy"))
        self.deputy_combo = ComboBox()
        self.deputy_combo.setAccessibleName("Deputy")
        self.deputy_combo.setToolTip("The spacecraft whose motion is shown")
        top.addWidget(self.deputy_combo)
        self.swap_button = QPushButton("Swap")
        self.swap_button.setToolTip("Make the deputy the chief and the chief the deputy")
        self.swap_button.clicked.connect(self.swap)
        top.addWidget(self.swap_button)
        top.addSpacing(SPACE["md"])
        top.addWidget(QLabel("View"))
        self.view_combo = ComboBox()
        self.view_combo.setAccessibleName("View")
        for key, label in VIEWS:
            self.view_combo.addItem(label, key)
        top.addWidget(self.view_combo)
        top.addWidget(QLabel("Keep-out radius"))
        self.keep_out_field = NumberField("m", minimum=0.1, maximum=1e9, decimals=1, step=10.0,
                                          value=self._stored_keep_out())
        self.keep_out_field.setAccessibleName("Keep-out radius")
        self.keep_out_field.setToolTip("The sphere around the chief the deputy should stay out of. A view setting: "
                                       "kept with the app's settings, not in the scenario")
        top.addWidget(self.keep_out_field)
        top.addStretch(1)
        self.save_button = QPushButton("Save CSV...")
        self.save_button.setToolTip("Write the pair's relative position, velocity, range and range rate to a CSV "
                                    "file, with the run's provenance beside it")
        self.save_button.clicked.connect(self._on_save)
        top.addWidget(self.save_button)
        layout.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(SPACE["lg"])
        side = QVBoxLayout()
        side.setSpacing(SPACE["sm"])
        self.sheet = ValueSheet("Deputy seen from the chief", empty="Pick two different spacecraft.")
        side.addWidget(self.sheet)
        self.notes = NoteList("note", [])
        side.addWidget(self.notes)
        self._build_zones(side)
        self._build_plan(side)
        side.addStretch(1)
        side_widget = QWidget()
        side_widget.setLayout(side)
        side_widget.setMinimumWidth(INSPECTOR_WIDTH)  # the inspector's width: every name and value whole
        self.side_scroll = ScrollBody(side_widget)  # the zones and the plan scroll on a short screen
        body.addWidget(self.side_scroll, 0)
        self._plot_layout = QVBoxLayout()
        self._plot_layout.setContentsMargins(0, 0, 0, 0)
        body.addLayout(self._plot_layout, 1)
        self._body = QWidget()
        self._body.setLayout(body)
        layout.addWidget(self._body, 1)
        self.empty_state = EmptyState("No relative motion", _NO_PAIR)
        layout.addWidget(self.empty_state, 1)
        self.chief_combo.currentTextChanged.connect(self._on_chief_changed)
        self.deputy_combo.currentTextChanged.connect(self._on_pair_changed)
        self.view_combo.currentIndexChanged.connect(lambda _i: self._draw())
        self.keep_out_field.valueChanged.connect(self._on_keep_out_changed)
        self._set_shown(False)

    def _build_zones(self, side: QVBoxLayout) -> None:
        """The approach ellipsoid and corridor groups (decision PX-9)."""
        stored = _settings()
        self.ellipsoid_group = QGroupBox("Approach ellipsoid")
        self.ellipsoid_group.setCheckable(True)
        self.ellipsoid_group.setChecked(_stored_bool(stored, "ellipsoid_on", False))
        self.ellipsoid_group.setToolTip("A wider zone about the chief with its own size on each axis; the sheet "
                                        "counts its entries. A view setting, kept with the app's settings")
        form = QFormLayout(self.ellipsoid_group)
        self.ellipsoid_fields: dict[str, NumberField] = {}
        for (key, label), default in zip((("radial", "Radial"), ("along", "Along-track"), ("cross", "Cross-track")),
                                         rm.DEFAULT_ELLIPSOID_M, strict=True):
            field = NumberField("m", minimum=0.1, maximum=1e9, decimals=1, step=100.0,
                                value=_stored_float(stored, f"ellipsoid_{key}_m", default))
            field.setAccessibleName(f"Approach ellipsoid, {label.lower()} semi-axis")
            field.setToolTip(f"The ellipsoid's semi-axis along the chief's {label.lower()} axis")
            field.valueChanged.connect(self._on_zones_changed)
            form.addRow(label, field)
            self.ellipsoid_fields[key] = field
        self.ellipsoid_group.toggled.connect(self._on_zones_changed)
        side.addWidget(self.ellipsoid_group)

        self.corridor_group = QGroupBox("Approach corridor")
        self.corridor_group.setCheckable(True)
        self.corridor_group.setChecked(_stored_bool(stored, "corridor_on", False))
        self.corridor_group.setToolTip("A cone about one axis of the chief that the deputy should stay in while "
                                       "inside the keep-out sphere; the sheet counts the times it doesn't")
        form = QFormLayout(self.corridor_group)
        self.corridor_axis_combo = ComboBox()
        self.corridor_axis_combo.setAccessibleName("Approach corridor axis")
        for key, (_unit, label) in rm.CORRIDOR_AXES.items():
            self.corridor_axis_combo.addItem(label, key)
        index = self.corridor_axis_combo.findData(str(stored.value(f"{_SETTINGS_GROUP}/corridor_axis", "-vbar")))
        self.corridor_axis_combo.setCurrentIndex(max(index, 0))
        self.corridor_axis_combo.currentIndexChanged.connect(self._on_zones_changed)
        form.addRow("Axis", self.corridor_axis_combo)
        self.corridor_angle_field = NumberField("deg", minimum=0.5, maximum=89.0, decimals=1, step=1.0,
                                                value=_stored_float(stored, "corridor_half_angle_deg",
                                                                    rm.DEFAULT_CORRIDOR_HALF_ANGLE_DEG))
        self.corridor_angle_field.setAccessibleName("Approach corridor half-angle")
        self.corridor_angle_field.setToolTip("The cone's half-angle about its axis")
        self.corridor_angle_field.valueChanged.connect(self._on_zones_changed)
        form.addRow("Half-angle", self.corridor_angle_field)
        self.corridor_group.toggled.connect(self._on_zones_changed)
        side.addWidget(self.corridor_group)

    def _build_plan(self, side: QVBoxLayout) -> None:
        """The rendezvous planner group (decision PX-10)."""
        stored = _settings()
        self.plan_group = QGroupBox("Rendezvous plan")
        self.plan_group.setCheckable(True)
        self.plan_group.setChecked(_stored_bool(stored, "plan_on", False))
        self.plan_group.setToolTip("Two burns that take the deputy from its state at the time cursor (the run's "
                                   "start without one) to a point near the chief and stop it there "
                                   "(Clohessy-Wiltshire). It plans only: nothing goes into the scenario")
        form = QFormLayout(self.plan_group)
        self.plan_transfer_field = NumberField("min", minimum=0.1, maximum=1e6, decimals=1, step=5.0,
                                               value=_stored_float(stored, "plan_transfer_min", _DEFAULT_TRANSFER_MIN))
        self.plan_transfer_field.setAccessibleName("Transfer time")
        self.plan_transfer_field.setToolTip("From the first burn to the second")
        form.addRow("Transfer time", self.plan_transfer_field)
        self.plan_target_fields: dict[str, NumberField] = {}
        for key, label, default, tip in (
                ("along", "Target along-track", _DEFAULT_TARGET_ALONG_M,
                 "Where the deputy stops, along-track from the chief (negative: behind)"),
                ("radial", "Target radial", 0.0, "Where the deputy stops, radially from the chief (positive: above)"),
                ("cross", "Target cross-track", 0.0, "Where the deputy stops, across the chief's orbit plane")):
            field = NumberField("m", minimum=-1e9, maximum=1e9, decimals=1, step=10.0,
                                value=_stored_float(stored, f"plan_target_{key}_m", default))
            field.setAccessibleName(label)
            field.setToolTip(tip)
            form.addRow(label, field)
            self.plan_target_fields[key] = field
        for field in (self.plan_transfer_field, *self.plan_target_fields.values()):
            field.valueChanged.connect(self._on_plan_changed)
        self.plan_group.toggled.connect(self._on_plan_changed)
        side.addWidget(self.plan_group)

    # -- the run -----------------------------------------------------------------------

    @staticmethod
    def has_pair(result) -> bool:
        """The run has two spacecraft whose states can be compared."""
        return len(rm.spacecraft_with_states(result)) >= 2

    def set_run(self, scenario, result, epoch_utc: str | None = None) -> None:
        """The run shown (``result`` None: nothing to show)."""
        self._scenario, self._result, self._epoch_utc = scenario, result, epoch_utc
        names = rm.spacecraft_with_states(result)
        if scenario is not None:  # the scenario's order, its names only (never a station or a body)
            listed = [sc.name for sc in scenario.spacecraft]
            names = [name for name in listed if name in names] + [name for name in names if name not in listed]
        pair = default_pair(scenario, names)
        for combo in (self.chief_combo, self.deputy_combo):
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(names)
            combo.blockSignals(False)
        if pair is not None:
            self.chief_combo.blockSignals(True)
            self.chief_combo.setCurrentText(pair[0])
            self.chief_combo.blockSignals(False)
            self.deputy_combo.blockSignals(True)
            self.deputy_combo.setCurrentText(pair[1])
            self.deputy_combo.blockSignals(False)
        self._compute()

    def set_time_cursor(self, cursor) -> None:
        self._cursor = cursor
        connect_while_alive(cursor.changed, self._on_cursor_changed)

    def swap(self) -> None:
        chief, deputy = self.chief_combo.currentText(), self.deputy_combo.currentText()
        if not chief or not deputy:
            return
        for combo, name in ((self.chief_combo, deputy), (self.deputy_combo, chief)):
            combo.blockSignals(True)
            combo.setCurrentText(name)
            combo.blockSignals(False)
        self._compute()

    def current_view(self) -> str:
        return str(self.view_combo.currentData())

    def set_view(self, key: str) -> None:
        index = self.view_combo.findData(key)
        if index >= 0:
            self.view_combo.setCurrentIndex(index)

    def keep_out_m(self) -> float:
        return float(self.keep_out_field.value())

    def ellipsoid(self) -> rm.ApproachEllipsoid | None:
        """The approach ellipsoid shown, or None while it is off."""
        if not self.ellipsoid_group.isChecked():
            return None
        try:
            return rm.ApproachEllipsoid(*(float(self.ellipsoid_fields[key].value())
                                          for key in ("radial", "along", "cross")))
        except rm.RelativeMotionError:
            return None

    def corridor(self) -> rm.ApproachCorridor | None:
        """The approach corridor shown, or None while it is off."""
        if not self.corridor_group.isChecked():
            return None
        try:
            return rm.ApproachCorridor(str(self.corridor_axis_combo.currentData()),
                                       float(self.corridor_angle_field.value()))
        except rm.RelativeMotionError:
            return None

    def plan(self) -> tuple[rm.TransferPlan | None, str]:
        """The rendezvous plan from the deputy's state at the cursor (the
        run's start without one), and why there is none ("" when off)."""
        if self.motion is None or not self.plan_group.isChecked():
            return None, ""
        start = self._cursor.time_s if self._cursor is not None and self._cursor.time_s is not None \
            else float(self.motion.time_s[0])
        target = [float(self.plan_target_fields[key].value()) for key in ("radial", "along", "cross")]
        try:
            return self.motion.plan_rendezvous(start, float(self.plan_transfer_field.value()) * 60.0, target), ""
        except rm.RelativeMotionError as exc:
            return None, f"Rendezvous plan: {exc}"

    # -- reactions -----------------------------------------------------------------------

    def _on_chief_changed(self, chief: str) -> None:
        if chief and chief == self.deputy_combo.currentText():  # never a spacecraft seen from itself
            other = next((self.deputy_combo.itemText(i) for i in range(self.deputy_combo.count())
                          if self.deputy_combo.itemText(i) != chief), "")
            self.deputy_combo.blockSignals(True)
            self.deputy_combo.setCurrentText(other)
            self.deputy_combo.blockSignals(False)
        self._compute()

    def _on_pair_changed(self, _name: str) -> None:
        self._compute()

    def _on_keep_out_changed(self, value: float) -> None:
        settings = _settings()
        settings.setValue(f"{_SETTINGS_GROUP}/keep_out_m", float(value))
        self._fill_sheet()
        self._redraw_timer.start()  # typing a radius redraws once it settles

    def _on_zones_changed(self, *_args) -> None:
        settings = _settings()
        settings.setValue(f"{_SETTINGS_GROUP}/ellipsoid_on", self.ellipsoid_group.isChecked())
        for key, field in self.ellipsoid_fields.items():
            settings.setValue(f"{_SETTINGS_GROUP}/ellipsoid_{key}_m", float(field.value()))
        settings.setValue(f"{_SETTINGS_GROUP}/corridor_on", self.corridor_group.isChecked())
        settings.setValue(f"{_SETTINGS_GROUP}/corridor_axis", str(self.corridor_axis_combo.currentData()))
        settings.setValue(f"{_SETTINGS_GROUP}/corridor_half_angle_deg", float(self.corridor_angle_field.value()))
        self._fill_sheet()
        self._redraw_timer.start()

    def _on_plan_changed(self, *_args) -> None:
        settings = _settings()
        settings.setValue(f"{_SETTINGS_GROUP}/plan_on", self.plan_group.isChecked())
        settings.setValue(f"{_SETTINGS_GROUP}/plan_transfer_min", float(self.plan_transfer_field.value()))
        for key, field in self.plan_target_fields.items():
            settings.setValue(f"{_SETTINGS_GROUP}/plan_target_{key}_m", float(field.value()))
        self._fill_sheet()
        self._redraw_timer.start()

    def _on_cursor_changed(self, _time_s) -> None:
        if self.motion is not None and self.plan_group.isChecked():
            self._fill_sheet()  # the plan starts at the cursor
        if self.motion is not None and self.isVisible():
            self._redraw_timer.start()

    def showEvent(self, event) -> None:  # the cursor moved while the tab was hidden
        super().showEvent(event)
        if self.motion is not None and self.plot is not None:
            self._redraw_timer.start()

    @staticmethod
    def _stored_keep_out() -> float:
        try:
            value = float(_settings().value(f"{_SETTINGS_GROUP}/keep_out_m", rm.DEFAULT_KEEP_OUT_M))
        except (TypeError, ValueError):
            value = rm.DEFAULT_KEEP_OUT_M
        return value if value > 0 else rm.DEFAULT_KEEP_OUT_M

    # -- showing -----------------------------------------------------------------------

    def _set_shown(self, has_pair: bool) -> None:
        self._body.setVisible(has_pair)
        self.empty_state.setVisible(not has_pair)
        for widget in (self.chief_combo, self.deputy_combo, self.swap_button, self.view_combo, self.keep_out_field,
                       self.ellipsoid_group, self.corridor_group, self.plan_group):
            widget.setEnabled(has_pair)
        self.save_button.setEnabled(self.motion is not None)

    def _compute(self) -> None:
        chief, deputy = self.chief_combo.currentText(), self.deputy_combo.currentText()
        self.motion = None
        error = ""
        if self._result is not None and chief and deputy:
            try:
                self.motion = rm.relative_motion(self._result, chief, deputy)
            except rm.RelativeMotionError as exc:
                error = str(exc)
        self._set_shown(self.chief_combo.count() >= 2)
        self._error = error
        self._fill_sheet()
        self._draw()

    def _fill_sheet(self) -> None:
        if self.motion is None:
            self.sheet.set_rows([])
            self.notes.set_notes([self._error] if self._error else [])
            return
        plan, why = self.plan()
        self.sheet.title_label.setText(f"{self.motion.deputy} seen from {self.motion.chief}")
        self.sheet.set_rows(summary_rows(self.motion, self.keep_out_m(), self._epoch_utc, self.ellipsoid(),
                                         self.corridor(), plan))
        self.notes.set_notes([*self.motion.notes, *([why] if why else [])])

    def _draw(self) -> None:
        self._redraw_timer.stop()
        if self.motion is None:
            if self.plot is not None:
                self.plot.clear()
            return
        if self.plot is None:
            from .monte_carlo_insight import InsightPlot

            self.plot = InsightPlot(_NO_PAIR)
            self._plot_layout.addWidget(self.plot, 1)
        motion, view, keep = self.motion, self.current_view(), self.keep_out_m()
        cursor_s = self._cursor.time_s if self._cursor is not None else None
        ellipsoid, corridor, (plan, _why) = self.ellipsoid(), self.corridor(), self.plan()
        self.plot.show_figure(lambda: view_figure(motion, view, keep, cursor_s, ellipsoid, corridor, plan))

    # -- Save CSV ----------------------------------------------------------------------

    def choose_csv_path(self) -> Path | None:
        """Asks where to save (tests replace this)."""
        name = f"relative_{self.motion.chief}_{self.motion.deputy}.csv" if self.motion else "relative.csv"
        chosen, _ = QFileDialog.getSaveFileName(self, "Save the relative motion", name, "CSV (*.csv)")
        return Path(chosen) if chosen else None

    def _on_save(self) -> None:
        if self.motion is None:
            return
        path = self.choose_csv_path()
        if path is None:
            return
        if path.suffix.lower() != ".csv":
            path = path.with_suffix(".csv")
        provenance = getattr(self._result, "provenance", None)
        record = self._result.provenance_record() if provenance is not None else None
        epoch = str(provenance.time_system.get("epoch_utc", "")) if provenance is not None and \
            provenance.time_system else (self._epoch_utc or "")
        comments = ["time_s: TDB seconds since t0" + (f"; t0 = {epoch} UTC" if epoch else "; t0 = the scenario epoch")]
        self.save_button.setEnabled(False)
        motion, relay = self.motion, self._relay
        self._pool.start(lambda: _write(relay, motion, path, comments, record))

    def _on_written(self, written: tuple) -> None:
        path, error = written
        self.save_button.setEnabled(self.motion is not None)
        if error:
            report(self, f"Could not save the relative motion to {path}: {error}")
            return
        export_log.record("relative_motion_csv", path)
        report(self, f"Saved the relative motion to {path}", kind="success")

    def wait(self) -> None:
        """Until a CSV being written and the plot page are written (tests, closing)."""
        self._pool.waitForDone()
        if self.plot is not None:
            self.plot.wait()
