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

"""The 3D view of a spacecraft's model in the model editor: every visible
part as a shaded mesh in its colour, the body axes at point B and the
center of mass, in the body frame. Drag to turn it, scroll to zoom.
With the mounted equipment given, each item is drawn where it sits: a
field of view as a translucent cone along its boresight, a thruster's
plume as a cone along minus its boresight, and any other item as a
short line along its boresight.

A bar above the view (model editor review ME-05, ME-08) gives the six
standard views along the body axes and an isometric one (keys 1 to 7),
**Fit** (key F: the whole model in view, in the same direction) and the
**Display** menu: an orthographic projection, a wireframe of each part's
edges and the outward normals of the facets drag and solar radiation
pressure act on. The keys work while the view has the focus. The
**Tools** menu (the rest of slice S4) adds part labels (key L), a grid
in the body x-y plane (G), a section along a body axis that cuts the
parts at a plane the user moves, and move and turn handles on the
selected part (H): a click on a handle emits
:attr:`ModelViewWidget.handle_clicked` with what it does ("move +x",
"turn -z"), and the model editor moves or turns the part by the step the
row under the bar sets. **Larger view** (M) asks the editor to give the
view its whole window (:attr:`ModelViewWidget.larger_view_toggled`).
A click on a part emits :attr:`ModelViewWidget.part_picked` with its
name; the model editor selects it. On a temperature map, a click on an
element emits :attr:`ModelViewWidget.element_picked` with its index
(the thermal viewer pins its node, S4). A hidden part that is selected is
outlined by its bounding box.

:func:`model_figure` builds the Plotly figure (testable on its own); the
widget loads one page with the local plotly.js (offline, as the Results
tab does) and then updates it in place with ``Plotly.react``, so editing
a part does not reset the camera. The page reports clicks and camera
moves through its title, as the Results plots do (no QWebChannel in the
app): :data:`PICK_MESSAGE` and :data:`CAMERA_MESSAGE`, then the JSON
payload, a ``|`` and a counter.

Where the app has the C++ view (``gui.native_model_view``, decision
CPP-10), that draws the same figure and no page is made.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
from PySide6.QtCore import QSignalBlocker, Qt, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QImage, QKeySequence
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMenu, QToolButton, QVBoxLayout, QWidget

from .. import temp_folders
from . import native_view3d
from .background_threads import wait_for_pandas
from .flow_layout import FlowLayout
from .model_worker import BACKGROUND_TRIANGLES, SerialWorker, triangle_count
from .native_model_view import nice_step
from .widgets import precise_spin
from .results_widget import _plotlyjs_path
from .theme import SPACE, TOKENS, on_change, set_role
from .theme.palettes import AXIS_COLOURS
from .theme.plotly_template import scene_axis

logger = logging.getLogger(__name__)

_DIV_ID = "model-view"
# Body axes at B: x, y, z in the usual red, green, blue (identity, not state).
_AXIS_COLORS = AXIS_COLOURS
_OTHER_PARTS_OPACITY = 0.35  # [-] the parts not selected, while one is
_CONE_OPACITY = 0.22  # [-] a field of view or plume cone
_HIGHLIGHTED_CONE_OPACITY = 0.5  # [-] the selected item's
_CONE_SEGMENTS = 32  # [-] around a cone's rim
_CONE_LENGTH = 0.45  # [-] a cone's slant length, as a fraction of the model's largest size
_AXIS_LENGTH = 0.6  # [-] the drawn body axes, as a fraction of the model's largest size
# Plotly cuts a 3D label at the scene's box. With nothing but the axes drawn, an axis's label lay on the
# box's edges (its tip at the end of one range, at the start of the two others) and was cut ("_B", "y_";
# review ME-14): the scene reaches beyond the tips, and below zero on each axis, by these fractions.
_AXIS_LABEL_ROOM = 1.3  # [-] times the axis length, along each axis
_AXIS_LABEL_SIDE_ROOM = 0.2  # [-] times the axis length, below zero
_NORMAL_LENGTH = 0.25  # [-] a facet normal's arrow, as a fraction of the model's largest size
_NORMAL_HEAD = 0.3  # [-] the arrow head's length, as a fraction of the arrow's
_WIREFRAME_OPACITY = 0.12  # [-] a part's faces in the wireframe (kept, so a click still picks the part)
_MANY_TRACES = 40  # [-] above this many, the page's JSON text is written without Plotly's objects
_FEATURE_ANGLE_DEG = 1.0  # [deg] two triangles meeting at a smaller angle are one flat face: no edge drawn

# The Tools menu (S4): handles, grid and labels.
_HANDLE_GAP = 0.12  # [-] between a part's box and its move handle, as a fraction of the model's largest size
_HANDLE_LENGTH = 0.1  # [-] a move handle's cone, as a fraction of the model's largest size
_HANDLE_HALF_ANGLE_DEG = 20.0  # [deg]
_TURN_RING_SEGMENTS = 48  # [-] around a turn handle's ring
_LABEL_LIFT = 0.04  # [-] a part's label above its box, as a fraction of the model's largest size
HANDLES = tuple(f"{what} {sign}{axis}" for what in ("move", "turn") for axis in "xyz" for sign in "+-")

PICK_MESSAGE = "spacemissionstudio-pick:"
CAMERA_MESSAGE = "spacemissionstudio-camera:"
ELEMENT_MESSAGE = "spacemissionstudio-element:"  # a click on a temperature map: the vertex clicked (S4)
HANDLE_MESSAGE = "spacemissionstudio-handle:"  # a click on a move or turn handle: one of HANDLES

# The standard views: (from, up) in the body frame; the camera looks from "from" towards the model's
# centre. The six along the body axes, then the isometric one (Plotly's own starting direction).
STANDARD_VIEWS = {
    "+x": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "-x": ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
    "+y": ((0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
    "-y": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
    "+z": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
    "-z": ((0.0, 0.0, -1.0), (0.0, 1.0, 0.0)),
    "iso": ((1.0, 1.0, 1.0), (0.0, 0.0, 1.0)),
}
# Plotly's eye distance (scene units: the model's box is about 1 across) that shows the whole model: the
# length of its default eye (1.25, 1.25, 1.25).
FIT_DISTANCE = float(np.linalg.norm([1.25, 1.25, 1.25]))  # [-]


def _mesh(**says) -> dict:
    """A ``Mesh3d`` trace as Plotly writes it."""
    return {"type": "mesh3d", **says}


def _scatter(**says) -> dict:
    """A ``Scatter3d`` trace as Plotly writes it."""
    return {"type": "scatter3d", **says}


def plotly_figure(spec: dict) -> go.Figure:
    """The Plotly figure of a view's description. Not validated: its keys
    are known, and checking them took longer than drawing the model."""
    wait_for_pandas()  # plotly reads pandas; a batch's worker may be importing it (SRelD K-44)
    return go.Figure(spec, _validate=False)


def _page_json(spec: dict) -> str:
    """The JSON text of :func:`plotly_figure`. That of many traces is
    written without making the figure: its objects took ten times as long
    as the text for a satellite of 240 parts. A few large ones are quicker
    as a figure, which packs their numbers."""
    if len(spec["data"]) <= _MANY_TRACES:
        return plotly_figure(spec).to_json()
    wait_for_pandas()
    look = pio.templates[pio.templates.default] if pio.templates.default else None  # what a figure starts with
    layout = spec["layout"] if look is None else {"template": look, **spec["layout"]}
    return pio.json.to_json_plotly({**spec, "layout": layout})


def _rgb(color) -> str:
    r, g, b = (int(round(255 * float(c))) for c in color)
    return f"rgb({r},{g},{b})"


def cone_mesh(apex, axis, half_angle_deg: float, slant_m: float,
          segments: int = _CONE_SEGMENTS) -> tuple[np.ndarray, np.ndarray]:
    """``(vertices, triangles)`` of a cone with its apex at ``apex``, about
    the unit ``axis``, of half-angle ``half_angle_deg`` (up to 180: a
    field of view wider than a hemisphere opens backwards) and slant
    length ``slant_m``: the apex, then the rim, then the rim's centre."""
    apex = np.asarray(apex, dtype=float)
    axis = np.asarray(axis, dtype=float)
    axis = axis / np.linalg.norm(axis)
    helper = np.array([1.0, 0.0, 0.0]) if abs(axis[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(axis, helper)
    u /= np.linalg.norm(u)
    w = np.cross(axis, u)
    half = np.radians(min(max(float(half_angle_deg), 0.0), 180.0))
    centre = apex + slant_m * np.cos(half) * axis
    radius = slant_m * np.sin(half)
    angles = np.linspace(0.0, 2.0 * np.pi, segments, endpoint=False)
    rim = centre + radius * (np.outer(np.cos(angles), u) + np.outer(np.sin(angles), w))
    vertices = np.vstack([apex, rim, centre])
    k = np.arange(segments)
    side = np.column_stack([np.zeros(segments, int), 1 + k, 1 + (k + 1) % segments])
    cap = np.column_stack([np.full(segments, segments + 1), 1 + (k + 1) % segments, 1 + k])
    return vertices, np.vstack([side, cap])


def _item_traces(items, highlight: str | None, slant_m: float) -> list:
    """The cones and lines of the mounted ``items`` (``MountedItem``)."""
    traces = []
    for item in items:
        if item.position_b_m is None or item.boresight_b is None:
            continue
        chosen = item.name == highlight
        opacity = _HIGHLIGHTED_CONE_OPACITY if chosen else _CONE_OPACITY
        p, b = np.asarray(item.position_b_m, dtype=float), np.asarray(item.boresight_b, dtype=float)
        cones = []
        if item.field_of_view_deg is not None:
            cones.append((b, 0.5 * float(item.field_of_view_deg), TOKENS["accent"], "field of view"))
        if item.plume_half_angle_deg is not None:
            cones.append((-b, float(item.plume_half_angle_deg), TOKENS["status.caution"], "plume"))
        for axis, half, color, what in cones:
            v, t = cone_mesh(p, axis, half, slant_m)
            traces.append(_mesh(x=v[:, 0], y=v[:, 1], z=v[:, 2], i=t[:, 0], j=t[:, 1], k=t[:, 2],
                                name=f"{item.name} {what}", color=color, opacity=opacity, flatshading=True,
                                hovertemplate=f"{item.name}: {what} ({2.0 * half if what == 'field of view' else half:g}°"
                                f"{'' if what == 'field of view' else ' half-angle'})<extra></extra>"))
        end = p + 0.5 * slant_m * b
        traces.append(_scatter(x=[p[0], end[0]], y=[p[1], end[1]], z=[p[2], end[2]], mode="lines+markers",
                               name=item.name, line={"color": TOKENS["text.primary"], "width": 6 if chosen else 3},
                               marker={"size": [5 if chosen else 3, 0], "color": TOKENS["text.primary"]},
                               hovertemplate=f"{item.name} ({item.kind})<extra></extra>"))
    return traces


def camera_for_view(name: str) -> dict:
    """The Plotly camera of the standard view ``name`` (a key of
    :data:`STANDARD_VIEWS`): from that direction, at :data:`FIT_DISTANCE`,
    looking at the model's centre."""
    direction, up = STANDARD_VIEWS[name]
    return _camera(direction, up)


def fitted_camera(camera: dict | None) -> dict:
    """``camera`` (a Plotly camera; ``None``: Plotly's starting one) moved
    so the whole model is in view: the same direction and up, at
    :data:`FIT_DISTANCE`, looking at the model's centre."""
    camera = camera or {}
    eye = camera.get("eye") or {"x": 1.25, "y": 1.25, "z": 1.25}
    up = camera.get("up") or {"x": 0.0, "y": 0.0, "z": 1.0}
    return _camera([eye.get(k, 0.0) for k in "xyz"], [up.get(k, 0.0) for k in "xyz"])


def _camera(direction, up) -> dict:
    direction = np.asarray(direction, dtype=float)
    length = float(np.linalg.norm(direction))
    if not np.isfinite(length) or length == 0.0:
        direction, length = np.array([1.0, 1.0, 1.0]), float(np.sqrt(3.0))
    eye = FIT_DISTANCE * direction / length
    up = np.asarray(up, dtype=float)
    if not np.all(np.isfinite(up)) or np.linalg.norm(np.cross(up, eye)) < 1e-9 * max(np.linalg.norm(up), 1e-300):
        up = np.array([0.0, 1.0, 0.0]) if abs(eye[2]) > abs(eye[1]) else np.array([0.0, 0.0, 1.0])
    return {"eye": dict(zip("xyz", (float(v) for v in eye))), "up": dict(zip("xyz", (float(v) for v in up))),
            "center": {"x": 0.0, "y": 0.0, "z": 0.0}}


def feature_edges(vertices, triangles, angle_deg: float = _FEATURE_ANGLE_DEG) -> np.ndarray:
    """The edges a wireframe draws, as ``(n, 2, 3)`` end points: where the
    mesh ends (an edge of one triangle) or bends by more than
    ``angle_deg``. The diagonals that split a flat face into triangles are
    left out. Vertices at the same place count as one (an imported mesh
    often repeats them per face)."""
    v = np.asarray(vertices, dtype=float)
    t = np.asarray(triangles, dtype=int).reshape(-1, 3)
    if len(t) == 0:
        return np.zeros((0, 2, 3))
    points, canonical = np.unique(np.round(v, 9), axis=0, return_inverse=True)
    tc = canonical.ravel()[t]
    normals = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    lengths = np.linalg.norm(normals, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        units = normals / lengths[:, None]  # NaN for a degenerate triangle: its edges are never a bend
    edges = np.sort(np.concatenate([tc[:, [0, 1]], tc[:, [1, 2]], tc[:, [2, 0]]]), axis=1)
    owners = np.tile(np.arange(len(t)), 3)
    keys, inverse, counts = np.unique(edges, axis=0, return_inverse=True, return_counts=True)
    inverse = inverse.ravel()
    order = np.argsort(inverse, kind="stable")
    starts = np.searchsorted(inverse[order], np.arange(len(keys)))
    first = owners[order[starts]]
    second = owners[order[np.minimum(starts + 1, len(order) - 1)]]
    with np.errstate(invalid="ignore"):
        bend = np.einsum("ij,ij->i", units[first], units[second]) < np.cos(np.radians(angle_deg))
    keep = keys[(counts != 2) | ((counts == 2) & bend)]
    keep = keep[keep[:, 0] != keep[:, 1]]
    return points[keep]


def _segments_xyz(segments: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """x, y, z of ``(n, 2, 3)`` segments as one line trace: each segment's
    two ends, then a gap (NaN)."""
    gaps = np.full((len(segments), 1, 3), np.nan)
    points = np.concatenate([segments, gaps], axis=1).reshape(-1, 3)
    return points[:, 0], points[:, 1], points[:, 2]


def _box_edges(lower, upper) -> np.ndarray:
    """The 12 edges of the box from ``lower`` to ``upper``, ``(12, 2, 3)``."""
    corners = np.array([[(lower, upper)[i >> k & 1][k] for k in range(3)] for i in range(8)], dtype=float)
    pairs = [(i, i | 1 << k) for i in range(8) for k in range(3) if not i >> k & 1]
    return np.array([[corners[a], corners[b]] for a, b in pairs])


def _normal_traces(faces, length_m: float) -> list:
    """The outward normal of each facet (``model3d.shapes.Face``) as an
    arrow from its centroid, ``length_m`` long: one line trace (hover:
    face, area, normal) and one mesh of arrow heads."""
    if not faces:
        return []
    color = TOKENS["text.secondary"]
    starts = np.array([np.asarray(f.centroid_m, dtype=float) for f in faces])
    normals = np.array([np.asarray(f.normal, dtype=float) for f in faces])
    tips = starts + length_m * normals
    x, y, z = _segments_xyz(np.stack([starts, tips], axis=1))
    text = []
    for face, n in zip(faces, normals):
        label = (f"{face.name}<br>area {face.area_m2:.4g} m²<br>"
                 f"normal [{n[0]:.3g}, {n[1]:.3g}, {n[2]:.3g}]")
        text += [label, label, ""]
    traces = [_scatter(x=x, y=y, z=z, mode="lines", name="facet normals", text=text,
                       line={"color": color, "width": 4}, hovertemplate="%{text}<extra></extra>")]
    vertices, triangles = [], []
    for tip, n in zip(tips, normals):
        v, t = cone_mesh(tip, -n, 20.0, _NORMAL_HEAD * length_m, segments=8)
        triangles.append(t + sum(len(w) for w in vertices))
        vertices.append(v)
    v, t = np.vstack(vertices), np.vstack(triangles)
    traces.append(_mesh(x=v[:, 0], y=v[:, 1], z=v[:, 2], i=t[:, 0], j=t[:, 1], k=t[:, 2],
                        name="facet normal heads", color=color, flatshading=True, hoverinfo="skip"))
    return traces


def _grid_traces(box, size_m: float) -> list:
    """Lines every :func:`nice_step` in the body x-y plane (z = 0, through
    point B) over the model's box and one step beyond, and the spacing as a
    label at its corner."""
    step = nice_step(size_m)
    low = np.floor((box[0][:2] if box is not None else np.array([-0.5, -0.5])) / step) * step - step
    high = np.ceil((box[1][:2] if box is not None else np.array([0.5, 0.5])) / step) * step + step
    xs = np.arange(low[0], high[0] + 0.5 * step, step)
    ys = np.arange(low[1], high[1] + 0.5 * step, step)
    segments = [[[x, low[1], 0.0], [x, high[1], 0.0]] for x in xs] + [[[low[0], y, 0.0], [high[0], y, 0.0]] for y in ys]
    x, y, z = _segments_xyz(np.asarray(segments, dtype=float))
    color = TOKENS["text.secondary"]
    return [_scatter(x=x, y=y, z=z, mode="lines", name="grid", line={"color": color, "width": 1},
                     opacity=0.5, hoverinfo="skip"),
            _scatter(x=[high[0]], y=[low[1]], z=[0.0], mode="text", name="grid spacing",
                     text=[f"grid {step:g} m"], textposition="bottom left", textfont={"color": color},
                     hoverinfo="skip")]


def _label_trace(derived) -> list:
    """Each shown part's name above the middle of its box."""
    x, y, z, text = [], [], [], []
    box = derived.bounds()
    lift = _LABEL_LIFT * (float(np.max(box[1] - box[0])) if box is not None else 1.0)  # [m]
    for part in derived.parts:
        if not part.visible or part.mesh is None or len(part.mesh.triangles) == 0:
            continue
        low, high = part.mesh.vertices.min(axis=0), part.mesh.vertices.max(axis=0)
        x.append(0.5 * (low[0] + high[0]))
        y.append(0.5 * (low[1] + high[1]))
        z.append(high[2] + lift)
        text.append(part.name)
    if not text:
        return []
    return [_scatter(x=x, y=y, z=z, mode="text", name="part labels", text=text, textposition="top center",
                     textfont={"color": TOKENS["text.primary"]}, hoverinfo="skip")]


def _handle_traces(vertices, size_m: float) -> list:
    """Move handles (a cone along each body axis, both ways, beyond the
    part's box) and turn handles (a ring about each body axis with a
    marker at each end of a quarter of it) on the part whose mesh has
    ``vertices``. Each cone carries ``meta = {"handle": "move +x"}``,
    each ring marker ``customdata`` "turn +x" or "turn -x"; a click
    reports it (:data:`HANDLE_MESSAGE`)."""
    low, high = vertices.min(axis=0), vertices.max(axis=0)
    centre = 0.5 * (low + high)
    half = 0.5 * (high - low)
    gap, length = _HANDLE_GAP * size_m, _HANDLE_LENGTH * size_m  # [m]
    traces = []
    for index, (axis, color) in enumerate(zip("xyz", _AXIS_COLORS)):
        unit = np.zeros(3)
        unit[index] = 1.0
        for sign, word in ((1.0, "+"), (-1.0, "-")):
            base = centre + sign * (half[index] + gap) * unit
            v, t = cone_mesh(base + sign * length * unit, -sign * unit, _HANDLE_HALF_ANGLE_DEG, length, segments=12)
            handle = f"move {word}{axis}"
            traces.append(_mesh(x=v[:, 0], y=v[:, 1], z=v[:, 2], i=t[:, 0], j=t[:, 1], k=t[:, 2],
                                name=f"handle {handle}", color=color, flatshading=True,
                                meta={"handle": handle}, hovertemplate=f"Move along {word}{axis}<extra></extra>"))
        others = [k for k in range(3) if k != index]
        radius = float(np.linalg.norm(half[others])) + gap  # [m] the ring clears the part
        angles = np.linspace(0.0, 2.0 * np.pi, _TURN_RING_SEGMENTS + 1)
        ring = np.tile(centre, (len(angles), 1))
        ring[:, others[0]] += radius * np.cos(angles)
        ring[:, others[1]] += radius * np.sin(angles)
        traces.append(_scatter(x=ring[:, 0], y=ring[:, 1], z=ring[:, 2], mode="lines", name=f"turn ring {axis}",
                               line={"color": color, "width": 2}, opacity=0.6, hoverinfo="skip"))
        # A positive turn about +axis takes others[0] towards others[1]: its marker at 45 deg, the other at -45.
        ends = np.tile(centre, (2, 1))
        for row, angle in enumerate((np.pi / 4.0, -np.pi / 4.0)):
            ends[row, others[0]] += radius * np.cos(angle)
            ends[row, others[1]] += radius * np.sin(angle)
        traces.append(_scatter(x=ends[:, 0], y=ends[:, 1], z=ends[:, 2], mode="markers+text",
                               name=f"handle turn {axis}", text=["+", "\u2212"], textposition="top center",
                               customdata=[f"turn +{axis}", f"turn -{axis}"], textfont={"color": color},
                               marker={"size": 5, "color": color, "symbol": "circle"},
                               hovertemplate=f"Turn about {axis} (%{{text}})<extra></extra>"))
    return traces


def _sectioned(vertices, triangles, section):
    """``(vertices, triangles, outline)`` of a mesh cut by ``section``
    (``(axis, offset_m, keep_above)``, or None for the whole mesh)."""
    if section is None:
        return vertices, triangles, None
    from ..model3d.section import clip

    cut = clip(vertices, triangles, *section)
    return cut.vertices, cut.triangles, cut.outline


TEMPERATURE_SCALE = "Plasma"  # cold blue to hot yellow, sequential and perceptually uniform (theme.palettes, UXP-6)
_NO_TEMPERATURE_COLOR = "rgb(160,160,160)"  # a part in no thermal node


def temperature_color(value_c: float, low_c: float, high_c: float) -> str:
    """The colour of ``value_c`` on :data:`TEMPERATURE_SCALE` over
    ``[low_c, high_c]``."""
    from plotly.colors import sample_colorscale

    fraction = 0.5 if high_c <= low_c else min(max((value_c - low_c) / (high_c - low_c), 0.0), 1.0)
    return sample_colorscale(TEMPERATURE_SCALE, [fraction])[0]


def _temperature_scale() -> list:
    """:data:`TEMPERATURE_SCALE` as its colours: plotly.js does not know its name."""
    from plotly.colors import get_colorscale

    return [list(stop) for stop in get_colorscale(TEMPERATURE_SCALE)]


def _part_traces(derived, selected: str | None, temperatures: dict | None, scale: tuple, wireframe: bool,
                 section: tuple | None) -> list:
    """The parts of :func:`model_figure`: each shown part's mesh (cut at
    ``section`` with its outline), its edges in ``wireframe``, and the
    dashed box of a hidden part that is ``selected``."""
    low, high = scale
    traces = []
    for part in derived.parts:
        if part.mesh is None or len(part.mesh.triangles) == 0:
            continue
        v, t = part.mesh.vertices, part.mesh.triangles
        if part.visible and section is not None:
            v, t, outline = _sectioned(v, t, section)
            if len(outline):
                x, y, z = _segments_xyz(outline)
                traces.append(_scatter(x=x, y=y, z=z, mode="lines", name=f"{part.name} section",
                                       line={"color": TOKENS["text.primary"], "width": 3}, hoverinfo="skip"))
            if len(t) == 0:
                continue
        if not part.visible:
            if part.name == selected:  # selected but hidden: its outline, so the selection shows (ME-08)
                x, y, z = _segments_xyz(_box_edges(v.min(axis=0), v.max(axis=0)))
                traces.append(_scatter(x=x, y=y, z=z, mode="lines", name=f"{part.name} (hidden)",
                                       line={"color": TOKENS["text.primary"], "width": 3, "dash": "dash"},
                                       hovertemplate=f"{part.name} (hidden)<extra></extra>"))
            continue
        chosen = selected in (None, part.name)
        opacity = 1.0 if chosen else _OTHER_PARTS_OPACITY
        color, hover = _rgb(part.color), part.name
        if temperatures is not None:
            value = temperatures.get(part.name)
            color = _NO_TEMPERATURE_COLOR if value is None else temperature_color(value, low, high)
            hover = part.name if value is None else f"{part.name}: {value:.1f} °C"
        traces.append(_mesh(x=v[:, 0], y=v[:, 1], z=v[:, 2], i=t[:, 0], j=t[:, 1], k=t[:, 2],
                            name=part.name, color=color,
                            opacity=_WIREFRAME_OPACITY if wireframe else opacity, flatshading=True,
                            hovertemplate=f"{hover}<extra></extra>", meta={"part": part.name},
                            lighting={"ambient": 0.45, "diffuse": 0.8, "specular": 0.1}))
        if wireframe:
            x, y, z = _segments_xyz(feature_edges(v, t))
            traces.append(_scatter(x=x, y=y, z=z, mode="lines", name=f"{part.name} edges", opacity=opacity,
                                   line={"color": color, "width": 4 if selected == part.name else 2},
                                   hoverinfo="skip"))
    return traces


def model_spec(derived, selected: str | None = None, items=(), highlight: str | None = None,
                 temperatures: dict | None = None, *, camera: dict | None = None, orthographic: bool = False,
                 wireframe: bool = False, normals: bool = False, revision: int = 0,
                 measurement=None, labels: bool = False, grid: bool = False, section: tuple | None = None,
                 handles: bool = False) -> dict:
    """The figure (as Plotly writes it) for a :class:`~spacemissionstudio.model3d.model.DerivedModel`:
    one ``Mesh3d`` per visible part (named after it), the body axes at B and
    the center of mass. With a part ``selected``, the others are faded.
    ``items`` (``model3d.equipment.MountedItem``) adds the mounted
    equipment, the one named ``highlight`` drawn stronger. ``temperatures``
    (``{part: degC}``, thermal Phase 2) colours each part by its
    temperature on :data:`TEMPERATURE_SCALE`, with a colour bar; a part
    without one is grey.

    The view (review ME-05, ME-08): ``camera`` (a Plotly camera: the view
    shown), ``orthographic`` projection, ``wireframe`` (each part's
    edges, :func:`feature_edges`, over faint faces) and ``normals`` (the
    facets' outward normals, :func:`_normal_traces`). ``revision`` is
    Plotly's ``uirevision``: the same one keeps the camera the user
    turned to, a new one shows ``camera``. Each part's mesh carries
    ``meta = {"part": name}``, which a click reports. A hidden part that
    is ``selected`` is outlined by its bounding box.

    ``measurement`` (a :class:`~spacemissionstudio.model3d.measure.Distance`,
    review slice S6) draws the shortest distance as a dashed line between
    its two closest points, labelled with the distance.

    The Tools menu (the rest of S4): ``labels`` names each shown part,
    ``grid`` draws :func:`_grid_traces`, ``section`` (``(axis, offset_m,
    keep_above)``, :func:`model3d.section.clip`) cuts every part at the
    plane and outlines the cut, and ``handles`` puts the move and turn
    handles on the ``selected`` part when it is shown."""
    low = min(temperatures.values()) if temperatures else 0.0
    high = max(temperatures.values()) if temperatures else 0.0
    traces = _part_traces(derived, selected, temperatures, (low, high), wireframe, section)
    if temperatures:
        traces.append(_scatter(x=[0.0], y=[0.0], z=[0.0], mode="markers", hoverinfo="skip", name="temperature",
                               marker={"size": 0.1, "opacity": 0.0, "color": [low], "cmin": low,
                                       "cmax": high if high > low else low + 1.0,
                                       "colorscale": _temperature_scale(), "showscale": True,
                                       "colorbar": {"title": {"text": "°C"}, "thickness": 14}}))
    box = derived.bounds()
    size = float(np.max(box[1] - box[0])) if box is not None else 1.0  # [m]
    length = _AXIS_LENGTH * max(size, 0.1)  # [m] of the drawn axes
    for axis, (label, color) in enumerate(zip("xyz", _AXIS_COLORS)):
        end = [0.0, 0.0, 0.0]
        end[axis] = length
        traces.append(_scatter(x=[0.0, end[0]], y=[0.0, end[1]], z=[0.0, end[2]], mode="lines+text",
                               text=["", f"{label}_B"], textposition="top center", name=f"{label} axis",
                               line={"color": color, "width": 5}, hoverinfo="skip",
                               textfont={"color": color}))
    room, below = _AXIS_LABEL_ROOM * length, -_AXIS_LABEL_SIDE_ROOM * length  # [m]
    traces.append(_scatter(x=[room, 0.0, 0.0, below], y=[0.0, room, 0.0, below], z=[0.0, 0.0, room, below],
                           mode="markers", name="axis label room", marker={"size": 1, "opacity": 0.0},
                           hoverinfo="skip"))
    if normals:
        traces += _normal_traces(derived.faces, _NORMAL_LENGTH * max(size, 0.1))
    if grid:
        traces += _grid_traces(box, max(size, 0.1))
    if labels:
        traces += _label_trace(derived)
    chosen_part = next((p for p in derived.parts if p.name == selected and p.visible and p.mesh is not None
                        and len(p.mesh.triangles)), None) if handles else None
    if chosen_part is not None:
        traces += _handle_traces(chosen_part.mesh.vertices, max(size, 0.1))
    traces += _item_traces(items, highlight, _CONE_LENGTH * max(size, 0.1))
    if measurement is not None:
        a, b = measurement.point_a, measurement.point_b
        label = f"{measurement.distance_m:.4g} m"
        traces.append(_scatter(x=[a[0], b[0]], y=[a[1], b[1]], z=[a[2], b[2]], mode="lines+markers+text",
                               name="measurement", text=["", label], textposition="top center",
                               line={"color": TOKENS["text.primary"], "width": 4, "dash": "dash"},
                               marker={"size": 4, "color": TOKENS["text.primary"]},
                               textfont={"color": TOKENS["text.primary"]},
                               hovertemplate=f"distance {label}<extra></extra>"))
    if derived.mass_properties is not None:
        com = derived.mass_properties.center_of_mass_m
        traces.append(_scatter(x=[com[0]], y=[com[1]], z=[com[2]], mode="markers", name="center of mass",
                               marker={"symbol": "diamond", "size": 6, "color": TOKENS["text.primary"]},
                               hovertemplate="center of mass<br>[%{x:.4g}, %{y:.4g}, %{z:.4g}] m<extra></extra>"))
    axis_style = scene_axis(TOKENS)
    layout = {
        "showlegend": False, "margin": {"l": 0, "r": 0, "t": 0, "b": 0}, "paper_bgcolor": TOKENS["bg.surface"],
        "uirevision": f"model-{revision}",  # the same one keeps the camera when the data change
        "scene": {"aspectmode": "data",
                  **{f"{axis}axis": {**axis_style, "title": {"text": f"{axis} [m]"}} for axis in "xyz"},
                  "camera": {**(camera or {}),
                             "projection": {"type": "orthographic" if orthographic else "perspective"}}}}
    return {"data": traces, "layout": layout}


def model_figure(*arguments, **options) -> go.Figure:
    """:func:`model_spec` as a Plotly figure."""
    return plotly_figure(model_spec(*arguments, **options))


_VIEW_LABELS = {"+x": ("+X", "+x"), "-x": ("\u2212X", "\u2212x"), "+y": ("+Y", "+y"), "-y": ("\u2212Y", "\u2212y"),
                "+z": ("+Z", "+z"), "-z": ("\u2212Z", "\u2212z"), "iso": ("Iso", None)}


def prepared(spec: dict) -> tuple:
    """``(spec, what the view is given of it)``: Plotly's JSON text for
    the page, or the C++ view's description. ``spec``: a figure as Plotly
    writes it (:func:`model_spec`). A worker may make it."""
    if native_view3d.library() is None:
        return spec, _page_json(spec)
    from .native_model_view import described

    return spec, described(spec)


def _checked(action: QAction, on: bool) -> bool:
    """Check ``action`` as ``on`` without triggering it again; returns ``on``."""
    blocker = QSignalBlocker(action)
    action.setChecked(bool(on))
    del blocker
    return bool(on)


def parse_message(title: str) -> tuple[str, object] | None:
    """``(prefix, payload)`` of a message the page put in its title
    (:data:`PICK_MESSAGE`, :data:`CAMERA_MESSAGE` or
    :data:`ELEMENT_MESSAGE`, JSON, ``|``, a counter), or ``None`` for any
    other title."""
    message = title.rpartition("|")[0]
    for prefix in (PICK_MESSAGE, CAMERA_MESSAGE, ELEMENT_MESSAGE, HANDLE_MESSAGE):
        if message.startswith(prefix):
            try:
                return prefix, json.loads(message[len(prefix):])
            except ValueError:
                return None
    return None


class ModelViewWidget(QWidget):
    """A 3D view showing :func:`model_figure` under the view
    bar (standard views, Fit, projection, wireframe, facet normals); call
    :meth:`show_model`. :attr:`part_picked` gives the name of a part
    clicked in the view."""

    part_picked = Signal(str)
    # A click on a move or turn handle of the selected part: one of HANDLES ("move +x", "turn -z"), S4.
    handle_clicked = Signal(str)
    # Larger view (M) switched: the editor gives the view its whole window, or takes the room back (S4).
    larger_view_toggled = Signal(bool)
    # A click on an element of a temperature map (show_temperature_map): the element's index in its map.
    element_picked = Signal(int)
    # A figure built in the worker is shown (or could not be built): :attr:`drawing` is False again.
    drawn = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._editing = False  # the model editor's view (enable_editing)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["xs"])
        self._camera: dict | None = None  # the view shown: the last one asked for or turned to
        self._revision = 0
        self._orthographic = self._wireframe = self._normals = False
        self._labels = self._grid = self._handles = False
        self._section: tuple | None = None  # (axis, offset_m, keep_above) while a section is shown
        # The bar wraps onto a second line rather than hold the editor wider than the screen at UI scale
        # 150 % (audit 2026-12 VC-01: 476 px of buttons on one line).
        self.view_bar = QWidget()
        self.view_bar.setObjectName("modelViewBar")
        self._build_bar(FlowLayout(self.view_bar, spacing=SPACE["xs"]))
        layout.addWidget(self.view_bar)
        layout.addWidget(self._build_tool_row())
        self._ready = False
        self._pending: str | None = None
        self.web_view = None  # the page, a QWebEngineView
        self.native = None  # or the C++ view, a NativeModelView (decision CPP-10)
        if native_view3d.library() is not None:
            self._make_native()
        else:
            self._make_page()
        self.view = self.web_view if self.native is None else self.native.widget
        self.view.setAccessibleName("3D view of the model")
        layout.addWidget(self.view, 1)
        self._spec: dict | None = None  # of the figure that is shown
        self._figure: go.Figure | None = None
        self._figure_worker = SerialWorker(self)
        self._figure_worker.finished.connect(self._show_figure)
        self._derived = None
        self._selected: str | None = None
        self._items: list = []
        self._highlight: str | None = None
        self._temperatures: dict | None = None
        self._map: tuple | None = None  # (TemperatureMap, options) while a banded temperature map is shown
        self._measurement = None  # a model3d.measure.Distance drawn in the view (S6)
        # The handles move the deployed model's parts: the model editor turns them off while the stowed one shows.
        self.handles_allowed = True
        on_change(self._on_theme_changed)

    def _make_native(self) -> None:
        """The C++ view: it says what the user did, and needs no page to be ready."""
        from .native_model_view import NativeModelView

        self.native = NativeModelView(self)
        self.native.part_picked.connect(self.part_picked)
        self.native.handle_clicked.connect(self.handle_clicked)
        self.native.corner_clicked.connect(self._on_corner)
        self.native.camera_moved.connect(self._on_camera)
        self._ready = True

    def _make_page(self) -> None:
        """The web page, where the app has no C++ view."""
        from . import webengine_setup  # sets the Chromium flags, before QtWebEngine is imported
        from PySide6.QtWebEngineWidgets import QWebEngineView

        webengine_setup.guard_profile()  # the app's own pages only (network.md)
        self.web_view = QWebEngineView()
        self._page_dir = temp_folders.temporary_directory(temp_folders.MODEL_VIEW_PAGE)
        page = Path(self._page_dir.name) / "model.html"
        page.write_text(self._page_html(), encoding="utf-8")
        self.web_view.loadFinished.connect(self._on_loaded)
        self.web_view.titleChanged.connect(self._on_title)
        self.web_view.load(QUrl.fromLocalFile(str(page)))

    # -- the view bar ----------------------------------------------------------------------------------------

    def _action(self, text: str, tip: str, slot, key: str | None = None, checkable: bool = False) -> QAction:
        action = QAction(text, self)
        if key is not None:
            action.setShortcut(QKeySequence(key))
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)  # only with the view focused
            tip = f"{tip} ({key})"
        action.setToolTip(tip)
        action.setCheckable(checkable)
        (action.toggled if checkable else action.triggered).connect(slot)
        self.addAction(action)
        return action

    def _build_bar(self, bar: FlowLayout) -> None:
        self.view_actions: dict[str, QAction] = {}
        for number, (name, (text, axis)) in enumerate(_VIEW_LABELS.items(), start=1):
            tip = (f"Look from {axis}_B towards the model" if axis is not None
                   else "Look from +x, +y, +z towards the model (isometric)")
            action = self._action(text, tip, lambda _=False, n=name: self.set_view(n), str(number))
            self.view_actions[name] = action
            bar.addWidget(self._button(action, f"View from {axis}" if axis is not None else "Isometric view",
                                       frameless=True))
        self.fit_action = self._action("Fit", "Show the whole model, in the same direction", self.fit_view, "F")
        bar.addWidget(self._button(self.fit_action, "Fit the model in the view"))
        self.orthographic_action = self._action("Orthographic", "Orthographic projection: parallel lines stay parallel",
                                                self.set_orthographic, checkable=True)
        self.wireframe_action = self._action("Wireframe", "Each part's edges over faint faces",
                                             self.set_wireframe, checkable=True)
        self.normals_action = self._action("Facet normals", "The outward normal of each facet drag and solar "
                                           "radiation pressure act on", self.set_normals, checkable=True)
        # The three switches in a menu, so the bar fits the view at the editor's smallest size.
        self.display_menu = QMenu("Display", self)
        self.display_menu.setToolTipsVisible(True)
        for action in (self.orthographic_action, self.wireframe_action, self.normals_action):
            self.display_menu.addAction(action)
        self.display_button = QToolButton()
        self.display_button.setText("Display")
        self.display_button.setToolTip("Projection, edges and facet normals")
        self.display_button.setAccessibleName("Display options")
        self.display_button.setMenu(self.display_menu)
        self.display_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.display_button.setProperty("tertiary", True)  # a secondary button with room for its arrow (theme/qss.py)
        bar.addWidget(self.display_button)
        self._build_tools_menu()
        bar.addWidget(self.tools_button)

    def _build_tools_menu(self) -> None:
        """The Tools menu (the rest of review slice S4): part labels, grid,
        section, handles, larger view."""
        self.labels_action = self._action("Part labels", "Each shown part's name above it", self.set_labels, "L",
                                          checkable=True)
        self.grid_action = self._action("Grid", "Lines in the body x-y plane through B, spaced 1, 2 or 5 times a "
                                        "power of ten", self.set_grid, "G", checkable=True)
        self.handles_action = self.larger_view_action = None  # the model editor's (enable_editing)
        self.section_menu = QMenu("Section", self)
        self.section_menu.setToolTipsVisible(True)
        self.section_actions: dict[str, QAction] = {}
        group = QActionGroup(self)
        for key, text in (("", "No section"), ("x", "Cut across x"), ("y", "Cut across y"), ("z", "Cut across z")):
            action = QAction(text, self)
            action.setCheckable(True)
            action.setChecked(key == "")
            action.setToolTip("The whole model" if not key else
                              f"Cut every part at a plane normal to {key}_B; the row below the bar moves it")
            action.triggered.connect(lambda _=False, k=key: self.set_section(k or None))
            group.addAction(action)
            self.section_menu.addAction(action)
            self.section_actions[key] = action
        self.section_menu.addSeparator()
        self.flip_section_action = self._action("Keep the other side", "Show the side above the plane instead",
                                                self._on_flip_section, checkable=True)
        self.section_menu.addAction(self.flip_section_action)
        self.tools_menu = QMenu("Tools", self)
        self.tools_menu.setToolTipsVisible(True)
        for action in (self.labels_action, self.grid_action):
            self.tools_menu.addAction(action)
        self.tools_menu.addMenu(self.section_menu)
        self.tools_button = QToolButton()
        self.tools_button.setText("Tools")
        self.tools_button.setToolTip("Part labels, grid, section")
        self.tools_button.setAccessibleName("View tools")
        self.tools_button.setMenu(self.tools_menu)
        self.tools_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.tools_button.setProperty("tertiary", True)

    def enable_editing(self) -> None:
        """Make this the model editor's view: the move and turn handles and
        Larger view join the Tools menu (review slice S4). Once is enough."""
        if self._editing:
            return
        self._editing = True
        self.handles_action = self._action("Move and turn handles", "Arrows and rings on the selected part: a "
                                           "click moves or turns it by the step below the bar", self.set_handles,
                                           "H", checkable=True)
        self.larger_view_action = self._action("Larger view", "The view takes the whole window; again to bring "
                                               "the parts, the form and the tabs back", self.set_larger_view, "M",
                                               checkable=True)
        self.tools_menu.addAction(self.handles_action)
        self.tools_menu.addSeparator()
        self.tools_menu.addAction(self.larger_view_action)
        self.tools_button.setToolTip("Part labels, grid, section, move and turn handles, larger view")

    def _build_tool_row(self) -> QWidget:
        """The fields the Tools menu needs, under the bar while they are in
        use: where the section plane is, and the handles' steps."""
        self.tool_row = QWidget()
        self.tool_row.setObjectName("modelViewToolRow")
        row = QHBoxLayout(self.tool_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SPACE["xs"])
        self.section_label = QLabel("Section at")
        self.section_offset = precise_spin(-1000.0, 1000.0, 0.0, decimals=4, step=0.01, suffix=" m")
        self.section_offset.setAccessibleName("Section plane position")
        self.section_offset.setToolTip("Where the plane cuts, along its body axis")
        self.section_offset.valueChanged.connect(self._on_section_moved)
        self.move_step_label = QLabel("Move step")
        self.move_step = precise_spin(0.0001, 100.0, 0.05, decimals=4, step=0.01, suffix=" m")  # [m]
        self.move_step.setAccessibleName("Handle move step")
        self.move_step.setToolTip("How far one click on a move handle moves the part")
        self.turn_step_label = QLabel("Turn step")
        self.turn_step = precise_spin(0.1, 180.0, 15.0, decimals=1, step=5.0, suffix=" deg")  # [deg]
        self.turn_step.setAccessibleName("Handle turn step")
        self.turn_step.setToolTip("How far one click on a turn handle turns the part")
        for widget in (self.section_label, self.section_offset, self.move_step_label, self.move_step,
                       self.turn_step_label, self.turn_step):
            row.addWidget(widget)
        row.addStretch(1)
        self._show_tool_row()
        return self.tool_row

    def _show_tool_row(self) -> None:
        sectioned, handles = self._section is not None, self._handles
        for widget in (self.section_label, self.section_offset):
            widget.setVisible(sectioned)
        for widget in (self.move_step_label, self.move_step, self.turn_step_label, self.turn_step):
            widget.setVisible(handles)
        self.tool_row.setVisible(sectioned or handles)

    @staticmethod
    def _button(action: QAction, name: str, frameless: bool = False) -> QToolButton:
        button = QToolButton()
        button.setDefaultAction(action)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        button.setAccessibleName(name)
        if frameless:
            button.setAutoRaise(True)
        else:
            set_role(button, variant="secondary")
        return button

    def camera(self) -> dict | None:
        """The Plotly camera shown: the last view asked for, or the one the
        user turned to (``None`` before either)."""
        return self._camera

    def set_view(self, name: str) -> None:
        """Show the standard view ``name`` (a key of :data:`STANDARD_VIEWS`)."""
        self._show_camera(camera_for_view(name))

    def fit_view(self) -> None:
        """Show the whole model, from the direction it is seen from now."""
        self._show_camera(fitted_camera(self._camera))

    def set_orthographic(self, on: bool) -> None:
        """An orthographic (``on``) or perspective projection, from the same view."""
        self._orthographic = _checked(self.orthographic_action, on)
        self._show_camera(self._camera)

    def set_wireframe(self, on: bool) -> None:
        """Draw each part's edges over faint faces (``on``), or shaded."""
        self._wireframe = _checked(self.wireframe_action, on)
        self._redraw()

    def set_normals(self, on: bool) -> None:
        """Draw the facets' outward normals (``on``) or not."""
        self._normals = _checked(self.normals_action, on)
        self._redraw()

    def set_labels(self, on: bool) -> None:
        """Name each shown part in the view (``on``) or not."""
        self._labels = _checked(self.labels_action, on)
        self._redraw()

    def set_grid(self, on: bool) -> None:
        """Draw the grid in the body x-y plane (``on``) or not."""
        self._grid = _checked(self.grid_action, on)
        self._redraw()

    def set_handles(self, on: bool) -> None:
        """Put the move and turn handles on the selected part (``on``) or not."""
        self._handles = _checked(self.handles_action, on)
        self._show_tool_row()
        self._redraw()

    def set_larger_view(self, on: bool) -> None:
        """Ask for the whole window for the view (``on``) or give it back."""
        self.larger_view_toggled.emit(_checked(self.larger_view_action, on))

    def set_section(self, axis: str | None, offset_m: float | None = None) -> None:
        """Cut the parts at the plane normal to body ``axis`` ("x", "y" or
        "z") at ``offset_m`` (None: the middle of the model along it), or
        show them whole (``axis`` None)."""
        if axis is None:
            self._section = None
        else:
            if offset_m is None:
                box = self._derived.bounds() if self._derived is not None else None
                index = "xyz".index(axis)
                offset_m = 0.5 * float(box[0][index] + box[1][index]) if box is not None else 0.0
            self._section = (axis, float(offset_m), self.flip_section_action.isChecked())
            blocker = QSignalBlocker(self.section_offset)
            self.section_offset.setValue(float(offset_m))
            del blocker
        _checked(self.section_actions[axis or ""], True)
        self._show_tool_row()
        self._redraw()

    def section(self) -> tuple | None:
        """``(axis, offset_m, keep_above)`` of the section shown, or None."""
        return self._section

    def handle_steps(self) -> tuple[float, float]:
        """``(move step in m, turn step in deg)`` of one click on a handle."""
        return float(self.move_step.value()), float(self.turn_step.value())

    def _on_section_moved(self, value: float) -> None:
        if self._section is not None:
            self._section = (self._section[0], float(value), self._section[2])
            self._redraw()

    def _on_flip_section(self, on: bool) -> None:
        if self._section is not None:
            self._section = (self._section[0], self._section[1], bool(on))
            self._redraw()

    def _show_camera(self, camera: dict | None) -> None:
        self._camera = camera
        self._revision += 1  # a new uirevision: Plotly shows this camera, not the one turned to
        self._redraw()

    def _redraw(self) -> None:
        if self._map is not None and self._map[0] == "preview":
            self.show_mesh_preview(*self._map[1])
        elif self._map is not None:
            self.show_temperature_map(self._map[0], **self._map[1])
        elif self._derived is not None:
            self.show_model(self._derived, self._selected, self._items, self._highlight, self._temperatures,
                            self._measurement)

    # -- the page --------------------------------------------------------------------------------------------

    @staticmethod
    def _page_html() -> str:
        plotly_js = QUrl.fromLocalFile(str(_plotlyjs_path())).toString()
        background = TOKENS["bg.surface"]
        return (f"<!doctype html><html><head><meta charset='utf-8'><script src='{plotly_js}'></script>"
                f"<style>html,body,#{_DIV_ID}{{margin:0;height:100%;width:100%;background:{background};"
                f"overflow:hidden}}</style></head><body><div id='{_DIV_ID}'></div><script>"
                "var sent = 0, bound = false;"
                "function send(message) { sent += 1; document.title = message + '|' + sent; }"
                # Plotly draws depth in 16 bits, spread from 0.01 to 1000 times the model's size: a blanket 3 mm
                # over a panel then shows stripes of the panel. The two planes follow the camera instead.
                "function depth(gd) {"
                " var scene = gd._fullLayout && gd._fullLayout.scene && gd._fullLayout.scene._scene;"
                " if (!scene || !scene.glplot || !scene.getCamera) { return; }"
                " var c = scene.getCamera(), e = c.eye, o = c.center;"
                " var away = Math.hypot(e.x - o.x, e.y - o.y, e.z - o.z);"
                " scene.glplot.zNear = Math.max(0.01, 0.1 * away);"
                " scene.glplot.zFar = Math.max(20, 4 * away);"
                " scene.glplot.update({});"
                "}"
                "function bind(gd) {"
                " depth(gd);"
                " if (bound) { return; } bound = true;"
                " gd.on('plotly_click', function(ev) {"
                "  if (!ev || !ev.points || !ev.points.length) { return; }"
                "  var trace = ev.points[0].data || {};"
                "  if (trace.meta && typeof trace.meta.part === 'string') {"
                f"   send({PICK_MESSAGE!r} + JSON.stringify(trace.meta.part)); }}"
                "  if (trace.meta && typeof trace.meta.handle === 'string') {"
                f"   send({HANDLE_MESSAGE!r} + JSON.stringify(trace.meta.handle)); }}"
                "  var data = ev.points[0].customdata;"
                "  if (typeof data === 'string' && data.indexOf('turn ') === 0) {"
                f"   send({HANDLE_MESSAGE!r} + JSON.stringify(data)); }}"
                "  if (trace.meta && trace.meta.elements && typeof ev.points[0].pointNumber === 'number') {"
                f"   send({ELEMENT_MESSAGE!r} + JSON.stringify(ev.points[0].pointNumber)); }}"
                " });"
                " gd.on('plotly_relayouting', function() { depth(gd); });"
                " gd.on('plotly_relayout', function(ev) {"
                "  depth(gd);"
                "  if (ev && ev['scene.camera']) {"
                f"   send({CAMERA_MESSAGE!r} + JSON.stringify(ev['scene.camera'])); }}"
                " });"
                "}"
                f"window.smsShow = function(fig) {{ return Plotly.react('{_DIV_ID}', fig.data, fig.layout, "
                "{displaylogo: false, responsive: true}).then(bind); };</script></body></html>")

    def _on_loaded(self, ok: bool) -> None:
        self._ready = bool(ok)
        if self._ready and self._pending is not None:
            self.web_view.page().runJavaScript(self._pending)
            self._pending = None

    def _on_title(self, title: str) -> None:
        """A click on a part (:attr:`part_picked`) or a camera the user turned to."""
        message = parse_message(title)
        if message is None:
            return
        prefix, payload = message
        if prefix == PICK_MESSAGE and isinstance(payload, str):
            self.part_picked.emit(payload)
        elif prefix == HANDLE_MESSAGE and payload in HANDLES:
            self.handle_clicked.emit(payload)
        elif prefix == ELEMENT_MESSAGE and isinstance(payload, int):
            self._on_corner(payload)
        elif prefix == CAMERA_MESSAGE and isinstance(payload, dict) and isinstance(payload.get("eye"), dict):
            self._on_camera({key: payload[key] for key in ("eye", "up", "center")
                             if isinstance(payload.get(key), dict)})

    def _on_corner(self, vertex: int) -> None:
        """A click on a temperature map: the element that has ``vertex``."""
        element = self.element_at(vertex)
        if element is not None:
            self.element_picked.emit(element)

    def _on_camera(self, camera: dict) -> None:
        self._camera = camera

    def show_model(self, derived, selected: str | None = None, items=(), highlight: str | None = None,
                   temperatures: dict | None = None, measurement=None) -> None:
        """Draw ``derived`` (a DerivedModel), fading all but ``selected``,
        with the mounted ``items`` (``highlight`` the selected one), or
        coloured by ``temperatures`` (``{part: degC}``), in the view the
        bar sets; ``measurement`` adds a measured distance (S6)."""
        self._derived, self._selected, self._items, self._highlight = derived, selected, list(items), highlight
        self._temperatures, self._measurement = temperatures, measurement
        self._map = None
        arguments = (derived, selected, self._items, highlight, temperatures)
        options = {"camera": self._camera, "orthographic": self._orthographic, "wireframe": self._wireframe,
                   "normals": self._normals, "revision": self._revision, "measurement": measurement,
                   "labels": self._labels, "grid": self._grid, "section": self._section,
                   "handles": self._handles and self.handles_allowed}
        if triangle_count(derived) <= BACKGROUND_TRIANGLES:
            self._figure_worker.cancel()  # a detailed model's figure still being built is not wanted now
            self._show_figure(prepared(model_spec(*arguments, **options)), "")
            return

        def build():
            return prepared(model_spec(*arguments, **options))

        self._figure_worker.request(build)  # review ME-10: about 0.2 s for 200 000 triangles

    def show_temperature_map(self, data, **options) -> None:
        """Draw the banded temperature map ``data`` (a
        ``thermal_map.TemperatureMap``) in the view the bar sets;
        ``options`` are :func:`thermal_map.map_spec`'s ``bands``,
        ``fixed_range``, ``palette`` and ``edges``. Built here: under
        50 ms for a few thousand elements (tests/gui/test_thermal_map.py)."""
        from .thermal_map import map_spec

        self._figure_worker.cancel()  # a model's figure still being built is not wanted now
        self._map = (data, dict(options))
        spec = map_spec(data, camera=self._camera, orthographic=self._orthographic, revision=self._revision, **options)
        self._show_figure(prepared(spec), "")

    def element_at(self, vertex: int) -> int | None:
        """The element of the temperature map shown whose triangle has
        ``vertex`` (each triangle has three vertices of its own), or None."""
        if self._map is None or self._map[0] == "preview":
            return None
        owner = self._map[0].triangle_element
        triangle = int(vertex) // 3
        return int(owner[triangle]) if 0 <= triangle < len(owner) else None

    def show_mesh_preview(self, mesh, owner: dict, caption: str, edges: bool = True) -> None:
        """Draw the Generate dialog's mesh preview (TG-01): ``mesh``'s
        elements in their node's colour (:func:`thermal_map.preview_spec`)."""
        from .thermal_map import preview_spec

        self._figure_worker.cancel()
        self._map = ("preview", (mesh, owner, caption, edges))
        spec = preview_spec(mesh, owner, caption, edges, camera=self._camera, orthographic=self._orthographic,
                            revision=self._revision)
        self._show_figure(prepared(spec), "")

    def show_built_preview(self, mesh, owner: dict, caption: str, edges: bool, built: tuple) -> None:
        """Show a mesh preview whose figure and its text (``built``, made
        by :func:`prepared`) a worker made
        (:func:`thermal_map.preview_spec`): the GUI thread only hands
        the text to the view. A theme change draws it again."""
        self._figure_worker.cancel()
        self._map = ("preview", (mesh, owner, caption, edges))
        self._show_figure(built, "")

    @property
    def figure(self) -> go.Figure | None:
        """What is shown, as a Plotly figure."""
        if self._figure is None and self._spec is not None:
            self._figure = plotly_figure(self._spec)
        return self._figure

    @property
    def revision(self) -> int:
        """The view's revision: a figure made with it keeps the user's camera."""
        return self._revision

    @property
    def drawing(self) -> bool:
        """A detailed model's figure is being built in the worker."""
        return self._figure_worker.busy

    def _show_figure(self, built, error: str) -> None:
        if built is None:  # the figure could not be built: the last one stays
            logger.warning("3D model view: %s", error)
            self.drawn.emit()
            return
        self._spec, text = built
        self._figure = None
        if self.native is not None:
            self.native.show(text)
        elif self._ready:
            self.web_view.page().runJavaScript(f"window.smsShow({text});")
        else:
            self._pending = f"window.smsShow({text});"
        self.drawn.emit()

    def picture(self) -> QImage:
        """The view as it is shown, without its bar."""
        if self.native is not None:
            return QImage.fromData(self.native.picture(), "PNG")
        return self.web_view.grab().toImage()

    def _on_theme_changed(self, _mode: str) -> None:
        """The page's background and the shown model in the new theme."""
        if self.web_view is not None and self._ready:
            self.web_view.page().runJavaScript(
                f"document.body.style.background = '{TOKENS['bg.surface']}';"
                f"document.getElementById('{_DIV_ID}').style.background = '{TOKENS['bg.surface']}';")
        if self._map is not None or self._derived is not None:
            self._redraw()
