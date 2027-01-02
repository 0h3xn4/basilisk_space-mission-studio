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
"""Results › 3D View: the run in 3D, inside the app, with nothing to
install and nothing sent anywhere.

A renderer of the run's own series: the Earth (NASA's Blue Marble, turning
with the Earth rotation angle, lit by the Sun, with its atmosphere's rim)
under NASA's star map, the Moon, each spacecraft (its 3D model, turned by
the run's attitude) with its path, trail, body axes, Sun, nadir and
velocity arrows, its instruments' fields of view and its thrusters'
plumes, the ground stations (a glyph and a name, a line to each
spacecraft they see, and on the surface the visibility circle of their
elevation mask at each spacecraft's altitude), and the ground track
(geocentric latitude; on by default, decision "Ground tracks, stations
and the live map": solid where flown, dashed where still to fly); an
overlay with the time (ISO 8601 UTC), the playback speed and the followed
spacecraft's altitude and speed.

**Globe, Map or both** (the segmented control, ``G``, ``M``, ``B``; kept
per user): beside the globe, the live 2D map
(``gui.ground_map_widget.GroundMapWidget``) of the same scene, at the
same time, which can also open in its own window (``gui.breakout``).

Views (the View list, ``[`` and ``]``): **Whole orbit** (around the
central body; the spacecraft drawn larger than they are, the factor
shown), **Follow** a spacecraft (true size, around it), **Earth-fixed**
(the camera turns with the Earth), and the view **from** a spacecraft
along a body axis or an instrument's boresight, with that instrument's
field of view. Drag to turn, scroll to zoom, right-drag to pan,
double-click (or Home) to reset. **Show** switches what is drawn
(remembered per user) and the reduced quality, which the page also
chooses by itself, from the start with a software renderer (SwiftShader,
llvmpipe) and later when frames take longer than 50 ms; a choice made in
the menu is kept over the page's.

**Live** (``start_live``, from Run › Run's "Show in 3D View while
running"): the view shows the run as it is computed. The run's probe
(``engine.live_view``) puts each spacecraft's state into a feed every few
seconds of simulated time; ``gui.live_scene.LiveScene`` drains it (20
times a second) and, in its worker, extends the scene
(``engine.scene3d.extend_scene``: the same Earth rotation, Sun, Moon,
altitudes, ground tracks and line of sight as for a finished run) and
makes the page's data for the new frames, a few hundred at most per
tick. The globe sends that data to its page (``MV.append``) and the map
paints the new segments: one consumer of the feed, its work done once.
The view follows the newest state, with a LIVE badge; Pause, the slider
or the time cursor leave it where it is while the run goes on; **Go
live** (End) returns to the newest state, and Play catches up with it.
When the run ends (or is cancelled) its full result replaces the live
frames (:meth:`set_run`), in the same view and camera, at the same time.

**Temperatures** (the Colours list, decision T-42): when Run › Thermal
has solved the run shown, each part of the solved spacecraft can take its
thermal node's temperature in a case, frame by frame, as the run plays
back and as the time cursor moves; a colour bar gives the range and the
unit. Thermal is solved after the run (T-01), so a run shown live has no
temperatures. A worker resamples each node onto the scene's frames and
maps it to the colour scale once (:func:`temperature_frames`); the page
recolours the parts' triangles itself on each frame (``MV.setTemperatures``).

The slider and the shared time cursor move together. The scene
(``engine.scene3d``) and the data the page takes are built off the GUI
thread (:class:`SceneBuilder`); the page (``gui/assets/mission_view/``:
three.js, bundled, and ``mission_view.js``) opens in a web view made the
first time the tab is shown, and draws each frame itself, so playback
costs Python only the frame's index. Its look is the theme's
(``theme/mission_view_style.py``), restyled on a theme change without
reloading anything.
"""

from __future__ import annotations

import base64
import json
from datetime import timedelta
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEvent, QPointF, QRectF, QSettings, QSize, QThread, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QLinearGradient, QPainter, QPen, QShortcut
from PySide6.QtWidgets import (QBoxLayout, QButtonGroup, QComboBox, QFrame, QHBoxLayout, QLabel, QLayout, QMenu,
                               QPushButton, QSizePolicy, QSlider, QSplitter, QStackedWidget, QToolButton, QVBoxLayout,
                               QWidget)

from ..engine import live_view, scene3d
from ..schema.epochs import parse_epoch_utc
from . import file_places, native_view3d
from .ground_map_widget import GroundMapWidget
from .mission_view_payload import (_ORBIT_CRAFT_FRACTION, _linear, _rows, frames_payload,  # noqa: F401 -- public names
                                   live_frames, live_scene, scene_payload)
from .mission_view_values import VALUE_TOGGLES, ValuesMenu, copy as copy_values
from .map_targets import MapTargets
from .live_scene import LIVE_BATCH, LIVE_BATCH_STATES, LIVE_TICK_MS, LiveScene, live_batch  # noqa: F401 -- public names
from .theme import SPACE, TOKENS, current_theme, icon, mono_font, on_change, set_role
from .theme.mission_view_style import mission_view_style
from .theme.palettes import NO_TEMPERATURE_COLOUR, SPACE_COLOUR, TEMPERATURE_STOPS, temperature_rgb
from .app_shell import ElidedLabel
from .thermal_readouts import ThermalReadouts, scale_settings
from .widgets import EmptyState, connect_while_alive
from .background_threads import start_detached

_NO_VIEW = ("No 3D view yet", "Run a scenario to see it here in 3D.")  # the empty state without a run
ASSETS = Path(__file__).resolve().parent / "assets" / "mission_view"
PAGE = ASSETS / "mission_view.html"
_PNG_URL = "data:image/png;base64,"
_TICK_MS = 40  # [ms] playback timer: 25 frames a second
_REDUCE_ABOVE_MS = 50.0  # [ms] the page draws in reduced quality when a frame takes longer (under 20 fps)
_TRAIL_FRACTION = 0.1  # [-] of a run's frames drawn as each spacecraft's trail (as the page's own)
_READOUTS_MS = 150  # [ms] the thermal readouts follow the frame at most this often
_READOUTS_WIDTH_PX = 460  # [px] the thermal readouts' widest
#: Playback speeds offered: simulated seconds per real second.
SPEEDS = (1, 10, 60, 300, 1800, 3600, 21600, 86400)
#: What the Show menu switches, in its order: key in the page, menu text.
TOGGLES = (("paths", "Paths"), ("trails", "Trails"), ("axes", "Body axes"),
           ("headings", "Sun, nadir and velocity arrows"),
           ("estimates", "On-board estimates (believed attitude, estimated Sun)"),
           ("cones", "Fields of view and plumes"),
           ("sunSensors", "Sun sensor fields of view"),
           ("stations", "Ground stations and line of sight"), ("labels", "Labels"), ("stars", "Stars"),
           ("groundTrack", "Ground track (geocentric latitude)"),
           ("footprints", "What the cameras see on the ground"), ("strips", "Ground the cameras have covered"),
           ("targets", "Targets (Scenario › Operations)"),
           ("orbitValues", "Orbit values (altitude, speed, elements)"),
           ("attitudeValues", "Attitude values (pointing, Euler angles, quaternion)"),
           ("systemsValues", "System values (ground contact, battery, data, burns)"))
#: Off until the user turns them on: the wide cones of the Sun sensors, which hide the spacecraft (decision VAL-8).
_TOGGLES_OFF = ("sunSensors",)
#: Globe, Map or both side by side: key, text, the key in the 3D View.
LAYOUTS = (("globe", "Globe", "G"), ("map", "Map", "M"), ("both", "Both", "B"))
_AXES = (("+x", (1, 0, 0)), ("+y", (0, 1, 0)), ("+z", (0, 0, 1)), ("-z", (0, 0, -1)))
_SETTINGS_GROUP = "mission_view"
MODEL_COLOURS = "Model colours"  # the Colours list's first entry; then "Temperature: <case>" per thermal case
_TEMPERATURE = "Temperature: "


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def views(scene: scene3d.Scene) -> list[tuple[str, dict]]:
    """The View list: its texts and the page's camera of each."""
    found = [("Whole orbit", {"mode": "orbit"})]
    found += [(f"Follow {craft.name}", {"mode": "follow", "craft": n}) for n, craft in enumerate(scene.crafts)]
    if scene.body_rotation_rad is not None:
        found.append(("Earth-fixed", {"mode": "earth"}))
    if scene.body_helio_km is not None:
        found.append(("Sun-centred (planets)", {"mode": "orrery"}))
    for n, craft in enumerate(scene.crafts):
        found += [(f"From {craft.name} along {name}_B", {"mode": "instrument", "craft": n, "axis": list(axis)})
                  for name, axis in _AXES]
        found += [(f"From {craft.name}: {item['name']} ({item['fov_deg']:g}° field of view)",
                   {"mode": "instrument", "craft": n, "item": k})
                  for k, item in enumerate(craft.equipment) if item["fov_deg"]]
    return found


class SceneBuilder(QThread):
    """Builds the scene and the page's data off the GUI thread."""

    built = Signal(object, str)  # engine.scene3d.Scene, its MV.load payload as JSON
    failed = Signal(str)

    def __init__(self, scenario, result, base_dir, parent=None):
        super().__init__(parent)
        self._scenario, self._result, self._base_dir = scenario, result, base_dir

    def run(self) -> None:
        try:
            scene = scene3d.build_scene(self._scenario, self._result, base_dir=self._base_dir)
            payload = json.dumps(scene_payload(scene), separators=(",", ":"))
        except Exception as exc:  # noqa: BLE001 -- shown in the view; the run itself is not affected
            self.failed.emit(str(exc))
            return
        self.built.emit(scene, payload)


def temperature_frames(scene: scene3d.Scene, analysis, case_name: str, choice: tuple | None = None) -> dict | None:
    """A thermal case's colours on ``scene``'s frames (T-42), as the
    page's ``MV.setTemperatures`` takes them, or None when the scene has no
    spacecraft of ``analysis`` (a ``thermal.analysis.ThermalAnalysis``).

    Each triangle of the spacecraft takes its part's thermal node
    (``triangles``: the node's index, -1 for a part in no node, drawn in
    ``none``). Each node's temperature is interpolated onto the scene's
    frame times and placed on the temperature scale (``theme.palettes``)
    over one range per case: the coldest to the hottest temperature of the
    nodes drawn over the whole case (``low_c``, ``high_c``), so a colour
    means the same temperature on every frame. ``colours`` holds, per
    frame, each node's red, green and blue (0 to 255, sRGB).

    ``choice`` (``(bands, palette, fixed range or None)``, the thermal
    viewer's, ``thermal_readouts.ScaleSettings``) puts the colours on the
    viewer's banded scale instead (decision TV-01): the case's whole range
    as the viewer takes it, or the fixed range, in the same bands and
    palette; a meshed case then also gets ``field``
    (:func:`element_field`), its elements in their own bands, and so does a
    model with blankets or cells over its outer faces: the field leaves
    them out (decision SM-9)."""
    craft_index = next((k for k, craft in enumerate(scene.crafts) if craft.name == analysis.spacecraft), None)
    if craft_index is None:
        return None
    craft = scene.crafts[craft_index]
    case = analysis.case(case_name)
    names = list(case.network.names)
    index = {name: k for k, name in enumerate(names)}
    node_of_part = {}
    for node in analysis.prepared.spacecraft.thermal.nodes:
        for part in node.parts:
            node_of_part.setdefault(part, node.name)
    part_node = np.array([index.get(node_of_part.get(part), -1) for part in craft.part_names] + [-1], dtype=int)
    owner = craft.part_of_triangle if craft.part_of_triangle is not None else np.full(len(craft.triangles), -1)
    triangles = part_node[np.asarray(owner, dtype=int)]  # -1 picks the appended "no node"
    drawn = sorted({int(k) for k in triangles if k >= 0}) or list(range(len(names)))
    series = np.column_stack([case.temperature_c(name) for name in names])  # (k, nodes) [degC]
    low, high = float(np.min(series[:, drawn])), float(np.max(series[:, drawn]))
    times = np.asarray(scene.times_s, dtype=float)
    frames = np.column_stack([np.interp(times, case.time_s, series[:, k]) for k in range(len(names))])
    none = [int(NO_TEMPERATURE_COLOUR[i:i + 2], 16) for i in (1, 3, 5)]
    if choice is None:
        fraction = (frames - low) / (high - low) if high > low else np.full(frames.shape, 0.5)
        rgb = np.rint(temperature_rgb(fraction)).astype(int)  # (frames, nodes, 3)
        return {"craft": craft_index, "case": case_name, "triangles": triangles.tolist(), "nodes": names,
                "colours": rgb.reshape(len(times), -1).tolist(), "none": none, "low_c": low, "high_c": high}
    from . import thermal_map

    made = _case_field(case, analysis)
    if made is not None:
        low, high = made.low_c, made.high_c  # the viewer's whole range of the case (its drawn elements)
    bands, palette, fixed = choice
    scale = thermal_map.case_scale(low, high, bands, fixed, palette)
    rgb = np.array(scale.palette_rgb(), dtype=int)[scale.band_values(frames)]  # (frames, nodes, 3)
    table = {"craft": craft_index, "case": case_name, "triangles": triangles.tolist(), "nodes": names,
             "colours": rgb.reshape(len(times), -1).tolist(), "none": none, "low_c": scale.low_c,
             "high_c": scale.high_c, "scale": {"bands": scale.bands, "palette": scale.palette,
                                               "fixed": scale.out_of_range, "legend": scale.legend(),
                                               "colours": scale.colours(), "outside": list(scale.outside())}}
    if made is not None and (made.meshed or made.covered):
        table["field"] = element_field(made, times, scale)
    return table


def _case_field(case, analysis):
    """The case's ``thermal_map.CaseField``, or None for a result that has
    none (a stand-in without the analysis's geometry)."""
    from . import thermal_map

    try:
        return thermal_map.case_field(case, analysis.prepared)
    except Exception:  # noqa: BLE001 -- the colours fall back to the nodes drawn; nothing else depends on it
        return None


#: At most this many of a meshed case's samples go to the page (its bands: samples x elements bytes).
FIELD_SAMPLES = 400


def element_field(made, times_s: np.ndarray, scale) -> dict:
    """A case's elements as the page draws them instead of the
    model (``MV.setTemperatures``'s ``field``, slice S4): their triangles
    in the body frame [km] with flat normals, each triangle's element and
    each element's column; per frame the sample of the case shown
    (``samples``, the nearest of at most :data:`FIELD_SAMPLES`); per sample
    and column its entry of ``palette`` (``bands``, base64 bytes:
    ``thermal_map.CaseScale.band_values``)."""
    import base64

    vertices = np.asarray(made.drawing["vertices"], dtype=float).reshape(-1, 3, 3)
    normal = np.cross(vertices[:, 1] - vertices[:, 0], vertices[:, 2] - vertices[:, 0])
    length = np.linalg.norm(normal, axis=1, keepdims=True)
    normal = np.divide(normal, length, out=np.tile([0.0, 0.0, 1.0], (len(normal), 1)), where=length > 0.0)
    case_times = np.asarray(made.time_s, dtype=float)
    nearest = np.array([_nearest(case_times, t) for t in times_s], dtype=int) if len(case_times) else np.zeros(
        len(times_s), int)
    chosen = np.unique(nearest)
    if len(chosen) > FIELD_SAMPLES:
        chosen = chosen[np.unique(np.rint(np.linspace(0, len(chosen) - 1, FIELD_SAMPLES)).astype(int))]
    picked = np.array([_nearest(case_times[chosen], case_times[k]) for k in nearest], dtype=int)
    bands = scale.band_values(np.asarray(made.columns, dtype=float)[chosen])  # (samples, columns)
    return {"p": _rows((vertices / 1000.0).ravel(), 8), "n": _rows(np.repeat(normal, 3, axis=0).ravel(), 4),
            "triangle_element": np.asarray(made.drawing["triangle_element"], dtype=int).tolist(),
            "element_column": np.asarray(made.element_column, dtype=int).tolist(), "columns": int(bands.shape[1]),
            "samples": picked.tolist(), "bands": base64.b64encode(np.ascontiguousarray(bands).tobytes()).decode(),
            "palette": scale.palette_rgb()}


def _nearest(times: np.ndarray, t: float) -> int:
    from .thermal_map import index_at

    return index_at(times, t)


class TemperatureFramesBuilder(QThread):
    """Builds :func:`temperature_frames` and its JSON off the GUI thread."""

    built = Signal(int, object, str)  # the request's number, the table (dict or None), its JSON
    failed = Signal(int, str)

    def __init__(self, number: int, scene, analysis, case_name: str, parent=None, choice: tuple | None = None):
        super().__init__(parent)
        self._number, self._scene, self._analysis, self._case = number, scene, analysis, case_name
        self._choice = choice

    def run(self) -> None:
        try:
            table = (temperature_frames(self._scene, self._analysis, self._case) if self._choice is None
                     else temperature_frames(self._scene, self._analysis, self._case, self._choice))
            text = json.dumps(table, separators=(",", ":")) if table is not None else "null"
        except Exception as exc:  # noqa: BLE001 -- said in the view; the run and the analysis are not affected
            self.failed.emit(self._number, str(exc))
            return
        self.built.emit(self._number, table, text)


class _ScaleStrip(QWidget):
    """The temperature scale as a strip, cold to hot (theme.palettes);
    data colours, so they stay the same in both themes. With ``blocks``
    (the thermal viewer's bands, TV-01) one flat block per band."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(5 * SPACE["xxl"], SPACE["md"])
        self.blocks: list[str] = []

    def set_blocks(self, blocks: list[str]) -> None:
        self.blocks = list(blocks)
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt's name
        painter = QPainter(self)
        painter.setPen(QPen(QColor(TOKENS["border.subtle"])))
        if self.blocks:
            width = self.width() / len(self.blocks)
            for k, colour in enumerate(self.blocks):
                painter.fillRect(QRectF(k * width, 0.0, width + 1.0, float(self.height())), QColor(colour))
            painter.setBrush(Qt.BrushStyle.NoBrush)
        else:
            gradient = QLinearGradient(QPointF(0.0, 0.0), QPointF(float(self.width()), 0.0))
            for k, colour in enumerate(TEMPERATURE_STOPS):
                gradient.setColorAt(k / (len(TEMPERATURE_STOPS) - 1), QColor(colour))
            painter.setBrush(gradient)
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.end()


class TemperatureBar(QFrame):
    """The colour bar of the temperatures shown, floating over the view's
    top right corner (it takes no row of the window's height): the case,
    the coldest value, the scale and the hottest value, each with its
    unit, so colour is never the only cue."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        set_role(self, role="card")
        row = QHBoxLayout(self)
        row.setContentsMargins(SPACE["md"], SPACE["xs"], SPACE["md"], SPACE["xs"])
        row.setSpacing(SPACE["sm"])
        self.title_label = set_role(QLabel(""), tone="secondary")
        row.addWidget(self.title_label)
        self.low_label = set_role(QLabel(""), role="mono")
        row.addWidget(self.low_label)
        self.strip = _ScaleStrip()
        row.addWidget(self.strip)
        self.high_label = set_role(QLabel(""), role="mono")
        row.addWidget(self.high_label)
        self.readouts_button = QToolButton()
        self.readouts_button.setText("Readouts")
        self.readouts_button.setCheckable(True)
        self.readouts_button.setChecked(True)
        self.readouts_button.setToolTip("Show or hide the thermal readouts: the time, sunlit or eclipse, the heaters, "
                                        "the hottest and coldest element and every node now")
        set_role(self.readouts_button, variant="secondary")
        row.addWidget(self.readouts_button)

    def set_range(self, case: str, low_c: float, high_c: float, scale: dict | None = None) -> None:
        """The case and its range; ``scale`` (``temperature_frames``'s, the
        thermal viewer's bands) paints the strip in its bands."""
        self.title_label.setText(f"Temperature, {case} case")
        self.low_label.setText(f"{low_c:.1f} °C")
        self.high_label.setText(f"{high_c:.1f} °C")
        if scale is None:
            self.strip.set_blocks([])
            text = (f"Colour scale of the {case} case: {low_c:.1f} °C (blue) to {high_c:.1f} °C (red); grey: a part "
                    "in no thermal node")
        else:
            below, above = scale["outside"]
            self.strip.set_blocks(([below] if scale["fixed"] else []) + list(scale["colours"])
                                  + ([above] if scale["fixed"] else []))
            text = (f"Colour scale of the {case} case, as on Run › Thermal › 3D model: {scale['bands']} bands of "
                    f"{scale['palette']} from {low_c:.1f} °C to {high_c:.1f} °C (limits "
                    f"{', '.join(scale['legend'])} °C); grey: a part in no thermal node")
        self.setToolTip(text)
        self.setAccessibleName(text)


def grouped_notes(notes: list[str]) -> tuple[list[str], list[str]]:
    """``(short, full)``: the scene's notes with the same message for
    several spacecraft ("sat-1: no attitude in this run; ...") said once,
    "14 spacecraft: no attitude in this run; ...", their names in ``full``
    (the tooltip). Fourteen copies of one sentence read as noise (the owner,
    2026-11-12)."""
    groups: dict[str, list[str]] = {}
    order: list[str] = []
    for note in notes:
        name, sep, message = note.partition(": ")
        key = message if sep else note
        if key not in groups:
            groups[key] = []
            order.append(key)
        if sep:
            groups[key].append(name)
    short, full = [], []
    for message in order:
        names = groups[message]
        sentence = message[:1].upper() + message[1:]
        if len(names) > 1:
            short.append(f"{len(names)} spacecraft: {message}.")
            full.append(f"{sentence}: {', '.join(names)}.")
        elif names:
            short.append(f"{names[0]}: {message}.")
            full.append(f"{names[0]}: {message}.")
        else:
            short.append(message)
            full.append(message)
    return short, full


class _TwoGroupBar(QWidget):
    """A bar of two groups of controls (:attr:`first`, :attr:`second`, each a
    ``QHBoxLayout``): in one row when the bar is wide enough for both, the
    second under the first when it is not. Its minimum width is the wider
    group's, so the bar never makes its page wider than the window."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)  # the page inset is the area's (UI audit UI-16)
        self._box.setSpacing(SPACE["sm"])
        self._box.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        self._groups = []
        for stretch in (1, 0):
            group = QWidget()
            row = QHBoxLayout(group)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(SPACE["sm"])
            if not stretch:  # the second group keeps its own width, also on a line of its own
                group.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
            self._box.addWidget(group, stretch, Qt.AlignmentFlag(0) if stretch else Qt.AlignmentFlag.AlignLeft)
            self._groups.append(group)
        self.first, self.second = (group.layout() for group in self._groups)

    def _one_row_width(self) -> int:
        return sum(group.minimumSizeHint().width() for group in self._groups if not group.isHidden()) \
            + self._box.spacing()

    def stacked(self) -> bool:
        """True while the second group is under the first."""
        return self._box.direction() == QBoxLayout.Direction.TopToBottom

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        widths = [group.minimumSizeHint().width() for group in self._groups if not group.isHidden()]
        heights = [group.minimumSizeHint().height() for group in self._groups if not group.isHidden()]
        if not widths:
            return QSize(0, 0)
        height = sum(heights) + self._box.spacing() * (len(heights) - 1) if self.stacked() else max(heights)
        return QSize(max(widths), height)

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        hint = self._box.sizeHint()
        return QSize(max(self.minimumSizeHint().width(), min(hint.width(), self._one_row_width())),
                     self.minimumSizeHint().height())

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        self._arrange(event.size().width())
        super().resizeEvent(event)

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.LayoutRequest:  # a control shown, hidden or resized
            self._arrange(self.width())
        return super().event(event)

    def _arrange(self, width: int) -> None:
        direction = (QBoxLayout.Direction.LeftToRight if width >= self._one_row_width()
                     else QBoxLayout.Direction.TopToBottom)
        if direction != self._box.direction():
            self._box.setDirection(direction)
            self.updateGeometry()


class MissionViewWidget(QWidget):
    """Results › 3D View. :meth:`set_run` gives it a run; the view is built
    when the tab is shown. ``run_requested``: the empty state's Run."""

    run_requested = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.scene: scene3d.Scene | None = None
        self._payload: str | None = None  # the scene's MV.load data
        self._run = None  # (scenario, result, base_dir) not yet built
        self._shown_scenario = None  # of the run shown, for what Copy values says about it
        self._builder: SceneBuilder | None = None
        self._time_cursor = None
        self._following_cursor = False
        self._epoch = None
        self._sim_time = 0.0  # [s] playback position
        self.web_view = None  # the page, or
        self.native = None  # the C++ view, where the installation has it (decision CPP-9)
        self.globe = None  # the widget of either, made when it is first shown
        self._page_ready = False
        self._scene_sent = False
        self._load_options = {}  # MV.load's options for the next scene (keepCamera after a live run)
        self._live: live_view.LiveFeed | None = None  # the feed of the run shown live
        self.live_scene: LiveScene | None = None  # its scene, made and extended in a worker (gui.live_scene)
        self._live_scenes: list = []  # every live scene still to be waited for on closing
        self._live_chunks: list = []  # (first frame, end, MV.append JSON) not yet sent to the page
        self.following = False  # a live run: the view shows its newest state
        self._sent = 0  # frames of a live scene the page has
        self._restore = None  # (view text, time [s] or None for the end): the live view's, kept by set_run
        self._shown_result = None  # the result of the finished run shown (a thermal result must belong to it)
        self.thermal = None  # the thermal analysis of the run shown (thermal.analysis.ThermalAnalysis), or None
        self._temperatures: tuple | None = None  # (table, its JSON) of the case shown in temperatures
        self._temperature_number = 0  # the newest request; an older table is dropped
        self._temperature_builders: set = set()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        # Two groups, side by side when the page is wide enough, one above the
        # other when it is not (visual sweep VS-01: in one row the bar needed
        # 1054 px after a run, and every Results tab scrolled sideways).
        self.controls_bar = _TwoGroupBar()
        controls = self.controls_bar.first
        self.play_button = QPushButton(icon("play"), "Play")
        self.play_button.setToolTip("Play the run (Space)")
        self.play_button.clicked.connect(self.toggle_play)
        controls.addWidget(self.play_button)
        self.live_button = QPushButton(icon("circle-dot"), "Go live")
        self.live_button.setToolTip("Show the newest state of the run being computed (End)")
        self.live_button.clicked.connect(self.go_live)
        self.live_button.hide()
        controls.addWidget(self.live_button)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setToolTip("The time shown; it moves the time cursor on the plots and the Timeline")
        self.slider.setMinimumWidth(3 * SPACE["xxl"])  # [px] still a slider in a narrow window (LK-11)
        self.slider.valueChanged.connect(self._on_slider)
        controls.addWidget(self.slider, 1)
        self.time_label = QLabel()
        self.time_label.setFont(mono_font())
        self.time_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        controls.addWidget(self.time_label)
        self.speed_combo = QComboBox()
        self.speed_combo.setToolTip("Playback speed: simulated time per second")
        for speed in SPEEDS:
            self.speed_combo.addItem(_speed_text(speed), speed)
        self.speed_combo.currentIndexChanged.connect(lambda _index: self._send_playback())
        controls.addWidget(self.speed_combo)
        controls = self.controls_bar.second
        self.layout_control = QFrame()  # Globe | Map | Both (a segmented control, as Run's mode)
        self.layout_control.setObjectName("segmentedControl")
        self.layout_control.setAccessibleName("Globe, map or both")
        segments = QHBoxLayout(self.layout_control)
        segments.setContentsMargins(0, 0, 0, 0)
        segments.setSpacing(0)
        self.layout_group = QButtonGroup(self)
        self.layout_buttons: dict[str, QPushButton] = {}
        for key, text, keys in LAYOUTS:
            button = QPushButton(text)
            button.setObjectName("segmentButton")
            button.setCheckable(True)
            button.setToolTip({"globe": "The globe only", "map": "The 2D map of the ground tracks only",
                               "both": "The globe and the 2D map side by side"}[key] + f" ({keys})")
            button.setAccessibleName(f"Show {text.lower()}" if key != "both" else "Show the globe and the map")
            button.clicked.connect(lambda _checked=False, key=key: self.set_layout(key))
            self.layout_group.addButton(button)
            self.layout_buttons[key] = button
            segments.addWidget(button)
        controls.addWidget(self.layout_control)
        self.colour_combo = QComboBox()
        self.colour_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.colour_combo.addItem(MODEL_COLOURS)
        self.colour_combo.setToolTip("Colour the spacecraft by its 3D model's colours, or by the temperatures of a "
                                     "thermal case solved on this run (Thermal › Solve), as the run plays back")
        self.colour_combo.setAccessibleName("Colours")
        self.colour_combo.currentIndexChanged.connect(lambda _index: self._on_colour_mode())
        controls.addWidget(self.colour_combo)
        self.view_combo = QComboBox()
        self.view_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.view_combo.setPlaceholderText("Camera")  # empty until a run is shown (VS-06)
        self.view_combo.setToolTip("The camera: whole orbit, following a spacecraft, Earth-fixed, or from a "
                                   "spacecraft along an axis or an instrument ([ and ] to step; Home or a "
                                   "double-click resets it)")
        self.view_combo.currentIndexChanged.connect(self._on_view)
        controls.addWidget(self.view_combo)
        self.show_button = QToolButton()
        self.show_button.setText("Show")
        self.show_button.setIcon(icon("sliders-horizontal"))
        self.show_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.show_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.show_button.setToolTip("What the view draws, and its quality")
        self.show_menu = QMenu(self.show_button)
        self.toggle_actions: dict[str, QAction] = {}
        settings = _settings()
        for key, text in TOGGLES:
            action = self.show_menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(_as_bool(settings.value(f"{_SETTINGS_GROUP}/{key}", key not in _TOGGLES_OFF)))
            action.toggled.connect(lambda on, key=key: self._on_toggle(key, on))
            self.toggle_actions[key] = action
        self.show_menu.setToolTipsVisible(True)
        # Before VAL-10 the reference was stored with every choice of a spacecraft too: EME2000 there is no choice.
        reference = str(settings.value(f"{_SETTINGS_GROUP}/attitude_reference", "")).replace("eme2000", "")
        self.values_menu = ValuesMenu(self.show_menu, self.toggle_actions,
                                      str(settings.value(f"{_SETTINGS_GROUP}/attitude_axes", reference)), self)
        self.values_menu.switch_action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.values_menu.details_action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.addAction(self.values_menu.switch_action)
        self.addAction(self.values_menu.details_action)
        for key in self.values_menu.details:
            self.values_menu.set_details(key, _as_bool(settings.value(f"{_SETTINGS_GROUP}/{key}", False)))
        self.values_menu.details_changed.connect(self._on_details)
        self.values_menu.changed.connect(self._on_values)
        self.values_menu.copy_requested.connect(self.copy_values)
        self.show_menu.addSeparator()
        self.quality_action = self.show_menu.addAction("Reduced quality")
        self.quality_action.setCheckable(True)
        self.quality_action.setChecked(_as_bool(settings.value(f"{_SETTINGS_GROUP}/reduced", False)))
        self.quality_action.setToolTip("Smaller textures, no atmosphere, one pixel per screen pixel: faster "
                                       "without a graphics card. Chosen by itself when frames are slow.")
        self.quality_action.toggled.connect(self._on_quality)
        self.reset_action = self.show_menu.addAction("Reset view")
        self.reset_action.setShortcut(QKeySequence("Home"))
        self.reset_action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.reset_action.triggered.connect(lambda: self._call("resetView"))
        self.addAction(self.reset_action)
        self.export_action = self.show_menu.addAction("Export frames…")
        self.export_action.setToolTip("Write the view's frames as numbered PNG files (42 review I42-20)")
        self.export_action.triggered.connect(self.export_frames)
        self.exporter = None  # the FrameExporter writing, or None
        self.show_button.setMenu(self.show_menu)
        controls.addWidget(self.show_button)
        self._controls = controls  # add_tool_button: the window's Open in own window button goes last
        layout.addWidget(self.controls_bar)
        # One muted line, where it helps (UI audit UI-51): the scale in the
        # whole-orbit views, the axis colours when following; the scene's
        # notes after it, all of it in the tooltip.
        self.scale_note = ElidedLabel()
        self._scale_note_helps = False  # until a run is shown
        set_role(self.scale_note, role="caption")
        self.scale_note.setContentsMargins(SPACE["md"], 0, SPACE["md"], 0)
        layout.addWidget(self.scale_note)
        for keys, slot in (("Space", self.toggle_play), ("[", lambda: self._step_view(-1)),
                           ("]", lambda: self._step_view(1)), ("End", self.go_live)) + tuple(
                (keys, lambda key=key: self.set_layout(key)) for key, _text, keys in LAYOUTS):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)

        self.stack = QStackedWidget()
        self.empty = EmptyState(*_NO_VIEW, "Run")  # the one empty state (UI audit UI-15)
        # Its Run before a run (FA-6), secondary: the top bar's Run is the one accent (UI-03).
        self.empty_run_button = self.empty.button
        self.empty_run_button.clicked.connect(self.run_requested)
        self.stack.addWidget(self.empty)
        # The globe and, beside it, the 2D map (in a slot of its own, so it can move to its own window).
        self.ground_map = GroundMapWidget()
        self.ground_map.play_requested.connect(self.toggle_play)
        self.ground_map.live_requested.connect(self.go_live)
        self.ground_map.installEventFilter(self)  # shown on its own: the run is built for it
        self.targets = MapTargets(self.ground_map, self)
        self.targets.changed.connect(self._send_targets)
        self.targets.panel.time_picked.connect(self._go_to_time)
        self.map_slot = QWidget()
        slot = QVBoxLayout(self.map_slot)
        slot.setContentsMargins(0, 0, 0, 0)
        slot.addWidget(self.ground_map)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.stack)
        self.splitter.addWidget(self.map_slot)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 1)
        layout.addWidget(self.splitter, 1)
        self.temperature_bar = TemperatureBar(self.stack)  # over the view, not one of the stack's pages
        self.temperature_bar.hide()
        # The thermal readouts (S4, TC-05), floating under the colour bar: numbers for what the colours show.
        self.readouts_card = QFrame(self.stack)
        set_role(self.readouts_card, role="card")
        card = QVBoxLayout(self.readouts_card)
        card.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        self.readouts = ThermalReadouts()
        self.readouts.set_pinning(False)  # labels are pinned on Run › Thermal › 3D model
        card.addWidget(self.readouts)
        self.readouts_card.hide()
        self.temperature_bar.readouts_button.toggled.connect(lambda _on: self._place_temperature_bar())
        self._readouts_timer = QTimer(self)
        self._readouts_timer.setSingleShot(True)
        self._readouts_timer.setInterval(_READOUTS_MS)
        self._readouts_timer.timeout.connect(self._update_readouts)
        connect_while_alive(scale_settings().changed, self._on_scale_changed)
        self.stack.installEventFilter(self)

        self._timer = QTimer(self)
        self._timer.setInterval(_TICK_MS)
        self._timer.timeout.connect(self._tick)
        self._layout = "globe"
        self.set_layout(str(_settings().value(f"{_SETTINGS_GROUP}/layout", "globe")), remember=False)
        self._set_controls_enabled(False)
        on_change(self._on_theme_changed)

    def add_tool_button(self, button: QWidget) -> None:
        """A button of the window's at the end of the view's controls (Open
        in own window: it moves with the view, gui.breakout)."""
        self._controls.addWidget(button)

    # -- globe, map or both ------------------------------------------------------
    def layout_mode(self) -> str:
        """"globe", "map" or "both"."""
        return self._layout

    def set_layout(self, mode: str, remember: bool = True) -> None:
        """Show the globe, the 2D map or both side by side (kept per user).
        The globe's own controls (view, colours, Show) hide with it."""
        if mode not in {key for key, _text, _keys in LAYOUTS}:
            mode = "globe"
        self._layout = mode
        self.layout_buttons[mode].setChecked(True)
        globe = mode != "map"
        self.stack.setVisible(globe)
        self.map_slot.setVisible(mode != "globe")
        for widget in (self.colour_combo, self.view_combo, self.show_button):
            widget.setVisible(globe)
        self.scale_note.setVisible(globe and self._scale_note_helps)
        if mode == "both":
            half = max(1, self.splitter.width() // 2)
            self.splitter.setSizes([half, half])
        if remember:
            _settings().setValue(f"{_SETTINGS_GROUP}/layout", mode)
        if globe and self.isVisible() and self.scene is not None and self.globe is None:
            self._ensure_view()
            self.stack.setCurrentWidget(self.globe)
            self._send_scene()
        self._build_if_wanted()

    def _globe_shown(self) -> bool:
        return self.isVisible() and self._layout != "map"

    def _wanted(self) -> bool:
        """The globe or the map is on screen (the map maybe in its own window)."""
        return self.isVisible() or self.ground_map.isVisible()

    def _build_if_wanted(self) -> None:
        if self._run is not None and self.scene is None and self._builder is None and self._wanted():
            self._build()

    # -- the run ---------------------------------------------------------------
    def set_run(self, scenario, result, base_dir=None) -> None:
        """The run to show; built now if the tab is shown, else when it is.
        Without its scenario there is nothing to place, and the view is empty."""
        if scenario is None or result is None:
            self.clear()
            return
        if self._live is not None:  # the run shown live ended: its result takes over, in the same view
            self._restore = (self.view_combo.currentText(), None if self.following else self._sim_time)
            self._end_live()
        self.pause()
        self._run = (scenario, result, base_dir)
        self._shown_scenario = scenario
        if result is not self._shown_result:
            self.set_thermal(None, None)
        self._shown_result = result
        self.targets.set_run(scenario, result)
        self.scene = None
        try:
            self._epoch = parse_epoch_utc(scenario.epoch_utc)
        except (TypeError, ValueError):
            self._epoch = None
        self.empty.set_text("Building the 3D view...")
        self.stack.setCurrentWidget(self.empty)
        self.ground_map.clear("Building the map...", "")
        self._set_controls_enabled(False)
        self._build_if_wanted()

    def clear(self) -> None:
        self._end_live()
        self._restore = None
        self.pause()
        self._run = None
        self._shown_result = None
        self.targets.set_run(None, None)
        self.set_thermal(None, None)
        self.scene = None
        self.empty.set_text(*_NO_VIEW, "Run")
        self.stack.setCurrentWidget(self.empty)
        self.ground_map.clear("No ground track yet")
        self._set_controls_enabled(False)

    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        if self._run is not None and self.scene is None and self._builder is None:
            self._build()
        elif self.scene is not None and self.globe is None and self._globe_shown():  # built while hidden
            self._ensure_view()
            self.stack.setCurrentWidget(self.globe)
            self._send_scene()

    # -- a run shown as it is computed -------------------------------------------------
    def start_live(self, scenario, feed: live_view.LiveFeed, base_dir=None) -> None:
        """Show the run feeding ``feed`` as it goes (its first state
        builds the scene, off the GUI thread)."""
        self.clear()
        self._live = feed
        self._shown_scenario = scenario
        self.targets.start_live(scenario)
        self.following = True
        try:
            self._epoch = parse_epoch_utc(scenario.epoch_utc)
        except (TypeError, ValueError):
            self._epoch = None
        self.empty.set_text("Waiting for the run's first state...")
        self.stack.setCurrentWidget(self.empty)
        self.ground_map.clear("Waiting for the run's first state...", "")
        self.live_button.show()
        self._set_play_text()
        expected = feed.duration_s / feed.interval_used_s if feed.interval_used_s else 0.0
        live = LiveScene(scenario, feed, base_dir, max(2, round(_TRAIL_FRACTION * expected) + 1), self)
        live.started.connect(self._on_live_started)
        live.extended.connect(self._on_live_extended)
        live.failed.connect(self._on_failed)
        self.live_scene = live
        for earlier in [s for s in self._live_scenes if not s.is_active() and s.is_idle()]:
            earlier.deleteLater()  # an earlier run's, done
        self._live_scenes = [s for s in self._live_scenes if s.is_active() or not s.is_idle()] + [live]
        live.start()

    def is_live(self) -> bool:
        """A run is shown as it is computed."""
        return self._live is not None

    def end_live(self) -> None:
        """The live run stopped without a result to show (it failed): what
        was drawn stays, without the LIVE badge."""
        self._end_live()

    def _end_live(self) -> None:
        if self._live is None:
            return
        if self.live_scene is not None:
            self.live_scene.stop()  # a frame still being made is dropped
        self.live_scene = None
        self._live = None
        self._live_chunks = []
        self.following = False
        self.live_button.hide()
        self._set_live_badge()
        self._set_play_text()

    def _on_live_started(self, scene, payload: str) -> None:
        """The live run's first scene (gui.live_scene, from its worker)."""
        if self._live is None or self.sender() is not self.live_scene:  # an earlier live run's
            return
        self._sent = len(scene.times_s)
        self._live_chunks = []
        self._show_scene(scene, payload, ("", None))  # at its newest state
        self.targets.set_scene(scene, first=True)

    def _on_live_extended(self, scene, start: int, stop: int, frames: str) -> None:
        """The live scene with frames ``start`` to ``stop`` more (made in
        the worker, with their page data ``frames``): the slider, the time,
        the map and the page follow; nothing is computed here."""
        if self._live is None or self.sender() is not self.live_scene or self.scene is None:
            return
        self.scene = scene
        self._live_chunks.append((start, stop, frames))
        last = stop - 1
        self.slider.blockSignals(True)
        self.slider.setRange(0, last)
        if self.following:
            self.slider.setValue(last)
            self._sim_time = float(scene.times_s[last])
            self._update_time_label(last)
        self.slider.blockSignals(False)
        self.ground_map.extend(scene, start, stop)
        self.targets.set_scene(scene)
        if self.following:
            self.ground_map.set_frame(last, True)
        self._send_live_frames()

    def _send_live_frames(self) -> None:
        """The frames the page does not have yet: the worker's data, as made."""
        if self.scene is None or not self._page_ready or not self._scene_sent:
            return
        follow = json.dumps(self._live is not None and self.following)
        while self._live_chunks:
            start, stop, frames = self._live_chunks.pop(0)
            if stop <= self._sent:  # already in the scene the page loaded
                continue
            self._do("append", frames, follow)
            self._sent = stop

    def go_live(self) -> None:
        """Back to the newest state of the run being computed (End)."""
        if self._live is None or self.scene is None:
            return
        self._timer.stop()
        self.following = True
        self.show_frame(len(self.scene.times_s) - 1)
        self._sim_time = float(self.scene.times_s[-1])
        self._set_play_text()
        self._set_live_badge()
        self._send_playback()

    def _leave_live(self) -> None:
        """The user moved away from the newest state (the run goes on)."""
        if self.following:
            self.following = False
            self._set_live_badge()

    def _set_live_badge(self) -> None:
        self.live_button.setEnabled(self._live is not None and not self.following)
        self._call("setLive", json.dumps(self._live is not None and self.following))
        self.ground_map.set_live(self._live is not None and self.scene is not None, self.following)

    def _build(self) -> None:
        scenario, result, base_dir = self._run
        builder = SceneBuilder(scenario, result, base_dir)  # no parent (K-44, background_threads.start_detached)
        builder.built.connect(self._on_built)
        builder.failed.connect(self._on_failed)
        connect_while_alive(builder.finished, self._builder_done, sender=builder)
        self._builder = builder
        start_detached(builder)

    def _builder_done(self, builder) -> None:
        if self._builder is builder:
            self._builder = None

    def wait_for_worker(self) -> None:
        """Let a scene still being built finish (closing the window)."""
        if self._builder is not None:
            self._builder.wait()
        for builder in list(self._temperature_builders):
            builder.wait()
        self._end_live()
        for live in self._live_scenes:
            live.wait()
        self._live_scenes = []
        self.targets.wait()
        self.ground_map.wait()

    def _on_failed(self, message: str) -> None:
        self.empty.set_text("The 3D view could not be built", message)
        self.stack.setCurrentWidget(self.empty)
        self.ground_map.clear("The map could not be built", message)

    def _on_built(self, scene, payload: str) -> None:
        if self._run is None:
            return
        self._run = None
        restore, self._restore = self._restore, None
        self._show_scene(scene, payload, restore)

    def _show_scene(self, scene, payload: str, restore=None) -> None:
        """Show ``scene`` (its page data ``payload``); ``restore``: the view
        (its text) and time [s] (None: the end) a live run was shown in,
        kept with the camera where it was. Without it, the view starts at
        the time cursor, when another view has set one."""
        self.scene = scene
        self._payload = payload
        self._scene_sent = False
        times = scene.times_s
        self.slider.blockSignals(True)
        self.slider.setRange(0, len(times) - 1)
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self._sim_time = float(times[0])
        duration = float(times[-1] - times[0])  # [s]
        if self._live is not None and self._live.duration_s > 0.0:  # a live run: the speed for its whole Duration
            duration = self._live.duration_s
        self.speed_combo.blockSignals(True)
        self.speed_combo.setCurrentIndex(_speed_index(duration))
        self.speed_combo.blockSignals(False)
        self.view_combo.blockSignals(True)
        self.view_combo.clear()
        for text, spec in views(scene):
            self.view_combo.addItem(text, spec)
        if self.view_combo.currentIndex() < 0 and self.view_combo.count():
            self.view_combo.setCurrentIndex(0)  # with a placeholder, Qt picks no first entry by itself
        self.values_menu.set_crafts([craft.name for craft in scene.crafts])
        if restore is not None:
            index = self.view_combo.findText(restore[0])
            if index >= 0:
                self.view_combo.setCurrentIndex(index)
                self._load_options = {"keepCamera": True}
            frame = len(times) - 1 if restore[1] is None else int(np.argmin(np.abs(times - restore[1])))
            self.slider.blockSignals(True)
            self.slider.setValue(frame)
            self.slider.blockSignals(False)
            self._sim_time = float(times[frame])
        elif self._live is None and self._time_cursor is not None and self._time_cursor.time_s is not None:
            self._sim_time = float(self._time_cursor.time_s)  # [s] picked in another view before this one was built
            self.slider.blockSignals(True)
            self.slider.setValue(int(np.argmin(np.abs(times - self._sim_time))))
            self.slider.blockSignals(False)
        self.view_combo.blockSignals(False)
        self._show_scale_note()
        self._update_time_label(self.slider.value())
        self._set_controls_enabled(True)
        self._temperatures = None  # made again for this scene's frames
        self._on_colour_mode()
        live = self._live is not None
        self.ground_map.set_scene(scene, live=live, following=live and self.following)
        self.ground_map.set_frame(self.slider.value())
        if self._globe_shown():
            self._ensure_view()
            self.stack.setCurrentWidget(self.globe)
            self._send_scene()
        else:
            self.empty.set_text("The run is shown here.")

    def _show_scale_note(self) -> None:
        scene = self.scene
        if scene is None:
            return
        spec = self.view_combo.currentData() or {"mode": "orbit"}
        helps = True  # the line says what the view itself does not
        if spec["mode"] in ("orbit", "earth"):
            factors = [max(1.0, _ORBIT_CRAFT_FRACTION * scene.extent_km / craft.size_km) for craft in scene.crafts]
            helps = max(factors) > 1.0
            text = (f"Not to scale: spacecraft drawn {min(factors):,.0f}× larger than they are, so that you can "
                    "see them." if helps else "Everything at its true size.")
            if spec["mode"] == "earth":
                text += " The camera turns with the Earth."
        elif spec["mode"] == "follow":
            text = ("True size, centred on the spacecraft. Body axes: x red, y green, z blue; arrows to the Sun, "
                    "to nadir and along the velocity.")
        else:  # from the spacecraft: its name says so
            helps = False
            text = "True size, from the spacecraft: " + self.view_combo.currentText().split(" ", 2)[-1] + "."
        short, full = grouped_notes([n for n in scene.notes if n])
        self._scale_note_helps = helps
        self.scale_note.setText("  ·  ".join([text] + short))
        self.scale_note.setToolTip("\n".join([text] + full))
        self.scale_note.setVisible(helps and self._layout != "map")

    # -- the page, or the C++ view -------------------------------------------------
    def _ensure_view(self) -> None:
        if self.globe is not None:
            return
        if native_view3d.library():
            self.native = native_view3d.NativeMissionView(ASSETS, self)
            self.globe = self.native.widget
            self.native.reduced.connect(self._on_reduced)
            self.native.details.connect(self._keep_details)
            self.stack.addWidget(self.globe)
            self._on_loaded(True)
            state = self.native.state()
            if state["software"]:
                self._on_reduced(True)
            return
        from . import webengine_setup  # noqa: F401 -- the Chromium flags, before QtWebEngine is imported

        webengine_setup.guard_profile()  # the app's own pages only (docs/reference/network.md)
        from PySide6.QtWebEngineWidgets import QWebEngineView

        self.web_view = self.globe = QWebEngineView()
        self.web_view.page().setBackgroundColor(QColor(SPACE_COLOUR))
        self.stack.addWidget(self.web_view)
        self.web_view.loadFinished.connect(self._on_loaded)
        self.web_view.titleChanged.connect(self._on_page_title)
        self.web_view.load(QUrl.fromLocalFile(str(PAGE)))

    def _do(self, what: str, *values: str) -> None:
        """Do ``what`` (a function of ``mission_view.js``, or the C++ view's
        of the same name) with ``values``, each a JSON text."""
        if self.native is not None:
            self.native.do(what, *values)
        else:
            self.web_view.page().runJavaScript(f"MV.{what}({', '.join(values)});")

    def _call(self, what: str, *values: str) -> None:
        """:meth:`_do` once the view shows the scene (else it is sent with
        the scene: the view, frame and toggles are re-sent)."""
        if self.globe is not None and self._page_ready and self._scene_sent:
            self._do(what, *values)

    def take_picture(self, frame: int, done) -> None:
        """Draw frame ``frame`` and give it to ``done`` as the bytes of a
        PNG file, without the time and the names; None: nothing was drawn."""
        if self.native is not None:
            QTimer.singleShot(0, self, lambda: done(self.native.picture(frame) or None))
        elif self.globe is not None and self._page_ready and self._scene_sent:
            self.web_view.page().runJavaScript(f"MV.snapshot({frame})", 0, lambda url: done(_png_of(url)))

    def _on_loaded(self, ok: bool) -> None:
        self._page_ready = bool(ok)
        if not self._page_ready:
            return
        self._do("setStyle", json.dumps(mission_view_style(current_theme())))
        self._do("configure", json.dumps({"reduce_above_ms": _REDUCE_ABOVE_MS}))
        for key, action in self.toggle_actions.items():
            self._do("setToggle", json.dumps(key), json.dumps(action.isChecked()))
        if self.native is not None:
            for key, on in self.values_menu.details.items():
                self._do("setToggle", json.dumps(key), json.dumps(on))
        if _settings().contains(f"{_SETTINGS_GROUP}/reduced"):  # the user's own choice, over the page's
            self._send_quality(self.quality_action.isChecked())
        self._send_scene()

    def _send_quality(self, reduced: bool) -> None:
        self._do("configure", json.dumps({"auto_quality": False}))
        self._do("setQuality", json.dumps("reduced" if reduced else "full"))

    def _send_scene(self) -> None:
        """The scene, its view, frame and playback, once the page is ready."""
        if not self._page_ready or self._payload is None or self._scene_sent:
            return
        self._scene_sent = True
        options, self._load_options = self._load_options, {}
        self._do("load", self._payload, json.dumps(options))
        if not options.get("keepCamera"):  # else the page keeps its view and camera
            self._do("setView", json.dumps(self.view_combo.currentData() or {"mode": "orbit"}))
        self._send_values()
        self._send_targets()
        self._do("setFrame", str(self.slider.value()))
        if self._temperatures is not None:
            self._do("setTemperatures", self._temperatures[1])
        self._send_playback()
        self._set_live_badge()
        self._send_live_frames()  # a live run's frames made while the page loaded

    def _send_targets(self) -> None:
        """The targets, to the C++ view (the web page has none)."""
        if self.native is not None:
            self._call("setTargets", self.targets.script())

    def _send_playback(self) -> None:
        speed = None if self._live is not None and self.following else self.speed_combo.currentData()
        self._call("setPlayback", json.dumps({"speed": _speed_text(int(speed)) if speed else "",
                                              "playing": self.is_playing()}))

    def _on_page_title(self, title: str) -> None:
        """The page's title says that it chose reduced quality by itself."""
        if title in ("mv:reduced-auto", "mv:reduced-software"):
            self._on_reduced(title == "mv:reduced-software")

    def _on_reduced(self, software: bool) -> None:
        """The view chose reduced quality by itself (a software renderer, or
        slow frames), unless the user chose in the menu."""
        chosen = _settings().contains(f"{_SETTINGS_GROUP}/reduced")  # a choice made in the menu is kept
        if not (software and chosen) and not self.quality_action.isChecked():
            self.quality_action.blockSignals(True)
            self.quality_action.setChecked(True)
            self.quality_action.blockSignals(False)

    def _on_toggle(self, key: str, on: bool) -> None:
        _settings().setValue(f"{_SETTINGS_GROUP}/{key}", bool(on))
        if self._page_ready:
            self._do("setToggle", json.dumps(key), json.dumps(bool(on)))
            if key in VALUE_TOGGLES:
                self._tick_details()

    def _on_quality(self, reduced: bool) -> None:
        _settings().setValue(f"{_SETTINGS_GROUP}/reduced", bool(reduced))
        if self._page_ready:
            self._send_quality(reduced)

    def _on_theme_changed(self, mode: str) -> None:
        """Restyle the page (no reload: the textures and the scene stay)."""
        if self._page_ready:
            self._do("setStyle", json.dumps(mission_view_style(mode)))

    # -- playback ------------------------------------------------------------------
    def toggle_play(self) -> None:
        """Play or pause; while a run is shown live, Pause stays where it
        is (the run goes on) and Play goes on from there to the newest state."""
        if self._timer.isActive() or (self._live is not None and self.following):
            self.pause()
        elif self.scene is not None:
            if self._live is not None and self.slider.value() >= self.slider.maximum():
                self.go_live()
                return
            if self.slider.value() >= self.slider.maximum():
                self._sim_time = float(self.scene.times_s[0])
            self._timer.start()
            self._set_play_text()
            self._send_playback()

    def pause(self) -> None:
        was_playing = self._timer.isActive() or (self._live is not None and self.following)
        self._timer.stop()
        self._leave_live()
        self._set_play_text()
        if was_playing:
            self._send_playback()
            self._move_cursor()

    def _set_play_text(self) -> None:
        playing = self._timer.isActive() or (self._live is not None and self.following)
        self.play_button.setText("Pause" if playing else "Play")
        self.play_button.setToolTip("Pause (Space)" if playing else "Play the run (Space)")
        self.ground_map.set_playing(playing)

    def is_playing(self) -> bool:
        return self._timer.isActive()

    def _tick(self) -> None:
        times = self.scene.times_s
        self._sim_time += float(self.speed_combo.currentData()) * _TICK_MS / 1000.0
        if self._sim_time >= times[-1]:
            if self._live is not None:  # caught up with the run: follow it
                self.go_live()
                return
            self._sim_time = float(times[-1])
            self.show_frame(len(times) - 1)
            self.pause()
            return
        self.show_frame(int(np.searchsorted(times, self._sim_time)))

    def show_frame(self, frame: int) -> None:
        """Show frame ``frame`` (the slider follows)."""
        if self.scene is None:
            return
        frame = int(np.clip(frame, 0, len(self.scene.times_s) - 1))
        self.slider.blockSignals(True)
        self.slider.setValue(frame)
        self.slider.blockSignals(False)
        self._update_time_label(frame)
        self._call("setFrame", str(frame))
        self.ground_map.set_frame(frame, self._live is not None and self.following)

    def _on_slider(self, frame: int) -> None:
        if self.scene is None:
            return
        if self._live is not None:
            if frame >= self.slider.maximum() and not self._timer.isActive():
                self.go_live()
                return
            self._leave_live()
            self._set_play_text()
        self._sim_time = float(self.scene.times_s[frame])
        self._update_time_label(frame)
        self._call("setFrame", str(frame))
        self.ground_map.set_frame(frame, self._live is not None and self.following)
        if not self._timer.isActive():
            self._move_cursor()

    def _on_view(self, _index: int) -> None:
        spec = self.view_combo.currentData()
        if spec is None:
            return
        self._show_scale_note()
        self.values_menu.follow(spec.get("craft"))
        self._call("setView", json.dumps(spec))
        self._send_values()

    def _on_details(self, key: str, on: bool) -> None:
        """The menu opens or closes the section ``key`` of the values."""
        self._keep_details(key, on)
        if self.native is not None and self._page_ready:
            self._do("setToggle", json.dumps(key), json.dumps(on))

    def _keep_details(self, key: str, on: bool) -> None:
        """The section ``key`` was opened or closed: remembered for the next view."""
        _settings().setValue(f"{_SETTINGS_GROUP}/{key}", on)
        self.values_menu.set_details(key, on)
        self._tick_details()

    def _tick_details(self) -> None:
        """The menu's Every value, for the sections that the card has in this run."""
        values = self.native.state()["values"] if self.native is not None else None
        if values:  # none before the first scene
            self.values_menu.tick_details([sheet["details"] for sheet in values["sheets"]])

    def _send_values(self) -> None:
        """Whose values the C++ view shows, and what their attitude is measured from."""
        if self.native is not None:
            self._call("setValues", self.values_menu.choice())
            self._tick_details()

    def _on_values(self) -> None:
        _settings().setValue(f"{_SETTINGS_GROUP}/attitude_axes", self.values_menu.reference())
        self._send_values()

    def copy_values(self) -> None:
        """Show › Copy values: those of the frame shown, to the clipboard."""
        from .feedback import show_toast

        values = None if self.native is None else self.native.state()["values"]
        if copy_values(values, self.time_label.text(), self._shown_scenario):
            show_toast(self.window(), f"Copied the values of {values['craft']}")

    def _step_view(self, step: int) -> None:
        if self.view_combo.count() and self.view_combo.isEnabled():
            self.view_combo.setCurrentIndex((self.view_combo.currentIndex() + step) % self.view_combo.count())

    def _update_time_label(self, frame: int) -> None:
        if self.scene is None:
            self.time_label.clear()
            return
        seconds = float(self.scene.times_s[frame])
        moment = (self._epoch + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ") if self._epoch else ""
        self.time_label.setText(f"T+{_elapsed_text(seconds)}  {moment}")
        self.ground_map.set_time_text(self.time_label.text())
        self.targets.set_time(seconds)
        if self._temperatures is not None and not self._readouts_timer.isActive():
            self._readouts_timer.start()  # at most every _READOUTS_MS while playing

    # -- export frames (I42-20) ---------------------------------------------------------
    def export_frames(self) -> None:
        """Show › Export frames: ask for the span, the number of frames and
        the folder, then write them."""
        from .frame_export import ExportFramesDialog

        if self.scene is None or self.exporter is not None:
            return
        times = self.scene.times_s
        folder = str(_settings().value(f"{_SETTINGS_GROUP}/export_folder", str(file_places.home())))
        dialog = ExportFramesDialog(float(times[-1] - times[0]), len(times), folder, self)
        if dialog.exec() != ExportFramesDialog.DialogCode.Accepted:
            return
        start_s, end_s, count, chosen = dialog.choice()
        _settings().setValue(f"{_SETTINGS_GROUP}/export_folder", str(chosen))
        self.write_frames(start_s, end_s, count, chosen)

    def write_frames(self, start_s: float, end_s: float, count: int, folder: Path):
        """Write ``count`` frames from ``start_s`` to ``end_s`` [s from the
        run's start] into ``folder``; returns the :class:`FrameExporter`
        (its ``finished`` and ``failed`` say when it is done), or None
        without a scene."""
        from .feedback import show_toast
        from .frame_export import FrameExporter, frame_indices

        if self.scene is None or self.exporter is not None:
            return None
        self.pause()
        times = self.scene.times_s
        frames = frame_indices(times, times[0] + start_s, times[0] + end_s, count)
        named = getattr(self._shown_result, "scenario_name", "") or "frame"
        prefix = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in named)
        self.exporter = FrameExporter(self, frames, Path(folder), prefix, parent=self)

        def finished(paths: list) -> None:
            self.exporter = None
            if paths:
                show_toast(self.window(), f"Wrote {len(paths)} frame(s) to {Path(folder)}")

        def failed(message: str) -> None:
            self.exporter = None
            show_toast(self.window(), f"Export frames: {message}", kind="error")

        exporter = self.exporter
        exporter.finished.connect(finished)
        exporter.failed.connect(failed)
        exporter.start()
        return exporter

    def _set_controls_enabled(self, enabled: bool) -> None:
        for widget in (self.play_button, self.slider, self.speed_combo, self.view_combo, self.show_button):
            widget.setEnabled(enabled)
        self.colour_combo.setEnabled(enabled and self.colour_combo.count() > 1)
        if not enabled:
            self.time_label.clear()
            self.scale_note.clear()

    # -- temperatures (T-42) -------------------------------------------------------------
    def set_thermal(self, analysis, result=None) -> None:
        """The thermal analysis solved on ``result`` (Run › Thermal), or
        None. Its cases join the Colours list only when ``result`` is the
        run shown; any other analysis takes them away."""
        belongs = analysis is not None and result is not None and result is self._shown_result
        self.thermal = analysis if belongs else None
        current = self.colour_combo.currentText()
        self.colour_combo.blockSignals(True)
        self.colour_combo.clear()
        self.colour_combo.addItem(MODEL_COLOURS)
        if self.thermal is not None:
            self.colour_combo.addItems([_TEMPERATURE + case.name for case in self.thermal.cases])
        self.colour_combo.setCurrentIndex(max(self.colour_combo.findText(current), 0))
        self.colour_combo.blockSignals(False)
        self.colour_combo.setEnabled(self.scene is not None and self.colour_combo.count() > 1)
        self._temperatures = None
        self._on_colour_mode()

    def show_temperatures(self, case: str) -> bool:
        """Colour the spacecraft by ``case``'s temperatures (False: no such
        case solved on the run shown)."""
        index = self.colour_combo.findText(_TEMPERATURE + case)
        if index > 0:
            self.colour_combo.setCurrentIndex(index)
        return index > 0

    def temperature_case(self) -> str | None:
        """The case whose temperatures colour the spacecraft, or None."""
        text = self.colour_combo.currentText()
        return text[len(_TEMPERATURE):] if text.startswith(_TEMPERATURE) and self.thermal is not None else None

    def _on_colour_mode(self) -> None:
        self._temperature_number += 1
        case = self.temperature_case()
        if case is None or self.scene is None:
            self._temperatures = None
            self.temperature_bar.hide()
            self.readouts_card.hide()
            self._call("setTemperatures", "null")
            return
        if self._temperatures is not None and self._temperatures[0]["case"] == case:
            return
        self._follow_thermal_craft()
        settings = scale_settings()
        choice = (settings.bands, settings.palette, settings.fixed_range)
        builder = TemperatureFramesBuilder(self._temperature_number, self.scene, self.thermal, case,
                                           choice=choice)  # no parent
        builder.built.connect(self._on_temperatures_built)
        builder.failed.connect(self._on_temperatures_failed)
        connect_while_alive(builder.finished, self._temperature_builder_done, sender=builder)
        self._temperature_builders.add(builder)
        start_detached(builder)

    def _temperature_builder_done(self, builder) -> None:
        self._temperature_builders.discard(builder)

    def _on_temperatures_built(self, number: int, table, text: str) -> None:
        if number != self._temperature_number:
            return  # an older request's
        if table is None:
            self._temperatures = None
            self.temperature_bar.hide()
            self.readouts_card.hide()
            self._call("setTemperatures", "null")
            return
        self._temperatures = (table, text)
        self.temperature_bar.set_range(table["case"], table["low_c"], table["high_c"], table.get("scale"))
        self.temperature_bar.show()
        self._place_temperature_bar()
        self._update_readouts()
        self._call("setTemperatures", text)

    def _place_temperature_bar(self) -> None:
        """The colour bar in the view's top right corner, above the page,
        and the readouts under it (when on), as wide as there is room for."""
        bar = self.temperature_bar
        size = bar.sizeHint()
        bar.setGeometry(max(0, self.stack.width() - size.width() - SPACE["md"]), SPACE["md"], size.width(),
                        size.height())
        bar.raise_()
        card = self.readouts_card
        wanted = (self._temperatures is not None and bar.isVisibleTo(self)
                  and bar.readouts_button.isChecked())
        card.setVisible(wanted)
        if wanted:
            top = bar.geometry().bottom() + SPACE["sm"]
            width = min(_READOUTS_WIDTH_PX, max(0, self.stack.width() - 2 * SPACE["md"]))
            height = max(0, min(card.sizeHint().height(), self.stack.height() - top - SPACE["md"]))
            card.setGeometry(max(0, self.stack.width() - width - SPACE["md"]), top, width, height)
            card.raise_()

    def readout_snapshot(self):
        """The ``thermal_map.Snapshot`` of the case shown at the frame shown
        (None without temperatures)."""
        case_name = self.temperature_case()
        if case_name is None or self._temperatures is None or self.scene is None or self.thermal is None:
            return None
        from . import thermal_map

        case = self.thermal.case(case_name)
        frame = int(np.clip(self.slider.value(), 0, len(self.scene.times_s) - 1))
        index = thermal_map.index_at(case.time_s, float(self.scene.times_s[frame]))
        prepared = getattr(self.thermal, "prepared", None)
        return thermal_map.snapshot(case, index, prepared, getattr(case, "_sms_field", None))

    def _update_readouts(self) -> None:
        self.readouts.show_snapshot(self.readout_snapshot())
        self._place_temperature_bar()

    def _on_scale_changed(self) -> None:
        """The thermal viewer's bands, palette or range changed: the case
        shown is coloured again on them."""
        if self.temperature_case() is not None:
            self._temperatures = None
            self._on_colour_mode()

    def _follow_thermal_craft(self) -> None:
        """Temperatures are read on the spacecraft at its true size: from
        Whole orbit (where it is a dot) the view follows it (TC-05)."""
        spec = self.view_combo.currentData()
        if self.thermal is None or self.scene is None or (spec and spec.get("mode") != "orbit"):
            return
        craft = next((k for k, c in enumerate(self.scene.crafts) if c.name == self.thermal.spacecraft), None)
        if craft is None:
            return
        for index in range(self.view_combo.count()):
            data = self.view_combo.itemData(index)
            if data and data.get("mode") == "follow" and data.get("craft") == craft:
                self.view_combo.setCurrentIndex(index)
                return

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 -- Qt's name
        if watched is self.stack and event.type() in (QEvent.Type.Resize, QEvent.Type.ChildAdded):
            if self.temperature_bar.isVisibleTo(self):
                self._place_temperature_bar()
        elif watched is self.ground_map and event.type() == QEvent.Type.Show:
            self._build_if_wanted()  # the map shown in its own window: it needs the run too
        return super().eventFilter(watched, event)

    def _on_temperatures_failed(self, number: int, message: str) -> None:
        if number == self._temperature_number:
            self.temperature_bar.hide()
            self.readouts_card.hide()
            self.scale_note.setText(f"The temperatures could not be shown: {message}")

    # -- the shared time cursor --------------------------------------------------------
    def set_time_cursor(self, cursor) -> None:
        self._time_cursor = cursor
        cursor.changed.connect(self._on_cursor)

    def _move_cursor(self) -> None:
        if self._time_cursor is not None and self.scene is not None:
            self._following_cursor = True
            try:
                self._time_cursor.set_time(float(self.scene.times_s[self.slider.value()]))
            finally:
                self._following_cursor = False

    def _go_to_time(self, time_s: float) -> None:
        """A picture time of the targets' panel."""
        self.pause()
        if self._time_cursor is not None:
            self._time_cursor.set_time(time_s)
        self._on_cursor(time_s)

    def _on_cursor(self, time_s) -> None:
        if self._following_cursor or time_s is None or self.scene is None or self._timer.isActive():
            return
        self._leave_live()
        self._set_play_text()
        self._sim_time = float(time_s)
        self.show_frame(int(np.argmin(np.abs(self.scene.times_s - float(time_s)))))


def _png_of(data_url) -> bytes | None:
    """The PNG file in ``data_url`` (``MV.snapshot``'s answer), or None for
    no picture."""
    if not isinstance(data_url, str) or not data_url.startswith(_PNG_URL):
        return None
    return base64.b64decode(data_url[len(_PNG_URL):])


def _as_bool(value) -> bool:
    """A QSettings value (a bool, or "true"/"false" read back from the file)."""
    return value is True or str(value).lower() == "true"


def _speed_text(speed: int) -> str:
    if speed < 60:
        return f"{speed} s/s"
    if speed < 3600:
        return f"{speed // 60} min/s"
    if speed < 86400:
        return f"{speed // 3600} h/s"
    return f"{speed // 86400} d/s"


def _speed_index(duration_s: float) -> int:
    """The speed that plays the whole run in about 30 s."""
    wanted = duration_s / 30.0
    return int(np.argmin([abs(np.log(max(speed, 1e-9) / max(wanted, 1e-9))) for speed in SPEEDS]))


def _elapsed_text(seconds: float) -> str:
    whole = int(round(seconds))
    days, rest = divmod(whole, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    return (f"{days}d " if days else "") + f"{hours:02d}:{minutes:02d}:{secs:02d}"
