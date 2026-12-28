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
browser); :func:`map_spec` makes the figure as Plotly writes it, which
``model_view_widget.ModelViewWidget.show_temperature_map`` shows.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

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
    """What :func:`map_spec` draws: the elements' triangles (three
    vertices each, ``triangle_element`` the element of each), their
    outlines (``edge_x/y/z``, polygons parted by NaN), per element its
    label and temperature [degC] (NaN: in no node), and the caption."""

    vertices: np.ndarray  # (3 t, 3) [m]
    triangle_element: np.ndarray  # (t,)
    edge_x: np.ndarray  # [m]
    edge_y: np.ndarray  # [m]
    edge_z: np.ndarray  # [m]
    labels: list[str]  # per element: "node #k (part, face)"
    values_c: np.ndarray  # per element [degC]
    caption: str
    meshed: bool = False
    #: Per element its hover lines after the value (its range over the run, its margin), or None.
    detail: list | None = None
    centroids: np.ndarray | None = None  # (e, 3) [m] each element's centroid, for markers and pinned labels
    case_range_c: tuple | None = None  # [degC] the case's coldest and hottest over the run: the views' one scale

    def range_c(self) -> tuple[float, float] | None:
        finite = self.values_c[np.isfinite(self.values_c)]
        return None if not len(finite) else (float(finite.min()), float(finite.max()))


def _geometry(mesh) -> dict:
    """The drawing of ``mesh`` (thermal.mesh.MeshModel), the same for
    every temperature: triangles, which element each is of, outlines (a
    hair off the face along its normal, so the faces do not hide them).
    Without the parts that only cover an outer face (``mesh.covers``): a
    blanket would hide the temperatures under it."""
    triangles, owner, outlines = [], [], []
    for k, element in enumerate(mesh.elements):
        if element.part in mesh.covers:
            continue
        for skin in element.skins:
            triangles.append(np.asarray(skin.triangles_b, dtype=float).reshape(-1, 3, 3))
            owner.append(np.full(len(triangles[-1]), k))
            corners = np.asarray(skin.corners_b, dtype=float)
            if len(corners) >= 3:
                outlines.append((np.vstack([corners, corners[:1]]), np.asarray(skin.normal_b, dtype=float)))
    vertices = np.concatenate(triangles).reshape(-1, 3) if triangles else np.zeros((0, 3))
    size = float(np.ptp(vertices, axis=0).max()) if len(vertices) else 1.0
    gap = np.full((1, 3), np.nan)  # parts one outline from the next
    lines = [np.concatenate([closed + normal * (_EDGE_LIFT * size), gap]) for closed, normal in outlines]
    x, y, z = (np.concatenate(lines) if lines else np.zeros((0, 3))).T  # arrays: Plotly writes them quickly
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
        drawing = _geometry(mesh)
        mesh.drawing = drawing
    return drawing


def prepare_drawing(mesh) -> dict:
    """The drawing of ``mesh``, made now and kept on it: for a worker, so
    that :func:`preview_spec` on the GUI thread only colours it."""
    return _geometry_of(mesh)


@dataclass
class CaseField:
    """A case's temperatures on the drawn elements, made once per case and
    kept on it (:func:`case_field`), so the map, the readouts and Results ›
    3D View read the same numbers on the same scale (decision TV-01).

    ``columns`` (k, c) [degC] are the temperatures the solver gave on
    ``time_s``: one column per network node of a meshed case (every
    element its own), one per named node of a lumped one. Per element:
    ``element_column`` (its column, -1: in no node), ``element_node`` (its
    named node's index in ``names``, -1) and its label "node (part, face)".
    ``column_min_c`` and ``column_max_c`` are each column's coldest and
    hottest over the run; ``low_c`` and ``high_c`` the case's over every
    drawn element and every time (the one scale of both 3D views)."""

    drawing: dict
    labels: list
    element_column: np.ndarray  # (e,)
    element_node: np.ndarray  # (e,)
    columns: np.ndarray  # (k, c) [degC]
    time_s: np.ndarray  # (k,) [s]
    names: list
    meshed: bool
    centroids: np.ndarray  # (e, 3) [m] in the body frame
    column_min_c: np.ndarray  # (c,) [degC]
    column_max_c: np.ndarray  # (c,) [degC]
    low_c: float  # [degC]
    high_c: float  # [degC]
    covered: bool = False  # parts that only cover an outer face are left out of the drawing (SM-9)

    def element_values(self, values: np.ndarray) -> np.ndarray:
        """Per element the value of its column in ``values`` (c,); NaN in
        no node."""
        out = np.full(len(self.element_column), np.nan)
        inside = self.element_column >= 0
        out[inside] = np.asarray(values, dtype=float)[self.element_column[inside]]
        return out


def case_field(case, prepared) -> CaseField:
    """The :class:`CaseField` of ``case`` (a ``CaseResult``) of the
    analysis ``prepared``, made the first time and kept on the case."""
    made = getattr(case, "_sms_field", None)
    if made is None:
        made = _meshed_field(case) if getattr(case, "elements", None) is not None else _lumped_field(case, prepared)
        try:
            case._sms_field = made
        except AttributeError:  # a frozen stand-in: made again next time
            pass
    return made


def _finish(drawing: dict, labels: list, element_column: np.ndarray, element_node: np.ndarray, columns: np.ndarray,
            time_s: np.ndarray, names: list, meshed: bool, centroids: np.ndarray) -> CaseField:
    columns = np.asarray(columns)
    if columns.shape[1]:
        column_min, column_max = np.nanmin(columns, axis=0), np.nanmax(columns, axis=0)
    else:
        column_min = column_max = np.zeros(0)
    drawn = np.unique(element_column[element_column >= 0])
    if len(drawn):
        low, high = float(column_min[drawn].min()), float(column_max[drawn].max())
    elif len(column_min):
        low, high = float(column_min.min()), float(column_max.max())
    else:
        low, high = 0.0, 1.0
    return CaseField(drawing, labels, element_column, element_node, columns, np.asarray(time_s, dtype=float), names,
                     meshed, centroids, column_min, column_max, low, high)


def _meshed_field(case) -> CaseField:
    """A meshed case: every element the column of its own network node."""
    field_ = case.elements
    mesh = field_.mesh
    names = list(case.network.names)
    node_of_element = np.asarray(field_.node_of_element, dtype=int)
    group_of = np.asarray(field_.group_of, dtype=int)
    element_node = np.where(node_of_element >= 0, group_of[np.maximum(node_of_element, 0)], -1)
    labels = []
    for k, element in enumerate(mesh.elements):
        node = int(node_of_element[k])
        labels.append(f"{field_.names[node] if node >= 0 else 'in no node'} ({element.part}, {element.face})")
    node_of_element = np.where([e.part in mesh.covers for e in mesh.elements], -1, node_of_element)  # not drawn
    centroids = np.array([np.asarray(e.centroid_b, dtype=float) for e in mesh.elements]).reshape(-1, 3)
    return _finish(_geometry_of(mesh), labels, node_of_element, element_node, field_.temperature_c, field_.time_s,
                   names, True, centroids)


def _lumped_field(case, prepared) -> CaseField:
    """A lumped case on its parts' faces: each face in its node's column
    (a face entry naming a node moves the face, as the network does)."""
    from ..thermal import mesh as mesh_module, network as network_module

    sc = prepared.spacecraft
    thermal = sc.thermal
    cut = mesh_module.build(sc.model, {}, arrays=list(getattr(sc, "solar_arrays", None) or []),
                            derived=prepared.geometry.derived)
    owner = {part: node.name for node in thermal.nodes for part in node.parts}
    entries = {e.name: e for e in thermal.faces}
    names = list(case.network.names)
    column = np.full(len(cut.elements), -1, dtype=int)
    labels = []
    for k, element in enumerate(cut.elements):
        skin = element.skins[0]
        entry = network_module._face_entry(entries, element.part, skin.face, skin.group)
        node = entry.node if entry is not None and entry.node else owner.get(element.part)
        if node in names and element.part not in cut.covers:  # a cover is not drawn
            column[k] = names.index(node)
        labels.append(f"{node or 'in no node'} ({element.part}, {element.face})")
    centroids = np.array([np.asarray(e.centroid_b, dtype=float) for e in cut.elements]).reshape(-1, 3)
    made = _finish(_geometry(cut), labels, column, column.copy(), case.solution.temperature_c,
                   case.time_s, names, False, centroids)
    made.covered = bool(cut.covers)
    return made


def temperature_map(case, prepared, mode: str = MODES[0], index: int = 0) -> TemperatureMap:
    """The :class:`TemperatureMap` of ``case`` (a ``CaseResult``) of the
    analysis ``prepared`` (``thermal.analysis.Prepared``) by ``mode`` (one
    of :data:`MODES`; ``index`` the time sample for "At a time"). A meshed
    case colours every element by its own temperature; a lumped one each
    face by its node's."""
    made = case_field(case, prepared)
    values = made.element_values(_pick(made.columns, mode, index))
    return TemperatureMap(**made.drawing, labels=made.labels, values_c=values, caption=_caption(case, mode, index),
                          meshed=made.meshed, detail=_details(made, prepared, values),
                          centroids=made.centroids, case_range_c=(made.low_c, made.high_c))


def _details(made: CaseField, prepared, values: np.ndarray) -> list[str]:
    """Each element's hover lines after its value: its range over the run
    and its margin to its node's operating limits at the value shown."""
    limits = node_limits(prepared, made.names)
    low = made.element_values(made.column_min_c)
    high = made.element_values(made.column_max_c)
    out = []
    for k in range(len(values)):
        if not np.isfinite(values[k]):
            out.append("")
            continue
        line = f"over the run {low[k]:.1f} to {high[k]:.1f} °C"
        node = int(made.element_node[k])
        operating = limits.get(made.names[node], (None, None))[0] if node >= 0 else None
        if operating is not None:
            margin = min(values[k] - operating[0], operating[1] - values[k])
            line += f"<br>margin to operating {margin:+.1f} K"
        out.append(line)
    return out


def node_limits(prepared, names) -> dict:
    """``{node: (operating (low, high) or None, survival or None)}`` [degC]
    of the thermal nodes named ``names``, from the spacecraft's section."""
    try:
        nodes = {node.name: node for node in prepared.spacecraft.thermal.nodes}
    except AttributeError:
        return {}
    out = {}
    for name in names:
        node = nodes.get(name)
        if node is not None:
            out[name] = (_pair(getattr(node, "operating_c", None)), _pair(getattr(node, "survival_c", None)))
    return out


def _pair(limits) -> tuple | None:
    if limits is None:
        return None
    try:
        low, high = (float(v) for v in limits)
    except (TypeError, ValueError):
        return None
    return low, high


# -- one scale, readouts at a time (S4: TC-05, TC-06) -------------------------------------------------------------

@dataclass(frozen=True)
class CaseScale:
    """The colour scale of both 3D views (decision TV-01): ``bands`` equal
    bands from ``low_c`` to ``high_c`` [degC] in ``palette``;
    ``out_of_range`` adds the < and > bands of a fixed range."""

    low_c: float
    high_c: float
    bands: int = DEFAULT_BANDS
    palette: str = "Plasma"
    out_of_range: bool = False

    def edges(self) -> np.ndarray:
        return band_edges(self.low_c, self.high_c, self.bands)

    def colours(self) -> list[str]:
        return contour_band_colours(self.bands, self.palette if self.palette in CONTOUR_PALETTES else "Plasma")

    def outside(self) -> tuple[str, str]:
        """The colours below and above a fixed range."""
        return CONTOUR_OUT_OF_RANGE[self.palette if self.palette in CONTOUR_OUT_OF_RANGE else "Plasma"]

    def band_values(self, values: np.ndarray) -> np.ndarray:
        """Each value's entry of :meth:`palette_rgb`: 0 to bands - 1 the
        bands, then above, below and no node (NaN) (uint8)."""
        which = band_of(np.asarray(values, dtype=float), self.edges())
        out = np.where(which == -1, self.bands + 1, which)
        out = np.where(which == -2, self.bands + 2, out)
        return out.astype(np.uint8)

    def palette_rgb(self) -> list[list[int]]:
        """``[r, g, b]`` (0 to 255) of the bands, then above, below and no node."""
        below, above = self.outside()
        return [[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in self.colours() + [above, below, NO_TEMPERATURE_COLOUR]]

    def legend(self) -> list[str]:
        return legend_labels(self.edges(), self.out_of_range)


def case_scale(low_c: float, high_c: float, bands: int = DEFAULT_BANDS, fixed_range: tuple | None = None,
               palette: str = "Plasma") -> CaseScale:
    """The :class:`CaseScale` of a case whose coldest and hottest over the
    run are ``low_c`` and ``high_c``, or of ``fixed_range`` (with
    out-of-range bands)."""
    if fixed_range is not None:
        return CaseScale(float(fixed_range[0]), float(fixed_range[1]), int(bands), palette, True)
    return CaseScale(float(low_c), float(high_c), int(bands), palette, False)


def status_now(value_c: float, operating_c: tuple | None, survival_c: tuple | None) -> str:
    """A temperature against the limits, as ``thermal.results.limit_status``
    words it for a range: "below survival", "above survival", "below
    operating", "above operating", "within" or "none" (no limits)."""
    for limits, kind in ((survival_c, "survival"), (operating_c, "operating")):
        if limits is None:
            continue
        if value_c < limits[0]:
            return f"below {kind}"
        if value_c > limits[1]:
            return f"above {kind}"
    return "none" if operating_c is None and survival_c is None else "within"


def margin_now(value_c: float, operating_c: tuple | None, survival_c: tuple | None) -> float | None:
    """The margin [K] of a temperature to the nearer operating limit (or
    survival, without operating limits); negative outside; None without."""
    limits = operating_c if operating_c is not None else survival_c
    return None if limits is None else float(min(value_c - limits[0], limits[1] - value_c))


#: A status's (icon, ink token) in the readouts; the word is always shown beside it.
STATUS_LOOK = {"within": ("circle-check", "status.normal"), "none": ("", "text.secondary"),
               "below operating": ("triangle-alert", "status.caution"),
               "above operating": ("triangle-alert", "status.caution"),
               "below survival": ("octagon-alert", "status.critical"),
               "above survival": ("octagon-alert", "status.critical")}


@dataclass
class NodeReadout:
    """One named node at one time of a case."""

    name: str
    now_c: float  # [degC]
    min_c: float  # [degC] over the run
    max_c: float  # [degC] over the run
    operating_c: tuple | None
    survival_c: tuple | None
    margin_k: float | None  # [K] now, to the nearer limit (margin_now)
    status: str  # status_now
    heater: str = ""  # "on", "off", or "" for a node with no heater
    heater_w: float = 0.0  # [W] its heaters' power now


@dataclass
class Snapshot:
    """What the readouts show of a case at sample ``index``: the time, sunlit
    or in eclipse (None: not known), the heaters' power, every named node,
    and the hottest and coldest element ``(label, degC, element)`` (the
    element is -1 without a drawing)."""

    case: str
    index: int
    time_s: float  # [s]
    sunlit: bool | None
    heater_w: float  # [W]
    nodes: list
    hottest: tuple | None
    coldest: tuple | None


def index_at(time_s: np.ndarray, t: float) -> int:
    """The sample of ``time_s`` nearest to ``t`` [s]."""
    times = np.asarray(time_s, dtype=float)
    if not len(times):
        return 0
    k = int(np.clip(np.searchsorted(times, float(t)), 1, len(times) - 1)) if len(times) > 1 else 0
    if k and abs(times[k - 1] - t) <= abs(times[k] - t):
        k -= 1
    return k


def _sunlit(case, t: float) -> bool | None:
    loads = getattr(case, "loads", None)
    solar = getattr(loads, "solar_w", None)
    if solar is None or not len(getattr(loads, "time_s", ())):
        return None
    total = getattr(case, "_sms_solar", None)
    if total is None:
        total = np.asarray(solar, dtype=float).sum(axis=1)
        try:
            case._sms_solar = total
        except AttributeError:
            pass
    return bool(np.interp(t, loads.time_s, total) > 1e-9)


def _heaters_at(case, index: int) -> dict:
    """``{node: (on, power [W])}`` of the nodes with heaters at ``index``."""
    network = getattr(case, "network", None)
    heaters = list(getattr(network, "heaters", None) or [])
    if not heaters:
        return {}
    names = list(network.names)
    try:
        on_rows = case.solution.integration.heater_on
    except AttributeError:
        on_rows = np.zeros((0, len(heaters)), bool)
    out: dict = {}
    for k, heater in enumerate(heaters):
        node = names[int(heater.node)]
        on = bool(on_rows[min(index, len(on_rows) - 1), k]) if len(on_rows) and k < on_rows.shape[1] else False
        was_on, power = out.get(node, (False, 0.0))
        out[node] = (was_on or on, power + (float(heater.power_w) if on else 0.0))
    return out


def snapshot(case, index: int, prepared=None, made: CaseField | None = None) -> Snapshot:
    """The :class:`Snapshot` of ``case`` at sample ``index`` (clipped);
    ``made`` its :class:`CaseField` (the hottest and coldest elements),
    ``prepared`` the analysis's (the nodes' limits)."""
    times = np.asarray(case.time_s, dtype=float)
    index = int(min(max(index, 0), len(times) - 1))
    names = list(case.network.names)
    limits = node_limits(prepared, names) if prepared is not None else {}
    heaters = _heaters_at(case, index)
    nodes = []
    for name in names:
        series = np.asarray(case.temperature_c(name), dtype=float)
        now = float(series[index])
        operating, survival = limits.get(name, (None, None))
        on, power = heaters.get(name, (None, 0.0))
        nodes.append(NodeReadout(name, now, float(np.nanmin(series)), float(np.nanmax(series)), operating, survival,
                                 margin_now(now, operating, survival), status_now(now, operating, survival),
                                 "" if on is None else ("on" if on else "off"), power))
    hottest = coldest = None
    if made is not None and len(made.element_column):
        values = made.element_values(made.columns[min(index, len(made.columns) - 1)])
        if np.isfinite(values).any():
            hot, cold = int(np.nanargmax(values)), int(np.nanargmin(values))
            hottest = (made.labels[hot], float(values[hot]), hot)
            coldest = (made.labels[cold], float(values[cold]), cold)
    elif nodes:
        hot = max(nodes, key=lambda n: n.now_c)
        cold = min(nodes, key=lambda n: n.now_c)
        hottest, coldest = (hot.name, hot.now_c, -1), (cold.name, cold.now_c, -1)
    return Snapshot(case.name, index, float(times[index]), _sunlit(case, float(times[index])),
                    float(sum(power for _on, power in heaters.values())), nodes, hottest, coldest)


def node_anchor(made: CaseField, node: str) -> np.ndarray | None:
    """Where a pinned label of ``node`` points: the centroid of its element
    nearest to the middle of all its elements (on its surface, seen)."""
    if node not in made.names:
        return None
    mine = np.flatnonzero(made.element_node == made.names.index(node))
    if not len(mine):
        return None
    middle = made.centroids[mine].mean(axis=0)
    return made.centroids[mine[int(np.argmin(np.linalg.norm(made.centroids[mine] - middle, axis=1)))]]


#: The marker labels' words per colour mode: (the highest value shown, the lowest).
MARKER_TITLES = {MODES[0]: ("Highest maximum", "Lowest maximum"), MODES[1]: ("Highest minimum", "Lowest minimum"),
                 MODES[2]: ("Highest mean", "Lowest mean"), MODES[3]: ("Hottest", "Coldest")}
# Where the labels sit from their point [px]: the markers on the left, the pinned labels on the right.
_MARKER_OFFSETS = ((-110, -80), (-110, 80))  # on the left
_PIN_OFFSETS = ((120, -70), (120, 60), (150, -5), (90, -120), (90, 120), (170, 40))  # on the right


def map_annotations(made: CaseField, shot: Snapshot, markers: bool = True, pinned=(), values: np.ndarray | None = None,
                    mode: str = MODES[3]) -> list[dict]:
    """Labels in the 3D scene (Plotly ``scene.annotations``, so the
    figure's traces stay the same). With ``markers``, the elements of the
    highest and lowest of ``values`` (per element, the map shown; None:
    the hottest and coldest at the snapshot's time), named for ``mode``
    (:data:`MARKER_TITLES`); a label per ``pinned`` node with its name, its
    temperature at the snapshot's time and its status in words (colour is
    never the only cue)."""
    out = []

    def label(point, text: str, ink: str, offset: tuple) -> dict:
        return {"x": float(point[0]), "y": float(point[1]), "z": float(point[2]), "text": text, "showarrow": True,
                "arrowhead": 0, "arrowwidth": 1, "arrowcolor": TOKENS[ink], "ax": offset[0], "ay": offset[1],
                "bgcolor": TOKENS["bg.raised"], "bordercolor": TOKENS[ink], "borderwidth": 1, "borderpad": 4,
                "font": {"color": TOKENS["text.primary"], "size": 12}, "align": "left"}

    if markers:
        if values is not None and np.isfinite(values).any():
            hot, cold = int(np.nanargmax(values)), int(np.nanargmin(values))
            extremes = ((made.labels[hot], float(values[hot]), hot), (made.labels[cold], float(values[cold]), cold))
        else:
            extremes = (shot.hottest, shot.coldest)
        titles = MARKER_TITLES.get(mode, MARKER_TITLES[MODES[3]])
        for which, title, offset in zip(extremes, titles, _MARKER_OFFSETS, strict=True):
            if which is not None and which[2] >= 0:
                out.append(label(made.centroids[which[2]], f"{title} {which[1]:.1f} °C<br>{which[0]}",
                                 "text.secondary", offset))
    by_name = {n.name: n for n in shot.nodes}
    for k, node in enumerate(pinned):
        point = node_anchor(made, node)
        readout = by_name.get(node)
        if point is None or readout is None:
            continue
        ink = STATUS_LOOK.get(readout.status, STATUS_LOOK["none"])[1]
        status = "" if readout.status == "none" else f"<br>{readout.status}"
        heater = f"<br>heater {readout.heater}" if readout.heater else ""
        out.append(label(point, f"<b>{node}</b> {readout.now_c:.1f} °C{status}{heater}", ink,
                         _PIN_OFFSETS[k % len(_PIN_OFFSETS)]))
    return out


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


def map_spec(data: TemperatureMap, bands: int = DEFAULT_BANDS, fixed_range: tuple | None = None,
               palette: str = "Plasma", edges: bool = True, *, camera: dict | None = None,
               orthographic: bool = False, revision: int = 0, range_c: tuple | None = None,
               annotations=()) -> dict:
    """The figure (as Plotly writes it) of a :class:`TemperatureMap` (module docstring):
    ``bands`` equal bands over the map's range (or ``range_c``, ``(low,
    high)`` [degC]: the case's whole range, the scale Results › 3D View
    shares, TV-01), or over ``fixed_range`` with an out-of-range band on
    each side; ``palette`` a key of ``theme.palettes.CONTOUR_PALETTES``;
    ``edges`` draws each element's outline; ``annotations`` are labels in
    the scene (:func:`map_annotations`)."""
    if palette not in CONTOUR_PALETTES:
        palette = "Plasma"
    span = range_c if range_c is not None else data.range_c()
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
    if data.detail is not None:  # the range over the run and the margin, on lines of their own
        shown = [f"{text}<br>{more}" if more else text for text, more in zip(shown, data.detail, strict=True)]
    traces = []
    t = len(data.triangle_element)
    if t:
        v = data.vertices
        traces.append({"type": "mesh3d", "x": v[:, 0], "y": v[:, 1], "z": v[:, 2], "i": 3 * np.arange(t),
                       "j": 3 * np.arange(t) + 1, "k": 3 * np.arange(t) + 2, "name": "temperature",
                       "facecolor": element_colour[data.triangle_element],
                       "text": np.array(shown, dtype=object)[np.repeat(data.triangle_element, 3)],
                       "hovertemplate": "%{text}<extra></extra>", "flatshading": True, "showscale": False,
                       "meta": {"elements": True},  # a click names the element (model_view_widget.ELEMENT_MESSAGE)
                       "lighting": {"ambient": 0.75, "diffuse": 0.4, "specular": 0.02}})
    if edges and len(data.edge_x):
        traces.append({"type": "scatter3d", "x": data.edge_x, "y": data.edge_y, "z": data.edge_z, "mode": "lines",
                       "name": "element edges", "hoverinfo": "skip", "opacity": 0.55,
                       "line": {"color": TOKENS["text.primary"], "width": 1}})
    traces.append(_legend(limits, colours, below, above, fixed_range is not None))
    axis = {"visible": False, "showbackground": False}
    scene = {"xaxis": dict(axis), "yaxis": dict(axis), "zaxis": dict(axis), "aspectmode": "data",
             "bgcolor": TOKENS["bg.surface"], "annotations": list(annotations),
             "camera": dict(camera or {"eye": {"x": 1.4, "y": -1.4, "z": 0.9}},
                            projection={"type": "orthographic" if orthographic else "perspective"})}
    layout = {"scene": scene, "paper_bgcolor": TOKENS["bg.surface"], "showlegend": False,
              "margin": {"l": 0, "r": 0, "t": 0, "b": 28}, "uirevision": revision,
              "font": {"color": TOKENS["text.primary"]},
              "annotations": [{"text": data.caption, "showarrow": False, "xref": "paper", "yref": "paper",
                               "x": 0.0, "y": 0.0, "xanchor": "left", "yanchor": "top",
                               "font": {"color": TOKENS["text.secondary"]}}]}
    return {"data": traces, "layout": layout}


def preview_spec(mesh, owner: dict, caption: str, edges: bool = True, *, camera: dict | None = None,
                 orthographic: bool = False, revision: int = 0) -> dict:
    """The Generate dialog's preview (TG-01): the elements of ``mesh`` (a
    ``thermal.mesh.MeshModel``), each in its node's colour (``owner``:
    part -> node; parts in no node grey), hovering its node and part, and
    ``caption`` under it. Built like :func:`map_spec`."""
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
    if edges and len(drawing["edge_x"]):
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
    return {"data": traces, "layout": layout}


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
