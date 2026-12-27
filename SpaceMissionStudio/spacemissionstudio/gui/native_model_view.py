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
"""The 3D figures of the model editor, the thermal pages and the 3D plots of
Results (``monte_carlo_insight.InsightPlot``) drawn by the
C++ widget ``ModelView`` (``cpp/view3d``, decision CPP-10) in place of a web
page. The figures are the ones the app builds anyway
(``model_view_widget.model_spec``, ``thermal_map.map_spec``);
:func:`described` says them in the widget's words, with the numbers beside.

Without the library ``sms_view3d`` (``gui.native_view3d``) the web page
draws them, as before.
"""

from __future__ import annotations

import base64
import ctypes
import json
import math
from ctypes import c_double, c_int64

import numpy as np
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QWidget

from . import native_view3d, native_widgets
from .theme import TOKENS, ui_font
from .theme.plotly_template import TRANSPARENT

# Plotly's own values, where a figure does not say another.
_EYE = {"x": 1.25, "y": 1.25, "z": 1.25}
_UP = {"x": 0.0, "y": 0.0, "z": 1.0}
_CENTRE = {"x": 0.0, "y": 0.0, "z": 0.0}
_LIGHTING = {"ambient": 0.8, "diffuse": 0.8, "specular": 0.05}
_MARKERS = {"diamond": "diamond", "circle-open": "ring", "cross": "cross"}  # Plotly's symbol -> the view's; else a disc
_MARKS = 6  # [-] about this many numbers on a colour bar that names none


def _array(values, kind=float) -> np.ndarray:
    if isinstance(values, dict):  # Plotly's packed array
        values = np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"])
    if isinstance(values, np.ndarray) and values.dtype.kind in "fiub":
        return values.astype(kind, copy=False)
    return np.array([math.nan if v is None else v for v in values], dtype=kind)


def _colour(text: str) -> str:
    """``#rrggbb`` of a figure's colour, which may be ``rgb(r, g, b)``."""
    if not text.startswith("rgb("):
        return text
    return "#" + "".join(f"{int(round(float(part))):02x}" for part in text[4:-1].split(","))


def _numbered(values) -> tuple[list, np.ndarray]:
    """The different ones of ``values`` and which one each is."""
    values = values.tolist() if isinstance(values, np.ndarray) else values
    place = {value: k for k, value in enumerate(dict.fromkeys(values))}
    return list(place), np.fromiter((place[value] for value in values), dtype=float, count=len(values))


def _triangles(surface: dict) -> dict:
    """A surface of one colour as the triangles between its points."""
    points = {axis: np.asarray(surface[axis], dtype=float) for axis in "xyz"}
    rows, columns = points["x"].shape
    corner = np.arange(rows * columns).reshape(rows, columns)
    a, b, c, d = corner[:-1, :-1].ravel(), corner[:-1, 1:].ravel(), corner[1:, 1:].ravel(), corner[1:, :-1].ravel()
    return surface | {axis: values.ravel() for axis, values in points.items()} | {
        "type": "mesh3d", "color": surface["colorscale"][0][1], "i": np.concatenate([a, a]),
        "j": np.concatenate([b, c]), "k": np.concatenate([c, d])}


def nice_step(size_m: float, lines: int = 10) -> float:
    """A grid spacing of 1, 2 or 5 times a power of ten that gives about
    ``lines`` lines across ``size_m``."""
    raw = max(float(size_m), 1e-6) / max(lines, 1)
    power = 10.0 ** np.floor(np.log10(raw))
    return float(next(m for m in (1.0, 2.0, 5.0, 10.0) if m * power >= raw * 0.999) * power)


def _bar(marker: dict) -> dict:
    """The colour bar of a trace's ``marker``."""
    import plotly.colors

    bar, low, high = marker.get("colorbar", {}), float(marker["cmin"]), float(marker["cmax"])
    if "tickvals" in bar:
        marks = zip(bar["tickvals"], bar["ticktext"], strict=True)
    else:
        step = nice_step(high - low, _MARKS)
        digits = max(0, -math.floor(math.log10(step) + 1e-9))
        marks = ((k * step, f"{k * step:.{digits}f}") for k in range(math.ceil(low / step), math.floor(high / step) + 1))
    scale = marker["colorscale"]
    if isinstance(scale, str):
        scale = plotly.colors.get_colorscale(scale)
    stops = [[float(at), _colour(colour)] for at, colour in scale]
    return {"title": bar.get("title", {}).get("text", ""), "length": bar.get("len", 1.0),
            "left": bar.get("x", 1.0) < 0.5, "stops": stops,
            "marks": [[(float(value) - low) / (high - low), text] for value, text in marks]}


class _Arrays:
    """The numbers beside the description, one after the other."""

    def __init__(self) -> None:
        self.all: list[np.ndarray] = []

    def add(self, values: np.ndarray) -> dict:
        self.all.append(np.ascontiguousarray(values, dtype=float).ravel())
        return {"array": len(self.all) - 1}


def _trace(trace: dict, arrays: _Arrays, legend: bool = False) -> dict:
    """One trace of a figure for the widget; ``legend``: the figure has one."""
    if trace["type"] == "surface":
        trace = _triangles(trace)
    points = np.column_stack([_array(trace[axis]) for axis in "xyz"])
    meta = trace.get("meta") or {}
    shown = {"name": trace.get("name", ""), "points": arrays.add(points), "opacity": trace.get("opacity", 1.0),
             "elements": bool(meta.get("elements")),
             "legend": legend and trace.get("showlegend", trace["type"] == "scatter3d")}
    if "part" in meta:
        shown["part"] = meta["part"]
    custom = trace.get("customdata")
    if "handle" in meta:
        shown["works"] = [meta["handle"]]
    elif "%{customdata" in trace.get("hovertemplate", ""):
        shown["custom"] = arrays.add(_array(custom))
    elif custom is not None:
        shown["works"] = list(custom)
    text = trace.get("text")
    if trace.get("hovertemplate") and trace.get("hoverinfo") != "skip":
        shown["hover"] = trace["hovertemplate"].partition("<extra>")[0]
    if text is not None:
        names, which = _numbered([text] if isinstance(text, str) else text)
        shown |= {"texts": names, "text": arrays.add(which)}
    if trace["type"] == "mesh3d":
        shown["triangles"] = arrays.add(np.column_stack([_array(trace[corner]) for corner in "ijk"]))
        if "color" in trace:
            shown["colour"] = _colour(trace["color"])
        if "facecolor" in trace:
            names, which = _numbered(trace["facecolor"])
            shown |= {"palette": [_colour(name) for name in names], "colours": arrays.add(which)}
        lighting = _LIGHTING | trace.get("lighting", {})
        shown["lighting"] = [lighting[name] for name in ("ambient", "diffuse", "specular")]
        return shown
    mode, line, marker = trace.get("mode", ""), trace.get("line", {}), trace.get("marker", {})
    size = marker.get("size", 6.0)
    ink = trace.get("textfont", {}).get("color") or TOKENS["text.primary"]
    shown |= {"lines": "lines" in mode, "words": "text" in mode, "ink": _colour(ink),
              "markers": "markers" in mode and marker.get("opacity", 1.0) > 0.0,
              "below": trace.get("textposition", "").startswith("bottom"), "dashed": line.get("dash") == "dash",
              "width": line.get("width", 2.0), "colour": _colour(line.get("color", TOKENS["text.primary"])),
              "sizes": [float(s) for s in np.atleast_1d(size)], "mark": _MARKERS.get(marker.get("symbol"), "")}
    if shown["markers"]:
        shown["markerColour"] = _colour(marker["color"])
    return shown


def described(figure) -> tuple[bytes, np.ndarray, np.ndarray]:
    """``figure`` (one with one 3D scene, as Plotly writes it, or a ``go.Figure``) as
    ``sms_model_view_set`` takes it: the JSON, the numbers of all arrays,
    and where each begins and the last one ends."""
    spec = figure if isinstance(figure, dict) else figure.to_plotly_json()
    layout, scene = spec["layout"], spec["layout"]["scene"]
    arrays = _Arrays()
    camera, margin, title = scene.get("camera", {}), layout.get("margin", {}), layout.get("title") or {}
    background = scene.get("bgcolor") or layout["paper_bgcolor"]
    if background == TRANSPARENT:  # the colour of the page around it
        background = TOKENS["bg.surface"]
    said = {
        "traces": [_trace(trace, arrays, layout.get("showlegend") is True) for trace in spec["data"]],
        "camera": {name: [float((camera.get(name) or otherwise)[axis]) for axis in "xyz"]
                   for name, otherwise in (("eye", _EYE), ("up", _UP), ("center", _CENTRE))},
        "parallel": camera.get("projection", {}).get("type") == "orthographic",
        "revision": str(layout.get("uirevision", "")),
        "background": _colour(background),
        "ink": TOKENS["text.primary"], "muted": TOKENS["text.secondary"],
        "raised": TOKENS["bg.raised"], "border": TOKENS["border.strong"],
        "title": title.get("text", ""), "titleSize": title["font"]["size"] if title else 0,
        "top": margin.get("t", 0) if title else 0,
        "bottom": margin.get("b", 0),
        "caption": next((note["text"] for note in layout.get("annotations", ())), ""),
        "notes": [{"at": [note["x"], note["y"], note["z"]], "text": note["text"], "offset": [note["ax"], note["ay"]],
                   "border": _colour(note["bordercolor"])} for note in scene.get("annotations", ())],
    }
    bar = next((trace["marker"] for trace in spec["data"] if trace.get("marker", {}).get("showscale")), None)
    if bar is not None:
        said["bar"] = _bar(bar)
    axis = scene["xaxis"]
    if axis.get("visible", True):
        titles = [scene[f"{name}axis"].get("title", "") for name in "xyz"]
        said["axes"] = {"titles": [title["text"] if isinstance(title, dict) else title for title in titles],
                        "grid": axis["gridcolor"], "zero": axis["zerolinecolor"]}
    starts = np.cumsum([0] + [len(values) for values in arrays.all], dtype=np.int64)
    return json.dumps(said).encode(), np.concatenate(arrays.all or [np.zeros(1)]), starts


class NativeModelView(QObject):
    """The C++ view of a 3D figure and what the user does in it."""

    #: The name of the part clicked.
    part_picked = Signal(str)
    #: What the handle clicked does ("move +x").
    handle_clicked = Signal(str)
    #: The number of the corner clicked, on a figure of elements.
    corner_clicked = Signal(int)
    #: The camera the user turned to, as Plotly says it.
    camera_moved = Signal(dict)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        from shiboken6 import Shiboken

        self._library = native_view3d.library()
        self._done = native_view3d.DONE(self._on_done)  # kept: the widget calls it as long as it lives
        self._view = self._library.sms_model_view_new(None if parent is None else Shiboken.getCppPointer(parent)[0],
                                                      self._done)
        self.widget = native_widgets.adopt(self._view, QWidget)
        self.widget.setFont(ui_font("small"))

    def _on_done(self, what: int, value: bytes) -> None:
        signal = {"p": self.part_picked, "w": self.handle_clicked, "e": self.corner_clicked, "c": self.camera_moved}
        signal[chr(what)].emit(json.loads(value)[0])

    def show(self, built: tuple[bytes, np.ndarray, np.ndarray]) -> None:
        """Show what :func:`described` made of a figure."""
        text, values, starts = built
        if self._library.sms_model_view_set(self._view, text, values.ctypes.data_as(ctypes.POINTER(c_double)),
                                            starts.ctypes.data_as(ctypes.POINTER(c_int64)), c_int64(len(starts) - 1)):
            raise ValueError("the 3D view cannot read this figure")

    def state(self) -> dict:
        """What is shown, for the tests."""
        return json.loads(native_view3d.taken(self._library.sms_model_view_state, self._view))

    def picture(self) -> bytes:
        """The view as a PNG file; empty where the computer cannot draw."""
        return native_view3d.taken(self._library.sms_model_view_picture, self._view)
