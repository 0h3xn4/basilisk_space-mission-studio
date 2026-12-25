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
"""The thermal analysis's plots as SVG text (decisions T-31 and T-40): the
temperatures of a case with a node's operating and survival bands, and a
node's heat flows by kind. Plain SVG, written here, so the same content is
on screen (Run › Thermal shows it), in an exported SVG and, rendered by Qt,
in an exported PNG; no plotting library and no browser are needed, and the
command line can write it too.

The defaults (900 x 420, white, DejaVu Sans, :data:`COLOURS`) make the
exported files. The screen copy passes its own size and a ``style``
(:data:`STYLE_KEYS`; the GUI takes it from its theme), so the same plot is
drawn at the view's size and in the theme's colours and fonts.

The screen copy can also do more than the file (thermal review TH-10):
:func:`temperature_figure` and :func:`heat_flow_figure` return the SVG
with a :class:`Frame`, where the plot area, its scales, the legend and the
series' full data are, so the view can read a value under the pointer,
hide a series from its legend entry and zoom into a time span; eclipse
bands and an orbit-count axis are options of theirs. The defaults draw
what :func:`temperature_svg` and :func:`heat_flow_svg` always drew."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from html import escape

import numpy as np

# Colour-blind safe categorical colours (Okabe and Ito), then greys.
COLOURS = ("#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9", "#F0E442", "#000000", "#999999",
           "#666666")
_OPERATING = "#009E73"
_SURVIVAL = "#D55E00"
_FLOW_KINDS = ("solar", "albedo", "infrared", "emitted", "conduction", "heat pipes", "radiation", "dissipation",
               "heater")
_FONT = "font-family='DejaVu Sans, Arial, sans-serif'"
#: What a ``style`` gives: the background, the text, the secondary text
#: (ticks and axis titles), the grid and the plot frame colours; the text
#: and number font families; the text and title sizes [px] and the title's
#: weight; the series colours in order; the operating and survival band
#: colours.
STYLE_KEYS = ("background", "text", "muted", "grid", "frame", "font", "mono", "size", "title_size", "title_weight",
              "colours", "operating", "survival")


# The time axis: "h" (the default, the exported files' axis) or "s" (the
# screen copy with Settings > Plot units "As recorded"): (seconds per unit,
# axis title).
TIME_UNITS = {"h": (3600.0, "Time from the run's start [h]"), "s": (1.0, "Time from the run's start [s]")}
#: The orbit-count axis of the screen copy (TH-10): time over the case's orbit period.
ORBIT_AXIS = "Orbits from the run's start [-]"
#: Below this sunlit fraction (the run's eclipse factor) a time is in eclipse.
ECLIPSE_BELOW = 0.5
_HIDDEN_OPACITY = 0.4  # a hidden series' legend entry, drawn faint


@dataclass
class Series:
    """One line of a plot, at full resolution: ``x`` in the axis's unit."""

    name: str
    colour: str
    x: np.ndarray
    y: np.ndarray


@dataclass
class Frame:
    """Where a screen copy's parts are, in the picture's pixels, and what
    its axes show (TH-10): the plot area (``left``, ``top``, ``width``,
    ``height``), the x and y ranges, the seconds per x unit, the axis
    titles and the value unit, the series shown, every series' legend
    entry (``name -> (x, y, width, height)``; hidden ones too) and the
    hidden series' names."""

    left: float
    top: float
    width: float
    height: float
    x_range: tuple[float, float]
    y_range: tuple[float, float]
    seconds_per_x: float
    x_title: str
    unit: str
    series: list[Series] = field(default_factory=list)
    legend: dict = field(default_factory=dict)
    hidden: frozenset = frozenset()

    def to_x(self, px: float) -> float:
        """The x value at picture pixel ``px``."""
        return self.x_range[0] + (px - self.left) / self.width * (self.x_range[1] - self.x_range[0])

    def to_px(self, x: float, y: float) -> tuple[float, float]:
        """The picture pixel of (``x``, ``y``)."""
        return (self.left + (x - self.x_range[0]) / (self.x_range[1] - self.x_range[0]) * self.width,
                self.top + (self.y_range[1] - y) / (self.y_range[1] - self.y_range[0]) * self.height)


@dataclass
class Figure:
    """A screen copy: its SVG text and its :class:`Frame`."""

    svg: str
    frame: Frame


def eclipses(case) -> list[tuple[float, float]]:
    """The case's eclipses as ``(start, end)`` [s] on its times: where the
    run's eclipse factor is below :data:`ECLIPSE_BELOW`. Empty when the
    case does not carry its sunlight (``CaseResult.sunlight``)."""
    sunlight = getattr(case, "sunlight", None)
    if sunlight is None:
        return []
    time_s, factor = (np.asarray(a, dtype=float) for a in sunlight)
    if len(time_s) < 2:
        return []
    dark = np.interp(case.time_s, time_s, factor) < ECLIPSE_BELOW
    spans, t, start = [], case.time_s, None
    for k, d in enumerate(dark):
        if d and start is None:
            start = float(t[k])
        elif not d and start is not None:
            spans.append((start, float(t[k])))
            start = None
    if start is not None:
        spans.append((start, float(t[-1])))
    return spans


def period_s(case) -> float:
    """The case's orbit period [s] (``CaseResult.period_s``), or inf."""
    value = getattr(case, "period_s", None)
    return float(value) if value is not None and math.isfinite(value) and value > 0 else math.inf


def _ticks(low: float, high: float, count: int = 6) -> list[float]:
    """Round tick values covering [low, high]."""
    if not math.isfinite(low) or not math.isfinite(high) or high <= low:
        return [low]
    raw = (high - low) / max(count - 1, 1)
    magnitude = 10.0 ** math.floor(math.log10(raw))
    step = next(m * magnitude for m in (1.0, 2.0, 2.5, 5.0, 10.0) if m * magnitude >= raw)
    first = math.ceil(low / step) * step
    return [first + i * step for i in range(int((high - first) / step + 1e-9) + 1)]


def _number(value: float) -> str:
    return f"{value:g}" if abs(value) >= 1e-9 else "0"


class _Axes:
    """A plot area, its scales and the SVG drawn into it."""

    def __init__(self, width: int, height: int, x: tuple[float, float], y: tuple[float, float], title: str,
                 x_label: str, y_label: str, legend: int, style: dict | None = None):
        self.width, self.height = width, height
        self.left, self.right, self.top = 64, 16 + (170 if legend else 0), 34
        self.bottom = 46
        self.x0, self.x1 = x
        self.y0, self.y1 = y
        self.style = style
        if style is None:  # the exported files: exactly as before (T-31)
            self.grid_colour, self.frame_colour, self.secondary = "#e3e3e3", "#555555", ""
            self.parts = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
                          f"viewBox='0 0 {width} {height}' {_FONT} font-size='12'>",
                          f"<rect width='{width}' height='{height}' fill='#ffffff'/>",
                          f"<text x='{self.left}' y='20' font-size='14' font-weight='bold'>{escape(title)}</text>"]
        else:  # the screen copy, in the given style (T-40)
            self.grid_colour, self.frame_colour = style["grid"], style["frame"]
            self.secondary = f" fill='{style['muted']}'"
            self.parts = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
                          f"viewBox='0 0 {width} {height}' font-family='{escape(style['font'])}' "
                          f"font-size='{style['size']}' fill='{style['text']}'>",
                          f"<rect width='{width}' height='{height}' fill='{style['background']}'/>",
                          f"<text x='{self.left}' y='20' font-size='{style['title_size']}' "
                          f"font-weight='{style['title_weight']}'>{escape(title)}</text>"]
        self._grid(x_label, y_label)
        self._legend_y = self.top
        self.clip = ""  # a zoomed screen copy clips its lines and bands to the plot area (TH-10)
        self.legend_boxes: dict = {}  # name -> (x, y, width, height) of its legend entry

    def clip_to_plot(self) -> None:
        """Clip what is drawn after this to the plot area."""
        self.parts.append(f"<clipPath id='plot-area'><rect x='{self.left}' y='{self.top}' "
                          f"width='{self.plot_width:.1f}' height='{self.plot_height:.1f}'/></clipPath>")
        self.clip = " clip-path='url(#plot-area)'"

    @property
    def plot_width(self) -> float:
        return self.width - self.left - self.right

    @property
    def plot_height(self) -> float:
        return self.height - self.top - self.bottom

    def px(self, x: float) -> float:
        return self.left + (x - self.x0) / (self.x1 - self.x0) * self.plot_width

    def py(self, y: float) -> float:
        return self.top + (self.y1 - y) / (self.y1 - self.y0) * self.plot_height

    def _grid(self, x_label: str, y_label: str) -> None:
        bottom = self.top + self.plot_height
        grid, secondary = self.grid_colour, self.secondary
        number = secondary if self.style is None else f" font-family='{escape(self.style['mono'])}'{secondary}"
        for tick in _ticks(self.x0, self.x1):
            x = self.px(tick)
            self.parts.append(f"<line x1='{x:.1f}' y1='{self.top}' x2='{x:.1f}' y2='{bottom:.1f}' stroke='{grid}'/>")
            self.parts.append(f"<text x='{x:.1f}' y='{bottom + 16:.1f}' text-anchor='middle'{number}>"
                              f"{_number(tick)}</text>")
        for tick in _ticks(self.y0, self.y1):
            y = self.py(tick)
            self.parts.append(f"<line x1='{self.left}' y1='{y:.1f}' x2='{self.left + self.plot_width:.1f}' "
                              f"y2='{y:.1f}' stroke='{grid}'/>")
            self.parts.append(f"<text x='{self.left - 6}' y='{y + 4:.1f}' text-anchor='end'{number}>"
                              f"{_number(tick)}</text>")
        self.parts.append(f"<rect x='{self.left}' y='{self.top}' width='{self.plot_width:.1f}' "
                          f"height='{self.plot_height:.1f}' fill='none' stroke='{self.frame_colour}'/>")
        self.parts.append(f"<text x='{self.left + self.plot_width / 2:.1f}' y='{self.height - 8}' "
                          f"text-anchor='middle'{secondary}>{escape(x_label)}</text>")
        self.parts.append(f"<text transform='translate(16 {self.top + self.plot_height / 2:.1f}) rotate(-90)' "
                          f"text-anchor='middle'{secondary}>{escape(y_label)}</text>")

    def band(self, low: float, high: float, colour: str, opacity: float) -> None:
        low, high = max(low, self.y0), min(high, self.y1)
        if high <= low:
            return
        self.parts.append(f"<rect x='{self.left}' y='{self.py(high):.1f}' width='{self.plot_width:.1f}' "
                          f"height='{self.py(low) - self.py(high):.1f}' fill='{colour}' fill-opacity='{opacity}'/>")

    def span(self, start: float, end: float, colour: str, opacity: float) -> None:
        """A full-height band from x ``start`` to ``end`` (an eclipse)."""
        start, end = max(start, self.x0), min(end, self.x1)
        if end <= start:
            return
        self.parts.append(f"<rect x='{self.px(start):.1f}' y='{self.top}' width='{self.px(end) - self.px(start):.1f}'"
                          f" height='{self.plot_height:.1f}' fill='{colour}' fill-opacity='{opacity}'/>")

    def line(self, x: np.ndarray, y: np.ndarray, colour: str, dash: str = "", width: float = 1.6) -> None:
        points = " ".join(f"{self.px(a):.1f},{self.py(b):.1f}" for a, b in zip(x, y, strict=True))
        dashed = f" stroke-dasharray='{dash}'" if dash else ""
        self.parts.append(f"<polyline points='{points}' fill='none' stroke='{colour}' stroke-width='{width}'"
                          f"{dashed}{self.clip}/>")

    def legend(self, label: str, colour: str, kind: str = "line", hidden: bool = False) -> None:
        x = self.width - self.right + 12
        y = self._legend_y + 8
        faint = f" opacity='{_HIDDEN_OPACITY}'" if hidden else ""
        if kind == "band":
            self.parts.append(f"<rect x='{x}' y='{y - 6}' width='18' height='10' fill='{colour}' "
                              f"fill-opacity='0.25'{faint}/>")
        else:
            self.parts.append(f"<line x1='{x}' y1='{y}' x2='{x + 18}' y2='{y}' stroke='{colour}' "
                              f"stroke-width='2'{faint}/>")
        self.parts.append(f"<text x='{x + 24}' y='{y + 4}'{faint}>{escape(label)}</text>")
        self.legend_boxes[label] = (float(x), float(y - 9), float(self.right - 16), 18.0)
        self._legend_y += 18

    def frame(self, seconds_per_x: float, x_title: str, unit: str, series: list, hidden) -> Frame:
        return Frame(float(self.left), float(self.top), float(self.plot_width), float(self.plot_height),
                     (self.x0, self.x1), (self.y0, self.y1), seconds_per_x, x_title, unit, series,
                     dict(self.legend_boxes), frozenset(hidden))

    def text(self) -> str:
        return "\n".join(self.parts + ["</svg>"]) + "\n"


def _decimated(time_s: np.ndarray, values: np.ndarray, most: int = 1500) -> tuple[np.ndarray, np.ndarray]:
    """At most ``most`` points, keeping every sample's minimum and maximum
    within a stride (so a peak is never lost)."""
    n = len(time_s)
    if n <= most:
        return time_s, values
    stride = math.ceil(n / (most / 2))
    keep = []
    for start in range(0, n, stride):
        block = values[start:start + stride]
        keep += sorted({start + int(np.argmin(block)), start + int(np.argmax(block))})
    keep = np.array(keep)
    return time_s[keep], values[keep]


def _x_axis(case, time_unit: str) -> tuple[float, str]:
    """(seconds per x unit, axis title) of ``time_unit``: :data:`TIME_UNITS`
    or "orbit" (:data:`ORBIT_AXIS`; hours when the period is unknown)."""
    if time_unit == "orbit":
        period = period_s(case)
        return (period, ORBIT_AXIS) if math.isfinite(period) else TIME_UNITS["h"]
    return TIME_UNITS[time_unit]


def _span(x: np.ndarray, x_range: tuple[float, float] | None) -> tuple[tuple[float, float], slice]:
    """The x range shown and the samples to draw for it: all, or those in
    ``x_range`` and one more each side (the clip cuts them at the edge)."""
    if x_range is None:
        return (float(x[0]), float(x[-1]) if x[-1] > x[0] else float(x[0]) + 1), slice(None)
    low, high = float(min(x_range)), float(max(x_range))
    if high <= low:
        high = low + 1e-9
    first = max(int(np.searchsorted(x, low, side="right")) - 1, 0)
    last = min(int(np.searchsorted(x, high, side="left")) + 1, len(x))
    return (low, high), slice(first, max(last, first + 1))


def temperature_svg(case, nodes: list[str] | None = None, band_node: str | None = None, width: int = 900,
                    height: int = 420, title: str | None = None, style: dict | None = None,
                    time_unit: str = "h") -> str:
    """The temperatures of ``case`` (a ``thermal.results.CaseResult``)
    against hours, one line per node of ``nodes`` (all by default), with
    ``band_node``'s operating (green) and survival (orange) ranges.
    ``style`` (:data:`STYLE_KEYS`) draws it in other colours and fonts;
    ``time_unit`` "s" (:data:`TIME_UNITS`) against seconds."""
    return temperature_figure(case, nodes, band_node, width, height, title, style, time_unit).svg


def temperature_figure(case, nodes: list[str] | None = None, band_node: str | None = None, width: int = 900,
                       height: int = 420, title: str | None = None, style: dict | None = None,
                       time_unit: str = "h", hidden=(), x_range: tuple[float, float] | None = None,
                       show_eclipses: bool = False) -> Figure:
    """:func:`temperature_svg` with its :class:`Frame`, and the screen
    copy's options (TH-10): ``hidden`` nodes keep a faint legend entry but
    no line (the y range fits the others); ``x_range`` (in the axis's
    unit) zooms into a span; ``show_eclipses`` shades the case's eclipses
    (:func:`eclipses`) and names them in the legend; ``time_unit`` "orbit"
    counts orbits on the x axis."""
    names = nodes if nodes else list(case.network.names)
    hidden = {n for n in hidden if n in names}
    seconds, time_title = _x_axis(case, time_unit)
    hours = case.time_s / seconds
    (x0, x1), shown = _span(hours, x_range)
    columns = [case.temperature_c(n) for n in names]
    summary = {s.name: s for s in case.summary}
    fitted = [c[shown] for n, c in zip(names, columns, strict=True) if n not in hidden] or [c[shown] for c in columns]
    lows = [float(np.min(c)) for c in fitted]
    highs = [float(np.max(c)) for c in fitted]
    bands = summary[band_node] if band_node in summary else None
    for limits in ((bands.operating_c, bands.survival_c) if bands else ()):
        if limits:
            lows.append(float(limits[0]))
            highs.append(float(limits[1]))
    low, high = min(lows), max(highs)
    pad = max(2.0, 0.06 * (high - low))
    axes = _Axes(width, height, (x0, x1), (low - pad, high + pad), title or f"Temperatures, {case.name} case",
                 time_title, "Temperature [°C]", legend=True, style=style)
    if x_range is not None:
        axes.clip_to_plot()
    colours = COLOURS if style is None else style["colours"]
    operating, survival = (_OPERATING, _SURVIVAL) if style is None else (style["operating"], style["survival"])
    if show_eclipses:
        _eclipse_bands(axes, case, seconds, style)
    if bands is not None:
        if bands.survival_c:
            axes.band(*bands.survival_c, survival, 0.10)
            axes.legend(f"{band_node} survival", survival, "band")
        if bands.operating_c:
            axes.band(*bands.operating_c, operating, 0.18)
            axes.legend(f"{band_node} operating", operating, "band")
    series = []
    for index, (name, column) in enumerate(zip(names, columns, strict=True)):
        colour = colours[index % len(colours)]
        dash = "" if index < len(colours) else "6 3"
        if name not in hidden:
            axes.line(*_decimated(hours[shown], column[shown]), colour, dash, 2.4 if name == band_node else 1.6)
            series.append(Series(name, colour, hours, column))
        axes.legend(name, colour, hidden=name in hidden)
    return Figure(axes.text(), axes.frame(seconds, time_title, "°C", series, hidden))


def _eclipse_bands(axes: _Axes, case, seconds: float, style: dict | None) -> None:
    spans = eclipses(case)
    if not spans:
        return
    colour = "#999999" if style is None else style.get("eclipse", style["muted"])
    for start, end in spans:
        axes.span(start / seconds, end / seconds, colour, 0.16)
    axes.legend("Eclipse", colour, "band")


def heat_flow_svg(case, node: str, width: int = 900, height: int = 420, title: str | None = None,
                  style: dict | None = None, time_unit: str = "h") -> str:
    """The heat flows into ``node`` by kind against hours (positive in);
    kinds that stay zero are left out. ``style`` and ``time_unit`` as for
    :func:`temperature_svg`."""
    return heat_flow_figure(case, node, width, height, title, style, time_unit).svg


def heat_flow_figure(case, node: str, width: int = 900, height: int = 420, title: str | None = None,
                     style: dict | None = None, time_unit: str = "h", hidden=(),
                     x_range: tuple[float, float] | None = None, show_eclipses: bool = False) -> Figure:
    """:func:`heat_flow_svg` with its :class:`Frame` and the options of
    :func:`temperature_figure` (``hidden`` names kinds of heat flow)."""
    flows = case.flows[node]
    seconds, time_title = _x_axis(case, time_unit)
    hours = case.time_s / seconds
    (x0, x1), shown = _span(hours, x_range)
    kinds = [k for k in _FLOW_KINDS if k in flows and np.any(np.abs(flows[k]) > 1e-9)]
    hidden = {k for k in hidden if k in kinds}
    values = [flows[k][shown] for k in kinds if k not in hidden] or [flows[k][shown] for k in kinds] or [
        np.zeros(len(hours[shown]))]
    low = min(0.0, min(float(np.min(v)) for v in values))
    high = max(0.0, max(float(np.max(v)) for v in values))
    pad = max(1.0, 0.06 * (high - low))
    axes = _Axes(width, height, (x0, x1), (low - pad, high + pad), title or f"Heat flows into {node}, {case.name} case",
                 time_title, "Heat in [W]", legend=True, style=style)
    if x_range is not None:
        axes.clip_to_plot()
    if show_eclipses:
        _eclipse_bands(axes, case, seconds, style)
    colours = COLOURS if style is None else style["colours"]
    series = []
    for index, kind in enumerate(kinds):
        colour = colours[index % len(colours)]
        dash = "" if index < len(colours) else "6 3"
        if kind not in hidden:
            axes.line(*_decimated(hours[shown], flows[kind][shown]), colour, dash)
            series.append(Series(kind, colour, hours, flows[kind]))
        axes.legend(kind, colour, hidden=kind in hidden)
    return Figure(axes.text(), axes.frame(seconds, time_title, "W", series, hidden))
