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
"""The banded temperature map of a thermal case (decision TM-08): the 3D
model cut into its thermal elements, each painted the flat colour of its
temperature's band, the elements' edges drawn, a banded legend with the
band limits (and ``< low`` / ``> high`` bands when the range is fixed)
and a caption naming the quantity, the case and the time, as a thermal
analysis tool shows a contour.

A meshed case (``CaseResult.elements``) colours each element by its own
temperature. A lumped case is drawn on its parts' faces (one element per
face), each in its node's colour, so every thermal model gets the view.

:func:`temperature_map` gathers what to draw (testable without Qt or a
browser); :func:`map_figure` makes the Plotly figure, which
``model_view_widget.ModelViewWidget.show_temperature_map`` shows.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import plotly.graph_objects as go

from .background_threads import wait_for_pandas
from .theme import TOKENS
from .theme.palettes import (CONTOUR_OUT_OF_RANGE, CONTOUR_PALETTES, NO_TEMPERATURE_COLOUR, contour_band_colours,
                             depicted)

#: What the map shows of the case's temperatures.
MODES = ("Hottest over the run", "Coldest over the run", "Mean over the run", "At a time")
DEFAULT_BANDS = 12
BAND_CHOICES = (6, 8, 10, 12, 16, 20)
_EDGE_LIFT = 2e-3  # outlines this fraction of the model's size off their face


@dataclass
class TemperatureMap:
    """What :func:`map_figure` draws: the elements' triangles (three
    vertices each, ``triangle_element`` the element of each), their
    outlines (``edge_x/y/z``, polygons parted by None), per element its
    label and temperature [degC] (NaN: in no node), and the caption."""

    vertices: np.ndarray  # (3 t, 3) [m]
    triangle_element: np.ndarray  # (t,)
    edge_x: list
    edge_y: list
    edge_z: list
    labels: list[str]  # per element: "node #k (part, face)"
    values_c: np.ndarray  # per element [degC]
    caption: str
    meshed: bool = False

    def range_c(self) -> tuple[float, float] | None:
        finite = self.values_c[np.isfinite(self.values_c)]
        return None if not len(finite) else (float(finite.min()), float(finite.max()))


def _geometry(elements) -> dict:
    """The drawing of ``elements`` (thermal.mesh.Element), the same for
    every temperature: triangles, which element each is of, outlines (a
    hair off the face along its normal, so the faces do not hide them)."""
    triangles, owner, outlines = [], [], []
    for k, element in enumerate(elements):
        for skin in element.skins:
            triangles.append(np.asarray(skin.triangles_b, dtype=float).reshape(-1, 3, 3))
            owner.append(np.full(len(triangles[-1]), k))
            corners = np.asarray(skin.corners_b, dtype=float)
            if len(corners) >= 3:
                outlines.append((np.vstack([corners, corners[:1]]), np.asarray(skin.normal_b, dtype=float)))
    vertices = np.concatenate(triangles).reshape(-1, 3) if triangles else np.zeros((0, 3))
    size = float(np.ptp(vertices, axis=0).max()) if len(vertices) else 1.0
    x, y, z = [], [], []
    for closed, normal in outlines:
        lifted = closed + normal * (_EDGE_LIFT * size)
        x += lifted[:, 0].tolist() + [None]
        y += lifted[:, 1].tolist() + [None]
        z += lifted[:, 2].tolist() + [None]
    return {"vertices": vertices, "triangle_element": np.concatenate(owner) if owner else np.zeros(0, int),
            "edge_x": x, "edge_y": y, "edge_z": z}


def _pick(history: np.ndarray, mode: str, index: int) -> np.ndarray:
    """One value per column of ``history`` (k, n) by ``mode``."""
    if mode == MODES[0]:
        return np.nanmax(history, axis=0)
    if mode == MODES[1]:
        return np.nanmin(history, axis=0)
    if mode == MODES[2]:
        return np.nanmean(history, axis=0)
    return history[min(max(index, 0), len(history) - 1)]


def _caption(case, mode: str, index: int) -> str:
    start = "steady" if case.solution.start == "steady" else "orbit-periodic"
    if mode == MODES[3]:
        t = float(case.time_s[min(max(index, 0), len(case.time_s) - 1)])
        when = f"t = {t:.0f} s ({t / 3600.0:.2f} h)"
    else:
        when = mode.lower()
    return f"Temperature [°C], case {case.name}, {when}, {start}"


def _geometry_of(mesh) -> dict:
    """:func:`_geometry` of a ``thermal.mesh.MeshModel``, kept on it
    (drawn again for each mode, time and band choice)."""
    drawing = getattr(mesh, "drawing", None)
    if drawing is None:
        drawing = _geometry(mesh.elements)
        mesh.drawing = drawing
    return drawing


def prepare_drawing(mesh) -> dict:
    """The drawing of ``mesh``, made now and kept on it: for a worker, so
    that :func:`preview_figure` on the GUI thread only colours it."""
    return _geometry_of(mesh)


def temperature_map(case, prepared, mode: str = MODES[0], index: int = 0) -> TemperatureMap:
    """The :class:`TemperatureMap` of ``case`` (a ``CaseResult``) of the
    analysis ``prepared`` (``thermal.analysis.Prepared``) by ``mode`` (one
    of :data:`MODES`; ``index`` the time sample for "At a time")."""
    field_ = getattr(case, "elements", None)
    if field_ is not None:  # a meshed case: every element its own temperature
        values = _pick(field_.temperature_c, mode, index)
        mesh = field_.mesh
        out_values = np.full(len(mesh.elements), np.nan)
        labels = []
        for k, element in enumerate(mesh.elements):
            node = int(field_.node_of_element[k])
            name = field_.names[node] if node >= 0 else "in no node"
            if node >= 0:
                out_values[k] = float(values[node])
            labels.append(f"{name} ({element.part}, {element.face})")
        drawing = _geometry_of(mesh)
        return TemperatureMap(**drawing, labels=labels, values_c=out_values, caption=_caption(case, mode, index),
                              meshed=True)
    return _lumped_map(case, prepared, mode, index)


def _lumped_map(case, prepared, mode: str, index: int) -> TemperatureMap:
    """A lumped case on its parts' faces: each face in its node's colour
    (a face entry naming a node moves the face, as the network does)."""
    from ..thermal import mesh as mesh_module, network as network_module

    sc = prepared.spacecraft
    thermal = sc.thermal
    cut = mesh_module.build(sc.model, {}, arrays=list(getattr(sc, "solar_arrays", None) or []),
                            derived=prepared.geometry.derived)
    owner = {part: node.name for node in thermal.nodes for part in node.parts}
    entries = {e.name: e for e in thermal.faces}
    names = list(case.network.names)
    values = _pick(case.solution.temperature_c, mode, index)
    out_values = np.full(len(cut.elements), np.nan)
    labels = []
    for k, element in enumerate(cut.elements):
        skin = element.skins[0]
        entry = network_module._face_entry(entries, element.part, skin.face, skin.group)
        node = entry.node if entry is not None and entry.node else owner.get(element.part)
        if node in names:
            out_values[k] = float(values[names.index(node)])
        labels.append(f"{node or 'in no node'} ({element.part}, {element.face})")
    return TemperatureMap(**_geometry(cut.elements), labels=labels, values_c=out_values,
                          caption=_caption(case, mode, index))


def nice_step(span: float, bands: int) -> float:
    """A band width near ``span / bands``: 1, 2, 2.5 or 5 times a power of
    ten, so the legend reads in round numbers."""
    raw = span / max(bands, 1)
    if raw <= 0.0 or not math.isfinite(raw):
        return 1.0
    power = 10.0 ** math.floor(math.log10(raw))
    for factor in (1.0, 2.0, 2.5, 5.0, 10.0):
        if factor * power >= raw - 1e-12 * power:
            return factor * power
    return 10.0 * power


def band_edges(low: float, high: float, bands: int) -> np.ndarray:
    """``bands + 1`` equal band limits from ``low`` to ``high`` [degC] (a
    tenth of a kelvin wide around a single value)."""
    if not high > low:
        low, high = low - 0.05, low + 0.05
    return np.linspace(low, high, bands + 1)


def band_of(values: np.ndarray, edges: np.ndarray) -> np.ndarray:
    """Each value's band: 0 to len(edges) - 2 inside, -1 below, len(edges)
    - 1 above, -2 for NaN."""
    out = np.clip(np.searchsorted(edges, values, side="right") - 1, 0, len(edges) - 2)
    out = np.where(values < edges[0], -1, out)
    out = np.where(values > edges[-1], len(edges) - 1, out)
    return np.where(np.isfinite(values), out, -2)


def map_figure(data: TemperatureMap, bands: int = DEFAULT_BANDS, fixed_range: tuple | None = None,
               palette: str = "Plasma", edges: bool = True, *, camera: dict | None = None,
               orthographic: bool = False, revision: int = 0) -> go.Figure:
    """The Plotly figure of a :class:`TemperatureMap` (module docstring):
    ``bands`` equal bands over the map's range, or over ``fixed_range``
    (``(low, high)`` [degC]) with an out-of-range band on each side;
    ``palette`` a key of ``theme.palettes.CONTOUR_PALETTES``; ``edges``
    draws each element's outline."""
    wait_for_pandas()  # plotly reads pandas; a batch's worker may be importing it (SRelD K-44)
    if palette not in CONTOUR_PALETTES:
        palette = "Plasma"
    span = data.range_c()
    low, high = fixed_range if fixed_range is not None else (span if span is not None else (0.0, 1.0))
    limits = band_edges(float(low), float(high), int(bands))
    colours = contour_band_colours(len(limits) - 1, palette)
    below, above = CONTOUR_OUT_OF_RANGE[palette]
    which = band_of(data.values_c, limits)

    # One mesh: three vertices per triangle, each triangle its element's flat colour and label.
    # Indexed by band_of: 0..n-1 the bands, n above, -1 (the last) below, -2 no node.
    palette_of_band = np.array(list(colours) + [above, NO_TEMPERATURE_COLOUR, below], dtype=object)
    element_colour = palette_of_band[which]
    shown = [f"{label}: " + (f"{value:.2f} °C" if np.isfinite(value) else "no node")
             for label, value in zip(data.labels, data.values_c, strict=True)]
    traces = []
    t = len(data.triangle_element)
    if t:
        v = data.vertices
        traces.append({"type": "mesh3d", "x": v[:, 0], "y": v[:, 1], "z": v[:, 2], "i": 3 * np.arange(t),
                       "j": 3 * np.arange(t) + 1, "k": 3 * np.arange(t) + 2, "name": "temperature",
                       "facecolor": element_colour[data.triangle_element],
                       "text": np.array(shown, dtype=object)[np.repeat(data.triangle_element, 3)],
                       "hovertemplate": "%{text}<extra></extra>", "flatshading": True, "showscale": False,
                       "lighting": {"ambient": 0.75, "diffuse": 0.4, "specular": 0.02}})
    if edges and data.edge_x:
        traces.append({"type": "scatter3d", "x": data.edge_x, "y": data.edge_y, "z": data.edge_z, "mode": "lines",
                       "name": "element edges", "hoverinfo": "skip", "opacity": 0.55,
                       "line": {"color": TOKENS["text.primary"], "width": 1}})
    traces.append(_legend(limits, colours, below, above, fixed_range is not None))
    axis = {"visible": False, "showbackground": False}
    scene = {"xaxis": dict(axis), "yaxis": dict(axis), "zaxis": dict(axis), "aspectmode": "data",
             "bgcolor": TOKENS["bg.surface"],
             "camera": dict(camera or {"eye": {"x": 1.4, "y": -1.4, "z": 0.9}},
                            projection={"type": "orthographic" if orthographic else "perspective"})}
    layout = {"scene": scene, "paper_bgcolor": TOKENS["bg.surface"], "showlegend": False,
              "margin": {"l": 0, "r": 0, "t": 0, "b": 28}, "uirevision": revision,
              "font": {"color": TOKENS["text.primary"]},
              "annotations": [{"text": data.caption, "showarrow": False, "xref": "paper", "yref": "paper",
                               "x": 0.0, "y": 0.0, "xanchor": "left", "yanchor": "top",
                               "font": {"color": TOKENS["text.secondary"]}}]}
    # Not validated: the figure is made here from known keys, and checking ten thousand face colours one by
    # one took over 100 ms of the GUI thread (CLAUDE.md: under 50 ms).
    return go.Figure({"data": traces, "layout": layout}, _validate=False)


def preview_figure(mesh, owner: dict, caption: str, edges: bool = True, *, camera: dict | None = None,
                   orthographic: bool = False, revision: int = 0) -> go.Figure:
    """The Generate dialog's preview (TG-01): the elements of ``mesh`` (a
    ``thermal.mesh.MeshModel``), each in its node's colour (``owner``:
    part -> node; parts in no node grey), hovering its node and part, and
    ``caption`` under it. Built like :func:`map_figure`, unvalidated."""
    wait_for_pandas()
    drawing = _geometry_of(mesh)
    nodes = list(dict.fromkeys(owner.values()))
    colours = depicted()
    colour_of = {node: colours[k % len(colours)] for k, node in enumerate(nodes)}
    element_colour = np.array([colour_of.get(owner.get(e.part, ""), NO_TEMPERATURE_COLOUR) for e in mesh.elements],
                              dtype=object)
    shown = np.array([f"{owner.get(e.part, 'left out')} ({e.part}, {e.skins[0].face})" for e in mesh.elements],
                     dtype=object)
    traces = []
    owner_of_triangle = drawing["triangle_element"]
    t = len(owner_of_triangle)
    if t:
        v = drawing["vertices"]
        traces.append({"type": "mesh3d", "x": v[:, 0], "y": v[:, 1], "z": v[:, 2], "i": 3 * np.arange(t),
                       "j": 3 * np.arange(t) + 1, "k": 3 * np.arange(t) + 2, "name": "elements",
                       "facecolor": element_colour[owner_of_triangle],
                       "text": shown[np.repeat(owner_of_triangle, 3)],
                       "hovertemplate": "%{text}<extra></extra>", "flatshading": True, "showscale": False,
                       "lighting": {"ambient": 0.75, "diffuse": 0.4, "specular": 0.02}})
    if edges and drawing["edge_x"]:
        traces.append({"type": "scatter3d", "x": drawing["edge_x"], "y": drawing["edge_y"], "z": drawing["edge_z"],
                       "mode": "lines", "name": "element edges", "hoverinfo": "skip", "opacity": 0.55,
                       "line": {"color": TOKENS["text.primary"], "width": 1}})
    axis = {"visible": False, "showbackground": False}
    scene = {"xaxis": dict(axis), "yaxis": dict(axis), "zaxis": dict(axis), "aspectmode": "data",
             "bgcolor": TOKENS["bg.surface"],
             "camera": dict(camera or {"eye": {"x": 1.4, "y": -1.4, "z": 0.9}},
                            projection={"type": "orthographic" if orthographic else "perspective"})}
    layout = {"scene": scene, "paper_bgcolor": TOKENS["bg.surface"], "showlegend": False,
              "margin": {"l": 0, "r": 0, "t": 0, "b": 28}, "uirevision": revision,
              "font": {"color": TOKENS["text.primary"]},
              "annotations": [{"text": caption, "showarrow": False, "xref": "paper", "yref": "paper",
                               "x": 0.0, "y": 0.0, "xanchor": "left", "yanchor": "top",
                               "font": {"color": TOKENS["text.secondary"]}}]}
    return go.Figure({"data": traces, "layout": layout}, _validate=False)


def legend_labels(limits: np.ndarray, out_of_range: bool) -> list[str]:
    """The legend's labels, coldest first: each band's lower limit, and
    ``< low`` and ``> high`` for the out-of-range bands."""
    digits = _digits(limits)
    labels = [f"{v:.{digits}f}" for v in limits]
    if out_of_range:
        labels = [f"< {labels[0]}"] + labels + [f"> {labels[-1]}"]
    return labels


def _digits(limits: np.ndarray) -> int:
    step = float(np.min(np.diff(limits))) if len(limits) > 1 else 1.0
    return max(1, min(3, int(math.ceil(-math.log10(step))) + 1)) if step > 0 else 2  # at least 0.1 K


def _legend(limits: np.ndarray, colours: list, below: str, above: str, out_of_range: bool) -> dict:
    """An invisible marker whose discrete colour bar is the banded legend:
    one equal-height block per band, labelled at the band limits."""
    blocks = ([below] if out_of_range else []) + list(colours) + ([above] if out_of_range else [])
    count = len(blocks)
    scale = []
    for k, colour in enumerate(blocks):
        scale += [[k / count, colour], [(k + 1) / count, colour]]
    first = 1 if out_of_range else 0
    ticks = [float(first + k) for k in range(len(limits))]  # the band limits between the blocks
    if out_of_range:  # the out-of-range blocks are labelled in their middle
        ticks = [0.5] + ticks + [count - 0.5]
    text = legend_labels(limits, out_of_range)
    return dict(type="scatter3d", x=[None], y=[None], z=[None], mode="markers", hoverinfo="skip", name="legend",
                marker={"size": 0.1, "opacity": 0.0, "color": [0.0], "cmin": 0.0, "cmax": float(count),
                        "colorscale": scale, "showscale": True,
                        "colorbar": {"title": {"text": "°C", "side": "top"}, "thickness": 18, "len": 0.9, "x": 0.0,
                                     "xanchor": "left", "tickmode": "array", "tickvals": ticks, "ticktext": text,
                                     "outlinewidth": 1, "ticks": "outside"}})
