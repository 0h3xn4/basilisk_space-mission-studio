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
"""The plots drawn by the C++ widget ``FigureGrid`` (``cpp/plots``, decision
CPP-8) in place of a web page: the figures are the ones the app builds
anyway, handed over as Plotly's description with the numbers beside it.

Without the library ``sms_plots`` (``gui.native_widgets``) :func:`library`
is None and the web page draws the plots, as before.
"""

from __future__ import annotations

import base64
import ctypes
import json
import math
from ctypes import POINTER, c_char_p, c_double, c_int, c_int64, c_void_p
from datetime import UTC, datetime, timedelta

import numpy as np
from PySide6.QtCore import QBuffer, QObject, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QWidget

from . import native_widgets
from .plot_page import filled_grid
from .theme import SIZE, TOKENS

_ABI = 1
_EVENT = ctypes.CFUNCTYPE(None, c_int, c_int, c_double)
_TAKE = ctypes.CFUNCTYPE(None, c_void_p, c_int64)
_DOUBLES = POINTER(c_double)
_SIGNATURES = {
    "sms_figures_new": (c_void_p, [c_void_p, _EVENT]),
    "sms_figures_cells": (None, [c_void_p, c_int, c_int, c_int, c_char_p, c_char_p, c_char_p, c_int]),
    "sms_figures_set": (c_int, [c_void_p, c_int, c_char_p, c_int, _DOUBLES, POINTER(c_int64), c_int64]),
    "sms_figures_select": (None, [c_void_p, c_int]),
    "sms_figures_cursor": (None, [c_void_p, _DOUBLES, c_int]),
    "sms_figures_picture": (None, [c_void_p, c_int, c_int, c_int, c_int, c_char_p, _TAKE]),
}
_EPOCH = datetime(1970, 1, 1)
_LAYOUT_KEYS = ("title", "font", "margin", "xaxis", "yaxis", "legend", "showlegend", "hovermode", "hoverlabel",
                "shapes", "annotations", "colorway")
_ARRAYS = ("x", "y", "customdata")


def library() -> ctypes.CDLL | None:
    """The library, or None where this installation has none that fits."""
    return native_widgets.library("sms_plots", "SMS_PLOTS_LIBRARY", _ABI, _SIGNATURES)


def _milliseconds(moment: datetime) -> float:
    """UTC, with or without a time zone, as milliseconds since 1970."""
    if moment.tzinfo is not None:
        moment = moment.astimezone(UTC).replace(tzinfo=None)
    return (moment - _EPOCH) / timedelta(milliseconds=1)


def milliseconds(text: str) -> float:
    """The date axis' number of a UTC text, the other way round from :func:`date_text`."""
    return _milliseconds(datetime.fromisoformat(text))


def date_text(milliseconds: float) -> str:
    """The moment as the plots' x values say it: ``2030-01-01 08:30:00.500``."""
    return (_EPOCH + timedelta(milliseconds=milliseconds)).isoformat(sep=" ")


def _numbers(values, axis: dict) -> np.ndarray:
    """A trace's ``x`` or ``y`` as numbers; what they stand for (dates,
    names) goes into ``axis``."""
    if isinstance(values, dict):  # Plotly's packed array
        values = np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"])
    if isinstance(values, np.ndarray) and values.dtype.kind in "fiub":
        return values.astype(float, copy=False)
    given = next((v for v in values if v is not None), None)
    if isinstance(given, datetime):
        axis["type"] = "date"
        return np.array([math.nan if v is None else _milliseconds(v) for v in values], dtype=float)
    if isinstance(given, str):
        axis["type"] = "category"
        names = axis.setdefault("names", [])
        names += [name for name in dict.fromkeys(values) if name is not None and name not in names]
        return np.array([math.nan if v is None else names.index(v) for v in values], dtype=float)
    return np.array([math.nan if v is None else v for v in values], dtype=float)


def _in_order(axis: dict, arrays: list[np.ndarray]) -> None:
    """Put the names of a category axis in the order it asks for."""
    names, order = axis.get("names"), axis.get("categoryorder", "")
    if not names or not order.startswith("category "):
        return
    ordered = sorted(names, reverse=order.endswith("descending"))
    place = np.array([ordered.index(name) for name in names], dtype=float)
    for array in arrays:
        known = np.isfinite(array)
        array[known] = place[array[known].astype(int)]
    axis["names"] = ordered


def described(figure) -> tuple[str, list[np.ndarray]]:
    """``figure`` (a ``go.Figure`` or its JSON form, a dict) as the JSON and
    the arrays ``sms_figures_set`` takes."""
    spec = figure if isinstance(figure, dict) else figure.to_plotly_json()
    layout = {key: spec["layout"][key] for key in _LAYOUT_KEYS if key in spec["layout"]}
    layout["xaxis"], layout["yaxis"] = dict(layout.get("xaxis", {})), dict(layout.get("yaxis", {}))
    arrays: list[np.ndarray] = []
    of_axis: dict[str, list] = {"x": [], "y": []}
    traces = []
    for trace in spec["data"]:
        shown = {key: value for key, value in trace.items() if key not in _ARRAYS}
        for key in _ARRAYS:
            if trace.get(key) is not None:
                numbers = _numbers(trace[key], layout.get(f"{key}axis", {}))
                of_axis.get(key, []).append(numbers)
                shown[key] = {"array": len(arrays)}
                arrays.append(numbers)
        traces.append(shown)
    _in_order(layout["xaxis"], of_axis["x"])
    _in_order(layout["yaxis"], of_axis["y"])
    text = json.dumps({"data": traces, "layout": layout}, default=_plain)
    return text, arrays


def _plain(value):
    if isinstance(value, datetime):  # a band's ends on a date axis
        return _milliseconds(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"{type(value).__name__} is not JSON")


def text_figure(text: str) -> dict:
    """A figure without data that says ``text`` in its middle."""
    colour = {"font": {"color": TOKENS["text.primary"]}, "xaxis": {"visible": False, "tickfont": {
        "color": TOKENS["text.secondary"], "size": SIZE["body"]}}, "yaxis": {"visible": False}}
    return {"data": [], "layout": {**colour, "annotations": [{"text": text}]}}


def on_page(picture: bytes, fmt: str, colour: str) -> bytes:
    """``picture`` (:meth:`NativePlots.picture`, without a background) on a
    page of ``colour``."""
    if fmt == "svg":
        head, mark, rest = picture.partition(b">")
        return head + mark + f'<rect width="100%" height="100%" fill="{colour}"/>'.encode() + rest
    image = QImage.fromData(picture)
    page = QImage(image.size(), QImage.Format.Format_RGB32)
    page.fill(QColor(colour))
    painter = QPainter(page)
    painter.drawImage(0, 0, image)
    painter.end()
    buffer = QBuffer()
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    page.save(buffer, "PNG")
    return buffer.data().data()


class NativePlots(QObject):
    """The C++ grid of figures and what the user does on it."""

    #: Figure and x, a number of its axis (a date in milliseconds); NaN when the pointer left the plot.
    hovered = Signal(int, float)
    clicked = Signal(int, float)
    selected = Signal(int)
    lineage_asked = Signal(int)

    def __init__(self, parent: QWidget | None = None, lineage: bool = False):
        super().__init__(parent)
        from shiboken6 import Shiboken

        self._library = library()
        self._lineage = lineage
        self._event = _EVENT(self._on_event)  # kept: the widget calls it as long as it lives
        address = self._library.sms_figures_new(None if parent is None else Shiboken.getCppPointer(parent)[0],
                                                self._event)
        self._grid = address
        self.widget = native_widgets.adopt(address, QWidget)
        self._shown: list = []

    def _on_event(self, what: int, index: int, x: float) -> None:
        kind = chr(what)
        if kind == "h":
            self.hovered.emit(index, x)
        elif kind == "c":
            self.clicked.emit(index, x)
        else:
            (self.selected if kind == "s" else self.lineage_asked).emit(index)

    def show(self, figures: list, layout: str = "1x1", selected: int = 0, linked: list[bool] | None = None) -> None:
        """Show ``figures`` in the grid ``layout``; a figure that its cell
        shows already is not sent again."""
        _rows, columns, _last = filled_grid(layout, len(figures))
        colours = [TOKENS[name].encode() for name in ("bg.surface", "border.subtle", "accent")]
        self._library.sms_figures_cells(self._grid, len(figures), columns, selected, *colours, int(self._lineage))
        for index, figure in enumerate(figures):
            if index < len(self._shown) and self._shown[index] is figure:
                continue
            text, arrays = described(figure)
            values = np.concatenate(arrays) if arrays else np.zeros(1)
            starts = np.concatenate([[0], np.cumsum([len(a) for a in arrays], dtype=np.int64)]).astype(np.int64)
            if self._library.sms_figures_set(self._grid, index, text.encode(), int(linked is None or linked[index]),
                                             values.ctypes.data_as(_DOUBLES), starts.ctypes.data_as(POINTER(c_int64)),
                                             len(arrays)):
                raise ValueError("the native plots cannot read this figure")
        self._shown = list(figures)

    def select(self, index: int) -> None:
        self._library.sms_figures_select(self._grid, index)

    def set_cursor(self, x: list[float | None]) -> None:
        """The time cursor of each figure, in its axis' numbers."""
        at = (c_double * len(x))(*[math.nan if value is None else value for value in x])
        self._library.sms_figures_cursor(self._grid, at, len(x))

    def picture(self, index: int, fmt: str, footer: list[str], width: int = 700, height: int = 450) -> bytes:
        """Figure ``index`` as it is shown: a PNG of twice ``width`` x
        ``height`` or an SVG text, with ``footer``'s lines under it."""
        taken: list[bytes] = []
        take = _TAKE(lambda address, size: taken.append(ctypes.string_at(address, size) if size else b""))
        self._library.sms_figures_picture(self._grid, index, ord(fmt[0]), width, height, "\n".join(footer).encode(),
                                          take)
        if not taken or not taken[0]:
            raise ValueError(f"Could not render the plot to {'an SVG' if fmt == 'svg' else 'a PNG'} image.")
        return taken[0]
